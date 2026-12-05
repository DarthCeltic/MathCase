"""Replay the exact-arithmetic audit against the pinned GSM8K test split.

The dataset is fetched by immutable commit and checked by SHA-256.  The
calculator annotations are checked by a small independent Fraction/AST oracle
before MathCase's receipt is replayed.  This is a finite calculator-step audit,
not a claim that MathCase solved the word problems.
"""

from __future__ import annotations

import argparse
import ast
from collections import Counter
from fractions import Fraction
import hashlib
import json
import operator
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
import zipfile
import io


ROOT = Path(__file__).resolve().parents[1]
DATA_COMMIT = "3101c7d5072418e28b9008a6636bde82a006892c"
DATA_URL = (
    "https://raw.githubusercontent.com/openai/grade-school-math/"
    f"{DATA_COMMIT}/grade_school_math/data/test.jsonl"
)
DATA_SHA256 = "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14"
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def exact(expression: str) -> Fraction:
    text = expression.strip()

    def value(node: ast.AST) -> Fraction:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Fraction(ast.get_source_segment(text, node))
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](value(node.left), value(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            result = value(node.operand)
            return result if isinstance(node.op, ast.UAdd) else -result
        raise ValueError(f"unsupported oracle expression: {text!r}")

    return value(ast.parse(text, mode="eval").body)


def load_dataset() -> bytes:
    with urlopen(Request(DATA_URL, headers={"User-Agent": "MathCase-arithmetic-audit"}), timeout=30) as stream:
        blob = stream.read()
    if hashlib.sha256(blob).hexdigest() != DATA_SHA256:
        raise ValueError("GSM8K dataset bytes differ from the recorded pin")
    return blob


def replay(revision: str) -> dict:
    blob = load_dataset()
    answers = [json.loads(line)["answer"] for line in blob.splitlines()]
    annotations = [re.findall(r"<<([^<>]*)>>", answer) for answer in answers]
    modes = ("source", "plus_one_control", "equivalent_leading_zero", "leading_zero_plus_one")
    counts = {mode: Counter() for mode in modes}
    exceptions: list[dict] = []
    unequal_cases: list[dict] = []

    archive = subprocess.check_output(
        ["git", "-C", str(ROOT), "archive", "--format=zip", revision, "mathcase", "reproduction/CASE_REGISTRY.json", "reproduction/CASE_BRIDGE.json"]
    )
    with TemporaryDirectory() as temp:
        with zipfile.ZipFile(io.BytesIO(archive)) as package:
            package.extractall(temp)
        sys.path.insert(0, temp)
        from mathcase.connect import catalog, projection

        for row_number, steps in enumerate(annotations, start=1):
            for step_number, annotation in enumerate(steps, start=1):
                left, right = annotation.split("=", 1)
                left_zero = re.sub(r"(?<![0-9.])\.(?=[0-9])", "0.", left)
                right_zero = re.sub(r"(?<![0-9.])\.(?=[0-9])", "0.", right)
                probes = [("source", left, right), ("plus_one_control", left, f"({right})+1")]
                if (left_zero, right_zero) != (left, right):
                    probes += [
                        ("equivalent_leading_zero", left_zero, right_zero),
                        ("leading_zero_plus_one", left_zero, f"({right_zero})+1"),
                    ]
                for mode, expression, target in probes:
                    expected = exact(expression) == exact(target)
                    counts[mode]["oracle_true" if expected else "oracle_false"] += 1
                    try:
                        data = catalog.check_case("rational-arithmetic", {"claim": f"{expression}={target}"})["data"]
                    except projection.ConnectRefusal as error:
                        counts[mode]["refused"] += 1
                        exceptions.append({"row": row_number, "step": step_number, "mode": mode, "reason": error.code})
                        continue
                    verdict = data["verdict"]
                    agrees = (verdict == "ARITHMETIC_TRUE") == expected
                    replayed = catalog.replay(data["receipt"])["data"]["verdict"] == "RECEIPT_VERIFIED"
                    counts[mode][verdict] += 1
                    counts[mode]["agrees_with_exact_arithmetic"] += int(agrees)
                    counts[mode]["receipts_replayed"] += int(replayed)
                    if not agrees or not replayed:
                        exceptions.append({"row": row_number, "step": step_number, "mode": mode, "verdict": verdict, "oracle": expected, "replayed": replayed})
                    if mode == "source" and not expected:
                        unequal_cases.append({"row": row_number, "step": step_number, "annotation": annotation})

    return {
        "mathcase_revision": revision,
        "dataset_commit": DATA_COMMIT,
        "dataset_url": DATA_URL,
        "dataset_sha256": DATA_SHA256,
        "rows": len(answers),
        "rows_without_calculator_tags": sum(not steps for steps in annotations),
        "calculator_steps": sum(map(len, annotations)),
        "unique_raw_steps": len({step for steps in annotations for step in steps}),
        "counts": {mode: dict(values) for mode, values in counts.items()},
        "exceptions": exceptions,
        "unequal_source_cases": unequal_cases,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", default=None, help="MathCase Git revision to archive (default: HEAD)")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    revision = args.revision or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    result = replay(revision)
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        print(rendered, end="")
    if result["exceptions"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
