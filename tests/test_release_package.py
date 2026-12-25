import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from liquiditywatch.release_package import (
    atomic_package, failure_diagnostic, make_release_id, promote_package,
    revision_log, verify_package,
)
from liquiditywatch.source_store import store_immutable


def snapshot(generated="2026-12-25T06:00:00+00:00", previous=None, value=1):
    meta = {"schema": 1, "generated_at": generated,
            "previous_release": previous,
            "revision_log": {"examples": [], "values_revised": 0}}
    meta["release_id"] = make_release_id(meta)
    return {"series": {"a/daily:x": {"points": [["2026-12-24", value]]}},
            "release": meta}


def writer_for(data):
    def write(staging):
        (staging / "snapshot.json").write_text(json.dumps(data))
        (staging / "index.html").write_text("<html>" + "x" * 2000 + "</html>")
        manifest = {"release_id": data["release"]["release_id"],
                    "generated_at": data["release"]["generated_at"],
                    "previous_release": data["release"]["previous_release"],
                    "revision_log": data["release"]["revision_log"],
                    "files": {name: hashlib.sha256((staging / name).read_bytes()).hexdigest()
                              for name in ("snapshot.json", "index.html")},
                    "audit": data["release"]}
        (staging / "release.json").write_text(json.dumps(manifest))
        (staging / ".nojekyll").touch()
    return write


class ReleasePackageTest(unittest.TestCase):
    def test_atomic_package_and_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            previous = {"release_id": "lw-" + "0" * 20,
                        "snapshot_sha256": "a" * 64, "generated_at": "2026-12-24T00:00:00+00:00",
                        "schema": 1}
            report = atomic_package(root / "release", writer_for(snapshot(previous=previous)))
            self.assertEqual(report["previous_release_id"], previous["release_id"])
            verified = verify_package(root / "release", "a" * 64)
            self.assertEqual(verified["release_id"], report["release_id"])
            with self.assertRaises(ValueError):
                verify_package(root / "release", "b" * 64)
            # Existing last-known-good is never overwritten by a new build.
            with self.assertRaises(ValueError):
                atomic_package(root / "release", writer_for(snapshot()))
            self.assertEqual(verify_package(root / "release")["release_id"],
                             report["release_id"])

    def test_corrupt_missing_partial_candidates_rejected_and_preserve_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = atomic_package(root / "good", writer_for(snapshot()))
            good_bytes = (root / "good" / "snapshot.json").read_bytes()

            def corrupt(staging):
                writer_for(snapshot())(staging)
                (staging / "snapshot.json").write_text('{"series":')  # truncated

            def missing(staging):
                writer_for(snapshot())(staging)
                (staging / "index.html").unlink()

            def empty(staging):
                writer_for(snapshot())(staging)
                (staging / "snapshot.json").write_text("")

            def hash_mismatch(staging):
                writer_for(snapshot())(staging)
                (staging / "index.html").write_text("<html>" + "y" * 2000 + "</html>")

            for name, writer in (("corrupt", corrupt), ("missing", missing),
                                 ("empty", empty), ("hash", hash_mismatch)):
                with self.assertRaises(ValueError, msg=name):
                    atomic_package(root / name, writer)
                self.assertFalse((root / name).exists(), name)
            # No staging residue, last-known-good untouched.
            self.assertEqual({p.name for p in root.iterdir()}, {"good"})
            self.assertEqual((root / "good" / "snapshot.json").read_bytes(), good_bytes)
            self.assertEqual(verify_package(root / "good")["release_id"],
                             good["release_id"])

    def test_failed_source_update_preserves_production_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            atomic_package(root / "production", writer_for(snapshot()))
            before = {p.name: p.read_bytes() for p in (root / "production").iterdir()}

            def failing_writer(staging):
                (staging / "snapshot.json").write_text("{}")
                raise ConnectionError("cbu.uz unreachable token=should-not-leak")

            with self.assertRaises(ConnectionError):
                atomic_package(root / "candidate", failing_writer)
            self.assertFalse((root / "candidate").exists())
            after = {p.name: p.read_bytes() for p in (root / "production").iterdir()}
            self.assertEqual(before, after)
            diagnostic = failure_diagnostic("release_build",
                                            ConnectionError("x token=should-not-leak"))
            self.assertNotIn("should-not-leak", json.dumps(diagnostic))
            self.assertTrue(diagnostic["production_preserved"])
            self.assertLessEqual(len(diagnostic["message"]), 240)

    def test_promote_recovery_keeps_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            atomic_package(root / "candidate", writer_for(snapshot()))
            atomic_package(root / "production",
                           writer_for(snapshot(generated="2026-12-24T06:00:00+00:00")))
            with self.assertRaises(ValueError):
                promote_package(root / "candidate", root / "production")
            report = promote_package(root / "candidate", root / "production",
                                     replace_existing=True)
            self.assertTrue(Path(report["backup"]).is_dir())
            self.assertEqual(verify_package(root / "production")["release_id"],
                             report["release_id"])
            # A corrupt candidate cannot be promoted over production.
            atomic_package(root / "candidate2", writer_for(snapshot()))
            (root / "candidate2" / "snapshot.json").write_text("{}")
            with self.assertRaises(ValueError):
                promote_package(root / "candidate2", root / "production",
                                replace_existing=True)
            self.assertEqual(verify_package(root / "production")["release_id"],
                             report["release_id"])

    def test_revision_log_counts_and_bounds(self):
        previous = {"series": {"s": {"points": [["2026-01-01", 1],
                                                ["2026-02-01", 2],
                                                ["2026-03-01", None]]}},
                    "quarterly_reviews": [{"quarter": "2026-Q1", "indicator": "a",
                                           "measure_type": "m", "value": 1}],
                    "concentration": [{"quarter": "2026-Q1"}],
                    "policy": {"intervals": [["2025-01-01", "2026-01-01", 14]]}}
        current = {"series": {"s": {"points": [["2026-01-01", 9],
                                               ["2026-02-01", None],
                                               ["2026-03-01", 3],
                                               ["2026-04-01", 4]]}},
                   "quarterly_reviews": [{"quarter": "2026-Q1", "indicator": "a",
                                          "measure_type": "m", "value": 2},
                                         {"quarter": "2026-Q2", "indicator": "a",
                                          "measure_type": "m", "value": 5}],
                   "concentration": [{"quarter": "2026-Q1"}, {"quarter": "2026-Q2"}],
                   "policy": {"intervals": [["2025-01-01", "2026-06-01", 14]]}}
        log = revision_log(previous, current)
        self.assertEqual(log["series_observations_added"], 1)
        self.assertEqual(log["values_revised"], 1)
        self.assertEqual(log["values_became_missing"], 1)
        self.assertEqual(log["values_became_available"], 1)
        self.assertEqual(log["quarterly_review_observations_added"], 1)
        self.assertEqual(log["quarterly_review_values_revised"], 1)
        self.assertEqual(log["concentration_quarters_added"], ["2026-Q2"])
        self.assertEqual(log["policy_intervals_added"], 1)
        many_old = {"series": {"s": {"points": [[f"2026-01-{d:02d}", 1]
                                                for d in range(1, 29)]}}}
        many_new = {"series": {"s": {"points": [[f"2026-01-{d:02d}", 2]
                                                for d in range(1, 29)]}}}
        bounded = revision_log(many_old, many_new)
        self.assertEqual(len(bounded["examples"]), 25)
        self.assertTrue(bounded["examples_truncated"])
        self.assertEqual(bounded["values_revised"], 28)


class SourceStoreTest(unittest.TestCase):
    def test_immutable_store_verifies_and_refuses_corrupt_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = b"official source bytes"
            digest = hashlib.sha256(payload).hexdigest()
            path = Path(tmp) / "raw" / "source" / digest
            store_immutable(path, payload, digest)
            store_immutable(path, payload, digest)  # idempotent reuse
            self.assertEqual(path.read_bytes(), payload)
            path.write_bytes(b"truncated")
            with self.assertRaises(ValueError):
                store_immutable(path, payload, digest)
            with self.assertRaises(ValueError):
                store_immutable(Path(tmp) / "x", payload, "0" * 64)


if __name__ == "__main__":
    unittest.main()
