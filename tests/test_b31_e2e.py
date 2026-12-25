"""B31: end-to-end audit tool simulated failures (genuine run in docs/E2E.md)."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parent))
from test_release_package import snapshot, writer_for  # noqa: E402

from liquiditywatch.e2e_audit import audit_package  # noqa: E402
from liquiditywatch.release_package import atomic_package  # noqa: E402


class E2EAuditFailureTest(unittest.TestCase):
    def test_tampered_package_rejected_before_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            atomic_package(root / "pkg", writer_for(snapshot()))
            (root / "pkg" / "index.html").write_text(
                "<html>" + "z" * 2000 + "</html>")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                audit_package(root / "pkg")

    def test_wrong_baseline_chain_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            previous = {"release_id": "lw-" + "0" * 20,
                        "snapshot_sha256": "a" * 64,
                        "generated_at": "2026-12-24T00:00:00+00:00",
                        "schema": 1}
            atomic_package(root / "pkg",
                           writer_for(snapshot(previous=previous)))
            baseline = root / "baseline.json"
            baseline.write_text(json.dumps(snapshot()))
            with self.assertRaisesRegex(ValueError, "chain"):
                audit_package(root / "pkg", baseline)

    def test_minimal_package_fails_full_validation_not_silently(self):
        # A package can be hash-valid yet analytically incomplete; the
        # recompute stage must refuse it rather than report passed.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            atomic_package(root / "pkg", writer_for(snapshot()))
            with self.assertRaises(Exception):
                audit_package(root / "pkg")


if __name__ == "__main__":
    unittest.main()
