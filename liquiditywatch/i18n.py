"""Centralised multilingual dictionary (B19).

Single source for indicator names and unavailable-series explanations in
Uzbek (base old Latin, converted to Cyrillic and latest Latin orthography
by the dashboard script converter / ``uz_script`` below), English and
Russian.  Frontend section dictionaries live in ``dashboard/index.html``
under one ``I18N`` registry; this module is the Python-side counterpart
used by the indicator registry and comparisons so a name is translated
once, not per feature.

Translations are editorial and pending native review; uncertain terms are
listed in ``NATIVE_REVIEW_PENDING`` rather than silently presented as
settled terminology.
"""
import re

LANGUAGES = ("uz", "en", "ru")
SCRIPTS = ("uz-Cyrl", "uz-Latn", "en", "ru")

# Terms whose Uzbek/Russian rendering needs native-speaker confirmation.
NATIVE_REVIEW_PENDING = (
    "excess_correspondent_liquidity",
    "net_monetary_policy_position",
    "main_liquidity_operations_outstanding",
    "budget_organization_term_deposits_placed",
    "derived:implied_reserve_averaging_target",
)

# Quarterly-review indicator names (uz, en, ru); measure type is
# appended separately from MEASURE_LABELS and never merged silently.
REVIEW_NAMES = {'budget_agricultural_fund_contribution': ('Qishloq xo‘jaligi jamg‘armasi hissasi',
                                           'Agricultural fund contribution',
                                           'Вклад сельскохозяйственного фонда'),
 'budget_operations_liquidity_contribution': ('Byudjet operatsiyalari hissasi',
                                              'Budget operations liquidity '
                                              'contribution',
                                              'Вклад бюджетных операций в ликвидность'),
 'budget_organization_term_deposits_placed': ('Byudjet tashkilotlari muddatli '
                                              'depozitlari',
                                              'Budget-organization term deposits '
                                              'placed',
                                              'Срочные депозиты бюджетных организаций'),
 'budget_treasury_single_account_contribution': ('Yagona g‘azna hisobvarag‘i hissasi',
                                                 'Treasury Single Account contribution',
                                                 'Вклад единого казначейского счёта'),
 'budget_ufrd_contribution': ('Tiklanish va taraqqiyot jamg‘armasi hissasi',
                              'UFRD contribution',
                              'Вклад ФРРУ'),
 'cash_circulation_liquidity_contribution': ('Naqd pul muomalasi hissasi',
                                             'Cash circulation liquidity contribution',
                                             'Вклад наличного обращения в ликвидность'),
 'concentration_borrow_top3': ('Konsentratsiya · likvidlik jalb etish (eng faol 3 '
                               'bank)',
                               'Concentration · liquidity borrowing (top 3 banks)',
                               'Концентрация · привлечение ликвидности (3 крупнейших '
                               'банка)'),
 'concentration_lend_top3': ('Konsentratsiya · likvidlik berish (eng faol 3 bank)',
                             'Concentration · liquidity lending (top 3 banks)',
                             'Концентрация · предоставление ликвидности (3 крупнейших '
                             'банка)'),
 'correspondent_balances': ('Vakillik hisobvaraqlari qoldig‘i',
                            'Correspondent balances',
                            'Остатки корреспондентских счетов'),
 'excess_correspondent_liquidity': ('Ortiqcha korrespondent likvidlik',
                                    'Excess correspondent liquidity',
                                    'Избыточная корреспондентская ликвидность'),
 'fx_net_interventions_volume': ('Valyuta intervensiyalari hajmi (sof, yo‘nalishsiz)',
                                 'FX net interventions volume (direction not stated)',
                                 'Объём чистых валютных интервенций (без направления)'),
 'gold_purchases': ('Oltin xaridlari', 'Gold purchases', 'Покупки золота'),
 'government_securities_issuance': ('Davlat qimmatli qog‘ozlari emissiyasi',
                                    'Government securities issuance',
                                    'Эмиссия государственных ценных бумаг'),
 'government_securities_net_liquidity_impact': ('Davlat qimmatli qog‘ozlari sof '
                                                'ta’siri',
                                                'Government securities net liquidity '
                                                'impact',
                                                'Чистое влияние государственных ценных '
                                                'бумаг'),
 'government_securities_outstanding': ('Davlat qimmatli qog‘ozlari qoldig‘i',
                                       'Government securities outstanding',
                                       'Остаток государственных ценных бумаг'),
 'hhi_borrow': ('HHI · jalb etish', 'HHI · borrowing', 'HHI · привлечение'),
 'hhi_lend': ('HHI · berish', 'HHI · lending', 'HHI · предоставление'),
 'interbank_deposit_turnover': ('Banklararo depozitlar aylanmasi',
                                'Interbank deposit turnover',
                                'Оборот межбанковских депозитов'),
 'interbank_repo_turnover': ('Banklararo REPO aylanmasi',
                             'Interbank repo turnover',
                             'Оборот межбанковского РЕПО'),
 'interbank_turnover_total': ('Banklararo aylanma, jami',
                              'Interbank turnover, total',
                              'Межбанковский оборот, всего'),
 'intraday_credit': ('Kun ichidagi kredit', 'Intraday credit', 'Внутридневной кредит'),
 'main_liquidity_operations_outstanding': ('Asosiy likvidlik operatsiyalari qoldig‘i',
                                           'Main liquidity operations outstanding',
                                           'Остаток основных операций ликвидности'),
 'net_monetary_policy_position': ('Sof pul-kredit siyosati pozitsiyasi',
                                  'Net monetary policy position',
                                  'Чистая позиция денежно-кредитной политики'),
 'overnight_deposit_operations': ('Overnayt depozit operatsiyalari',
                                  'Overnight deposit operations',
                                  'Операции овернайт-депозитов'),
 'overnight_repo_operations': ('Overnayt REPO operatsiyalari',
                               'Overnight repo operations',
                               'Операции овернайт-РЕПО'),
 'overnight_share': ('Overnayt ulushi', 'Overnight share', 'Доля овернайт'),
 'reserve_averaging_requirement': ('Zaxiralarni o‘rtachalash talabi',
                                   'Reserve averaging requirement',
                                   'Требование усреднения резервов'),
 'structural_liquidity': ('Tarkibiy likvidlik',
                          'Structural liquidity',
                          'Структурная ликвидность'),
 'uzonia_average': ('UZONIA o‘rtachasi', 'UZONIA average', 'Средняя UZONIA')}

DERIVED_NAMES = {'derived:implied_reserve_averaging_target': ('Zaxiralarni o‘rtachalash talabi '
                                              '(hisoblangan)',
                                              'Implied reserve averaging target',
                                              'Расчётное требование усреднения '
                                              'резервов'),
 'derived:policy_monthly_mean': ('Asosiy stavka, oylik kalendar o‘rtacha',
                                 'Policy rate, monthly calendar mean',
                                 'Основная ставка, среднемесячная календарная'),
 'derived:forecast_benchmarks': ('Prognoz benchmarklari (eksperimental)',
                                 'Forecast benchmarks (experimental)',
                                 'Прогнозные бенчмарки (экспериментально)'),
 'derived:forecast_backtest': ('Prognoz backtesti (rolling-origin)',
                                 'Forecast backtest (rolling-origin)',
                                 'Бэктест прогноза (rolling-origin)'),
 'derived:forecast_models': ('Prognoz modellari (eksperimental)',
                                 'Forecast models (experimental)',
                                 'Прогнозные модели (экспериментально)'),
 'derived:forecast_operations': ('Prognoz operatsiyalari va monitoring',
                                  'Forecast operations and monitoring',
                                  'Операции и мониторинг прогноза'),
 'derived:scenario_simulator': ('Stsenariy simulyatori (hisob-kitob)',
                                  'Scenario simulator (accounting)',
                                  'Симулятор сценариев (учётный)'),
 'derived:forecast_publication': ('Prognoz (model proyeksiyasi)',
                                  'Forecast (model projection)',
                                  'Прогноз (модельная проекция)'),
 'derived:forecast_feasibility': ('Prognoz imkoniyati auditi',
                                  'Forecast feasibility audit',
                                  'Аудит возможности прогноза'),
 'derived:uzonia_policy_spread': ('UZONIA − asosiy stavka spredi',
                                  'UZONIA–policy spread',
                                  'Спред UZONIA к основной ставке')}

# Explicitly unavailable comparison series: (id, names, frequency, reason en).
UNAVAILABLE = [('unavailable:corridor_bounds',
  ('Foiz koridori chegaralari',
   'Interest-rate corridor bounds',
   'Границы процентного коридора'),
  'daily',
  'Corridor bounds are not in the verified snapshot; only the policy rate and the '
  'UZONIA spread are shown.'),
 ('unavailable:inflation_cpi',
  ('Inflyatsiya (iste’mol narxlari)',
   'Inflation (consumer prices)',
   'Инфляция (потребительские цены)'),
  'monthly',
  'No validated monthly inflation series has been ingested.'),
 ('unavailable:exchange_rate',
  ('Valyuta kursi (so‘m/dollar)',
   'Exchange rate (UZS per USD)',
   'Валютный курс (сум за доллар)'),
  'daily',
  'No validated exchange-rate series has been ingested; quarterly FX intervention '
  'volume is available without direction.'),
 ('unavailable:bank_deposits_total',
  ('Bank depozitlari, jami qoldiq',
   'Bank deposits, total stock',
   'Депозиты банков, общий остаток'),
  'monthly',
  'Total bank deposits are not ingested; monthly interbank deposit outstanding is a '
  'different, narrower stock.'),
 ('unavailable:bank_loans_total',
  ('Bank kreditlari, jami qoldiq',
   'Bank loans, total stock',
   'Кредиты банков, общий остаток'),
  'monthly',
  'No validated bank-loan stock series has been ingested.'),
 ('unavailable:monetary_aggregates_broad',
  ('Pul agregatlari (M1/M2)',
   'Broad monetary aggregates (M1/M2)',
   'Денежные агрегаты (M1/M2)'),
  'monthly',
  'Only the monetary base stock is ingested; M1/M2 are not.'),
 ('unavailable:fx_interventions_signed',
  ('Valyuta intervensiyalari (ishorali)',
   'FX interventions, signed flow',
   'Валютные интервенции со знаком'),
  'quarterly',
  'CBU states net intervention volume without sale/purchase direction in the extracted '
  'reviews.'),
 ('unavailable:government_spending_gross',
  ('Davlat xarajatlari (yalpi)',
   'Government spending (gross)',
   'Государственные расходы (валовые)'),
  'quarterly',
  'Gross spending is not assumed to create bank liquidity; the stated '
  'budget-operations contribution is available instead.')]

REASONS_I18N = {'unavailable:bank_deposits_total': ('Bank depozitlarining jami qoldig‘i kiritilmagan; '
                                     'oylik banklararo depozit qoldig‘i torroq, boshqa '
                                     'qoldiq.',
                                     'Общий остаток депозитов банков не загружен; '
                                     'ежемесячный остаток межбанковских депозитов — '
                                     'другой, более узкий остаток.'),
 'unavailable:bank_loans_total': ('Tekshirilgan bank kreditlari qoldig‘i qatori '
                                  'kiritilmagan.',
                                  'Проверенный ряд остатка банковских кредитов не '
                                  'загружен.'),
 'unavailable:corridor_bounds': ('Foiz koridori chegaralari tekshirilgan nusxada yo‘q; '
                                 'faqat asosiy stavka va UZONIA spredi ko‘rsatilgan.',
                                 'Границы процентного коридора отсутствуют в '
                                 'проверенном снимке; показаны только основная ставка '
                                 'и спред UZONIA.'),
 'unavailable:exchange_rate': ('Tekshirilgan valyuta kursi qatori kiritilmagan; '
                               'choraklik intervensiya hajmi yo‘nalishsiz mavjud.',
                               'Проверенный ряд валютного курса не загружен; '
                               'квартальный объём интервенций доступен без '
                               'направления.'),
 'unavailable:fx_interventions_signed': ('MB sof intervensiya hajmini sotish/xarid '
                                         'yo‘nalishisiz e’lon qiladi.',
                                         'ЦБ публикует объём чистых интервенций без '
                                         'направления продажи/покупки.'),
 'unavailable:government_spending_gross': ('Yalpi xarajatlar bank likvidligini '
                                           'yaratadi deb olinmaydi; e’lon qilingan '
                                           'byudjet hissasi mavjud.',
                                           'Валовые расходы не считаются создающими '
                                           'банковскую ликвидность; доступен '
                                           'заявленный вклад бюджетных операций.'),
 'unavailable:inflation_cpi': ('Tekshirilgan oylik inflyatsiya qatori kiritilmagan.',
                               'Проверенный ежемесячный ряд инфляции не загружен.'),
 'unavailable:monetary_aggregates_broad': ('Faqat pul bazasi qoldig‘i kiritilgan; '
                                           'M1/M2 mavjud emas.',
                                           'Загружен только остаток денежной базы; '
                                           'M1/M2 отсутствуют.')}

# Measure-type labels (uz, en, ru).  Appended to review-indicator names so
# quarterly averages, cumulative flows and end-period stocks are never
# presented as the same measure in any language.
MEASURE_LABELS = {
    "quarterly_average_stock": ("choraklik o‘rtacha qoldiq",
                                "quarterly average stock",
                                "среднеквартальный остаток"),
    "quarterly_average_daily_balance": ("choraklik o‘rtacha kunlik qoldiq",
                                        "quarterly average daily balance",
                                        "среднедневной остаток за квартал"),
    "quarterly_average_daily_outstanding": (
        "choraklik o‘rtacha kunlik qoldiq",
        "quarterly average daily outstanding",
        "среднедневной остаток за квартал"),
    "quarterly_average_daily_volume": ("choraklik o‘rtacha kunlik hajm",
                                       "quarterly average daily volume",
                                       "среднедневной объём за квартал"),
    "cumulative_quarterly_flow": ("choraklik jami oqim",
                                  "cumulative quarterly flow",
                                  "поток за квартал"),
    "cumulative_quarterly_volume": ("choraklik jami hajm",
                                    "cumulative quarterly volume",
                                    "объём за квартал"),
    "cumulative_quarterly_flow_share": ("choraklik oqimdagi ulush",
                                        "share of quarterly flow",
                                        "доля в потоке за квартал"),
    "end_period_stock": ("davr oxiridagi qoldiq", "end-period stock",
                         "остаток на конец периода"),
    "end_period": ("davr oxiri", "end of period", "конец периода"),
    "quarterly_average_share": ("choraklik o‘rtacha ulush",
                                "quarterly average share",
                                "среднеквартальная доля"),
    "quarterly_average_rate": ("choraklik o‘rtacha stavka",
                               "quarterly average rate",
                               "среднеквартальная ставка"),
}


def review_name(indicator, measure=None):
    """Trilingual review-indicator name, measure label appended if known."""
    names = REVIEW_NAMES.get(indicator)
    if names is None:
        return None
    if measure in MEASURE_LABELS:
        labels = MEASURE_LABELS[measure]
        return tuple(f"{name} · {label}"
                     for name, label in zip(names, labels))
    return names


# --- Uzbek script conversion (mirror of dashboard uzScript) -------------
# Base Uzbek text is stored in the older Latin orthography (o‘, g‘, sh,
# ch).  ``uz-Latn`` renders the latest orthography (ö, ğ, ş, ç);
# ``uz-Cyrl`` renders Cyrillic.  Formula symbols and proper names stay
# Latin in both scripts so L = C - R + A - P does not mix alphabets.
_KEEP_LATIN = {
    "UZONIA", "REPO", "CSV", "JSON", "PDF", "Excel", "UTC", "RemitWatch",
    "LiquidityWatch", "Pearson", "HHI", "UZS", "USD", "cbu", "uz", "X", "Y", "L", "C",
    "R", "A", "P", "Q", "UZ",
}
_WORD = re.compile(r"[A-Za-z‘’]+")
_CYRILLIC_WORDS = (
    ("byulleten", "бюллетень"), ("еньlar", "енlar"),
    ("valyuta", "валюта"), ("inflyatsiya", "инфляция"),
    ("korrelatsiya", "корреляция"), ("konsentratsiya", "концентрация"),
    ("operatsiya", "операция"), ("koeffitsiyent", "коэффициент"),
    ("inersiya", "инерция"), ("persentil", "перцентиль"),
    ("meъyor", "меъёр"),
)
_LETTERS = dict(zip("abdefghijklmnopqrstuvxyz",
                    "абдефгҳижклмнопқрстувхйз"))


def _convert_word(word, script):
    if word in _KEEP_LATIN:
        return word
    if script == "uz-Latn":
        out = (word.replace("O‘", "Ö").replace("o‘", "ö")
               .replace("G‘", "Ğ").replace("g‘", "ğ")
               .replace("SH", "Ş").replace("Sh", "Ş").replace("sh", "ş")
               .replace("CH", "Ç").replace("Ch", "Ç").replace("ch", "ç"))
        return out.upper() if word.isupper() and len(word) > 1 else out
    if word == "AQSH":
        return "АҚШ"
    if word.startswith("MB") and word[2:].islower():
        return "МБ" + _convert_word(word[2:], script)
    lower = word.lower().replace("o‘", "ў").replace("g‘", "ғ") \
        .replace("sh", "ш").replace("ch", "ч").replace("’", "ъ")
    for old, new in _CYRILLIC_WORDS:
        lower = lower.replace(old, new)
    lower = re.sub(r"yo(?!‘)", "ё", lower).replace("ya", "я") \
        .replace("yu", "ю").replace("ye", "е")
    lower = re.sub(r"^e", "э", lower)
    lower = "".join(_LETTERS.get(c, c) for c in lower)
    if word.isupper() and len(word) > 1:
        return lower.upper()
    return lower[:1].upper() + lower[1:] if word[:1].isupper() else lower


def uz_script(value, script):
    """Convert base-Latin Uzbek text (str/list/dict) to a script variant."""
    if isinstance(value, list):
        return [uz_script(item, script) for item in value]
    if isinstance(value, dict):
        return {key: uz_script(item, script) for key, item in value.items()}
    if not isinstance(value, str):
        return value
    return _WORD.sub(lambda m: _convert_word(m.group(0), script), value)


def audit_names(named):
    """Missing/empty language slots in {id: (uz, en, ru)} mappings."""
    missing = []
    for identifier, names in sorted(named.items()):
        for lang, value in zip(LANGUAGES, names):
            if not value or not str(value).strip():
                missing.append((identifier, lang))
    return missing
