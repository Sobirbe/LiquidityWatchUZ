"""Verified definitions for the four daily CBU source families (B08).

Every daily series carries a machine-readable definition record: what the
number measures, whether it is a stock or a flow, its currency and unit,
what a blank cell can and cannot mean, and the official evidence checked.
Evidence was verified against the original CBU pages, the UZONIA
methodology (Central Bank Board decision 18/1 of 2025-07-25), the reserve
requirements page and the Money Market and Liquidity Reviews on
2026-12-25.

Findings that constrain downstream use:

* The daily pages publish no unit label. Billion UZS is verified by
  magnitude reconciliation against the quarterly reviews (daily
  absorption/correspondent means vs published trillion-UZS averages).
* No daily export contains a numeric zero anywhere (checked 2026-12-25:
  18 series, 2022-2026). Blank is the only "none" representation, but CBU
  publishes no blank-semantics note, so blank stays missing, never zero.
* Deposit and REPO rows are identical on 8 days with positive values;
  which market (if either) is correct cannot be established, so those
  days are suspect for turnover sums, not silently corrected.
* Reserve deviation equals the correspondent balance on 9 days, implying
  a zero averaging requirement; those rows are quarantined at parse time.
* Provision is numeric on 352 of 731 aggregate-liquidity days and blank
  otherwise (10 numeric days in 2026). Blank provision therefore blocks
  the structural-liquidity identity for that day (B09) instead of being
  treated as zero.
"""
from liquiditywatch.daily import SOURCES

VERIFIED_ON = "2026-12-25"

UZONIA_PAGE = "https://cbu.uz/uz/monetary-policy/money-market-operations/uzonia/"
UZONIA_METHODOLOGY = ("https://cbu.uz/upload/medialibrary/d38/"
                      "6u4pqhhy1qot7ud6hh3zzy2fgohgsjhd/UZONIA-Metodologiyasi_UZB.pdf")
DEPOSITS_PAGE = "https://cbu.uz/uz/monetary-policy/money-market-operations/interbank-money-market/"
REPO_PAGE = "https://cbu.uz/uz/monetary-policy/money-market-operations/interbank-repo-market/"
AGGREGATE_PAGE = "https://cbu.uz/uz/monetary-policy/money-market-operations/aggregate-liquidity/"
RESERVE_PAGE = "https://cbu.uz/en/monetary-policy/standards-required-reserves/"
REVIEW_ARCHIVE = "https://cbu.uz/en/monetary-policy/publications/money-market/"

BLANK_UNRESOLVED = (
    "Blank cells are published missing values. CBU states no blank "
    "convention and the exports contain no numeric zeros, so a blank may "
    "mean no transactions/outstanding amount or an unpublished value; it "
    "is never converted to zero."
)

# measure_type vocabulary shared with the indicator registry.  Turnover is
# a flow over the day; balances and deviations are end-of-day stocks;
# rates and the index are neither.
DAILY_DEFINITIONS = {}


def _add(source, item, **record):
    record.setdefault("evidence", [])
    record.setdefault("blank_semantics", BLANK_UNRESOLVED)
    record.setdefault("definition_status", "verified")
    record.setdefault("structural_identity_role", None)
    record.setdefault("identity_input_status", "not_an_input")
    DAILY_DEFINITIONS[f"{source}/daily:{item}"] = record


_uzonia_evidence = [
    {"url": UZONIA_PAGE, "retrieved": VERIFIED_ON,
     "note": "Daily table and methodology link; updated next business day."},
    {"url": UZONIA_METHODOLOGY, "retrieved": VERIFIED_ON,
     "note": "Board decision 18/1, 2025-07-25: trimmed volume-weighted "
             "overnight rate, index base 2022-01-05=100, actual/365, "
             "published by 10:00 next business day, no revision except "
             "correction of errors above 0.05 pp."},
]
_add("uzonia", "rate",
     measure_type="overnight_rate", stock_flow="rate", currency="UZS",
     unit="percent",
     definition=("UZONIA overnight rate: trimmed (10% highest/lowest by "
                 "volume removed) volume-weighted average rate on "
                 "national-currency overnight REPO operations secured by "
                 "government securities, T+0 settlement, since the "
                 "2025-08-01 methodology change; before that the "
                 "calculation base was overnight interbank deposits. "
                 "Fallbacks add overnight deposits, then a synthetic "
                 "Central Bank overnight-deposit leg, when REPO volume "
                 "is below 500 bn UZS or fewer than 5 transactions. "
                 "Weekend/holiday dates carry the last business day's "
                 "rate. Observation date is the transaction day; "
                 "publication is by 10:00 the next business day."),
     evidence=_uzonia_evidence,
     blank_semantics="No blank rate cells in the export; a missing date "
                     "is a non-publication day, not a zero rate.")
for _days in (7, 30, 90, 180):
    _add("uzonia", f"rate_{_days}d",
         measure_type="term_compounded_rate", stock_flow="rate",
         currency="UZS", unit="percent",
         definition=(f"{_days}-day term UZONIA: backward-looking "
                     "compounded yield of daily UZONIA over the preceding "
                     f"{_days} calendar days (actual/365), published by "
                     "CBU; not a forward term rate and not a traded "
                     "instrument yield."),
         evidence=_uzonia_evidence,
         blank_semantics=("Blank only during the initial lookback "
                          "warm-up from 2022-01-05 (verified: blanks form "
                          "the first observations only); never zero."))
_add("uzonia", "index",
     measure_type="capitalisation_index", stock_flow="index",
     currency="UZS", unit="index",
     definition=("UZONIA index: capitalisation of daily UZONIA from the "
                 "2022-01-05 base value 100, actual/365; the value of "
                 "1 soum compounded at UZONIA. Not a price index."),
     evidence=_uzonia_evidence,
     blank_semantics="No blank index cells in the export.")

for _source, _page, _market in (
        ("interbank_deposits", DEPOSITS_PAGE, "unsecured interbank deposit"),
        ("interbank_repo", REPO_PAGE, "interbank REPO")):
    for _item, _bucket in (("overnight", "1-day (overnight)"),
                           ("days_2_7", "2-7 day"),
                           ("days_8_30", "8-30 day"),
                           ("over_30", "over-30-day")):
        _add(_source, _item,
             measure_type="daily_turnover_flow", stock_flow="flow",
             currency="UZS", unit="billion UZS",
             definition=(f"Turnover (transaction volume) of {_market} "
                         f"operations with {_bucket} maturity concluded "
                         "on the observation date, national currency, "
                         "billion UZS. A flow over the day, not an "
                         "outstanding balance; maturity buckets must not "
                         "be read as stocks. The page publishes no unit "
                         "label; billion UZS is verified against "
                         "quarterly-review turnover totals."),
             definition_status="verified_blank_semantics_unresolved",
             evidence=[{"url": _page, "retrieved": VERIFIED_ON,
                        "note": "Daily maturity-bucket table; no unit or "
                                "blank-semantics note published."},
                       {"url": REVIEW_ARCHIVE, "retrieved": VERIFIED_ON,
                        "note": "Quarterly interbank turnover totals in "
                                "trillion UZS reconcile with daily cell "
                                "magnitudes only in billion UZS."}])

_aggregate_evidence = [
    {"url": AGGREGATE_PAGE, "retrieved": VERIFIED_ON,
     "note": "Daily aggregate-liquidity table; headers state total "
             "balances (qoldig'i) and the averaging deviation; no unit "
             "label published."},
    {"url": REVIEW_ARCHIVE, "retrieved": VERIFIED_ON,
     "note": "Reviews define total liquidity position as correspondent "
             "balances in national currency minus the required-reserve "
             "averaging amount plus net monetary-policy operations; "
             "quarterly averages verify billion-UZS magnitude."},
]
_add("aggregate_liquidity", "correspondent",
     measure_type="outstanding_stock", stock_flow="stock", currency="UZS",
     unit="billion UZS",
     definition=("Total balance of commercial banks' national-currency "
                 "correspondent accounts at the Central Bank at the "
                 "observation date, billion UZS. An end-of-day stock, "
                 "not turnover and not excess liquidity: it includes "
                 "the averaged part of required reserves held on "
                 "correspondent accounts. Foreign-currency correspondent "
                 "balances are not included."),
     evidence=_aggregate_evidence,
     blank_semantics="No blank cells in the export.",
     structural_identity_role="C",
     identity_input_status="usable")
_add("aggregate_liquidity", "reserve_deviation",
     measure_type="deviation_stock", stock_flow="stock", currency="UZS",
     unit="billion UZS",
     definition=("Deviation of aggregate liquidity from the mandatory "
                 "reserve-averaging norm: national-currency correspondent "
                 "balances minus the required-reserve averaging amount, "
                 "billion UZS; negative values are published. It is not "
                 "total required reserves (the averaging amount is the "
                 "averaged part, held on correspondent accounts; required "
                 "reserves are formed only in national currency) and not "
                 "the structural surplus, which also includes net "
                 "monetary-policy operations."),
     evidence=_aggregate_evidence + [
         {"url": RESERVE_PAGE, "retrieved": VERIFIED_ON,
          "note": "Averaging mechanism, averaging ratio and maintenance "
                  "periods; required reserves formed only in national "
                  "currency."}],
     blank_semantics=("No blank cells; 9 days where the deviation equals "
                      "the balance (implied zero averaging requirement) "
                      "are quarantined as source errors."),
     structural_identity_role="C_minus_R",
     identity_input_status="usable_with_quarantined_days")
_add("aggregate_liquidity", "absorption",
     measure_type="outstanding_stock", stock_flow="stock", currency="UZS",
     unit="billion UZS",
     definition=("Total outstanding balance of Central Bank "
                 "liquidity-absorbing operations (bonds/notes, deposit "
                 "auctions and overnight deposits) at the observation "
                 "date, billion UZS. An outstanding stock, not daily "
                 "placement turnover."),
     evidence=_aggregate_evidence,
     blank_semantics="No blank cells in the export.",
     structural_identity_role="A",
     identity_input_status="usable")
_add("aggregate_liquidity", "provision",
     measure_type="outstanding_stock", stock_flow="stock", currency="UZS",
     unit="billion UZS",
     definition=("Total outstanding balance of Central Bank "
                 "liquidity-providing operations at the observation "
                 "date, billion UZS. An outstanding stock, not daily "
                 "provision turnover."),
     definition_status="verified_blank_semantics_unresolved",
     evidence=_aggregate_evidence,
     blank_semantics=("Blank on 379 of 731 days (numeric on only 10 days "
                      "in 2026), consistent with minimal provision "
                      "demand in a structural surplus, but CBU does not "
                      "state that blank means zero outstanding; blank "
                      "provision blocks the structural identity for that "
                      "day and is never entered as zero."),
     structural_identity_role="P",
     identity_input_status="under_review_blank_semantics")


def daily_definition(identifier):
    """Definition record for a daily series id, or None if not daily."""
    return DAILY_DEFINITIONS.get(identifier)


def expected_daily_ids():
    return {f"{source}/daily:{name}"
            for source, (_, _, names, _) in SOURCES.items() for name in names}


def validate_daily_definitions():
    if set(DAILY_DEFINITIONS) != expected_daily_ids():
        raise ValueError(
            "Daily definition coverage mismatch: "
            f"missing={sorted(expected_daily_ids() - set(DAILY_DEFINITIONS))} "
            f"phantom={sorted(set(DAILY_DEFINITIONS) - expected_daily_ids())}")
    for identifier, record in DAILY_DEFINITIONS.items():
        for field in ("measure_type", "stock_flow", "currency", "unit",
                      "definition", "definition_status", "blank_semantics",
                      "evidence", "structural_identity_role",
                      "identity_input_status"):
            if field not in record:
                raise ValueError(f"Daily definition field missing: {identifier} {field}")
        if not record["evidence"] or any(
                not e["url"].startswith("https://cbu.uz/")
                for e in record["evidence"]):
            raise ValueError(f"Daily definition evidence not official: {identifier}")
        if record["stock_flow"] not in ("stock", "flow", "rate", "index"):
            raise ValueError(f"Daily definition stock/flow invalid: {identifier}")
    return True


def check_combination(identifiers, operation="sum"):
    """Reject combinations that mix stocks with flows or currencies.

    Summing is only defensible within one stock/flow class, one currency
    and one unit.  Rates and indexes cannot be summed with amounts.
    Returns the shared (stock_flow, currency, unit) on success.
    """
    records = []
    for identifier in identifiers:
        record = DAILY_DEFINITIONS.get(identifier)
        if record is None:
            raise ValueError(f"No verified daily definition: {identifier}")
        records.append(record)
    if not records:
        raise ValueError("Empty indicator combination")
    classes = {(r["stock_flow"], r["currency"], r["unit"]) for r in records}
    if len(classes) != 1:
        raise ValueError(
            f"Incompatible {operation}: stock/flow, currency or unit "
            f"classes differ across {sorted(identifiers)}: {sorted(classes)}")
    return next(iter(classes))


def identity_inputs():
    """Structural-identity roles and whether each input is usable (B09)."""
    return {record["structural_identity_role"]: {
                "id": identifier,
                "status": record["identity_input_status"],
                "definition_status": record["definition_status"]}
            for identifier, record in DAILY_DEFINITIONS.items()
            if record["structural_identity_role"]}
