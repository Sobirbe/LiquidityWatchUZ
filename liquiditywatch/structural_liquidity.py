"""CBU structural-liquidity identity (B09).

Official definition, Money Market and Liquidity Review 2026 Q2, p.4:
the total liquidity position is the difference between commercial banks'
national-currency correspondent balances at the Central Bank and the
required-reserve averaging amount, plus banks' net position in monetary
policy operations (absorption minus provision).  In symbols

    L(t) = C(t) - R(t) + A(t) - P(t)

All four inputs must be validated outstanding stocks on a common date, in
a common currency and unit.  Turnover can never enter the identity.
Missing, quarantined or under-review inputs make L unavailable (null);
they are never entered as zero.  In particular a blank provision cell
blocks the identity for that day (B08: CBU publishes no blank convention
and the daily exports contain no numeric zeros).

R is not published directly.  It is derived only from the validated
same-date pair C and reserve deviation (C - R), so R = C - (C - R);
days where the deviation equals the balance (implied zero averaging
requirement) are quarantined at parse time and excluded here.
"""
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

METHOD_SOURCE = (
    "https://cbu.uz/upload/iblock/811/"
    "5ossg50gq05vq1ib1m2bqtijgz839ewp/MMLS_Q-II_ENG-_2_.pdf#page=4")
AGGREGATE_SOURCE = (
    "https://cbu.uz/uz/monetary-policy/money-market-operations/"
    "aggregate-liquidity/")
FORMULA = "L(t) = C(t) - R(t) + A(t) - P(t)"
SIGNS = {"C": 1, "R": -1, "A": 1, "P": -1}
INPUT_IDS = {
    "C": "aggregate_liquidity/daily:correspondent",
    "C_minus_R": "aggregate_liquidity/daily:reserve_deviation",
    "A": "aggregate_liquidity/daily:absorption",
    "P": "aggregate_liquidity/daily:provision",
}
# Statuses that may enter the identity.  Anything else (missing is value
# None; quarantined/under-review are explicit) yields unavailable.
USABLE_STATUSES = ("validated", "derived_validated")


@dataclass(frozen=True)
class StockObservation:
    """One identity input with the metadata needed to police its use."""

    role: str                      # "C", "R", "A" or "P"
    day: str                       # ISO observation date
    value: Decimal | None          # None = published blank / missing
    unit: str = "billion UZS"
    currency: str = "UZS"
    stock_flow: str = "stock"      # turnover ("flow") is rejected
    measure_type: str = "outstanding_stock"
    status: str = "validated"      # validated|derived_validated|quarantined|under_review
    source: str = AGGREGATE_SOURCE
    derivation: str | None = None


def _decimal(value):
    if value is None or isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"Non-numeric identity input: {value!r}") from exc


def _check_compatible(inputs):
    days = {item.day for item in inputs.values()}
    if len(days) != 1:
        raise ValueError(f"Identity inputs have mismatched dates: {sorted(days)}")
    date.fromisoformat(next(iter(days)))
    units = {item.unit for item in inputs.values()}
    if len(units) != 1:
        raise ValueError(f"Identity inputs have incompatible units: {sorted(units)}")
    currencies = {item.currency for item in inputs.values()}
    if len(currencies) != 1:
        raise ValueError(
            f"Identity inputs have incompatible currencies: {sorted(currencies)}")
    for role, item in inputs.items():
        if item.role != role:
            raise ValueError(f"Identity input role mismatch: {role} vs {item.role}")
        if item.stock_flow != "stock" or "turnover" in item.measure_type:
            raise ValueError(
                f"Turnover cannot enter the structural identity: {role} "
                f"({item.measure_type})")
        value = _decimal(item.value)
        if value is not None and (not value.is_finite() or value < 0):
            raise ValueError(
                f"Identity input {role} is not a validated non-negative "
                f"outstanding stock: {value}")


def compute_structural_liquidity(c, r, a, p):
    """Pure identity calculation with null propagation and provenance.

    Raises ValueError for incompatible inputs (mismatched dates, units or
    currencies; turnover presented as an outstanding stock; negative or
    non-finite stocks).  Missing/quarantined/under-review inputs return an
    explicit unavailable result instead of a number.
    """
    inputs = {"C": c, "R": r, "A": a, "P": p}
    _check_compatible(inputs)
    reasons = []
    for role, item in inputs.items():
        if item.status not in USABLE_STATUSES:
            reasons.append(f"{role.lower()}_{item.status}")
        elif item.value is None:
            reasons.append(f"{role.lower()}_missing")
    provenance = {
        role: {"indicator": INPUT_IDS.get(role, "derived:reserve_averaging_requirement"),
               "sign": SIGNS[role], "source": item.source,
               "status": item.status, "derivation": item.derivation}
        for role, item in inputs.items()}
    base = {"date": c.day, "unit": c.unit, "currency": c.currency,
            "formula": FORMULA, "method_source": METHOD_SOURCE,
            "inputs": provenance}
    if reasons:
        return {**base, "value": None, "status": "unavailable",
                "reasons": reasons}
    value = (_decimal(c.value) - _decimal(r.value)
             + _decimal(a.value) - _decimal(p.value))
    return {**base, "value": value, "status": "available", "reasons": []}


def derive_reserve_requirement(correspondent, reserve_deviation):
    """R = C - (C - R) from the validated same-date published pair.

    Returns a StockObservation for R.  Missing inputs propagate as a
    missing R; an implied negative requirement, or a deviation equal to
    the balance (implied zero requirement, quarantined in B08), is marked
    quarantined rather than used.
    """
    if correspondent.day != reserve_deviation.day:
        raise ValueError("C and reserve deviation have mismatched dates")
    if (correspondent.unit, correspondent.currency) != (
            reserve_deviation.unit, reserve_deviation.currency):
        raise ValueError("C and reserve deviation units/currencies differ")
    for item in (correspondent, reserve_deviation):
        if item.stock_flow != "stock" or "turnover" in item.measure_type:
            raise ValueError("Turnover cannot derive the reserve requirement")
    derivation = "R = C - (C - R) from same-date correspondent balance and reserve deviation"
    common = dict(role="R", day=correspondent.day, unit=correspondent.unit,
                  currency=correspondent.currency,
                  measure_type="reserve_averaging_requirement_stock",
                  source=correspondent.source, derivation=derivation)
    if correspondent.status not in USABLE_STATUSES or \
            reserve_deviation.status not in USABLE_STATUSES:
        return StockObservation(value=None, status="quarantined", **common)
    if correspondent.value is None or reserve_deviation.value is None:
        return StockObservation(value=None, status="validated", **common)
    balance = _decimal(correspondent.value)
    deviation = _decimal(reserve_deviation.value)
    requirement = balance - deviation
    if requirement <= 0:
        # Zero is the quarantined deviation-equals-balance source error;
        # negative is arithmetically impossible for an averaging amount.
        return StockObservation(value=None, status="quarantined", **common)
    return StockObservation(value=requirement, status="derived_validated", **common)


def _observation(role, day, value, source):
    return StockObservation(role=role, day=day, value=_decimal(value),
                            source=source)


def build_daily_series(rows, source=AGGREGATE_SOURCE, quarantined_dates=()):
    """Build the sparse daily identity series from aggregate-liquidity rows.

    `rows` maps ISO date -> (correspondent, reserve_deviation, absorption,
    provision) with Decimal/float/None values in billion UZS.
    `quarantined_dates` are source rows excluded at parse time (e.g. the
    deviation-equals-balance days); they appear as unavailable points so
    coverage denominators stay honest.  The result is JSON-ready: values
    are floats in billion UZS or null, never zero-filled.
    """
    quarantined = sorted(set(quarantined_dates) - set(rows))
    points = []
    for day in sorted(set(rows) | set(quarantined)):
        if day in quarantined:
            points.append([day, None, "unavailable",
                           ["source_row_quarantined"]])
            continue
        correspondent, deviation, absorption, provision = rows[day]
        c = _observation("C", day, correspondent, source)
        deviation_obs = StockObservation(
            role="C_minus_R", day=day, value=_decimal(deviation),
            measure_type="deviation_stock", source=source)
        # The deviation itself may be negative; only the derived R is
        # policed as a non-negative stock inside the identity.
        r = derive_reserve_requirement(c, deviation_obs)
        result = compute_structural_liquidity(
            c, r, _observation("A", day, absorption, source),
            _observation("P", day, provision, source))
        value = result["value"]
        points.append([day, float(value) if value is not None else None,
                       result["status"], result["reasons"]])
    return {
        "schema": 1,
        "indicator_id": "derived:structural_liquidity",
        "formula": FORMULA,
        "unit": "billion UZS",
        "currency": "UZS",
        "measure_type": "derived_daily_outstanding_stock",
        "method_source": METHOD_SOURCE,
        "method_note": (
            "CBU total liquidity position (Money Market and Liquidity "
            "Review 2026 Q2, p.4): national-currency correspondent "
            "balances minus the required-reserve averaging amount plus "
            "net monetary-policy operations (absorption minus "
            "provision). R is derived as C - (C - R) from the same-date "
            "published deviation. Computed only where every input is a "
            "validated same-date outstanding stock; a blank provision "
            "cell makes the day unavailable, never zero. The series is "
            "sparse by construction and must not be read as continuous."),
        "inputs": {
            "C": {"indicator": INPUT_IDS["C"], "sign": 1, "source": source},
            "R": {"indicator": "derived:reserve_averaging_requirement",
                  "sign": -1, "source": source,
                  "derivation": "R = C - (C - R); deviation-equals-balance "
                                "days quarantined"},
            "A": {"indicator": INPUT_IDS["A"], "sign": 1, "source": source},
            "P": {"indicator": INPUT_IDS["P"], "sign": -1, "source": source,
                  "status": "under_review_blank_semantics_when_blank"},
        },
        "points": points,
        "coverage": coverage_summary(points),
        "latest_available": latest_available(points),
        "conditional_proxy": {
            "status": "experimental_uncertified",
            "location": "release.diagnostics.surplus_diagnostics",
            "note": ("Quarterly conditional proxy treats blank provision "
                     "as zero for diagnostics only; it is not the "
                     "structural identity and is not certified."),
        },
    }


def coverage_summary(points):
    def bucket(selected):
        numeric = sum(1 for point in selected if point[1] is not None)
        return {"observations": len(selected), "numeric": numeric,
                "missing": len(selected) - numeric,
                "numeric_share": (numeric / len(selected)) if selected else None}

    by_year, by_quarter = {}, {}
    for point in points:
        by_year.setdefault(point[0][:4], []).append(point)
        quarter = f"{point[0][:4]}-Q{(int(point[0][5:7]) - 1) // 3 + 1}"
        by_quarter.setdefault(quarter, []).append(point)
    reasons = Counter(reason for point in points for reason in point[3])
    return {
        "first": points[0][0] if points else None,
        "last": points[-1][0] if points else None,
        **bucket(points),
        "missing_reasons": dict(sorted(reasons.items())),
        "by_year": {key: bucket(value) for key, value in sorted(by_year.items())},
        "by_quarter": {key: bucket(value)
                       for key, value in sorted(by_quarter.items())},
    }


def latest_available(points):
    for day, value, _status, _reasons in reversed(points):
        if value is not None:
            return {"date": day, "value_billion_uzs": value,
                    "value_trillion_uzs": value / 1000}
    return None


def summary(structural):
    """Manifest-sized summary (no points)."""
    return {key: structural[key] for key in (
        "schema", "indicator_id", "formula", "unit", "currency",
        "measure_type", "method_source", "inputs", "coverage",
        "latest_available", "conditional_proxy")}


def validate_structural(structural, series, previous=None):
    """Recompute from the snapshot's published inputs and compare.

    Quarantined source dates may appear in the structural points without
    a published input row; every other point must reproduce exactly from
    the snapshot series (within float serialization tolerance).
    """
    if structural.get("formula") != FORMULA or \
            structural.get("unit") != "billion UZS" or \
            structural.get("method_source") != METHOD_SOURCE:
        raise ValueError("Structural liquidity metadata mismatch")
    maps = {}
    for name in ("correspondent", "reserve_deviation", "absorption", "provision"):
        entry = series.get(f"aggregate_liquidity/daily:{name}")
        if not entry:
            raise ValueError(f"Structural input series missing: {name}")
        maps[name] = dict(entry["points"])
    rows = {day: (maps["correspondent"].get(day),
                  maps["reserve_deviation"].get(day),
                  maps["absorption"].get(day),
                  maps["provision"].get(day))
            for day in maps["correspondent"]}
    rebuilt = build_daily_series(rows)
    expected = {point[0]: point for point in rebuilt["points"]}
    seen = set()
    for day, value, status, reasons in structural["points"]:
        if day in seen:
            raise ValueError(f"Duplicate structural point: {day}")
        seen.add(day)
        if day not in expected:
            if value is not None or reasons != ["source_row_quarantined"]:
                raise ValueError(f"Unreproducible structural point: {day}")
            continue
        _day, expected_value, expected_status, expected_reasons = expected[day]
        if status != expected_status or reasons != expected_reasons:
            raise ValueError(f"Structural status mismatch: {day}")
        if (value is None) != (expected_value is None) or (
                value is not None and abs(value - expected_value) > 1e-6):
            raise ValueError(f"Structural value mismatch: {day}")
    if set(expected) - seen:
        raise ValueError("Structural coverage incomplete against inputs")
    if structural["coverage"] != coverage_summary(structural["points"]):
        raise ValueError("Structural coverage summary mismatch")
    if structural["latest_available"] != latest_available(structural["points"]):
        raise ValueError("Structural latest-available mismatch")
    if previous:
        old = previous.get("structural_liquidity")
        if old:
            if structural["coverage"]["numeric"] < old["coverage"]["numeric"]:
                raise ValueError("Structural numeric coverage regressed")
            old_latest = (old.get("latest_available") or {}).get("date")
            new_latest = (structural.get("latest_available") or {}).get("date")
            if old_latest and (not new_latest or new_latest < old_latest):
                raise ValueError("Structural latest available regressed")
    return True
