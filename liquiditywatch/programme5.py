"""Programme 5.0 — analytical depth and economic interpretation.

Adds, from official sources only: the verified ±2 pp interest-rate corridor
(from the 2021-08-01 widening; earlier bounds stay unavailable), ex-post real
policy rate against SIAT CPI, commercial-bank claims/deposit stocks with
claims-to-deposits and year-on-year growth, and a structured interpretation
layer (what changed / accounting evidence / residual / uncertainty).

Integrity rules: claims on other sectors are loans *and other financial
claims*, never relabelled pure loans; no currency split is published in the
bank survey, so credit dollarization stays unavailable; blank provision is
never zero and the narrow corroborated derived-zero layer is unchanged;
interpretation is accounting description, never causal, and no composite
score is constructed.
"""
import calendar

CORRIDOR_WIDTH_PP = 2.0
CORRIDOR_FROM = "2021-08-01"
CORRIDOR_SOURCE = "https://cbu.uz/en/monetary-policy/operations/about/"


def _points(data, key):
    return data.get("series", {}).get(key, {}).get("points", [])


def _numeric(points):
    return [(d, v) for d, v in points if isinstance(v, (int, float))]


def _policy_at(data, day):
    for start, end, value in data.get("policy", {}).get("intervals", []):
        if start <= day <= end:
            return value
    return None


def corridor(data):
    rates = _numeric(_points(data, "uzonia/daily:rate"))
    latest = None
    if rates:
        day, rate = rates[-1]
        policy = _policy_at(data, day)
        if policy is not None and day >= CORRIDOR_FROM:
            floor, ceiling = policy - CORRIDOR_WIDTH_PP, policy + CORRIDOR_WIDTH_PP
            latest = {"date": day, "uzonia_percent": rate,
                      "policy_percent": policy, "floor_percent": floor,
                      "ceiling_percent": ceiling,
                      "position": round((rate - floor) / (ceiling - floor), 4),
                      "distance_to_floor_pp": round(rate - floor, 4),
                      "distance_to_ceiling_pp": round(ceiling - rate, 4)}
    return {"width_pp": CORRIDOR_WIDTH_PP, "effective_from": CORRIDOR_FROM,
            "source": CORRIDOR_SOURCE,
            "facilities": {"floor": "overnight deposit operations at policy - 2 pp",
                           "ceiling": "overnight REPO / FX-swap standing "
                                      "facilities at policy + 2 pp"},
            "before_effective_from": "unavailable: corridor introduction and "
                                     "pre-2021-08-01 width not verified from a "
                                     "primary source; never back-filled",
            "latest": latest}


def real_policy_rate(data):
    cpi = data.get("cpi") or {}
    rows = cpi.get("rows") or []
    if not rows:
        return {"status": "unavailable",
                "missing_input": "validated CPI inflation series"}
    last = rows[-1]
    year, month = int(last["month"][:4]), int(last["month"][5:])
    month_end = f"{year:04d}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}"
    policy = _policy_at(data, month_end)
    if policy is None:
        return {"status": "unavailable",
                "missing_input": "policy rate covering the CPI month"}
    series = []
    for row in rows:
        y, m = int(row["month"][:4]), int(row["month"][5:])
        end = f"{y:04d}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"
        pol = _policy_at(data, end)
        if pol is not None:
            series.append({"month": row["month"], "policy_percent": pol,
                           "inflation_yoy_percent": row["inflation_yoy_percent"],
                           "real_policy_rate_pp": round(
                               pol - row["inflation_yoy_percent"], 4)})
    return {"status": "validated", "basis": "ex-post: policy rate at CPI "
            "month-end minus year-on-year CPI inflation; not an expected "
            "real rate", "month": last["month"],
            "inflation_yoy_percent": last["inflation_yoy_percent"],
            "policy_percent": policy,
            "real_policy_rate_pp": round(policy - last["inflation_yoy_percent"], 4),
            "source": cpi.get("page_url"), "series": series}


def bank_depth(data):
    survey = data.get("bank_survey") or {}
    rows = survey.get("rows") or []
    if len(rows) < 13:
        return {"status": "unavailable",
                "missing_input": "commercial-bank survey stocks"}
    last, year_ago = rows[-1], rows[-13]

    def ratio(row):
        return row["claims_other_sectors_bn_uzs"] / row["deposits_bn_uzs"]

    def yoy(field):
        return round((last[field] / year_ago[field] - 1) * 100, 4)

    return {"status": "validated", "date": last["date"],
            "claims_other_sectors_trillion_uzs": round(
                last["claims_other_sectors_bn_uzs"] / 1000, 4),
            "deposits_trillion_uzs": round(last["deposits_bn_uzs"] / 1000, 4),
            "claims_to_deposits": round(ratio(last), 4),
            "claims_to_deposits_year_ago": round(ratio(year_ago), 4),
            "claims_yoy_percent": yoy("claims_other_sectors_bn_uzs"),
            "deposits_yoy_percent": yoy("deposits_bn_uzs"),
            "private_claims_share": round(
                last["claims_private_bn_uzs"]
                / last["claims_other_sectors_bn_uzs"], 4),
            "formula": "claims on other sectors (loans and other financial "
                       "claims) / (transferable + other + excluded deposits), "
                       "commercial banks",
            "source": survey.get("source_url"),
            "series": [{"date": r["date"],
                        "claims_to_deposits": round(ratio(r), 4)}
                       for r in rows]}


def _fmt(value, digits=2):
    return f"{value:,.{digits}f}"


def interpretation(data, corr, real, bank):
    """Structured claims: observed change, accounting evidence, residual,
    uncertainty.  Numbers recomputed from the snapshot; no causal verbs."""
    claims = []
    structural = data.get("structural_liquidity", {})
    latest = structural.get("latest_available") or {}
    coverage = structural.get("coverage") or {}
    recon = (data.get("structural_reconciliation", {}).get("quarters") or [])
    decomp = (data.get("liquidity_decomposition", {}).get("quarters") or [])
    if latest and recon:
        q = recon[-1]
        claims.append({
            "id": "structural_level", "kind": "accounting",
            "text": {
                "en": f"Certified daily structural liquidity was "
                      f"{_fmt(latest['value_trillion_uzs'])} trillion UZS on "
                      f"{latest['date']} (coverage {coverage.get('numeric')}/"
                      f"{coverage.get('observations')} days; blank provision "
                      f"is unavailable, never zero). The official "
                      f"{q['quarter']} quarterly average was "
                      f"{_fmt(q['official_benchmark_trillion_uzs'], 1)} "
                      f"trillion UZS, reconciliation {q['status']}.",
                "uz": f"Tasdiqlangan kunlik tarkibiy likvidlik "
                      f"{latest['date']} sanasida "
                      f"{_fmt(latest['value_trillion_uzs'])} trln so‘mni "
                      f"tashkil etdi (qamrov: "
                      f"{coverage.get('observations')} kundan "
                      f"{coverage.get('numeric')} kun; bo‘sh katak nol "
                      f"degani emas). {q['quarter']} bo‘yicha rasmiy "
                      f"choraklik o‘rtacha ko‘rsatkich "
                      f"{_fmt(q['official_benchmark_trillion_uzs'], 1)} trln "
                      f"so‘m bo‘ldi, solishtirish holati: "
                      f"{ {'reconciled': 'muvofiqlashtirilgan', 'reconciled_provisional': 'vaqtincha muvofiqlashtirilgan', 'close': 'yaqin', 'unresolved': 'hal etilmagan'}.get(q['status'], q['status']) }.",
                "ru": f"Сертифицированная дневная структурная ликвидность — "
                      f"{_fmt(latest['value_trillion_uzs'])} трлн сум на "
                      f"{latest['date']} (охват {coverage.get('numeric')}/"
                      f"{coverage.get('observations')} дней; пропуск — не "
                      f"ноль). Официальная квартальная средняя за "
                      f"{q['quarter']} — "
                      f"{_fmt(q['official_benchmark_trillion_uzs'], 1)} трлн "
                      f"сум, статус сверки: {q['status']}."}})
    if decomp:
        acc = decomp[-1].get("autonomous_account") or {}
        if acc:
            claims.append({
                "id": "drivers_residual", "kind": "accounting",
                "text": {
                    "en": f"In {decomp[-1]['quarter']}, identified autonomous "
                          f"factors sum to "
                          f"{_fmt(acc['identified_total_trillion_uzs'], 1)} "
                          f"trillion UZS with an unexplained residual of "
                          f"{_fmt(acc['residual_vs_average_change_trillion_uzs'], 1)} "
                          f"trillion; signed FX and gold-net flows are "
                          f"unavailable, so the account is partial and the "
                          f"residual is published, not allocated.",
                    "uz": f"{decomp[-1]['quarter']}da aniqlangan avtonom "
                          f"omillar jami "
                          f"{_fmt(acc['identified_total_trillion_uzs'], 1)} "
                          f"trln so‘mni, tushuntirilmagan qoldiq esa "
                          f"{_fmt(acc['residual_vs_average_change_trillion_uzs'], 1)} "
                          f"trln so‘mni tashkil etdi. Valyuta va oltin "
                          f"bo‘yicha ishorali oqimlar mavjud bo‘lmagani "
                          f"uchun hisob to‘liq emas; qoldiq "
                          f"taqsimlanmasdan e’lon qilinadi.",
                    "ru": f"В {decomp[-1]['quarter']} выявленные автономные "
                          f"факторы составляют "
                          f"{_fmt(acc['identified_total_trillion_uzs'], 1)} "
                          f"трлн сум при необъяснённом остатке "
                          f"{_fmt(acc['residual_vs_average_change_trillion_uzs'], 1)} "
                          f"трлн; знаковые потоки FX и золота недоступны, счёт "
                          f"частичный, остаток публикуется, а не распределяется."}})
    if corr.get("latest"):
        c = corr["latest"]
        claims.append({
            "id": "corridor_position", "kind": "observed",
            "text": {
                "en": f"UZONIA at {_fmt(c['uzonia_percent'])}% on {c['date']} "
                      f"sits {_fmt(c['distance_to_floor_pp'])} pp above the "
                      f"{_fmt(c['floor_percent'], 0)}% corridor floor and "
                      f"{_fmt(c['distance_to_ceiling_pp'])} pp below the "
                      f"{_fmt(c['ceiling_percent'], 0)}% ceiling (position "
                      f"{_fmt(c['position'])} of the ±2 pp corridor).",
                "uz": f"UZONIA {c['date']} sanasida "
                      f"{_fmt(c['uzonia_percent'])} foizni tashkil etdi: bu "
                      f"foiz koridorining pastki chegarasidan "
                      f"({_fmt(c['floor_percent'], 0)} foiz) "
                      f"{_fmt(c['distance_to_floor_pp'])} f.b. yuqori, "
                      f"yuqori chegarasidan "
                      f"({_fmt(c['ceiling_percent'], 0)} foiz) "
                      f"{_fmt(c['distance_to_ceiling_pp'])} f.b. past "
                      f"(±2 f.b. koridordagi o‘rni — "
                      f"{_fmt(c['position'])}).",
                "ru": f"UZONIA {_fmt(c['uzonia_percent'])}% на {c['date']}: на "
                      f"{_fmt(c['distance_to_floor_pp'])} п.п. выше нижней "
                      f"границы коридора {_fmt(c['floor_percent'], 0)}% и на "
                      f"{_fmt(c['distance_to_ceiling_pp'])} п.п. ниже верхней "
                      f"{_fmt(c['ceiling_percent'], 0)}% (позиция "
                      f"{_fmt(c['position'])} в коридоре ±2 п.п.)."}})
    if real.get("status") == "validated":
        claims.append({
            "id": "real_stance", "kind": "observed",
            "text": {
                "en": f"Ex-post real policy rate was "
                      f"{_fmt(real['real_policy_rate_pp'], 1)} pp in "
                      f"{real['month']} (policy "
                      f"{_fmt(real['policy_percent'], 0)}% minus CPI inflation "
                      f"{_fmt(real['inflation_yoy_percent'], 1)}% year on "
                      f"year); this is a backward-looking difference, not an "
                      f"expected real rate.",
                "uz": f"Amalga oshgan inflyatsiya asosidagi (ex-post) "
                      f"real asosiy stavka {real['month']} oyida "
                      f"{_fmt(real['real_policy_rate_pp'], 1)} f.b.ni "
                      f"tashkil etdi (asosiy stavka "
                      f"{_fmt(real['policy_percent'], 0)} foizdan iste’mol "
                      f"narxlari inflyatsiyasi "
                      f"{_fmt(real['inflation_yoy_percent'], 1)} foiz, "
                      f"yillik hisobda, ayirilgan); bu kutilayotgan real "
                      f"stavka emas.",
                "ru": f"Реальная основная ставка ex-post составила "
                      f"{_fmt(real['real_policy_rate_pp'], 1)} п.п. в "
                      f"{real['month']} (основная ставка "
                      f"{_fmt(real['policy_percent'], 0)}% минус инфляция ИПЦ "
                      f"{_fmt(real['inflation_yoy_percent'], 1)}% год к году); "
                      f"это ретроспективная разница, а не ожидаемая реальная "
                      f"ставка."}})
    if bank.get("status") == "validated":
        claims.append({
            "id": "claims_deposits", "kind": "observed",
            "text": {
                "en": f"Commercial-bank claims on other sectors were "
                      f"{_fmt(bank['claims_to_deposits'])}× deposits on "
                      f"{bank['date']}, from "
                      f"{_fmt(bank['claims_to_deposits_year_ago'])}× a year "
                      f"earlier: deposits grew "
                      f"{_fmt(bank['deposits_yoy_percent'], 1)}% year on year "
                      f"against claims growth of "
                      f"{_fmt(bank['claims_yoy_percent'], 1)}%. Claims include "
                      f"other financial claims, not loans alone.",
                "uz": f"Tijorat banklarining boshqa sektorlarga talablari "
                      f"{bank['date']} sanasida depozitlardan "
                      f"{_fmt(bank['claims_to_deposits'])} barobar ko‘p "
                      f"bo‘ldi (bir yil oldin — "
                      f"{_fmt(bank['claims_to_deposits_year_ago'])} barobar): "
                      f"depozitlar yillik hisobda "
                      f"{_fmt(bank['deposits_yoy_percent'], 1)} foizga, "
                      f"talablar esa "
                      f"{_fmt(bank['claims_yoy_percent'], 1)} foizga o‘sdi. "
                      f"Talablar tarkibiga kreditlardan tashqari boshqa "
                      f"moliyaviy talablar ham kiradi.",
                "ru": f"Требования коммерческих банков к другим секторам на "
                      f"{bank['date']} составили "
                      f"{_fmt(bank['claims_to_deposits'])}× депозитов против "
                      f"{_fmt(bank['claims_to_deposits_year_ago'])}× годом "
                      f"ранее: депозиты выросли на "
                      f"{_fmt(bank['deposits_yoy_percent'], 1)}% год к году, "
                      f"требования — на "
                      f"{_fmt(bank['claims_yoy_percent'], 1)}%. Требования "
                      f"включают прочие финансовые требования, а не только "
                      f"кредиты."}})
    return {"classification": "accounting_description_not_causal",
            "claims": claims}


def build_programme5(data):
    corr = corridor(data)
    real = real_policy_rate(data)
    bank = bank_depth(data)
    return {
        "schema": 1,
        "programme": "5.0 analytical depth, interpretation, dashboard refinement",
        "corridor": corr,
        "real_policy_rate": real,
        "bank_depth": bank,
        "bank_survey": {k: (data.get("bank_survey") or {}).get(k) for k in (
            "status", "source_url", "index_url", "unit", "stock_date_note",
            "claims_note", "sha256", "first", "last", "observations",
            "reason")},
        "cpi": {k: (data.get("cpi") or {}).get(k) for k in (
            "status", "source_url", "page_url", "table_id", "classification",
            "unit", "sha256", "first", "last", "observations", "reason")},
        "interpretation": interpretation(data, corr, real, bank),
        "unavailable": [
            {"id": "credit_dollarization", "status": "unavailable",
             "missing_input": "foreign-currency split of bank claims/loans; "
                              "the CBU bank survey publishes no currency split",
             "formula": "FX loans / total loans"},
            {"id": "corridor_before_2021_08_01", "status": "unavailable",
             "missing_input": "primary-source corridor introduction date and "
                              "pre-widening width",
             "formula": "policy ± verified width"},
        ],
        "composite_score": None,
        "deployment_safeguards": {
            "candidate_gate": "release validate() recomputes programme4 and "
                              "programme5 sections and rejects coverage "
                              "regression before persistence",
            "browser_gate": "dashboard browser regression runs on dashboard "
                            "changes; gating the data-release build on it "
                            "needs the owner workflow lines in "
                            "docs/PROGRAMME_5.md",
            "discovery": "daily bulletin discovery scheduled 08:17 UTC "
                         "(5888a67); weekday release ingestion separate",
        },
    }


def summary(section):
    real = section["real_policy_rate"]
    bank = section["bank_depth"]
    corr = section["corridor"].get("latest") or {}
    return {"schema": 1,
            "corridor_position": corr.get("position"),
            "corridor_date": corr.get("date"),
            "real_policy_rate_pp": real.get("real_policy_rate_pp"),
            "cpi_last": section["cpi"].get("last"),
            "claims_to_deposits": bank.get("claims_to_deposits"),
            "bank_survey_last": section["bank_survey"].get("last"),
            "interpretation_claims": len(section["interpretation"]["claims"]),
            "unavailable": len(section["unavailable"])}


def validate_programme5(section, data):
    if section != build_programme5(data):
        raise ValueError("Programme5 section mismatch")
    return True
