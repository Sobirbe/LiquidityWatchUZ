"""Fail-safe CBUSS compatibility probe.

The Central Bank announcement verifies that CBUSS exists and describes a
DataBank, Excel/CSV downloads, a publication calendar and indicator metadata.
It does not document a public API.  This module therefore probes only the
announced origin, respects robots.txt, records observable catalogue signals,
and never imports CBUSS observations.  Bulletin acquisition remains the
production source until an export is independently schema- and overlap-
validated in a later increment.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

CBUSS_ORIGIN = "https://cbuss.uz/"
CBUSS_ROBOTS = "https://cbuss.uz/robots.txt"
ANNOUNCEMENT_URL = "https://cbu.uz/en/press_center/releases/5096992/"
AGENT = "LiquidityWatchUZ (https://github.com/Sobirbe/LiquidityWatchUZ)"
MAX_BYTES = 1_000_000
TIMEOUT_SECONDS = 10

ANNOUNCED_CAPABILITIES = {
    "source": ANNOUNCEMENT_URL,
    "launched": "2026-09",
    "scope": [
        "macroeconomic and monetary indicators",
        "Central Bank instruments",
        "financial market",
        "credit institutions",
        "payment systems",
    ],
    "databank": "select indicators; compare up to ten in the same unit",
    "download_formats": ["xlsx", "csv"],
    "publication_calendar": "next update date for each statistical table",
    "metadata": ["definition", "calculation methodology", "data source", "update frequency"],
    "update_frequency": "monthly indicators monthly; quarterly indicators quarterly",
    "api_documented": False,
}


def check_cbuss_url(url):
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.hostname != "cbuss.uz" or
            parts.username or parts.password or parts.port not in (None, 443)):
        raise ValueError("Only the announced HTTPS CBUSS origin is accepted")
    return url


class _SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_cbuss_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.links = []
        self.scripts = []
        self.forms = []
        self.text_parts = []
        self._in_title = False
        self._link = None
        self._form = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag == "a" and attrs.get("href"):
            self._link = {"href": attrs["href"], "text_parts": []}
        elif tag == "script" and attrs.get("src"):
            self.scripts.append(attrs["src"])
        elif tag == "form":
            self._form = {"action": attrs.get("action", ""), "inputs": []}
            self.forms.append(self._form)
        elif tag == "input" and self._form is not None:
            self._form["inputs"].append({
                "type": attrs.get("type", ""), "name": attrs.get("name", ""),
            })

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "a" and self._link is not None:
            self._link["text"] = " ".join(" ".join(self._link.pop("text_parts")).split())
            self.links.append(self._link)
            self._link = None
        elif tag == "form":
            self._form = None

    def handle_data(self, data):
        text = " ".join(data.split())
        if not text:
            return
        self.text_parts.append(text)
        if self._in_title:
            self.title_parts.append(text)
        if self._link is not None:
            self._link["text_parts"].append(text)


def parse_homepage(payload, base_url=CBUSS_ORIGIN):
    """Classify only links/forms actually present in the observed homepage."""
    check_cbuss_url(base_url)
    parser = _PageParser()
    parser.feed(payload.decode("utf-8", "replace"))
    links = []
    quarantined = []
    for link in parser.links:
        url = urljoin(base_url, link["href"])
        try:
            check_cbuss_url(url)
        except ValueError:
            quarantined.append({"url": url, "text": link["text"],
                                "reason": "off-origin link not followed"})
            continue
        links.append({"url": url, "text": link["text"]})
    # Deduplicate while preserving a deterministic order for audit output.
    links = sorted({(x["url"], x["text"]): x for x in links}.values(),
                   key=lambda x: (x["url"], x["text"]))

    def matching(pattern):
        return [x for x in links if re.search(pattern, x["url"] + " " + x["text"], re.I)]

    downloads = [x for x in links
                 if urlsplit(x["url"]).path.lower().endswith((".csv", ".xlsx", ".xls"))]
    auth_forms = [f for f in parser.forms
                  if any(i["type"].lower() == "password" for i in f["inputs"])]
    visible_text = " ".join(parser.text_parts)
    return {
        "title": " ".join(parser.title_parts) or None,
        "visible_text_chars": len(visible_text),
        "script_count": len(parser.scripts),
        "link_count": len(links),
        "publication_calendar_links": matching(r"publication.{0,20}calendar|calendar"),
        "databank_links": matching(r"data\s*bank|databank"),
        "metadata_links": matching(r"metadata|methodolog"),
        "download_links": downloads,
        "auth_links": matching(r"\blog\s*in\b|\bsign\s*in\b|authori[sz]ation"),
        "password_form_count": len(auth_forms),
        "quarantined_links": quarantined,
    }


def _response(opener, url):
    check_cbuss_url(url)
    request = Request(url, headers={"User-Agent": AGENT,
                                    "Accept": "text/html,text/plain,*/*"})
    with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
        final_url = check_cbuss_url(response.geturl())
        payload = response.read(MAX_BYTES + 1)
        if len(payload) > MAX_BYTES:
            raise ValueError("CBUSS response exceeds probe size limit")
        return {
            "status_code": response.status,
            "final_url": final_url,
            "content_type": response.headers.get_content_type(),
            "payload": payload,
        }


SOURCE_STATES={
 "unavailable":"source_temporarily_unavailable",
 "auth_required":"access_restricted",
 "robots_disallowed":"access_restricted",
 "accessible_unvalidated":"no_validated_publication_yet",
 "accessible_js_shell_unvalidated":"no_validated_publication_yet",
 "accessible_catalogue_candidate":"publication_candidate_unvalidated",
}
def _base_report(status, reason=None):
    return {
        "status": status,
        "source_state": SOURCE_STATES.get(status,"under_methodological_review"),
        "retry_policy":{"max_attempts":2,"timeout_seconds":TIMEOUT_SECONDS,
                        "backoff_seconds":2,"retry_on":"transient network/5xx only",
                        "never_bypass":"authentication or robots restrictions"},
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "origin": CBUSS_ORIGIN,
        "announced_capabilities": ANNOUNCED_CAPABILITIES,
        "production_source": "cbu_bulletin_fallback",
        "integration": "not_integrated",
        "reason": reason,
    }


def _response_retry(opener,url,sleep=time.sleep):
    """Two bounded attempts for transient failures; never retry auth/robots."""
    attempts=0
    while True:
        attempts+=1
        try:
            result=_response(opener,url); result["attempts"]=attempts; return result
        except HTTPError as exc:
            if exc.code<500 or attempts>=2: raise
        except Exception:
            if attempts>=2: raise
        sleep(2)

def probe_cbuss(opener=None,sleep=time.sleep):
    """Probe robots.txt then, only if allowed, the CBUSS homepage once.

    At most two bounded attempts are made for transient failures.  The
    probe is monitoring, and a failure must neither delay beyond that bound
    nor corrupt the verified bulletin-based production snapshot.
    """
    opener = opener or build_opener(_SafeRedirect())
    try:
        robots_response = _response_retry(opener, CBUSS_ROBOTS, sleep)
    except HTTPError as exc:
        if exc.code == 404:
            robots_text = ""
        elif exc.code in (401, 403):
            return _base_report("auth_required", f"robots.txt returned HTTP {exc.code}")
        else:
            return _base_report("unavailable", f"robots.txt returned HTTP {exc.code}")
    except Exception as exc:
        return _base_report("unavailable",
                            f"robots.txt retrieval failed: {type(exc).__name__}: {exc}")
    else:
        robots_text = robots_response["payload"].decode("utf-8", "replace")

    robots = RobotFileParser()
    robots.parse(robots_text.splitlines())
    if not robots.can_fetch(AGENT, CBUSS_ORIGIN):
        return _base_report("robots_disallowed", "CBUSS robots.txt disallows the probe")

    try:
        response = _response_retry(opener, CBUSS_ORIGIN, sleep)
    except HTTPError as exc:
        status = "auth_required" if exc.code in (401, 403) else "unavailable"
        return _base_report(status, f"homepage returned HTTP {exc.code}")
    except Exception as exc:
        return _base_report("unavailable",
                            f"homepage retrieval failed: {type(exc).__name__}: {exc}")

    payload = response.pop("payload")
    report = _base_report("accessible_unvalidated")
    report.update(response)
    report["bytes"] = len(payload)
    report["sha256"] = hashlib.sha256(payload).hexdigest()
    if response["content_type"] not in ("text/html", "application/xhtml+xml"):
        report["reason"] = f"unexpected homepage content type: {response['content_type']}"
        return report
    observed = parse_homepage(payload, response["final_url"])
    report["observed"] = observed
    has_catalogue = bool(observed["databank_links"] or
                         observed["publication_calendar_links"] or
                         observed["download_links"])
    if has_catalogue:
        report["status"] = "accessible_catalogue_candidate"
        report["reason"] = ("catalogue signals observed; exports remain unvalidated "
                            "and are not imported")
    elif observed["password_form_count"] or observed["auth_links"]:
        report["status"] = "auth_required"
        report["reason"] = "homepage exposes authentication and no public catalogue links"
    elif observed["script_count"] and observed["visible_text_chars"] < 500:
        report["status"] = "accessible_js_shell_unvalidated"
        report["reason"] = "homepage is a JavaScript shell with no server-rendered catalogue"
    else:
        report["reason"] = "homepage accessible but no catalogue/download links observed"
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Probe CBUSS compatibility without importing observations")
    parser.parse_args()
    print(json.dumps(probe_cbuss(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
