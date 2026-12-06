"""Run the release-safe 30-question plain-text front-door scoreboard.

The suite is deliberately small and deterministic.  It measures MathCase's
current local front door, not model quality: no provider is called, and every
checked row must carry a native receipt that replays through the same catalog.
Rows without an unambiguous translator are counted as useful declines rather
than treated as failures or guesses.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mathcase.connect import catalog, pipeline


SCHEMA = "mathcase-plain-question-scoreboard-v1"
SUITE_ID = "mathcase-30-plain-questions-v1"


@dataclass(frozen=True)
class Question:
    number: int
    question: str
    expected_kind: str | None = None
    expected: Any = None
    changed_question: str | None = None


QUESTIONS = (
    Question(1, "Is 91 prime?", "result", False, "Is 92 prime?"),
    Question(2, "What is the derivative of x^3?", "computed_polynomial", "3x^2", "What is the derivative of x^3 + sin(x)?"),
    Question(3, "Is 0.1 + 0.2 equal to 0.3?", "verdict", "ARITHMETIC_TRUE", "Is 0.1 + 0.2 equal to 0.4?"),
    Question(4, "Is the sum of two odd numbers always even?", "verdict", "PARITY_VERIFIED", "Is the sum of two odd numbers always odd?"),
    Question(5, "How many ways can I choose 3 people from 10?", "result", 120, "How many ways can I choose 4 people from 10?"),
    Question(6, "Solve x^2 - 5x + 6 = 0", "roots", ["2", "3"], "Solve x^2 - 5x + 7 = 0"),
    Question(7, "What is the probability of exactly two heads in three coin flips?", "result", {"numerator": "3", "denominator": "8"}, "What is the probability of exactly one head in three coin flips?"),
    Question(8, "Is every even number greater than 2 the sum of two primes?"),
    Question(9, "Is 1/3 + 1/6 = 1/2?", "verdict", "ARITHMETIC_TRUE", "Is 1/3 + 1/6 = 2/3?"),
    Question(10, "If x < 5 and y < 3, is x + y < 8 for integers?"),
    Question(11, "I need 37 kits and packs come in 6, how many packs?"),
    Question(12, "What is 15% of 80?", "result", {"numerator": "12", "denominator": "1"}, "What is 16% of 80?"),
    Question(13, "Is the square root of 2 rational?"),
    Question(14, "Convert 5 miles to kilometers", "result", {"numerator": "25146", "denominator": "3125"}, "Convert 6 miles to kilometers"),
    Question(15, "What is 2 + 2?", "verdict", "ARITHMETIC_TRUE", "What is 2 + 3?"),
    Question(16, "Is 7 times 8 equal to 54?", "verdict", "ARITHMETIC_FALSE", "Is 7 times 8 equal to 56?"),
    Question(17, "Factor 1001", "factors", [{"prime": "7", "exponent": 1}, {"prime": "11", "exponent": 1}, {"prime": "13", "exponent": 1}], "Factor 1003"),
    Question(18, "Is 97 a prime number?", "result", True, "Is 99 a prime number?"),
    Question(19, "What is 3/4 + 1/8?", "result", {"left": "7/8", "right": "7/8"}, "What is 3/4 + 1/4?"),
    Question(20, "What is the area of a circle with radius 3?", "result", {"coefficient": {"numerator": "9", "denominator": "1"}, "symbol": "pi"}, "What is the area of a circle with radius 4?"),
    Question(21, "Is 2^10 equal to 1024?", "verdict", "EXPONENT_TRUE", "Is 2^10 equal to 1023?"),
    Question(22, "What is the gcd of 84 and 126?", "result", 42, "What is the gcd of 85 and 126?"),
    Question(23, "Is the sum of the angles in a triangle 180 degrees?"),
    Question(24, "Solve 3x + 7 = 22", "roots", ["5"], "Solve 3x + 7 = 23"),
    Question(25, "What is 12 factorial?", "result", 479001600, "What is 11 factorial?"),
    Question(26, "Is 0.999... equal to 1?"),
    Question(27, "What is the average of 4, 8 and 15?", "result", {"numerator": "9", "denominator": "1"}, "What is the average of 4, 8 and 16?"),
    Question(28, "If I flip 10 coins what is the chance of exactly 5 heads?", "result", {"numerator": "63", "denominator": "256"}, "If I flip 10 coins what is the chance of exactly 4 heads?"),
    Question(29, "Is there a largest prime number?"),
    Question(30, "What is the derivative of 4x^5 - 2x?", "computed_polynomial", "20x^4 - 2", "What is the derivative of 4x^5 - 2x + sin(x)?"),
)

# The stable release scoreboard remains the 30-question baseline above.  New
# plain-language coverage is kept in a separate deterministic list so a
# release can score it without rewriting the historical 30-row artifact.
POWER_QUESTIONS = (
    Question(31, "What is 12 squared?", "power", "144", "What is 13 squared?"),
    Question(32, "What is the square of 12?", "power", "144", "What is the square of 13?"),
    Question(33, "What is 5 cubed?", "power", "125", "What is 6 cubed?"),
    Question(34, "What is 2 to the power of 10?", "power", "1024", "What is 2 to the power of 9?"),
    Question(35, "What is 2 to the 10th power?", "power", "1024", "What is 2 to the 9th power?"),
    Question(36, "What is 2^10?", "power", "1024", "What is 2^9?"),
    Question(37, "What is (2/3) squared?", "power", "4/9", "What is (2/3) cubed?"),
    Question(38, "What is (-3) squared?", "power", "9", "What is (-4) squared?"),
    Question(39, "Is 12 squared equal to 144?", "power", "144", "Is 12 squared equal to 140?"),
    Question(40, "What is 2 to the power of -1?", "power", "1/2", "What is 2 to the power of -2?"),
)


def _native_answer(state: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    formalization = state["formalization"]
    receipt = formalization.get("native_receipt")
    if not isinstance(receipt, dict):
        return None, None
    replayed = catalog.replay(receipt)["data"]
    return receipt, replayed


def _match_expected(question: Question, receipt: dict[str, Any]) -> bool:
    if question.expected_kind == "power":
        return receipt.get("computed") == question.expected
    if question.expected_kind == "computed_polynomial":
        return receipt.get("computed_polynomial") == question.expected
    if question.expected_kind == "verdict":
        return receipt.get("verdict") == question.expected
    if question.expected_kind == "result":
        result = receipt.get("result")
        if receipt.get("operation") == "unit_convert" or receipt.get("operation") == "percent":
            return result == question.expected
        if receipt.get("operation") == "choose" or receipt.get("operation") == "factorial" or receipt.get("operation") in {"gcd", "lcm"}:
            return result == question.expected
        if receipt.get("operation") == "is_prime":
            return result is question.expected
        if receipt.get("schema") == "mathcase-binomial-probability-v1":
            return receipt.get("exact_probability") == question.expected
        if receipt.get("schema") == "mathcase-rational-equality-v1":
            return {"left": receipt.get("left"), "right": receipt.get("right")} == question.expected
        if receipt.get("schema") in {"mathcase-decimal-rational-equality-v1", "mathcase-decimal-rational-equality-v2"}:
            return {"left": receipt.get("left"), "right": receipt.get("right")} == question.expected
        if receipt.get("operation") == "mean":
            return result == question.expected
        if receipt.get("operation") == "circle_area":
            return result == question.expected
    if question.expected_kind == "roots":
        return receipt.get("roots") == question.expected
    if question.expected_kind == "factors":
        return receipt.get("factors") == question.expected
    return False


def _display_result(receipt: dict[str, Any]) -> Any:
    """Project the case-specific answer without hiding roots or factors."""
    if "result" in receipt:
        return receipt["result"]
    if "roots" in receipt:
        return receipt["roots"]
    if "factors" in receipt:
        return receipt["factors"]
    if "exact_probability" in receipt:
        return receipt["exact_probability"]
    if "computed_polynomial" in receipt:
        return receipt["computed_polynomial"]
    if receipt.get("schema") == "mathcase-symbolic-odd-sum-parity-v1":
        return {"claim": receipt.get("normalized_claim"), "verdict": receipt.get("verdict")}
    return {"left": receipt.get("left"), "right": receipt.get("right")}


def run_scoreboard(question_set: tuple[Question, ...] = QUESTIONS, suite_id: str = SUITE_ID) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    counts = {"checked_right": 0, "checked_wrong": 0, "declined_useful_reason": 0, "declined_no_route": 0}
    changed_controls = 0
    started_at = time.perf_counter()
    for question in question_set:
        data = pipeline.start_pipeline(question.question)["data"]
        state = data["pipeline"]
        formalization = state["formalization"]
        receipt, replayed = _native_answer(state)
        if receipt is not None:
            right = _match_expected(question, receipt)
            status = "checked_right" if right else "checked_wrong"
            counts[status] += 1
            if question.changed_question:
                changed_formalization = pipeline.start_pipeline(question.changed_question)["data"]["pipeline"]["formalization"]
                changed = changed_formalization.get("native_receipt")
                # A changed input may be safely declined (for example, an
                # irrational quadratic root outside this connector's scope),
                # which is still a fail-closed changed-input control.
                control_passed = changed is None or (
                    isinstance(changed, dict) and changed.get("receipt_sha256") != receipt.get("receipt_sha256")
                )
                if control_passed:
                    changed_controls += 1
            rows.append({
                "number": question.number,
                "question": question.question,
                "status": status,
                "case_id": formalization.get("native_case_id"),
                "verdict": receipt.get("verdict"),
                "result": _display_result(receipt),
                "receipt_sha256": receipt.get("receipt_sha256"),
                "replay": replayed.get("verdict") == "RECEIPT_VERIFIED",
                "changed_control": control_passed if question.changed_question else None,
                "model_calls": 0,
            })
        else:
            useful = bool(formalization.get("teaching") and formalization.get("questions"))
            status = "declined_useful_reason" if useful else "declined_no_route"
            counts[status] += 1
            rows.append({
                "number": question.number,
                "question": question.question,
                "status": status,
                "case_id": None,
                "reason": formalization.get("teaching", "No route was available."),
                "questions": formalization.get("questions", []),
                "model_calls": 0,
            })
    elapsed_ms = round((time.perf_counter() - started_at) * 1000, 3)
    return {
        "schema": SCHEMA,
        "suite_id": suite_id,
        "question_count": len(question_set),
        "counts": counts,
        "changed_controls_passed": changed_controls,
        "replay_controls": {"all_checked_receipts_replayed": all(row.get("replay", True) for row in rows), "provider_calls": 0, "paid_credits_used": 0},
        "elapsed_ms": elapsed_ms,
        "rows": rows,
    }


def run_power_scoreboard() -> dict[str, Any]:
    """Score the plain power additions without rewriting the stable v1 file."""
    return run_scoreboard(POWER_QUESTIONS, "mathcase-plain-powers-v1")


def _markdown(report: dict[str, Any]) -> str:
    counts = report["counts"]
    lines = [
        "# MathCase plain-question scoreboard v1",
        "",
        "This is a deterministic local front-door baseline. Checked rows carry a native receipt and are replayed through the catalog; useful declines are not failures. No provider or paid call is used.",
        "",
        f"- Suite: `{report['suite_id']}` ({report['question_count']} questions)",
        f"- Checked and right: **{counts['checked_right']}**",
        f"- Checked and wrong: **{counts['checked_wrong']}**",
        f"- Declined with a useful reason: **{counts['declined_useful_reason']}**",
        f"- Declined with no route: **{counts['declined_no_route']}**",
        f"- Changed-input controls passed: **{report['changed_controls_passed']}**",
        f"- Provider calls / paid credits: **0 / 0**",
        (
            "- Wall time on this run: **omitted from the stable release artifact** "
            "(machine-dependent)"
            if report["elapsed_ms"] is None
            else f"- Wall time on this run: **{report['elapsed_ms']} ms** (machine-dependent)"
        ),
        "",
        "| # | Question | Outcome | Case | Receipt / reason |",
        "|---:|---|---|---|---|",
    ]
    for row in report["rows"]:
        detail = row.get("receipt_sha256", row.get("reason", ""))
        detail = str(detail).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {row['number']} | {row['question']} | {row['status']} | {row.get('case_id') or '—'} | `{detail[:80]}` |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the deterministic MathCase 30-question scoreboard.")
    parser.add_argument("--json", type=Path, help="Write the machine-readable report to this path.")
    parser.add_argument("--markdown", type=Path, help="Write the human-readable report to this path.")
    parser.add_argument(
        "--stable",
        action="store_true",
        help="Omit machine-dependent elapsed time so the release artifact is byte-stable.",
    )
    args = parser.parse_args()
    report = run_scoreboard()
    if args.stable:
        report["elapsed_ms"] = None
    if args.json:
        args.json.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    if args.markdown:
        args.markdown.write_text(_markdown(report), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if report["counts"]["checked_wrong"] == 0 and report["replay_controls"]["all_checked_receipts_replayed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
