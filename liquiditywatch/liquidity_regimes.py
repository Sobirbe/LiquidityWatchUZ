"""Historical liquidity regimes (B17): transparent descriptive rules.

This is a LiquidityWatch descriptive classification, NOT an official CBU
assessment and not a latent-state estimate.  Three layers are kept apart:

* certified daily days (sparse: blank provision blocks the identity);
* monthly available-day means, classified only with >=10 certified days
  and >=50% coverage of attempted days (a mean of available days, never
  a calendar average and never zero-filled);
* official quarterly-average structural liquidity from CBU reviews,
  with composition from the published excess component where available.

Rules (L = excess (C-R) + net operations (A-P), trillion UZS):
deficit if L < -band; near-balanced if |L| <= band; otherwise surplus,
split by accounting composition: offsetting if either component is
negative, absorption-led if net operations are at least half of L,
else excess-led.  The 2 trillion band is an operational descriptive
threshold (about the sample median daily excess); sensitivity to
0/1/2/5 trillion bands is published.  Funding-pressure overlays are
separate flags, never part of the regime label: UZONIA-policy spread
above +0.5pp (a quarter of the +/-2pp corridor), negative excess, and
quarterly top-three borrowing concentration at or above 70%.
"""
from collections import Counter, defaultdict
import math

SCHEMA = 1
BAND_TRILLION = 2.0
SENSITIVITY_BANDS = (0.0, 1.0, 2.0, 5.0)
MIN_MONTHLY_CERTIFIED = 10
MIN_MONTHLY_COVERAGE = 0.5
SPREAD_PRESSURE_PP = 0.5
CONCENTRATION_PRESSURE_PCT = 70.0
REGIMES = ("deficit", "near_balanced", "surplus_absorption_led",
           "surplus_excess_led", "surplus_offsetting")
NAMES = {
    "deficit": {"uz": "Taqchillik", "en": "Deficit", "ru": "Дефицит"},
    "near_balanced": {"uz": "Muvozanatga yaqin", "en": "Near-balanced",
                      "ru": "Близко к балансу"},
    "surplus_absorption_led": {
        "uz": "Ortiqcha likvidlik · jalb etish yetakchi",
        "en": "Surplus · absorption-led",
        "ru": "Профицит · абсорбция преобладает"},
    "surplus_excess_led": {
        "uz": "Ortiqcha likvidlik · ortiqcha qoldiq yetakchi",
        "en": "Surplus · excess-led",
        "ru": "Профицит · избыток преобладает"},
    "surplus_offsetting": {
        "uz": "Ortiqcha likvidlik · qoplash bilan",
        "en": "Surplus · offsetting components",
        "ru": "Профицит · компенсирующие компоненты"},
    "insufficient_coverage": {
        "uz": "Qamrov yetarli emas", "en": "Insufficient coverage",
        "ru": "Недостаточный охват"},
    "unavailable": {"uz": "Mavjud emas", "en": "Unavailable",
                    "ru": "Недоступно"},
    "composition_unavailable": {
        "uz": "Tarkib mavjud emas", "en": "Composition unavailable",
        "ru": "Состав недоступен"},
}
DISCLAIMER = (
    "LiquidityWatch descriptive rule-based classification; not an "
    "official CBU assessment, not a latent-state estimate, and not "
    "evidence that any institutional break caused a regime change.")


def classify(level, excess, net, band=BAND_TRILLION):
    """Classify one L = excess + net observation (trillion UZS)."""
    if level is None or excess is None or net is None:
        return None
    if not all(math.isfinite(v) for v in (level, excess, net)):
        raise ValueError("Regime inputs must be finite")
    if abs(level - (excess + net)) > 0.051:
        raise ValueError("Regime components do not sum to the level")
    if level < -band:
        return "deficit"
    if abs(level) <= band:
        return "near_balanced"
    if excess < 0 or net < 0:
        return "surplus_offsetting"
    return ("surplus_absorption_led" if net / level >= 0.5
            else "surplus_excess_led")


def _series(data, key):
    return {d: v for d, v in
            data.get("series", {}).get(key, {}).get("points", [])}


def _policy_at(intervals, day):
    for start, end, value in intervals:
        if start <= day <= end:
            return value
    return None


def _mean(values):
    return sum(values) / len(values) if values else None


def _round(value, digits=3):
    return round(value, digits) if value is not None else None


def _next_month(period):
    year, month = int(period[:4]), int(period[5:7])
    return f"{year + month // 12:04d}-{month % 12 + 1:02d}"


def build_regimes(data):
    structural = data.get("structural_liquidity") or {}
    excess = _series(data, "aggregate_liquidity/daily:reserve_deviation")
    absorption = _series(data, "aggregate_liquidity/daily:absorption")
    provision = _series(data, "aggregate_liquidity/daily:provision")
    uzonia = _series(data, "uzonia/daily:rate")
    intervals = data.get("policy", {}).get("intervals", [])

    certified = []
    for day, value, status, _reasons in structural.get("points", []):
        if value is None:
            continue
        x, a, p = excess.get(day), absorption.get(day), provision.get(day)
        if x is None or a is None or p is None:
            raise ValueError(f"Certified day lacks components: {day}")
        certified.append({
            "date": day, "L": value / 1000, "excess": x / 1000,
            "net": (a - p) / 1000})
    daily_counts = Counter(
        classify(r["L"], r["excess"], r["net"]) for r in certified)

    attempted = Counter()
    by_month = defaultdict(list)
    for day, value, _status, _reasons in structural.get("points", []):
        attempted[day[:7]] += 1
    for row in certified:
        by_month[row["date"][:7]].append(row)

    monthly = []
    for period in sorted(attempted):
        rows = by_month.get(period, [])
        coverage = len(rows) / attempted[period] if attempted[period] else 0
        eligible = (len(rows) >= MIN_MONTHLY_CERTIFIED
                    and coverage >= MIN_MONTHLY_COVERAGE)
        level = _mean([r["L"] for r in rows])
        x = _mean([r["excess"] for r in rows])
        net = _mean([r["net"] for r in rows])
        spreads = [uzonia[r["date"]] - _policy_at(intervals, r["date"])
                   for r in rows
                   if uzonia.get(r["date"]) is not None
                   and _policy_at(intervals, r["date"]) is not None]
        if not rows:
            regime = "unavailable"
        elif not eligible:
            regime = "insufficient_coverage"
        else:
            regime = classify(level, x, net)
        monthly.append({
            "period": period, "attempted_days": attempted[period],
            "certified_days": len(rows),
            "coverage": _round(coverage, 4), "eligible": eligible,
            "regime": regime,
            "mean_L_trillion_uzs": _round(level),
            "mean_excess_trillion_uzs": _round(x),
            "mean_net_operations_trillion_uzs": _round(net),
            "mean_spread_pp": _round(_mean(spreads)),
            "spread_pressure_share": _round(
                _mean([1.0 if s > SPREAD_PRESSURE_PP else 0.0
                       for s in spreads]), 4) if spreads else None,
            "negative_excess_share": _round(
                _mean([1.0 if r["excess"] < 0 else 0.0 for r in rows]), 4)
            if rows else None,
            "basis": "available_day_mean_not_calendar_average",
        })

    periods = []
    for row in monthly:
        if not row["eligible"]:
            continue
        if (periods and periods[-1]["regime"] == row["regime"]
                and _next_month(periods[-1]["end"]) == row["period"]):
            periods[-1]["end"] = row["period"]
            periods[-1]["months"] += 1
        else:
            periods.append({"start": row["period"], "end": row["period"],
                            "regime": row["regime"], "months": 1})

    reviews = defaultdict(dict)
    sources = {}
    for row in data.get("quarterly_reviews", []):
        reviews[row["quarter"]][row["indicator"]] = row["value"]
        if row["indicator"] == "structural_liquidity":
            sources[row["quarter"]] = row["source"]
    concentration = {r["quarter"]: r for r in data.get("concentration", [])}
    quarterly = []
    for quarter in sorted(reviews):
        values = reviews[quarter]
        level = values.get("structural_liquidity")
        if level is None:
            continue
        x = values.get("excess_correspondent_liquidity")
        net = level - x if x is not None else None
        conc = concentration.get(quarter, {})
        quarterly.append({
            "quarter": quarter,
            "official_L_trillion_uzs": level,
            "excess_trillion_uzs": x,
            "net_operations_trillion_uzs": _round(net),
            "regime": (classify(level, x, net) if x is not None
                       else "composition_unavailable"),
            "level_state": ("deficit" if level < -BAND_TRILLION else
                            "near_balanced" if abs(level) <= BAND_TRILLION
                            else "surplus"),
            "borrow_top3_pct": conc.get("borrow_top3"),
            "lend_top3_pct": conc.get("lend_top3"),
            "concentration_pressure": (
                conc.get("borrow_top3") is not None
                and conc["borrow_top3"] >= CONCENTRATION_PRESSURE_PCT),
            "interbank_turnover_trillion_uzs":
                values.get("interbank_turnover_total"),
            "source": sources.get(quarter),
            "basis": "official_quarterly_average",
        })

    sensitivity = []
    base_daily = [classify(r["L"], r["excess"], r["net"]) for r in certified]
    eligible_monthly = [r for r in monthly if r["eligible"]]
    for band in SENSITIVITY_BANDS:
        daily = [classify(r["L"], r["excess"], r["net"], band)
                 for r in certified]
        month_labels = [
            classify(r["mean_L_trillion_uzs"],
                     r["mean_excess_trillion_uzs"],
                     r["mean_net_operations_trillion_uzs"], band)
            for r in eligible_monthly]
        sensitivity.append({
            "band_trillion_uzs": band,
            "daily_counts": dict(sorted(Counter(daily).items())),
            "daily_unchanged_share": _round(
                _mean([1.0 if a == b else 0.0
                       for a, b in zip(daily, base_daily)]), 4)
            if daily else None,
            "monthly_counts": dict(sorted(Counter(month_labels).items())),
        })

    eligible_periods = [r["period"] for r in eligible_monthly]
    break_comparison = []
    for record in (data.get("structural_breaks") or {}).get("breaks", []):
        effective = record.get("effective_date") or ""
        if (record.get("status") == "realised" and len(effective) >= 7
                and eligible_periods
                and eligible_periods[0] <= effective[:7] <= eligible_periods[-1]):
            break_comparison.append({
                "id": record["id"], "effective_date": effective,
                "precision": record.get("date_precision"),
                "note": "co-occurrence only; no causal claim"})

    latest_monthly = eligible_monthly[-1] if eligible_monthly else None
    latest_quarterly = quarterly[-1] if quarterly else None
    result = {
        "schema": SCHEMA,
        "indicator_id": "derived:liquidity_regime",
        "classification": "liquiditywatch_descriptive_rule_based",
        "disclaimer": DISCLAIMER,
        "thresholds": {
            "near_balanced_band_trillion_uzs": BAND_TRILLION,
            "absorption_led_min_net_share": 0.5,
            "monthly_min_certified_days": MIN_MONTHLY_CERTIFIED,
            "monthly_min_coverage": MIN_MONTHLY_COVERAGE,
            "spread_pressure_pp": SPREAD_PRESSURE_PP,
            "concentration_pressure_borrow_top3_pct":
                CONCENTRATION_PRESSURE_PCT,
            "basis": ("operational descriptive thresholds; band about "
                      "the sample median daily excess, majority share "
                      "is accounting composition, spread threshold is "
                      "a quarter of the +/-2pp corridor"),
        },
        "names": NAMES,
        "daily": {
            "certified_days": len(certified),
            "attempted_days": sum(attempted.values()),
            "counts": dict(sorted(daily_counts.items())),
            "first": certified[0]["date"] if certified else None,
            "last": certified[-1]["date"] if certified else None,
            "latest_regime": (classify(certified[-1]["L"],
                                       certified[-1]["excess"],
                                       certified[-1]["net"])
                              if certified else None),
        },
        "monthly": monthly,
        "periods": periods,
        "quarterly": quarterly,
        "sensitivity": sensitivity,
        "break_comparison": break_comparison,
        "summary": {
            "certified_days": len(certified),
            "daily_counts": dict(sorted(daily_counts.items())),
            "monthly_periods": len(monthly),
            "monthly_eligible": len(eligible_monthly),
            "monthly_counts": dict(sorted(Counter(
                r["regime"] for r in eligible_monthly).items())),
            "regime_periods": len(periods),
            "quarters": len(quarterly),
            "quarterly_counts": dict(sorted(Counter(
                r["regime"] for r in quarterly).items())),
            "latest_eligible_month": (latest_monthly["period"]
                                      if latest_monthly else None),
            "latest_eligible_regime": (latest_monthly["regime"]
                                       if latest_monthly else None),
            "latest_quarter": (latest_quarterly["quarter"]
                               if latest_quarterly else None),
            "latest_quarter_regime": (latest_quarterly["regime"]
                                      if latest_quarterly else None),
        },
    }
    return result


def summary(regimes):
    return regimes["summary"]


def validate_regimes(regimes, data, previous=None):
    if regimes.get("schema") != SCHEMA:
        raise ValueError("Liquidity regime schema mismatch")
    if regimes.get("classification") != "liquiditywatch_descriptive_rule_based":
        raise ValueError("Liquidity regimes must stay descriptive")
    if "not an official CBU assessment" not in regimes.get("disclaimer", ""):
        raise ValueError("Liquidity regime disclaimer missing")
    rebuilt = build_regimes(data)
    if regimes != rebuilt:
        raise ValueError("Liquidity regimes do not recompute from snapshot")
    for row in regimes["monthly"]:
        if row["regime"] in REGIMES and not row["eligible"]:
            raise ValueError(
                f"Ineligible month classified: {row['period']}")
        if row["certified_days"] == 0 and row["mean_L_trillion_uzs"] is not None:
            raise ValueError(
                f"Unavailable month carries a value: {row['period']}")
    if previous:
        old_months = {r["period"] for r in previous.get("monthly", [])}
        if not old_months <= {r["period"] for r in regimes["monthly"]}:
            raise ValueError("Liquidity regime monthly coverage regressed")
        old_quarters = {r["quarter"] for r in previous.get("quarterly", [])}
        if not old_quarters <= {r["quarter"] for r in regimes["quarterly"]}:
            raise ValueError("Liquidity regime quarterly coverage regressed")
    return True
