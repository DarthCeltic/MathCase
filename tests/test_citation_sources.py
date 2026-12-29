"""Offline source checks keep automated annotations separate from the review ledger."""

import json
import unittest

from scripts import check_citation_sources as notes


class CitationSourceTests(unittest.TestCase):
    def setUp(self):
        self.audit = json.loads(notes.BASE.read_bytes())
        self.data = json.loads(notes.NOTES.read_bytes())

    def test_coverage_and_unchanged_ledger(self):
        self.assertEqual(notes.check_notes(self.audit, self.data), {
            "base_reviewed": 11, "source_notes": 7, "sources_checked": 14,
            "basis": "automated-source-inspection", "human_review_added": False,
        })
        self.assertEqual(self.audit["review_counts"]["not_reviewed"], 7)
        self.assertEqual(notes.main(), 0)

    def test_source_and_scope_mutations(self):
        changes = [
            lambda d: d.update(basis="human"),
            lambda d: d["cases"][0].update(review_status="reviewed_supporting"),
            lambda d: d["cases"].pop(),
            lambda d: d["cases"].append(d["cases"][0]),
            lambda d: d["cases"][0].update(scope="all quadratics"),
            lambda d: d["cases"][0].update(limit=" "),
            lambda d: d["cases"][0]["sources"][0].update(approved=True),
            lambda d: d["cases"][1]["sources"].pop(),
            lambda d: d["cases"][1]["sources"][0].update(locator="different.md"),
            lambda d: d["cases"][2]["sources"][0].update(github_blob="0" * 40),
            lambda d: d["cases"][3]["sources"][0].update(sha256="0" * 64),
            lambda d: d["cases"][4]["sources"][0].update(support=""),
            lambda d: d["cases"][5]["sources"][0].update(sha256="0" * 64),
            lambda d: d["cases"][5]["sources"][1].update(lines=[0, 1]),
            lambda d: d["cases"][5]["sources"][2].update(anchor="by contradiction"),
            lambda d: d["cases"][6]["sources"][0].update(lines=[1, 1]),
        ]
        for index, change in enumerate(changes):
            data = json.loads(notes.NOTES.read_bytes())
            change(data)
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                notes.check_notes(self.audit, data)

    def test_mutable_and_escaping_urls_rejected_even_if_both_records_agree(self):
        for revision, path in [("main", "README.md"), ("a" * 40, "../other"),
                               ("b" * 40, "README.md?other")]:
            url = f"https://github.com/DarthCeltic/MathCase/blob/{revision}/{path}"
            item = {"locator": url, "kind": "url", "status": "located"}
            source = dict(self.data["cases"][2]["sources"][0], locator=url)
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "immutable|invalid path"):
                notes.check_source(item, source)


if __name__ == "__main__":
    unittest.main()
