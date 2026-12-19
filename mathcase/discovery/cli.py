"""Run a local script of proposals or print the ledger gap report.

Run it from the repository root as `python -B -m mathcase.discovery.cli`."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .brief import LedgerBriefBuilder, lint_brief
from .ledger import FileLedger, LedgerError
from .loop import Config, run
from .oracle_health import check_health, lint_oracle
from .problems.gridrect import GridRect
from .problems.sumfree import SumFree
from .proposers import ScriptedProposer
from .stop import StallDetector, TrendStop


def _head_file(ledger: Path) -> Path:
    """Where the head of a kept ledger is written, beside the ledger."""
    return ledger.with_name(ledger.name + ".head")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run a bounded local discovery loop.")
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("run")
    start.add_argument("--problem", choices=("sumfree", "gridrect"), required=True)
    start.add_argument("--n", type=int, required=True)
    start.add_argument("--k", type=int, default=2, help="number of colours")
    start.add_argument("--script", type=Path, required=True,
                       help="JSON array of proposal bodies")
    start.add_argument("--ledger", type=Path, required=True)
    report = commands.add_parser("report")
    report.add_argument("--ledger", type=Path, required=True)
    report.add_argument("--head", help="the ledger head recorded earlier (64 hexadecimal characters); "
                                       "default: the value in LEDGER.head when that file exists")
    args = parser.parse_args(argv)
    if args.command == "report":
        if not args.ledger.is_file():
            parser.error("ledger does not exist")
        ledger = FileLedger(args.ledger)
        expected = args.head
        if expected is None and _head_file(args.ledger).is_file():
            expected = _head_file(args.ledger).read_text(encoding="utf-8").strip()
        try:
            problems = ledger.problems(expected)
            if problems:
                parser.error("the ledger is refused: " + "; ".join(problems))
            report_data = ledger.gap_report()
            report_data["ledger_head"] = ledger.head()
            report_data["head_checked"] = expected is not None
        except (LedgerError, ValueError) as exc:
            parser.error("the ledger is refused: " + str(exc))
        print(json.dumps(report_data, sort_keys=True))
        return 0
    try:
        oracle = (SumFree(args.n, args.k) if args.problem == "sumfree"
                  else GridRect(args.n, args.k))
        script = json.loads(args.script.read_text(encoding="utf-8"))
        if not isinstance(script, list) or not all(isinstance(s, str) for s in script):
            raise ValueError("script must be a JSON array of strings")
        ledger = FileLedger(args.ledger)
        if _head_file(args.ledger).is_file():
            problems = ledger.problems(_head_file(args.ledger).read_text(encoding="utf-8").strip())
            if problems:
                raise ValueError("the ledger does not match its recorded head: " + "; ".join(problems))
        statement = (f"Colour integers 1 to {args.n} with {args.k} colours without "
                     "a same-colour sum x+y=z, including x=y."
                     if args.problem == "sumfree" else
                     f"Colour a {args.n} by {args.n} grid with {args.k} colours "
                     "without a monochromatic axis-parallel rectangle.")
        brief = LedgerBriefBuilder(statement, ledger, problem_id=oracle.problem_id)
        result = run(oracle.problem_id, [ScriptedProposer("script", script)], oracle,
                     [], ledger, brief, TrendStop(), Config(), check_health=check_health,
                     lint_oracle=lint_oracle, lint_brief=lint_brief,
                     stall_detector=StallDetector())
        _head_file(args.ledger).write_text(result.ledger_head + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(result.as_dict(), sort_keys=True))
    except (OSError, ValueError, LedgerError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
