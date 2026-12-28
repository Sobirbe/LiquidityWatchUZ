"""Centralized indicator registry and source-specific freshness monitoring.

The registry is generated from the exact snapshot being released.  Expected
lags below are operational monitoring thresholds inferred from the observed
publication cadence of each CBU source family; they are not presented as
official CBU deadlines.  A quarterly indicator therefore remains current
through the quarter in which the next review is being prepared, and a sparse
narrative field absent from the latest review is awaiting publication rather
than delayed or discontinued without evidence.
"""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from liquiditywatch.daily import SOURCES
from liquiditywatch.i18n import DERIVED_NAMES, review_name
from liquiditywatch.daily_definitions import daily_definition, validate_daily_definitions
from liquiditywatch.liquidity_review import INDICATORS as REVIEW_INDICATORS, REQUIRED as REVIEW_REQUIRED
from liquiditywatch.autonomous_factors import FACTORS as AUTONOMOUS_FACTORS

STATUSES = (
    "current", "awaiting_publication", "delayed", "source_unavailable",
    "under_review", "discontinued",
)
TASHKENT = ZoneInfo("Asia/Tashkent")
BASIS = "operational_threshold_not_official_deadline"

# Names copied from the dashboard's existing uz/en/ru dictionaries; review
# and derived names come from the central dictionary (liquiditywatch.i18n,
# central dictionary).  Uzbek Cyrillic and latest Latin are
# generated in the dashboard
# from `uz` by its script converter; they are not separately invented.
NAMES = {
    "uzonia/daily:rate": ("UZONIA", "UZONIA", "UZONIA"),
    "uzonia/daily:rate_7d": ("UZONIA · 7 kunlik", "UZONIA · 7 days", "UZONIA · 7 дней"),
    "uzonia/daily:rate_30d": ("UZONIA · 30 kunlik", "UZONIA · 30 days", "UZONIA · 30 дней"),
    "uzonia/daily:rate_90d": ("UZONIA · 90 kunlik", "UZONIA · 90 days", "UZONIA · 90 дней"),
    "uzonia/daily:rate_180d": ("UZONIA · 180 kunlik", "UZONIA · 180 days", "UZONIA · 180 дней"),
    "uzonia/daily:index": ("UZONIA indeksi", "UZONIA index", "Индекс UZONIA"),
    "aggregate_liquidity/daily:correspondent": ("Vakillik hisobvaraqlari", "Correspondent accounts", "Корреспондентские счета"),
    "aggregate_liquidity/daily:reserve_deviation": ("Zaxira tafovuti", "Reserve deviation", "Отклонение резервов"),
    "aggregate_liquidity/daily:absorption": ("Likvidlikni jalb etish", "Absorption", "Абсорбирование"),
    "aggregate_liquidity/daily:provision": ("Likvidlik berish", "Provision", "Предоставление"),
    "historical/monthly:turnover_bn_uzs": ("Oylik depozitlar · Aylanma", "Monthly deposits · Turnover", "Месячные депозиты · Оборот"),
    "historical/monthly:weighted_rate_percent": ("Oylik depozitlar · O‘rtacha vaznli foiz stavkasi", "Monthly deposits · Weighted rate", "Месячные депозиты · Средневзвешенная ставка"),
    "historical/monthly:outstanding_bn_uzs": ("Oylik depozitlar · Qoldiq", "Monthly deposits · Outstanding", "Месячные депозиты · Остаток"),
    "policy": ("Asosiy stavka / qayta moliyalash stavkasi", "Policy / refinancing rate", "Основная ставка / рефинансирование"),
    "borrow_top3": ("Konsentratsiya · Likvidlik jalb etish", "Concentration · Liquidity borrowing", "Концентрация · Привлечение ликвидности"),
    "lend_top3": ("Konsentratsiya · Likvidlik berish", "Concentration · Liquidity lending", "Концентрация · Предоставление ликвидности"),
    "remittances": ("O‘zbekistonga kelib tushgan transchegaraviy pul o‘tkazmalari",
                    "Inward cross-border transfers to Uzbekistan",
                    "Входящие трансграничные переводы в Узбекистан"),
    "derived:uzonia_policy_spread": DERIVED_NAMES["derived:uzonia_policy_spread"],
    "derived:implied_reserve_averaging_target":
        DERIVED_NAMES["derived:implied_reserve_averaging_target"],
    "derived:structural_liquidity": (
        "Tarkibiy likvidlik (hisoblangan)", "Structural liquidity (derived)",
        "Структурная ликвидность (расчётная)"),
    "derived:liquidity_change_decomposition": (
        "Likvidlik o‘zgarishi dekompozitsiyasi",
        "Liquidity change decomposition",
        "Декомпозиция изменения ликвидности"),
    "derived:liquidity_regime": (
        "Likvidlik rejimi (tasnif)", "Liquidity regime (descriptive)",
        "Режим ликвидности (описательный)"),
    "derived:indicator_comparisons": (
        "Ko‘rsatkichlar taqqoslanishi", "Indicator comparisons",
        "Сравнение показателей"),
    "derived:forecast_feasibility": DERIVED_NAMES[
        "derived:forecast_feasibility"],
    "derived:forecast_benchmarks": DERIVED_NAMES[
        "derived:forecast_benchmarks"],
    "derived:forecast_models": DERIVED_NAMES[
        "derived:forecast_models"],
    "derived:forecast_backtest": DERIVED_NAMES[
        "derived:forecast_backtest"],
    "derived:forecast_publication": DERIVED_NAMES[
        "derived:forecast_publication"],
    "derived:scenario_simulator": DERIVED_NAMES[
        "derived:scenario_simulator"],
    "derived:forecast_operations": DERIVED_NAMES[
        "derived:forecast_operations"],
}
for _row in AUTONOMOUS_FACTORS:
    NAMES[f"factor:{_row[0]}"] = _row[1]
for _source, _prefix in (("interbank_deposits", ("Depozit", "Deposits", "Депозиты")),
                         ("interbank_repo", ("REPO", "REPO", "РЕПО"))):
    for _item, _labels in {
        "overnight": ("Overnayt", "Overnight", "Овернайт"),
        "days_2_7": ("2–7 kun", "2–7 days", "2–7 дней"),
        "days_8_30": ("8–30 kun", "8–30 days", "8–30 дней"),
        "over_30": ("30 kundan ortiq", "Over 30 days", "Более 30 дней"),
    }.items():
        NAMES[f"{_source}/daily:{_item}"] = tuple(
            f"{prefix} · {label}" for prefix, label in zip(_prefix, _labels))

LAG_RULES = {
    "daily": {"unit": "business_days_since_latest", "current_max": 1,
              "awaiting_max": 3,
              "description": "Daily CBU exports normally lag 1–2 calendar days; weekends do not count."},
    "monthly_bulletin": {"unit": "months_since_latest", "current_max": 4,
                         "awaiting_max": 9,
                         "description": "Monthly table 4.1.1 arrives in interim/annual statistical bulletins, not as a monthly release."},
    "monthly_remittance": {"unit": "months_since_latest", "current_max": 3,
                           "awaiting_max": 5,
                           "description": "Pinned RemitWatch/CBU monthly snapshot; reviewed import, no automatic sync."},
    "quarterly": {"unit": "completed_quarters_behind", "current_max": 0,
                  "awaiting_max": 1,
                  "description": "Quarterly review/concentration: current through the next quarter, awaiting for one completed quarter, delayed thereafter."},
    "interval": {"unit": "days_past_interval_end", "current_max": 0,
                 "awaiting_max": 10,
                 "description": "Policy workbook interval should cover the retrieval date."},
}

REVISION_POLICIES = {
    "daily": "Full-history export re-imported each release; conflicting duplicates quarantined, blanks preserved as missing.",
    "monthly_bulletin": "Revision-preserving reconciliation: newer edition precedence, same-edition conflicts quarantined, missing periods preserved, rounding-compatible print retained.",
    "quarterly_review": "Each review edition stored by hash with page evidence; conflicting extracted values quarantined; missing narrative fields unavailable, never zero.",
    "concentration_csv": "Reviewed source-linked CSV; changes require explicit review against the cited CBU review page.",
    "policy": "Workbook reconciled with bulletin; disputed spans quarantined from the published intervals.",
    "remittance": "Pinned reviewed RemitWatch snapshot with blob identities; revisions imported only after explicit review.",
    "derived": "Recomputed from verified dependencies; inherits the least-fresh dependency status.",
    "autonomous": "Factor-specific policy in the autonomous-factor registry (observed contribution/flow/stock/proxy/parameter/unavailable).",
}


def _names(identifier, english_fallback=None):
    if identifier.startswith("review:"):
        _, indicator, measure = identifier.split(":", 2)
        named = review_name(indicator, measure)
        if named:
            uz, en, ru = named
            names = {"uz": uz, "en": en, "ru": ru}
            return names, [lang for lang, value in names.items() if not value]
    uz, en, ru = NAMES.get(identifier, (None, english_fallback, None))
    names = {"uz": uz, "en": en, "ru": ru}
    return names, [lang for lang, value in names.items() if not value]


def business_day_age(latest, today):
    """Weekdays after `latest` up to and including `today` (0 if same/future)."""
    if today <= latest:
        return 0
    age, cursor = 0, latest
    while cursor < today:
        cursor += timedelta(days=1)
        if cursor.weekday() < 5:
            age += 1
    return age


def month_age(latest, today):
    return max(0, (today.year - latest.year) * 12 + today.month - latest.month)


def quarter_start(value):
    if isinstance(value, str):
        year, quarter = value.split("-Q")
        return date(int(year), (int(quarter) - 1) * 3 + 1, 1)
    return date(value.year, ((value.month - 1) // 3) * 3 + 1, 1)


def completed_quarters_behind(latest_quarter, today):
    """0 when latest is the last completed quarter (or the current quarter)."""
    current = quarter_start(today)
    last_completed = date(current.year - (1 if current.month == 1 else 0),
                          10 if current.month == 1 else current.month - 3, 1)
    latest = quarter_start(latest_quarter)
    if latest >= last_completed:
        return 0
    return ((last_completed.year - latest.year) * 12 +
            last_completed.month - latest.month) // 3


def freshness_status(rule, age, *, source_status="validated", explicit_status=None):
    if explicit_status in ("under_review", "discontinued"):
        return explicit_status
    if source_status == "unavailable":
        return "source_unavailable"
    if age <= LAG_RULES[rule]["current_max"]:
        return "current"
    if age <= LAG_RULES[rule]["awaiting_max"]:
        return "awaiting_publication"
    return "delayed"


def _coverage(periods, values):
    numeric = sum(1 for value in values if isinstance(value, (int, float)))
    return {"first": periods[0] if periods else None,
            "last": periods[-1] if periods else None,
            "observations": len(periods), "numeric": numeric,
            "missing": len(periods) - numeric}


def _entry(identifier, *, kind, english, source_url, adapter, frequency, unit,
           measure_type, definition, rule, age, latest, retrieval, coverage,
           revision, validation, dependencies=(), source_status="validated",
           explicit_status=None, reason=None, publisher="Central Bank of Uzbekistan",
           definition_verification=None):
    names, missing = _names(identifier, english)
    status = freshness_status(rule, age, source_status=source_status,
                              explicit_status=explicit_status)
    return {
        "id": identifier, "kind": kind, "names": names, "name_missing": missing,
        "source": {"publisher": publisher, "url": source_url, "adapter": adapter},
        "frequency": frequency, "unit": unit, "measure_type": measure_type,
        "definition": definition,
        "expected_publication_lag": {**LAG_RULES[rule], "basis": BASIS},
        "latest_observation": latest,
        "latest_successful_retrieval": retrieval,
        "coverage": coverage, "revision_policy": REVISION_POLICIES[revision],
        "validation_status": validation, "dependencies": list(dependencies),
        "definition_verification": definition_verification or {
            "status": "not_daily_scope_b08", "stock_flow": None,
            "currency": None, "blank_semantics": None, "evidence": [],
            "structural_identity_role": None,
            "identity_input_status": "not_an_input"},
        "structural_break_ids": [],
        "freshness": {"status": status, "age": age,
                      "age_unit": LAG_RULES[rule]["unit"],
                      "reason": reason or status.replace("_", " ")},
    }


def _series_unit(key):
    if key.endswith(":index"):
        return "index"
    if key.startswith("uzonia/") or key.endswith("weighted_rate_percent"):
        return "percent"
    return "billion UZS"


def _series_definition(key):
    source, item = key.split(":", 1)
    if source == "uzonia/daily":
        return "UZONIA overnight rate, term averages and index as published in the CBU daily export."
    if source == "aggregate_liquidity/daily":
        return ("Daily aggregate liquidity stock/deviation as published by CBU; "
                "outstanding balances, not turnover. Blank provision cells are missing, not zero.")
    if source.startswith("interbank_"):
        return "Daily interbank transaction turnover by maturity bucket as published by CBU."
    return ("Monthly interbank deposit operations in national currency, statistical "
            "bulletin table 4.1.1: turnover and end-period balance in billion UZS, "
            "weighted average rate in percent.")


def expected_indicator_ids(data, research=None):
    ids = set(data.get("series", {}))
    if data.get("policy"):
        ids.add("policy")
    if data.get("concentration"):
        ids.update(("borrow_top3", "lend_top3"))
    for row in data.get("quarterly_reviews", []):
        ids.add(f"review:{row['indicator']}:{row['measure_type']}")
    if research:
        ids.add("remittances")
    ids.update(("derived:uzonia_policy_spread",
                "derived:implied_reserve_averaging_target"))
    if data.get("structural_liquidity"):
        ids.add("derived:structural_liquidity")
    if data.get("liquidity_decomposition"):
        ids.add("derived:liquidity_change_decomposition")
    if data.get("liquidity_regimes"):
        ids.add("derived:liquidity_regime")
    if data.get("comparisons"):
        ids.add("derived:indicator_comparisons")
    if data.get("forecast_feasibility"):
        ids.add("derived:forecast_feasibility")
    if data.get("forecast_benchmarks"):
        ids.add("derived:forecast_benchmarks")
    if data.get("forecast_models"):
        ids.add("derived:forecast_models")
    if data.get("forecast_backtest"):
        ids.add("derived:forecast_backtest")
    if data.get("forecast_publication"):
        ids.add("derived:forecast_publication")
    if data.get("scenario_simulator"):
        ids.add("derived:scenario_simulator")
    if data.get("forecast_operations"):
        ids.add("derived:forecast_operations")
    for factor in (data.get("autonomous_factors") or {}).get("factors", []):
        ids.add(f"factor:{factor['id']}")
    return ids


def build_registry(data, meta, research=None, today=None):
    validate_daily_definitions()
    generated = datetime.fromisoformat(meta["generated_at"])
    today = today or generated.astimezone(TASHKENT).date()
    retrieval = meta["generated_at"]
    entries = []

    history = meta.get("history", {})
    workbook_unavailable = history.get("workbook", {}).get("status") == "unavailable"
    for key, series in sorted(data.get("series", {}).items()):
        points = series["points"]
        periods = [point[0] for point in points]
        values = [point[1] for point in points]
        latest = date.fromisoformat(periods[-1])
        monthly = key.startswith("historical/monthly:")
        verified = None if monthly else daily_definition(key)
        rule = "monthly_bulletin" if monthly else "daily"
        age = month_age(latest, today) if monthly else business_day_age(latest, today)
        entries.append(_entry(
            key, kind="published", english=key, source_url=series.get("source"),
            adapter="bulletin_discovery+history_reconcile" if monthly else "daily_export",
            frequency="monthly" if monthly else "daily",
            unit=verified["unit"] if verified else _series_unit(key),
            measure_type="monthly_table_4_1_1" if monthly else verified["measure_type"],
            definition=verified["definition"] if verified else _series_definition(key),
            definition_verification=({
                "status": verified["definition_status"],
                "stock_flow": verified["stock_flow"],
                "currency": verified["currency"],
                "blank_semantics": verified["blank_semantics"],
                "evidence": verified["evidence"],
                "structural_identity_role": verified["structural_identity_role"],
                "identity_input_status": verified["identity_input_status"],
            } if verified else None),
            rule=rule, age=age,
            latest=periods[-1], retrieval=retrieval,
            coverage=_coverage(periods, values),
            revision="monthly_bulletin" if monthly else "daily",
            validation="validated_with_quarantined_conflicts" if series.get("conflicts") else "validated",
            source_status="unavailable" if monthly and workbook_unavailable else "validated",
            reason=("latest bulletin workbook unavailable; verified history preserved"
                    if monthly and workbook_unavailable else None),
        ))

    policy = data.get("policy") or {}
    if policy:
        intervals = policy.get("intervals", [])
        latest_end = date.fromisoformat(intervals[-1][1]) if intervals else today
        entries.append(_entry(
            "policy", kind="published", english="Policy / refinancing rate",
            source_url=policy.get("source"), adapter="policy_workbook",
            frequency="interval", unit="percent", measure_type="effective_rate_interval",
            definition="CBU policy/refinancing rate over its effective interval; disputed spans quarantined.",
            rule="interval", age=max(0, (today - latest_end).days),
            latest=intervals[-1][1] if intervals else None, retrieval=retrieval,
            coverage={"first": intervals[0][0] if intervals else None,
                      "last": intervals[-1][1] if intervals else None,
                      "observations": len(intervals), "numeric": len(intervals),
                      "missing": len(policy.get("disputed", []))},
            revision="policy",
            validation="validated_with_disputed_spans_quarantined" if policy.get("disputed") else "validated",
        ))

    concentration = data.get("concentration", [])
    for key in ("borrow_top3", "lend_top3"):
        if not concentration:
            continue
        periods = [row["quarter"] for row in concentration]
        entries.append(_entry(
            key, kind="published", english=key,
            source_url=concentration[-1].get("source"), adapter="reviewed_concentration_csv",
            frequency="quarterly", unit="percent", measure_type="quarterly_average_share",
            definition="Combined share of the three most active banks in interbank liquidity borrowing/lending, from CBU reviews.",
            rule="quarterly", age=completed_quarters_behind(periods[-1], today),
            latest=periods[-1], retrieval=None,
            coverage=_coverage(periods, [row.get(key) for row in concentration]),
            revision="concentration_csv", validation="validated",
            reason="reviewed CSV; retrieval timestamp not recorded",
        ))

    reviews = data.get("quarterly_reviews", [])
    review_status = meta.get("liquidity_reviews", {}).get("status", "validated")
    latest_review_quarter = max((row["quarter"] for row in reviews), default=None)
    groups = {}
    for row in reviews:
        groups.setdefault((row["indicator"], row["measure_type"]), []).append(row)
    for (indicator, measure), rows in sorted(groups.items()):
        rows = sorted(rows, key=lambda row: row["quarter"])
        periods = [row["quarter"] for row in rows]
        sparse = indicator not in REVIEW_REQUIRED and periods[-1] != latest_review_quarter
        age = completed_quarters_behind(periods[-1], today)
        entry = _entry(
            f"review:{indicator}:{measure}", kind="published",
            english=(review_name(indicator, measure) or
                     (None, f"{indicator.replace('_', ' ')} · "
                            f"{measure.replace('_', ' ')}", None))[1],
            source_url=rows[-1].get("source"), adapter="liquidity_review_extraction",
            frequency="quarterly", unit=rows[-1]["unit"], measure_type=measure,
            definition=(f"CBU Money Market and Liquidity Review indicator '{indicator}' "
                        f"({measure.replace('_', ' ')}), extracted with page evidence; "
                        "measure types are never combined."),
            rule="quarterly", age=age, latest=periods[-1], retrieval=retrieval,
            coverage=_coverage(periods, [row["value"] for row in rows]),
            revision="quarterly_review",
            validation="validated_sparse_narrative" if sparse else "validated",
            source_status="unavailable" if review_status == "unavailable" else "validated",
            reason=("field not stated in latest review edition; unavailable, not zero or discontinued"
                    if sparse else None),
        )
        if sparse and entry["freshness"]["status"] == "delayed":
            # The source edition is checked and current; absence of a narrative
            # field is not evidence of delay or discontinuation.
            entry["freshness"]["status"] = "awaiting_publication"
        entries.append(entry)

    if research:
        rem = research["remittances"]
        periods = [row["period"] for row in rem["rows"]]
        latest = date.fromisoformat(periods[-1] + "-01")
        entries.append(_entry(
            "remittances", kind="research_input", english=rem["indicator"],
            source_url=rem["project_url"], adapter="pinned_remitwatch_snapshot",
            frequency="monthly", unit=rem["unit"], measure_type="monthly_flow",
            definition=rem["indicator"] + "; CBU sources via reviewed RemitWatch snapshot.",
            rule="monthly_remittance", age=month_age(latest, today),
            latest=periods[-1], retrieval=None,
            coverage=_coverage(periods, [row["usd_million"] for row in rem["rows"]]),
            revision="remittance", validation="validated_pinned_snapshot",
            reason="pinned reviewed snapshot; retrieval timestamp not recorded",
            publisher="Central Bank of Uzbekistan via RemitWatch UZ",
        ))

    by_id = {entry["id"]: entry for entry in entries}
    derived_specs = (
        ("derived:uzonia_policy_spread", "UZONIA–policy spread", "percentage points",
         "UZONIA minus effective policy rate on matched dates; descriptive, not causal.",
         ("uzonia/daily:rate", "policy")),
        ("derived:implied_reserve_averaging_target", "Implied reserve averaging target",
         "billion UZS",
         "Correspondent balances minus reserve deviation; an accounting implication, not net excess liquidity.",
         ("aggregate_liquidity/daily:correspondent",
          "aggregate_liquidity/daily:reserve_deviation")),
    )
    for identifier, english, unit, definition, dependencies in derived_specs:
        deps = [by_id[dep] for dep in dependencies if dep in by_id]
        latest = min((dep["latest_observation"] for dep in deps), default=None)
        first = max((dep["coverage"]["first"] for dep in deps
                     if dep["coverage"]["first"]), default=None)
        status = "current"
        for candidate in ("source_unavailable", "delayed", "awaiting_publication"):
            if any(dep["freshness"]["status"] == candidate for dep in deps):
                status = candidate
                break
        entry = _entry(
            identifier, kind="derived", english=english, source_url=None,
            adapter="dashboard_calculation", frequency="daily", unit=unit,
            measure_type="derived_daily", definition=definition, rule="daily",
            age=max((dep["freshness"]["age"] for dep in deps), default=0),
            latest=latest, retrieval=retrieval,
            coverage={"first": first, "last": latest, "observations": None,
                      "numeric": None, "missing": None},
            revision="derived", validation="validated_descriptive",
            dependencies=dependencies, publisher="LiquidityWatch UZ (derived)",
            reason="inherits least-fresh dependency status",
        )
        entry["freshness"]["status"] = status
        entries.append(entry)

    structural = data.get("structural_liquidity")
    if structural:
        coverage = structural["coverage"]
        latest = (structural.get("latest_available") or {}).get("date")
        age = (business_day_age(date.fromisoformat(latest), today)
               if latest else 0)
        entries.append(_entry(
            "derived:structural_liquidity", kind="derived",
            english="Structural liquidity (derived)",
            source_url=structural["method_source"],
            adapter="structural_liquidity_identity", frequency="daily",
            unit=structural["unit"],
            measure_type=structural["measure_type"],
            definition=(
                "L(t) = C(t) - R(t) + A(t) - P(t): national-currency "
                "correspondent balances minus the required-reserve "
                "averaging amount (derived as C - (C - R)) plus "
                "outstanding absorption minus outstanding provision. "
                "Computed only where every same-date input is a validated "
                "outstanding stock; blank provision makes the day "
                "unavailable, never zero, so the series is sparse."),
            rule="daily", age=age, latest=latest, retrieval=retrieval,
            coverage={"first": coverage["first"], "last": coverage["last"],
                      "observations": coverage["observations"],
                      "numeric": coverage["numeric"],
                      "missing": coverage["missing"]},
            revision="derived",
            validation="validated_sparse_identity_blank_provision_under_review",
            dependencies=[
                "aggregate_liquidity/daily:correspondent",
                "aggregate_liquidity/daily:reserve_deviation",
                "aggregate_liquidity/daily:absorption",
                "aggregate_liquidity/daily:provision"],
            publisher="LiquidityWatch UZ (derived from CBU inputs)",
            explicit_status="under_review",
            reason=("blank provision semantics unresolved; identity "
                    "unavailable on blank-provision days, never zero-filled"),
        ))

    autonomous = data.get("autonomous_factors") or {}
    latest_review_quarter = max(
        (row["quarter"] for row in reviews), default=None)
    for factor in autonomous.get("factors", []):
        coverage = factor["coverage"]
        latest = coverage["last"]
        frequency = factor["frequency"]
        if frequency == "monthly":
            rule = "monthly_bulletin"
            age = (month_age(date.fromisoformat(latest), today)
                   if latest else 999)
        elif frequency == "interval":
            rule = "interval"
            age = 0 if latest else 999
        else:
            rule = "quarterly"
            age = (completed_quarters_behind(latest, today)
                   if latest else 999)
        sparse = (frequency == "quarterly" and latest
                  and latest_review_quarter
                  and latest < latest_review_quarter)
        entry = _entry(
            f"factor:{factor['id']}", kind="autonomous_factor",
            english=factor["names"]["en"],
            source_url=(factor["latest"] or {}).get("source"),
            adapter=factor["source_adapter"], frequency=frequency,
            unit=factor["unit"], measure_type=factor["measure_type"],
            definition=factor["definition"], rule=rule, age=age,
            latest=latest, retrieval=retrieval if latest else None,
            coverage={"first": coverage["first"], "last": latest,
                      "observations": coverage["observations"],
                      "numeric": coverage["observations"], "missing": 0},
            revision="autonomous",
            validation=factor["validation_status"],
            source_status=("unavailable" if factor["status"]
                           in ("unavailable", "source_unavailable")
                           else "validated"),
            explicit_status=("under_review" if factor["status"]
                             == "under_review" else None),
            reason=(f"autonomous factor class {factor['class']}; "
                    f"sign convention {factor['sign_convention']}"),
        )
        if sparse and entry["freshness"]["status"] == "delayed":
            entry["freshness"]["status"] = "awaiting_publication"
        entries.append(entry)

    decomposition = data.get("liquidity_decomposition")
    if decomposition:
        latest = decomposition["summary"].get("latest_quarter")
        age = (completed_quarters_behind(latest, today) if latest else 999)
        expected_ids = expected_indicator_ids(data, research)
        dependencies = [dep for dep in (
            "derived:structural_liquidity",
            "review:structural_liquidity:quarterly_average_stock",
            "factor:budget_operations_contribution",
            "factor:cash_circulation_contribution",
            "factor:government_securities_net_impact",
        ) if dep in expected_ids]
        entries.append(_entry(
            "derived:liquidity_change_decomposition", kind="derived",
            english="Liquidity change decomposition",
            source_url=None,
            adapter="liquidity_decomposition", frequency="quarterly",
            unit="trillion UZS",
            measure_type="derived_quarterly_change_decomposition",
            definition=(
                "dL = dC - dR + dA - dP. Quarterly-average identity "
                "change dL = d(C - R) + d(A - P) with residual, a "
                "partial autonomous signed-flow account (budget total, "
                "cash, government-securities net impact; budget "
                "components memo only, signed FX/gold-net unavailable) "
                "with residual and completeness, and exact certified "
                "daily endpoint decompositions. Unavailable factors "
                "are listed, never zero."),
            rule="quarterly", age=age, latest=latest,
            retrieval=retrieval,
            coverage={"first": decomposition["summary"].get("first_quarter"),
                      "last": latest,
                      "observations": decomposition["summary"]["quarters"],
                      "numeric": decomposition["summary"]["quarters"],
                      "missing": 0},
            revision="derived",
            validation="validated_partial_signed_coverage_residual_published",
            dependencies=dependencies,
            publisher="LiquidityWatch UZ (derived from CBU inputs)",
            explicit_status="under_review",
            reason=("autonomous account partial: signed FX/gold-net "
                    "unavailable; residual and completeness published"),
        ))

    regimes = data.get("liquidity_regimes")
    if regimes:
        latest = regimes["summary"].get("latest_quarter")
        age = (completed_quarters_behind(latest, today) if latest else 999)
        expected_ids = expected_indicator_ids(data, research)
        dependencies = [dep for dep in (
            "derived:structural_liquidity",
            "review:structural_liquidity:quarterly_average_stock",
            "derived:uzonia_policy_spread",
            "borrow_top3",
        ) if dep in expected_ids]
        entries.append(_entry(
            "derived:liquidity_regime", kind="derived",
            english="Liquidity regime (descriptive)",
            source_url=None, adapter="liquidity_regimes",
            frequency="quarterly", unit="regime label",
            measure_type="derived_descriptive_classification",
            definition=(
                "LiquidityWatch descriptive rule-based classification, "
                "not an official CBU assessment: deficit / "
                "near-balanced (|L| <= 2 trillion UZS) / surplus split "
                "by accounting composition (absorption-led, "
                "excess-led, offsetting). Monthly available-day means "
                "classified only with >=10 certified days and >=50% "
                "coverage; official quarterly averages classified "
                "separately. Funding-pressure flags are overlays, "
                "never part of the label."),
            rule="quarterly", age=age, latest=latest,
            retrieval=retrieval,
            coverage={"first": regimes["monthly"][0]["period"]
                      if regimes["monthly"] else None,
                      "last": latest,
                      "observations": regimes["summary"]["monthly_periods"],
                      "numeric": regimes["summary"]["monthly_eligible"],
                      "missing": regimes["summary"]["monthly_periods"]
                      - regimes["summary"]["monthly_eligible"]},
            revision="derived",
            validation="validated_descriptive_sparse_monthly_coverage",
            dependencies=dependencies,
            publisher="LiquidityWatch UZ (derived from CBU inputs)",
            explicit_status="under_review",
            reason=("descriptive classification; monthly coverage "
                    "sparse after 2025-07, quarterly layer official"),
        ))

    comparisons = data.get("comparisons")
    if comparisons:
        expected_ids = expected_indicator_ids(data, research)
        dependencies = [dep for dep in (
            "derived:structural_liquidity", "uzonia/daily:rate",
            "policy", "factor:monetary_base_stock", "remittances",
        ) if dep in expected_ids] or [
            e["id"] for e in comparisons.get("series", [])
            if e["id"] in expected_ids][:3]
        entry = _entry(
            "derived:indicator_comparisons", kind="derived",
            english="Indicator comparisons",
            source_url=None, adapter="comparisons",
            frequency="daily_monthly_quarterly",
            unit="transformed (level/index/z-score/standardised)",
            measure_type="derived_matched_date_comparison",
            definition=(
                "Descriptive matched-date comparison of two to four "
                "validated series within one frequency (daily exact "
                "dates, monthly exact months, quarterly exact "
                "quarters; no interpolation or forward-fill except "
                "definitionally effective policy/reserve parameters). "
                "Transforms: level (single axis, same units only), "
                "index100, z-score and standardised min-max over the "
                "matched sample. Pearson/Spearman association with "
                "matched counts, never causal, not computed below "
                "eight matched observations. Corridor bounds, "
                "inflation, exchange rate, total deposits/loans and "
                "broad aggregates stay unavailable."),
            rule="daily", age=0,
            latest=(comparisons["defaults"].get("daily") or {})
            .get("last"),
            retrieval=retrieval,
            coverage={"first": (comparisons["defaults"].get("daily")
                                or {}).get("first"),
                      "last": (comparisons["defaults"].get("daily")
                               or {}).get("last"),
                      "observations": comparisons["summary"]
                      ["series_available"],
                      "numeric": comparisons["summary"]
                      ["series_available"],
                      "missing": comparisons["summary"]
                      ["unavailable"]},
            revision="derived",
            validation="validated_descriptive_matched_dates",
            dependencies=dependencies,
            publisher="LiquidityWatch UZ (derived from CBU inputs)",
            explicit_status="under_review",
            reason=("descriptive association only; unavailable macro "
                    "series listed, never zero-filled"),
        )
        entries.append(entry)

    feasibility = data.get("forecast_feasibility")
    if feasibility:
        expected_ids = expected_indicator_ids(data, research)
        dependencies = [dep for dep in (
            "derived:structural_liquidity", "uzonia/daily:rate",
            "derived:uzonia_policy_spread",
            "review:structural_liquidity:quarterly_average_stock",
        ) if dep in expected_ids]
        entries.append(_entry(
            "derived:forecast_feasibility", kind="derived",
            english="Forecast feasibility audit",
            source_url=None, adapter="forecast_feasibility",
            frequency="daily_monthly_quarterly",
            unit="go/conditional/no-go decision",
            measure_type="derived_forecast_feasibility_audit",
            definition=(
                "Target-by-target, horizon-by-horizon go/conditional/"
                "no-go audit for forecast research under criteria "
                "stated before judging: sample, missing share, recent "
                "coverage, current-origin age, definition/regime "
                "breaks, seasonality, stationarity, publication lag "
                "and leakage. No forecast is published; published "
                "forecasts stay unpublished until backtesting and "
                "interval validation pass. Certified daily structural "
                "liquidity is no-go while blank provision collapses "
                "coverage; quarterly targets are no-go at seven "
                "quarters; monthly stocks are historical-diagnostic "
                "only while the bulletin lags the daily origin."),
            rule="daily", age=0, latest=feasibility.get("asof"),
            retrieval=retrieval,
            coverage={"first": None, "last": feasibility.get("asof"),
                      "observations": feasibility["summary"]["targets"],
                      "numeric": feasibility["summary"]["targets"],
                      "missing": feasibility["summary"][
                          "unavailable_targets"]},
            revision="derived",
            validation="validated_no_forecast_published",
            dependencies=dependencies,
            publisher="LiquidityWatch UZ (derived from CBU inputs)",
            explicit_status="under_review",
            reason=("feasibility only; no future values published, "
                    "pseudo-real-time basis (no vintage archive)"),
        ))

    benchmarks = data.get("forecast_benchmarks")
    if benchmarks:
        expected_ids = expected_indicator_ids(data, research)
        dependencies = [dep for dep in (
            "derived:forecast_feasibility", "uzonia/daily:rate",
            "aggregate_liquidity/daily:correspondent",
        ) if dep in expected_ids]
        entries.append(_entry(
            "derived:forecast_benchmarks", kind="derived",
            english="Forecast benchmarks (experimental)",
            source_url=None, adapter="forecast_benchmarks",
            frequency="daily_monthly_quarterly",
            unit="diagnostic error (target units / MASE)",
            measure_type="derived_benchmark_diagnostics",
            definition=(
                "Experimental parsimonious benchmarks (last, mean, "
                "moving average, seasonal naive, drift, damped drift, "
                "SES, AR(1)) with preliminary expanding-window "
                "rolling-origin diagnostics (MAE/RMSE/MASE/bias/"
                "directional accuracy, per-row origin counts) for "
                "targets approved or conditional for forecast "
                "research only. Not an official forecast and not "
                "the selection backtest; no current-origin "
                "future values are published, and diagnostics are "
                "pseudo-real-time on final revised data."),
            rule="daily", age=0,
            latest=(data.get("forecast_feasibility") or {}).get("asof"),
            retrieval=retrieval,
            coverage={"first": None,
                      "last": (data.get("forecast_feasibility")
                               or {}).get("asof"),
                      "observations": benchmarks["summary"][
                          "targets_evaluated"],
                      "numeric": benchmarks["summary"][
                          "targets_evaluated"],
                      "missing": benchmarks["summary"][
                          "targets_excluded"]},
            revision="derived",
            validation="validated_experimental_no_forecast_values",
            dependencies=dependencies,
            publisher="LiquidityWatch UZ (derived from CBU inputs)",
            explicit_status="under_review",
            reason=("experimental diagnostics; lowest-MAE labels are "
                    "descriptive, not model selection"),
        ))

    models = data.get("forecast_models")
    if models:
        expected_ids = expected_indicator_ids(data, research)
        dependencies = [dep for dep in (
            "derived:forecast_feasibility",
            "derived:forecast_benchmarks", "uzonia/daily:rate",
        ) if dep in expected_ids]
        entries.append(_entry(
            "derived:forecast_models", kind="derived",
            english="Forecast models (experimental)",
            source_url=None, adapter="forecast_models",
            frequency="daily_monthly",
            unit="model specification / verdict",
            measure_type="derived_model_specifications",
            definition=(
                "Experimental advanced-model specifications for "
                "targets approved or conditional for forecast "
                "research only: ARIMA(p,d,0) and "
                "seasonal-AR by BIC, direct ridge ARDL/dynamic "
                "regression with lagged origin-known predictors, "
                "VAR(1) in differences with BVAR-style shrinkage for "
                "complete systems, Kalman local linear trend and "
                "damped Holt ETS, all pure Python with selection "
                "inside each training window. Nonlinear ML is "
                "rejected (small samples with breaks, no "
                "out-of-sample justification). No current-origin "
                "future values are published; model-vs-benchmark "
                "selection is decided by backtesting and a "
                "published forecast stays unpublished until "
                "interval validation passes."),
            rule="daily", age=0,
            latest=(data.get("forecast_feasibility") or {}).get("asof"),
            retrieval=retrieval,
            coverage={"first": None,
                      "last": (data.get("forecast_feasibility")
                               or {}).get("asof"),
                      "observations": models["summary"][
                          "targets_modelled"],
                      "numeric": models["summary"][
                          "estimated_specifications"],
                      "missing": models["summary"][
                          "targets_excluded"]},
            revision="derived",
            validation="validated_experimental_no_forecast_values",
            dependencies=dependencies,
            publisher="LiquidityWatch UZ (derived from CBU inputs)",
            explicit_status="under_review",
            reason=("experimental specifications; no forecast "
                    "values, selection deferred to backtesting"),
        ))

    backtest = data.get("forecast_backtest")
    if backtest:
        expected_ids = expected_indicator_ids(data, research)
        dependencies = [dep for dep in (
            "derived:forecast_feasibility",
            "derived:forecast_benchmarks",
            "derived:forecast_models",
        ) if dep in expected_ids]
        entries.append(_entry(
            "derived:forecast_backtest", kind="derived",
            english="Forecast backtest (rolling-origin)",
            source_url=None, adapter="forecast_backtest",
            frequency="daily_monthly",
            unit="backtest error / selection verdict",
            measure_type="derived_backtest_diagnostics",
            definition=(
                "Chronological expanding-window rolling-origin "
                "backtest of benchmarks and advanced models for "
                "targets approved or conditional for forecast "
                "research: MAE/RMSE/MASE/"
                "bias/directional accuracy and conformal interval "
                "coverage from past errors known by each origin, "
                "Diebold-Mariano and block-bootstrap comparisons "
                "against the champion benchmark, half-sample and "
                "break-split stability, and a pre-stated selection "
                "rule (complex model only if materially and "
                "stably better; otherwise benchmark retained). "
                "Pseudo-real-time on final revised data (no "
                "vintage archive); monthly predictors embargoed "
                "one month for bulletin lag. No current-origin "
                "future values are published; publication with "
                "intervals is decided at publication."),
            rule="daily", age=0,
            latest=(data.get("forecast_feasibility") or {}).get("asof"),
            retrieval=retrieval,
            coverage={"first": None,
                      "last": (data.get("forecast_feasibility")
                               or {}).get("asof"),
                      "observations": backtest["summary"][
                          "targets_evaluated"],
                      "numeric": backtest["summary"][
                          "backtest_rows"],
                      "missing": backtest["summary"][
                          "targets_excluded"]},
            revision="derived",
            validation="validated_experimental_no_forecast_values",
            dependencies=dependencies,
            publisher="LiquidityWatch UZ (derived from CBU inputs)",
            explicit_status="under_review",
            reason=("experimental backtest; benchmark retained "
                    "unless pre-stated selection rule passes"),
        ))

    publication = data.get("forecast_publication")
    if publication:
        expected_ids = expected_indicator_ids(data, research)
        dependencies = [dep for dep in (
            "derived:forecast_feasibility",
            "derived:forecast_benchmarks",
            "derived:forecast_backtest",
        ) if dep in expected_ids]
        entries.append(_entry(
            "derived:forecast_publication", kind="derived",
            english="Forecast (model projection)",
            source_url=None, adapter="forecast_publication",
            frequency="daily",
            unit="projection in target units with conformal bands",
            measure_type="derived_model_projection",
            definition=(
                "LiquidityWatch model projection, not an official "
                "CBU statistic or forecast. Only cells that "
                "passed backtesting with validated intervals are "
                "published (correspondent balances, UZONIA and "
                "spread at 7/30 days, benchmark retained); "
                "conditional complex-model selections are "
                "research-only and daily structural liquidity "
                "stays unavailable while blank provision "
                "collapses coverage. Central values are the "
                "chosen benchmark at the origin; 50/80/95% bands "
                "are conformal quantiles of past rolling-origin "
                "errors. Stale origins, unreliable intervals and "
                "level shifts from the last observation are "
                "suppressed under pre-stated rules."),
            rule="daily", age=0,
            latest=publication["summary"].get("origin"),
            retrieval=retrieval,
            coverage={"first": None,
                      "last": publication["summary"].get("origin"),
                      "observations": publication["summary"]
                      ["published"],
                      "numeric": publication["summary"]["published"],
                      "missing": publication["summary"]
                      ["suppressed"]},
            revision="derived",
            validation="validated_model_projection_not_official",
            dependencies=dependencies,
            publisher="LiquidityWatch UZ (derived from CBU inputs)",
            explicit_status="under_review",
            reason=("model projection only; pseudo-real-time "
                    "backtest basis, suppression rules apply"),
        ))

    simulator = data.get("scenario_simulator")
    if simulator:
        expected_ids = expected_indicator_ids(data, research)
        dependencies = [dep for dep in (
            "derived:structural_liquidity", "uzonia/daily:rate",
        ) if dep in expected_ids]
        entries.append(_entry(
            "derived:scenario_simulator", kind="derived",
            english="Scenario simulator (accounting)",
            source_url=None, adapter="scenario_simulator",
            frequency="daily",
            unit="trillion UZS scenario components",
            measure_type="derived_accounting_simulation",
            definition=(
                "Accounting simulation on the latest certified "
                "identity L = C - R + A - P, not an econometric "
                "prediction or causal estimate. Fiscal/TSA, "
                "FX/gold and cash shocks move L one-for-one by "
                "identity; absorption/provision reshuffle "
                "composition and leave L unchanged. The "
                "reservable base is unavailable in the verified "
                "snapshot, so reserve-ratio scenarios require a "
                "labelled user-assumed base; UZONIA pass-through "
                "is likewise a user assumption."),
            rule="daily", age=0,
            latest=simulator["summary"].get("baseline_date"),
            retrieval=retrieval,
            coverage={"first": None,
                      "last": simulator["summary"]
                      .get("baseline_date"),
                      "observations": simulator["summary"]
                      .get("presets", 0),
                      "numeric": simulator["summary"]
                      .get("presets", 0),
                      "missing": 0},
            revision="derived",
            validation="validated_accounting_simulation",
            dependencies=dependencies,
            publisher="LiquidityWatch UZ (derived from CBU inputs)",
            explicit_status="under_review",
            reason=("accounting simulation only; assumed bases "
                    "and pass-through labelled"),
        ))

    operations = data.get("forecast_operations")
    if operations:
        expected_ids = expected_indicator_ids(data, research)
        dependencies = [dep for dep in (
            "derived:forecast_publication",
            "derived:forecast_backtest",
        ) if dep in expected_ids]
        entries.append(_entry(
            "derived:forecast_operations", kind="derived",
            english="Forecast operations and monitoring",
            source_url=None, adapter="forecast_operations",
            frequency="daily",
            unit="vintage / realised error",
            measure_type="derived_forecast_operations",
            definition=(
                "Append-only archive of published projection vintages "
                "with content hashes, realised-error monitoring "
                "of matured vintages against actual step-th "
                "published observations, and pre-stated "
                "degradation rules (80% coverage below 50% or "
                "MAE above twice backtest over the last 20 "
                "matured vintages recommends suppression). "
                "Refresh runs through the existing release route; "
                "benchmarks refit each origin and a complex model "
                "replaces one only via the backtest selection rule. "
                "Stale/degraded vintages are suppressed, never "
                "republished as current."),
            rule="daily", age=0,
            latest=(data.get("forecast_publication") or {})
            .get("summary", {}).get("origin"),
            retrieval=retrieval,
            coverage={"first": None,
                      "last": (data.get("forecast_publication")
                               or {}).get("summary", {})
                      .get("origin"),
                      "observations": operations["summary"]
                      ["vintages"],
                      "numeric": operations["summary"]
                      ["matured_cells"],
                      "missing": operations["summary"]
                      ["degraded_cells"]},
            revision="derived",
            validation="validated_forecast_operations",
            dependencies=dependencies,
            publisher="LiquidityWatch UZ (derived from CBU inputs)",
            explicit_status="under_review",
            reason=("operations monitoring; first vintage has no "
                    "matured cells yet"),
        ))

    break_map = {}
    for record in (data.get("structural_breaks") or {}).get("breaks", []):
        for indicator in record["affected_indicators"]:
            break_map.setdefault(indicator, []).append(record["id"])
    for entry in entries:
        entry["structural_break_ids"] = break_map.get(entry["id"], [])
    registry = {
        "schema": 1, "generated_at": retrieval, "as_of": today.isoformat(),
        "lag_basis": BASIS, "indicators": entries,
    }
    registry["summary"] = registry_summary(registry)
    validate_registry(registry, data, research)
    return registry


def registry_summary(registry):
    entries = registry["indicators"]
    return {
        "indicators": len(entries),
        "by_kind": dict(sorted(Counter(e["kind"] for e in entries).items())),
        "by_frequency": dict(sorted(Counter(e["frequency"] for e in entries).items())),
        "by_status": dict(sorted(Counter(e["freshness"]["status"] for e in entries).items())),
        "names_missing": sum(len(e["name_missing"]) for e in entries),
    }


def validate_registry(registry, data, research=None):
    entries = registry.get("indicators", [])
    ids = [entry.get("id") for entry in entries]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate indicator registry entries")
    expected = expected_indicator_ids(data, research)
    if set(ids) != expected:
        raise ValueError(
            f"Indicator registry completeness mismatch: missing={sorted(expected-set(ids))} "
            f"phantom={sorted(set(ids)-expected)}")
    required = {"id", "kind", "names", "name_missing", "source", "frequency",
                "unit", "measure_type", "definition", "expected_publication_lag",
                "latest_observation", "latest_successful_retrieval", "coverage",
                "revision_policy", "validation_status", "dependencies", "freshness",
                "definition_verification", "structural_break_ids"}
    for entry in entries:
        if set(entry) != required:
            raise ValueError(f"Registry entry fields mismatch: {entry.get('id')}")
        if set(entry["names"]) != {"uz", "en", "ru"} or not entry["names"]["en"]:
            raise ValueError(f"Registry names incomplete: {entry['id']}")
        if entry["name_missing"] != [lang for lang in ("uz", "en", "ru")
                                      if not entry["names"][lang]]:
            raise ValueError(f"Registry missing-name flags wrong: {entry['id']}")
        if entry["freshness"]["status"] not in STATUSES:
            raise ValueError(f"Unknown freshness status: {entry['id']}")
        if entry["expected_publication_lag"]["basis"] != BASIS:
            raise ValueError(f"Expected lag basis unlabelled: {entry['id']}")
        break_ids = {b["id"] for b in
                     (data.get("structural_breaks") or {}).get("breaks", [])}
        if not set(entry["structural_break_ids"]) <= break_ids:
            raise ValueError(f"Registry structural-break reference unknown: {entry['id']}")
        if any(dep not in expected for dep in entry["dependencies"]):
            raise ValueError(f"Registry dependency missing: {entry['id']}")
        if entry["kind"] == "derived" and not entry["dependencies"]:
            raise ValueError(f"Derived indicator without dependencies: {entry['id']}")
        verification = entry["definition_verification"]
        if entry["frequency"] == "daily" and entry["kind"] == "published":
            record = daily_definition(entry["id"])
            if record is None or verification["status"] != record["definition_status"] \
                    or entry["measure_type"] != record["measure_type"] \
                    or entry["unit"] != record["unit"] \
                    or verification["stock_flow"] != record["stock_flow"] \
                    or verification["currency"] != record["currency"] \
                    or not verification["evidence"]:
                raise ValueError(f"Daily definition verification mismatch: {entry['id']}")
    if registry.get("summary") != registry_summary(registry):
        raise ValueError("Indicator registry summary mismatch")
    return True


def load_research_input():
    from liquiditywatch.dashboard import read_research_input
    path = Path(__file__).resolve().parent.parent / "dashboard" / "research-input.json"
    return read_research_input(path)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Build registry from a snapshot JSON")
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    snapshot = json.loads(args.snapshot.read_text())
    print(json.dumps(build_registry(snapshot, snapshot["release"],
                                    load_research_input())["summary"], indent=2))
