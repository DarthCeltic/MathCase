from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from local_owned_process import (
    OwnedCommandTimeout,
    _posix_group_has_members,
    _stop_owned_process_tree,
    run_owned_command,
)


class LocalOwnedProcessTests(unittest.TestCase):
    def test_timeout_terminates_parent_and_child_process_tree(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mathcase-owned-process-") as temporary:
            marker = Path(temporary) / "orphan-wrote-after-timeout.txt"
            child_code = (
                "import pathlib, time; time.sleep(1.2); "
                f"pathlib.Path({str(marker)!r}).write_text('orphan', encoding='utf-8')"
            )
            parent_code = (
                "import subprocess, sys, time; "
                f"subprocess.Popen([sys.executable, '-c', {child_code!r}]); "
                "time.sleep(10)"
            )
            with self.assertRaises(OwnedCommandTimeout) as caught:
                run_owned_command(
                    [sys.executable, "-c", parent_code],
                    cwd=temporary,
                    env=os.environ.copy(),
                    timeout=0.35,
                )
            evidence = caught.exception.termination
            self.assertTrue(evidence["timeout_fired"])
            self.assertTrue(evidence["cleanup_attempted"])
            self.assertTrue(evidence["cleanup_succeeded"], evidence)
            self.assertEqual(evidence["remaining_owned_processes"], 0)
            time.sleep(1.35)
            self.assertFalse(marker.exists(), "a child process survived the owned timeout")

    def test_completed_command_returns_termination_evidence(self) -> None:
        result = run_owned_command(
            [sys.executable, "-c", "print('ready')"],
            cwd=str(Path(__file__).resolve().parents[1]),
            env=os.environ.copy(),
            timeout=5,
        )
        self.assertEqual(result.completed.returncode, 0)
        self.assertIn(b"ready", result.completed.stdout)
        self.assertTrue(result.termination["cleanup_succeeded"], result.termination)
        self.assertFalse(result.termination["timeout_fired"])


    @unittest.skipUnless(os.name == "posix" and hasattr(os, "waitid"), "needs POSIX process groups")
    def test_exited_but_unreaped_group_leader_is_not_counted_as_a_live_member(self) -> None:
        process = subprocess.Popen(
            [sys.executable, "-c", "pass"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            # Wait until the leader has exited without reaping it, so it is a zombie.
            os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOWAIT)
            try:
                os.killpg(process.pid, 0)
            except ProcessLookupError:
                self.skipTest("this platform does not report a zombie leader as a group member")
            self.assertFalse(_posix_group_has_members(process))
            self.assertIsNotNone(process.returncode, "the leader must be reaped by the check")
        finally:
            process.wait()

    @unittest.skipUnless(os.name == "posix" and hasattr(os, "waitid"), "needs POSIX process groups")
    def test_cleanup_of_a_tree_whose_leader_already_exited_reports_nothing_remaining(self) -> None:
        process = subprocess.Popen(
            [sys.executable, "-c", "pass"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOWAIT)
            evidence = _stop_owned_process_tree(process, None, "test", timeout_fired=False)
        finally:
            process.wait()
        self.assertTrue(evidence["cleanup_succeeded"], evidence)
        self.assertEqual(evidence["remaining_owned_processes"], 0)


if __name__ == "__main__":
    unittest.main()
