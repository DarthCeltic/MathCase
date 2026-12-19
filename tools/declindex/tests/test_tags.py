"""Static tag pass tests (no Lean)."""
from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from declindex import loader, tags  # noqa: E402

HEADER = """/-!
# Title
Source: arXiv 1234.5678
Status: formalised
-/
"""
SRC = HEADER + """namespace Demo
/-- doc -/
@[category research open, AMS 11 5]
theorem one : True := trivial

@[simp, category test]
private lemma two : True := trivial

def three : Nat := 3
end Demo
"""


def tree(tmp):
    root = Path(tmp) / "src"
    (root / "Papers" / "Smith2020").mkdir(parents=True)
    (root / "Papers" / "Smith2020" / "Main.lean").write_text(SRC, encoding="utf-8")
    return root


class TagPass(unittest.TestCase):
    def run_pass(self, tmp, **kw):
        rows, stats = tags.collect(tree(tmp), "r", **kw)
        conn = loader.connect(Path(tmp) / "t.sqlite")
        self.addCleanup(conn.close)
        tags.write(conn, "r", rows)
        return conn, stats

    def get(self, conn, subject):
        return sorted(conn.execute("SELECT key, value, source FROM tags WHERE repo='r' AND subject=?", (subject,)).fetchall())

    def test_module_path_header_and_attribute_tags(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            conn, stats = self.run_pass(tmp, paper_id_regex=r"Papers/([A-Za-z]+\d{4})/")
            mod = "Papers.Smith2020.Main"
            got = self.get(conn, mod)
            self.assertIn(("paper_id", "Smith2020", "source-path"), got)
            self.assertIn(("path_component", "Smith2020", "source-path"), got)
            self.assertIn(("source", "arXiv 1234.5678", "source-header"), got)
            self.assertIn(("status", "formalised", "source-header"), got)
            self.assertEqual(self.get(conn, "Demo.one"),
                             [("AMS", "11 5", "source-attribute"), ("category", "research open", "source-attribute")])
            self.assertEqual(self.get(conn, "_private.%s.0.Demo.two" % mod),
                             [("attr", "simp", "source-attribute"), ("category", "test", "source-attribute")])
            self.assertEqual(self.get(conn, "Demo.three"), [])
            self.assertEqual((stats["declarations"], stats["declarations_with_attributes"]), (3, 2))

    def test_rerun_is_idempotent_and_no_regex_means_no_paper_id(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            conn, _ = self.run_pass(tmp)
            n = conn.execute("SELECT COUNT(*) FROM tags").fetchone()[0]
            rows, _ = tags.collect(Path(tmp) / "src", "r")
            tags.write(conn, "r", rows)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM tags").fetchone()[0], n)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM tags WHERE key='paper_id'").fetchone()[0], 0)

    def test_status_comes_from_the_index_tables_not_invented(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            rows, _ = tags.collect(tree(tmp), "r")
            conn = loader.connect(Path(tmp) / "t.sqlite")
            self.addCleanup(conn.close)
            conn.execute("INSERT INTO status_table VALUES ('r','Demo.one','open','status-file')")
            conn.execute("INSERT INTO nodes (repo, decl_id, display_name, module, fidelity, axioms_complete) VALUES "
                         "('r','Demo.one','one','Papers.Smith2020.Main','static',0)")
            tags.write(conn, "r", rows)
            self.assertIn(("status", "open", "table:status_table"), self.get(conn, "Demo.one"))

    def test_nested_brackets_and_commas_in_an_attribute(self):
        self.assertEqual(tags.attributes("@[simp, category research open, AMS 5 11] theorem x : True := trivial"),
                         [("attr", "simp"), ("category", "research open"), ("AMS", "5 11")])
        self.assertEqual(tags.attributes("@[reducible] @[category API] def f := 1"), [("attr", "reducible"), ("category", "API")])
        self.assertEqual(tags.attributes("theorem x : True := trivial"), [])


if __name__ == "__main__":
    unittest.main()
