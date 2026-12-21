"""Read-only verification of the public Pages release against its persisted snapshot."""
import argparse
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

BASE = "https://sobirbe.github.io/LiquidityWatchUZ/"
FILES = ("snapshot.json", "index.html")
SOURCES = {"uzonia": 13, "aggregate_liquidity": 13, "interbank_deposits": 12, "interbank_repo": 12}
MAX_SNAPSHOT_AGE = timedelta(days=5)
MAX_DAILY_AGE = 10
MAX_BYTES = 8_000_000


def digest(payload):
    return sha256(payload).hexdigest()


def check_bundle(manifest_bytes, snapshot_bytes, index_bytes, expected, now=None):
    """A delivery/freshness check, not an independent validation of CBU observations."""
    now = now or datetime.now(timezone.utc)
    manifest = json.loads(manifest_bytes)
    snapshot = json.loads(snapshot_bytes)
    files = manifest["files"]
    if set(files) != set(FILES):
        raise ValueError("Unexpected release manifest file list")
    for name, payload in zip(FILES, (snapshot_bytes, index_bytes)):
        if files[name] != digest(payload):
            raise ValueError(f"Published {name} hash mismatch")
    if files["snapshot.json"] != expected["files"]["snapshot.json"]:
        raise ValueError("Published snapshot differs from persisted public-data snapshot")
    if snapshot["release"] != manifest["audit"] or manifest["generated_at"] != snapshot["release"]["generated_at"]:
        raise ValueError("Published audit and snapshot metadata disagree")
    meta = snapshot["release"]
    if meta["schema"] != 1:
        raise ValueError("Unexpected snapshot schema")
    generated = datetime.fromisoformat(meta["generated_at"])
    if generated.utcoffset() is None:
        raise ValueError("Snapshot timestamp has no timezone")
    if generated > now + timedelta(minutes=5):
        raise ValueError("Snapshot timestamp is in the future")
    if now - generated > MAX_SNAPSHOT_AGE:
        raise ValueError("Last successful snapshot verification is more than five days old")
    daily = meta["daily"]
    if len(daily) != len(SOURCES) or {r["source"]:r["sample_matches"] for r in daily} != SOURCES:
        raise ValueError("Expected four source audits and 50 matching sample cells")
    cutoffs = {}
    for row in daily:
        key = row["source"]
        last = date.fromisoformat(row["last"])
        if last > now.date() or (now.date() - last).days > MAX_DAILY_AGE:
            raise ValueError(f"Daily coverage needs attention: {key} ({last})")
        family = [s["points"] for k,s in snapshot["series"].items() if k.startswith(key + "/daily:")]
        if not family or any(not points or points[-1][0] != row["last"] for points in family):
            raise ValueError(f"Daily endpoint and audit disagree: {key}")
        cutoffs[key] = row["last"]
    monthly = meta["history"]["last"]
    monthly_series = [s["points"] for k,s in snapshot["series"].items() if k.startswith("historical/monthly:")]
    if len(monthly_series) != 3 or any(not points or points[-1][0] != monthly for points in monthly_series):
        raise ValueError("Monthly endpoint and audit disagree")
    quarters = snapshot["concentration"]
    if not quarters or quarters[-1]["quarter"] != meta["concentration_latest"]:
        raise ValueError("Concentration endpoint and audit disagree")
    return {"snapshot_utc":meta["generated_at"], "daily_through":cutoffs,
            "monthly_through":monthly, "concentration_through":meta["concentration_latest"],
            "sample_matches":sum(SOURCES.values()), "series":len(snapshot["series"]),
            "snapshot_sha256":files["snapshot.json"]}


def fetch(name):
    request = Request(BASE + name + "?check=" + str(time.time_ns()),
                      headers={"User-Agent":"LiquidityWatch-public-monitor/1.0","Cache-Control":"no-cache"})
    with urlopen(request, timeout=20) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Unexpectedly large public release file")
    return data


def run(expected_path, attempts=3):
    expected = json.loads(Path(expected_path).read_text(encoding="utf-8"))
    for attempt in range(1, attempts + 1):
        try:
            return check_bundle(fetch("release.json"), fetch("snapshot.json"), fetch("index.html"), expected)
        except (OSError, URLError, ValueError, KeyError, TypeError, IndexError) as exc:
            print(f"Verification attempt {attempt}/{attempts} failed: {exc}", flush=True)
            if attempt == attempts:
                raise
            time.sleep(15 * attempt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", required=True, type=Path)
    args = parser.parse_args()
    report = run(args.expected)
    print(json.dumps(report, indent=2, ensure_ascii=False))
