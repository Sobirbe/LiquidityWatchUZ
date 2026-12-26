"""B31 end-to-end audit of a built release package (read-only).

Stages: atomic package verification (hashes/chain) -> public-monitor
bundle check -> full release validation against the baseline (recomputes
derived payloads) -> download bundle build/reopen validation -> counts.
It never writes to the package or to production.
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import time


def audit_package(package, baseline_snapshot=None):
    package = Path(package)
    stages = {}

    def stage(name, fn):
        started = time.perf_counter()
        result = fn()
        stages[name] = {"seconds": round(time.perf_counter() - started, 3),
                        "status": "passed"}
        return result

    from liquiditywatch.release_package import verify_package
    baseline = None
    baseline_sha = None
    if baseline_snapshot:
        payload = Path(baseline_snapshot).read_bytes()
        baseline_sha = hashlib.sha256(payload).hexdigest()
        baseline = json.loads(payload)
    verified = stage("verify_package", lambda: verify_package(
        package, expected_previous_snapshot_sha256=baseline_sha))

    snapshot_bytes = (package / "snapshot.json").read_bytes()
    manifest_bytes = (package / "release.json").read_bytes()
    index_bytes = (package / "index.html").read_bytes()
    snapshot = json.loads(snapshot_bytes)
    manifest = json.loads(manifest_bytes)

    from liquiditywatch.public_monitor import check_bundle
    monitor = stage("public_monitor_check_bundle", lambda: check_bundle(
        manifest_bytes, snapshot_bytes, index_bytes, manifest))

    from liquiditywatch.release import validate
    # Reproduce the release as built. check_bundle above checks freshness now.
    as_of = datetime.fromisoformat(manifest["generated_at"]).date()
    stage("release_validate_recompute", lambda: validate(snapshot, baseline, today=as_of))

    from liquiditywatch.downloads import build_bundle, validate_bundle
    from liquiditywatch.indicator_registry import load_research_input
    bundle = stage("downloads_build", lambda: build_bundle(
        snapshot, load_research_input()))
    stage("downloads_validate_reopen", lambda: validate_bundle(
        bundle, snapshot, load_research_input()))

    meta = snapshot.get("release") or {}
    registry = (snapshot.get("indicator_registry") or {}).get("indicators", [])
    return {
        "status": "passed",
        "release_id": verified["release_id"],
        "generated_at": verified["generated_at"],
        "previous_release_id": verified["previous_release_id"],
        "snapshot_sha256": verified["snapshot_sha256"],
        "index_sha256": verified["index_sha256"],
        "package_bytes": {name: len(payload) for name, payload in (
            ("snapshot.json", snapshot_bytes),
            ("release.json", manifest_bytes),
            ("index.html", index_bytes))},
        "counts": {
            "series": len(snapshot.get("series", {})),
            "series_points": sum(len(s.get("points", []))
                                 for s in snapshot.get("series", {}).values()),
            "registry_indicators": len(registry),
            "quarterly_review_observations": len(
                snapshot.get("quarterly_reviews", [])),
            "concentration_quarters": len(snapshot.get("concentration", [])),
            "commentary_claims": len(
                (snapshot.get("commentary") or {}).get("items", [])),
            "forecasts_published": len(
                (snapshot.get("forecast_publication") or {}).get("forecasts", [])),
            "download_files": len(bundle),
        },
        "daily_through": monitor.get("daily_through"),
        "monthly_through": monitor.get("monthly_through"),
        "sample_matches": monitor.get("sample_matches"),
        "cbuss_status": (meta.get("cbuss_compatibility") or {}).get("status"),
        "stages": stages,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--baseline", type=Path,
                        help="previous verified snapshot.json")
    args = parser.parse_args(argv)
    print(json.dumps(audit_package(args.package, args.baseline),
                     indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
