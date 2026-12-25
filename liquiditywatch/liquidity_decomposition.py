"""B12: liquidity change decomposition.

The stock identity (B09) and its change are kept separate:

    L(t) = C(t) - R(t) + A(t) - P(t)
    dL   = dC - dR + dA - dP

Three layers are published, never merged into one bridge:

1. Quarterly-average identity change.  Official review averages give
   L, excess correspondent liquidity (C - R) and the net monetary
   policy position (A - P), so dL = d(C - R) + d(A - P) with the
   residual shown (official rounding to 0.1 trillion UZS, and any
   official inconsistency, stay visible).  Where correspondent
   balances are published, dC and -dR are split out as well.

2. Autonomous-factor flow account.  Only CBU-stated signed
   contributions (B11 ``observed_contribution``) enter: budget
   operations (total), cash circulation and the government-securities
   net impact.  Budget components (TSA/UFRD/agricultural fund) are a
   memo breakdown of the budget total and are never added to it;
   gross issuance, unsigned FX volume, gold purchases, stocks,
   valuation stocks and proxies never enter.  Autonomous injections
   change correspondent balances and therefore L itself; absorption
   and provision reshuffle liquidity between (C - R) and (A - P) and
   do not by themselves change L, so the account is compared with
   dL, not added to d(A - P).  The residual against the change in
   the quarterly-average L is published with its timing caveat:
   flows during a quarter move the end-quarter stock fully but the
   quarterly average only partly, and signed FX/gold-net flows are
   unavailable, so the account is partial by construction.

3. Certified daily endpoint change.  Between two dates where the
   B09 identity is available, dL = dC - dR + dA - dP exactly, from
   the published daily stocks.  No daily autonomous estimates are
   fabricated; blank-provision days simply cannot be endpoints.
"""
from datetime import date, timedelta
import math

FORMULA_CHANGE = "dL = dC - dR + dA - dP"
# Three official values rounded to 0.1 can leave up to 0.15 residual.
ROUNDING_RESIDUAL_TOLERANCE = 0.15

SIGNED_FACTORS = (
    "budget_operations_contribution",
    "cash_circulation_contribution",
    "government_securities_net_impact",
)
BUDGET_COMPONENTS = (
    "treasury_single_account_contribution",
    "ufrd_contribution",
    "agricultural_fund_contribution",
)
# Signed channels with no validated signed series (B11).  Listed in
# every quarter so completeness is never overstated.
UNAVAILABLE_SIGNED = (
    ("fx_interventions_signed_flow",
     "signed FX sale/purchase flow not stated; only unsigned net "
     "volume for 2025Q1-Q2"),
    ("gold_purchases_net_signed",
     "gold purchases are a gross injection flow; the offsetting FX "
     "sterilisation is not stated as a signed net contribution"),
)

ACCOUNTING_RELATIONSHIP = (
    "Autonomous signed contributions inject or drain correspondent "
    "balances and therefore change L itself, except insofar as the "
    "reserve averaging requirement R rises or falls. Absorption and "
    "provision operations reshuffle liquidity between excess "
    "correspondent balances (C - R) and the net policy position "
    "(A - P); by themselves they do not change L and must not be "
    "added to autonomous contributions. The flow account is therefore "
    "compared with dL, with the residual published.")


def _finite(value, label):
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Non-numeric decomposition input: {label}")
    return float(value)


def decompose_identity_change(start, end, official_change=None):
    """Pure dL = dC - dR + dA - dP between two stock snapshots.

    `start`/`end` map C/R/A/P to trillion-UZS outstanding stocks.
    Returns signed contributions and, when an official dL is given,
    the residual that the identity does not explain.
    """
    contributions = {}
    for role, sign in (("C", 1), ("R", -1), ("A", 1), ("P", -1)):
        if role not in start or role not in end:
            raise ValueError(f"Identity change input missing: {role}")
        contributions[role] = sign * (
            _finite(end[role], role) - _finite(start[role], role))
    total = sum(contributions.values())
    residual = None
    if official_change is not None:
        residual = _finite(official_change, "official_change") - total
    return {"contributions_trillion_uzs": contributions,
            "total_trillion_uzs": total,
            "official_change_trillion_uzs": official_change,
            "residual_trillion_uzs": residual,
            "formula": FORMULA_CHANGE}


def build_waterfall(layer, start_label, start_value, steps,
                    end_label, end_value, status, source=None,
                    method=None, completeness=None):
    """Cumulative waterfall model for one decomposition layer (B16).

    Steps are dicts with id/kind/value/status.  A step whose value is
    None is unavailable: it is never entered as zero and it breaks
    the cumulative bridge, so later cumulative levels are None.
    Steps with kind ``unavailable_memo`` are listed after the bridge
    (their effect, if any, sits inside the residual) and never enter
    the cumulative sum.  ``explained_end`` is start plus every
    available bridge step; when the bridge is complete it must match
    the published end value.
    """
    start = _finite(start_value, "waterfall start")
    end = _finite(end_value, "waterfall end")
    cumulative = start
    broken = False
    rows = []
    for step in steps:
        value = step.get("value_trillion_uzs")
        memo = step.get("kind") == "unavailable_memo"
        if value is not None:
            value = _finite(value, step.get("id", "step"))
        before = None if broken or memo else cumulative
        if memo:
            after = None
        elif value is None:
            broken = True
            after = None
        elif broken:
            after = None
        else:
            cumulative += value
            after = cumulative
        rows.append({
            "id": step["id"], "kind": step.get("kind", "contribution"),
            "value_trillion_uzs": value,
            "cumulative_before_trillion_uzs": before,
            "cumulative_after_trillion_uzs": after,
            "status": step.get("status") or
                ("unavailable" if value is None else "available"),
            "source": step.get("source"), "page": step.get("page"),
            "reason": step.get("reason"),
        })
    explained = None if broken else cumulative
    return {
        "layer": layer,
        "start": {"label": start_label, "value_trillion_uzs": start},
        "steps": rows,
        "end": {"label": end_label, "value_trillion_uzs": end},
        "change_trillion_uzs": end - start,
        "explained_end_trillion_uzs": explained,
        "bridge_complete": not broken,
        "end_difference_trillion_uzs":
            None if explained is None else end - explained,
        "status": status, "source": source, "method": method,
        "completeness": completeness,
        "unit": "trillion UZS",
    }


def daily_waterfall(stocks, start_day, end_day, source=None):
    """Exact certified-endpoint waterfall between two certified days."""
    if start_day not in stocks or end_day not in stocks:
        raise ValueError("Daily waterfall endpoint is not certified: "
                         f"{start_day} -> {end_day}")
    if end_day <= start_day:
        raise ValueError("Daily waterfall end must follow start")
    start, end = stocks[start_day], stocks[end_day]
    result = decompose_identity_change(
        start, end, official_change=end["L"] - start["L"])
    steps = [{"id": f"daily_{role}", "kind": "contribution",
              "value_trillion_uzs":
                  result["contributions_trillion_uzs"][role],
              "status": "certified_exact", "source": source}
             for role in ("C", "R", "A", "P")]
    return build_waterfall(
        "certified_daily_endpoints", start_day, start["L"], steps,
        end_day, end["L"], "certified_exact", source=source,
        method=FORMULA_CHANGE)


def autonomous_account(contributions):
    """Sum verified signed contributions with double-count guards.

    Each contribution is a B11 observation dict.  Anything that is not
    an observed contribution, a duplicate factor, or the budget total
    together with its components raises ValueError.
    """
    seen = set()
    included = []
    for obs in contributions:
        factor = obs["factor"]
        if factor in seen:
            raise ValueError(f"Duplicate autonomous contribution: {factor}")
        seen.add(factor)
        if obs.get("class") != "observed_contribution" or \
                obs.get("signed_liquidity_contribution") is None:
            raise ValueError(
                f"Non-contribution factor in signed account: {factor} "
                f"({obs.get('class')})")
        included.append({
            "factor": factor,
            "value_trillion_uzs":
                _finite(obs["signed_liquidity_contribution"], factor),
            "source": obs.get("source"), "page": obs.get("page")})
    if "budget_operations_contribution" in seen and \
            seen & set(BUDGET_COMPONENTS):
        raise ValueError(
            "Budget total and its components would double count")
    return {"contributions": included,
            "identified_total_trillion_uzs":
                sum(row["value_trillion_uzs"] for row in included)}


def _quarter_index(quarter):
    year, q = quarter.split("-Q")
    return int(year) * 4 + int(q)


def _quarter_end(quarter):
    year, q = quarter.split("-Q")
    year, q = int(year), int(q)
    return date(year + (q == 4), (q * 3) % 12 + 1, 1) - timedelta(days=1)


def _daily_stocks(series, structural):
    """Certified-date C/R/A/P in trillion UZS from published stocks."""
    maps = {}
    for name in ("correspondent", "reserve_deviation", "absorption",
                 "provision"):
        entry = series.get(f"aggregate_liquidity/daily:{name}")
        if not entry:
            raise ValueError(f"Decomposition input series missing: {name}")
        maps[name] = dict(entry["points"])
    stocks = {}
    for day, value, _status, _reasons in structural["points"]:
        if value is None:
            continue
        correspondent = maps["correspondent"].get(day)
        deviation = maps["reserve_deviation"].get(day)
        absorption = maps["absorption"].get(day)
        provision = maps["provision"].get(day)
        if None in (correspondent, deviation, absorption, provision):
            raise ValueError(
                f"Certified identity day lacks published inputs: {day}")
        stocks[day] = {
            "C": correspondent / 1000,
            "R": (correspondent - deviation) / 1000,
            "A": absorption / 1000,
            "P": provision / 1000,
            "L": value / 1000,
        }
    return stocks


def _endpoint_pair(label, start_day, end_day, stocks):
    start, end = stocks[start_day], stocks[end_day]
    result = decompose_identity_change(
        start, end, official_change=end["L"] - start["L"])
    return {
        "label": label, "start_date": start_day, "end_date": end_day,
        "calendar_days": (date.fromisoformat(end_day)
                          - date.fromisoformat(start_day)).days,
        "start_trillion_uzs": start, "end_trillion_uzs": end,
        "contributions_trillion_uzs":
            result["contributions_trillion_uzs"],
        "change_trillion_uzs": end["L"] - start["L"],
        "residual_trillion_uzs": result["residual_trillion_uzs"],
        "status": "certified_exact",
        "waterfall": daily_waterfall(stocks, start_day, end_day),
    }


def _daily_pairs(stocks, quarters):
    days = sorted(stocks)
    pairs = []
    if len(days) < 2:
        return pairs
    latest = days[-1]
    pairs.append(_endpoint_pair(
        "latest_vs_previous_certified", days[-2], latest, stocks))
    for label, horizon in (("latest_vs_certified_90d_or_earlier", 90),
                           ("latest_vs_certified_365d_or_earlier", 365)):
        cutoff = (date.fromisoformat(latest)
                  - timedelta(days=horizon)).isoformat()
        earlier = [day for day in days if day <= cutoff]
        if earlier:
            pairs.append(_endpoint_pair(label, earlier[-1], latest,
                                        stocks))
    # Last certified day of consecutive review quarters.
    last_in_quarter = {}
    for day in days:
        quarter = f"{day[:4]}-Q{(int(day[5:7]) - 1) // 3 + 1}"
        last_in_quarter[quarter] = day
    review_quarters = [row["quarter"] for row in quarters]
    for previous, current in zip(review_quarters, review_quarters[1:]):
        if _quarter_index(current) - _quarter_index(previous) != 1:
            continue
        if previous in last_in_quarter and current in last_in_quarter:
            pair = _endpoint_pair(
                f"quarter_end_certified:{previous}->{current}",
                last_in_quarter[previous], last_in_quarter[current],
                stocks)
            pair["start_days_before_quarter_end"] = (
                _quarter_end(previous)
                - date.fromisoformat(pair["start_date"])).days
            pair["end_days_before_quarter_end"] = (
                _quarter_end(current)
                - date.fromisoformat(pair["end_date"])).days
            pairs.append(pair)
    return pairs


def build_decomposition(series, structural, quarterly_reviews,
                        autonomous):
    official = {}
    for row in quarterly_reviews:
        if row["measure_type"] == "quarterly_average_stock":
            official.setdefault(row["quarter"], {})[row["indicator"]] = row
    factor_obs = {}
    for obs in autonomous.get("observations", []):
        factor_obs.setdefault(obs["period"], {})[obs["factor"]] = obs
    stocks = _daily_stocks(series, structural)
    last_certified = {}
    for day in sorted(stocks):
        quarter = f"{day[:4]}-Q{(int(day[5:7]) - 1) // 3 + 1}"
        last_certified[quarter] = day

    quarters = []
    previous = None
    for quarter in sorted(official):
        rows = official[quarter]
        if "structural_liquidity" not in rows:
            continue
        levels = {}
        for indicator, key in (
                ("structural_liquidity", "L"),
                ("excess_correspondent_liquidity", "excess_C_minus_R"),
                ("net_monetary_policy_position", "net_A_minus_P"),
                ("correspondent_balances", "C"),
                ("reserve_averaging_requirement", "R")):
            levels[key] = (rows[indicator]["value"]
                           if indicator in rows else None)
        consecutive = previous is not None and \
            _quarter_index(quarter) - _quarter_index(previous["quarter"]) == 1
        change = None
        if consecutive:
            prev = previous["levels_trillion_uzs"]
            def delta(key):
                if levels[key] is None or prev[key] is None:
                    return None
                return levels[key] - prev[key]
            d_l, d_excess, d_net = (delta("L"), delta("excess_C_minus_R"),
                                    delta("net_A_minus_P"))
            residual = None
            status = "unavailable_component"
            if None not in (d_l, d_excess, d_net):
                residual = d_l - d_excess - d_net
                status = ("exact_within_official_rounding"
                          if abs(residual) <= ROUNDING_RESIDUAL_TOLERANCE
                          else "official_inconsistency_unresolved")
            change = {
                "previous_quarter": previous["quarter"],
                "dL_trillion_uzs": d_l,
                "d_excess_C_minus_R_trillion_uzs": d_excess,
                "d_net_A_minus_P_trillion_uzs": d_net,
                "dC_trillion_uzs": delta("C"),
                "minus_dR_contribution_trillion_uzs":
                    None if delta("R") is None else -delta("R"),
                "dR_trillion_uzs": delta("R"),
                "identity_residual_trillion_uzs": residual,
                "status": status,
            }

        obs = factor_obs.get(quarter, {})
        included = [obs[factor] for factor in SIGNED_FACTORS
                    if factor in obs]
        account = autonomous_account(included)
        components = [{"factor": factor,
                       "value_trillion_uzs": obs[factor]["value"],
                       "source": obs[factor].get("source"),
                       "page": obs[factor].get("page")}
                      for factor in BUDGET_COMPONENTS if factor in obs]
        budget_total = (obs["budget_operations_contribution"]["value"]
                        if "budget_operations_contribution" in obs
                        else None)
        components_sum = (sum(row["value_trillion_uzs"]
                              for row in components)
                          if components else None)
        unavailable = [
            {"factor": factor, "reason": "not_stated_in_review"}
            for factor in SIGNED_FACTORS if factor not in obs]
        unavailable += [{"factor": factor, "reason": reason}
                        for factor, reason in UNAVAILABLE_SIGNED]
        identified = account["identified_total_trillion_uzs"]
        endpoint_change = None
        if consecutive and quarter in last_certified and \
                previous["quarter"] in last_certified:
            start_day = last_certified[previous["quarter"]]
            end_day = last_certified[quarter]
            endpoint_change = {
                "start_date": start_day, "end_date": end_day,
                "change_trillion_uzs":
                    stocks[end_day]["L"] - stocks[start_day]["L"],
                "residual_vs_identified_trillion_uzs":
                    (stocks[end_day]["L"] - stocks[start_day]["L"]
                     - identified),
                "status": "certified_endpoints_sparse",
            }
        flow_account = {
            "contributions": account["contributions"],
            "identified_total_trillion_uzs": identified,
            "budget_components_memo": components,
            "budget_components_sum_trillion_uzs": components_sum,
            "budget_total_minus_components_trillion_uzs":
                None if budget_total is None or components_sum is None
                else budget_total - components_sum,
            "unavailable_signed_factors": unavailable,
            "completeness": {
                "named_signed_factors_present": len(included),
                "named_signed_factors_expected": len(SIGNED_FACTORS),
                "share_of_named_signed": len(included) / len(SIGNED_FACTORS),
                "status": "partial_signed_coverage",
                "note": ("Signed FX and gold-net channels are "
                         "unavailable in every quarter, so the account "
                         "is never complete."),
            },
            "residual_vs_average_change_trillion_uzs":
                None if not change or change["dL_trillion_uzs"] is None
                else change["dL_trillion_uzs"] - identified,
            "certified_endpoint_change": endpoint_change,
            "status": "provisional_partial_account",
        }
        waterfalls = {}
        if change is not None:
            waterfalls["quarterly_identity"] = build_waterfall(
                "quarterly_identity", previous["quarter"],
                previous["levels_trillion_uzs"]["L"],
                [{"id": "d_excess_C_minus_R", "kind": "contribution",
                  "value_trillion_uzs":
                      change["d_excess_C_minus_R_trillion_uzs"],
                  "source": rows["structural_liquidity"]["source"],
                  "page": rows["structural_liquidity"].get("page")},
                 {"id": "d_net_A_minus_P", "kind": "contribution",
                  "value_trillion_uzs":
                      change["d_net_A_minus_P_trillion_uzs"],
                  "source": rows["structural_liquidity"]["source"],
                  "page": rows["structural_liquidity"].get("page")},
                 {"id": "identity_residual", "kind": "residual",
                  "value_trillion_uzs":
                      change["identity_residual_trillion_uzs"],
                  "status": change["status"],
                  "source": rows["structural_liquidity"]["source"],
                  "page": rows["structural_liquidity"].get("page")}],
                quarter, levels["L"], change["status"],
                source=rows["structural_liquidity"]["source"],
                method="dL = d(C-R) + d(A-P) + identity residual")
            memo = [{"id": u["factor"], "kind": "unavailable_memo",
                     "value_trillion_uzs": None,
                     "status": "unavailable", "reason": u["reason"]}
                    for u in unavailable]
            waterfalls["autonomous_account"] = build_waterfall(
                "autonomous_account", previous["quarter"],
                previous["levels_trillion_uzs"]["L"],
                [{"id": c["factor"], "kind": "contribution",
                  "value_trillion_uzs": c["value_trillion_uzs"],
                  "status": "observed_contribution",
                  "source": c.get("source"), "page": c.get("page")}
                 for c in account["contributions"]] +
                [{"id": "residual_vs_average_change",
                  "kind": "residual",
                  "value_trillion_uzs":
                      flow_account[
                          "residual_vs_average_change_trillion_uzs"],
                  "status": "provisional_partial_account"}] + memo,
                quarter, levels["L"], "provisional_partial_account",
                source=rows["structural_liquidity"]["source"],
                method=("identified signed contributions + residual "
                        "vs quarterly-average dL; unavailable signed "
                        "channels are memo items inside the residual"),
                completeness=flow_account["completeness"])
        row = {
            "quarter": quarter,
            "levels_trillion_uzs": levels,
            "official_source": rows["structural_liquidity"]["source"],
            "official_page": rows["structural_liquidity"].get("page"),
            "measure_type": "quarterly_average_stock",
            "change": change,
            "autonomous_account": flow_account,
            "waterfalls": waterfalls,
        }
        quarters.append(row)
        previous = row

    pairs = _daily_pairs(stocks, quarters)
    result = {
        "schema": 2,
        "unit": "trillion UZS",
        "formula_change": FORMULA_CHANGE,
        "method_source": structural.get("method_source"),
        "accounting_relationship": ACCOUNTING_RELATIONSHIP,
        "method_note": (
            "Quarterly-average identity change and the autonomous "
            "signed-flow account are separate layers. Flows during a "
            "quarter move the end-quarter stock fully but the "
            "quarterly average only partly, so the flow residual "
            "against the average change includes timing, unavailable "
            "signed FX/gold-net channels, reserve-requirement change "
            "and official rounding. Unavailable factors are listed, "
            "never entered as zero. Daily endpoint changes use only "
            "certified identity dates and are exact."),
        "rounding_residual_tolerance_trillion_uzs":
            ROUNDING_RESIDUAL_TOLERANCE,
        "quarters": quarters,
        "certified_daily_stocks": [
            {"date": day, **stocks[day]} for day in sorted(stocks)],
        "daily_endpoint_decompositions": pairs,
    }
    result["summary"] = summary_of(result)
    return result


def summary_of(decomposition):
    quarters = decomposition["quarters"]
    latest = quarters[-1] if quarters else None
    pairs = decomposition["daily_endpoint_decompositions"]
    return {
        "quarters": len(quarters),
        "first_quarter": quarters[0]["quarter"] if quarters else None,
        "latest_quarter": latest["quarter"] if latest else None,
        "latest": None if latest is None else {
            "quarter": latest["quarter"],
            "dL_trillion_uzs":
                (latest["change"] or {}).get("dL_trillion_uzs"),
            "identity_residual_trillion_uzs":
                (latest["change"] or {}).get(
                    "identity_residual_trillion_uzs"),
            "identity_status": (latest["change"] or {}).get("status"),
            "identified_autonomous_trillion_uzs":
                latest["autonomous_account"]
                ["identified_total_trillion_uzs"],
            "residual_vs_average_change_trillion_uzs":
                latest["autonomous_account"]
                ["residual_vs_average_change_trillion_uzs"],
            "completeness": latest["autonomous_account"]["completeness"],
        },
        "waterfall_layers": ["quarterly_identity",
                             "autonomous_account",
                             "certified_daily_endpoints"],
        "certified_daily_stocks":
            len(decomposition.get("certified_daily_stocks", [])),
        "daily_endpoint_pairs": len(pairs),
        "latest_daily_pair": pairs[0] if pairs else None,
    }


def summary(decomposition):
    """Manifest-sized summary."""
    return {"schema": decomposition["schema"],
            "unit": decomposition["unit"],
            "formula_change": decomposition["formula_change"],
            "summary": decomposition["summary"],
            "quarters": [{
                "quarter": row["quarter"],
                "dL_trillion_uzs":
                    (row["change"] or {}).get("dL_trillion_uzs"),
                "identity_residual_trillion_uzs":
                    (row["change"] or {}).get(
                        "identity_residual_trillion_uzs"),
                "identity_status": (row["change"] or {}).get("status"),
                "identified_autonomous_trillion_uzs":
                    row["autonomous_account"]
                    ["identified_total_trillion_uzs"],
                "residual_vs_average_change_trillion_uzs":
                    row["autonomous_account"]
                    ["residual_vs_average_change_trillion_uzs"],
            } for row in decomposition["quarters"]]}


def validate_decomposition(decomposition, series, structural,
                           quarterly_reviews, autonomous, previous=None):
    """Recompute from snapshot inputs; reject tampering and regression."""
    rebuilt = build_decomposition(series, structural, quarterly_reviews,
                                  autonomous)
    if decomposition != rebuilt:
        raise ValueError("Liquidity decomposition does not reproduce "
                         "from snapshot inputs")
    if previous:
        old = previous.get("liquidity_decomposition")
        if old:
            old_quarters = {row["quarter"] for row in old["quarters"]}
            new_quarters = {row["quarter"]
                            for row in decomposition["quarters"]}
            if not old_quarters <= new_quarters:
                raise ValueError("Liquidity decomposition coverage "
                                 "regressed")
    return True
