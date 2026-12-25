"""B20 unified downloads: tidy CSVs, codebook, Excel workbook and bundle.

Generated deterministically from one verified snapshot plus its indicator
registry.  Observation rows carry only ``indicator_id``, period, value, a
quality flag and a deduplicated ``source_id``; unit, definition, frequency,
coverage, revision policy and the source URL itself live once in the
codebook/sources tables instead of repeating on every row.  Missing values
stay blank with an explicit quality flag, never zero.

The release package stays exactly four files (the publish workflows copy a
fixed list and cannot be edited by the Muse GitHub App), so the dashboard
generates the same bundle client-side from the embedded snapshot; this
module is the reproducible reference implementation and CLI:

    python -m liquiditywatch.downloads --snapshot snapshot.json --out dist-data
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import re
from pathlib import Path
import zipfile

SCHEMA = 1
FREQUENCIES = ("daily", "monthly", "quarterly", "interval")
OBS_FIELDS = ["indicator_id", "period", "period_end", "value",
              "quality_flag", "source_id"]
CODEBOOK_FIELDS = ["indicator_id", "kind", "name_uz", "name_en", "name_ru",
                   "frequency", "unit", "measure_type", "definition",
                   "publisher", "source_id", "adapter",
                   "expected_publication_lag", "latest_observation",
                   "latest_successful_retrieval", "coverage_first",
                   "coverage_last", "coverage_observations",
                   "coverage_numeric", "coverage_missing", "revision_policy",
                   "validation_status", "freshness_status", "dependencies",
                   "structural_break_ids"]
SOURCE_FIELDS = ["source_id", "publisher", "url", "sha256", "page", "scope"]
QUALITY_FIELDS = ["indicator_id", "frequency", "freshness_status",
                  "freshness_age", "freshness_age_unit", "freshness_reason",
                  "validation_status", "coverage_first", "coverage_last",
                  "coverage_observations", "coverage_numeric",
                  "coverage_missing", "latest_observation",
                  "latest_successful_retrieval"]
REVISION_FIELDS = ["kind", "indicator_id", "period", "previous", "current",
                   "release_id", "generated_at"]
CITATION = ("LiquidityWatch UZ. Independent Monetary Policy and Banking "
            "Liquidity Observatory of Uzbekistan. Data release {release_id} "
            "({generated_at}). Sources: Central Bank of Uzbekistan "
            "(cbu.uz); derived indicators computed by LiquidityWatch UZ "
            "from CBU inputs. https://sobirbe.github.io/LiquidityWatchUZ/")
METHODOLOGY = """LiquidityWatch UZ — download methodology

Files
- observations_daily.csv / observations_monthly.csv /
  observations_quarterly.csv / observations_interval.csv: tidy rows
  (indicator_id, period, period_end, value, quality_flag, source_id).
  One row per published record; absent dates are not imputed and missing
  values are blank with a quality flag, never zero.
- codebook.csv: one row per indicator — names (uz/en/ru), frequency, unit,
  measure type, definition, publisher, source, expected publication lag
  (operational threshold, not a CBU deadline), coverage, revision policy,
  validation and freshness status, dependencies, structural-break ids.
- sources.csv: deduplicated source list referenced by source_id, with
  page references and SHA-256 where the snapshot records them.
- revisions.csv: bounded value-level revision examples against the
  previous release (full counts in manifest.json).
- quality.csv: freshness/coverage/validation per indicator.
- manifest.json: release id, generation time, file inventory with row
  counts, byte sizes and SHA-256 hashes, revision summary, citation.
- liquiditywatch-data.xlsx: the same tables as workbook sheets.
- citation.txt: how to cite this release.

Definitions that matter
- Structural liquidity L = C - R + A - P (correspondent balances minus
  reserve averaging requirement plus outstanding absorption minus
  outstanding provision), computed only where every same-date input is a
  validated outstanding stock; blank provision is unavailable, not zero,
  so the daily series is sparse.
- Deposit/REPO maturity buckets are turnover flows, not outstanding
  balances. Quarterly review measure types (quarterly-average stock,
  cumulative flow, end-period) are never combined.
- Autonomous-factor signed contributions exist only where CBU itself
  states a signed contribution; stocks, gross flows, unsigned volumes,
  proxies and valuation stocks never carry one.
- Regime labels are a descriptive LiquidityWatch rule, not an official
  CBU assessment. Associations are descriptive, never causal.
- Expected publication lags are operational monitoring thresholds, not
  official CBU deadlines.

Reproducibility
The bundle is generated deterministically from one snapshot: sorted rows,
fixed zip timestamps, content hashes in manifest.json. Regenerating from
the same snapshot yields byte-identical files.
"""


def _row(indicator, frequency, period, value, flag, source, end=None,
         sha256=None, page=None, scope="series"):
    return {"indicator_id": indicator, "frequency": frequency,
            "period": period, "period_end": end, "value": value,
            "quality_flag": flag, "_source": source, "_sha256": sha256,
            "_page": page, "_scope": scope}


def collect_observations(data, research=None):
    """Tidy observation rows from every materialised snapshot domain."""
    rows = []
    for key, series in sorted((data.get("series") or {}).items()):
        frequency = "monthly" if "/monthly" in key else "daily"
        conflicts = set(series.get("conflicts") or [])
        for period, value in series.get("points", []):
            flag = ("quarantined_conflict" if period in conflicts
                    else "published" if value is not None
                    else "missing_or_withheld")
            rows.append(_row(key, frequency, period, value, flag,
                             series.get("source"),
                             scope="collection" if frequency == "monthly"
                             else "series"))
    policy = data.get("policy") or {}
    for start, end, value in policy.get("intervals", []):
        rows.append(_row("policy", "interval", start, value, "published",
                         policy.get("source"), end=end))
    for start, end, *_ in policy.get("disputed", []):
        rows.append(_row("policy", "interval", start, None, "disputed",
                         policy.get("source"), end=end))
    for record in data.get("concentration", []):
        for key in ("borrow_top3", "lend_top3"):
            value = record.get(key)
            rows.append(_row(key, "quarterly", record["quarter"], value,
                             "published" if value is not None
                             else "missing_or_withheld",
                             record.get("source"), scope="observation"))
    for record in data.get("quarterly_reviews", []):
        rows.append(_row(
            f"review:{record['indicator']}:{record['measure_type']}",
            "quarterly", record["quarter"], record["value"], "published",
            record.get("source"), sha256=record.get("sha256"),
            page=record.get("page"), scope="observation"))
    structural = data.get("structural_liquidity") or {}
    for period, value, status, reasons in structural.get("points", []):
        flag = status + (":" + ";".join(reasons) if reasons else "")
        rows.append(_row("derived:structural_liquidity", "daily", period,
                         value, flag, structural.get("method_source"),
                         scope="derived_identity"))
    # Derived daily series materialised here from their registry
    # dependencies (matched dates only, blank never zero).
    series = data.get("series") or {}
    uzonia = dict((series.get("uzonia/daily:rate") or {}).get("points", []))
    if uzonia and policy.get("intervals"):
        def policy_on(day):
            for start, end, value in policy["intervals"]:
                if start <= day <= end:
                    return value
            return None
        for day in sorted(uzonia):
            rate, pol = uzonia[day], policy_on(day)
            if rate is None or pol is None:
                continue
            rows.append(_row("derived:uzonia_policy_spread", "daily", day,
                             rate - pol, "derived_matched_dates", None,
                             scope="derived"))
    corr = dict((series.get("aggregate_liquidity/daily:correspondent")
                 or {}).get("points", []))
    dev = dict((series.get("aggregate_liquidity/daily:reserve_deviation")
                or {}).get("points", []))
    for day in sorted(set(corr) & set(dev)):
        if corr[day] is None or dev[day] is None:
            continue
        rows.append(_row("derived:implied_reserve_averaging_target",
                         "daily", day, corr[day] - dev[day],
                         "derived_accounting_implication", None,
                         scope="derived"))
    decomposition = data.get("liquidity_decomposition") or {}
    for quarter in decomposition.get("quarters", []):
        change = quarter.get("change") or {}
        rows.append(_row("derived:liquidity_change_decomposition",
                         "quarterly", quarter["quarter"],
                         change.get("dL_trillion_uzs"),
                         change.get("status") or "no_previous_quarter",
                         quarter.get("official_source"),
                         scope="derived_decomposition"))
    regimes = data.get("liquidity_regimes") or {}
    for quarter in regimes.get("quarterly", []):
        rows.append(_row("derived:liquidity_regime", "quarterly",
                         quarter["quarter"],
                         quarter.get("official_L_trillion_uzs"),
                         quarter.get("regime"), quarter.get("source"),
                         scope="derived_descriptive_regime"))
    factors = data.get("autonomous_factors") or {}
    frequency_of = {f["id"]: f["frequency"]
                    for f in factors.get("factors", [])}
    for obs in factors.get("observations", []):
        rows.append(_row(
            f"factor:{obs['factor']}",
            frequency_of.get(obs["factor"], "quarterly"),
            obs["period"], obs["value"], obs.get("class") or "published",
            obs.get("source"), end=obs.get("end"),
            sha256=obs.get("sha256"), page=obs.get("page"),
            scope=("bulletin_table_" + obs["sheet"]) if obs.get("sheet")
            else "factor"))
    if research:
        rem = research["remittances"]
        for record in rem["rows"]:
            rows.append(_row("remittances", "monthly", record["period"],
                             record["usd_million"],
                             record.get("status") or "published",
                             rem["sources"].get(record["source"]),
                             scope="pinned_snapshot"))
    rows.sort(key=lambda r: (r["frequency"], r["indicator_id"],
                             str(r["period"])))
    return rows


def _sources(rows, registry):
    """Deduplicated source table; ids assigned in sorted-url order."""
    found = {}
    for row in rows:
        url = row["_source"]
        if not url:
            row["source_id"] = ""
            continue
        key = (url, row["_sha256"], row["_page"], row["_scope"])
        found.setdefault(key, {"publisher": "Central Bank of Uzbekistan",
                               "url": url, "sha256": row["_sha256"],
                               "page": row["_page"], "scope": row["_scope"]})
    for entry in (registry or {}).get("indicators", []):
        url = (entry.get("source") or {}).get("url")
        if url and not any(k[0] == url for k in found):
            found[(url, None, None, "registry")] = {
                "publisher": entry["source"].get("publisher"),
                "url": url, "sha256": None, "page": None,
                "scope": "registry"}
    ordered = sorted(found.items(),
                     key=lambda kv: (kv[0][0], str(kv[0][1]),
                                     str(kv[0][2]), kv[0][3]))
    ids = {}
    table = []
    for index, (key, record) in enumerate(ordered, 1):
        source_id = f"S{index:03d}"
        ids[key] = source_id
        table.append({"source_id": source_id, **record})
    for row in rows:
        if row["_source"]:
            row["source_id"] = ids[(row["_source"], row["_sha256"],
                                    row["_page"], row["_scope"])]
    by_url = {}
    for record in table:
        by_url.setdefault(record["url"], record["source_id"])
    return table, by_url


def codebook_rows(registry, source_ids_by_url):
    rows = []
    for entry in (registry or {}).get("indicators", []):
        names = entry.get("names") or {}
        coverage = entry.get("coverage") or {}
        lag = entry.get("expected_publication_lag") or {}
        rows.append({
            "indicator_id": entry["id"], "kind": entry.get("kind"),
            "name_uz": names.get("uz"), "name_en": names.get("en"),
            "name_ru": names.get("ru"),
            "frequency": entry.get("frequency"), "unit": entry.get("unit"),
            "measure_type": entry.get("measure_type"),
            "definition": entry.get("definition"),
            "publisher": (entry.get("source") or {}).get("publisher"),
            "source_id": source_ids_by_url.get(
                (entry.get("source") or {}).get("url"), ""),
            "adapter": (entry.get("source") or {}).get("adapter"),
            "expected_publication_lag": (
                f"{lag.get('unit')}: current<={lag.get('current_max')}, "
                f"awaiting<={lag.get('awaiting_max')} "
                f"({lag.get('basis')})"),
            "latest_observation": entry.get("latest_observation"),
            "latest_successful_retrieval":
                entry.get("latest_successful_retrieval"),
            "coverage_first": coverage.get("first"),
            "coverage_last": coverage.get("last"),
            "coverage_observations": coverage.get("observations"),
            "coverage_numeric": coverage.get("numeric"),
            "coverage_missing": coverage.get("missing"),
            "revision_policy": entry.get("revision_policy"),
            "validation_status": entry.get("validation_status"),
            "freshness_status": (entry.get("freshness") or {}).get("status"),
            "dependencies": ";".join(entry.get("dependencies") or []),
            "structural_break_ids":
                ";".join(entry.get("structural_break_ids") or []),
        })
    return sorted(rows, key=lambda r: r["indicator_id"])


def quality_rows(registry):
    rows = []
    for entry in (registry or {}).get("indicators", []):
        freshness = entry.get("freshness") or {}
        coverage = entry.get("coverage") or {}
        rows.append({
            "indicator_id": entry["id"],
            "frequency": entry.get("frequency"),
            "freshness_status": freshness.get("status"),
            "freshness_age": freshness.get("age"),
            "freshness_age_unit": freshness.get("age_unit"),
            "freshness_reason": freshness.get("reason"),
            "validation_status": entry.get("validation_status"),
            "coverage_first": coverage.get("first"),
            "coverage_last": coverage.get("last"),
            "coverage_observations": coverage.get("observations"),
            "coverage_numeric": coverage.get("numeric"),
            "coverage_missing": coverage.get("missing"),
            "latest_observation": entry.get("latest_observation"),
            "latest_successful_retrieval":
                entry.get("latest_successful_retrieval"),
        })
    return sorted(rows, key=lambda r: r["indicator_id"])


def revision_rows(data):
    meta = data.get("release") or {}
    log = meta.get("revision_log") or {}
    return [{"kind": ex.get("kind"), "indicator_id": ex.get("indicator"),
             "period": ex.get("period"), "previous": ex.get("previous"),
             "current": ex.get("current"),
             "release_id": meta.get("release_id"),
             "generated_at": meta.get("generated_at")}
            for ex in log.get("examples", [])]


def _csv_bytes(fields, rows):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore",
                            lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: ("" if row.get(k) is None else row.get(k))
                         for k in fields})
    return buffer.getvalue().encode("utf-8")


def _fixed_zip(entries):
    """Deterministic zip: sorted names, fixed timestamps, deflate."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=9) as archive:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, entries[name])
    return buffer.getvalue()


def _excel_bytes(sheets, generated_at):
    """Workbook via openpyxl (lazy import), zip-normalised for reproducibility."""
    from openpyxl import Workbook
    workbook = Workbook()
    workbook.remove(workbook.active)
    stamp = None
    if generated_at:
        try:
            stamp = datetime.fromisoformat(
                generated_at.replace("Z", "+00:00")).astimezone(
                    timezone.utc).replace(tzinfo=None)
        except ValueError:
            stamp = None
    if stamp:
        workbook.properties.created = stamp
        workbook.properties.modified = stamp
    workbook.properties.creator = "LiquidityWatch UZ"
    workbook.properties.title = "LiquidityWatch UZ data release"
    for name, fields, rows in sheets:
        sheet = workbook.create_sheet(name[:31])
        sheet.append(fields)
        for row in rows:
            sheet.append([row.get(field) for field in fields])
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for column in sheet.columns:
            width = max((len(str(cell.value)) for cell in column
                         if cell.value is not None), default=10)
            sheet.column_dimensions[column[0].column_letter].width = \
                min(max(width + 2, 11), 42)
    buffer = io.BytesIO()
    workbook.save(buffer)
    # Rewrite the zip with fixed entry timestamps so identical input
    # produces byte-identical output.
    entries = {}
    with zipfile.ZipFile(io.BytesIO(buffer.getvalue())) as archive:
        for name in archive.namelist():
            entries[name] = archive.read(name)
    # openpyxl rewrites dcterms:modified to wall-clock on save; normalise
    # core properties to the release stamp so bytes are reproducible (B30).
    core = entries.get("docProps/core.xml")
    if core is not None and stamp is not None:
        iso = stamp.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
        entries["docProps/core.xml"] = re.sub(
            rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*(</dcterms:(?:created|modified)>)",
            rb"\g<1>" + iso + rb"\g<2>", core)
    return _fixed_zip(entries)


def build_bundle(data, research=None):
    """Return {filename: bytes} for the full download bundle."""
    meta = data.get("release") or {}
    registry = data.get("indicator_registry") or {}
    rows = collect_observations(data, research)
    sources, by_url = _sources(rows, registry)
    codebook = codebook_rows(registry, by_url)
    quality = quality_rows(registry)
    revisions = revision_rows(data)
    by_frequency = {f: [r for r in rows if r["frequency"] == f]
                    for f in FREQUENCIES}
    files = {}
    for frequency in FREQUENCIES:
        files[f"observations_{frequency}.csv"] = _csv_bytes(
            OBS_FIELDS, by_frequency[frequency])
    files["codebook.csv"] = _csv_bytes(CODEBOOK_FIELDS, codebook)
    files["sources.csv"] = _csv_bytes(SOURCE_FIELDS, sources)
    files["revisions.csv"] = _csv_bytes(REVISION_FIELDS, revisions)
    files["quality.csv"] = _csv_bytes(QUALITY_FIELDS, quality)
    files["methodology.txt"] = METHODOLOGY.encode("utf-8")
    files["citation.txt"] = (CITATION.format(
        release_id=meta.get("release_id") or "unreleased",
        generated_at=(meta.get("generated_at") or "")[:10]) + "\n"
    ).encode("utf-8")
    readme_rows = [{"item": "release_id", "value": meta.get("release_id")},
                   {"item": "generated_at", "value": meta.get("generated_at")},
                   {"item": "indicators", "value": len(codebook)},
                   {"item": "observations", "value": len(rows)},
                   {"item": "citation", "value": files["citation.txt"]
                    .decode("utf-8").strip()}]
    sheets = [("README", ["item", "value"], readme_rows),
              ("codebook", CODEBOOK_FIELDS, codebook)]
    sheets += [(f, OBS_FIELDS, by_frequency[f]) for f in FREQUENCIES]
    sheets += [("sources", SOURCE_FIELDS, sources),
               ("revisions", REVISION_FIELDS, revisions),
               ("quality", QUALITY_FIELDS, quality)]
    files["liquiditywatch-data.xlsx"] = _excel_bytes(
        sheets, meta.get("generated_at"))
    inventory = []
    row_counts = {f"observations_{f}.csv": len(by_frequency[f])
                  for f in FREQUENCIES}
    row_counts.update({"codebook.csv": len(codebook),
                       "sources.csv": len(sources),
                       "revisions.csv": len(revisions),
                       "quality.csv": len(quality)})
    for name in sorted(files):
        inventory.append({
            "name": name, "bytes": len(files[name]),
            "sha256": hashlib.sha256(files[name]).hexdigest(),
            "rows": row_counts.get(name)})
    manifest = {
        "schema": SCHEMA, "release_id": meta.get("release_id"),
        "generated_at": meta.get("generated_at"),
        "previous_release": meta.get("previous_release"),
        "indicators": len(codebook), "observations": len(rows),
        "observations_by_frequency": {f: len(by_frequency[f])
                                      for f in FREQUENCIES},
        "missing_values": sum(1 for r in rows if r["value"] is None),
        "revision_summary": {k: v for k, v in
                             (meta.get("revision_log") or {}).items()
                             if k != "examples"},
        "files": inventory,
        "citation": files["citation.txt"].decode("utf-8").strip(),
        "missing_value_rule": "blank with quality_flag, never zero",
        "source_rule": "source_id references sources.csv; unit/definition "
                       "in codebook.csv, not repeated per row",
    }
    files["manifest.json"] = (json.dumps(manifest, indent=2,
                                         ensure_ascii=False) + "\n"
                              ).encode("utf-8")
    files["liquiditywatch-data.zip"] = _fixed_zip(files)
    return files


def summary(data, research=None):
    """Manifest summary stored in the release audit (no circular hashes)."""
    rows = collect_observations(data, research)
    registry = data.get("indicator_registry") or {}
    return {
        "schema": SCHEMA,
        "files": [f"observations_{f}.csv" for f in FREQUENCIES] + [
            "codebook.csv", "sources.csv", "revisions.csv", "quality.csv",
            "methodology.txt", "citation.txt", "manifest.json",
            "liquiditywatch-data.xlsx", "liquiditywatch-data.zip"],
        "indicators": len(registry.get("indicators", [])),
        "observations": len(rows),
        "observations_by_frequency": {
            f: sum(1 for r in rows if r["frequency"] == f)
            for f in FREQUENCIES},
        "missing_values": sum(1 for r in rows if r["value"] is None),
        "generated_client_side": True,
        "missing_value_rule": "blank with quality_flag, never zero",
    }


def validate_bundle(files, data, research=None):
    """Recompute and check counts, values, hashes and missing semantics."""
    expected = build_bundle(data, research)
    if set(files) != set(expected):
        raise ValueError(f"Bundle file set mismatch: {sorted(files)}")
    for name, payload in expected.items():
        if files[name] != payload:
            raise ValueError(f"Bundle file is not reproducible: {name}")
    manifest = json.loads(files["manifest.json"])
    for item in manifest["files"]:
        payload = files[item["name"]]
        if item["bytes"] != len(payload) or \
                item["sha256"] != hashlib.sha256(payload).hexdigest():
            raise ValueError(f"Manifest hash mismatch: {item['name']}")
    rows = collect_observations(data, research)
    registry_ids = {e["id"] for e in
                    (data.get("indicator_registry") or {})
                    .get("indicators", [])}
    unknown = {r["indicator_id"] for r in rows} - registry_ids
    if registry_ids and unknown:
        raise ValueError(f"Observations without codebook entry: {unknown}")
    for frequency in FREQUENCIES:
        text = files[f"observations_{frequency}.csv"].decode("utf-8")
        parsed = list(csv.DictReader(io.StringIO(text)))
        want = [r for r in rows if r["frequency"] == frequency]
        if len(parsed) != len(want):
            raise ValueError(f"Row count mismatch: {frequency}")
        for got, exp in zip(parsed, want):
            if got["indicator_id"] != exp["indicator_id"] or \
                    got["period"] != str(exp["period"]):
                raise ValueError(f"Row identity mismatch: {frequency}")
            if exp["value"] is None:
                if got["value"] != "" or not got["quality_flag"]:
                    raise ValueError("Missing value not blank+flagged")
            elif float(got["value"]) != float(exp["value"]):
                raise ValueError(f"Value mismatch: {exp['indicator_id']}")
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    from liquiditywatch.indicator_registry import load_research_input
    data = json.loads(args.snapshot.read_text(encoding="utf-8"))
    files = build_bundle(data, load_research_input())
    validate_bundle(files, data, load_research_input())
    args.out.mkdir(parents=True, exist_ok=True)
    for name, payload in sorted(files.items()):
        (args.out / name).write_bytes(payload)
    print(json.dumps({"files": sorted(files),
                      "bytes": {k: len(v) for k, v in sorted(files.items())}},
                     indent=2))


if __name__ == "__main__":
    main()
