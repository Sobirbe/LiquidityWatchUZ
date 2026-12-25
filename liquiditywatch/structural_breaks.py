"""Institutional structural-break registry (B13).

Reviewed institutional changes that can shift levels, definitions or
interpretation of LiquidityWatch series.  Every record is sourced to an
official CBU or lex.uz page/PDF fetched and hashed on the retrieval date.
Announcement and effective dates are kept separate; month/year/period
precision is explicit and never silently promoted to a day.  Future steps
are ``scheduled`` and must never be treated as realised.  Model-use flags
are guidance, not proof of a statistical break: ``dummy``/``sample_split``
mean a modeller may justify testing them, ``annotation_only`` means the
record is context for charts and interpretation.
"""
from collections import Counter
from datetime import date
import re
from urllib.parse import urlsplit

SCHEMA = "liquiditywatch.structural_breaks.v1"
RETRIEVED = "2026-12-25"

CATEGORIES = {
    "fx_regime", "monetary_framework", "policy_rate", "interest_rate_corridor",
    "benchmark_rate", "reserve_requirements", "banking_reform",
    "monetary_instruments", "statistical_publication",
}
STATUSES = {"realised", "ongoing", "scheduled", "unresolved"}
VERIFICATION = {
    "verified_official", "verified_official_review",
    "partially_verified", "unresolved",
}
PRECISIONS = {"day", "month", "year", "period", "unknown"}
DIRECTIONS = {
    "liquidity_increasing", "liquidity_decreasing", "ambiguous",
    "measurement_only", "framework_only",
}
CHART_VIEWS = {"policy", "liquidity"}

SOURCES = {
    "pf5177": {"publisher": "lex.uz", "url": "https://lex.uz/uz/docs/3326421",
               "page": None,
               "sha256": "bf9eef9b22b16320be0848331a44f3c092746bdc732c906bae2351a0aef9a541"},
    "pf5992": {"publisher": "lex.uz", "url": "https://lex.uz/uz/docs/4811025",
               "page": None,
               "sha256": "dca9591ef8b48d7d54b0b9705ba6790ae6e1135c959cbccdaf9acd317db3d8bd"},
    "cbu_concept": {"publisher": "Central Bank of Uzbekistan",
                    "url": "https://cbu.uz/en/monetary-policy/concept/", "page": None,
                    "sha256": "950067e95705c7190080627460131d6805a710b212a66830b4ba05952251ac66"},
    "cbu_policy_rate": {"publisher": "Central Bank of Uzbekistan",
                        "url": "https://cbu.uz/en/monetary-policy/refinancing-rate/",
                        "page": None,
                        "sha256": "0276c46b8ecd108948aac0a9bef634ed4c9f6debc5efbab421521776480ef347"},
    "cbu_operations": {"publisher": "Central Bank of Uzbekistan",
                       "url": "https://cbu.uz/en/monetary-policy/operations/about/",
                       "page": None,
                       "sha256": "88a91432303d86a06215464d2519d41720b0a0f95a712b4a41af4137f5bea01d"},
    "cbu_corridor_2021": {"publisher": "Central Bank of Uzbekistan",
                          "url": "https://cbu.uz/en/press_center/releases/541846/",
                          "page": None,
                          "sha256": "9588d907cd245a063b17195e455062c30e06017f994143c4d138955dfb02e706"},
    "cbu_uzonia_target": {"publisher": "Central Bank of Uzbekistan",
                          "url": "https://cbu.uz/en/monetary-policy/publications/press-releases/784090/",
                          "page": None,
                          "sha256": "1c0fdba8458bf01927d3dee013e51ab5554b507acf705891563edc4d9bdeff62"},
    "cbu_uzonia_2025": {"publisher": "Central Bank of Uzbekistan",
                        "url": "https://cbu.uz/en/press_center/news/2671408/", "page": None,
                        "sha256": "ad6b388dc7c010ef9b698d2a2b93fc33cb105ec6e8695c406ecaadbcc6850023"},
    "cbu_reserve_page": {"publisher": "Central Bank of Uzbekistan",
                         "url": "https://cbu.uz/en/monetary-policy/standards-required-reserves/",
                         "page": None,
                         "sha256": "1251cfc4c59445e5a1f7874bd796565e79438222113346196eef0795c1ebf899"},
    "cbu_reserve_2024": {"publisher": "Central Bank of Uzbekistan",
                         "url": "https://cbu.uz/en/monetary-policy/publications/press-releases/1729511/",
                         "page": None,
                         "sha256": "bb2e6c60b74ed4dc4c69931b3bbe6c99c8450ff5b8958dc1a24ced6eaac36aa3"},
    "mmlr_2025q3": {"publisher": "Central Bank of Uzbekistan",
                    "url": "https://cbu.uz/upload/medialibrary/38b/5bg207kc5d33u18owodha70obnnv010g/MMLR_eng.pdf",
                    "page": None,
                    "sha256": "8782a07415dd3f4f637825fb56be008b770ee976de9952bfcf5244b6f4373dbd"},
    "mmlr_2025q4": {"publisher": "Central Bank of Uzbekistan",
                    "url": "https://cbu.uz/upload/medialibrary/8da/lfdrauhkrb0sxkwcvavv1jqre9s1l506/MMLR_2025Q4_eng.pdf",
                    "page": None,
                    "sha256": "aad6722a89d3c34489f3c6549f9e4e2d7fe38901ae1da1636a51756f97086e0f"},
    "cbu_repo_2026": {"publisher": "Central Bank of Uzbekistan",
                      "url": "https://cbu.uz/en/press_center/news/4194168/", "page": None,
                      "sha256": "0f737bce6edef0846fde5f81f5f22882bdfa4bf4f4327ed9465277f20c65c3b2"},
    "cbu_cbuss": {"publisher": "Central Bank of Uzbekistan",
                  "url": "https://cbu.uz/en/press_center/releases/5096992/", "page": None,
                  "sha256": "3dc7a5f5f3d65250cff58ebae59137f0eb575b7ea41dc8dcf1120eb8f44c8f61"},
}

LIQ = ["aggregate_liquidity/daily:correspondent",
       "aggregate_liquidity/daily:reserve_deviation",
       "aggregate_liquidity/daily:absorption",
       "aggregate_liquidity/daily:provision",
       "derived:structural_liquidity"]
RES = ["factor:reserve_ratio_foreign_currency",
       "factor:reserve_ratio_national_currency",
       "factor:reserve_averaging_ratio",
       "derived:implied_reserve_averaging_target",
       "aggregate_liquidity/daily:reserve_deviation",
       "derived:structural_liquidity"]
UZONIA = ["uzonia/daily:rate", "derived:uzonia_policy_spread", "policy"]


def _b(id, category, announced, effective, precision, status, titles,
       descriptions, affected, direction, mechanism, source, verification,
       uncertainty, dummy=False, split=False, annotation=True, views=(),
       end=None):
    return {
        "id": id, "category": category, "announced_date": announced,
        "effective_date": effective, "end_date": end,
        "date_precision": precision, "status": status,
        "title": dict(zip(("uz", "en", "ru"), titles)),
        "description": dict(zip(("uz", "en", "ru"), descriptions)),
        "affected_indicators": list(affected),
        "expected_direction": direction, "mechanism": mechanism,
        "source": {**SOURCES[source], "retrieved_at": RETRIEVED},
        "verification_status": verification, "uncertainty": uncertainty,
        "model_use": {"annotation": annotation, "dummy": dummy,
                      "sample_split": split,
                      "annotation_only": annotation and not dummy and not split},
        "chart_views": list(views),
    }


BREAKS = (
    _b("fx_liberalisation_2017", "fx_regime", "2017-09-02", "2017-09-05", "day",
       "realised",
       ("Valyuta siyosati liberallashtirildi", "Foreign-exchange policy liberalised",
        "Либерализация валютной политики"),
       ("PF-5177: bozor mexanizmlari asosida valyuta kursi, joriy xalqaro operatsiyalar uchun valyutani erkin sotib olish va sotish.",
        "Decree PF-5177: market-based exchange rate and free purchase/sale of foreign currency for current international transactions.",
        "Указ PF-5177: рыночный валютный курс и свободная покупка/продажа валюты по текущим международным операциям."),
       ["policy", "remittances", "factor:fx_net_interventions_volume"],
       "ambiguous",
       "Removes administrative FX allocation; affects FX liquidity, dollarisation and the transmission of FX operations to soum liquidity.",
       "pf5177", "partially_verified",
       "Decree date and provisions verified on lex.uz; the 2017-09-05 effective date rests on secondary reporting, not yet confirmed in the decree text.",
       dummy=True, split=True, views=("policy",)),
    _b("policy_rate_introduction_2020", "policy_rate", None, "2020-01-01", "day",
       "realised",
       ("Asosiy stavka joriy etildi", "Policy rate introduced",
        "Введена основная ставка"),
       ("2020-yil 1-yanvardan asosiy stavka pul-kredit siyosatining asosiy maqsadli ko‘rsatkichi bo‘ldi; qayta moliyalash stavkasi amalda unga teng qoldi.",
        "From 1 January 2020 the policy rate became the main target indicator of monetary policy; the refinancing rate remained equal in practice.",
        "С 1 января 2020 года основная ставка стала главным целевым показателем денежно-кредитной политики; ставка рефинансирования фактически осталась равной ей."),
       ["policy", "derived:uzonia_policy_spread"], "framework_only",
       "Changes the meaning of the published policy-rate series; pre-2020 values are the refinancing rate.",
       "cbu_policy_rate", "verified_official",
       "Announcement/decree date not verified from the fetched page; effective date is explicit.",
       dummy=True, split=True, views=("policy",)),
    _b("inflation_targeting_framework_2020", "monetary_framework", None, "2020",
       "year", "realised",
       ("Inflyatsiyani targetlash rejimi", "Inflation-targeting framework",
        "Режим инфляционного таргетирования"),
       ("2020-yildan Markaziy bank inflyatsiyani targetlash rejimida siyosat yuritadi; inflyatsiya maqsadi 5%, valyuta kursi erkin suzadi.",
        "Since 2020 the Central Bank conducts policy under inflation targeting; the inflation target is 5% and the exchange rate floats freely.",
        "С 2020 года Центральный банк проводит политику в режиме инфляционного таргетирования; цель по инфляции — 5%, курс свободно плавает."),
       ["policy", "uzonia/daily:rate"], "framework_only",
       "Regime change in how the policy rate and operations respond to inflation; not a level shift in liquidity by itself.",
       "cbu_concept", "verified_official",
       "Exact start day and decree date (UP-5877) not verified from the fetched page; year precision only.",
       split=True, views=("policy",)),
    _b("banking_reform_strategy_2020_2025", "banking_reform", "2020-05-12",
       "2020-05-12", "period", "realised",
       ("Bank tizimini isloh qilish strategiyasi 2020–2025",
        "Banking-system reform strategy 2020–2025",
        "Стратегия реформирования банковской системы 2020–2025"),
       ("PF-5992: davlat banklarini transformatsiya qilish, davlat ulushlarini sotish, nodavlat banklar aktivlari ulushini 2025-yilgacha 15%dan 60%ga oshirish.",
        "Decree PF-5992: transform state-owned banks, sell state shares, raise non-state banks' asset share from 15% to 60% by 2025.",
        "Указ PF-5992: трансформация государственных банков, продажа государственных долей, рост доли активов негосударственных банков с 15% до 60% к 2025 году."),
       ["borrow_top3", "lend_top3",
        "review:concentration_borrow_top3:quarterly_average_share",
        "review:concentration_lend_top3:quarterly_average_share"],
       "ambiguous",
       "Gradual ownership/funding-structure change; can shift concentration and state-vs-private liquidity distribution over years, not on one day.",
       "pf5992", "verified_official",
       "Multi-year programme; no single effective break day. Annotation/sample-split caution only.",
       split=True, end="2025-12-31"),
    _b("corridor_widening_2021", "interest_rate_corridor", "2021-07-29",
       "2021-08-01", "day", "realised",
       ("Foiz koridori ±2 foiz bandiga kengaytirildi",
        "Interest-rate corridor widened to ±2 percentage points",
        "Процентный коридор расширен до ±2 процентных пунктов"),
       ("2021-yil 1-avgustdan likvidlik berish asosiy stavkadan 2 f.b. yuqori, jalb etish 2 f.b. past stavkada amalga oshiriladi.",
        "From 1 August 2021 liquidity provision is priced 2 pp above and absorption 2 pp below the policy rate.",
        "С 1 августа 2021 года предоставление ликвидности — на 2 п.п. выше, а абсорбирование — на 2 п.п. ниже основной ставки."),
       ["policy", "uzonia/daily:rate", "derived:uzonia_policy_spread"],
       "framework_only",
       "Widens the band within which overnight rates can move without triggering standing facilities; affects rate volatility, not liquidity levels directly.",
       "cbu_corridor_2021", "verified_official",
       "Prior corridor width not encoded until verified from the release text.",
       dummy=True, views=("policy",)),
    _b("corridor_introduction_unresolved", "interest_rate_corridor", None, None,
       "unknown", "unresolved",
       ("Foiz koridori joriy etilgan sana aniqlanmagan",
        "Interest-rate corridor introduction date unresolved",
        "Дата введения процентного коридора не установлена"),
       ("Hozirgi ±2 f.b. koridor rasman tasdiqlangan, ammo koridor ilk bor joriy etilgan sana birlamchi rasmiy manbada topilmadi.",
        "The current ±2 pp corridor is officially confirmed, but no primary official source for its original introduction date was found.",
        "Действующий коридор ±2 п.п. официально подтверждён, но первичный официальный источник даты его первоначального введения не найден."),
       ["policy", "uzonia/daily:rate"], "framework_only",
       "Without a verified date this record must not be used as a dummy, split or chart annotation.",
       "cbu_operations", "unresolved",
       "Secondary literature suggests an early-2020 operating framework; not encoded as fact.",
       annotation=False),
    _b("deposit_auction_fixed_rate_2022", "monetary_instruments", None, "2022-03",
       "month", "realised",
       ("Depozit auksionlari: qat’iy stavka, to‘liq qondirish",
        "Deposit auctions move to fixed rate, full allotment",
        "Депозитные аукционы: фиксированная ставка, полное удовлетворение"),
       ("2022-yil martdan likvidlik jalb etish depozit auksionlari qat’iy stavka va to‘liq qondirish tartibida o‘tkaziladi.",
        "From March 2022 liquidity-absorption deposit auctions use a fixed rate with full allotment.",
        "С марта 2022 года депозитные аукционы по абсорбированию ликвидности проводятся по фиксированной ставке с полным удовлетворением заявок."),
       LIQ, "ambiguous",
       "Changes how much surplus banks place at the Central Bank at the announced rate; affects absorption composition.",
       "cbu_operations", "verified_official",
       "Exact day in March 2022 not stated on the fetched page; month precision.",
       views=("liquidity",)),
    _b("uzonia_methodology_2022", "benchmark_rate", "2022-07-21", "2022-07-21",
       "day", "realised",
       ("UZONIA metodologiyasi tasdiqlandi", "UZONIA methodology approved",
        "Утверждена методология UZONIA"),
       ("Markaziy bank Boshqaruvi UZONIA hisoblash metodologiyasini 2022-yil 21-iyulda tasdiqladi.",
        "The Central Bank Board approved the UZONIA calculation methodology on 21 July 2022.",
        "Правление Центрального банка утвердило методологию расчёта UZONIA 21 июля 2022 года."),
       UZONIA, "measurement_only",
       "Defines the overnight benchmark; series values before approval may rest on a predecessor calculation.",
       "cbu_uzonia_target", "verified_official",
       "First publication date not verified; the stored series starts before methodology approval, so series start is not the introduction date.",
       dummy=True, split=True, views=("policy",)),
    _b("uzonia_operational_target_2022", "monetary_framework", "2022-12-15",
       "2022-12-15", "day", "realised",
       ("Operatsion maqsad: UZONIA asosiy stavkaga yaqin",
        "Operational target: UZONIA close to the policy rate",
        "Операционная цель: UZONIA вблизи основной ставки"),
       ("2022-yil 15-dekabrdan operatsion maqsad UZONIAning foiz koridori ichida asosiy stavkaga yaqin shakllanishi bo‘ldi.",
        "From 15 December 2022 the operational target is formation of UZONIA close to the policy rate within the corridor.",
        "С 15 декабря 2022 года операционная цель — формирование UZONIA вблизи основной ставки внутри коридора."),
       UZONIA, "framework_only",
       "Tightens the intended link between operations, structural liquidity and the overnight rate.",
       "cbu_uzonia_target", "verified_official",
       "Board decision date verified; implementation is continuous, not a one-day level shift.",
       dummy=True, views=("policy",)),
    _b("reserve_reform_2024", "reserve_requirements", "2024-06-13", "2024-07-01",
       "day", "realised",
       ("Valyuta zaxira normasi 18%dan 14%ga, o‘rtachalash 100%ga",
        "FX reserve ratio 18% to 14%; averaging ratio to 100%",
        "Норма резервов по валюте с 18% до 14%; усреднение до 100%"),
       ("2024-yil 1-iyuldan xorijiy valyutadagi majburiyatlar bo‘yicha zaxira normasi 14%, o‘rtachalash koeffitsiyenti 100% bo‘ldi; 3,0 trln so‘m banklarga qaytdi.",
        "From 1 July 2024 the FX reserve ratio fell to 14% and the averaging ratio rose to 100%; 3.0 trillion UZS returned to banks.",
        "С 1 июля 2024 года норма резервов по валютным обязательствам снижена до 14%, коэффициент усреднения повышен до 100%; банкам возвращено 3,0 трлн сумов."),
       RES, "liquidity_increasing",
       "Lower required reserves and full averaging release correspondent balances and raise measured excess liquidity.",
       "cbu_reserve_2024", "verified_official",
       "Announced together with the 2025–2030 base-expansion programme (separate records).",
       dummy=True, split=True, views=("liquidity",)),
    _b("reserve_base_reform_start_2025", "reserve_requirements", "2024-06-13",
       "2025-04-01", "day", "realised",
       ("Zaxira bazasini kengaytirish boshlandi; valyuta normasi 10,5%",
        "Reserve-base expansion begins; FX ratio 10.5%",
        "Начало расширения базы резервов; норма по валюте 10,5%"),
       ("2025-yil apreldan zaxira bazasiga yangi hisobvaraqlar bosqichma-bosqich kiritiladi; xorijiy valyuta normasi 10,5%ga tushirildi.",
        "From April 2025 new accounts are gradually included in the reserve base; the FX ratio was cut to 10.5%.",
        "С апреля 2025 года в базу резервов постепенно включаются новые счета; норма по валюте снижена до 10,5%."),
       RES + ["factor:reserve_base_inclusion_schedule"], "ambiguous",
       "Base expansion raises required reserves while ratio cuts offset it; net liquidity effect depends on each step's calibration.",
       "mmlr_2025q4", "verified_official_review",
       "Exact base-inclusion schedule through 2030 is not published in the fetched sources.",
       dummy=True, views=("liquidity",)),
    _b("uzonia_repo_base_2025", "benchmark_rate", "2025-07-25", "2025-08-01",
       "day", "realised",
       ("UZONIA bazasi REPO bitimlariga o‘tkazildi",
        "UZONIA calculation base switched to REPO transactions",
        "База расчёта UZONIA переведена на сделки РЕПО"),
       ("2025-yil 1-avgustdan UZONIA overnayt depozitlar o‘rniga overnayt REPO bitimlari asosida hisoblanadi.",
        "From 1 August 2025 UZONIA is calculated from overnight REPO transactions instead of overnight deposits.",
        "С 1 августа 2025 года UZONIA рассчитывается по сделкам овернайт РЕПО вместо овернайт депозитов."),
       UZONIA, "measurement_only",
       "Definition change: pre/post values are not a single homogeneous series; level/spread comparisons across the date need a break dummy or split.",
       "cbu_uzonia_2025", "verified_official",
       "Board approval 2025-07-25 (decision 18/1) and effective date both verified.",
       dummy=True, split=True, views=("policy",)),
    _b("absorption_cbu_bonds_2025", "monetary_instruments", None, "2025-08-01",
       "day", "realised",
       ("Asosiy jalb etish: 1 haftalik Markaziy bank obligatsiyalari",
        "Main absorption switches to 1-week Central Bank bonds",
        "Основное абсорбирование: недельные облигации Центрального банка"),
       ("2025-yil 1-avgustdan asosiy jalb etish operatsiyalari 1 haftalik depozit auksionlaridan 1 haftalik Markaziy bank obligatsiyalariga o‘tkazildi.",
        "From 1 August 2025 main absorption operations moved from 1-week deposit auctions to 1-week Central Bank bonds.",
        "С 1 августа 2025 года основные операции абсорбирования переведены с недельных депозитных аукционов на недельные облигации Центрального банка."),
       LIQ, "ambiguous",
       "Instrument substitution within absorption; composition and tradability change, structural liquidity need not.",
       "mmlr_2025q3", "verified_official_review",
       "Described by CBU as a temporary operational-mechanism change; announcement date not verified.",
       dummy=True, views=("liquidity",)),
    _b("reserve_base_scope_2025q4", "reserve_requirements", None, "2025-10-01",
       "day", "realised",
       ("Zaxira bazasi qamrovi 10%dan 15%ga; valyuta normasi 9,5%",
        "Reserve-base scope 10% to 15%; FX ratio 9.5%",
        "Охват базы резервов с 10% до 15%; норма по валюте 9,5%"),
       ("2025-yil 1-oktabrdan zaxira bazasi qamrovi 15%ga oshirildi, ta’sirni yumshatish uchun valyuta normasi 9,5%ga tushirildi.",
        "From 1 October 2025 reserve-base scope rose to 15% and the FX ratio was cut to 9.5% to mitigate the impact.",
        "С 1 октября 2025 года охват базы резервов повышен до 15%, а норма по валюте снижена до 9,5% для смягчения эффекта."),
       RES, "ambiguous",
       "Wider base raises required reserves; simultaneous ratio cut offsets it by design.",
       "mmlr_2025q4", "verified_official_review",
       "Scope percentages are as stated in the review; underlying account list not published in fetched sources.",
       dummy=True, views=("liquidity",)),
    _b("reserve_ratio_2026_01", "reserve_requirements", None, "2026-01-01",
       "day", "realised",
       ("Valyuta zaxira normasi 8,5%", "FX reserve ratio cut to 8.5%",
        "Норма резервов по валюте снижена до 8,5%"),
       ("2026-yil 1-yanvardan xorijiy valyutadagi majburiyatlar bo‘yicha zaxira normasi 8,5%.",
        "From 1 January 2026 the FX reserve ratio is 8.5%.",
        "С 1 января 2026 года норма резервов по валютным обязательствам составляет 8,5%."),
       RES, "liquidity_increasing",
       "Ratio cut releases required reserves, partly or fully offsetting concurrent base expansion.",
       "mmlr_2025q4", "verified_official_review",
       "A concurrent base-scope step (reported 15% to 20% in secondary channels) is not verified from an official page and is not encoded.",
       dummy=True, views=("liquidity",)),
    _b("reserve_ratio_2026_07", "reserve_requirements", None, "2026-07-01",
       "day", "realised",
       ("Valyuta zaxira normasi 7%", "FX reserve ratio cut to 7%",
        "Норма резервов по валюте снижена до 7%"),
       ("2026-yil 1-iyuldan milliy valyuta normasi 4%, xorijiy valyuta normasi 7%, o‘rtachalash koeffitsiyenti 1,0.",
        "From 1 July 2026 the national-currency ratio is 4%, the FX ratio 7% and the averaging ratio 1.0.",
        "С 1 июля 2026 года норма по национальной валюте — 4%, по иностранной — 7%, коэффициент усреднения — 1,0."),
       RES, "liquidity_increasing",
       "Further ratio cut within the phased base-expansion programme.",
       "cbu_reserve_page", "verified_official",
       "Current-ratio page; announcement date not verified.",
       dummy=True, views=("liquidity",)),
    _b("absorption_repo_2026", "monetary_instruments", None, "2026-07-16", "day",
       "realised",
       ("Asosiy jalb etish: 7 kunlik REPO auksionlari",
        "Main absorption switches to 7-day REPO auctions",
        "Основное абсорбирование: 7-дневные аукционы РЕПО"),
       ("2026-yil 16-iyuldan 7 kunlik REPO auksionlari 7 kunlik Markaziy bank obligatsiyalari o‘rniga asosiy jalb etish vositasi bo‘ldi.",
        "From 16 July 2026, 7-day REPO auctions replaced 7-day Central Bank bonds as the main absorption instrument.",
        "С 16 июля 2026 года 7-дневные аукционы РЕПО заменили 7-дневные облигации Центрального банка как основной инструмент абсорбирования."),
       LIQ, "ambiguous",
       "Instrument substitution; pricing from the yield curve and removal of maturity-gap/circulation restrictions may change take-up.",
       "cbu_repo_2026", "verified_official",
       "Announcement date not verified from the fetched page.",
       dummy=True, views=("liquidity",)),
    _b("cbuss_launch_2026", "statistical_publication", None, "2026-09", "month",
       "realised",
       ("CBUSS statistik platformasi ishga tushdi",
        "CBUSS statistical platform launched",
        "Запущена статистическая платформа CBUSS"),
       ("2026-yil sentabrdan CBUSS DataBank, Excel/CSV yuklab olish, nashr taqvimi va metama’lumotlar bilan ishga tushdi.",
        "From September 2026 CBUSS provides a DataBank, Excel/CSV downloads, a publication calendar and metadata.",
        "С сентября 2026 года CBUSS предоставляет DataBank, загрузки Excel/CSV, календарь публикаций и метаданные."),
       ["historical/monthly:turnover_bn_uzs",
        "historical/monthly:weighted_rate_percent",
        "historical/monthly:outstanding_bn_uzs"],
       "measurement_only",
       "Publication-channel change only; no definition change is documented, and production still uses the bulletin fallback (B05).",
       "cbu_cbuss", "verified_official",
       "Month precision; direct CBUSS access was unavailable when probed (B05), so catalogue contents are unverified.",
       views=()),
    _b("reserve_base_expansion_completion_2030", "reserve_requirements",
       "2024-06-13", "2030", "year", "scheduled",
       ("Zaxira bazasini kengaytirish 2030-yilgacha davom etadi",
        "Reserve-base expansion continues toward 2030",
        "Расширение базы резервов продолжается до 2030 года"),
       ("2025–2030-yillarda zaxira bazasiga yangi hisobvaraqlar bosqichma-bosqich kiritiladi va normalar mos ravishda kamaytiriladi.",
        "During 2025–2030 new accounts are gradually included in the reserve base with corresponding ratio reductions.",
        "В 2025–2030 годах новые счета постепенно включаются в базу резервов с соответствующим снижением норм."),
       RES + ["factor:reserve_base_inclusion_schedule"], "ambiguous",
       "Scheduled programme, not a realised break: future steps must be added only when officially dated.",
       "cbu_reserve_2024", "partially_verified",
       "Exact future step dates/scope are not published in the fetched sources; year precision for the programme horizon only.",
       views=("liquidity",)),
)


def _parse_partial(value):
    """Return (start_date, end_date) for day/month/year precision strings."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        day = date.fromisoformat(value)
        return day, day
    if re.fullmatch(r"\d{4}-\d{2}", value):
        year, month = int(value[:4]), int(value[5:7])
        start = date(year, month, 1)
        end = date(year + (month == 12), month % 12 + 1, 1)
        from datetime import timedelta
        return start, end - timedelta(days=1)
    if re.fullmatch(r"\d{4}", value):
        return date(int(value), 1, 1), date(int(value), 12, 31)
    raise ValueError(f"Bad partial date {value!r}")


def summary(payload):
    breaks = payload["breaks"]
    return {
        "schema": SCHEMA, "breaks": len(breaks),
        "by_status": dict(sorted(Counter(b["status"] for b in breaks).items())),
        "by_category": dict(sorted(Counter(b["category"] for b in breaks).items())),
        "annotation": sum(b["model_use"]["annotation"] for b in breaks),
        "dummy_candidates": sum(b["model_use"]["dummy"] for b in breaks),
        "sample_split_candidates": sum(b["model_use"]["sample_split"] for b in breaks),
        "annotation_only": sum(b["model_use"]["annotation_only"] for b in breaks),
        "scheduled": [b["id"] for b in breaks if b["status"] == "scheduled"],
        "unresolved": [b["id"] for b in breaks if b["status"] == "unresolved"],
        "first_effective": min((b["effective_date"] for b in breaks
                                if b["effective_date"]), default=None),
        "last_effective": max((b["effective_date"] for b in breaks
                               if b["effective_date"]), default=None),
    }


def build_structural_breaks(today=None):
    today = today or date.today()
    breaks = [dict(b) for b in BREAKS]
    payload = {
        "schema": SCHEMA, "as_of": today.isoformat(),
        "retrieved_at": RETRIEVED, "breaks": breaks,
        "notes": [
            "Announcement and effective dates are separate; precision is explicit.",
            "Scheduled records are not realised breaks and carry no dummy/split use.",
            "Model-use flags are guidance for testing, not evidence of a statistical break.",
        ],
    }
    payload["summary"] = summary(payload)
    return payload


def validate_structural_breaks(payload, indicator_ids=None, previous=None,
                               today=None):
    today = today or date.today()
    if payload.get("schema") != SCHEMA:
        raise ValueError("Structural-break schema mismatch")
    breaks = payload.get("breaks") or []
    if not breaks:
        raise ValueError("Structural-break registry is empty")
    ids = [b["id"] for b in breaks]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate structural-break ids")
    if previous:
        missing = {b["id"] for b in previous.get("breaks", [])} - set(ids)
        if missing:
            raise ValueError(f"Structural-break coverage regression: {sorted(missing)}")
    for b in breaks:
        if b["category"] not in CATEGORIES:
            raise ValueError(f"{b['id']}: bad category")
        if b["status"] not in STATUSES or b["date_precision"] not in PRECISIONS:
            raise ValueError(f"{b['id']}: bad status/precision")
        if b["verification_status"] not in VERIFICATION:
            raise ValueError(f"{b['id']}: bad verification status")
        if b["expected_direction"] not in DIRECTIONS:
            raise ValueError(f"{b['id']}: bad expected direction")
        for field in ("title", "description"):
            for lang in ("uz", "en", "ru"):
                if not (b[field].get(lang) or "").strip():
                    raise ValueError(f"{b['id']}: missing {field}.{lang}")
        source = b["source"]
        parts = urlsplit(source["url"])
        if parts.scheme != "https" or parts.hostname not in ("cbu.uz", "lex.uz"):
            raise ValueError(f"{b['id']}: source must be official cbu.uz/lex.uz")
        if not re.fullmatch(r"[0-9a-f]{64}", source.get("sha256") or ""):
            raise ValueError(f"{b['id']}: source hash missing/invalid")
        date.fromisoformat(source["retrieved_at"])
        if indicator_ids is not None:
            unknown = set(b["affected_indicators"]) - set(indicator_ids)
            if unknown:
                raise ValueError(f"{b['id']}: unknown affected indicators {sorted(unknown)}")
        if not b["affected_indicators"]:
            raise ValueError(f"{b['id']}: no affected indicators")
        if not set(b["chart_views"]) <= CHART_VIEWS:
            raise ValueError(f"{b['id']}: bad chart views")
        use = b["model_use"]
        if use["annotation_only"] != (use["annotation"] and not use["dummy"]
                                      and not use["sample_split"]):
            raise ValueError(f"{b['id']}: annotation_only flag inconsistent")
        precision, effective = b["date_precision"], b["effective_date"]
        if precision == "unknown":
            if effective is not None or b["status"] != "unresolved":
                raise ValueError(f"{b['id']}: unknown precision must be unresolved")
            if use["annotation"] or use["dummy"] or use["sample_split"] or b["chart_views"]:
                raise ValueError(f"{b['id']}: unresolved break must not be chart/model usable")
            continue
        if effective is None:
            raise ValueError(f"{b['id']}: effective date required")
        expected = {"day": r"\d{4}-\d{2}-\d{2}", "month": r"\d{4}-\d{2}",
                    "year": r"\d{4}", "period": r"\d{4}-\d{2}-\d{2}"}[precision]
        if not re.fullmatch(expected, effective):
            raise ValueError(f"{b['id']}: effective date does not match precision")
        start, end = _parse_partial(effective)
        if precision == "period":
            if not b.get("end_date") or date.fromisoformat(b["end_date"]) < start:
                raise ValueError(f"{b['id']}: period needs a valid end_date")
        if b["announced_date"]:
            date.fromisoformat(b["announced_date"])
        if b["status"] == "scheduled":
            if end <= today:
                raise ValueError(f"{b['id']}: scheduled break is already in the past")
            if use["dummy"] or use["sample_split"]:
                raise ValueError(f"{b['id']}: scheduled break cannot be dummy/split")
        elif b["status"] in ("realised", "ongoing"):
            if start > today:
                raise ValueError(f"{b['id']}: future break treated as realised")
        elif b["status"] == "unresolved":
            raise ValueError(f"{b['id']}: dated break cannot be unresolved")
    if payload.get("summary") != summary(payload):
        raise ValueError("Structural-break summary mismatch")
    return payload["summary"]
