"""Discover and extract CBU Money Market and Liquidity Reviews (B04).

The reviews are narrative PDFs, not tables.  Extraction therefore uses narrow,
measure-specific patterns and retains the PDF page and evidence sentence for
every value.  A field that is absent, stated only for a month, or matched with
conflicting values is reported unavailable/quarantined; it is never filled
with zero or inferred from another measure.  Quarterly averages, cumulative
quarterly flows and end-period stocks are stored as different measure types.
"""
import argparse
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urljoin, urlsplit

from liquiditywatch.acquire import check_url
from liquiditywatch.concentration import load_concentration
from liquiditywatch.db import connect
from liquiditywatch.source_store import store_immutable

REVIEW_PAGE = "https://cbu.uz/en/monetary-policy/publications/money-market/"
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4}
NUM = r"(-?\d+(?:[.,]\d+)?)"
TRLN = r"(?:trln|trillion)\s+(?:soums|sums|soum|sum|som)"
BLN = r"(?:bln|billion)\s+(?:soums|sums|soum|sum|som)"

# indicator -> (unit, measure_type)
INDICATORS = {
    "structural_liquidity": ("trillion UZS", "quarterly_average_stock"),
    "reserve_averaging_requirement": ("trillion UZS", "quarterly_average_stock"),
    "correspondent_balances": ("trillion UZS", "quarterly_average_stock"),
    "excess_correspondent_liquidity": ("trillion UZS", "quarterly_average_stock"),
    "net_monetary_policy_position": ("trillion UZS", "quarterly_average_stock"),
    "main_liquidity_operations_outstanding": ("trillion UZS", "quarterly_average_stock"),
    "overnight_deposit_operations": ("trillion UZS", "quarterly_average_daily_balance"),
    "overnight_repo_operations": ("trillion UZS", "quarterly_average_daily_outstanding"),
    "intraday_credit": ("trillion UZS", "quarterly_average_daily_volume"),
    "interbank_turnover_total": ("trillion UZS", "cumulative_quarterly_flow"),
    "interbank_deposit_turnover": ("trillion UZS", "cumulative_quarterly_flow"),
    "interbank_repo_turnover": ("trillion UZS", "cumulative_quarterly_flow"),
    "budget_operations_liquidity_contribution": ("trillion UZS", "cumulative_quarterly_flow"),
    "budget_agricultural_fund_contribution": ("trillion UZS", "cumulative_quarterly_flow"),
    "budget_ufrd_contribution": ("trillion UZS", "cumulative_quarterly_flow"),
    "budget_treasury_single_account_contribution": ("trillion UZS", "cumulative_quarterly_flow"),
    "cash_circulation_liquidity_contribution": ("trillion UZS", "cumulative_quarterly_flow"),
    "government_securities_net_liquidity_impact": ("trillion UZS", "cumulative_quarterly_flow"),
    "government_securities_outstanding": ("trillion UZS", "end_period_stock"),
    "government_securities_issuance": ("trillion UZS", "cumulative_quarterly_flow"),
    "budget_organization_term_deposits_placed": ("trillion UZS", "cumulative_quarterly_flow"),
    "gold_purchases": ("trillion UZS", "cumulative_quarterly_flow"),
    "fx_net_interventions_volume": ("trillion UZS", "cumulative_quarterly_volume"),
    "concentration_borrow_top3": ("percent", "quarterly_average_share"),
    "concentration_lend_top3": ("percent", "quarterly_average_share"),
    "hhi_borrow": ("index", "end_period"),
    "hhi_lend": ("index", "end_period"),
    "overnight_share": ("percent", "cumulative_quarterly_flow_share"),
    "uzonia_average": ("percent", "quarterly_average_rate"),
}
REQUIRED = (
    "structural_liquidity", "reserve_averaging_requirement",
    "net_monetary_policy_position", "interbank_turnover_total",
    "interbank_deposit_turnover", "interbank_repo_turnover",
    "budget_operations_liquidity_contribution",
    "concentration_borrow_top3", "concentration_lend_top3",
)


@dataclass(frozen=True)
class ReviewEdition:
    quarter: str
    title: str
    url: str

    @property
    def period_start(self):
        year, quarter = self.quarter.split("-Q")
        return date(int(year), (int(quarter) - 1) * 3 + 1, 1)

    @property
    def period_end(self):
        start = self.period_start
        month = start.month + 2
        return date(start.year, month, 1)


def parse_quarter_title(title):
    text = " ".join(str(title or "").split())
    if "money market and liquidity review" not in text.lower():
        raise ValueError(f"Not a liquidity review title: {text!r}")
    match = re.search(r"\b(I{1,3}|IV)\s+quarter\s+of\s+(20\d{2})\b", text, re.I)
    if match:
        return f"{match.group(2)}-Q{ROMAN[match.group(1).upper()]}"
    match = re.search(r"\bQ([1-4])\s+(20\d{2})\b|\b(20\d{2})\s+Q([1-4])\b", text, re.I)
    if match:
        quarter = match.group(1) or match.group(4)
        year = match.group(2) or match.group(3)
        return f"{year}-Q{quarter}"
    raise ValueError(f"Cannot identify review quarter: {text!r}")


def parse_listing(payload, base_url=REVIEW_PAGE):
    check_url(base_url)
    from lxml import html

    by_quarter = {}
    blocked = set()
    quarantined = []
    for anchor in html.fromstring(payload).xpath("//a[@href]"):
        title = " ".join(anchor.text_content().split())
        if "money market and liquidity review" not in title.lower():
            continue
        url = urljoin(base_url, anchor.get("href"))
        if not urlsplit(url).path.lower().endswith(".pdf"):
            continue
        # Strip the file-format/size prefix used by the CBU listing.
        clean_title = re.sub(r"^pdf\s+[\d.]+\s*(?:KB|MB)\s+", "", title, flags=re.I)
        try:
            check_url(url)
            quarter = parse_quarter_title(clean_title)
        except ValueError as exc:
            quarantined.append({"title": title, "url": url, "reason": str(exc)})
            continue
        edition = ReviewEdition(quarter, clean_title, url)
        previous = by_quarter.get(quarter)
        if quarter in blocked:
            quarantined.append({
                "quarter": quarter, "title": clean_title, "url": url,
                "reason": "Multiple distinct review PDFs claim the same quarter",
            })
        elif previous and previous.url != url:
            blocked.add(quarter)
            quarantined.append({
                "quarter": quarter, "title": clean_title, "url": url,
                "reason": "Multiple distinct review PDFs claim the same quarter",
                "conflicting_url": previous.url,
            })
            by_quarter.pop(quarter, None)
        elif previous is None:
            by_quarter[quarter] = edition
    editions = tuple(by_quarter[q] for q in sorted(by_quarter))
    if not editions:
        raise ValueError("No Money Market and Liquidity Reviews discovered")
    return editions, tuple(quarantined)


def discover_reviews(fetcher):
    return parse_listing(fetcher.fetch(REVIEW_PAGE, 2_000_000), REVIEW_PAGE)


def _number(text):
    return Decimal(text.replace(",", "."))


def _clean_page(text):
    text = text.replace("\u2019", "'").replace("\u2013", "-").replace("\u2014", "-")
    return " ".join(text.split())


# Each pattern captures the value in group 1.  Optional group 2 is a sign word
# or an end-month name, handled by the extractor definition below.
PATTERNS = {
    "structural_liquidity": [
        rf"average of total liquidity surplus1?\s+amounted to {NUM}\s+{TRLN}",
        rf"liquidity surplus1?\s+in the (?:first|second|third|fourth) quarter of \d{{4}}\s+averaged {NUM}\s+{TRLN}",
        rf"total liquidity position of the banking system\s*1?\s+(?:amounted to an average of|averaged) {NUM}\s+{TRLN}",
        rf"banking system's liquidity surplus rose by [\d.,]+ percent from Q\d, averaging {NUM}\s+{TRLN}",
        rf"liquidity surplus continued to increase, rising by [\d.,]+ percent from Q\d to an average of {NUM}\s+{TRLN}",
    ],
    "reserve_averaging_requirement": [
        rf"volume of averaging required reserves of the banking system amounted to {NUM}\s+{TRLN}",
        rf"(?:total )?average reserve requirement of the banking system (?:in \d{{4}} Q\d )?(?:increased by an average of [\d.,]+ {TRLN} compared to \w+ and )?amounted to {NUM}\s+{TRLN}",
        rf"total average reserve requirement of the banking system increased by [\d.,]+ {TRLN} compared to Q\d, amounting to {NUM}\s+{TRLN}",
        rf"total average reserve requirement of the banking system increased by an average of [\d.,]+ {TRLN} compared to (?:the )?\d{{4}} Q\d, amounting to {NUM}\s+{TRLN}",
        rf"aggregate averaging requirement (?:stood at|amounted|averaged) {NUM}\s+{TRLN}",
    ],
    "correspondent_balances": [
        rf"balances on their correspondent accounts with the Central Bank averaged {NUM}\s+{TRLN}",
    ],
    "excess_correspondent_liquidity": [
        rf"daily average of {NUM}\s+{TRLN} of additional liquidity was formed on the correspondent accounts",
        rf"average of {NUM}\s+{TRLN} of (?:additional|excess) liquidity was formed in (?:the )?(?:bank'?s |banks )?correspondent accounts",
        rf"liquidity in excess of the averaging requirement (?:amounted|averaged) {NUM}\s+{TRLN}",
    ],
    "net_monetary_policy_position": [
        rf"average net position (?:on|in) monetary (?:policy )?operations with commercial banks (?:stood at|amounted to) {NUM}\s+{TRLN}",
        rf"average net position of the Central Bank in monetary operations with commercial banks (?:during the quarter )?amounted to {NUM}\s+{TRLN}",
        rf"average net position in monetary policy operations with commercial banks increased by [\d.,]+ percent from Q\d to {NUM}\s+{TRLN}",
    ],
    "main_liquidity_operations_outstanding": [
        rf"average outstanding amount of (?:these )?main liquidity operations (?:stood at|increased by [\d.,]+ percent from Q\d to) {NUM}\s+{TRLN}",
    ],
    "overnight_deposit_operations": [
        rf"demand for overnight deposit operations[^.]{{0,160}}?averaging {NUM}\s+{TRLN} per day",
        rf"demand for overnight deposit operations[^.]{{0,160}}?daily average of {NUM}\s+{TRLN}",
    ],
    "overnight_repo_operations": [
        rf"average daily outstanding balance of overnight REPO operations was {NUM}\s+{BLN}",
        rf"average balance on overnight REPO operations[^.]{{0,120}}?average of {NUM}\s+{BLN}",
        rf"overnight REPO operations were conducted only in \w+, with an average daily outstanding amount of {NUM}\s+{BLN}",
        rf"average daily balance of overnight REPO operations amounted to an average of {NUM}\s+{BLN}",
        rf"average daily balance of overnight REPO operations amounted to (?:-?\d+(?:[.,]\d+)?)\s+(?:bln|billion)\s+(?:soums|sums|soum|sum|som) in Q\d, while this indicator decreased sharply during Q\d, falling to an average of {NUM}\s+{BLN}",
    ],
    "intraday_credit": [
        rf"intraday.{{0,520}}?average daily volume of (?:these (?:operations|transactions)).{{0,160}}?{NUM}\s+({TRLN}|{BLN})",
    ],
    "interbank_turnover_total": [
        rf"(?<!repo )(?<!deposit )transactions amounting to {NUM}\s+{TRLN} (?:were carried out (?:in the interbank money market|between banks)|were made in the money market)",
        rf"transactions totalling {NUM}\s+{TRLN} were carried out on the interbank money market",
        rf"total of {NUM}\s+{TRLN} of operations were carried out in the interbank money market",
        rf"total volume of REPO and deposit operations in the interbank money market[^.]{{0,120}}?to {NUM}\s+{TRLN}",
        rf"total transactions in the interbank money market amounted to {NUM}\s+{TRLN}",
    ],
    "interbank_deposit_turnover": [
        rf"deposit transactions amounting to {NUM}\s+{TRLN} and repo transactions",
        rf"volume of interbank deposit (?:operations|transactions).{{0,180}}?(?:amounted to|amounting to|to) {NUM}\s+{TRLN}",
    ],
    "interbank_repo_turnover": [
        rf"repo transactions amounting to {NUM}\s+{TRLN} were carried out",
        rf"(?:REPO|repo) (?:operations|transactions) (?:were )?accounted for [\d.,]+ percent of (?:total )?interbank operations, with (?:their |a )?total volume (?:of|reaching|declining by [\d.,]+ percent to|amounted to) {NUM}\s+{TRLN}",
        rf"total volume of (?:these|REPO) operations amounted to {NUM}\s+{TRLN} \([\d.,]+ {TRLN} in Q\d\)",
    ],
    "budget_operations_liquidity_contribution": [
        rf"(?:increasing )?impact of (?:government|budget) operations on (?:the )?(?:total|overall) liquidity of the banking system.{{0,260}}?amount(?:ing|ed) to {NUM}\s+{TRLN}",
        rf"budget operations increased overall banking system liquidity by [\d.,]+ times comparing to Q\d, reaching {NUM}\s+{TRLN}",
        rf"liquidity-increasing impact of budget operations on overall banking system liquidity.{{0,220}}?amounting to {NUM}\s+{TRLN}",
    ],
    "cash_circulation_liquidity_contribution": [
        rf"(?:reduction|decrease) in (?:the volume of |demand for )?cash in circulation[^.]{{0,180}}?contributed to (?:the |an )?(?:increase|expansion).{{0,100}}?by {NUM}\s+{TRLN}",
        rf"seasonal factors reduced demand for cash in circulation, contributing to a {NUM}\s+{TRLN} increase",
        rf"(?:increase|increased demand|increase in demand)[^.]{{0,120}}?cash[^.]{{0,180}}?(?:decrease|reduction) in (?:the )?banking system liquidity by {NUM}\s+{TRLN}",
        rf"cash transactions in the (?:first|second|third|fourth) quarter contributed to a {NUM}\s+{TRLN} decrease",
        rf"decline in demand for cash in circulation, contributed to a {NUM}\s+{TRLN} decrease in banking system liquidity",
    ],
    "government_securities_net_liquidity_impact": [
        rf"(?:issuance of government securities|government securities)[^.]{{0,240}}?net (positive|increasing|decreasing|negative) impact[^.]{{0,120}}?{NUM}\s+({TRLN}|{BLN})",
    ],
    "government_securities_outstanding": [
        rf"(?:residual amount of|outstanding balance as of .{{0,40}}?, amounting to|residual of) {NUM}\s+{TRLN}(?: as of [^.(]+)?",
        rf"outstanding stock of the Ministry of Economy and Finance[^.]{{0,80}}?stood at {NUM}\s+{TRLN}",
    ],
    "government_securities_issuance": [
        rf"Ministry of Economy and Finance issued government securities (?:totaling|worth a total of) {NUM}\s+{TRLN}",
        rf"Ministry of Economy and Finance issued a total of {NUM}\s+{TRLN} of government securities",
    ],
    "budget_organization_term_deposits_placed": [
        rf"total of {NUM}\s+{TRLN} of term deposits \([\d.,]+\s+{TRLN} in (?:the )?(?:\d{{4}} )?Q\d\) were placed",
        rf"total amount of term deposits placed among commercial banks through auctions increased by [\d.,]+ percent reaching {NUM}\s+(?:trlnn|trln|trillion)\s+(?:soums|sums|soum|sum|som)",
        rf"volume of term deposits placed with commercial banks through auctions increased by [\d.,]+ percent from Q\d to {NUM}\s+{TRLN}",
    ],
    "gold_purchases": [
        rf"purchases of precious metals from domestic producers totaled {NUM}\s+{TRLN}",
        rf"purchased {NUM}\s+{TRLN} \([\d.,]+ billion US dollars\) worth of precious metals",
    ],
    "fx_net_interventions_volume": [
        rf"volume of net interventions[^.]{{0,240}}?amounted to {NUM}\s+{TRLN}",
    ],
    "concentration_borrow_top3": [
        rf"share of the (?:three|3) most active banks in the (?:money market )?liquidity (?:attracting|attraction|absorption|borrowing) segment(?: of the money market)? (?:amounted to|was on average|averaged|reaching on average) {NUM}\s+percent",
        rf"share of the (?:three|3) most active banks in the liquidity absorption segment of the money market increased by [\d.,]+ percentage points compared to the previous quarter, reaching on average {NUM}\s+percent",
        rf"in the liquidity-borrowing segment of the money market, the share of the three most active banks averaged {NUM}\s+percent",
        rf"in the borrowing segment of the money market, the share of the three most active banks averaged {NUM}\s+percent",
        rf"in the money market liquidity attracting segment, the share of the three most active banks amounted to {NUM}\s+percent on average",
    ],
    "concentration_lend_top3": [
        rf"in the liquidity provision segment, the share of the (?:three|3) most active banks (?:accounted for|was on average) {NUM}\s+percent",
        rf"(?:three|3) most active banks in the liquidity provision segment accounted for {NUM}\s+percent",
        rf"in the liquidity-providing segment, the share of the three most active banks declined from [\d.,]+ percent to {NUM}\s+percent",
        rf"in the lending segment, the three most active banks accounted for {NUM}\s+percent",
        rf"in the liquidity provision segment the share of the three most active banks accounted for {NUM}\s+percent",
        rf"in the liquidity provision segment, the three most active banks accounted for {NUM}\s+percent",
    ],
    "overnight_share": [
        rf"overnight (?:deposits|transactions) accounted for[^.]{{0,160}}?share (?:amounted to|being) {NUM}\s+percent",
        rf"overnight transactions[^.]{{0,160}}?share (?:increasing from [\d.,]+ percent in Q\d to|remaining at|decreased from [\d.,]+ percent in Q\d to) {NUM}\s+percent",
        rf"share of overnight transactions increased from [\d.,]+ percent in the first quarter to {NUM}\s+percent",
        rf"overnight transactions accounted for the major share of interbank money market operations, representing {NUM}\s+percent",
        rf"overnight transactions continued to be overnight operations, their share being {NUM}\s+percent",
        rf"share in total transaction volume increasing from [\d.,]+ percent in \d{{4}} Q\d to {NUM}\s+percent",
    ],
    "uzonia_average": [
        rf"UZONIA benchmark (?:interest )?rate[^.]{{0,180}}?averaged {NUM}\s+percent",
        rf"UZONIA benchmark rate calculated on overnight REPO operations[^.]{{0,180}}?averaging {NUM}\s+percent",
        rf"average UZONIA rate[^.]{{0,180}}?averaging (?:around )?{NUM}\s+percent",
        rf"UZONIA rate averaged around {NUM}\s+percent",
        rf"average UZONIA rate during the quarter[^.]{{0,120}}?around {NUM}\s+percent",
        rf"average UZONIA rate (?:stood at|standing at) around {NUM}\s+percent",
        rf"average UZONIA rate increased by [\d.,]+ percentage points compared to the previous quarter, averaging around {NUM}\s+percent",
    ],
}

# Signed budget components: (indicator, pattern with direction group 1, value group 2)
COMPONENT_PATTERNS = [
    ("budget_agricultural_fund_contribution",
     rf"Agricultural Support Fund had a (negative|downward|increasing|upward) (?:impact|effect)[^.]{{0,120}}?{NUM}\s+{TRLN}"),
    ("budget_agricultural_fund_contribution",
     rf"operations of the Agricultural Support Fund (reduced|increased) liquidity by {NUM}\s+{TRLN}"),
    ("budget_ufrd_contribution",
     rf"(?:Fund for Reconstruction and Development of Uzbekistan \(UFRD\)|Uzbekistan Fund for Reconstruction and Development \(UFRD\)) (?:contributed to an increase in banking system liquidity by|had an (upward|downward) effect of) {NUM}\s+{TRLN}"),
    ("budget_ufrd_contribution",
     rf"operations of the Fund for Reconstruction and Development of Uzbekistan \(UFRD\) (reduced|increased) liquidity by {NUM}\s+{TRLN}"),
    ("budget_treasury_single_account_contribution",
     rf"(?:Transactions conducted through the Single Treasury and budget accounts|Operations carried out through the (?:Single treasury and budget Accounts|Treasury Single Account)|Operations conducted through the Treasury Single Account and budget accounts) (?:contributed an additional|had an increasing effect of|increased liquidity by) {NUM}\s+{TRLN}"),
]

HHI_PATTERNS = {
    "hhi_borrow": [
        r"concentration level in the money market liquidity (?:attracting|absorption) segment (?:decreased|increased) to ([\d, ]+) in (\w+)",
        r"concentration in the borrowing segment declined steadily over the quarter, falling from [\d,]+ in \w+ to ([\d,]+) in (\w+)",
        r"liquidity absorption segment was highly concentrated in \w+ \d{4}, with the index standing at ([\d,]+)",
        r"in (\w+) \d{4}, the level of concentration in the money market liquidity absorption segment increased to ([\d,]+) compared",
        r"concentration level in the liquidity absorption segment of the money market increased significantly compared to \w+ \([\d,]+\).*?amounted to ([\d,]+)",
        r"significant decline in the indicator to ([\d,]+) in (\w+)",
    ],
    "hhi_lend": [
        r"in the liquidity provision segment, the HH index (?:increased|decreased)[^.]{{0,80}}?to ([\d, ]+)(?: compared| in (\w+))?",
        r"HH index in (\w+) was ([\d,]+), unchanged",
        r"HH Index rose from [\d,]+ in \w+ to ([\d,]+) in (\w+)",
        r"HHI falling from [\d,]+ in \w+ to ([\d,]+) in (\w+)",
        r"decline of the index to ([\d,]+) by (\w+) suggests",
        r"HH index also increased by [\d.,]+ times compared to \w+ \([\d,]+\), reaching ([\d,]+) in (\w+)",
    ],
}
MONTHS = {name: i for i, name in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], 1)}


def _evidence(text, start, end):
    return text[max(0, start - 90):min(len(text), end + 90)].strip()


def extract_review(pages, quarter):
    """Extract validated observations from pdftotext page strings."""
    cleaned = [_clean_page(page) for page in pages]
    found = {}
    quarantined = []

    def record(indicator, value, page, evidence):
        unit, measure = INDICATORS[indicator]
        item = {
            "quarter": quarter, "indicator": indicator, "value": str(value),
            "unit": unit, "measure_type": measure, "page": page,
            "evidence": evidence, "validation_status": "validated",
        }
        previous = found.get(indicator)
        if previous and Decimal(previous["value"]) != value:
            quarantined.append({
                "indicator": indicator,
                "reason": "Conflicting extracted values in one publication",
                "values": [previous["value"], str(value)],
                "pages": [previous["page"], page],
            })
            found[indicator] = None
        elif previous is None and indicator not in found:
            found[indicator] = item

    for indicator, patterns in PATTERNS.items():
        for pattern in patterns:
            for page_number, text in enumerate(cleaned, 1):
                for match in re.finditer(pattern, text, re.I):
                    if indicator == "government_securities_net_liquidity_impact":
                        value = _number(match.group(2))
                        if "bln" in match.group(3).lower() or "billion" in match.group(3).lower():
                            value /= Decimal(1000)
                        if match.group(1).lower() in ("decreasing", "negative"):
                            value = -value
                    elif indicator == "intraday_credit":
                        value = _number(match.group(1))
                        if "bln" in match.group(2).lower() or "billion" in match.group(2).lower():
                            value /= Decimal(1000)
                    elif indicator == "overnight_repo_operations":
                        value = _number(match.group(1)) / Decimal(1000)
                    elif indicator == "cash_circulation_liquidity_contribution":
                        value = _number(match.group(1))
                        # Patterns are ordered: the first two are liquidity
                        # increases, the rest explicit decreases.
                        if pattern is not PATTERNS[indicator][0] and pattern is not PATTERNS[indicator][1]:
                            value = -value
                    else:
                        value = _number(match.group(1))
                    record(indicator, value, page_number,
                           _evidence(text, match.start(), match.end()))

    for indicator, pattern in COMPONENT_PATTERNS:
        for page_number, text in enumerate(cleaned, 1):
            for match in re.finditer(pattern, text, re.I):
                groups = match.groups()
                if indicator == "budget_ufrd_contribution" and groups[0] is None:
                    value = _number(groups[1])
                elif indicator == "budget_treasury_single_account_contribution":
                    value = _number(groups[0])
                else:
                    value = _number(groups[1])
                    if groups[0].lower() in ("negative", "downward", "reduced"):
                        value = -value
                record(indicator, value, page_number,
                       _evidence(text, match.start(), match.end()))

    end_month = (int(quarter[-1]) * 3)
    for indicator, patterns in HHI_PATTERNS.items():
        for pattern in patterns:
            for page_number, text in enumerate(cleaned, 1):
                for match in re.finditer(pattern, text, re.I):
                    groups = match.groups()
                    if pattern.startswith("HH index in") or pattern.startswith("in (\\w+)"):
                        month_name, raw = groups
                    else:
                        raw, month_name = groups[0], groups[1] if len(groups) > 1 else None
                    # Only the quarter-end month is an end-period value.
                    if month_name and MONTHS.get(month_name.lower()) != end_month:
                        continue
                    if not month_name and indicator == "hhi_borrow":
                        continue
                    value = Decimal(raw.replace(",", "").replace(" ", ""))
                    record(indicator, value, page_number,
                           _evidence(text, match.start(), match.end()))

    observations = [item for item in found.values() if item]
    by_indicator = {item["indicator"]: Decimal(item["value"]) for item in observations}

    def check(name, left, right, tolerance):
        if left is None or right is None:
            return {"check": name, "status": "unavailable"}
        difference = abs(left - right)
        return {
            "check": name, "status": "passed" if difference <= tolerance else "failed",
            "difference_trillion_uzs": str(difference),
            "tolerance_trillion_uzs": str(tolerance),
        }

    checks = [
        check("deposit_plus_repo_equals_interbank_total",
              (by_indicator.get("interbank_deposit_turnover", Decimal(0)) +
               by_indicator.get("interbank_repo_turnover", Decimal(0)))
              if "interbank_deposit_turnover" in by_indicator and
                 "interbank_repo_turnover" in by_indicator else None,
              by_indicator.get("interbank_turnover_total"), Decimal("0.6")),
        check("excess_plus_net_position_equals_structural_liquidity",
              (by_indicator.get("excess_correspondent_liquidity", Decimal(0)) +
               by_indicator.get("net_monetary_policy_position", Decimal(0)))
              if "excess_correspondent_liquidity" in by_indicator and
                 "net_monetary_policy_position" in by_indicator else None,
              by_indicator.get("structural_liquidity"), Decimal("0.35")),
        check("reserve_plus_excess_equals_correspondent_balances",
              (by_indicator.get("reserve_averaging_requirement", Decimal(0)) +
               by_indicator.get("excess_correspondent_liquidity", Decimal(0)))
              if "reserve_averaging_requirement" in by_indicator and
                 "excess_correspondent_liquidity" in by_indicator else None,
              by_indicator.get("correspondent_balances"), Decimal("0.35")),
    ]
    component_keys = [
        "budget_agricultural_fund_contribution", "budget_ufrd_contribution",
        "budget_treasury_single_account_contribution",
    ]
    checks.append(check(
        "budget_components_equal_budget_total",
        sum((by_indicator[k] for k in component_keys), Decimal(0))
        if all(k in by_indicator for k in component_keys) else None,
        by_indicator.get("budget_operations_liquidity_contribution"),
        Decimal("0.35")))

    # A failed arithmetic identity quarantines the participating fields rather
    # than publishing a possibly mis-extracted value.
    participants = {
        "deposit_plus_repo_equals_interbank_total": (
            "interbank_deposit_turnover", "interbank_repo_turnover",
            "interbank_turnover_total"),
        "excess_plus_net_position_equals_structural_liquidity": (
            "excess_correspondent_liquidity", "net_monetary_policy_position",
            "structural_liquidity"),
        "reserve_plus_excess_equals_correspondent_balances": (
            "reserve_averaging_requirement", "excess_correspondent_liquidity",
            "correspondent_balances"),
        "budget_components_equal_budget_total": tuple(component_keys) + (
            "budget_operations_liquidity_contribution",),
    }
    rejected = set()
    for c in checks:
        if c["status"] == "failed":
            rejected.update(participants[c["check"]])
            quarantined.append({"indicator": None,
                                "reason": "Arithmetic validation failed",
                                "check": c,
                                "indicators": list(participants[c["check"]])})
    if rejected:
        observations = [o for o in observations
                        if o["indicator"] not in rejected]
        by_indicator = {o["indicator"]: Decimal(o["value"])
                        for o in observations}

    unavailable = [
        {"indicator": indicator, "unit": unit, "measure_type": measure,
         "status": "unavailable",
         "reason": "Not stated in extractable quarterly form in this publication"}
        for indicator, (unit, measure) in INDICATORS.items()
        if indicator not in by_indicator
    ]
    return {
        "quarter": quarter,
        "observations": sorted(observations, key=lambda x: x["indicator"]),
        "unavailable": unavailable,
        "quarantined": quarantined,
        "checks": checks,
        "required_missing": [k for k in REQUIRED if k not in by_indicator],
    }


def pdf_pages(payload):
    if not payload.startswith(b"%PDF-"):
        raise ValueError("Review candidate is not a PDF")
    with tempfile.NamedTemporaryFile(suffix=".pdf") as handle:
        handle.write(payload)
        handle.flush()
        text = subprocess.check_output(
            ["pdftotext", "-layout", handle.name, "-"], text=True)
    pages = text.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    if len(pages) < 5:
        raise ValueError("Review PDF has too few extractable pages")
    return pages


def validate_publication(edition, pages):
    first = _clean_page(" ".join(pages[:2])).lower()
    if "money market and liquidity review" not in first:
        raise ValueError(f"{edition.quarter}: PDF title does not identify a liquidity review")
    year, quarter = edition.quarter.split("-Q")
    roman = [k for k, v in ROMAN.items() if v == int(quarter)][0]
    markers = (
        f"{year} q{quarter}", f"q{quarter} {year}",
        f"{roman.lower()} quarter {year}", f"{roman.lower()} quarter of {year}",
        f"{year}q{quarter}",
    )
    if not any(marker in first for marker in markers):
        raise ValueError(f"{edition.quarter}: PDF title quarter does not match listing")


def import_reviews(root, fetcher, today=None):
    """Discover, download, extract and reconcile every listed review."""
    today = today or date.today()
    editions, listing_quarantined = discover_reviews(fetcher)
    root = Path(root)
    concentration = {row["quarter"]: row for row in load_concentration()}
    audits = []
    retrieved_at = datetime.now(timezone.utc).isoformat()
    with connect(root / "observations.sqlite") as db:
        with db:
            for edition in editions:
                if edition.period_start > date(today.year, today.month, 1):
                    audits.append({"quarter": edition.quarter, "status": "quarantined",
                                   "reason": "Future-dated review"})
                    continue
                payload = fetcher.fetch(edition.url, 10_000_000)
                digest = hashlib.sha256(payload).hexdigest()
                pages = pdf_pages(payload)
                validate_publication(edition, pages)
                extraction = extract_review(pages, edition.quarter)

                # Cross-check concentration against the existing reviewed CSV.
                mismatches = []
                expected = concentration.get(edition.quarter)
                if expected:
                    for indicator, key in (
                            ("concentration_borrow_top3", "borrow_top3"),
                            ("concentration_lend_top3", "lend_top3")):
                        item = next((o for o in extraction["observations"]
                                     if o["indicator"] == indicator), None)
                        if item and Decimal(item["value"]) != Decimal(str(expected[key])):
                            mismatches.append({"indicator": indicator,
                                               "extracted": item["value"],
                                               "existing": str(expected[key])})
                            item["validation_status"] = "quarantined_conflict"
                if mismatches:
                    extraction["quarantined"].append({
                        "indicator": None,
                        "reason": "Concentration differs from existing reviewed series",
                        "mismatches": mismatches,
                    })

                source_id = f"cbu_liquidity_review_{edition.quarter.replace('-', '_').lower()}"
                raw_path = root / "raw" / source_id / digest
                raw_path.parent.mkdir(parents=True, exist_ok=True)
                store_immutable(raw_path,payload,digest)
                db.execute(
                    "INSERT INTO source(id,url,definition) VALUES(?,?,?) "
                    "ON CONFLICT(id) DO UPDATE SET url=excluded.url,definition=excluded.definition",
                    (source_id, edition.url,
                     f"CBU Money Market and Liquidity Review {edition.quarter}"))
                db.execute(
                    "INSERT OR IGNORE INTO raw_file(source_id,sha256,fetched_at,path) VALUES(?,?,?,?)",
                    (source_id, digest, retrieved_at, str(raw_path)))
                raw_id = db.execute(
                    "SELECT id FROM raw_file WHERE source_id=? AND sha256=?",
                    (source_id, digest)).fetchone()[0]
                db.execute(
                    "INSERT OR IGNORE INTO quarterly_review_publication"
                    "(quarter,title,source_id,raw_id,url,sha256,retrieved_at,page_count,status) "
                    "VALUES(?,?,?,?,?,?,?,?,?)",
                    (edition.quarter, edition.title, source_id, raw_id, edition.url,
                     digest, retrieved_at, len(pages),
                     "quarantined" if extraction["quarantined"] else "validated"))
                publication_id = db.execute(
                    "SELECT id FROM quarterly_review_publication WHERE quarter=? AND sha256=?",
                    (edition.quarter, digest)).fetchone()[0]

                accepted = quarantined_count = 0
                for item in extraction["observations"]:
                    cursor = db.execute(
                        "INSERT OR IGNORE INTO quarterly_review_observation"
                        "(publication_id,quarter,indicator,value,unit,measure_type,page,evidence,validation_status) "
                        "VALUES(?,?,?,?,?,?,?,?,?)",
                        (publication_id, edition.quarter, item["indicator"], item["value"],
                         item["unit"], item["measure_type"], item["page"], item["evidence"],
                         item["validation_status"]))
                    if item["validation_status"] != "validated":
                        quarantined_count += 1
                        continue
                    current = db.execute(
                        "SELECT value,sha256 FROM quarterly_review_current "
                        "WHERE quarter=? AND indicator=? AND measure_type=?",
                        (edition.quarter, item["indicator"], item["measure_type"])).fetchone()
                    if current and current[1] != digest and Decimal(current[0]) != Decimal(item["value"]):
                        # Same-quarter revised content: preserve, quarantine,
                        # keep the previously verified current value.
                        db.execute(
                            "UPDATE quarterly_review_observation SET validation_status='quarantined_conflict' "
                            "WHERE publication_id=? AND indicator=?",
                            (publication_id, item["indicator"]))
                        quarantined_count += 1
                        extraction["quarantined"].append({
                            "indicator": item["indicator"],
                            "reason": "Same-quarter revised publication conflicts with current value",
                            "current": current[0], "incoming": item["value"],
                        })
                        continue
                    db.execute(
                        "INSERT INTO quarterly_review_current"
                        "(quarter,indicator,measure_type,value,unit,page,source_url,sha256,publication_id,updated_at) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?) "
                        "ON CONFLICT(quarter,indicator,measure_type) DO UPDATE SET "
                        "value=excluded.value,unit=excluded.unit,page=excluded.page,"
                        "source_url=excluded.source_url,sha256=excluded.sha256,"
                        "publication_id=excluded.publication_id,updated_at=excluded.updated_at",
                        (edition.quarter, item["indicator"], item["measure_type"],
                         item["value"], item["unit"], item["page"],
                         f"{edition.url}#page={item['page']}", digest,
                         publication_id, retrieved_at))
                    accepted += 1
                audits.append({
                    "quarter": edition.quarter, "title": edition.title,
                    "url": edition.url, "sha256": digest, "pages": len(pages),
                    "observations": len(extraction["observations"]),
                    "accepted_current": accepted,
                    "quarantined": extraction["quarantined"],
                    "unavailable": [u["indicator"] for u in extraction["unavailable"]],
                    "required_missing": extraction["required_missing"],
                    "checks": extraction["checks"],
                    "values": {o["indicator"]: o["value"] for o in extraction["observations"]},
                    "page_refs": {o["indicator"]: o["page"] for o in extraction["observations"]},
                })
    return {
        "source": REVIEW_PAGE,
        "retrieved_at": retrieved_at,
        "editions_discovered": len(editions),
        "listing_quarantined": list(listing_quarantined),
        "publications": audits,
        "latest_quarter": max((a["quarter"] for a in audits), default=None),
    }


def load_quarterly_reviews(db):
    if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='quarterly_review_current'"
    ).fetchone():
        return []
    return [
        {"quarter": quarter, "indicator": indicator, "measure_type": measure,
         "value": float(Decimal(value)), "unit": unit, "page": page,
         "source": source_url, "sha256": digest}
        for quarter, indicator, measure, value, unit, page, source_url, digest in db.execute(
            "SELECT quarter,indicator,measure_type,value,unit,page,source_url,sha256 "
            "FROM quarterly_review_current ORDER BY quarter,indicator")
    ]


def main():
    parser = argparse.ArgumentParser(description="Import CBU liquidity reviews")
    parser.add_argument("--root", type=Path, default=Path("data"))
    args = parser.parse_args()
    from liquiditywatch.history import Fetcher

    print(json.dumps(import_reviews(args.root, Fetcher()), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
