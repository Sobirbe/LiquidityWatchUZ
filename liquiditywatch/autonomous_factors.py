"""B11: autonomous liquidity factor database.

Factors are classified before any value is used:

* ``observed_contribution`` -- CBU itself states the signed liquidity
  contribution; only these carry ``signed_liquidity_contribution``.
* ``observed_flow`` / ``observed_volume`` -- a published gross flow or
  volume whose liquidity sign is a channel, not a measured contribution
  (issuance proceeds are spent/redemptions paid separately; the FX
  figure is a net-intervention volume without a stated direction).
* ``observed_stock`` -- a balance; its change is not computed here and
  must never be read as a flow without the B12 decomposition rules.
* ``valuation_stock_not_flow`` -- monetary gold / net foreign assets;
  changes are dominated by revaluation and are not liquidity flows.
* ``proxy_stock`` -- labelled proxy, never an observed contribution.
* ``parameter`` -- reserve-requirement ratios and averaging ratio.
* ``unavailable`` -- no validated official series found; no observations,
  never zero-filled.

Government expenditure is not assumed to create bank liquidity: only
documented channels (Treasury Single Account and budget accounts at the
CBU, budget-organization deposits at banks, securities issuance/
redemption/coupons) are recorded, exactly as CBU reports them.
"""
from collections import Counter
from datetime import date, datetime
import hashlib
import io
import math
import re

RESERVE_PAGE = "https://cbu.uz/en/monetary-policy/standards-required-reserves/"
REVIEW_PAGE = "https://cbu.uz/en/monetary-policy/publications/money-market/"
STATISTICS_PAGE = "https://cbu.uz/en/statistics/"

# id, names (uz, en, ru), category, class, frequency, unit, measure,
# sign convention, definition, source adapter
FACTORS = [
    ("budget_operations_contribution",
     ("Byudjet operatsiyalari hissasi", "Budget operations contribution",
      "Вклад бюджетных операций"), "fiscal", "observed_contribution",
     "quarterly", "trillion UZS", "cumulative_quarterly_flow",
     "positive_adds_bank_liquidity",
     "Signed liquidity contribution of budget operations through CBU "
     "accounts as stated by CBU; not gross expenditure.",
     "liquidity_review_extraction"),
    ("treasury_single_account_contribution",
     ("Yagona g‘azna hisobvarag‘i hissasi",
      "Treasury Single Account contribution",
      "Вклад единого казначейского счёта"), "fiscal",
     "observed_contribution", "quarterly", "trillion UZS",
     "cumulative_quarterly_flow", "positive_adds_bank_liquidity",
     "Signed contribution of operations through the Treasury Single "
     "Account and budget accounts at the CBU, as stated by CBU.",
     "liquidity_review_extraction"),
    ("ufrd_contribution",
     ("Tiklanish va taraqqiyot jamg‘armasi hissasi",
      "Fund for Reconstruction and Development contribution",
      "Вклад Фонда реконструкции и развития"), "fiscal",
     "observed_contribution", "quarterly", "trillion UZS",
     "cumulative_quarterly_flow", "positive_adds_bank_liquidity",
     "Signed contribution of Fund for Reconstruction and Development "
     "operations as stated by CBU.", "liquidity_review_extraction"),
    ("agricultural_fund_contribution",
     ("Qishloq xo‘jaligini qo‘llab-quvvatlash jamg‘armasi hissasi",
      "Agricultural support fund contribution",
      "Вклад Фонда поддержки сельского хозяйства"), "fiscal",
     "observed_contribution", "quarterly", "trillion UZS",
     "cumulative_quarterly_flow", "positive_adds_bank_liquidity",
     "Signed contribution of agricultural support fund operations as "
     "stated by CBU.", "liquidity_review_extraction"),
    ("budget_organization_term_deposits_placed",
     ("Byudjet tashkilotlari muddatli depozitlari (joylashtirilgan)",
      "Budget-organization term deposits placed",
      "Размещённые срочные депозиты бюджетных организаций"), "fiscal",
     "observed_flow", "quarterly", "trillion UZS",
     "cumulative_quarterly_flow", "placement_adds_bank_funding_gross",
     "Gross volume of budget-organization term deposits placed with "
     "commercial banks through auctions; maturities/withdrawals are "
     "separate, so this is not a net contribution.",
     "liquidity_review_extraction"),
    ("central_government_liabilities_at_cbu",
     ("Markaziy hukumatning MBdagi majburiyatlari (qoldiq)",
      "Central government balances at the CBU (stock)",
      "Средства центрального правительства в ЦБ (остаток)"), "fiscal",
     "observed_stock", "monthly", "trillion UZS", "published_date_stock",
     "higher_balance_drains_bank_liquidity_when_it_rises",
     "CBU liabilities to central government (bulletin table 2.1), "
     "shown as a positive balance. A stock: spending from it adds "
     "liquidity only through documented payment channels.",
     "bulletin_workbook_table_2_1"),
    ("cash_circulation_contribution",
     ("Naqd pul muomalasi hissasi", "Cash circulation contribution",
      "Вклад наличного обращения"), "cash", "observed_contribution",
     "quarterly", "trillion UZS", "cumulative_quarterly_flow",
     "positive_adds_bank_liquidity",
     "Signed contribution of cash-in-circulation changes as stated by "
     "CBU (falling cash demand returns funds to banks).",
     "liquidity_review_extraction"),
    ("currency_in_circulation_stock",
     ("Muomaladagi naqd pul (qoldiq)", "Currency in circulation (stock)",
      "Наличные деньги в обращении (остаток)"), "cash", "observed_stock",
     "monthly", "trillion UZS", "published_date_stock",
     "higher_stock_drains_bank_liquidity_when_it_rises",
     "Currency in circulation, CBU survey (bulletin table 2.1). A "
     "stock, not the quarterly contribution.",
     "bulletin_workbook_table_2_1"),
    ("gold_purchases",
     ("Qimmatbaho metallar xaridi", "Precious-metal (gold) purchases",
      "Покупки драгоценных металлов (золота)"), "external",
     "observed_flow", "quarterly", "trillion UZS",
     "cumulative_quarterly_flow", "purchase_injects_soum_liquidity",
     "CBU purchases of precious metals from domestic producers; "
     "payment injects soum liquidity, partly sterilised by FX sales. "
     "Gross flow, not a net contribution.",
     "liquidity_review_extraction"),
    ("fx_net_interventions_volume",
     ("Valyuta intervensiyalari hajmi (sof)",
      "FX net interventions volume",
      "Объём чистых валютных интервенций"), "external",
     "observed_volume", "quarterly", "trillion UZS",
     "cumulative_quarterly_volume", "direction_not_stated_in_source",
     "Volume of net FX interventions as stated by CBU; the extracted "
     "sentence does not state sale/purchase direction, so no signed "
     "contribution is assigned.", "liquidity_review_extraction"),
    ("monetary_gold_valuation_stock",
     ("Monetar oltin (baholash qoldig‘i)",
      "Monetary gold (valuation stock)",
      "Монетарное золото (оценочный остаток)"), "external",
     "valuation_stock_not_flow", "monthly", "trillion UZS",
     "published_date_stock", "revaluation_is_not_a_liquidity_flow",
     "Monetary gold at market valuation (bulletin table 2.1). "
     "Changes reflect gold-price revaluation and purchases together; "
     "never read as a purchase flow.", "bulletin_workbook_table_2_1"),
    ("net_foreign_assets_valuation_stock",
     ("Sof xorijiy aktivlar (baholash qoldig‘i)",
      "Net foreign assets (valuation stock)",
      "Чистые иностранные активы (оценочный остаток)"), "external",
     "valuation_stock_not_flow", "monthly", "trillion UZS",
     "published_date_stock", "revaluation_is_not_a_liquidity_flow",
     "CBU net foreign assets (bulletin table 2.1); valuation changes "
     "are not FX-intervention flows.", "bulletin_workbook_table_2_1"),
    ("government_securities_net_impact",
     ("Davlat qimmatli qog‘ozlari sof ta’siri",
      "Government securities net liquidity impact",
      "Чистое влияние государственных ценных бумаг"), "securities",
     "observed_contribution", "quarterly", "trillion UZS",
     "cumulative_quarterly_flow", "positive_adds_bank_liquidity",
     "Net signed impact of government-securities issuance, redemption "
     "of maturing bonds and coupon payments as stated by CBU.",
     "liquidity_review_extraction"),
    ("government_securities_issuance",
     ("Davlat qimmatli qog‘ozlari emissiyasi",
      "Government securities issuance",
      "Эмиссия государственных ценных бумаг"), "securities",
     "observed_flow", "quarterly", "trillion UZS",
     "cumulative_quarterly_flow", "issuance_drains_until_proceeds_spent",
     "Gross Ministry of Economy and Finance issuance in the quarter; "
     "proceeds spending and redemptions are separate channels.",
     "liquidity_review_extraction"),
    ("government_securities_outstanding",
     ("Davlat qimmatli qog‘ozlari qoldig‘i",
      "Government securities outstanding",
      "Остаток государственных ценных бумаг"), "securities",
     "observed_stock", "quarterly", "trillion UZS", "end_period_stock",
     "higher_stock_is_not_a_flow",
     "Outstanding Ministry of Economy and Finance bonds at quarter "
     "end as stated by CBU.", "liquidity_review_extraction"),
    ("required_reserve_balance_stock",
     ("Majburiy zaxiralar qoldig‘i", "Required reserves balance (stock)",
      "Остаток обязательных резервов"), "reserve_requirements",
     "observed_stock", "monthly", "trillion UZS", "published_date_stock",
     "higher_requirement_absorbs_bank_liquidity",
     "Total required-reserve balance (bulletin table 3.3: reserve "
     "account plus averaging amount on correspondent accounts).",
     "bulletin_workbook_table_3_3"),
    ("reserve_ratio_national_currency",
     ("Majburiy zaxira normasi · milliy valyuta",
      "Reserve requirement ratio · national currency",
      "Норма обязательных резервов · национальная валюта"),
     "reserve_requirements", "parameter", "interval", "percent",
     "effective_ratio_interval", "higher_ratio_absorbs_bank_liquidity",
     "Required-reserve ratio on national-currency deposits of legal "
     "entities and individuals; reserves are formed in soum.",
     "cbu_reserve_requirements_page"),
    ("reserve_ratio_foreign_currency",
     ("Majburiy zaxira normasi · xorijiy valyuta",
      "Reserve requirement ratio · foreign currency",
      "Норма обязательных резервов · иностранная валюта"),
     "reserve_requirements", "parameter", "interval", "percent",
     "effective_ratio_interval", "higher_ratio_absorbs_bank_liquidity",
     "Required-reserve ratio on foreign-currency deposits of legal "
     "entities and individuals, formed in soum.",
     "cbu_reserve_requirements_page"),
    ("reserve_averaging_ratio",
     ("O‘rtachalash koeffitsiyenti", "Reserve averaging ratio",
      "Коэффициент усреднения резервов"), "reserve_requirements",
     "parameter", "interval", "ratio", "effective_ratio_interval",
     "higher_ratio_lets_banks_use_reserves_for_payments",
     "Share of required reserves that may be held on correspondent "
     "accounts under the averaging mechanism.",
     "cbu_reserve_requirements_page"),
    ("monetary_base_stock",
     ("Pul bazasi (qoldiq)", "Monetary base (stock)",
      "Денежная база (остаток)"), "context", "observed_stock",
     "monthly", "trillion UZS", "published_date_stock",
     "context_stock_not_a_factor_contribution",
     "Monetary base (bulletin table 2.1): currency in circulation "
     "plus CBU liabilities to banks and other sectors. Context only.",
     "bulletin_workbook_table_2_1"),
    ("other_liabilities_to_banks_proxy",
     ("Banklar oldidagi boshqa majburiyatlar (proksi)",
      "Other CBU liabilities to banks (proxy)",
      "Прочие обязательства ЦБ перед банками (прокси)"), "context",
     "proxy_stock", "monthly", "trillion UZS", "published_date_stock",
     "proxy_for_absorption_instruments_not_autonomous",
     "Proxy stock for CBU absorption instruments held by banks "
     "(bulletin table 2.1 'other liabilities to other depository "
     "corporations'); a policy-operations stock, not an autonomous "
     "factor and not an observed contribution.",
     "bulletin_workbook_table_2_1"),
    ("government_spending_gross",
     ("Davlat xarajatlari (yalpi)", "Government spending (gross)",
      "Государственные расходы (валовые)"), "fiscal", "unavailable",
     "quarterly", "trillion UZS", "cumulative_quarterly_flow",
     "channel_dependent_not_assumed",
     "No validated official series linking gross spending to bank "
     "liquidity; CBU reports the net budget-operations contribution "
     "instead. Unavailable, not zero.", "none_validated"),
    ("government_receipts_gross",
     ("Davlat tushumlari (yalpi)", "Government receipts (gross)",
      "Государственные поступления (валовые)"), "fiscal", "unavailable",
     "quarterly", "trillion UZS", "cumulative_quarterly_flow",
     "channel_dependent_not_assumed",
     "No validated official series linking gross receipts to bank "
     "liquidity. Unavailable, not zero.", "none_validated"),
    ("treasury_single_account_balance",
     ("Yagona g‘azna hisobvarag‘i qoldig‘i",
      "Treasury Single Account balance",
      "Остаток единого казначейского счёта"), "fiscal", "unavailable",
     "monthly", "trillion UZS", "published_date_stock",
     "higher_balance_drains_bank_liquidity_when_it_rises",
     "TSA balance is not published separately; central-government "
     "balances at the CBU (table 2.1) are the observed stock proxy "
     "boundary. Unavailable, not zero.", "none_validated"),
    ("ufrd_balance",
     ("Tiklanish va taraqqiyot jamg‘armasi qoldig‘i",
      "Fund for Reconstruction and Development balance",
      "Остаток Фонда реконструкции и развития"), "fiscal", "unavailable",
     "monthly", "trillion UZS", "published_date_stock",
     "higher_balance_drains_bank_liquidity_when_it_rises",
     "No validated published balance series. Unavailable, not zero.",
     "none_validated"),
    ("agricultural_fund_balance",
     ("Qishloq xo‘jaligi jamg‘armasi qoldig‘i",
      "Agricultural support fund balance",
      "Остаток Фонда поддержки сельского хозяйства"), "fiscal",
     "unavailable", "monthly", "trillion UZS", "published_date_stock",
     "higher_balance_drains_bank_liquidity_when_it_rises",
     "No validated published balance series. Unavailable, not zero.",
     "none_validated"),
    ("government_securities_redemption_coupon_gross",
     ("Davlat qog‘ozlari so‘ndirish va kuponlar (yalpi)",
      "Government securities redemption and coupons (gross)",
      "Погашение и купоны государственных бумаг (валовые)"),
     "securities", "unavailable", "quarterly", "trillion UZS",
     "cumulative_quarterly_flow", "redemption_and_coupons_add_liquidity",
     "CBU states only the net impact with issuance; gross redemption "
     "plus coupon flow is not extracted from chart-only data. "
     "Unavailable, not zero.", "none_validated"),
    ("fx_interventions_signed_flow",
     ("Valyuta intervensiyalari (ishorali oqim)",
      "FX interventions (signed flow)",
      "Валютные интервенции (поток со знаком)"), "external",
     "unavailable", "quarterly", "trillion UZS",
     "cumulative_quarterly_flow", "sale_drains_purchase_injects",
     "Signed sale/purchase flow is not stated in the extracted "
     "review sentences; only net volume for 2025Q1-Q2. Unavailable, "
     "not zero.", "none_validated"),
    ("reserve_base_inclusion_schedule",
     ("Zaxira bazasiga kiritish jadvali",
      "Reserve-base inclusion schedule",
      "График включения в резервную базу"), "reserve_requirements",
     "unavailable", "interval", "percent", "effective_ratio_interval",
     "wider_base_absorbs_bank_liquidity",
     "CBU states the reserve base widens gradually in 2025-2030, but "
     "no validated machine-readable inclusion schedule was found. "
     "Unavailable, not zero.", "none_validated"),
]

FACTOR_BY_ID = {row[0]: row for row in FACTORS}

REVIEW_MAP = {
    "budget_operations_contribution":
        "budget_operations_liquidity_contribution",
    "treasury_single_account_contribution":
        "budget_treasury_single_account_contribution",
    "ufrd_contribution": "budget_ufrd_contribution",
    "agricultural_fund_contribution": "budget_agricultural_fund_contribution",
    "budget_organization_term_deposits_placed":
        "budget_organization_term_deposits_placed",
    "cash_circulation_contribution":
        "cash_circulation_liquidity_contribution",
    "gold_purchases": "gold_purchases",
    "fx_net_interventions_volume": "fx_net_interventions_volume",
    "government_securities_net_impact":
        "government_securities_net_liquidity_impact",
    "government_securities_issuance": "government_securities_issuance",
    "government_securities_outstanding":
        "government_securities_outstanding",
}

# Reviewed reserve-requirement schedule.  Evidence: CBU reserve page
# (current ratios), its historical workbook (to 2025-04-01), the
# 2025Q4 review (2025-10-01 cut to 9.5 and 2026-01-01 cut to 8.5).
RESERVE_SCHEDULE = [
    ("2024-07-01", 4.0, 14.0, 1.0,
     "https://cbu.uz/upload/medialibrary/131/3yf80s222ar7dze058c14m0m32z8sm5h/Reserve_Requirement_Ratios_from_1994_-_1_.xlsx"),
    ("2025-04-01", 4.0, 10.5, 1.0,
     "https://cbu.uz/upload/medialibrary/131/3yf80s222ar7dze058c14m0m32z8sm5h/Reserve_Requirement_Ratios_from_1994_-_1_.xlsx"),
    ("2025-10-01", 4.0, 9.5, 1.0,
     "https://cbu.uz/upload/medialibrary/8da/lfdrauhkrb0sxkwcvavv1jqre9s1l506/MMLR_2025Q4_eng.pdf"),
    ("2026-01-01", 4.0, 8.5, 1.0,
     "https://cbu.uz/upload/medialibrary/8da/lfdrauhkrb0sxkwcvavv1jqre9s1l506/MMLR_2025Q4_eng.pdf"),
    ("2026-07-01", 4.0, 7.0, 1.0, RESERVE_PAGE),
]

WORKBOOK_ROWS = {
    "central_government_liabilities_at_cbu":
        ("2.1", "Liabilities to central government", -1),
    "currency_in_circulation_stock": ("2.1", "Currency in circulation", 1),
    "monetary_gold_valuation_stock": ("2.1", "Monetary gold", 1),
    "net_foreign_assets_valuation_stock": ("2.1", "Net foreign assets", 1),
    "monetary_base_stock": ("2.1", "Monetary base", 1),
    "other_liabilities_to_banks_proxy":
        ("2.1", "Other liabilities to other depository corporations", 1),
}

REVISION_POLICIES = {
    "liquidity_review_extraction":
        "Each review edition stored by hash with page evidence; "
        "conflicting extracted values quarantined; missing narrative "
        "fields unavailable, never zero.",
    "bulletin_workbook_table_2_1":
        "Latest validated bulletin workbook each release; revised "
        "editions replace the monthly stock vintage and are recorded "
        "by workbook hash.",
    "bulletin_workbook_table_3_3":
        "Latest validated bulletin workbook each release; revised "
        "editions replace the monthly stock vintage and are recorded "
        "by workbook hash.",
    "cbu_reserve_requirements_page":
        "Reviewed schedule checked against the live CBU page each "
        "release; a mismatch marks the parameters under review "
        "instead of silently rewriting history.",
    "none_validated":
        "No validated series; stays unavailable until an official "
        "machine-readable or review-stated source is verified.",
}


def factor_definition(row):
    (fid, names, category, klass, frequency, unit, measure, sign,
     definition, adapter) = row
    return {
        "id": fid,
        "names": {"uz": names[0], "en": names[1], "ru": names[2]},
        "category": category,
        "class": klass,
        "frequency": frequency,
        "unit": unit,
        "currency": "UZS" if "UZS" in unit else None,
        "measure_type": measure,
        "sign_convention": sign,
        "definition": definition,
        "source_adapter": adapter,
        "revision_policy": REVISION_POLICIES[adapter],
        "validation_status": ("unavailable_no_validated_series"
                              if klass == "unavailable" else "validated"),
    }


def _observation(fid, period, value, source, sha256=None, page=None,
                 sheet=None, end=None):
    row = FACTOR_BY_ID[fid]
    klass = row[3]
    return {
        "factor": fid, "period": period, "end": end, "value": value,
        "unit": row[5], "measure_type": row[6], "class": klass,
        "signed_liquidity_contribution":
            value if klass == "observed_contribution" else None,
        "source": source, "page": page, "sheet": sheet,
        "sha256": sha256, "validation_status": "validated",
    }


def _month_sequence(first, last):
    periods, year, month = [], first.year, first.month
    while date(year, month, 1) <= last:
        periods.append(date(year, month, 1))
        month += 1
        if month == 13:
            year, month = year + 1, 1
    return periods


def parse_workbook_factors(payload, url):
    """Parse bulletin tables 2.1/3.3 monthly stocks (billion -> trillion)."""
    from openpyxl import load_workbook
    digest = hashlib.sha256(payload).hexdigest()
    workbook = load_workbook(io.BytesIO(payload), read_only=True,
                             data_only=True)
    observations = []

    sheet = workbook["2.1"]
    rows = list(sheet.iter_rows(values_only=True))
    flat = [" ".join(str(c).split()) for row in rows for c in row
            if c is not None]
    if "Central bank survey" not in flat or "billions of UZS" not in flat:
        raise ValueError("Bulletin table 2.1 heading/unit not recognised")
    header = next(row for row in rows
                  if row and str(row[0]).strip() == "Indicators")
    dates = []
    for cell in header[1:]:
        if cell is None:
            continue
        dates.append(datetime.strptime(str(cell).strip(), "%d.%m.%y").date())
    if dates != _month_sequence(dates[0], dates[-1]):
        raise ValueError("Bulletin table 2.1 dates are not contiguous months")
    by_label = {str(row[0]).strip(): row for row in rows
                if row and isinstance(row[0], str)}
    required = {label for _, label, _ in WORKBOOK_ROWS.values()} | {
        "Claims on central government", "Net claims on central government",
        "Liabilities to other depository corporations",
        "Liabilities to other sectors"}
    missing = required - set(by_label)
    if missing:
        raise ValueError(f"Bulletin table 2.1 rows missing: {sorted(missing)}")

    def values(label, allow_blank=False):
        row = by_label[label]
        out = [row[1 + i] for i in range(len(dates))]
        if any(v is not None and (not isinstance(v, (int, float))
                                  or not math.isfinite(v)) for v in out):
            raise ValueError(f"Bulletin table 2.1 non-numeric cell: {label}")
        if not allow_blank and any(v is None for v in out):
            raise ValueError(f"Bulletin table 2.1 blank cell: {label}")
        return out

    # Accounting checks before any value is published.
    for i in range(len(dates)):
        net = values("Net claims on central government")[i]
        claims = values("Claims on central government", allow_blank=True)[i]
        # Blank claims cells occur in the genuine workbook; the
        # identity is then checked as net == liabilities, without
        # publishing an invented zero claims value.
        parts = ((claims or 0)
                 + values("Liabilities to central government")[i])
        if abs(net - parts) > 1.0:
            raise ValueError("Table 2.1 government identity failed")
        base = values("Monetary base")[i]
        components = (values("Currency in circulation")[i]
                      + values("Liabilities to other depository corporations")[i]
                      + values("Liabilities to other sectors")[i])
        if abs(base - components) > 1.0:
            raise ValueError("Table 2.1 monetary-base identity failed")
    for fid, (_, label, sign) in WORKBOOK_ROWS.items():
        for day, value in zip(dates, values(label)):
            observations.append(_observation(
                fid, day.isoformat(), sign * value / 1000, url,
                sha256=digest, sheet="2.1"))

    sheet = workbook["3.3"]
    rows = list(sheet.iter_rows(values_only=True))
    flat = [" ".join(str(c).split()) for row in rows for c in row
            if c is not None]
    if "Balance of the required reserves" not in flat \
            or "billions of UZS" not in flat:
        raise ValueError("Bulletin table 3.3 heading/unit not recognised")
    dated = []
    for row in rows:
        if isinstance(row[0], datetime):
            dated.append(row)
    days = [row[0].date() for row in dated]
    if days != _month_sequence(days[0], days[-1]):
        raise ValueError("Bulletin table 3.3 dates are not contiguous months")
    for row in dated:
        total, reserve_account, averaging = row[1], row[2], row[3]
        if not isinstance(total, (int, float)) or not math.isfinite(total):
            raise ValueError("Bulletin table 3.3 non-numeric total")
        # Blank reserve-account cells occur once the averaging ratio
        # reaches 1 (total == averaging amount); no zero is published
        # for the component itself.
        components = [v for v in (reserve_account, averaging)
                      if v is not None]
        if any(not isinstance(v, (int, float)) or not math.isfinite(v)
               for v in components) or not components:
            raise ValueError("Bulletin table 3.3 non-numeric cell")
        if abs(total - sum(components)) > 1.0:
            raise ValueError("Table 3.3 required-reserve identity failed")
        observations.append(_observation(
            "required_reserve_balance_stock", row[0].date().isoformat(),
            total / 1000, url, sha256=digest, sheet="3.3"))
    audit = {"status": "validated", "url": url, "sha256": digest,
             "tables": ["2.1", "3.3"],
             "first": min(dates[0], days[0]).isoformat(),
             "last": max(dates[-1], days[-1]).isoformat(),
             "observations": len(observations)}
    return observations, audit


def parse_reserve_page(payload):
    text = payload.decode("utf-8", "replace") if isinstance(payload, bytes) \
        else str(payload)
    text = re.sub(r"<[^>]+>", " ", text)
    text = " ".join(text.replace("&nbsp;", " ").split())
    effective = re.search(
        r"Reserve Requirement Ratios \(from ([A-Za-z]+) (\d{1,2}), (\d{4})\)",
        text, re.I)
    national = re.search(
        r"in national currency\s+([\d.,]+)\s*percent", text, re.I)
    foreign = re.search(
        r"in foreign currency\s+([\d.,]+)\s*percent", text, re.I)
    averaging = re.search(r"Averaging ratio\s+([\d.,]+)", text, re.I)
    if not (effective and national and foreign and averaging):
        raise ValueError("Reserve-requirements page ratios not recognised")
    month = datetime.strptime(effective.group(1), "%B").month
    return {
        "effective_from": date(int(effective.group(3)), month,
                               int(effective.group(2))).isoformat(),
        "national_currency_percent":
            float(national.group(1).replace(",", ".")),
        "foreign_currency_percent":
            float(foreign.group(1).replace(",", ".")),
        "averaging_ratio": float(averaging.group(1).replace(",", ".")),
        "source": RESERVE_PAGE,
    }


def _reserve_observations(today):
    observations = []
    for index, (start, national, foreign, averaging, source) in \
            enumerate(RESERVE_SCHEDULE):
        end = (RESERVE_SCHEDULE[index + 1][0] if index + 1
               < len(RESERVE_SCHEDULE) else None)
        for fid, value in (
                ("reserve_ratio_national_currency", national),
                ("reserve_ratio_foreign_currency", foreign),
                ("reserve_averaging_ratio", averaging)):
            observations.append(_observation(fid, start, value, source,
                                             end=end))
    return observations


def build_autonomous_factors(quarterly_reviews, workbook_payload=None,
                             workbook_url=None, reserve_page_payload=None,
                             baseline=None, today=None):
    today = today or date.today()
    observations = []
    by_indicator = {}
    for row in quarterly_reviews:
        by_indicator.setdefault(row["indicator"], []).append(row)
    for fid, indicator in REVIEW_MAP.items():
        for row in sorted(by_indicator.get(indicator, []),
                          key=lambda r: r["quarter"]):
            observations.append(_observation(
                fid, row["quarter"], row["value"], row["source"],
                sha256=row.get("sha256"), page=row.get("page")))

    workbook_audit = {"status": "unavailable",
                      "reason": "bulletin workbook not retrieved"}
    monthly = []
    if workbook_payload is not None:
        try:
            monthly, workbook_audit = parse_workbook_factors(
                workbook_payload, workbook_url or STATISTICS_PAGE)
        except Exception as exc:  # preserve verified baseline below
            workbook_audit = {"status": "unavailable",
                              "reason": f"{type(exc).__name__}: {exc}"}
    if not monthly and baseline:
        monthly = [dict(o) for o in baseline.get("observations", [])
                   if o["factor"] in WORKBOOK_ROWS
                   or o["factor"] == "required_reserve_balance_stock"]
        if monthly:
            workbook_audit = {**workbook_audit,
                              "status": "preserved_baseline",
                              "preserved_observations": len(monthly)}
    observations.extend(monthly)

    reserve_audit = {"status": "unavailable",
                     "reason": "reserve page not retrieved",
                     "source": RESERVE_PAGE}
    reserve_mismatch = False
    if reserve_page_payload is not None:
        try:
            current = parse_reserve_page(reserve_page_payload)
            latest = [row for row in RESERVE_SCHEDULE
                      if row[0] <= today.isoformat()][-1]
            matches = (
                current["effective_from"] == latest[0]
                and current["national_currency_percent"] == latest[1]
                and current["foreign_currency_percent"] == latest[2]
                and current["averaging_ratio"] == latest[3])
            reserve_audit = {"status": "validated" if matches
                             else "mismatch_under_review",
                             "current": current}
            reserve_mismatch = not matches
        except Exception as exc:
            reserve_audit = {"status": "unavailable",
                             "reason": f"{type(exc).__name__}: {exc}",
                             "source": RESERVE_PAGE}
    observations.extend(_reserve_observations(today))

    observations.sort(key=lambda o: (o["factor"], o["period"]))
    factors = []
    for row in FACTORS:
        definition = factor_definition(row)
        own = [o for o in observations if o["factor"] == row[0]]
        definition["coverage"] = {
            "first": own[0]["period"] if own else None,
            "last": own[-1]["period"] if own else None,
            "observations": len(own),
        }
        definition["latest"] = (
            {"period": own[-1]["period"], "value": own[-1]["value"],
             "source": own[-1]["source"]} if own else None)
        if row[3] == "unavailable":
            definition["status"] = "unavailable"
        elif not own:
            definition["status"] = "source_unavailable"
        elif reserve_mismatch and row[3] == "parameter":
            definition["status"] = "under_review"
            definition["validation_status"] = \
                "schedule_mismatch_with_live_page"
        else:
            definition["status"] = "validated"
        factors.append(definition)

    result = {
        "schema": 1,
        "sign_rule": ("signed_liquidity_contribution is set only for "
                      "observed_contribution factors; stocks, gross "
                      "flows, volumes, proxies and valuation stocks "
                      "never carry a signed contribution"),
        "factors": factors,
        "observations": observations,
        "audit": {"workbook": workbook_audit,
                  "reserve_requirements": reserve_audit,
                  "quarterly_review_observations": sum(
                      1 for o in observations
                      if o["factor"] in REVIEW_MAP)},
    }
    result["summary"] = summary(result)
    return result


def summary(factors):
    entries = factors["factors"]
    return {
        "factors": len(entries),
        "observations": len(factors["observations"]),
        "by_class": dict(sorted(Counter(
            e["class"] for e in entries).items())),
        "by_status": dict(sorted(Counter(
            e["status"] for e in entries).items())),
        "by_category": dict(sorted(Counter(
            e["category"] for e in entries).items())),
        "signed_contribution_observations": sum(
            1 for o in factors["observations"]
            if o["signed_liquidity_contribution"] is not None),
    }


def validate_autonomous_factors(data, quarterly_reviews=(), previous=None):
    if data.get("schema") != 1:
        raise ValueError("Unexpected autonomous-factor schema")
    entries = data.get("factors", [])
    if [e["id"] for e in entries] != [row[0] for row in FACTORS]:
        raise ValueError("Autonomous-factor registry completeness mismatch")
    for entry, row in zip(entries, FACTORS):
        expected = factor_definition(row)
        for key, value in expected.items():
            if entry.get(key) != value and not (
                    key == "validation_status"
                    and entry.get(key)
                    == "schedule_mismatch_with_live_page"):
                raise ValueError(
                    f"Autonomous-factor definition mismatch: {row[0]}:{key}")
    observations = data.get("observations", [])
    seen = set()
    for obs in observations:
        fid = obs["factor"]
        if fid not in FACTOR_BY_ID:
            raise ValueError(f"Unknown autonomous factor: {fid}")
        row = FACTOR_BY_ID[fid]
        key = (fid, obs["period"])
        if key in seen:
            raise ValueError(f"Duplicate autonomous observation: {key}")
        seen.add(key)
        if obs["unit"] != row[5] or obs["measure_type"] != row[6] \
                or obs["class"] != row[3]:
            raise ValueError(f"Autonomous measure mismatch: {key}")
        if not isinstance(obs["value"], (int, float)) \
                or not math.isfinite(obs["value"]):
            raise ValueError(f"Invalid autonomous value: {key}")
        if not str(obs["source"]).startswith("https://cbu.uz/"):
            raise ValueError(f"Autonomous source not official CBU: {key}")
        if obs.get("sha256") is not None and not re.fullmatch(
                r"[0-9a-f]{64}", obs["sha256"]):
            raise ValueError(f"Autonomous source hash malformed: {key}")
        signed = obs["signed_liquidity_contribution"]
        if row[3] == "observed_contribution":
            if signed != obs["value"]:
                raise ValueError(f"Signed contribution mismatch: {key}")
        elif signed is not None:
            raise ValueError(
                f"Stock/flow/proxy given a signed contribution: {key}")
        if row[3] == "unavailable":
            raise ValueError(f"Unavailable factor has observations: {fid}")
        if row[3] == "proxy_stock" and "proxy" not in fid:
            raise ValueError("Proxy factor not labelled as proxy")
    # Quarterly observations must reproduce the review rows exactly.
    expected_quarterly = {}
    for row in quarterly_reviews:
        for fid, indicator in REVIEW_MAP.items():
            if row["indicator"] == indicator:
                expected_quarterly[(fid, row["quarter"])] = row["value"]
    actual_quarterly = {(o["factor"], o["period"]): o["value"]
                        for o in observations if o["factor"] in REVIEW_MAP}
    if actual_quarterly != expected_quarterly:
        raise ValueError("Autonomous quarterly observations differ from reviews")
    # Monthly stock series must be contiguous when present.
    for fid in list(WORKBOOK_ROWS) + ["required_reserve_balance_stock"]:
        periods = [date.fromisoformat(o["period"]) for o in observations
                   if o["factor"] == fid]
        if periods and periods != _month_sequence(periods[0], periods[-1]):
            raise ValueError(f"Monthly factor coverage has gaps: {fid}")
    # Parameter schedule must match the reviewed schedule exactly.
    for fid, column in (("reserve_ratio_national_currency", 1),
                        ("reserve_ratio_foreign_currency", 2),
                        ("reserve_averaging_ratio", 3)):
        actual = [(o["period"], o["value"], o["end"])
                  for o in observations if o["factor"] == fid]
        expected = [(row[0], row[column],
                     RESERVE_SCHEDULE[i + 1][0]
                     if i + 1 < len(RESERVE_SCHEDULE) else None)
                    for i, row in enumerate(RESERVE_SCHEDULE)]
        if actual != expected:
            raise ValueError(f"Reserve schedule mismatch: {fid}")
    for entry in entries:
        own = [o for o in observations if o["factor"] == entry["id"]]
        coverage = {"first": own[0]["period"] if own else None,
                    "last": own[-1]["period"] if own else None,
                    "observations": len(own)}
        if entry["coverage"] != coverage:
            raise ValueError(
                f"Autonomous coverage mismatch: {entry['id']}")
    if data.get("summary") != summary(data):
        raise ValueError("Autonomous-factor summary mismatch")
    if previous:
        old = {(o["factor"], o["period"])
               for o in previous.get("observations", [])}
        if not old <= seen:
            raise ValueError("Autonomous-factor coverage regressed")
    return True
