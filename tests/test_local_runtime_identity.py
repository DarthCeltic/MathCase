import hashlib
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from scripts.local_runtime_identity import (
    RuntimeIdentityCaptureTimeout,
    _run_identity_worker,
    build_runtime_identity,
    capture_runtime_identity,
    canonical_package_name,
    package_inventory_digest,
)


class LocalRuntimeIdentityTests(unittest.TestCase):
    def test_package_names_use_pep503_normalization(self):
        self.assertEqual(canonical_package_name("My_Package.Name"), "my-package-name")
        self.assertEqual(canonical_package_name("z3-solver"), "z3-solver")

    def test_package_inventory_digest_is_order_independent(self):
        packages = [
            {"name": "alpha", "version": "1", "source_revision": "", "direct_url_sha256": ""},
            {"name": "beta", "version": "2", "source_revision": "rev", "direct_url_sha256": ""},
        ]
        self.assertEqual(package_inventory_digest(packages), package_inventory_digest(reversed(packages)))

    def test_builds_runtime_and_artifact_identity_without_storing_derived_value(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            requirement = root / "requirements.txt"
            requirement.write_bytes(b"z3-solver==5.3.1.0\n")

            identity = build_runtime_identity(
                "z3-smt",
                module_names=("json",),
                derived_values={"lean_path": "private/path/value"},
                extra_files=(("requirements", requirement, True),),
            )

        self.assertEqual(identity["schema_version"], "mathcase-python-runtime-identity-v1")
        self.assertEqual(identity["runtime_kind"], "z3-smt")
        self.assertTrue(identity["packages"])
        self.assertEqual(
            identity["package_inventory_sha256"],
            package_inventory_digest(identity["packages"]),
        )
        artifacts = {artifact["role"]: artifact for artifact in identity["artifacts"]}
        self.assertIn("python_executable", artifacts)
        self.assertIn("json_module_tree", artifacts)
        self.assertEqual(artifacts["requirements"]["sha256"], hashlib.sha256(b"z3-solver==5.3.1.0\n").hexdigest())
        self.assertEqual(artifacts["derived_value:lean_path"]["path"], "(value-redacted)")
        self.assertNotIn("private/path/value", str(identity))

    def test_identity_capture_worker_returns_a_typed_identity(self):
        identity = capture_runtime_identity(
            "z3-smt",
            timeout_seconds=10,
            module_names=("json",),
            derived_values={"lean_path": "private/path"},
        )

        self.assertEqual(identity["schema_version"], "mathcase-python-runtime-identity-v1")
        self.assertEqual(identity["runtime_kind"], "z3-smt")
        self.assertNotIn("private/path", str(identity))

    def test_identity_capture_timeout_kills_and_reaps_a_stalled_worker(self):
        with tempfile.TemporaryDirectory() as temporary:
            pid_file = Path(temporary) / "worker.pid"
            command = [
                sys.executable,
                "-c",
                "import os,pathlib,sys,time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(5)",
                str(pid_file),
            ]
            started = time.monotonic()
            with self.assertRaises(RuntimeIdentityCaptureTimeout) as raised:
                _run_identity_worker(command, {"runtime_kind": "test"}, timeout_seconds=0.1)
            elapsed = time.monotonic() - started

        self.assertTrue(raised.exception.worker_exit_confirmed)
        self.assertGreater(raised.exception.worker_pid, 0)
        self.assertLess(elapsed, 3.0)

    def test_identity_capture_timeout_never_waits_unbounded_after_failed_kill(self):
        class UnkillableWorker:
            pid = 4242

            def __init__(self):
                self.kill_calls = 0
                self.communicate_calls = 0

            def communicate(self, input=None, timeout=None):
                self.communicate_calls += 1
                raise subprocess.TimeoutExpired(["identity-worker"], timeout)

            def poll(self):
                return None

            def kill(self):
                self.kill_calls += 1

        worker = UnkillableWorker()
        started = time.monotonic()
        with (
            mock.patch("scripts.local_runtime_identity.subprocess.Popen", return_value=worker),
            mock.patch("scripts.local_runtime_identity._terminate_identity_worker_tree"),
            self.assertRaises(RuntimeIdentityCaptureTimeout) as raised,
        ):
            _run_identity_worker(
                ["identity-worker"],
                {"runtime_kind": "test"},
                timeout_seconds=0.05,
            )
        elapsed = time.monotonic() - started

        self.assertFalse(raised.exception.worker_exit_confirmed)
        self.assertEqual(worker.kill_calls, 1)
        self.assertEqual(worker.communicate_calls, 3)
        self.assertLess(elapsed, 1.0)


if __name__ == "__main__":
    unittest.main()
