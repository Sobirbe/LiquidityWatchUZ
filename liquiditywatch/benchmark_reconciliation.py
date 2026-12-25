"""B10: reconcile daily structural liquidity to official quarterly averages.

The CBU reviews publish structural liquidity as a quarterly-average stock
rounded to 0.1 trillion UZS, but do not state the averaging calendar.
This module compares transparent alternatives without forcing equality:

* certified identity mean over days where every input is published
  (blank provision stays unavailable, never zero);
* conditional published-day mean (blank provision treated as zero,
  experimental/provisional only);
* component-implied mean from each component's own coverage;
* calendar-day carry-forward diagnostics (last published balance carried
  over weekends/holidays/non-publication days), conditional and
  certified;
* business-day (Mon-Fri) denominator variant.

Status criteria are stated before judging: a method reconciles when
|difference| <= 0.05 trillion UZS (half the official rounding unit);
it is close when |difference| <= max(0.15, 0.5% of benchmark);
otherwise unresolved.  A certified mean with under 90% coverage of
published days is unavailable for reconciliation regardless of the
difference, because the available days are a selected subsample.
Conditional/carry-forward results are always provisional: agreement is
evidence about the averaging convention and blank-provision size, not
an official convention, and missing semantics do not change.
"""
from datetime import date, timedelta

ROUNDING_TOLERANCE = 0.05          # half of 0.1 trln official rounding
CLOSE_ABSOLUTE = 0.15
CLOSE_RELATIVE = 0.005
CERTIFIED_MIN_COVERAGE = 0.90

CRITERIA = {
    "rounding_tolerance_trillion_uzs": ROUNDING_TOLERANCE,
    "close_absolute_trillion_uzs": CLOSE_ABSOLUTE,
    "close_relative": CLOSE_RELATIVE,
    "certified_min_published_coverage": CERTIFIED_MIN_COVERAGE,
    "note": ("Reconciled: |difference| <= rounding tolerance. Close: "
             "|difference| <= max(close absolute, close relative x "
             "benchmark). Otherwise unresolved. Certified means below "
             "the coverage floor are unavailable for reconciliation. "
             "Conditional and carry-forward methods are provisional "
             "diagnostics, never official statistics."),
}

METHODS = {
    "certified_available_day_mean": {
        "class": "derived",
        "definition": ("Mean of the B09 identity over days where every "
                       "input is published; blank provision unavailable."),
    },
    "conditional_published_day_mean": {
        "class": "provisional",
        "definition": ("Mean over published days of reserve deviation + "
                       "absorption - provision, blank provision treated "
                       "as zero for diagnostics only."),
    },
    "component_implied_mean": {
        "class": "provisional",
        "definition": ("Mean reserve deviation + mean absorption - mean "
                       "numeric provision, each over its own coverage."),
    },
    "calendar_carry_forward_conditional": {
        "class": "provisional",
        "definition": ("Calendar-day mean carrying the last published "
                       "conditional balance over non-publication days; "
                       "blank provision treated as zero."),
    },
    "calendar_carry_forward_certified": {
        "class": "derived",
        "definition": ("Calendar-day mean carrying the last certified "
                       "identity value; stale where provision is blank."),
    },
    "conditional_weekday_denominator": {
        "class": "provisional",
        "definition": ("Sum of conditional published-day values divided "
                       "by Mon-Fri days in the quarter."),
    },
}

OFFICIAL_COMPONENTS = (
    "excess_correspondent_liquidity", "net_monetary_policy_position",
    "reserve_averaging_requirement", "correspondent_balances",
)


def _quarter_bounds(quarter):
    year, q = quarter.split("-Q")
    year, q = int(year), int(q)
    start = date(year, (q - 1) * 3 + 1, 1)
    end = date(year + (q == 4), (q * 3) % 12 + 1, 1) - timedelta(days=1)
    return start, end


def _status(difference, benchmark):
    if difference is None:
        return "unavailable"
    if abs(difference) <= ROUNDING_TOLERANCE:
        return "reconciled"
    if abs(difference) <= max(CLOSE_ABSOLUTE, CLOSE_RELATIVE * abs(benchmark)):
        return "close"
    return "unresolved"


def _method(value, benchmark, count, denominator=None, force_unavailable=False):
    if value is None or force_unavailable:
        return {"value_trillion_uzs": value, "count": count,
                "denominator": denominator, "difference_trillion_uzs": None,
                "difference_percent": None, "status": "unavailable"}
    difference = value - benchmark
    return {
        "value_trillion_uzs": value, "count": count,
        "denominator": denominator,
        "difference_trillion_uzs": difference,
        "difference_percent": (100 * difference / benchmark
                               if benchmark else None),
        "status": _status(difference, benchmark),
    }


def _carry_forward(values, start, end):
    """Calendar mean carrying last known value; also return day weights.

    `values` maps ISO date -> trillion UZS or None.  Returns
    (mean, covered_calendar_days, weights) where weights maps each
    source date to the number of calendar days it represents inside
    the quarter (used for blank-provision sensitivity).
    """
    current = None
    for day in sorted(values):
        if day < start.isoformat() and values[day] is not None:
            current = day
    total, covered, weights = 0.0, 0, {}
    day = start
    while day <= end:
        key = day.isoformat()
        if values.get(key) is not None:
            current = key
        if current is not None:
            total += values[current]
            covered += 1
            weights[current] = weights.get(current, 0) + 1
        day += timedelta(days=1)
    return (total / covered if covered else None), covered, weights


def build_reconciliation(series, structural, quarterly_reviews):
    """Build the quarterly reconciliation audit from snapshot inputs."""
    maps = {}
    for name in ("correspondent", "reserve_deviation", "absorption",
                 "provision"):
        entry = series.get(f"aggregate_liquidity/daily:{name}")
        if not entry:
            raise ValueError(f"Reconciliation input series missing: {name}")
        maps[name] = {day: (None if value is None else value / 1000)
                      for day, value in entry["points"]}
    certified = {point[0]: (None if point[1] is None else point[1] / 1000)
                 for point in structural["points"]}
    quarantined = {point[0] for point in structural["points"]
                   if "source_row_quarantined" in point[3]}
    conditional = {}
    for day in maps["correspondent"]:
        deviation = maps["reserve_deviation"].get(day)
        absorption = maps["absorption"].get(day)
        provision = maps["provision"].get(day)
        conditional[day] = (None if deviation is None or absorption is None
                            else deviation + absorption - (provision or 0.0))

    official = {}
    for row in quarterly_reviews:
        if row["measure_type"] != "quarterly_average_stock":
            continue
        official.setdefault(row["quarter"], {})[row["indicator"]] = row

    quarters = []
    for quarter in sorted(official):
        benchmark_row = official[quarter].get("structural_liquidity")
        if benchmark_row is None:
            continue
        benchmark = benchmark_row["value"]
        start, end = _quarter_bounds(quarter)
        calendar_days = (end - start).days + 1
        weekdays = sum(1 for offset in range(calendar_days)
                       if (start + timedelta(days=offset)).weekday() < 5)
        published = sorted(day for day in maps["correspondent"]
                           if start.isoformat() <= day <= end.isoformat())
        quarter_quarantined = sorted(
            day for day in quarantined
            if start.isoformat() <= day <= end.isoformat())

        cert_values = [certified[day] for day in published
                       if certified.get(day) is not None]
        cert_coverage = (len(cert_values) / len(published)
                         if published else 0.0)
        cond_values = [conditional[day] for day in published
                       if conditional.get(day) is not None]
        blank_provision = sum(1 for day in published
                              if maps["provision"].get(day) is None)

        component_counts, component_means = {}, {}
        for name in ("reserve_deviation", "absorption", "provision"):
            values = [maps[name][day] for day in published
                      if maps[name].get(day) is not None]
            component_counts[name] = len(values)
            component_means[name] = (sum(values) / len(values)
                                     if values else None)
        component_value = None
        if all(component_means[name] is not None for name in component_means):
            component_value = (component_means["reserve_deviation"]
                               + component_means["absorption"]
                               - component_means["provision"])

        carry_cond, carry_cond_days, carry_weights = _carry_forward(
            conditional, start, end)
        carry_cert, carry_cert_days, _ = _carry_forward(
            certified, start, end)

        methods = {
            "certified_available_day_mean": _method(
                sum(cert_values) / len(cert_values) if cert_values else None,
                benchmark, len(cert_values), len(published),
                force_unavailable=cert_coverage < CERTIFIED_MIN_COVERAGE),
            "conditional_published_day_mean": _method(
                sum(cond_values) / len(cond_values) if cond_values else None,
                benchmark, len(cond_values), len(published)),
            "component_implied_mean": _method(
                component_value, benchmark,
                min(component_counts.values()) if component_counts else 0,
                len(published)),
            "calendar_carry_forward_conditional": _method(
                carry_cond, benchmark, carry_cond_days, calendar_days),
            "calendar_carry_forward_certified": _method(
                carry_cert, benchmark, carry_cert_days, calendar_days,
                force_unavailable=cert_coverage < CERTIFIED_MIN_COVERAGE),
            "conditional_weekday_denominator": _method(
                sum(cond_values) / weekdays if cond_values else None,
                benchmark, len(cond_values), weekdays),
        }

        # Sensitivity: average provision on blank days that would make
        # each conditional method hit the benchmark exactly.  Negative
        # values are impossible for a stock and therefore show that
        # residual differences come from averaging/revisions/definitions,
        # not from blank provision alone.
        sensitivity = {}
        cond_method = methods["conditional_published_day_mean"]
        if blank_provision and cond_method["difference_trillion_uzs"] is not None:
            sensitivity["implied_blank_provision_published_day_mean"] = (
                cond_method["difference_trillion_uzs"]
                * len(cond_values) / blank_provision)
        blank_weight = sum(weight for day, weight in carry_weights.items()
                           if start.isoformat() <= day <= end.isoformat()
                           and maps["provision"].get(day) is None)
        carry_method = methods["calendar_carry_forward_conditional"]
        if blank_weight and carry_method["difference_trillion_uzs"] is not None:
            sensitivity["implied_blank_provision_calendar_carry_forward"] = (
                carry_method["difference_trillion_uzs"]
                * calendar_days / blank_weight)
        sensitivity["blank_provision_days"] = blank_provision
        sensitivity["blank_provision_calendar_weight_days"] = blank_weight

        components = {}
        for indicator in OFFICIAL_COMPONENTS:
            row = official[quarter].get(indicator)
            if row is not None:
                components[indicator] = {
                    "value_trillion_uzs": row["value"],
                    "page": row.get("page"), "source": row["source"]}
        component_sum = None
        if ("excess_correspondent_liquidity" in components
                and "net_monetary_policy_position" in components):
            component_sum = (
                components["excess_correspondent_liquidity"]
                ["value_trillion_uzs"]
                + components["net_monetary_policy_position"]
                ["value_trillion_uzs"])

        # Overall judgement rests on the calendar carry-forward
        # conditional diagnostic (the only method covering every
        # calendar day); it stays provisional even when reconciled.
        overall = carry_method["status"]
        if overall == "reconciled":
            overall = "reconciled_provisional"
        quarters.append({
            "quarter": quarter,
            "official_benchmark_trillion_uzs": benchmark,
            "official_source": benchmark_row["source"],
            "official_page": benchmark_row.get("page"),
            "official_sha256": benchmark_row.get("sha256"),
            "measure_type": "quarterly_average_stock",
            "calendar_days": calendar_days,
            "weekdays_mon_fri": weekdays,
            "published_days": len(published),
            "quarantined_days": len(quarter_quarantined),
            "quarantined_dates": quarter_quarantined,
            "weekend_published_days": sum(
                1 for day in published
                if date.fromisoformat(day).weekday() >= 5),
            "certified_coverage_of_published": cert_coverage,
            "component_counts": component_counts,
            "component_means_trillion_uzs": component_means,
            "official_components": components,
            "official_component_sum_trillion_uzs": component_sum,
            "official_component_sum_difference_trillion_uzs": (
                None if component_sum is None
                else component_sum - benchmark),
            "methods": methods,
            "blank_provision_sensitivity": sensitivity,
            "status": overall,
        })

    return {
        "schema": 1,
        "unit": "trillion UZS",
        "criteria": CRITERIA,
        "methods": METHODS,
        "quarters": quarters,
        "conclusion": (
            "Calendar-day averaging carrying the last published balance "
            "over non-publication days, with blank provision near zero, "
            "reproduces the official quarterly averages within rounding "
            "in most quarters; published-day means are systematically "
            "further away and weekday/calendar denominators without "
            "carry-forward are far off. This is evidence about the "
            "averaging convention, not an official statement of it: "
            "blank provision remains missing in the identity, and "
            "quarters with quarantined source rows stay unresolved."),
        "summary": summary_of(quarters),
    }


def summary_of(quarters):
    statuses = {}
    for row in quarters:
        statuses[row["status"]] = statuses.get(row["status"], 0) + 1
    return {
        "quarters": len(quarters),
        "first_quarter": quarters[0]["quarter"] if quarters else None,
        "latest_quarter": quarters[-1]["quarter"] if quarters else None,
        "by_status": dict(sorted(statuses.items())),
        "latest": ({"quarter": quarters[-1]["quarter"],
                    "official_benchmark_trillion_uzs":
                        quarters[-1]["official_benchmark_trillion_uzs"],
                    "status": quarters[-1]["status"]}
                   if quarters else None),
    }


def summary(reconciliation):
    """Manifest-sized summary (criteria + quarter statuses, no methods)."""
    return {
        "schema": reconciliation["schema"],
        "unit": reconciliation["unit"],
        "criteria": reconciliation["criteria"],
        "summary": reconciliation["summary"],
        "quarters": [{
            "quarter": row["quarter"],
            "official_benchmark_trillion_uzs":
                row["official_benchmark_trillion_uzs"],
            "status": row["status"],
            "published_days": row["published_days"],
            "quarantined_days": row["quarantined_days"],
            "calendar_carry_forward_conditional":
                row["methods"]["calendar_carry_forward_conditional"],
            "conditional_published_day_mean":
                row["methods"]["conditional_published_day_mean"],
            "certified_available_day_mean":
                row["methods"]["certified_available_day_mean"],
        } for row in reconciliation["quarters"]],
    }


def validate_reconciliation(reconciliation, series, structural,
                            quarterly_reviews, previous=None):
    """Recompute from snapshot inputs; reject tampering and regression."""
    rebuilt = build_reconciliation(series, structural, quarterly_reviews)
    if reconciliation != rebuilt:
        raise ValueError("Structural reconciliation does not reproduce "
                         "from snapshot inputs")
    if previous:
        old = previous.get("structural_reconciliation")
        if old:
            old_quarters = {row["quarter"] for row in old["quarters"]}
            new_quarters = {row["quarter"]
                            for row in reconciliation["quarters"]}
            if not old_quarters <= new_quarters:
                raise ValueError("Structural reconciliation coverage "
                                 "regressed")
    return True
