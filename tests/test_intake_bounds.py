"""Bounds reported by an outside registry: traced to the source, never labelled checked."""

from __future__ import annotations

import copy
import decimal
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from mathcase.connect import catalog, records, registry


ROOT = Path(__file__).resolve().parents[1]
NAME = "intake-leaps-in-bounds-v1"
PACKAGE = ROOT / "reproduction" / NAME
# Taken from the registry at 22e9f80d262db710717d876bfe548e08340c7a94: the 54 files
# literature/bounds/*.csv, as "path sha256" lines in name order.
SOURCE_FILES = "6fed6e8c7614d3b005d938d8dcf146b588f9b5f3080e13bc9bf93e68cd7ddc80"
# Certificate rows and citations cannot be rebuilt from a file, so their content is pinned.
ROWS = "6a650f25d6c0cb0f88074abdd96b335f70f2af519a092a7d54b2c7bcef90067f"
REFERENCES = "26df19eec10f2da88be60a3e9c14588ab1f39a0988ab9684a31e57df5bcc6947"
CONSTANTS = "435c0ba4855bb33dc797be4eb59706f4f755d017db6703d611cae4f7e17c1626"
CERTIFICATES = "192b6052bb6a7962f8dc40a02e8567f2b4a898ae31704877b6dcddb6423aa4ac"


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def trace_errors(data: dict) -> list[str]:
    """Every way the records fail to be the pinned source's lines and citations."""
    errors = []
    lines: dict[str, list] = {}
    for row in data["records"]:
        statement, locator = row["statement"], row["locator"]
        source = statement["source"]
        if source and not statement.get("date_from") and statement["date"] != data["references"][source]["date"]:
            errors.append(f"row {row['n']}: the date is not its source's date")
        if locator.startswith("certificates/"):
            if source != "certificate:" + locator.rsplit("/", 1)[1].removesuffix(".yml"):
                errors.append(f"row {row['n']}: not its certificate")
            continue
        path, number = locator.split(" line ")
        lower = statement["value"] if statement["side"] == "lower" else ""
        upper = statement["value"] if statement["side"] == "upper" else ""
        lines.setdefault(path, []).append(
            (int(number), ",".join((statement["constant"], lower, upper, source, statement["via"]))))
    if sorted(lines) != [item["path"] for item in data["files"]]:
        errors.append("the files are not the pinned files")
        return errors
    for item in data["files"]:
        found = lines[item["path"]]
        if [number for number, _ in found] != list(range(2, len(found) + 2)):
            errors.append(f"{item['path']}: a line is missing or repeated")
        text = "constant,lower_bound,upper_bound,source,via\n" + "".join(line + "\n" for _, line in found)
        if hashlib.sha256(text.encode()).hexdigest() != item["sha256"]:
            errors.append(f"{item['path']}: the rebuilt file differs from the pinned one")
    if hashlib.sha256("".join(f"{i['path']} {i['sha256']}\n" for i in data["files"]).encode()).hexdigest() != SOURCE_FILES:
        errors.append("the file hashes are not the pinned ones")
    if digest([[r["n"], r["locator"], r["statement"]] for r in data["records"]]) != ROWS:
        errors.append("the rows differ from the pinned rows")
    if digest(data["references"]) != REFERENCES:
        errors.append("the citations differ from the pinned citations")
    if digest(data["constants"]) != CONSTANTS:
        errors.append("the constants differ from the pinned constants")
    return errors


def bound(n: int, side: str, value: str, date: str = "2000", source: str | None = None, constant: str = "c-1") -> dict:
    return {"n": n, "locator": f"fixture {n}", "statement": {
        "type": "bound", "constant": constant, "side": side, "value": value,
        "source": f"s{n}" if source is None else source, "via": "", "date": date,
        "date_basis": "publication date of the source as recorded by the registry",
        "registry_evidence": "original source"}}


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        patcher = patch.object(records, "PACKAGES_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(records.clear_cache)
        records.clear_cache()
        self.directory = self.root / NAME
        self.directory.mkdir()

    def write(self, *rows, constants=("c-1",)):
        real = json.loads((PACKAGE / "records.json").read_text(encoding="utf-8"))
        data = {"schema": records.SCHEMA, "source": real["source"], "records": list(rows),
                "constants": {key: {"name": f"Constant {key}", "family": "fixture",
                                    "subject_class": "MSC 00 fixture", "definition": "A fixture."}
                              for key in constants},
                "references": {row["statement"]["source"]: {"citation": "A source, arXiv:2001.01234.",
                                                            "date": row["statement"]["date"]}
                               for row in rows if row["statement"]["source"]}}
        self.put(json.dumps(data))

    def put(self, text: str):
        (self.directory / "records.json").write_bytes(text.encode("utf-8"))
        (self.directory / "mathcase-package.json").write_text(json.dumps({"inputs": [
            {"path": "records.json", "sha256": hashlib.sha256(text.encode()).hexdigest()}]}), encoding="utf-8")
        records.clear_cache()

    def series(self, constant="c-1"):
        return records.get_evidence(f"intake:leaps-in-bounds:{constant}")["data"]


class TraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((PACKAGE / "records.json").read_text(encoding="utf-8"))

    def test_the_whole_file_passes_the_schema(self):
        schema = json.loads(records.SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(records.schema_errors(self.data, schema), [])

    def test_every_row_traces_to_the_pinned_source(self):
        self.assertEqual(trace_errors(self.data), [])
        self.assertEqual(len(self.data["files"]), 54)
        self.assertEqual([row["n"] for row in self.data["records"]], list(range(1, len(self.data["records"]) + 1)))

    def test_a_changed_character_in_value_side_date_or_source_is_caught(self):
        certificate = next(i for i, r in enumerate(self.data["records"]) if r["locator"].startswith("certificates/"))
        for index in (0, 5000, len([r for r in self.data["records"] if " line " in r["locator"]]) - 1, certificate):
            statement = self.data["records"][index]["statement"]
            changes = {"value": statement["value"] + "1",
                       "side": "upper" if statement["side"] == "lower" else "lower",
                       "date": "1" + statement["date"][1:] if statement["date"][:1] == "2" else "2" + statement["date"][1:],
                       "source": statement["source"] + "x"}
            for field, value in changes.items():
                with self.subTest(row=index + 1, field=field):
                    tampered = copy.copy(self.data)
                    tampered["records"] = list(self.data["records"])
                    tampered["records"][index] = copy.deepcopy(self.data["records"][index])
                    tampered["records"][index]["statement"][field] = value
                    if field == "source":
                        tampered["references"] = {**self.data["references"], value: {"citation": "x", "date": statement["date"]}}
                    self.assertNotEqual(trace_errors(tampered), [])

    def test_the_counts_are_what_the_rows_give(self):
        self.assertEqual(records.bound_counts(self.data["records"], self.data["constants"]), self.data["counts"])

    @unittest.skipUnless(os.environ.get("LEAPS_IN_BOUNDS_CHECKOUT"), "set LEAPS_IN_BOUNDS_CHECKOUT to the pinned checkout")
    def test_the_package_rebuilds_byte_for_byte_from_the_pinned_checkout(self):
        done = subprocess.run([sys.executable, "-I", "-B", str(PACKAGE / "extract_records.py"),
                               os.environ["LEAPS_IN_BOUNDS_CHECKOUT"], "--check"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


class ChangedFileTests(Fixture):
    def test_a_package_whose_file_changed_is_not_read_and_says_so(self):
        for name in ("records.json", "mathcase-package.json"):
            shutil.copy(PACKAGE / name, self.directory / name)
        records.clear_cache()
        self.assertEqual(records.state()["packages_rejected"], {})
        text = (self.directory / "records.json").read_bytes()
        at = text.index(b'"value":"') + len(b'"value":"')
        (self.directory / "records.json").write_bytes(text[:at] + b"7" + text[at + 1:])
        records.clear_cache()
        self.assertEqual(records.packages(), {})
        self.assertIn("does not match", records.state()["packages_rejected"][NAME])


class SeriesTests(Fixture):
    def test_the_series_is_in_date_order_and_nothing_is_dropped_or_repaired(self):
        self.write(bound(1, "lower", "7", "2005"), bound(2, "lower", "5", "1990"), bound(3, "lower", "6", "2010"),
                   bound(4, "lower", "4", "", source=""), bound(5, "upper", "9", "1980"),
                   bound(6, "upper", "6", "2020-01-02"))
        data = self.series()
        lower = data["series"]["lower"]
        self.assertEqual([(row["row"], row["value"]) for row in lower], [(2, "5"), (1, "7"), (3, "6")])
        self.assertEqual(lower[2]["series_note"], ["weaker_than_earlier"])
        self.assertEqual(lower[1]["series_note"], ["crosses_other_side"])
        self.assertEqual([(row["row"], row["series_note"]) for row in data["undated"]], [(4, ["no_date", "no_source"])])
        self.assertEqual(data["best_recorded"]["lower"]["value"], "7")
        self.assertEqual(data["best_recorded"]["upper"]["value"], "6")
        self.assertEqual(data["tier"], "as recorded")

    def test_a_year_is_not_before_a_day_in_that_year(self):
        self.write(bound(1, "lower", "7", "2024"), bound(2, "lower", "5", "2024-05-01"))
        self.assertFalse(any("series_note" in row for row in self.series()["series"]["lower"]))

    def test_a_value_that_is_not_compared_is_placed_by_date_and_marked(self):
        self.write(bound(1, "lower", "47", "1990"), bound(2, "lower", r"10\uparrow\uparrow 15", "2022"))
        best = self.series()["best_recorded"]["lower"]
        self.assertEqual((best["value"], best["series_note"]), (r"10\uparrow\uparrow 15", ["value_not_compared"]))
        self.assertIn("latest date", best["chosen_by"])

    def test_values_are_compared_as_written(self):
        number = records.number_of
        self.assertEqual(number(r"\frac{7}{2}"), Fraction(7, 2))
        self.assertEqual(number(r"5 \cdot 12^{6}"), 5 * 12 ** 6)
        self.assertEqual(number("9" * 40), int("9" * 40))
        for text in (r"\frac{7+\sqrt{7}}{2}", r"{\approx}9.6348", r"9+\frac{9}{\sin(\frac{\pi}{9})}", r"\lt 0.5"):
            self.assertIsNotNone(number(text), text)
        for text in (r"10\uparrow\uparrow 15", r"10^{10^{10^{10}}}", "__import__('os')"):
            self.assertIsNone(number(text), text)


class WordingTests(Fixture):
    def test_the_wording_is_recorded_never_known_and_never_checked(self):
        self.assertEqual(records.registry_label("verified certificate"),
                         "recorded by the registry as verified certificate; not checked by MathCase")
        self.assertIn("an unnamed class", records.registry_label("checked here"))
        self.assertEqual(records.best_wording("lower", "43"), "best recorded lower bound 43")
        self.write(bound(1, "lower", "3"))
        said = json.dumps([self.series(), records.get_evidence("intake:leaps-in-bounds:1")["data"]])
        for phrase in ("best known", "checked here", "proved"):
            self.assertNotIn(phrase, said.casefold())
        self.assertIn(records.DATE_NOTE, self.series()["tier_statement"])
        row = records.get_evidence("intake:leaps-in-bounds:1")["data"]
        self.assertEqual((row["tier"], row["reference"]["arxiv"]), ("as recorded", "2001.01234"))
        self.assertIn("not checked by MathCase", row["tier_statement"])


class ServedTests(unittest.TestCase):
    def setUp(self):
        records.clear_cache()
        self.addCleanup(records.clear_cache)

    def test_a_constant_is_found_and_answered(self):
        found = catalog.find_case("kissing number 11")["data"]["intake_records"]
        self.assertEqual(found[0]["case_id"], "intake:leaps-in-bounds:kissing-number-11")
        self.assertEqual(found[0]["tier"], "as recorded")
        self.assertIn("best recorded lower bound", found[0]["title"])
        data = catalog.get_evidence(found[0]["case_id"])["data"]
        for side in ("lower", "upper"):
            self.assertTrue(data["best_recorded"][side]["citation"]["citation"])
            dates = [row["date"] for row in data["series"][side]]
            self.assertEqual(dates, sorted(dates))
        self.assertEqual(catalog.intake_state()["packages_loaded"][NAME], 12160)

    def test_every_constant_answers_inside_the_reply_budget(self):
        package = records.packages()["leaps-in-bounds"]
        self.assertEqual(len(package["series"]), 2875)
        for key in package["series"]:
            view = records.view_of(package, key)[0]
            result = records.get_evidence(f"intake:leaps-in-bounds:{key}")
            self.assertLessEqual(records._wire_size(result), records.MAX_WIRE_BYTES, key)
            data = result["data"]
            shown = sum(map(len, data["series"].values())) + len(data["undated"]) + data["omitted_earlier_rows"]
            self.assertEqual(shown, sum(len(view[s]["dated"]) + len(view[s]["undated"]) for s in ("lower", "upper")), key)

def certificate_table() -> list[list[str]]:
    """Every verified or attested certificate at the pinned revision, without its submitter."""
    return json.loads((PACKAGE / "certificates.json").read_text(encoding="utf-8"))["certificates"]


def compare(left: str, right: str) -> int | None:
    """-1, 0 or 1 for two written values compared exactly, or None when one is not compared."""
    if left == right:
        return 0
    a, b = records.number_of(left), records.number_of(right)
    if a is None or b is None:
        return None
    if isinstance(a, Fraction) and isinstance(b, Fraction):
        return (a > b) - (a < b)
    with decimal.localcontext() as context:
        context.prec = 60
        a, b = (v if isinstance(v, decimal.Decimal) else decimal.Decimal(v.numerator) / v.denominator for v in (a, b))
        if abs(a - b) <= max(abs(a), abs(b)) * decimal.Decimal("1e-45"):
            return 0
        return 1 if a > b else -1


def reaches(side: str, left: str, right: str) -> bool:
    """Whether left is exactly right or a strictly stronger bound on that side."""
    found = compare(left, right)
    return found is not None and (found == 0 or found == (1 if side == "lower" else -1))


def certainly_before(left: str, right: str) -> bool:
    length = min(len(left), len(right))
    return bool(left) and (not right or left[:length] < right[:length])


def seven_figures(value: str, certificate: bool = False):
    """The registry's reading of a value: integers exactly, other values to seven figures."""
    if value.isdigit():
        return int(value)
    if not certificate and (value.count("^") > 2 or "uparrow" in value):
        return None
    number = records.number_of(value)
    if number is None:
        return None
    bare = re.sub(r"^(?:\{?\\(?:ge|gt|le|lt|approx)\}?)+", "", value)
    if not certificate and "." not in bare and re.fullmatch(r"[\d\s{}^]*(\\cdot[\d\s{}^]*)*", bare):
        return int(number)
    try:
        near = float(number)
    except OverflowError:
        return None
    if certificate and near.is_integer():
        return int(near)
    return float(f"{near:.7g}")


def stronger(side: str, left, right) -> bool:
    return left is not None and right is not None and (left > right if side == "lower" else left < right)


def at_least(side: str, left, right) -> bool:
    return left is not None and right is not None and (left >= right if side == "lower" else left <= right)


# The 13 current bounds the registry dates earlier, through the certificate, than their source.
EARLIER_BY_CERTIFICATE = (
    "schur-7", "schur-8", "schur-9", "schur-10", "schur-14", "weak-schur-8", "weak-schur-9", "weak-schur-11",
    "multicolor-ramsey-triangle-7", "multicolor-ramsey-triangle-8", "multicolor-ramsey-triangle-9",
    "ramsey-4-11", "ramsey-10-12",
)
NOTICE = (
    "Leaps in Bounds registry", "https://github.com/daniel-munro/leaps-in-bounds",
    "22e9f80d262db710717d876bfe548e08340c7a94", "read 2026-12-23",
    "Copyright (c) 2025 Daniel Munro, MIT License", "not checked by MathCase",
)


class FidelityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        records.clear_cache()
        cls.addClassCleanup(records.clear_cache)
        cls.data = json.loads((PACKAGE / "records.json").read_text(encoding="utf-8"))
        cls.package = records.packages()["leaps-in-bounds"]
        cls.certificates = certificate_table()
        cls.by_side: dict = {}
        for path, constant, side, value, status, date in cls.certificates:
            cls.by_side.setdefault((constant, side), []).append((path, value, status, date))

    def reply(self, key) -> dict:
        return records.get_evidence(f"intake:leaps-in-bounds:{key}")["data"]

    def rows(self):
        return [(row, row["statement"]) for row in self.data["records"]]

    def test_a_series_says_which_dates_order_it(self):
        said = self.reply("schur-7")
        self.assertIn("in the order of the date the registry records for each value, which for some values is the "
                      "date of the certificate that first recorded it.", said["scope"])
        self.assertTrue(any(row.get("date_from", "").startswith("certificates/")
                            for part in said.values() if isinstance(part, dict)
                            for rows in part.values() if isinstance(rows, list)
                            for row in rows if isinstance(row, dict)))

    @unittest.skipUnless(os.environ.get("LEAPS_IN_BOUNDS_CHECKOUT"), "set LEAPS_IN_BOUNDS_CHECKOUT to the pinned checkout")
    def test_a_constant_the_published_tables_omit_is_said_to_be(self):
        """The registry builds its tables from each family's parameter values and leaves every other record out."""
        import itertools

        import yaml

        families = yaml.safe_load((Path(os.environ["LEAPS_IN_BOUNDS_CHECKOUT"]) / "constants" / "families.yml")
                                  .read_text(encoding="utf-8"))
        published = set()
        for name, family in families.items():
            if not family.get("parameters"):
                published.add(name)
                continue
            for values in family["parameter_values"]:
                spans = [range(v[0], v[1] + 1) if isinstance(v, list) else [v] for v in values]
                published.update(family["id_template"].format(**dict(zip(family["parameters"], chosen)))
                                 for chosen in itertools.product(*spans))
        omitted = {row["n"] for row, s in self.rows() if s["constant"] not in published}
        noted = {row["n"] for row, s in self.rows() if "outside_registry_range"
                 in records.view_of(self.package, s["constant"])[1][row["n"]]}
        self.assertEqual(noted, omitted)
        labelled = sum(s["registry_evidence"].endswith("certificate") for row, s in self.rows() if row["n"] in omitted)
        self.assertEqual((len(omitted), labelled), (693, 353))
        sentence = ("The label comes from the registry's repository at the pinned revision; the registry's published "
                    "tables do not list this constant.")
        listed = [row["n"] for row, s in self.rows() if s["constant"] in published]
        for n in [*sorted(omitted)[:20], *sorted(omitted)[-20:]]:
            self.assertIn(sentence, self.reply(n)["tier_statement"], n)
        for n in [*listed[:20], *listed[-20:]]:
            self.assertNotIn(sentence, self.reply(n)["tier_statement"], n)
        readme = (ROOT / "reproduction" / "intake-leaps-in-bounds-v1" / "README.md").read_text(encoding="utf-8")
        self.assertIn("693 rows, 353 of them labelled with a certificate", readme)

    def test_an_undated_row_names_no_source_of_a_date(self):
        undated = [row["n"] for row, s in self.rows() if not s["date"]]
        dated = [row for row, s in self.rows() if s["date"]]
        for n in [*undated[:30], *undated[-30:]]:
            self.assertNotIn("date_from", self.reply(n), n)
        for row in [*dated[:10], *dated[-10:]]:
            self.assertEqual(self.reply(row["n"])["date_from"],
                             row["statement"].get("date_from") or row["locator"], row["n"])

    def test_every_id_a_reply_offers_resolves(self):
        """Find the constant, get its series, get a row, by the tools a reader has."""
        bad: list = []

        def resolve(case_id):
            try:
                return catalog.get_evidence(case_id)["data"]
            except catalog.projection.ConnectRefusal:
                bad.append(case_id)
                return None

        prefix = "intake:leaps-in-bounds:"
        constants: dict = {}
        for row, s in self.rows():
            said = resolve(f"{prefix}{row['n']}")
            self.assertEqual((said["case_id"], said["constant_case_id"]),
                             (f"{prefix}{row['n']}", prefix + s["constant"]))
            constants.setdefault(said["constant_case_id"], set()).add(row["n"])
        for case_id, rows in constants.items():
            series = resolve(case_id)
            if series is None:
                continue
            found = catalog.find_case(case_id)["data"]["intake_records"]
            self.assertEqual([entry["case_id"] for entry in found], [case_id])
            listed = {entry["row"] for part in (series["series"]["lower"], series["series"]["upper"], series["undated"])
                      for entry in part}
            listed |= {series["best_recorded"][side]["row"] for side in ("lower", "upper")
                       if "row" in series["best_recorded"][side]}
            self.assertLessEqual(listed, rows, case_id)
            omitted = case_id[len(prefix):] not in self.data["constants"]
            self.assertEqual("published tables do not list this constant" in series["tier_statement"], omitted, case_id)
        self.assertEqual((len(bad), sorted(set(bad))[:3]), (0, []))

    def test_each_summary_count_is_derived_from_the_rows(self):
        rows = self.data["records"]
        constants = {row["statement"]["constant"] for row in rows}
        published = constants & set(self.data["constants"])
        dates: dict = {}
        labels: dict = {}
        for row in rows:
            s = row["statement"]
            labels[s["registry_evidence"]] = labels.get(s["registry_evidence"], 0) + 1
            for side in ("lower", "upper") if s["side"] == "exact" else (s["side"],):
                dates.setdefault((s["constant"], side), set()).update([s["date"]] if s["date"] else [])
        counts = dict(self.data["counts"])
        notes = counts.pop("series_notes")
        by_label = {name: found for name, found in counts.pop("rows_by_registry_evidence").items() if found}
        literature = sum(" line " in row["locator"] for row in rows)
        self.assertEqual(by_label, labels)
        self.assertEqual(counts, {
            "rows": len(rows), "literature_rows": literature, "certificate_only_rows": len(rows) - literature,
            "constants_with_rows": len(constants), "constants_in_registry_published_tables": len(published),
            "constants_outside_published_tables": len(constants - published),
            "series_with_two_or_more_dates": sum(len(found) > 1 for found in dates.values())})
        self.assertEqual((len(constants), len(published), len(constants - published)), (2875, 2535, 340))
        marked: dict = {}
        for key in constants:
            for found in records.view_of(records.packages()["leaps-in-bounds"], key)[1].values():
                for note in found:
                    marked[note] = marked.get(note, 0) + 1
        self.assertEqual({name: found for name, found in notes.items() if found}, marked)

    def test_a_find_reply_says_the_published_tables_omit_the_constant(self):
        sentence = ("The registry's published tables do not list this constant; these rows are read from its "
                    "repository at the pinned revision.")
        for question, said in (("intake:leaps-in-bounds:admissible-tuple-2", True), ("intake:leaps-in-bounds:1", True),
                               ("intake:leaps-in-bounds:schur-7", False)):
            entry, = catalog.find_case(question)["data"]["intake_records"]
            self.assertEqual(entry.get("note") == sentence, said, question)

    def test_a_series_says_whose_reading_the_best_is(self):
        for key in ("schur-7", "admissible-tuple-2"):
            self.assertIn("The best recorded bounds are MathCase's reading of the carried rows, not the registry's "
                          "table.", records.get_evidence(f"intake:leaps-in-bounds:{key}")["data"]["scope"])

    def test_the_certificate_table_is_the_pinned_one(self):
        self.assertEqual(digest(self.certificates), CERTIFICATES)

    def test_no_record_or_reply_says_who_submitted_a_certificate(self):
        self.assertNotIn("submitted by", json.dumps(self.data).casefold())
        row = next(r for r, _ in self.rows() if r["locator"].startswith("certificates/"))
        said = records.get_evidence(f"intake:leaps-in-bounds:{row['n']}")
        self.assertNotIn("submitted by", json.dumps(said).casefold())
        self.assertIn(row["locator"], json.dumps(said))

    @unittest.skipUnless(os.environ.get("LEAPS_IN_BOUNDS_CHECKOUT"), "set LEAPS_IN_BOUNDS_CHECKOUT to the pinned checkout")
    def test_no_name_from_the_submitter_fields_is_carried(self):
        import yaml  # only with a checkout, which needs PyYAML for the rebuild anyway
        names = set()
        for path in (Path(os.environ["LEAPS_IN_BOUNDS_CHECKOUT"]) / "certificates").glob("*/*.yml"):
            entry = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)["submitted_by"]
            names.update([entry] if isinstance(entry, str) else entry.values())
        self.assertGreater(len(names), 50)
        # A published source keeps its own author line, and the licence names its holder.
        held = copy.deepcopy(self.data)
        held["references"] = {k: v for k, v in held["references"].items() if k.startswith("certificate:")}
        for row in held["records"]:
            if not row["statement"]["source"].startswith("certificate:"):
                row["statement"]["source"] = ""
        held["source"].pop("attribution")
        text = json.dumps(held, ensure_ascii=False).replace("github.com/daniel-munro/leaps-in-bounds", "")
        found = [name for name in names if re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text, re.IGNORECASE)]
        self.assertEqual(len(found), 0, f"{len(found)} submitter names are carried")

    def test_no_carried_row_beats_the_best_recorded_one(self):
        beaten = []
        for key in self.package["series"]:
            view = records.view_of(self.package, key)[0]
            for side in ("lower", "upper"):
                best = view[side]["best"]
                if best is None:
                    continue
                top = best["statement"]["value"]
                for row in [*view[side]["dated"], *view[side]["undated"]]:
                    if compare(row["statement"]["value"], top) == (1 if side == "lower" else -1):
                        beaten.append((key, side, best["n"], row["n"]))
                        break
        self.assertEqual(beaten, [])
        self.assertEqual(self.reply("sphere-packing-6")["best_recorded"]["upper"]["value"], "0.4003404371814636")

    def registry_labels(self):
        """Each row's class by the registry's own convention, worked out here from its rules."""
        for row, s in self.rows():
            mine = seven_figures(s["value"])
            found = {status for _, value, status, _ in self.by_side.get((s["constant"], s["side"]), [])
                     if at_least(s["side"], seven_figures(value, certificate=True), mine)}
            yield row, s, ("verified certificate" if "verified" in found else "attested certificate" if found
                           else "original source" if s["source"] else "survey or database only" if s["via"]
                           else "no source recorded")

    def test_every_row_carries_the_registrys_own_label(self):
        wrong = [(row["n"], s["constant"], s["registry_evidence"], label)
                 for row, s, label in self.registry_labels() if s["registry_evidence"] != label]
        self.assertEqual((len(wrong), wrong[:5]), (0, []))

    def test_a_certificate_that_matches_only_to_seven_figures_is_said_to(self):
        expected = set()
        for row, s, label in self.registry_labels():
            status = label.split()[0]
            if label.endswith("certificate") and not any(
                    reaches(s["side"], value, s["value"])
                    for _, value, found, _ in self.by_side[(s["constant"], s["side"])] if found == status):
                expected.add(row["n"])
        self.assertEqual({row["n"] for row, s in self.rows() if s.get("certificate_match") == "seven_figures_only"},
                         expected)
        self.assertEqual(len(expected), 139)
        row = next(r for r, s in self.rows() if r["locator"] == "literature/bounds/disk-covering.csv line 39")
        said = self.reply(row["n"])
        self.assertIn("certificate_matches_to_seven_figures_only", said["series_note"])
        self.assertIn("records it as verified certificate", said["tier_statement"])
        self.assertIn("to seven figures, not exactly", said["tier_statement"])

    def test_a_row_is_dated_only_by_a_date_the_registry_records(self):
        """A source's date, or a certificate's where the registry counts that certificate as the discovery."""
        lines: dict = {}
        for row, s in self.rows():
            if " line " in row["locator"]:
                own = self.data["references"][s["source"]]["date"] if s["source"] else ""
                lines.setdefault((s["constant"], s["side"]), []).append((own, s["value"]))
        wrong = []
        for row, s in self.rows():
            if " line " not in row["locator"]:
                continue
            key = (s["constant"], s["side"])
            own = self.data["references"][s["source"]]["date"] if s["source"] else ""
            expected, origin = own, ""
            for path, value, _, date in sorted(self.by_side.get(key, []), key=lambda c: (c[3], c[0])):
                if not own or compare(value, s["value"]) != 0 or not certainly_before(date, expected):
                    continue
                # The registry counts it when it is stronger than every record before it.
                mine = seven_figures(value, certificate=True)
                before = [other for when, other in lines[key] if not when or not certainly_before(date, when)]
                before += [c[1] for c in self.by_side[key] if certainly_before(c[3], date)]
                if all(stronger(key[1], mine, seven_figures(other)) for other in before):
                    expected, origin = date, path
            if (s["date"], s.get("date_from", "")) != (expected, origin):
                wrong.append((row["n"], s["constant"], s["date"], expected, origin))
        self.assertEqual((len(wrong), wrong[:5]), (0, []))

    def test_a_certificate_date_is_shown_beside_and_never_orders_an_undated_row(self):
        recorded = 0
        for row, s in self.rows():
            dates = sorted(date for _, value, _, date in self.by_side.get((s["constant"], s["side"]), [])
                           if compare(value, s["value"]) == 0)
            self.assertEqual(s.get("certificate_recorded", ""), dates[0] if dates else "", row["n"])
            if " line " in row["locator"] and not s["source"]:
                self.assertEqual(s["date"], "", row["n"])
            recorded += bool(dates) and not s["date"]
        self.assertEqual(recorded, 503)
        counts = self.data["counts"]["series_notes"]
        self.assertEqual((counts["no_date"], counts["weaker_than_earlier"]), (637, 1))
        row = next(r for r, s in self.rows() if not s["date"] and s.get("certificate_recorded"))
        said = self.reply(row["n"])
        self.assertIn(f"certificate recorded {row['statement']['certificate_recorded']}", said["tier_statement"])
        self.assertIn("no_date", said["series_note"])

    def test_the_thirteen_current_bounds_are_dated_by_their_certificates(self):
        for key in EARLIER_BY_CERTIFICATE:
            with self.subTest(key):
                best = self.reply(key)["best_recorded"]["lower"]
                dates = [date for _, value, _, date in self.by_side[(key, "lower")] if value == best["value"]]
                self.assertEqual(best["date"], min(dates))
                self.assertIn("certificates/", best["date_from"])
        self.assertEqual(self.reply("weak-schur-8")["best_recorded"]["lower"]["date"], "2026-11-24")

    def test_every_reply_that_shows_bounds_names_the_registry(self):
        replies = {"series": records.get_evidence("intake:leaps-in-bounds:ramsey-5-5"),
                   "row": records.get_evidence("intake:leaps-in-bounds:1"),
                   "find": catalog.find_case("ramsey 5 5")}
        for kind, reply in replies.items():
            notice = reply["data"].get("registry_notice", "")
            for phrase in NOTICE:
                with self.subTest(reply=kind, phrase=phrase):
                    self.assertIn(phrase, notice)

    def test_the_source_block_and_every_reply_give_the_date_read(self):
        self.assertEqual(self.data["source"].get("read_on"), "2026-12-23")
        for case in ("ramsey-5-5", "1"):
            self.assertIn("read 2026-12-23", self.reply(case).get("registry_notice", ""))

    def test_each_found_bound_row_names_the_registry_and_revision(self):
        for question in ("kissing number 11", "ramsey 5 5", "intake:leaps-in-bounds:1"):
            rows = [row for row in catalog.find_case(question)["data"]["intake_records"]
                    if row["case_id"].startswith("intake:leaps-in-bounds:")]
            self.assertTrue(rows, question)
            for row in rows:
                self.assertEqual(row.get("source"), "Leaps in Bounds registry at revision "
                                 "22e9f80d262db710717d876bfe548e08340c7a94", question)

    def test_a_series_says_what_was_not_carried_and_the_true_total(self):
        carried = {row["locator"] for row, _ in self.rows()}
        left: dict = {}
        for path, constant, *_ in self.certificates:
            if path not in carried:
                left[constant] = left.get(constant, 0) + 1
        reasons: set = set()
        for key in self.package["series"]:
            data = self.reply(key)
            view = records.view_of(self.package, key)[0]
            total = len({row["n"] for side in ("lower", "upper") for part in ("dated", "undated") for row in view[side][part]})
            self.assertEqual((data.get("rows_carried"), data.get("certificates_not_carried", {}).get("total", 0)),
                             (total, left.get(key, 0)), key)
            if key in left:
                why = data["certificates_not_carried"]["why"]
                self.assertEqual(sum(why.values()), left[key], key)
                reasons |= set(why)
        self.assertEqual(reasons, {"duplicate", "non-improving", "out of range"})
        outside = next((path, c) for path, c, *_ in self.certificates if c not in self.data["constants"]
                       and any(s["constant"] == c for _, s in self.rows()))
        row = next(r for r, s in self.rows() if s["constant"] == outside[1])
        self.assertIn("out of range", self.reply(row["n"]).get("certificates_not_carried", {}).get("why", {}))

    def test_the_registry_entry_claims_no_receipt(self):
        entry = next(e for e in registry.load()["entries"] if e["id"] == NAME)
        self.assertEqual(entry["check_class"], "recorded_not_checked")
        self.assertNotIn(f"reproduction/{NAME}/checks.json", entry["pointers"]["evidence"])
        self.assertEqual(json.loads((PACKAGE / "checks.json").read_text(encoding="utf-8"))["checks"], {})


if __name__ == "__main__":
    unittest.main()
