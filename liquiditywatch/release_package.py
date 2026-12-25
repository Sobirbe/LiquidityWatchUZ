"""Atomic, hash-verified release packages and bounded failure diagnostics.

The public package is exactly four files.  A candidate is written to a
staging directory on the same filesystem, verified there, and only then
renamed into place.  An existing package is never overwritten by the build;
recovery promotion keeps the replaced package as a sibling backup.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

PACKAGE_FILES = {"snapshot.json", "index.html", "release.json", ".nojekyll"}
HASHED_FILES = ("snapshot.json", "index.html")
MAX_REVISION_EXAMPLES = 25
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_RELEASE_ID = re.compile(r"^lw-[0-9a-f]{20}$")


def sha256_bytes(payload):
    return hashlib.sha256(payload).hexdigest()


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode()


def make_release_id(meta):
    """Deterministic ID for the data release described by ``meta``.

    The ID is derived before the snapshot is serialized (from generation
    time, previous-release identity and audit content), so it can be stored
    identically in the snapshot audit and the manifest without circularity.
    A dashboard-only republish retains the data release ID.
    """
    seed = {k: v for k, v in meta.items() if k != "release_id"}
    return "lw-" + sha256_bytes(_canonical(seed))[:20]


def previous_release_metadata(baseline, baseline_sha256):
    if baseline is None:
        return None
    meta = baseline.get("release", {})
    daily = meta.get("daily") or []
    return {
        "release_id": meta.get("release_id"),
        "generated_at": meta.get("generated_at"),
        "schema": meta.get("schema"),
        "snapshot_sha256": baseline_sha256,
        "daily_through": max((row.get("last") for row in daily if row.get("last")),
                             default=None),
        "monthly_through": (meta.get("history") or {}).get("last"),
        "quarterly_through": meta.get("concentration_latest"),
    }


def revision_log(previous, current):
    """Bounded, value-level diff of a candidate against the last release."""
    log = {
        "baseline": "previous_release" if previous else "none",
        "series_observations_added": 0,
        "series_observations_removed": 0,
        "values_revised": 0,
        "values_became_missing": 0,
        "values_became_available": 0,
        "quarterly_review_observations_added": 0,
        "quarterly_review_observations_removed": 0,
        "quarterly_review_values_revised": 0,
        "concentration_quarters_added": [],
        "policy_intervals_added": 0,
        "policy_intervals_removed": 0,
        "examples": [],
        "examples_truncated": False,
    }
    if not previous:
        return log

    def example(kind, indicator, period, old, new):
        if len(log["examples"]) < MAX_REVISION_EXAMPLES:
            log["examples"].append({"kind": kind, "indicator": indicator,
                                    "period": period, "previous": old,
                                    "current": new})
        else:
            log["examples_truncated"] = True

    for key, series in current.get("series", {}).items():
        old_points = dict(previous.get("series", {}).get(key, {}).get("points", []))
        new_points = dict(series.get("points", []))
        log["series_observations_added"] += len(set(new_points) - set(old_points))
        log["series_observations_removed"] += len(set(old_points) - set(new_points))
        for period in sorted(set(old_points) & set(new_points)):
            old, new = old_points[period], new_points[period]
            if old == new:
                continue
            if old is not None and new is None:
                log["values_became_missing"] += 1
                example("became_missing", key, period, old, new)
            elif old is None and new is not None:
                log["values_became_available"] += 1
                example("became_available", key, period, old, new)
            else:
                log["values_revised"] += 1
                example("revised", key, period, old, new)

    def review_map(data):
        return {(r["quarter"], r["indicator"], r["measure_type"]): r["value"]
                for r in data.get("quarterly_reviews", [])}

    old_reviews, new_reviews = review_map(previous), review_map(current)
    log["quarterly_review_observations_added"] = len(set(new_reviews) - set(old_reviews))
    log["quarterly_review_observations_removed"] = len(set(old_reviews) - set(new_reviews))
    for key in sorted(set(old_reviews) & set(new_reviews)):
        if old_reviews[key] != new_reviews[key]:
            log["quarterly_review_values_revised"] += 1
            example("quarterly_review_revised", f"review:{key[1]}:{key[2]}",
                    key[0], old_reviews[key], new_reviews[key])

    old_quarters = {r["quarter"] for r in previous.get("concentration", [])}
    log["concentration_quarters_added"] = sorted(
        {r["quarter"] for r in current.get("concentration", [])} - old_quarters)
    old_policy = {tuple(r) for r in previous.get("policy", {}).get("intervals", [])}
    new_policy = {tuple(r) for r in current.get("policy", {}).get("intervals", [])}
    log["policy_intervals_added"] = len(new_policy - old_policy)
    log["policy_intervals_removed"] = len(old_policy - new_policy)
    return log


def _fsync_file(path):
    with open(path, "rb") as handle:
        os.fsync(handle.fileno())


def _fsync_dir(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def verify_package(directory, expected_previous_snapshot_sha256=None):
    """Verify a complete candidate package; raise ValueError on any defect."""
    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError(f"Release package directory missing: {directory}")
    names = {p.name for p in directory.iterdir()}
    if names != PACKAGE_FILES:
        raise ValueError(f"Unexpected release package files: {sorted(names)}")
    payloads = {}
    for name in PACKAGE_FILES:
        path = directory / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Release package entry is not a regular file: {name}")
        payloads[name] = path.read_bytes()
    if not payloads["snapshot.json"] or not payloads["release.json"]:
        raise ValueError("Empty release snapshot or manifest")
    if len(payloads["index.html"]) < 1000 or b"<html" not in payloads["index.html"][:4096].lower():
        raise ValueError("Truncated or invalid dashboard HTML")
    try:
        snapshot = json.loads(payloads["snapshot.json"])
        manifest = json.loads(payloads["release.json"])
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Truncated or invalid release JSON: {exc}") from exc
    if not isinstance(snapshot, dict) or not snapshot.get("series"):
        raise ValueError("Release snapshot has no series")
    files = manifest.get("files")
    if not isinstance(files, dict) or set(files) != set(HASHED_FILES):
        raise ValueError("Release manifest file list mismatch")
    for name in HASHED_FILES:
        if not _SHA256.match(str(files[name])) or files[name] != sha256_bytes(payloads[name]):
            raise ValueError(f"Release package hash mismatch: {name}")
    meta = snapshot.get("release")
    if not isinstance(meta, dict) or meta.get("schema") != 1:
        raise ValueError("Unexpected release snapshot schema")
    if manifest.get("audit") != meta or manifest.get("generated_at") != meta.get("generated_at"):
        raise ValueError("Release manifest and snapshot audit disagree")
    release_id = meta.get("release_id")
    if not release_id or not _RELEASE_ID.match(str(release_id)):
        raise ValueError("Release ID missing or malformed")
    if manifest.get("release_id") != release_id:
        raise ValueError("Manifest release ID disagrees with snapshot")
    if "previous_release" not in meta or manifest.get("previous_release") != meta["previous_release"]:
        raise ValueError("Previous-release chain missing or inconsistent")
    previous = meta["previous_release"]
    if previous is not None:
        if not _SHA256.match(str(previous.get("snapshot_sha256", ""))):
            raise ValueError("Previous-release snapshot hash malformed")
        if (expected_previous_snapshot_sha256
                and previous["snapshot_sha256"] != expected_previous_snapshot_sha256):
            raise ValueError("Previous-release chain does not match the verified baseline")
    log = meta.get("revision_log")
    if not isinstance(log, dict) or manifest.get("revision_log") != log:
        raise ValueError("Revision log missing or inconsistent")
    if len(log.get("examples", [])) > MAX_REVISION_EXAMPLES:
        raise ValueError("Revision log examples exceed the bound")
    return {
        "status": "verified",
        "release_id": release_id,
        "generated_at": meta["generated_at"],
        "previous_release_id": (previous or {}).get("release_id"),
        "snapshot_sha256": files["snapshot.json"],
        "index_sha256": files["index.html"],
        "series": len(snapshot["series"]),
    }


def atomic_package(output, writer):
    """Write via ``writer(staging)``, verify, then rename staging to output.

    Refuses to overwrite an existing output, so a failed candidate can never
    replace the last-known-good package in place.
    """
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise ValueError(f"Release output already exists; refusing to overwrite: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}.staging-",
                                     dir=output.parent))
    try:
        writer(staging)
        for name in PACKAGE_FILES:
            if (staging / name).exists():
                _fsync_file(staging / name)
        report = verify_package(staging)
        _fsync_dir(staging)
        os.rename(staging, output)
        _fsync_dir(output.parent)
        return report
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def promote_package(candidate, target, replace_existing=False):
    """Recovery promotion of a verified candidate, keeping any old package."""
    candidate, target = Path(candidate), Path(target)
    report = verify_package(candidate)
    if candidate.resolve() == target.resolve():
        raise ValueError("Candidate and target are the same directory")
    target.parent.mkdir(parents=True, exist_ok=True)
    backup = None
    if target.exists() or target.is_symlink():
        if not replace_existing:
            raise ValueError("Target package exists; pass --replace-existing to keep it as backup")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = target.with_name(f"{target.name}.backup-{stamp}")
        if backup.exists():
            raise ValueError(f"Backup path already exists: {backup}")
        os.rename(target, backup)
    try:
        os.rename(candidate, target)
        verified = verify_package(target)
        _fsync_dir(target.parent)
    except BaseException:
        if backup is not None and backup.exists() and not target.exists():
            os.rename(backup, target)
        raise
    return {**verified, "promoted_to": str(target),
            "backup": str(backup) if backup else None}


_SECRET = re.compile(
    r"(?i)\b(authorization|bearer|token|password|passwd|secret|api[_-]?key|cookie)"
    r"(\s*[:=]\s*|\s+)(?:bearer\s+)?\S+")
_URL_QUERY = re.compile(r"(https?://[^\s?'\"]+)\?[^\s'\"]*")


def failure_diagnostic(stage, exc):
    """Structured, bounded diagnostic; no raw payloads or credential values."""
    message = _URL_QUERY.sub(r"\1", str(exc))
    message = _SECRET.sub(r"\1\2[redacted]", message)
    return {
        "status": "failed",
        "stage": stage,
        "error_type": type(exc).__name__,
        "message": message[:240],
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "production_preserved": True,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    verify = sub.add_parser("verify", help="verify a candidate package directory")
    verify.add_argument("directory", type=Path)
    verify.add_argument("--expected-previous-snapshot-sha256")
    promote = sub.add_parser("promote", help="promote a verified candidate (recovery)")
    promote.add_argument("candidate", type=Path)
    promote.add_argument("target", type=Path)
    promote.add_argument("--replace-existing", action="store_true",
                         help="keep the existing target as a timestamped backup")
    args = parser.parse_args(argv)
    if args.command == "verify":
        report = verify_package(args.directory,
                                args.expected_previous_snapshot_sha256)
    else:
        report = promote_package(args.candidate, args.target,
                                 args.replace_existing)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
