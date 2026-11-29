import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from resume_original import FINAL, record_success, validate_prefix

def digest(data):
    return hashlib.sha256(data).hexdigest()

class ResumePrefixTests(unittest.TestCase):
    def make_prior(self, root):
        prior = root / "prior"
        for name in ("sources", "logs", "oleans"):
            (prior / name).mkdir(parents=True)
        expected, rows = [], []
        for name in ("A", "B", FINAL):
            source = root / "src" / (name + ".lean")
            source.parent.mkdir(exist_ok=True)
            content = f"theorem {name.lower()} := by trivial\n".encode()
            source.write_bytes(content)
            expected.append(("compile", name, source, {"source_sha256": digest(content),
                "olean_sha256": digest((name+"olean").encode()),
                "expected_olean_sha256": digest((name+"old").encode())}))
        for name, index in (("A", 0), ("B", 1)):
            source = expected[index][2].read_bytes()
            olean = (name+"olean").encode()
            (prior/"sources"/(name+".lean")).write_bytes(source)
            (prior/"oleans"/(name+".olean")).write_bytes(olean)
            (prior/"logs"/(name+".stdout")).write_bytes(b"")
            (prior/"logs"/(name+".stderr")).write_bytes(b"")
            rows.append({"kind":"compile","module":name,"source_sha256":digest(source),
                "exit_code":0,"normalized_stdout_matches":True,"stdout_sha256":digest(b""),
                "stderr_sha256":digest(b""),"olean_sha256":digest(olean),
                "nov18_phase2_olean_match":True})
        stage_path=prior/"stages.jsonl"
        stage_path.write_text("".join(json.dumps(row)+"\n" for row in rows))
        status={"schema":"mathcase-original-m20-public-replay-v2","mode":"full",
            "status":"TIMED_OUT","stage":FINAL,"last_completed_stage":"B",
            "completed_compiles":2,"completed_audits":0,"completed_queries":0,
            "nov18_phase2_olean_matches":2,
            "runner_sha256":"100b7b827669578a93e9a6bb41d981f107e3d423d05c600252a427caacdb8b37",
            "timeout_seconds_per_stage":600,"stage_started_utc":"2026-01-01T00:00:00+00:00",
            "finished_utc":"2026-01-01T00:10:01+00:00"}
        status_path=prior/"status.json"
        status_path.write_text(json.dumps(status))
        return prior, expected, status_path, stage_path

    def test_valid_prefix(self):
        with tempfile.TemporaryDirectory() as temp:
            prior, expected, status, stages=self.make_prior(Path(temp))
            result, reused=validate_prefix(prior,expected,2,digest(status.read_bytes()),
                digest(stages.read_bytes()))
            self.assertEqual(result["status"],"TIMED_OUT")
            self.assertEqual([x["module"] for x in reused],["A","B"])

    def test_changed_olean_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            prior, expected, status, stages=self.make_prior(Path(temp))
            (prior/"oleans"/"B.olean").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"OLEAN hash mismatch: B"):
                validate_prefix(prior,expected,2,digest(status.read_bytes()),digest(stages.read_bytes()))

    def test_reordered_stage_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            prior, expected, status, stages=self.make_prior(Path(temp))
            rows=stages.read_text().splitlines()
            stages.write_text("\n".join(reversed(rows))+"\n")
            with self.assertRaisesRegex(ValueError,"stage order/status mismatch"):
                validate_prefix(prior,expected,2,digest(status.read_bytes()),digest(stages.read_bytes()))

    def test_partial_final_olean_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            prior, expected, status, stages=self.make_prior(Path(temp))
            (prior/"oleans"/(FINAL+".olean")).write_bytes(b"partial")
            with self.assertRaisesRegex(ValueError,"exactly 362 completed OLEANs"):
                validate_prefix(prior,expected,2,digest(status.read_bytes()),digest(stages.read_bytes()))

    def test_resumed_finalization_counts_theorem_and_audits(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            audit_source = root / "audit.lean"
            audit_source.write_text("#print axioms target\n" * 4262, encoding="utf-8")
            empty_source = root / "empty.lean"
            empty_source.write_text("", encoding="utf-8")
            status = {
                "completed_compiles": 362,
                "completed_audits": 0,
                "completed_queries": 0,
                "original_olean_matches": 0,
                "nov18_phase2_olean_matches": 362,
            }
            compile_event = {
                "historical_expected_olean_match": True,
                "nov18_phase2_olean_match": True,
            }
            record_success(status, "compile", compile_event, audit_source)
            for _ in range(23):
                record_success(status, "audit", {}, audit_source if _ == 0 else empty_source)
            self.assertEqual(status["completed_compiles"], 363)
            self.assertEqual(status["completed_audits"], 23)
            self.assertEqual(status["completed_queries"], 4262)
            self.assertEqual(status["nov18_phase2_olean_matches"], 363)

if __name__ == "__main__":
    unittest.main()
