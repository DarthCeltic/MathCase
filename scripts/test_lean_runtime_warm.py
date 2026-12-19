"""No Docker/provider calls: regression checks for the optional import worker."""
import copy
import hashlib
import io
import json
from pathlib import Path
import queue
import subprocess
import struct
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

import lean_runtime_warm as warm


class WarmWorkerTests(unittest.TestCase):
    def test_docker_identity_resolves_filesystem_alias_without_casefolding_other_paths(self):
        executable = self.root / "docker.exe"
        executable.write_bytes(b"synthetic executable identity fixture")
        alias = executable.with_suffix(".EXE") if warm.os.name == "nt" else executable.parent / "." / executable.name
        self.assertEqual(warm._canonical_docker_executable(str(alias)), str(executable.resolve(strict=True)))
        other = self.root / "other.exe"
        other.write_bytes(b"different synthetic executable")
        self.assertNotEqual(warm._canonical_docker_executable(str(other)), warm._canonical_docker_executable(str(executable)))






    def native_environment(self):
        inventory = self.root / "inventory.jsonl"
        inventory.write_bytes(b'{"schema_version":"synthetic-unit-inventory"}\n')
        manifest = {"snapshot_id": "f" * 64, "module_search_path": ["/mathcase/project/.lake/build/lib/lean"],
                    "inventory_path": str(inventory), "inventory_sha256": hashlib.sha256(inventory.read_bytes()).hexdigest()}
        return {"identity": {"image_digest": warm.IMPORT_IMAGE, "toolchain": "leanprover/lean4:v4.33.1",
                    "imports": ["Mathlib.Data.Nat.Prime.Basic"], "manifest_path": self.manifest.resolve().as_posix(), "manifest_sha256": "a" * 64},
                "manifest": manifest}

    @staticmethod
    def native_fixture():
        library = b"/opt/lean/bin/../lib/lean/libleanshared.so"
        header = bytearray(96)
        header[:5], header[5], header[6] = b"olean", 3, 1
        header[7:13] = b"4.33.1"
        header[40:80] = warm.IMPORT_REVISION.encode()
        struct.pack_into("<Q", header, 88, 8)
        return bytes(header) + bytes(8) + struct.pack("<IIQI", 0, 1, 0, len(library)) + library

    def native_process(self, *, exit_code=0, supersede=False, diagnostics=b""):
        # Native fixture bytes are intentionally synthetic, not Lean evidence.
        def start(args, **kwargs):
            header = self.native_fixture()
            dependencies = b'[{"olean":"/opt/lean/lib/lean/Init.olean"}]'
            transfer = warm.IMPORT_ARTIFACT_MARKER + f"{len(header)}\n{len(dependencies)}\n".encode() + header + dependencies
            kwargs["stdout"].write(transfer)
            kwargs["stdout"].flush()
            kwargs["stderr"].write(diagnostics)
            kwargs["stderr"].flush()
            if supersede:
                self.worker._generation += 1
                self.worker._status = {"state": "PREPARING", "newer_generation": True}
            process = Mock()
            process.returncode = exit_code
            process.poll.return_value = exit_code
            return process
        return start





    def test_native_preparation_unsupported_environment_uses_no_docker(self):
        environment = self.native_environment()
        environment["identity"]["imports"] = ["Init"]
        with patch.object(warm.subprocess, "Popen", side_effect=AssertionError("unsupported preparation must not run")):
            result = self.worker._prepare_import_header(0, environment, "docker", warm.IMPORT_IMAGE)
        self.assertEqual(result["state"], "UNSUPPORTED")

    def test_native_header_and_dependency_paths_fail_closed(self):
        fixture = self.native_fixture()
        self.assertEqual(warm._import_header_description(fixture)["closure_count"], 0)
        with self.assertRaises(ValueError):
            warm._import_header_description(fixture[:-1])
        with self.assertRaises(ValueError):
            warm._import_dependency_check(b'[{"olean":"/mathcase/input/Evil.olean"}]', self.native_environment()["manifest"])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = self.root / "manifest.json"
        self.manifest.write_text(json.dumps({
            "schema_version": "mathcase-lean-snapshot-manifest-v1",
            "image_digest": "sha256:" + "1" * 64,
            "toolchain": "leanprover/lean4:v4.19.0",
            "module_search_path": ["/mathcase/.lake/build/lib/lean"],
            "allowed_imports": ["Mathlib.Data.Nat.Prime.Basic", "Mathlib.Data.Nat.Basic"],
        }))
        self.profile = {
            "imports": ["Mathlib.Data.Nat.Prime.Basic"],
            "lean_sandbox_image": "sha256:" + "1" * 64,
            "toolchain": "leanprover/lean4:v4.19.0",
            "lean_snapshot_manifest": str(self.manifest),
            "lean_snapshot_manifest_sha256": hashlib.sha256(self.manifest.read_bytes()).hexdigest(),
        }
        self.worker = warm.LeanRuntimeWarmWorker(self.root)

    def ready(self):
        self.worker._generation = 1
        self.worker._process = Mock()
        self.worker._process.poll.return_value = None
        self.worker._status = {"state": "READY", "generation": 1, "container_name": "test"}
        self.worker.start_background = Mock(side_effect=lambda p: copy.deepcopy(self.worker._status))
        self.worker._docker_stats = Mock(return_value={"state": "TEST"})

    def test_identity_binds_worker_source_config_and_import_order(self):
        original = warm._profile_environment(self.root, self.profile)
        self.assertEqual(original["identity"]["worker_source_sha256"], hashlib.sha256(Path(warm.__file__).read_bytes()).hexdigest())
        self.assertFalse(original["identity"]["case_material_included"])
        self.profile["imports"].append("Mathlib.Data.Nat.Basic")
        self.assertNotEqual(original["identity"]["environment_sha256"], warm._profile_environment(self.root, self.profile)["identity"]["environment_sha256"])
        self.assertEqual(original["identity"]["imports"], ["Mathlib.Data.Nat.Prime.Basic"])
        with patch.object(warm, "DOCKER_CPUS", "1"):
            self.assertNotEqual(original["identity"]["environment_sha256"], warm._profile_environment(self.root, self.profile)["identity"]["environment_sha256"])






    def test_changed_manifest_and_unpinned_image_are_rejected(self):
        self.manifest.write_bytes(self.manifest.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "digest changed"):
            warm._profile_environment(self.root, self.profile)
        self.profile["lean_sandbox_image"] = "mathcase:latest"
        with self.assertRaises(ValueError):
            warm._profile_environment(self.root, self.profile)

    def test_search_path_injection_is_rejected(self):
        for value in ("/mathcase/../secrets", "/mathcase/a:/outside", "/mathcase/a\n--bad"):
            data = json.loads(self.manifest.read_bytes())
            data["module_search_path"] = [value]
            self.manifest.write_text(json.dumps(data))
            self.profile["lean_snapshot_manifest_sha256"] = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
            with self.subTest(value=value), self.assertRaises(ValueError):
                warm._profile_environment(self.root, self.profile)

    def test_invalid_new_profile_does_not_destroy_ready_worker(self):
        self.worker._status = {"state": "READY", "marker": "preserve"}
        self.assertEqual(self.worker.start_background({})["state"], "FAILED")
        self.assertEqual(self.worker._status, {"state": "READY", "marker": "preserve"})

    def test_status_cannot_mutate_bound_identity(self):
        self.worker._status = {"state": "NOT_STARTED", "identity": {"imports": ["Init"]}}
        self.worker.status()["identity"]["imports"].append("Injected")
        self.assertEqual(self.worker._status["identity"]["imports"], ["Init"])

    def test_dispatch_observation_does_no_io_or_lease_mutation(self):
        self.worker._status = {
            "state": "PAUSED", "generation": 4,
            "identity": {"imports": ["Init"]},
        }
        self.worker._generation = 4
        self.worker._active_uses = 2
        self.worker._leases.generations = [4, 4]
        self.worker._process = Mock()
        with patch.object(warm.subprocess, "run", side_effect=AssertionError("Docker must not run")), \
                patch.object(warm.subprocess, "Popen", side_effect=AssertionError("No process may start")), \
                patch.object(self.worker, "_docker_stats", side_effect=AssertionError("No resource refresh")), \
                patch.object(self.worker, "_reconcile_process_state_locked", side_effect=AssertionError("No liveness refresh")), \
                patch.object(self.worker, "start_background", side_effect=AssertionError("No lifecycle changes")):
            snapshot = self.worker.peek_status()
        self.assertEqual(snapshot["state"], "PAUSED")
        self.assertNotIn("resource_observation", snapshot)
        self.assertEqual(self.worker._active_uses, 2)
        self.assertEqual(self.worker._leases.generations, [4, 4])
        self.worker._process.poll.assert_not_called()
        snapshot["identity"]["imports"].append("Injected")
        self.assertEqual(self.worker._status["identity"]["imports"], ["Init"])

    def test_container_has_isolation_and_owner_not_credentials(self):
        source = self.root / warm.WARM_FILE
        source.write_text("example : True := by trivial\n")
        zone = self.root / "zoneinfo"
        zone.mkdir()
        args = self.worker._container_args("docker", "test", self.profile["lean_sandbox_image"], json.loads(self.manifest.read_bytes()), source, zone, environment_sha="1" * 64)
        for flag in ("--network=none", "--read-only", "--pull=never", "--cap-drop=ALL", "--user=65532:65532", "--pids-limit=128"):
            self.assertIn(flag, args)
        self.assertIn("--cpus=" + warm.DOCKER_CPUS, args)
        self.assertIn("--memory=" + warm.DOCKER_MEMORY, args)
        self.assertIn("com.mathcase.worker-owner=" + self.worker._owner_id, args)
        with patch.dict(warm.os.environ, {"NEBIUS_API_KEY": "NEVER_COPY", "OPENAI_API_KEY": "NEVER_COPY"}):
            self.assertNotIn("NEBIUS_API_KEY", self.worker._docker_environment())
            self.assertNotIn("OPENAI_API_KEY", self.worker._docker_environment())

    def test_cleanup_rejects_other_owner_even_same_environment(self):
        name = "mathcase-warm-" + self.worker._owner_id[:12] + "-1"
        labels = {"com.mathcase.component": "lean-warm-runtime", "com.mathcase.environment-sha256": "1" * 64, "com.mathcase.worker-owner": "different"}
        with patch.object(warm.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, json.dumps(labels).encode(), b"")) as run:
            self.worker._remove_owned_container(name, environment_sha="1" * 64)
            self.assertEqual(run.call_count, 1)
            self.worker._remove_owned_container("mathcase-warm-other-1", environment_sha="1" * 64)
            self.assertEqual(run.call_count, 1)

    def test_acquisitions_serialize_health_and_lease_release(self):
        self.ready()
        active = 0
        maximum = 0
        lock = threading.Lock()
        barrier = threading.Barrier(3)
        results = []
        def health(**kwargs):
            nonlocal active, maximum
            with lock:
                active += 1
                maximum = max(maximum, active)
            time.sleep(0.03)
            with lock:
                active -= 1
        self.worker._health_check = health
        def acquire():
            barrier.wait()
            results.append(self.worker.acquire_ready(self.profile, timeout_seconds=2))
            self.worker.release()
        threads = [threading.Thread(target=acquire) for _ in range(2)]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join(3)
            self.assertFalse(thread.is_alive())
        self.assertTrue(all(result.get("acquired") for result in results))
        self.assertEqual(maximum, 1)
        self.assertEqual(self.worker._active_uses, 0)

    def test_cancelled_health_never_overwrites_new_generation(self):
        self.ready()
        def health(**kwargs):
            self.worker._generation = 2
            self.worker._status = {"state": "READY", "generation": 2, "marker": "new"}
            self.worker._active_uses = 3
            raise RuntimeError("superseded")
        self.worker._health_check = health
        result = self.worker.acquire_ready(self.profile)
        self.assertEqual(result["state"], "CANCELLED")
        self.assertEqual(self.worker._status["marker"], "new")
        self.assertEqual(self.worker._active_uses, 3)

    def test_stale_release_never_decrements_new_generation(self):
        self.worker._generation = 2
        self.worker._active_uses = 1
        self.worker._leases.generations = [1]
        self.worker.release()
        self.assertEqual(self.worker._active_uses, 1)

    def test_stale_idle_pause_cannot_overwrite_new_generation(self):
        self.ready()
        # idle for longer than the pause threshold, whatever the machine's uptime is
        self.worker._last_activity = time.monotonic() - self.worker.idle_pause_seconds - 1
        def pause(*args, **kwargs):
            self.worker._generation = 2
            self.worker._status = {"state": "READY", "generation": 2, "marker": "new"}
            return subprocess.CompletedProcess([], 1, b"", b"")
        with patch.object(warm.subprocess, "run", side_effect=pause):
            self.worker._pause_if_idle()
        self.assertEqual(self.worker._status["marker"], "new")

    def test_health_failure_releases_reservation_and_allows_retry(self):
        self.ready()
        self.worker._health_check = Mock(side_effect=TimeoutError("health timeout"))
        result = self.worker.acquire_ready(self.profile)
        self.assertEqual(result["state"], "FAILED")
        self.assertTrue(result["retry_on_next_request"])
        self.assertEqual(self.worker._active_uses, 0)

    def test_response_cancels_promptly_after_supersession(self):
        self.worker._generation = 2
        with self.assertRaisesRegex(RuntimeError, "superseded"):
            self.worker._wait_for_response(1, timeout=10, generation=1, messages=queue.Queue())

    def test_parallel_start_creates_one_preparation_and_failed_start_can_retry(self):
        barrier = threading.Barrier(3)
        results = []
        def start():
            barrier.wait()
            results.append(self.worker.start_background(self.profile))
        real_thread_type = threading.Thread
        with patch.object(warm.threading, "Thread") as background:
            # Real callers, mocked daemon workers: the lifecycle lock must
            # publish PREPARING before another caller can create a generation.
            callers = [real_thread_type(target=start) for _ in range(2)]
            for caller in callers:
                caller.start()
            barrier.wait()
            for caller in callers:
                caller.join(2)
                self.assertFalse(caller.is_alive())
            first, second = results
            self.assertEqual(first["generation"], second["generation"])
            self.assertEqual(background.call_count, 2)  # idle + one prepare
            self.worker._status["state"] = "FAILED"
            retried = self.worker.start_background(self.profile)
            self.assertGreater(retried["generation"], first["generation"])
            self.assertEqual(background.call_count, 3)


class FramingTests(unittest.TestCase):
    def frame(self, message):
        raw = json.dumps(message, ensure_ascii=False).encode()
        return b"Content-Length: " + str(len(raw)).encode() + b"\r\n\r\n" + raw

    def test_unicode_and_partial_body_reads(self):
        raw = self.frame({"jsonrpc": "2.0", "id": 1, "result": "∀ n"})
        class Partial(io.BytesIO):
            def read(self, length=-1):
                return super().read(min(length, 2))
        self.assertEqual(warm._read_lsp_frame(Partial(raw))["result"], "∀ n")
        self.assertIsNone(warm._read_lsp_frame(io.BytesIO()))

    def test_bad_frames_fail_closed(self):
        frames = [b"Content-Length: 9\r\n\r\n{}", b"Content-Length: 2\r\nContent-Length: 2\r\n\r\n{}", b"Content-Length: -1\r\n\r\n", b"X" * (warm.MAX_LSP_HEADER_BYTES + 1), b"Content-Length: 9000000\r\n\r\n", self.frame([]), self.frame({"id": 1})]
        for frame in frames:
            with self.subTest(frame=frame[:55]), self.assertRaises((RuntimeError, ValueError)):
                warm._read_lsp_frame(io.BytesIO(frame))

    def test_frame_flood_terminates_channel_instead_of_blocking_reader(self):
        with tempfile.TemporaryDirectory() as temporary:
            worker = warm.LeanRuntimeWarmWorker(Path(temporary))
            process = Mock(stdout=io.BytesIO(self.frame({"jsonrpc": "2.0", "method": "notification"}) * (warm.MAX_LSP_MESSAGES + 1)), stderr=io.BytesIO())
            messages = queue.Queue(maxsize=warm.MAX_LSP_MESSAGES)
            worker._start_reader_threads(process, messages)
            for thread in worker._reader_threads:
                thread.join(1)
                self.assertFalse(thread.is_alive())
            self.assertEqual(messages.qsize(), 1)
            self.assertIsInstance(messages.get_nowait(), queue.Full)


if __name__ == "__main__":
    unittest.main()
