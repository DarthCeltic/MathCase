from __future__ import annotations

import ctypes
import os
from pathlib import Path
import tempfile
import unittest

from scripts.path_identity import existing_path_is_within, same_existing_path


class ExistingPathIdentityTests(unittest.TestCase):
    def test_containment_accepts_descendants_and_rejects_siblings(self) -> None:
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            child = root / "child"
            child.mkdir()
            artifact = child / "receipt.json"
            artifact.write_text("{}", encoding="utf-8")
            sibling = Path(outside) / "receipt.json"
            sibling.write_text("{}", encoding="utf-8")

            self.assertTrue(existing_path_is_within(artifact, root))
            self.assertTrue(existing_path_is_within(root, root))
            self.assertFalse(existing_path_is_within(sibling, root))
            self.assertFalse(same_existing_path(artifact, sibling))

    @unittest.skipUnless(os.name == "nt", "Windows short-path alias check")
    def test_containment_accepts_a_short_path_alias_for_the_evidence_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            long_root = Path(directory).resolve(strict=True)
            child = long_root / "child"
            child.mkdir()
            artifact = child / "receipt.json"
            artifact.write_text("{}", encoding="utf-8")

            buffer = ctypes.create_unicode_buffer(32768)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            get_short_path_name = kernel32.GetShortPathNameW
            get_short_path_name.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint)
            get_short_path_name.restype = ctypes.c_uint
            length = get_short_path_name(str(long_root), buffer, len(buffer))
            if length == 0 or os.path.normcase(buffer.value) == os.path.normcase(str(long_root)):
                self.skipTest("this Windows volume does not expose a distinct short-path alias")

            short_root = Path(buffer.value)
            self.assertTrue(same_existing_path(short_root, long_root))
            self.assertTrue(existing_path_is_within(artifact, short_root))


if __name__ == "__main__":
    unittest.main()
