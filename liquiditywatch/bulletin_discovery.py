"""Discover CBU statistical bulletin editions from the official listing.

Discovery is deliberately separate from ingestion: a listing title proposes a
reporting period, but a workbook is selected only after its own table headings,
units, coverage and values validate against that period.  Invalid or ambiguous
candidates are reported as quarantined and never replace verified data.
"""
import argparse
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
import hashlib
import http.client
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit


from liquiditywatch.acquire import check_url, validate_payload_type

STATISTICS_PAGE = "https://cbu.uz/en/statistics/"
BULLETIN_PATH = re.compile(r"^/en/statistics/buleten/(\d+)/?$")
MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5,
    "june": 6, "july": 7, "august": 8, "september": 9, "october": 10,
    "november": 11, "december": 12,
}
ROMAN_QUARTERS = {"i": 1, "ii": 2, "iii": 3, "iv": 4}


@dataclass(frozen=True)
class BulletinEdition:
    title: str
    page_url: str
    reporting_end: date

    def as_dict(self):
        result = asdict(self)
        result["reporting_end"] = self.reporting_end.isoformat()
        return result


@dataclass(frozen=True)
class DiscoveryResult:
    editions: tuple[BulletinEdition, ...]
    quarantined: tuple[dict, ...] = ()

    def as_dict(self):
        return {
            "editions": [edition.as_dict() for edition in self.editions],
            "quarantined": list(self.quarantined),
        }


@dataclass(frozen=True)
class SelectedWorkbook:
    edition: BulletinEdition
    url: str
    payload: bytes
    rows: dict
    sha256: str
    audit: dict


class AmbiguousWorkbookError(ValueError):
    """More than one distinct validated workbook claims the same period."""


class SourceUnavailableError(RuntimeError):
    """cbu.uz could not be reached; discovery completeness is unknown."""


_RETRYABLE_HTTP = {408, 425, 429, 500, 502, 503, 504}


def is_source_unavailable(exc):
    """Transport failure only; validation/code errors stay loud."""
    if isinstance(exc, HTTPError):
        return exc.code in _RETRYABLE_HTTP
    return isinstance(exc, (
        SourceUnavailableError,
        URLError, TimeoutError, ConnectionError,
        http.client.RemoteDisconnected, http.client.IncompleteRead,
    ))


def _clean_title(text):
    text = " ".join(str(text or "").split())
    match = re.search(r"Statistical bulletin\b.*", text, re.I)
    return match.group(0).strip() if match else text


def parse_reporting_end(title):
    """Return the first day of the last reporting month named by a title."""
    clean = _clean_title(title)
    lower = clean.lower().replace("–", "-").replace("—", "-")
    years = {int(year) for year in re.findall(r"\b(19\d{2}|20\d{2}|21\d{2})\b", lower)}
    if len(years) != 1:
        raise ValueError(f"Bulletin title must name exactly one year: {clean!r}")
    year = years.pop()
    month = None

    if re.search(r"\bfirst half\b", lower):
        month = 6
    elif re.search(r"\bsecond half\b", lower):
        month = 12
    else:
        months_count = re.search(r"\b(\d{1,2})\s+months?\b", lower)
        month_range = re.search(
            r"\b(" + "|".join(MONTHS) + r")\s*-\s*(" + "|".join(MONTHS) + r")\b",
            lower,
        )
        roman = re.search(r"\b(i{1,3}|iv)\s+quarters?\b", lower)
        quarter_roman = re.search(r"\bquarter\s+(i{1,3}|iv)\b", lower)
        named_months = [name for name in MONTHS if re.search(rf"\b{name}\b", lower)]
        if months_count:
            month = int(months_count.group(1))
            if not 1 <= month <= 12:
                raise ValueError(f"Invalid bulletin month count: {clean!r}")
        elif month_range:
            month = MONTHS[month_range.group(2)]
        elif roman or quarter_roman:
            month = ROMAN_QUARTERS[(roman or quarter_roman).group(1)] * 3
        elif len(named_months) == 1:
            month = MONTHS[named_months[0]]
        elif re.search(rf"\b{year}\s+year\b|\bannual\b|\bjanuary\s*-\s*december\b", lower):
            month = 12
    if month is None:
        raise ValueError(f"Cannot identify bulletin reporting period: {clean!r}")
    return date(year, month, 1)


def parse_listing(payload, base_url=STATISTICS_PAGE):
    """Parse and deduplicate edition links from the official statistics page."""
    check_url(base_url)
    from lxml import html
    tree = html.fromstring(payload)
    by_page = {}
    quarantined = []
    for anchor in tree.xpath("//a[@href]"):
        page_url = urljoin(base_url, anchor.get("href"))
        parts = urlsplit(page_url)
        if parts.hostname != "cbu.uz" or not BULLETIN_PATH.match(parts.path):
            continue
        title = _clean_title(anchor.text_content())
        if "statistical bulletin" not in title.lower():
            continue
        # Fragments and query strings do not identify a different edition.
        page_url = f"https://cbu.uz{parts.path.rstrip('/')}/"
        try:
            check_url(page_url)
            edition = BulletinEdition(title, page_url, parse_reporting_end(title))
        except ValueError as exc:
            quarantined.append({"page_url": page_url, "title": title, "reason": str(exc)})
            continue
        previous = by_page.get(page_url)
        if previous and previous.reporting_end != edition.reporting_end:
            quarantined.append({
                "page_url": page_url,
                "title": title,
                "reason": "Same edition page has conflicting reporting periods",
            })
            by_page.pop(page_url, None)
        elif previous is None:
            by_page[page_url] = edition
    editions = tuple(sorted(by_page.values(), key=lambda e: (e.reporting_end, e.page_url)))
    if not editions:
        raise ValueError("No statistical bulletin editions discovered on official listing")
    return DiscoveryResult(editions, tuple(quarantined))


def discover_editions(fetcher):
    return parse_listing(fetcher.fetch(STATISTICS_PAGE, 2_000_000), STATISTICS_PAGE)


def latest_editions(discovery, today=None):
    """Return every non-future edition at the latest discovered period.

    Returning all same-period pages matters: a revised edition must be
    detected by content, not by whichever link happens to sort last.
    """
    today = today or date.today()
    current_month = date(today.year, today.month, 1)
    eligible = [e for e in discovery.editions if e.reporting_end <= current_month]
    if not eligible:
        raise ValueError("No non-future statistical bulletin edition discovered")
    latest = max(e.reporting_end for e in eligible)
    return tuple(e for e in eligible if e.reporting_end == latest)


def parse_detail_files(payload, page_url):
    """Return deduplicated official XLSX/PDF links and quarantined links."""
    check_url(page_url)
    from lxml import html
    files = {"xlsx": set(), "pdf": set()}
    quarantined = []
    for anchor in html.fromstring(payload).xpath("//a[@href]"):
        url = urljoin(page_url, anchor.get("href"))
        suffix = urlsplit(url).path.lower().rsplit(".", 1)[-1]
        if suffix not in files:
            continue
        try:
            check_url(url)
        except ValueError as exc:
            quarantined.append({"url": url, "reason": str(exc)})
            continue
        files[suffix].add(url)
    return {kind: tuple(sorted(urls)) for kind, urls in files.items()}, tuple(quarantined)


def workbook_candidates(payload, page_url):
    files, _ = parse_detail_files(payload, page_url)
    return files["xlsx"]


def select_validated_workbook(editions, fetcher, validator, today=None):
    """Download and validate every latest-period XLSX candidate.

    ``validator(payload, expected_end, today)`` must return parsed rows or
    raise ValueError.  Duplicate links and byte-identical files collapse to
    one selection.  Distinct validated contents for one period are ambiguous
    and quarantined as a group; invalid candidates are listed in the audit.
    """
    candidates = []
    quarantined = []
    for edition in editions:
        detail = fetcher.fetch(edition.page_url, 2_000_000)
        files, bad_links = parse_detail_files(detail, edition.page_url)
        quarantined.extend({**item, "page_url": edition.page_url} for item in bad_links)
        if not files["xlsx"]:
            quarantined.append({
                "page_url": edition.page_url,
                "reason": "Edition page has no official XLSX workbook",
            })
        candidates.extend((edition, url) for url in files["xlsx"])

    # Deduplicate the same URL even if two edition pages link to it.  If the
    # pages claim different periods, validation below uses each claim and a
    # mismatch is quarantined rather than silently choosing one.
    validated = []
    seen = set()
    for edition, url in sorted(candidates, key=lambda item: (item[1], item[0].page_url)):
        key = (edition.reporting_end, url)
        if key in seen:
            continue
        seen.add(key)
        try:
            payload = fetcher.fetch(url, 10_000_000)
            validate_payload_type(payload, "xlsx")
            rows = validator(payload, edition.reporting_end, today)
            if not rows or max(rows) != edition.reporting_end.isoformat():
                raise ValueError("Workbook coverage does not end at the edition reporting period")
        except Exception as exc:  # Candidate-level quarantine; caller decides fallback.
            quarantined.append({
                "page_url": edition.page_url,
                "url": url,
                "reporting_end": edition.reporting_end.isoformat(),
                "error_kind": ("source_unavailable" if is_source_unavailable(exc)
                               else "validation"),
                "reason": f"{type(exc).__name__}: {exc}",
            })
            continue
        validated.append((edition, url, payload, rows, hashlib.sha256(payload).hexdigest()))

    audit = {
        "status": "validated",
        "discovered_at": datetime.now(timezone.utc).isoformat(),
        "candidate_count": len(seen),
        "validated_candidate_count": len(validated),
        "quarantined": quarantined,
    }
    if not validated:
        candidate_failures = [q for q in quarantined if "error_kind" in q]
        if (candidate_failures and len(candidate_failures) == len(quarantined)
                and all(q["error_kind"] == "source_unavailable"
                        for q in candidate_failures)):
            raise SourceUnavailableError(
                "cbu.uz workbook download unavailable; "
                f"quarantined={quarantined!r}")
        raise ValueError(f"No validated bulletin workbook candidate; quarantined={quarantined!r}")

    distinct = {(item[4], json.dumps(item[3], sort_keys=True, default=str)) for item in validated}
    if len(distinct) != 1:
        audit["status"] = "ambiguous"
        audit["validated"] = [
            {"page_url": e.page_url, "url": url, "sha256": digest,
             "reporting_end": e.reporting_end.isoformat()}
            for e, url, _, _, digest in validated
        ]
        raise AmbiguousWorkbookError(
            "Multiple distinct validated workbooks claim the latest reporting period; "
            f"quarantined pending review: {audit['validated']!r}"
        )
    edition, url, payload, rows, digest = validated[0]
    audit.update({
        "title": edition.title,
        "page_url": edition.page_url,
        "reporting_end": edition.reporting_end.isoformat(),
        "url": url,
        "sha256": digest,
        "duplicate_validated_urls": [item[1] for item in validated[1:]],
    })
    return SelectedWorkbook(edition, url, payload, rows, digest, audit)


def discovery_report(fetcher, validator=None, today=None, known_page=None, known_sha256=None):
    discovery = discover_editions(fetcher)
    editions = latest_editions(discovery, today=today)
    report = {
        "source": STATISTICS_PAGE,
        "discovered_at": datetime.now(timezone.utc).isoformat(),
        "edition_count": len(discovery.editions),
        "latest_reporting_end": editions[0].reporting_end.isoformat(),
        "latest_editions": [edition.as_dict() for edition in editions],
        "quarantined_listing_entries": list(discovery.quarantined),
    }
    if validator is not None:
        selected = select_validated_workbook(editions, fetcher, validator, today=today)
        report["workbook"] = selected.audit
        if known_page and selected.edition.page_url != known_page:
            report["change"] = "new_publication"
        elif known_sha256 and selected.sha256 != known_sha256:
            report["change"] = "revised_publication"
        elif known_page or known_sha256:
            report["change"] = "unchanged"
        else:
            report["change"] = "discovered"
    return report


def discovery_report_or_unavailable(fetcher_factory, validator=None, today=None,
                                    known_page=None, known_sha256=None):
    """Daily discovery report; cbu.uz transport failure is explicit, not fatal.

    A source_unavailable result never means "nothing new": change stays
    unknown and last_complete_check_advanced stays False, so the next run
    must re-check from the same known page/SHA. Validation and code errors
    propagate and fail the job loudly.
    """
    try:
        return discovery_report(
            fetcher_factory(), validator=validator, today=today,
            known_page=known_page, known_sha256=known_sha256)
    except Exception as exc:
        if not (isinstance(exc, SourceUnavailableError)
                or is_source_unavailable(exc)):
            raise
        return {
            "status": "source_unavailable",
            "source": STATISTICS_PAGE,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "change": "unknown_source_unavailable",
            "last_complete_check_advanced": False,
            "known_page": known_page,
            "known_sha256": known_sha256,
            "error": f"{type(exc).__name__}: {exc}",
        }


def main():
    parser = argparse.ArgumentParser(description="Discover the latest CBU statistical bulletin")
    parser.add_argument("--validate-workbook", action="store_true",
                        help="Download and validate table 4.1.1 in every latest XLSX candidate")
    parser.add_argument("--known-page", help="Previously recorded edition page, for change logging")
    parser.add_argument("--known-sha256", help="Previously recorded workbook SHA-256, for revision logging")
    args = parser.parse_args()
    from liquiditywatch.history import Fetcher, read_workbook

    validator = None
    if args.validate_workbook:
        validator = lambda payload, expected_end, today: read_workbook(
            payload, expected_end=expected_end, today=today
        )
    print(json.dumps(discovery_report_or_unavailable(
        Fetcher, validator=validator,
        known_page=args.known_page, known_sha256=args.known_sha256,
    ), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
