import unittest

from scripts.verify_r0b import full_r0b_gate_passed


class R0bGateTests(unittest.TestCase):
    def test_gate_requires_every_independent_check(self) -> None:
        self.assertTrue(
            full_r0b_gate_passed(clean_snapshot_rebuild=True, axiom_audit=True)
        )
        for failed_check in ("clean_snapshot_rebuild", "axiom_audit"):
            checks = {
                "clean_snapshot_rebuild": True,
                "axiom_audit": True,
            }
            checks[failed_check] = False
            with self.subTest(failed_check=failed_check):
                self.assertFalse(full_r0b_gate_passed(**checks))


if __name__ == "__main__":
    unittest.main()
