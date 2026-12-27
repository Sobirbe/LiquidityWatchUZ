"""Programme 6.0 — Weekly Monetary Brief, divergences, cycle panels.

Built deterministically from the verified snapshot (including the
Programme 5.0 section).  Design rules, from the critical Markets-in-Vitro
review: individual cycle panels only, **no composite score** and no
risk-on/risk-off labels; divergence flags are transparent rules showing
both series, periods, thresholds and threshold sensitivity; the brief is
dated from the latest observation (never wall-clock), archived in the
snapshot, and every claim is accounting/observed description, never
causal.  Daily structural-liquidity momentum is never computed from the
sparse certified series (blank provision is unavailable, not zero);
liquidity momentum uses official quarterly-average benchmarks, daily
components are labelled as components.
"""
import hashlib
import json
from datetime import date, timedelta

from liquiditywatch.programme5 import build_programme5

ARCHIVE_CAP = 26


def _fmt(v, d=2):
    return "—" if v is None else f"{v:,.{d}f}"


def _signed(v, d=2):
    return "—" if v is None else ("+" if v > 0 else "") + f"{v:,.{d}f}"


def _points(data, key):
    return [(d, v) for d, v in
            data.get("series", {}).get(key, {}).get("points", [])
            if isinstance(v, (int, float))]


def _quarters(data):
    return data.get("structural_reconciliation", {}).get("quarters") or []


def _dollarization_series(data):
    rows = (data.get("monthly_tables") or {}).get("rows") or []
    out = []
    for r in rows:
        denom = (r.get("m2_bn_uzs") or 0) - (r.get("m0_bn_uzs") or 0)
        if denom > 0 and r.get("fx_deposits_bn_uzs") is not None:
            out.append((r["date"],
                        round(r["fx_deposits_bn_uzs"] / denom * 100, 4)))
    return out


def _bank_yoy(data, field, back=0):
    rows = (data.get("bank_survey") or {}).get("rows") or []
    i = len(rows) - 1 - back
    if i - 12 < 0:
        return None
    return round((rows[i][field] / rows[i - 12][field] - 1) * 100, 4)


# ---------------------------------------------------------------- dimensions
def dimensions(data, p5):
    q = _quarters(data)
    corr = (p5.get("corridor") or {}).get("latest") or {}
    bank = p5.get("bank_depth") or {}
    conc = (data.get("concentration") or [{}])[-1]
    pub = [f for f in (data.get("forecast_publication") or {})
           .get("forecasts", []) if f.get("status") == "published"]
    uz_f = next((f for f in pub if f["id"] == "uzonia/daily:rate"
                 and f["horizon"] == "30d"), None)
    level = q[-1]["official_benchmark_trillion_uzs"] if q else None
    mom = (round(level - q[-2]["official_benchmark_trillion_uzs"], 4)
           if len(q) >= 2 else None)
    accel = (round(mom - (q[-2]["official_benchmark_trillion_uzs"]
                           - q[-3]["official_benchmark_trillion_uzs"]), 4)
             if len(q) >= 3 and mom is not None else None)
    spread = (round(corr["uzonia_percent"] - corr["policy_percent"], 4)
              if corr else None)
    return [
        {"id": "level", "value": level, "unit": "trillion UZS",
         "period": q[-1]["quarter"] if q else None,
         "basis": "official quarterly-average structural liquidity"},
        {"id": "momentum", "value": mom, "unit": "trillion UZS",
         "period": q[-1]["quarter"] if q else None,
         "acceleration": accel,
         "basis": "change in official quarterly average vs previous "
                  "quarter; daily certified series is sparse (blank "
                  "provision unavailable) and is not differenced"},
        {"id": "price", "value": spread, "unit": "pp",
         "period": corr.get("date"),
         "corridor_position": corr.get("position"),
         "basis": "UZONIA minus policy rate; corridor position 0-1"},
        {"id": "distribution", "value": conc.get("borrow_top3"),
         "unit": "percent", "period": conc.get("quarter"),
         "lend_top3": conc.get("lend_top3"),
         "basis": "top-3 bank share of interbank borrowing (official "
                  "review)"},
        {"id": "effectiveness", "value": bank.get("claims_to_deposits"),
         "unit": "ratio", "period": bank.get("date"),
         "claims_yoy_percent": bank.get("claims_yoy_percent"),
         "deposits_yoy_percent": bank.get("deposits_yoy_percent"),
         "basis": "commercial-bank claims on other sectors (loans and "
                  "other financial claims) per unit of deposits"},
        {"id": "outlook", "value": (round(uz_f["central"], 4)
                                    if uz_f else None),
         "unit": "percent", "period": (uz_f or {}).get(
             "estimated_target_date"),
         "published_cells": len(pub),
         "basis": "validated benchmark projection for UZONIA 30d; model "
                  "projection, not official"},
    ]


# ---------------------------------------------------------------- divergences
def _flag(rule_id, status, evidence, thresholds, sensitivity, text):
    return {"id": rule_id, "status": status, "evidence": evidence,
            "thresholds": thresholds, "sensitivity": sensitivity,
            "text": text}


def divergences(data, p5):
    out = []
    q = _quarters(data)
    bank = p5.get("bank_depth") or {}
    real = p5.get("real_policy_rate") or {}
    corr = (p5.get("corridor") or {}).get("latest") or {}

    # 1. Liquidity expanding while claims growth decelerates.
    l_change = (round(q[-1]["official_benchmark_trillion_uzs"]
                      - q[-2]["official_benchmark_trillion_uzs"], 4)
                if len(q) >= 2 else None)
    claims_now = _bank_yoy(data, "claims_other_sectors_bn_uzs")
    claims_3m = _bank_yoy(data, "claims_other_sectors_bn_uzs", back=3)
    decel = (round(claims_now - claims_3m, 4)
             if claims_now is not None and claims_3m is not None else None)
    def rule1(lt, dt):
        if l_change is None or decel is None:
            return "indeterminate"
        return "flagged" if l_change >= lt and decel <= -dt else "not_flagged"
    out.append(_flag(
        "liquidity_vs_claims", rule1(5.0, 2.0),
        {"series_a": "official quarterly-average structural liquidity "
                     "change, trillion UZS",
         "value_a": l_change, "period_a": q[-1]["quarter"] if q else None,
         "series_b": "claims year-on-year growth change vs 3 months "
                     "earlier, pp", "value_b": decel,
         "period_b": bank.get("date")},
        {"liquidity_change_min_trillion_uzs": 5.0,
         "claims_deceleration_min_pp": 2.0},
        {"half_thresholds": rule1(2.5, 1.0),
         "double_thresholds": rule1(10.0, 4.0)},
        {"en": f"Liquidity {_signed(l_change,1)} trillion UZS in the "
               f"latest quarter against claims-growth change "
               f"{_signed(decel,1)} pp over three months.",
         "uz": f"Likvidlik so‘nggi chorakda {_signed(l_change,1)} trln "
               f"so‘mga o‘zgardi; talablar o‘sish sur’ati uch oyda "
               f"{_signed(decel,1)} f.b.ga o‘zgardi.",
         "ru": f"Ликвидность {_signed(l_change,1)} трлн сум за квартал "
               f"при изменении роста требований {_signed(decel,1)} п.п. "
               f"за три месяца."}))

    # 2. Deposits growing while dollarization rises.
    doll = _dollarization_series(data)
    doll_change = (round(doll[-1][1] - doll[-13][1], 4)
                   if len(doll) >= 13 else None)
    dep_yoy = bank.get("deposits_yoy_percent")
    def rule2(dt):
        if doll_change is None or dep_yoy is None:
            return "indeterminate"
        return ("flagged" if dep_yoy > 0 and doll_change >= dt
                else "not_flagged")
    out.append(_flag(
        "deposits_vs_dollarization", rule2(0.5),
        {"series_a": "deposits year-on-year growth, percent",
         "value_a": dep_yoy, "period_a": bank.get("date"),
         "series_b": "deposit dollarization change over 12 months, pp",
         "value_b": doll_change,
         "period_b": doll[-1][0] if doll else None},
        {"dollarization_rise_min_pp": 0.5},
        {"half_thresholds": rule2(0.25), "double_thresholds": rule2(1.0)},
        {"en": f"Deposits {_signed(dep_yoy,1)}% year on year; deposit "
               f"dollarization {_signed(doll_change,2)} pp over 12 months "
               f"to {_fmt(doll[-1][1],1) if doll else '—'}%.",
         "uz": f"Depozitlar yillik o‘sishi {_fmt(dep_yoy,1)} foizni "
               f"tashkil etdi; depozitlar dollarlashuvi 12 oyda "
               f"{_signed(doll_change,2)} f.b.ga o‘zgarib, "
               f"{_fmt(doll[-1][1],1) if doll else '—'} foiz bo‘ldi.",
         "ru": f"Депозиты {_signed(dep_yoy,1)}% год к году; "
               f"долларизация депозитов {_signed(doll_change,2)} п.п. за "
               f"12 месяцев, до {_fmt(doll[-1][1],1) if doll else '—'}%."}))

    # 3. Tight ex-post real rate while inflation rises.
    cpi_rows = (data.get("cpi") or {}).get("rows") or []
    infl_change = (round(cpi_rows[-1]["inflation_yoy_percent"]
                         - cpi_rows[-4]["inflation_yoy_percent"], 4)
                   if len(cpi_rows) >= 4 else None)
    real_rate = real.get("real_policy_rate_pp")
    def rule3(rt):
        if real_rate is None or infl_change is None:
            return "indeterminate"
        return ("flagged" if real_rate >= rt and infl_change > 0
                else "not_flagged")
    out.append(_flag(
        "real_rate_vs_inflation", rule3(3.0),
        {"series_a": "ex-post real policy rate, pp", "value_a": real_rate,
         "period_a": real.get("month"),
         "series_b": "CPI inflation change over 3 months, pp",
         "value_b": infl_change, "period_b": real.get("month")},
        {"real_rate_min_pp": 3.0},
        {"half_thresholds": rule3(1.5), "double_thresholds": rule3(6.0)},
        {"en": f"Ex-post real policy rate {_fmt(real_rate,1)} pp with "
               f"inflation {_signed(infl_change,1)} pp over three months.",
         "uz": f"Amalga oshgan inflyatsiya asosidagi (ex-post) real "
               f"asosiy stavka {_fmt(real_rate,1)} f.b.ni tashkil etdi, "
               f"inflyatsiya esa uch oyda {_signed(infl_change,1)} f.b.ga "
               f"o‘zgardi.",
         "ru": f"Реальная ставка ex-post {_fmt(real_rate,1)} п.п. при "
               f"изменении инфляции {_signed(infl_change,1)} п.п. за три "
               f"месяца."}))

    # 4. Large excess reserves alongside positive funding pressure.
    excess = _points(data, "aggregate_liquidity/daily:reserve_deviation")
    excess_tn = round(excess[-1][1] / 1000, 4) if excess else None
    spread = (round(corr["uzonia_percent"] - corr["policy_percent"], 4)
              if corr else None)
    def rule4(et):
        if excess_tn is None or spread is None:
            return "indeterminate"
        return ("flagged" if excess_tn >= et and spread > 0
                else "not_flagged")
    out.append(_flag(
        "excess_vs_funding_pressure", rule4(5.0),
        {"series_a": "reserve deviation (excess), trillion UZS",
         "value_a": excess_tn,
         "period_a": excess[-1][0] if excess else None,
         "series_b": "UZONIA minus policy rate, pp", "value_b": spread,
         "period_b": corr.get("date")},
        {"excess_min_trillion_uzs": 5.0},
        {"half_thresholds": rule4(2.5), "double_thresholds": rule4(10.0)},
        {"en": f"Excess reserves {_fmt(excess_tn,1)} trillion UZS with "
               f"funding spread {_signed(spread)} pp.",
         "uz": f"Ortiqcha zaxiralar {_fmt(excess_tn,1)} trln so‘mni "
               f"tashkil etdi, UZONIA stavkasining asosiy stavkadan farqi "
               f"{_signed(spread)} f.b. bo‘ldi.",
         "ru": f"Избыточные резервы {_fmt(excess_tn,1)} трлн сум при "
               f"спреде финансирования {_signed(spread)} п.п."}))

    # 5. Deposits growing much faster than claims (effectiveness gap).
    gap = (round(bank["deposits_yoy_percent"] - bank["claims_yoy_percent"], 4)
           if bank.get("deposits_yoy_percent") is not None
           and bank.get("claims_yoy_percent") is not None else None)
    def rule5(gt):
        if gap is None:
            return "indeterminate"
        return "flagged" if gap >= gt else "not_flagged"
    out.append(_flag(
        "deposits_claims_growth_gap", rule5(10.0),
        {"series_a": "deposits minus claims year-on-year growth, pp",
         "value_a": gap, "period_a": bank.get("date"),
         "series_b": "claims/deposits ratio",
         "value_b": bank.get("claims_to_deposits"),
         "period_b": bank.get("date")},
        {"growth_gap_min_pp": 10.0},
        {"half_thresholds": rule5(5.0), "double_thresholds": rule5(20.0)},
        {"en": f"Deposit growth exceeds claims growth by "
               f"{_fmt(gap,1)} pp year on year.",
         "uz": f"Depozitlar o‘sish sur’ati talablarnikidan yillik "
               f"hisobda {_fmt(gap,1)} f.b.ga yuqori bo‘ldi.",
         "ru": f"Рост депозитов превышает рост требований на "
               f"{_fmt(gap,1)} п.п. год к году."}))

    # 6. UZONIA near a corridor edge.
    pos = corr.get("position")
    def rule6(edge):
        if pos is None:
            return "indeterminate"
        return "flagged" if pos <= edge or pos >= 1 - edge else "not_flagged"
    out.append(_flag(
        "corridor_edge", rule6(0.25),
        {"series_a": "UZONIA corridor position, 0-1", "value_a": pos,
         "period_a": corr.get("date"),
         "series_b": "UZONIA, percent",
         "value_b": corr.get("uzonia_percent"),
         "period_b": corr.get("date")},
        {"edge_zone": 0.25},
        {"half_thresholds": rule6(0.125), "double_thresholds": rule6(0.5)},
        {"en": f"UZONIA corridor position {_fmt(pos)} "
               f"(0 = floor, 1 = ceiling).",
         "uz": f"UZONIA foiz koridoridagi o‘rni — {_fmt(pos)} "
               f"(0 — pastki, 1 — yuqori chegara).",
         "ru": f"Позиция UZONIA в коридоре {_fmt(pos)} "
               f"(0 — нижняя, 1 — верхняя граница)."}))
    return out


# ---------------------------------------------------------------- cycles
def _cycle(cid, names, unit, points, method, threshold):
    # Lists, not tuples: the section is published as JSON and the
    # public monitor recomputes it from the parsed candidate package,
    # where tuples would have become lists and exact comparison fails.
    pts = [[d, round(v, 4)] for d, v in points if v is not None]
    if len(pts) < 3:
        return {"id": cid, "names": names, "unit": unit,
                "status": "indeterminate", "momentum": None,
                "acceleration": None, "latest": pts[-1][1] if pts else None,
                "period": pts[-1][0] if pts else None, "points": pts,
                "method": method,
                "missing_input": "fewer than three verified observations"}
    change = round(pts[-1][1] - pts[-2][1], 4)
    prev = round(pts[-2][1] - pts[-3][1], 4)
    if abs(change) <= threshold:
        status = "stable"
    elif change > 0:
        status = "rising" if change >= prev else "rising_decelerating"
    else:
        status = "falling" if change <= prev else "falling_decelerating"
    return {"id": cid, "names": names, "unit": unit, "status": status,
            "momentum": change, "acceleration": round(change - prev, 4),
            "latest": pts[-1][1], "period": pts[-1][0], "points": pts,
            "method": method}


def cycles(data, p5):
    q = _quarters(data)
    real = p5.get("real_policy_rate") or {}
    bank = p5.get("bank_depth") or {}
    cpi_rows = (data.get("cpi") or {}).get("rows") or []
    fiscal = [(o["period"], o["value"]) for o in
              (data.get("autonomous_factors") or {}).get("observations", [])
              if o.get("factor") == "budget_operations_contribution"]
    out = [
        _cycle("monetary_liquidity",
               {"uz": "Bank tizimi likvidligi", "en": "Monetary liquidity",
                "ru": "Денежная ликвидность"}, "trillion UZS",
               [(x["quarter"], x["official_benchmark_trillion_uzs"])
                for x in q],
               "official quarterly-average structural liquidity; daily "
               "certified series sparse, not differenced", 0.5),
        _cycle("policy",
               {"uz": "Pul-kredit siyosati", "en": "Monetary policy",
                "ru": "Денежно-кредитная политика"}, "pp",
               [(r["month"], r["real_policy_rate_pp"])
                for r in real.get("series", [])],
               "ex-post real policy rate (policy minus YoY CPI); not an "
               "expected real rate", 0.1),
        _cycle("inflation",
               {"uz": "Inflyatsiya", "en": "Inflation",
                "ru": "Инфляция"}, "percent YoY",
               [(r["month"], r["inflation_yoy_percent"]) for r in cpi_rows],
               "headline CPI year on year (SIAT); core CPI unavailable",
               0.1),
        _cycle("deposits_claims",
               {"uz": "Depozitlar va talablar", "en": "Deposits and claims",
                "ru": "Депозиты и требования"}, "ratio",
               [(r["date"], r["claims_to_deposits"])
                for r in bank.get("series", [])][-36:],
               "commercial-bank claims on other sectors / deposits; "
               "claims are not loans alone", 0.01),
        _cycle("dollarization",
               {"uz": "Dollarlashuv", "en": "Dollarization",
                "ru": "Долларизация"}, "percent",
               _dollarization_series(data)[-36:],
               "FX deposits / (M2 - M0); credit dollarization unavailable "
               "(no currency split)", 0.1),
        _cycle("fiscal",
               {"uz": "Byudjet operatsiyalari", "en": "Fiscal operations",
                "ru": "Фискальные операции"}, "trillion UZS",
               fiscal,
               "CBU-stated signed budget-operations contribution, "
               "cumulative quarterly flow; components never added to "
               "the total", 0.5),
        {"id": "external",
         "names": {"uz": "Tashqi likvidlik", "en": "External liquidity",
                   "ru": "Внешняя ликвидность"},
         "unit": "USD million", "status": "indeterminate",
         "momentum": None, "acceleration": None, "latest": None,
         "period": None, "points": [],
         "method": "remittances/external financing",
         "missing_input": "no verified remittance series in the release "
                          "snapshot (pinned research input only); signed "
                          "FX intervention flow unavailable"},
    ]
    unavailable = [
        {"id": "core_inflation", "status": "unavailable",
         "missing_input": "verified core CPI series"},
        {"id": "credit_to_gdp", "status": "unavailable",
         "missing_input": "verified loan stock and nominal GDP on a "
                          "consistent basis"},
        {"id": "banking_vulnerability", "status": "unavailable",
         "missing_input": "verified NPL, capital and liquidity ratios"},
        {"id": "real_estate", "status": "unavailable",
         "missing_input": "verified housing-price and mortgage series"},
        {"id": "economic_activity", "status": "unavailable",
         "missing_input": "verified monthly activity series in snapshot"},
    ]
    return out, unavailable


# ---------------------------------------------------------------- brief
def _brief(data, p5, dims, divs):
    rates = _points(data, "uzonia/daily:rate")
    latest_date = rates[-1][0] if rates else None
    if latest_date:
        d0 = date.fromisoformat(latest_date)
        monday = d0 - timedelta(days=d0.weekday())
        iso = d0.isocalendar()
        brief_id = f"{iso[0]}-W{iso[1]:02d}"
        week = {"start": monday.isoformat(),
                "end": (monday + timedelta(days=6)).isoformat()}
    else:
        brief_id, week = "undated", {"start": None, "end": None}
    interp = {c["id"]: c["text"]
              for c in p5.get("interpretation", {}).get("claims", [])}
    flagged = [d for d in divs if d["status"] == "flagged"]
    indet = [d for d in divs if d["status"] == "indeterminate"]
    pub = [f for f in (data.get("forecast_publication") or {})
           .get("forecasts", []) if f.get("status") == "published"]
    uz_names = {"aggregate_liquidity/daily:correspondent":
                "Vakillik hisobvaraqlari qoldig‘i",
                "uzonia/daily:rate": "UZONIA",
                "derived:uzonia_policy_spread":
                "UZONIA va asosiy stavka farqi"}
    uz_units = {"billion UZS": "mlrd so‘m", "percent": "foiz",
                "percentage points": "f.b.", "trillion UZS": "trln so‘m"}
    uz_horizon = {"7d": "7 kun", "30d": "30 kun", "90d": "90 kun"}
    outlook_claims = []
    for f in pub:
        band = (f.get("bands") or {}).get("80") or {}
        outlook_claims.append({
            "en": f"{f['id']} {f['horizon']}: central "
                  f"{_fmt(f['central'])} {f.get('unit','')}, 80% band "
                  f"{_fmt(band.get('low'))}–{_fmt(band.get('high'))} "
                  f"(model projection, not official).",
            "uz": f"{uz_names.get(f['id'], f['id'])}, "
                  f"{uz_horizon.get(f['horizon'], f['horizon'])}: "
                  f"markaziy qiymat {_fmt(f['central'])} "
                  f"{uz_units.get(f.get('unit',''), f.get('unit',''))}, "
                  f"80 foizlik oraliq {_fmt(band.get('low'))}–"
                  f"{_fmt(band.get('high'))} (model proyeksiyasi, rasmiy "
                  f"ko‘rsatkich emas).",
            "ru": f"{f['id']} {f['horizon']}: центральный прогноз "
                  f"{_fmt(f['central'])} {f.get('unit','')}, 80% интервал "
                  f"{_fmt(band.get('low'))}–{_fmt(band.get('high'))} "
                  f"(модельная проекция, не официальная)."})
    if not outlook_claims:
        outlook_claims = [{
            "en": "No validated forecast published this week.",
            "uz": "Bu hafta tekshiruvdan o‘tgan prognoz e’lon qilinmadi.",
            "ru": "На этой неделе проверенный прогноз не опубликован."}]
    dim = {d["id"]: d for d in dims}
    sections = [
        {"id": "executive_summary",
         "title": {"uz": "Qisqa xulosa", "en": "Executive summary",
                   "ru": "Краткие выводы"},
         "claims": [interp[k] for k in
                    ("structural_level", "corridor_position",
                     "claims_deposits") if k in interp]},
        {"id": "liquidity_conditions",
         "title": {"uz": "Likvidlik holati", "en": "Liquidity conditions",
                   "ru": "Состояние ликвидности"},
         "claims": [interp[k] for k in ("structural_level",)
                    if k in interp] + [{
            "en": f"Quarterly-average momentum "
                  f"{_signed(dim['momentum']['value'],1)} trillion UZS, "
                  f"acceleration "
                  f"{_signed(dim['momentum'].get('acceleration'),1)} "
                  f"trillion. Daily certified liquidity is sparse: blank "
                  f"provision is unavailable, never zero, so no daily "
                  f"momentum is computed.",
            "uz": f"Choraklik o‘rtacha likvidlik o‘zgarishi "
                  f"{_signed(dim['momentum']['value'],1)} trln so‘m "
                  f"bo‘ldi, tezlashishi esa "
                  f"{_signed(dim['momentum'].get('acceleration'),1)} trln "
                  f"so‘mni tashkil etdi. Kunlik tasdiqlangan likvidlik "
                  f"qatori to‘liq emas: bo‘sh katak nol degani emas, "
                  f"shuning uchun kunlik o‘zgarish hisoblanmaydi.",
            "ru": f"Моментум квартальной средней "
                  f"{_signed(dim['momentum']['value'],1)} трлн сум, "
                  f"ускорение "
                  f"{_signed(dim['momentum'].get('acceleration'),1)} трлн. "
                  f"Дневная сертифицированная ликвидность разрежена: "
                  f"пропуск не равен нулю, дневной моментум не "
                  f"рассчитывается."}]},
        {"id": "money_market",
         "title": {"uz": "Pul bozori", "en": "Money market",
                   "ru": "Денежный рынок"},
         "claims": [interp[k] for k in ("corridor_position",)
                    if k in interp]},
        {"id": "operations_drivers",
         "title": {"uz": "Operatsiyalar va omillar",
                   "en": "Operations and drivers",
                   "ru": "Операции и факторы"},
         "claims": [interp[k] for k in ("drivers_residual",)
                    if k in interp]},
        {"id": "macro",
         "title": {"uz": "Makroiqtisodiy holat",
                   "en": "Macroeconomic developments",
                   "ru": "Макроэкономика"},
         "claims": [interp[k] for k in ("real_stance", "claims_deposits")
                    if k in interp]},
        {"id": "divergences_risks",
         "title": {"uz": "Tafovutlar va xatarlar",
                   "en": "Divergences and risks",
                   "ru": "Расхождения и риски"},
         "claims": [d["text"] for d in flagged] or [{
            "en": "No divergence rule is flagged this week.",
            "uz": "Bu hafta tafovut qoidalarining birortasi ham ishga tushmadi.",
            "ru": "На этой неделе ни одно правило расхождений не "
                  "сработало."}]},
        {"id": "outlook",
         "title": {"uz": "Istiqbol", "en": "Forward outlook",
                   "ru": "Перспектива"},
         "claims": outlook_claims},
        {"id": "limitations",
         "title": {"uz": "Ma’lumot cheklovlari", "en": "Data limitations",
                   "ru": "Ограничения данных"},
         "claims": [{
            "en": f"Unavailable: credit dollarization, signed FX/gold "
                  f"flows, core CPI, NPL/capital ratios. Indeterminate "
                  f"divergence rules: {len(indet)}. Forecasts are model "
                  f"projections with published backtest bands, not "
                  f"official statistics. Claims are accounting "
                  f"description, not causal.",
            "uz": f"Quyidagilar bo‘yicha ma’lumot mavjud emas: "
                  f"kreditlarning dollarlashuvi, valyuta va oltin "
                  f"bo‘yicha ishorali oqimlar, bazaviy inflyatsiya, "
                  f"muammoli kreditlar va kapital ko‘rsatkichlari. "
                  f"Aniqlab bo‘lmagan tafovut qoidalari soni: "
                  f"{len(indet)}. Prognozlar — model proyeksiyasi bo‘lib, "
                  f"rasmiy statistika hisoblanmaydi. Xulosalar "
                  f"hisob-kitob tavsifidan iborat, sabab-oqibat da’vosi "
                  f"emas.",
            "ru": f"Недоступно: долларизация кредитов, знаковые потоки "
                  f"FX/золота, базовая инфляция, NPL/капитал. "
                  f"Неопределённых правил расхождений: {len(indet)}. "
                  f"Прогнозы — модельные проекции, не официальная "
                  f"статистика. Утверждения — учётное описание, не "
                  f"причинное."}]},
    ]
    brief = {"id": brief_id, "date": latest_date, "week": week,
             "title": {"uz": "Haftalik pul-kredit sharhi",
                       "en": "Weekly Monetary Brief",
                       "ru": "Еженедельный денежно-кредитный обзор"},
             "sections": sections,
             "flagged_divergences": [d["id"] for d in flagged]}
    brief["sha256"] = hashlib.sha256(json.dumps(
        {k: v for k, v in brief.items() if k != "sha256"},
        ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return brief


def build_programme6(data, previous=None):
    p5 = data.get("programme5") or build_programme5(data)
    dims = dimensions(data, p5)
    divs = divergences(data, p5)
    cyc, unavailable = cycles(data, p5)
    brief = _brief(data, p5, dims, divs)
    archive = list((previous or {}).get("brief_archive") or [])
    archive = [b for b in archive if b.get("id") != brief["id"]]
    archive.append(brief)
    archive = archive[-ARCHIVE_CAP:]
    return {
        "schema": 1,
        "programme": "6.0 weekly brief, divergences, cycle panels",
        "dimensions": dims,
        "divergences": divs,
        "cycles": cyc,
        "unavailable_cycles": unavailable,
        "weekly_brief": brief,
        "brief_archive": archive,
        "composite_score": None,
        "composite_note": "No composite cycle score and no risk-on/risk-off "
                          "labels; cycles are published individually "
                          "until weights and thresholds are empirically "
                          "validated.",
    }


def summary(section):
    brief = section["weekly_brief"]
    return {"schema": 1, "brief_id": brief["id"],
            "brief_date": brief["date"],
            "brief_sha256": brief["sha256"],
            "archive_briefs": len(section["brief_archive"]),
            "flagged_divergences": sum(
                1 for d in section["divergences"]
                if d["status"] == "flagged"),
            "indeterminate_divergences": sum(
                1 for d in section["divergences"]
                if d["status"] == "indeterminate"),
            "cycles": len(section["cycles"]),
            "unavailable_cycles": len(section["unavailable_cycles"])}


def validate_programme6(section, data, previous=None):
    if section != build_programme6(data, previous):
        raise ValueError("Programme6 section mismatch")
    return True
