"""Write records.json from a checkout of teorth/expdb at the pinned revision.

Usage: python -I -B extract_records.py PATH_TO_CHECKOUT

The source's Python is read with ``ast`` and never imported or executed.
"""

from __future__ import annotations

import ast
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVISION = "7bad7b1392103c2fc4491b753332444167682fd2"
LITERATURE = "blueprint/src/python/literature.py"
CHAPTER = "blueprint/src/chapter/exponent_pairs.tex"


def text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def pair_of(node: ast.expr) -> tuple[Fraction, int | None]:
    """A constant written as frac(a, b), or 1 - frac(m, b); the second form also gives m."""
    if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "frac":
        return Fraction(node.args[0].value, node.args[1].value), None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub) and node.left.value == 1:
        value, _ = pair_of(node.right)
        return 1 - value, node.right.args[0].value
    raise ValueError("unread constant")


def main(checkout: Path) -> int:
    used: dict[str, str] = {}

    def read(relative: str) -> str:
        raw = (checkout / relative).read_bytes()
        used[relative] = hashlib.sha256(raw).hexdigest()
        return raw.decode("utf-8")

    tree = ast.parse(read(LITERATURE))
    chapter = read(CHAPTER)
    licence = (checkout / "LICENSE").read_bytes()
    function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "add_literature_exponent_pairs")
    records: list[dict] = []
    skipped: dict[str, int] = {}

    def add(locator: str, parts: list, source_text: str = "") -> None:
        record = {"n": len(records) + 1, "locator": locator,
                  "parts": [{"name": name, "statement": statement} for name, statement in parts]}
        if source_text:
            record["source_text"] = source_text
        records.append(record)

    def claim(k: Fraction, l: Fraction, reference: str) -> list:
        return [("exponent_pair", {"type": "exponent_pair", "k": text(k), "l": text(l), "reference": reference}),
                ("triangle", {"type": "pair_triangle", "k": text(k), "l": text(l)})]

    for node in ast.walk(function):
        if not (isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "literature_exp_pair"):
            continue
        k, _ = pair_of(node.args[0])
        l, numerator = pair_of(node.args[1])
        reference = node.args[2].args[0].value
        parts = claim(k, l, reference)
        if l == k + Fraction(1, 2):
            parts.append(("line_of_symmetry", {"type": "value", "expression": f"{text(k)}+1/2", "value": text(l)}))
        elif numerator is not None:
            m = (1 - l) / k
            if m.denominator == 1:
                parts.append(("derivative_test_form", {"type": "value", "expression": f"1-{m.numerator}*({text(k)})", "value": text(l)}))
        add(f"{LITERATURE} line {node.lineno}, reference {reference}", parts,
            f"Attributed by the source to the reference key {reference} in its bibliography.")

    # Trivial pairs, and the three pairs the chapter derives by the A and B processes.
    if "label{exp-pair-trivial}" in chapter:
        for k, l in ((Fraction(0), Fraction(1)), (Fraction(1, 2), Fraction(1, 2))):
            add(f"{CHAPTER} proposition exp-pair-trivial", claim(k, l, "exp-pair-trivial"))

    def a_process(k: str, l: str) -> tuple[str, str]:
        return f"({k})/(2*({k})+2)", f"({l})/(2*({k})+2)+1/2"

    def b_process(k: str, l: str) -> tuple[str, str]:
        return f"({l})-1/2", f"({k})+1/2"

    words = {"BA": "BA", "BABA": "BABA", "BAB^2A^2": "BABBAA"}
    targets = {"BA": (Fraction(2, 7), Fraction(4, 7)), "BABA": (Fraction(4, 18), Fraction(11, 18)),
               "BAB^2A^2": (Fraction(13, 31), Fraction(16, 31))}
    if "label{add-exponential}" in chapter and "BAB^2A^2(1/6,2/3)" in chapter:
        for label, word in words.items():
            k, l = "1/6", "2/3"
            for letter in reversed(word):
                k, l = a_process(k, l) if letter == "A" else b_process(k, l)
            target_k, target_l = targets[label]
            parts = claim(target_k, target_l, "add-exponential")
            parts.append(("process_k", {"type": "value", "expression": k, "value": text(target_k)}))
            parts.append(("process_l", {"type": "value", "expression": l, "value": text(target_l)}))
            add(f"{CHAPTER} corollary add-exponential: {label}(1/6,2/3)", parts,
                f"The source derives this pair as {label}(1/6,2/3) by the van der Corput A and B processes.")
    others = sum(
        1 for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and str(getattr(node.func, "attr", "")).startswith("literature_")
        and node.func.attr != "literature_exp_pair"
    )
    skipped["literature statements in literature.py other than exponent pairs (not read)"] = others

    source = {
        "id": "antedb",
        "name": "Analytic Number Theory Exponent Database (ANTEDB)",
        "url": "https://github.com/teorth/expdb",
        "revision": REVISION,
        "content_sha256": hashlib.sha256("".join(f"{k}\t{v}\n" for k, v in sorted(used.items())).encode()).hexdigest(),
        "license": "Apache-2.0",
        "license_sha256": hashlib.sha256(licence).hexdigest(),
        "license_terms_url": f"https://github.com/teorth/expdb/blob/{REVISION}/LICENSE",
        "attribution": "Analytic Number Theory Exponent Database, Terence Tao, Timothy Trudgian, Andrew Yang and "
                       "contributors. Values and reference keys copied and reformatted by MathCase under the Apache License 2.0.",
        "rights_status": "CLEARED",
        "allowed_uses": ["LOCAL_STORAGE", "PUBLIC_EXPORT"],
    }
    head = json.dumps({"schema": "mathcase-intake-records-v1", "source": source, "skipped": skipped},
                      ensure_ascii=False, indent=1)[:-2]
    body = ",\n".join(json.dumps(record, ensure_ascii=False, separators=(",", ":")) for record in records)
    (HERE / "records.json").write_bytes(f'{head},\n "records": [\n{body}\n]}}\n'.encode("utf-8"))
    print(f"records={len(records)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
