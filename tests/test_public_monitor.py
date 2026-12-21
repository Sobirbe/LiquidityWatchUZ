from datetime import datetime, timedelta, timezone
import json
import unittest
from liquiditywatch.public_monitor import check_bundle, digest, SOURCES


class PublicMonitorTest(unittest.TestCase):
    now = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)

    def fixture(self):
        last = "2026-12-17"
        meta = {"schema":1,"generated_at":"2026-12-20T19:02:52+00:00",
                "daily":[{"source":k,"last":last,"sample_matches":n} for k,n in SOURCES.items()],
                "history":{"last":"2026-06-01"},"concentration_latest":"2026-Q3"}
        series = {k+"/daily:value":{"points":[[last,0]]} for k in SOURCES}
        series.update({"historical/monthly:"+k:{"points":[["2026-06-01",1]]} for k in ("turnover","rate","balance")})
        return {"release":meta,"series":series,"concentration":[{"quarter":"2026-Q3"}]}

    def bundle(self, snapshot):
        blob = json.dumps(snapshot).encode()
        index = b"<html>dashboard</html>"
        manifest = {"generated_at":snapshot["release"]["generated_at"],
                    "audit":snapshot["release"],
                    "files":{"snapshot.json":digest(blob),"index.html":digest(index)}}
        return json.dumps(manifest).encode(), blob, index, manifest

    def test_healthy(self):
        report = check_bundle(*self.bundle(self.fixture()), now=self.now)
        self.assertEqual(report["sample_matches"],50)
        self.assertEqual(report["monthly_through"],"2026-06-01")

    def test_tampered_html_or_snapshot(self):
        m,s,i,e = self.bundle(self.fixture())
        for parts in [(m,s+b" ",i,e),(m,s,i+b" ",e)]:
            with self.assertRaisesRegex(ValueError,"hash mismatch"):
                check_bundle(*parts,now=self.now)

    def test_persisted_but_not_deployed(self):
        m,s,i,e = self.bundle(self.fixture())
        e["files"]["snapshot.json"]="0"*64
        with self.assertRaisesRegex(ValueError,"persisted"):
            check_bundle(m,s,i,e,now=self.now)

    def test_stale_snapshot(self):
        with self.assertRaisesRegex(ValueError,"five days old"):
            check_bundle(*self.bundle(self.fixture()),now=self.now+timedelta(days=5))

    def test_stale_daily_source_even_if_snapshot_is_recent(self):
        data=self.fixture()
        data["release"]["daily"][0]["last"]="2026-12-01"
        with self.assertRaisesRegex(ValueError,"Daily coverage"):
            check_bundle(*self.bundle(data),now=self.now)

    def test_missing_audit_or_endpoints(self):
        data=self.fixture()
        data["release"]["daily"][0]["sample_matches"]=12
        with self.assertRaisesRegex(ValueError,"50 matching"):
            check_bundle(*self.bundle(data),now=self.now)
        data=self.fixture()
        data["series"]["uzonia/daily:value"]["points"][0][0]="2026-12-16"
        with self.assertRaisesRegex(ValueError,"endpoint"):
            check_bundle(*self.bundle(data),now=self.now)

    def test_audit_manifest_mismatch(self):
        m,s,i,e=self.bundle(self.fixture())
        manifest=json.loads(m)
        manifest["audit"]["history"]["last"]="2026-07-01"
        with self.assertRaisesRegex(ValueError,"metadata"):
            check_bundle(json.dumps(manifest).encode(),s,i,e,now=self.now)

    def test_future_or_unzoned_timestamp(self):
        data=self.fixture()
        data["release"]["generated_at"]="2026-12-22T00:00:00+00:00"
        with self.assertRaisesRegex(ValueError,"future"):
            check_bundle(*self.bundle(data),now=self.now)
        data["release"]["generated_at"]="2026-12-20T19:00:00"
        with self.assertRaisesRegex(ValueError,"timezone"):
            check_bundle(*self.bundle(data),now=self.now)
