"""Indicator comparisons (B18): matched-date descriptive comparisons.

Only series already validated in the snapshot (plus the pinned RemitWatch
research input) are comparable.  Series are grouped by frequency and are
never mixed across frequencies: daily series match on exact dates,
monthly series on calendar months, quarterly series on quarters.  There
is no interpolation and no forward-fill; the two labelled exceptions are
definitionally effective rates (the policy rate and reserve-requirement
parameters are in force on every day of their interval, shown as a step,
not interpolated) and the policy monthly mean, which requires the
effective rate for every calendar day of the month.

Transforms are computed on the matched sample (periods where every
selected series is numeric): level (original units, single axis, only
when all units agree -- no dual axes), index100 (100*x/base, base =
first matched value, only when every base is positive), z-score
((x-mean)/sd, population sd over the matched sample) and standardised
min-max ((x-min)/(max-min) over the matched sample).  Pearson and
Spearman coefficients are descriptive association on matched levels,
reported with the matched count and never as causal effects; they are
not computed below eight matched observations, so seven-quarter review
comparisons show coverage without a coefficient.

Stocks, flows, turnover and outstanding balances keep their measure
class labels and are never summed or converted into each other; a
comparison across classes is descriptive co-movement only.  Corridor
bounds, inflation, the exchange rate, total bank deposits/loans and
broad monetary aggregates have no validated ingested series and stay
explicitly unavailable, never zero.
"""
import math
from collections import Counter
from datetime import date, timedelta

from liquiditywatch.autonomous_factors import FACTORS as AUTONOMOUS_FACTORS
from liquiditywatch.daily_definitions import daily_definition
from liquiditywatch.indicator_registry import NAMES as REGISTRY_NAMES

SCHEMA = 1
MIN_CORRELATION_N = 8
TRANSFORMS = ("level", "index100", "zscore", "standardised")
FORMULAS = {
    "level": "x_t in original units; single axis only when units agree",
    "index100": "100 * x_t / x_base, base = first matched value (> 0)",
    "zscore": "(x_t - mean) / sd over the matched sample, population sd",
    "standardised": "(x_t - min) / (max - min) over the matched sample",
}
DISCLAIMER = (
    "Descriptive matched-date comparison of validated series. "
    "Correlation is association, not a causal effect; trending levels "
    "can co-move without any direct link. Unavailable series stay "
    "unavailable, never zero.")
ALIGNMENT_RULES = {
    "daily": "exact calendar dates present and numeric in every series",
    "monthly": "exact calendar months; published-date stocks keyed by "
               "publication month; no interpolation or forward-fill",
    "quarterly": "exact quarters; quarterly-average, cumulative-flow "
                 "and end-period measures keep separate labels",
    "policy_daily": "effective rate on the date (interval step, "
                    "definitionally in force, not interpolated); "
                    "disputed spans are missing",
    "policy_monthly": "calendar mean only when the effective rate is "
                      "known for every day of the month",
    "missing": "blank or absent is missing, never zero; matched sample "
               "is the intersection of numeric periods",
}

# Trilingual labels for quarterly-review indicators (the registry keeps
# only the English catalogue label for these; measure type is shown
# separately and never merged into the name).
REVIEW_NAMES = {
    "structural_liquidity": ("Tarkibiy likvidlik", "Structural liquidity",
                             "Структурная ликвидность"),
    "reserve_averaging_requirement": (
        "Zaxiralarni o‘rtachalash talabi",
        "Reserve averaging requirement",
        "Требование усреднения резервов"),
    "correspondent_balances": ("Vakillik hisobvaraqlari qoldig‘i",
                               "Correspondent balances",
                               "Остатки корреспондентских счетов"),
    "excess_correspondent_liquidity": (
        "Ortiqcha korrespondent likvidlik",
        "Excess correspondent liquidity",
        "Избыточная корреспондентская ликвидность"),
    "net_monetary_policy_position": (
        "Sof pul-kredit siyosati pozitsiyasi",
        "Net monetary policy position",
        "Чистая позиция денежно-кредитной политики"),
    "main_liquidity_operations_outstanding": (
        "Asosiy likvidlik operatsiyalari qoldig‘i",
        "Main liquidity operations outstanding",
        "Остаток основных операций ликвидности"),
    "overnight_deposit_operations": (
        "Overnayt depozit operatsiyalari",
        "Overnight deposit operations",
        "Операции овернайт-депозитов"),
    "overnight_repo_operations": ("Overnayt REPO operatsiyalari",
                                  "Overnight repo operations",
                                  "Операции овернайт-РЕПО"),
    "intraday_credit": ("Kun ichidagi kredit", "Intraday credit",
                        "Внутридневной кредит"),
    "interbank_turnover_total": ("Banklararo aylanma, jami",
                                 "Interbank turnover, total",
                                 "Межбанковский оборот, всего"),
    "interbank_deposit_turnover": ("Banklararo depozitlar aylanmasi",
                                   "Interbank deposit turnover",
                                   "Оборот межбанковских депозитов"),
    "interbank_repo_turnover": ("Banklararo REPO aylanmasi",
                                "Interbank repo turnover",
                                "Оборот межбанковского РЕПО"),
    "budget_operations_liquidity_contribution": (
        "Byudjet operatsiyalari hissasi",
        "Budget operations liquidity contribution",
        "Вклад бюджетных операций в ликвидность"),
    "budget_agricultural_fund_contribution": (
        "Qishloq xo‘jaligi jamg‘armasi hissasi",
        "Agricultural fund contribution",
        "Вклад сельскохозяйственного фонда"),
    "budget_ufrd_contribution": (
        "Tiklanish va taraqqiyot jamg‘armasi hissasi",
        "UFRD contribution", "Вклад ФРРУ"),
    "budget_treasury_single_account_contribution": (
        "Yagona g‘azna hisobvarag‘i hissasi",
        "Treasury Single Account contribution",
        "Вклад единого казначейского счёта"),
    "cash_circulation_liquidity_contribution": (
        "Naqd pul muomalasi hissasi",
        "Cash circulation liquidity contribution",
        "Вклад наличного обращения в ликвидность"),
    "government_securities_net_liquidity_impact": (
        "Davlat qimmatli qog‘ozlari sof ta’siri",
        "Government securities net liquidity impact",
        "Чистое влияние государственных ценных бумаг"),
    "government_securities_outstanding": (
        "Davlat qimmatli qog‘ozlari qoldig‘i",
        "Government securities outstanding",
        "Остаток государственных ценных бумаг"),
    "government_securities_issuance": (
        "Davlat qimmatli qog‘ozlari emissiyasi",
        "Government securities issuance",
        "Эмиссия государственных ценных бумаг"),
    "budget_organization_term_deposits_placed": (
        "Byudjet tashkilotlari muddatli depozitlari",
        "Budget-organization term deposits placed",
        "Срочные депозиты бюджетных организаций"),
    "gold_purchases": ("Oltin xaridlari", "Gold purchases",
                       "Покупки золота"),
    "fx_net_interventions_volume": (
        "Valyuta intervensiyalari hajmi (sof, yo‘nalishsiz)",
        "FX net interventions volume (direction not stated)",
        "Объём чистых валютных интервенций (без направления)"),
    "overnight_share": ("Overnayt ulushi", "Overnight share",
                        "Доля овернайт"),
    "uzonia_average": ("UZONIA o‘rtachasi", "UZONIA average",
                       "Средняя UZONIA"),
    "hhi_borrow": ("HHI · jalb etish", "HHI · borrowing",
                   "HHI · привлечение"),
    "hhi_lend": ("HHI · berish", "HHI · lending", "HHI · предоставление"),
}

DERIVED_NAMES = {
    "derived:uzonia_policy_spread": (
        "UZONIA − asosiy stavka spredi", "UZONIA–policy spread",
        "Спред UZONIA к основной ставке"),
    "derived:implied_reserve_averaging_target": (
        "Zaxiralarni o‘rtachalash talabi (hisoblangan)",
        "Implied reserve averaging target",
        "Расчётное требование усреднения резервов"),
    "derived:policy_monthly_mean": (
        "Asosiy stavka, oylik kalendar o‘rtacha",
        "Policy rate, monthly calendar mean",
        "Основная ставка, среднемесячная календарная"),
}

# Explicitly unavailable: no validated ingested series.  Each entry is
# (id, names uz/en/ru, frequency it would belong to, reason en).
UNAVAILABLE = [
    ("unavailable:corridor_bounds",
     ("Foiz koridori chegaralari", "Interest-rate corridor bounds",
      "Границы процентного коридора"), "daily",
     "Corridor bounds are not in the verified snapshot; only the "
     "policy rate and the UZONIA spread are shown."),
    ("unavailable:inflation_cpi",
     ("Inflyatsiya (iste’mol narxlari)", "Inflation (consumer prices)",
      "Инфляция (потребительские цены)"), "monthly",
     "No validated monthly inflation series has been ingested."),
    ("unavailable:exchange_rate",
     ("Valyuta kursi (so‘m/dollar)", "Exchange rate (UZS per USD)",
      "Валютный курс (сум за доллар)"), "daily",
     "No validated exchange-rate series has been ingested; quarterly "
     "FX intervention volume is available without direction."),
    ("unavailable:bank_deposits_total",
     ("Bank depozitlari, jami qoldiq", "Bank deposits, total stock",
      "Депозиты банков, общий остаток"), "monthly",
     "Total bank deposits are not ingested; monthly interbank deposit "
     "outstanding is a different, narrower stock."),
    ("unavailable:bank_loans_total",
     ("Bank kreditlari, jami qoldiq", "Bank loans, total stock",
      "Кредиты банков, общий остаток"), "monthly",
     "No validated bank-loan stock series has been ingested."),
    ("unavailable:monetary_aggregates_broad",
     ("Pul agregatlari (M1/M2)", "Broad monetary aggregates (M1/M2)",
      "Денежные агрегаты (M1/M2)"), "monthly",
     "Only the monetary base stock is ingested; M1/M2 are not."),
    ("unavailable:fx_interventions_signed",
     ("Valyuta intervensiyalari (ishorali)",
      "FX interventions, signed flow",
      "Валютные интервенции со знаком"), "quarterly",
     "CBU states net intervention volume without sale/purchase "
     "direction in the extracted reviews."),
    ("unavailable:government_spending_gross",
     ("Davlat xarajatlari (yalpi)", "Government spending (gross)",
      "Государственные расходы (валовые)"), "quarterly",
     "Gross spending is not assumed to create bank liquidity; the "
     "stated budget-operations contribution is available instead."),
]

REASONS_I18N = {
    "unavailable:corridor_bounds": ("Foiz koridori chegaralari tekshirilgan nusxada yo‘q; faqat asosiy stavka va UZONIA spredi ko‘rsatilgan.",
     "Границы процентного коридора отсутствуют в проверенном снимке; показаны только основная ставка и спред UZONIA."),
    "unavailable:inflation_cpi": ("Tekshirilgan oylik inflyatsiya qatori kiritilmagan.",
     "Проверенный ежемесячный ряд инфляции не загружен."),
    "unavailable:exchange_rate": ("Tekshirilgan valyuta kursi qatori kiritilmagan; choraklik intervensiya hajmi yo‘nalishsiz mavjud.",
     "Проверенный ряд валютного курса не загружен; квартальный объём интервенций доступен без направления."),
    "unavailable:bank_deposits_total": ("Bank depozitlarining jami qoldig‘i kiritilmagan; oylik banklararo depozit qoldig‘i torroq, boshqa qoldiq.",
     "Общий остаток депозитов банков не загружен; ежемесячный остаток межбанковских депозитов — другой, более узкий остаток."),
    "unavailable:bank_loans_total": ("Tekshirilgan bank kreditlari qoldig‘i qatori kiritilmagan.",
     "Проверенный ряд остатка банковских кредитов не загружен."),
    "unavailable:monetary_aggregates_broad": ("Faqat pul bazasi qoldig‘i kiritilgan; M1/M2 mavjud emas.",
     "Загружен только остаток денежной базы; M1/M2 отсутствуют."),
    "unavailable:fx_interventions_signed": ("MB sof intervensiya hajmini sotish/xarid yo‘nalishisiz e’lon qiladi.",
     "ЦБ публикует объём чистых интервенций без направления продажи/покупки."),
    "unavailable:government_spending_gross": ("Yalpi xarajatlar bank likvidligini yaratadi deb olinmaydi; e’lon qilingan byudjet hissasi mavjud.",
     "Валовые расходы не считаются создающими банковскую ликвидность; доступен заявленный вклад бюджетных операций."),
}

DEFAULTS = {
    "daily": (["derived:structural_liquidity", "uzonia/daily:rate",
               "policy"], "index100"),
    "monthly": (["factor:monetary_base_stock",
                 "factor:currency_in_circulation_stock", "remittances"],
                "index100"),
    "quarterly": (["review:structural_liquidity:"
                   "quarterly_average_stock",
                   "review:interbank_turnover_total:"
                   "cumulative_quarterly_flow", "borrow_top3"],
                  "index100"),
}

FACTOR_NAMES = {row[0]: row[1] for row in AUTONOMOUS_FACTORS}
FACTOR_META = {row[0]: row for row in AUTONOMOUS_FACTORS}


def _names(identifier):
    if identifier in DERIVED_NAMES:
        uz, en, ru = DERIVED_NAMES[identifier]
    elif identifier.startswith("factor:"):
        uz, en, ru = FACTOR_NAMES[identifier.split(":", 1)[1]]
    elif identifier in REGISTRY_NAMES:
        uz, en, ru = REGISTRY_NAMES[identifier]
        uz = uz or en
        ru = ru or en
    else:
        uz = en = ru = identifier
    return {"uz": uz, "en": en, "ru": ru}


def _entry(identifier, frequency, unit, measure_type, measure_class,
           extraction, source=None):
    return {
        "id": identifier, "names": _names(identifier),
        "frequency": frequency, "unit": unit,
        "measure_type": measure_type, "measure_class": measure_class,
        "extraction": extraction, "source": source,
        "status": "available",
    }


def catalogue(data, research=None):
    """Comparable-series catalogue metadata (no point values stored)."""
    entries = []
    series = data.get("series", {})
    for key in sorted(series):
        if key.startswith("historical/monthly:"):
            measure = {
                "turnover_bn_uzs": ("monthly_turnover_flow", "flow",
                                    "billion UZS"),
                "outstanding_bn_uzs": ("monthly_outstanding_stock",
                                       "stock", "billion UZS"),
                "weighted_rate_percent": ("monthly_weighted_rate",
                                          "rate", "percent"),
            }[key.split(":", 1)[1]]
            entries.append(_entry(
                key, "monthly", measure[2], measure[0], measure[1],
                {"kind": "series", "key": key},
                series[key].get("source")))
            continue
        definition = daily_definition(key)
        if definition is None:
            continue
        entries.append(_entry(
            key, "daily", definition["unit"], definition["measure_type"],
            definition["stock_flow"], {"kind": "series", "key": key},
            series[key].get("source")))
    if (data.get("structural_liquidity") or {}).get("points"):
        entries.append(_entry(
            "derived:structural_liquidity", "daily", "billion UZS",
            "derived_daily_stock", "stock", {"kind": "structural"},
            data["structural_liquidity"].get("method_source")))
    if "uzonia/daily:rate" in series and data.get("policy"):
        entries.append(_entry(
            "derived:uzonia_policy_spread", "daily",
            "percentage points", "derived_daily_spread", "rate",
            {"kind": "spread"}, series["uzonia/daily:rate"].get("source")))
    if ("aggregate_liquidity/daily:correspondent" in series
            and "aggregate_liquidity/daily:reserve_deviation" in series):
        entries.append(_entry(
            "derived:implied_reserve_averaging_target", "daily",
            "billion UZS", "derived_daily_stock", "stock",
            {"kind": "implied_reserve"},
            series["aggregate_liquidity/daily:correspondent"]
            .get("source")))
    policy = data.get("policy") or {}
    if policy.get("intervals"):
        entries.append(_entry(
            "policy", "daily", "percent", "effective_rate_interval",
            "rate", {"kind": "policy_daily"}, policy.get("source")))
        entries.append(_entry(
            "derived:policy_monthly_mean", "monthly", "percent",
            "monthly_calendar_mean_rate", "rate",
            {"kind": "policy_monthly"}, policy.get("source")))
    if research and (research.get("remittances") or {}).get("rows"):
        rem = research["remittances"]
        entries.append(_entry(
            "remittances", "monthly", rem["unit"], "monthly_flow",
            "flow", {"kind": "remittances"}, rem.get("project_url")))
    autonomous = data.get("autonomous_factors") or {}
    observed = {o["factor"] for o in autonomous.get("observations", [])}
    for factor in autonomous.get("factors", []):
        fid = factor["id"]
        if fid not in observed:
            continue
        if factor["frequency"] == "monthly":
            entries.append(_entry(
                f"factor:{fid}", "monthly", factor["unit"],
                factor["measure_type"], factor["class"],
                {"kind": "factor_monthly", "factor": fid}))
        elif factor["frequency"] == "interval":
            entries.append(_entry(
                f"factor:{fid}", "daily", factor["unit"],
                factor["measure_type"], "parameter",
                {"kind": "factor_interval_daily", "factor": fid}))
        # Quarterly factors duplicate quarterly-review values with sign
        # and class labels (B11); the review layer is the comparison
        # source so the same number is never offered twice.
    for key in ("borrow_top3", "lend_top3"):
        if data.get("concentration"):
            entries.append(_entry(
                key, "quarterly", "percent", "quarterly_average_share",
                "share", {"kind": "concentration", "key": key},
                data["concentration"][-1].get("source")))
    review_groups = {}
    for row in data.get("quarterly_reviews", []):
        if row["indicator"].startswith("concentration_"):
            continue  # reviewed concentration CSV is canonical
        review_groups.setdefault(
            (row["indicator"], row["measure_type"]), []).append(row)
    for (indicator, measure), rows in sorted(review_groups.items()):
        if "stock" in measure or "balance" in measure \
                or "outstanding" in measure:
            measure_class = "stock"
        elif "share" in measure:
            measure_class = "share"
        elif "flow" in measure or "volume" in measure:
            measure_class = "flow"
        elif "rate" in measure:
            measure_class = "rate"
        else:
            measure_class = "index"
        entry = _entry(
            f"review:{indicator}:{measure}", "quarterly",
            rows[-1]["unit"], measure, measure_class,
            {"kind": "review", "indicator": indicator,
             "measure_type": measure}, rows[-1].get("source"))
        if indicator in REVIEW_NAMES:
            uz, en, ru = REVIEW_NAMES[indicator]
            entry["names"] = {"uz": uz, "en": en, "ru": ru}
        entries.append(entry)
    entries.sort(key=lambda e: (e["frequency"], e["id"]))
    return entries


def _daily_horizon(data):
    lasts = [s["points"][-1][0] for s in data.get("series", {}).values()
             if s.get("points")]
    return max(lasts) if lasts else None


def _expand_intervals(intervals, horizon=None):
    points = {}
    for start, end, value in intervals:
        first = date.fromisoformat(start)
        last = date.fromisoformat(end) if end else (
            date.fromisoformat(horizon) if horizon else first)
        day = first
        while day <= last:
            points[day.isoformat()] = value
            day += timedelta(days=1)
    return points


def extract(data, research, entry):
    """Numeric period -> value map for one catalogue entry."""
    kind = entry["extraction"]["kind"]
    series = data.get("series", {})
    if kind == "series":
        key = entry["extraction"]["key"]
        monthly = key.startswith("historical/monthly:")
        return {p[:7] if monthly else p: v
                for p, v in series.get(key, {}).get("points", [])
                if isinstance(v, (int, float)) and math.isfinite(v)}
    if kind == "structural":
        return {p: v for p, v, *_ in
                (data.get("structural_liquidity") or {}).get("points", [])
                if isinstance(v, (int, float)) and math.isfinite(v)}
    if kind == "policy_daily":
        return _expand_intervals(
            (data.get("policy") or {}).get("intervals", []))
    if kind == "policy_monthly":
        daily = _expand_intervals(
            (data.get("policy") or {}).get("intervals", []))
        by_month = {}
        for day, value in daily.items():
            by_month.setdefault(day[:7], []).append(value)
        out = {}
        for month, values in by_month.items():
            year, mon = int(month[:4]), int(month[5:7])
            days = (date(year + mon // 12, mon % 12 + 1, 1)
                    - date(year, mon, 1)).days
            if len(values) == days:
                out[month] = sum(values) / len(values)
        return out
    if kind == "spread":
        policy = _expand_intervals(
            (data.get("policy") or {}).get("intervals", []))
        return {p: v - policy[p] for p, v in
                series.get("uzonia/daily:rate", {}).get("points", [])
                if isinstance(v, (int, float)) and p in policy}
    if kind == "implied_reserve":
        corr = dict(series.get(
            "aggregate_liquidity/daily:correspondent", {})
            .get("points", []))
        dev = dict(series.get(
            "aggregate_liquidity/daily:reserve_deviation", {})
            .get("points", []))
        return {p: corr[p] - dev[p] for p in corr.keys() & dev.keys()
                if isinstance(corr[p], (int, float))
                and isinstance(dev[p], (int, float))}
    if kind == "remittances":
        rem = (research or {}).get("remittances") or {}
        return {row["period"]: row["usd_million"]
                for row in rem.get("rows", [])}
    if kind == "factor_monthly":
        fid = entry["extraction"]["factor"]
        return {o["period"][:7]: o["value"] for o in
                (data.get("autonomous_factors") or {})
                .get("observations", [])
                if o["factor"] == fid
                and isinstance(o["value"], (int, float))}
    if kind == "factor_interval_daily":
        fid = entry["extraction"]["factor"]
        rows = sorted(
            (o for o in (data.get("autonomous_factors") or {})
             .get("observations", []) if o["factor"] == fid),
            key=lambda o: o["period"])
        intervals = []
        for index, row in enumerate(rows):
            end = row.get("end")
            if end is None and index + 1 < len(rows):
                end = (date.fromisoformat(rows[index + 1]["period"])
                       - timedelta(days=1)).isoformat()
            intervals.append([row["period"], end, row["value"]])
        return _expand_intervals(intervals, horizon=_daily_horizon(data))
    if kind == "concentration":
        key = entry["extraction"]["key"]
        return {row["quarter"]: row[key]
                for row in data.get("concentration", [])
                if isinstance(row.get(key), (int, float))}
    if kind == "review":
        indicator = entry["extraction"]["indicator"]
        measure = entry["extraction"]["measure_type"]
        return {row["quarter"]: row["value"]
                for row in data.get("quarterly_reviews", [])
                if row["indicator"] == indicator
                and row["measure_type"] == measure
                and isinstance(row["value"], (int, float))}
    raise ValueError(f"Unknown comparison extraction: {kind}")


def _mean(values):
    return sum(values) / len(values)


def _pearson(xs, ys):
    n = len(xs)
    if n < MIN_CORRELATION_N:
        return None
    mx, my = _mean(xs), _mean(ys)
    xx = sum((x - mx) ** 2 for x in xs)
    yy = sum((y - my) ** 2 for y in ys)
    if xx <= 0 or yy <= 0:
        return None
    xy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return max(-1.0, min(1.0, xy / math.sqrt(xx * yy)))


def _ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) \
                and values[order[j + 1]] == values[order[i]]:
            j += 1
        average = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = average
        i = j + 1
    return ranks


def compare(maps, transform="index100"):
    """Matched-date comparison of 2-4 period->value maps.

    Returns matched periods, per-series coverage and transform
    parameters, transformed values (or an explicit unavailable status)
    and pairwise Pearson/Spearman association with matched counts.
    """
    if transform not in TRANSFORMS:
        raise ValueError(f"Unknown comparison transform: {transform}")
    if not 2 <= len(maps) <= 4:
        raise ValueError("Comparisons select two to four series")
    matched = sorted(set.intersection(*(set(m) for m in maps)))
    columns = [[m[p] for p in matched] for m in maps]
    parameters, status = [], "available"
    transformed = None
    if not matched:
        status = "no_matched_periods"
    elif transform == "level":
        transformed = columns
        parameters = [{} for _ in maps]
    elif transform == "index100":
        bases = [column[0] for column in columns]
        if any(base <= 0 for base in bases):
            status = "index_base_not_positive"
            parameters = [{"base_period": matched[0], "base": base}
                          for base in bases]
        else:
            transformed = [[100 * v / base for v in column]
                           for column, base in zip(columns, bases)]
            parameters = [{"base_period": matched[0], "base": base}
                          for base in bases]
    elif transform == "zscore":
        for column in columns:
            mean = _mean(column)
            sd = math.sqrt(_mean([(v - mean) ** 2 for v in column]))
            parameters.append({"mean": mean, "sd_population": sd})
        if any(p["sd_population"] <= 0 for p in parameters):
            status = "zero_variance"
        else:
            transformed = [[(v - p["mean"]) / p["sd_population"]
                            for v in column]
                           for column, p in zip(columns, parameters)]
    else:  # standardised min-max
        for column in columns:
            parameters.append({"min": min(column), "max": max(column)})
        if any(p["max"] <= p["min"] for p in parameters):
            status = "zero_variance"
        else:
            transformed = [[(v - p["min"]) / (p["max"] - p["min"])
                            for v in column]
                           for column, p in zip(columns, parameters)]
    pairs = []
    for i in range(len(maps)):
        for j in range(i + 1, len(maps)):
            pearson = _pearson(columns[i], columns[j])
            spearman = _pearson(_ranks(columns[i]), _ranks(columns[j])) \
                if len(matched) >= MIN_CORRELATION_N else None
            pairs.append({
                "a": i, "b": j, "n": len(matched),
                "pearson": round(pearson, 6) if pearson is not None
                else None,
                "spearman": round(spearman, 6) if spearman is not None
                else None,
                "status": ("association_descriptive"
                           if pearson is not None else
                           "insufficient_matched_observations"
                           if len(matched) < MIN_CORRELATION_N
                           else "zero_variance"),
            })
    return {
        "transform": transform, "formula": FORMULAS[transform],
        "status": status, "matched_periods": matched,
        "matched_n": len(matched),
        "first": matched[0] if matched else None,
        "last": matched[-1] if matched else None,
        "coverage": [{
            "numeric": len(m), "matched": len(matched),
            "matched_share_of_numeric": (
                round(len(matched) / len(m), 6) if m else None),
        } for m in maps],
        "parameters": parameters,
        "values": columns,
        "transformed": transformed,
        "pairs": pairs,
    }


def build_comparisons(data, research=None):
    entries = catalogue(data, research)
    by_id = {entry["id"]: entry for entry in entries}
    for entry in entries:
        entry["step_series"] = entry["extraction"]["kind"] in (
            "policy_daily", "factor_interval_daily")
        points = extract(data, research, entry)
        periods = sorted(points)
        entry["coverage"] = {
            "first": periods[0] if periods else None,
            "last": periods[-1] if periods else None,
            "numeric": len(periods),
        }
        if not periods:
            entry["status"] = "unavailable_no_numeric_observations"
    defaults = {}
    for frequency, (ids, transform) in DEFAULTS.items():
        if all(i in by_id and by_id[i]["status"] == "available"
               for i in ids):
            result = compare(
                [extract(data, research, by_id[i]) for i in ids],
                transform)
            defaults[frequency] = {
                "series": ids, "transform": transform,
                "status": result["status"],
                "matched_n": result["matched_n"],
                "first": result["first"], "last": result["last"],
                "parameters": result["parameters"],
                "pairs": [{**pair, "a": ids[pair["a"]],
                           "b": ids[pair["b"]]}
                          for pair in result["pairs"]],
                "coverage": result["coverage"],
            }
        else:
            defaults[frequency] = {
                "series": ids, "transform": transform,
                "status": "unavailable_default_series_missing",
                "matched_n": 0, "first": None, "last": None,
                "parameters": [], "pairs": [], "coverage": [],
            }
    unavailable = [{
        "id": identifier,
        "names": {"uz": names[0], "en": names[1], "ru": names[2]},
        "frequency": frequency, "status": "unavailable",
        "reason": {"uz": REASONS_I18N[identifier][0], "en": reason,
                   "ru": REASONS_I18N[identifier][1]},
    } for identifier, names, frequency, reason in UNAVAILABLE]
    available = [e for e in entries if e["status"] == "available"]
    result = {
        "schema": SCHEMA,
        "indicator_id": "derived:indicator_comparisons",
        "classification": "descriptive_matched_date_comparison",
        "disclaimer": DISCLAIMER,
        "alignment_rules": ALIGNMENT_RULES,
        "transforms": [{"id": t, "formula": FORMULAS[t]}
                       for t in TRANSFORMS],
        "min_correlation_n": MIN_CORRELATION_N,
        "correlation_basis": "matched levels; Pearson/Spearman are "
                             "invariant to the positive linear "
                             "transforms offered here",
        "series": entries,
        "unavailable": unavailable,
        "defaults": defaults,
    }
    result["summary"] = {
        "series_available": len(available),
        "by_frequency": dict(sorted(Counter(
            e["frequency"] for e in available).items())),
        "unavailable": len(unavailable),
        "transforms": list(TRANSFORMS),
        "min_correlation_n": MIN_CORRELATION_N,
        "default_matched_n": {frequency: defaults[frequency]
                              ["matched_n"] for frequency in DEFAULTS},
    }
    return result


def summary(comparisons):
    return comparisons["summary"]


def validate_comparisons(comparisons, data, research=None,
                         previous=None):
    if comparisons.get("schema") != SCHEMA:
        raise ValueError("Indicator comparison schema mismatch")
    if comparisons.get("classification") != \
            "descriptive_matched_date_comparison":
        raise ValueError("Comparisons must stay descriptive")
    if "association, not a causal effect" not in \
            comparisons.get("disclaimer", ""):
        raise ValueError("Comparison association disclaimer missing")
    rebuilt = build_comparisons(data, research)
    if comparisons != rebuilt:
        raise ValueError("Comparisons do not recompute from snapshot")
    for row in comparisons["unavailable"]:
        if row["status"] != "unavailable" or not all(
                (row.get("reason") or {}).get(lang)
                for lang in ("uz", "en", "ru")):
            raise ValueError(f"Unavailable series unlabelled: {row['id']}")
    for frequency, default in comparisons["defaults"].items():
        for pair in default["pairs"]:
            if pair["n"] < MIN_CORRELATION_N and (
                    pair["pearson"] is not None
                    or pair["spearman"] is not None):
                raise ValueError(
                    f"Correlation below minimum n: {frequency}")
        if default["transform"] == "index100" \
                and default["status"] == "available":
            if any(p.get("base", 0) <= 0
                   for p in default["parameters"]):
                raise ValueError(
                    f"Index comparison with non-positive base: "
                    f"{frequency}")
    if previous:
        old_ids = {e["id"] for e in previous.get("series", [])
                   if e.get("status") == "available"}
        new_ids = {e["id"] for e in comparisons["series"]
                   if e["status"] == "available"}
        if not old_ids <= new_ids:
            raise ValueError("Comparison series coverage regressed")
    return True
