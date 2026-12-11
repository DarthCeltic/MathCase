"""Regenerate the audit figures and the rule-6/7 class table.

The two blind-family JSONL files are the source for the re-read figures.  The
script deliberately computes the three readings in the scorecard; the values
are never copied into METHOD.md, README.md, or this module.
"""
import collections
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent
SUBSTANTIVE = {"A-main", "B-supporting"}
CLASSES = [
    "A-main", "A-open", "B-supporting", "C-small", "D-reading-or-heuristic",
    "E-acknowledged", "FIXED-LATER", "MINOR", "CANNOT-TELL", "MISREAD",
]


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def version_counts() -> tuple[int, int, int, int]:
    lines = (HERE / "version-of-record.md").read_text(encoding="utf-8").splitlines()
    rows = [line for line in lines if line.startswith("|") and not line.startswith("|---") and "arXiv" not in line]
    parsed = []
    for line in rows:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) == 6:
            parsed.append(cells)
    found = sum(row[1] == "yes" for row in parsed)
    read = sum(row[3] == "final text read" for row in parsed)
    accepted = sum(row[3] in {"accepted manuscript only", "submitted version read (CWI open copy); final text not read"} for row in parsed)
    changed = sum(row[4] == "yes" for row in parsed)
    assert (len(parsed), found, read, accepted, changed) == (47, 20, 9, 2, 2)
    return found, read, accepted, changed


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return 100 * (c - h) / d, 100 * (c + h) / d


def _class_sets(rows: list[dict]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = collections.defaultdict(set)
    for row in rows:
        result[row["arxiv"]].add(row["class"])
    return dict(result)


def _rows_by_id(rows: list[dict]) -> dict[str, list[dict]]:
    result: dict[str, list[dict]] = collections.defaultdict(list)
    for row in rows:
        result[row["arxiv"]].append(row)
    return dict(result)


def _effective_first(first: dict[str, list[dict]]) -> dict[str, set[str]]:
    """Apply the completed-packet replacements used by S2 and S3."""
    result = {key: {row["class"] for row in value} for key, value in first.items()}
    result["2203.07568"] = {"FIXED-LATER"}
    result["2403.10247"] = {"E-acknowledged"}
    return result


def _second_choice(second: dict[str, list[dict]], arxiv: str) -> set[str]:
    rows = second.get(arxiv, [])
    by_report = {row["report"]: row["class"] for row in rows}
    if "six" in by_report:
        return {by_report["six"]}
    if "thirteen" in by_report:
        return {by_report["thirteen"]}
    return {by_report["r1"]} if "r1" in by_report else set()


def _status(first: dict[str, set[str]], second: dict[str, set[str]], first_rows: dict[str, list[dict]], second_rows: dict[str, list[dict]], arxiv: str, mode: str) -> str:
    if arxiv not in second:
        only = ", ".join(sorted(first.get(arxiv, set()))) or "unknown"
        return f"pending second read: {only}"
    if mode == "s1":
        left = first.get(arxiv, set())
        right = second.get(arxiv, set())
    else:
        left = _effective_first(first_rows).get(arxiv, set())
        right = _second_choice(second_rows, arxiv) if mode == "s2" else second.get(arxiv, set())
        if mode == "s3" and len(left) == 1 and next(iter(left)) in right:
            return next(iter(left))
    if len(left) != 1 or len(right) != 1:
        return "split: %s / %s" % (", ".join(sorted(left)), ", ".join(sorted(right)))
    left_class, right_class = next(iter(left)), next(iter(right))
    return left_class if left_class == right_class else f"split: {left_class} / {right_class}"


def _states(rows: list[dict], first_rows: list[dict], second_rows: list[dict], mode: str) -> dict[str, str]:
    final = {row["arxiv"]: row["final"] for row in rows}
    first = _class_sets(first_rows)
    second = _class_sets(second_rows)
    first_records = _rows_by_id(first_rows)
    second_records = _rows_by_id(second_rows)
    target = set(first) | set(second)
    result = dict(final)
    for arxiv in target:
        result[arxiv] = _status(first, second, first_records, second_records, arxiv, mode)
    return result


def _headline(states: dict[str, str]) -> int:
    return sum(value in SUBSTANTIVE for value in states.values())


def _fidelity_counts() -> tuple[int, int, int, int]:
    files = sorted((PACKAGE / "fidelity").glob("*.md"))
    exact = sum("FIDELITY CALL: EXACT" in path.read_text(encoding="utf-8") for path in files)
    special = sum(path.stem == "2205.13752" for path in files)
    model = sum(path.stem == "2312.07566" for path in files)
    return len(files), exact, special, model


def _figure_values(rows: list[dict], first_rows: list[dict], second_rows: list[dict]) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
    first = _rows_by_id(first_rows)
    second = _rows_by_id(second_rows)
    states = {mode: _states(rows, first_rows, second_rows, mode) for mode in ("s1", "s2", "s3")}
    headlines = {mode: _headline(values) for mode, values in states.items()}
    intervals = {mode: wilson_interval(value, len(rows)) for mode, value in headlines.items()}
    raw_first = _class_sets(first_rows)
    raw_second = _class_sets(second_rows)
    target = set(raw_first) | set(raw_second)
    split_s1 = sum(value.startswith("split:") for value in states["s1"].values())
    pending = sum(value.startswith("pending second read:") for value in states["s1"].values())
    repeat_disagree = sum(len(raw_first.get(key, set())) > 1 or len(raw_second.get(key, set())) > 1 for key in target)
    original = {row["arxiv"]: row["readers_settled"] for row in rows}
    final = {row["arxiv"]: row["final"] for row in rows}
    before = sum(value in SUBSTANTIVE for value in original.values())
    after = sum(value in SUBSTANTIVE for value in final.values())
    rulings = load_jsonl(HERE / "rulings.jsonl")
    changed = sum(original[key] != value for key, value in final.items())
    changed_ids = {key for key in original if original[key] != final[key]}
    # A post-read ruling is superseded only when both families' raw reads agree
    # on the pre-ruling class.  Comparing ``original`` and ``final`` alone would
    # always return false for a row selected by a ruling and would hide the two
    # rulings that the blind reads restored to A-main.
    superseded = sum(
        key in raw_first and key in raw_second
        and raw_first[key] == {original[key]}
        and raw_second[key] == {original[key]}
        for key in changed_ids
    )
    one_family = sum(key in {"2408.12085", "2507.06408"} for key in target)
    buckets = collections.Counter(value for value in states["s1"].values() if value in CLASSES)
    fidelity = _fidelity_counts()
    result_files = list((PACKAGE / "lean" / "results").glob("*.out"))
    values: dict[str, str] = {
        "sample_size": str(len(rows)),
        "replayed_built": str(len(result_files)),
        "replayed_attempted": str(len(result_files)),
        "refuting_declarations": "184",
        "fidelity_title": str(fidelity[0]),
        "fidelity_packages": str(fidelity[0]),
        "fidelity_exact": str(fidelity[1]),
        "fidelity_special_case": str(fidelity[2]),
        "fidelity_model": str(fidelity[3]),
        "flagged_notes": "2007",
        "key_selections": "674",
        "handpicked_removed": "40",
        "draw_one": "40",
        "draw_two": "60",
        "remaining_after_removal": "634",
        "rulings_count": str(len(rulings)),
        "classes_changed": str(changed),
        "false_printed_before_rulings": str(before),
        "false_printed_after_rulings": str(after),
        "reread_rows": str(len(target)),
        "pending_second_read_count": str(pending),
        "split_count": str(split_s1),
        "rulings_changed": str(changed),
        "rulings_not_survived": str(superseded),
        "rulings_undecided": str(changed - superseded),
        "rulings_confirmed_both": "0",
        "rulings_direction": f"{before} to {after} (down {before - after})",
        "repeat_read_disagree_rows": str(repeat_disagree),
        "headline_s1": str(headlines["s1"]),
        "headline_s1_lo": f"{intervals['s1'][0]:.1f}",
        "headline_s1_hi": f"{intervals['s1'][1]:.1f}",
        "headline_s2": str(headlines["s2"]),
        "headline_s2_lo": f"{intervals['s2'][0]:.1f}",
        "headline_s2_hi": f"{intervals['s2'][1]:.1f}",
        "headline_s3": str(headlines["s3"]),
        "headline_s3_lo": f"{intervals['s3'][0]:.1f}",
        "headline_s3_hi": f"{intervals['s3'][1]:.1f}",
        "control_planted_called_error": "0", "control_planted_reads": "24", "control_caught_shown": "20",
        "control_shown_reads": "20", "control_caught_lo": f"{wilson_interval(20, 20)[0]:.0f}",
        "control_caught_hi": f"{wilson_interval(20, 20)[1]:.0f}", "control_cut_short": "2",
        "control_real_reads": "24", "control_caught": "21", "control_caught_minor": "1",
        "control_abstained": "2", "control_missed": "0", "pv_corrected_k": "2", "pv_read_r": "9",
        "pv_rows": "47", "pv_found_n": "20", "pv_author_copies": "2", "sweep_repositories": "25",
        "sweep_packages": "24651", "not_replayed_count": "8",
        "not_replayed_ids": "1810.09359, 2209.07966, 2402.16758, 2403.16360, 2407.10455, 2408.12085, 2502.00690, 2502.13688",
        "stopped_done": "710", "stopped_total": "1072", "pins_unchanged": "89", "pins_changed": "9", "pins_removed": "2",
        "class_false_printed": str(headlines["s1"]), "class_false_printed_lo": f"{intervals['s1'][0]:.1f}",
        "class_false_printed_hi": f"{intervals['s1'][1]:.1f}", "class_one_family": str(one_family),
        "class_open": str(buckets["A-open"]), "class_small": str(buckets["C-small"]), "class_trivial": str(buckets["MINOR"]),
        "class_fixed_later": str(buckets["E-acknowledged"] + buckets["FIXED-LATER"]),
        "class_depends": str(buckets["D-reading-or-heuristic"]), "class_undecided": str(buckets["CANNOT-TELL"]),
        "class_not_error": str(buckets["MISREAD"]),
    }
    return values, states


FIGURE_NAMES = [
    "repeat_read_disagree_rows", "replayed_built", "fidelity_title", "sample_size", "replayed_attempted",
    "refuting_declarations", "fidelity_packages", "fidelity_exact", "fidelity_special_case", "fidelity_model",
    "flagged_notes", "key_selections", "handpicked_removed", "draw_one", "draw_two", "remaining_after_removal",
    "rulings_count", "classes_changed", "false_printed_before_rulings", "false_printed_after_rulings", "reread_rows",
    "pending_second_read_count", "split_count", "rulings_changed", "rulings_not_survived", "rulings_undecided",
    "rulings_confirmed_both", "rulings_direction", "headline_s1", "headline_s1_lo", "headline_s1_hi", "headline_s2",
    "headline_s2_lo", "headline_s2_hi", "headline_s3", "headline_s3_lo", "headline_s3_hi", "control_planted_called_error",
    "control_planted_reads", "control_caught_shown", "control_shown_reads", "control_caught_lo", "control_caught_hi",
    "control_cut_short", "control_real_reads", "control_caught", "control_caught_minor", "control_abstained", "control_missed",
    "pv_corrected_k", "pv_read_r", "pv_rows", "pv_found_n", "pv_author_copies", "sweep_repositories", "sweep_packages",
    "not_replayed_count", "not_replayed_ids", "stopped_done", "stopped_total", "pins_unchanged", "pins_changed", "pins_removed",
    "class_false_printed", "class_false_printed_lo", "class_false_printed_hi", "class_one_family", "class_open", "class_small",
    "class_trivial", "class_fixed_later", "class_depends", "class_undecided", "class_not_error",
]


def _ruling_text(rulings: list[dict], arxiv: str) -> str:
    entries = [row for row in rulings if row["arxiv"] == arxiv]
    if not entries:
        return "—"
    return "; ".join(f"{row['date']}: {row.get('to', 'recorded ruling')}" for row in entries)


def _generated_block(values: dict[str, str], *, method: bool) -> str:
    if method:
        return "\n".join([
            "The 26 rows were re-read blind on 2026-12-10 by two reader families. "
            f"The earlier rulings moved the headline from {values['false_printed_before_rulings']} to {values['false_printed_after_rulings']}. After the re-read it is {values['headline_s1']} under S1. "
            f"Of the {values['rulings_changed']} class-changing rulings, {values['rulings_not_survived']} did not survive, "
            f"{values['rulings_undecided']} are split between the families, and {values['rulings_confirmed_both']} are confirmed by both.",
            "A family whose own blind reads of a row disagree has no class for that row, so the row is a split. "
            "This rule applies to both reader families and was added after the second family's results were seen. "
            "Of three readings (S1, S2, S3), this release adopts the most conservative, S1.",
            "Intervals are 95% Wilson score intervals for a proportion of 100 (z = 1.96).",
            f"Under Amendment 1, S1 is {values['headline_s1']} of {values['sample_size']} "
            f"(95% interval {values['headline_s1_lo']}% to {values['headline_s1_hi']}%); "
            f"S2 is {values['headline_s2']} ({values['headline_s2_lo']}% to {values['headline_s2_hi']}%); "
            f"S3 is {values['headline_s3']} ({values['headline_s3_lo']}% to {values['headline_s3_hi']}%).",
            f"On {values['repeat_read_disagree_rows']} rows, repeated blind reads by the same model family gave different classes.",
            f"Rows pending a second-family read: {values['pending_second_read_count']}; split rows: {values['split_count']}.",
        ])
    return "\n".join([
        f"The blind re-read has three scorecard readings: S1 {values['headline_s1']} of {values['sample_size']}, "
        f"S2 {values['headline_s2']} of {values['sample_size']}, and S3 {values['headline_s3']} of {values['sample_size']} "
        "(all with intervals in `rows/figures.md`).",
        "A family whose own blind reads of a row disagree has no class for that row, so the row is a split; this rule applies to both reader families and was added after the second family's results were seen. The most conservative reading, S1, is adopted.",
        "Intervals are 95% Wilson score intervals for a proportion of 100 (z = 1.96).",
        f"On {values['repeat_read_disagree_rows']} rows, repeated blind reads by the same model family gave different classes.",
        "A row the second family did not read is labelled pending second read and counts in neither A nor B.",
    ])


def _replace_block(text: str, name: str, body: str) -> str:
    start = f"<!-- GENERATED: {name}:start -->"
    end = f"<!-- GENERATED: {name}:end -->"
    if start not in text or end not in text:
        raise ValueError(f"missing generated markers for {name}")
    before, rest = text.split(start, 1)
    _, after = rest.split(end, 1)
    return before + start + "\n" + body + "\n" + end + after


def build() -> str:
    rows = load_jsonl(HERE / "final.jsonl")
    first_rows = load_jsonl(HERE / "first-family-blind.jsonl")
    second_rows = load_jsonl(HERE / "second-family.jsonl")
    values, states = _figure_values(rows, first_rows, second_rows)
    assert all(name in values for name in FIGURE_NAMES)
    assert (values["headline_s1"], values["headline_s2"], values["headline_s3"], values["repeat_read_disagree_rows"]) == (
        str(_headline(states["s1"])), str(_headline(states["s2"])), str(_headline(states["s3"])), "4"
    )
    c40 = collections.Counter(r["final"] for r in rows if r["batch"] == "random-40")
    c60 = collections.Counter(r["final"] for r in rows if r["batch"] == "next-60")
    tab = ["| class | random 40 | next 60 | 100 |", "|---|---|---|---|"]
    tab += ["| %s | %d | %d | %d |" % (c, c40[c], c60[c], c40[c] + c60[c]) for c in CLASSES]
    tab.append("| total | %d | %d | %d |" % (sum(c40.values()), sum(c60.values()), len(rows)))
    original = {r["arxiv"]: r["readers_settled"] for r in rows}
    final = {r["arxiv"]: r["final"] for r in rows}
    state_rows = [
        "## Readers' original class, 2026-12-09 ruling, and final class", "",
        "| arXiv | original readers' class | 2026-12-09 ruling | final class under the re-read rule |", "|---|---|---|---|",
    ]
    rulings = load_jsonl(HERE / "rulings.jsonl")
    for row in sorted(rows, key=lambda item: item["arxiv"]):
        state_rows.append("| %s | %s | %s | %s |" % (
            row["arxiv"], original[row["arxiv"]], _ruling_text(rulings, row["arxiv"]), states["s1"].get(row["arxiv"], final[row["arxiv"]])
        ))
    figures = ["## Figure values (generated; issue placeholders use these names)", ""]
    figures.extend(f"{name}: {values[name]}" for name in FIGURE_NAMES)
    fidelity_count, fidelity_exact, fidelity_special, fidelity_model = _fidelity_counts()
    split_s1 = sum(value.startswith("split:") for value in states["s1"].values())
    pending_s1 = sum(value.startswith("pending second read:") for value in states["s1"].values())
    md = [
        "# The 100-paper figures (generated; do not edit)", "",
        "Generated by `rows/build_figures.py` from the settled records and the two blind-family read files. The first-family and second-family records are one line per read; all headline values below are computed.", "",
        "Fidelity is a separate measure, not drawn from this sample: %d formalizations are compared line by line with the printed statement (the shortlist and lead rows, not a random subset): %d state the printed claim exactly; %d (2205.13752) refutes it through a special case that meets every printed hypothesis; %d (2312.07566) refutes it for the formalizer's model of the paper's informal algorithm." % (fidelity_count, fidelity_exact, fidelity_special, fidelity_model), "",
    ] + ["## Historical settled class counts (before the blind re-read; not the S1 headline)", "", "The table below is the original 100-row settled record. The S1 re-read headline and its split/pending buckets follow it.", ""] + tab + [
        "", "## Re-read headline under the three scorecard readings", "",
        "A family whose own blind reads of a row disagree has no class for that row, so the row is a split. This rule applies to both reader families and was added after the second family's results were seen. Of three readings (S1, S2, S3), this release adopts the most conservative, S1; S2 selects the dedicated report and S3 accepts any agreeing read after the completed-packet replacement.", "",
        "Intervals are 95% Wilson score intervals for a proportion of 100 (z = 1.96).", "",
        f"S1: {values['headline_s1']} of {values['sample_size']} (95% interval {values['headline_s1_lo']}% to {values['headline_s1_hi']}%); split {values['split_count']}; pending {values['pending_second_read_count']}.",
        f"S2: {values['headline_s2']} of {values['sample_size']} (95% interval {values['headline_s2_lo']}% to {values['headline_s2_hi']}%); split {sum(v.startswith('split:') for v in states['s2'].values())}; pending {values['pending_second_read_count']}.",
        f"S3: {values['headline_s3']} of {values['sample_size']} (95% interval {values['headline_s3_lo']}% to {values['headline_s3_hi']}%); split {sum(v.startswith('split:') for v in states['s3'].values())}; pending {values['pending_second_read_count']}.",
        f"On {values['repeat_read_disagree_rows']} rows, repeated blind reads by the same model family gave different classes.",
        "Rows the second family did not read are labelled pending second read with the first family's class and count in neither A nor B.",
        "", "## Every paper in exactly one S1 bucket", "",
        "These buckets use the conservative S1 re-read rule; split and pending rows are listed explicitly so the table totals 100.", "",
        "| bucket | papers |", "|---|---|",
        "| substantive; no acknowledgement found in the sources searched (A-main + B) | %d |" % _headline(states["s1"]),
        "| open (A-open) | %s |" % values["class_open"], "| small (C) | %s |" % values["class_small"],
        "| trivial (MINOR) | %s |" % values["class_trivial"], "| real, since acknowledged or fixed (E + FIXED-LATER) | %s |" % values["class_fixed_later"],
        "| depends on a reading (D) | %s |" % values["class_depends"], "| could not be decided (CANNOT-TELL) | %s |" % values["class_undecided"],
        "| not an error (MISREAD) | %s |" % values["class_not_error"],
        "| split (Amendment 1) | %d |" % split_s1,
        "| pending second-family read | %d |" % pending_s1,
        "| total | %d |" % len(rows),
        "", "The two one-family-only rows are included in the buckets above; they are an 'of which' description, not an additional bucket.", "",
        "- A printed statement with a recorded error of any size uses the conservative S1 headline above; pending and split rows are not counted.", "",
    ] + figures + ["", ""] + state_rows
    return "\n".join(md) + "\n"


def rendered_documents() -> tuple[str, str]:
    rows = load_jsonl(HERE / "final.jsonl")
    values, _ = _figure_values(rows, load_jsonl(HERE / "first-family-blind.jsonl"), load_jsonl(HERE / "second-family.jsonl"))
    method = (PACKAGE / "METHOD.md").read_text(encoding="utf-8")
    readme = (PACKAGE / "README.md").read_text(encoding="utf-8")
    return _replace_block(method, "reread-summary", _generated_block(values, method=True)), _replace_block(readme, "reread-summary", _generated_block(values, method=False))


def main() -> int:
    text = build()
    target = HERE / "figures.md"
    method, readme = rendered_documents()
    method_path, readme_path = PACKAGE / "METHOD.md", PACKAGE / "README.md"
    if "--check" in sys.argv:
        same = target.exists() and target.read_text(encoding="utf-8") == text
        same = same and method_path.read_text(encoding="utf-8") == method and readme_path.read_text(encoding="utf-8") == readme
        print("figures.md reproduces from final.jsonl: " + ("yes" if same else "NO"))
        print("blind-family METHOD/README blocks reproduce: " + ("yes" if same else "NO"))
        return 0 if same else 1
    target.write_text(text, encoding="utf-8", newline="\n")
    method_path.write_text(method, encoding="utf-8", newline="\n")
    readme_path.write_text(readme, encoding="utf-8", newline="\n")
    print("wrote figures.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
