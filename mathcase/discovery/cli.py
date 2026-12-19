"""Run a local script of proposals or print the ledger gap report.

Run it from the repository root as `python -B -m mathcase.discovery.cli`."""
from __future__ import annotations

import argparse
import json
import sys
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


def _outside(run_folder: Path, path: Path, what: str) -> Path:
    """Refuse a head file that lies inside the run folder: it would sit where the ledger can be rewritten."""
    folder = run_folder.resolve()
    target = path.resolve()
    if target == folder or folder in target.parents:
        raise ValueError(f"{what} must lie outside the run folder (the folder of the ledger); {path} is inside it")
    return path


def _read_head_file(path: Path) -> str:
    text = path.read_bytes().decode("utf-8")
    if text.endswith("\n"):
        text = text[:-1]
    if len(text) != 64 or any(c not in "0123456789abcdef" for c in text):
        raise ValueError(f"{path} does not hold one 64-character lower-case hexadecimal head")
    return text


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
    start.add_argument("--expect-head", dest="expect_head", metavar="HEX",
                       help="the ledger head kept outside this folder from an earlier run (64 hexadecimal "
                            "characters); the run is refused before it appends if the ledger does not match")
    start.add_argument("--head-file", dest="head_file", type=Path, metavar="PATH",
                       help="a file kept outside the run folder that holds the head of an earlier run; same "
                            "check as --expect-head, read from the file")
    start.add_argument("--head-out", dest="head_out", type=Path, metavar="PATH",
                       help="also write the ledger head to this file after the run; the path must lie "
                            "outside the run folder, and the run is refused before it starts if it does not")
    report = commands.add_parser("report")
    report.add_argument("--ledger", type=Path, required=True)
    report.add_argument("--expect-head", "--head", dest="expect_head", metavar="HEX",
                        help="the ledger head kept outside the run folder (64 hexadecimal characters); "
                             "default: the value in LEDGER.head when that file exists, which anyone who "
                             "can rewrite the ledger can rewrite too")
    report.add_argument("--head-file", dest="head_file", type=Path, metavar="PATH",
                        help="a file kept outside the run folder that holds the ledger head (as written by "
                             "run --head-out); same check as --expect-head, read from the file")
    args = parser.parse_args(argv)
    if args.expect_head is not None and args.head_file is not None:
        parser.error("give --expect-head or --head-file, not both")
    if args.command == "report":
        if not args.ledger.is_file():
            parser.error("ledger does not exist")
        ledger = FileLedger(args.ledger)
        expected = args.expect_head
        source = "argument" if expected is not None else "none"
        if args.head_file is not None:
            try:
                expected = _read_head_file(_outside(args.ledger.parent, args.head_file, "--head-file"))
            except (OSError, ValueError) as exc:
                parser.error(str(exc))
            source = "external file"
        if expected is None and _head_file(args.ledger).is_file():
            expected = _head_file(args.ledger).read_text(encoding="utf-8").strip()
            source = "head file"
        try:
            problems = ledger.problems(expected)
            if problems:
                parser.error("the ledger is refused: " + "; ".join(problems))
            report_data = ledger.gap_report()
            report_data["ledger_head"] = ledger.head()
            report_data["head_checked"] = expected is not None
            report_data["head_source"] = source
            if source not in ("argument", "external file"):
                report_data["head_note"] = ("not compared with a head kept outside this folder: a ledger "
                                            "cut short together with its head file would pass; compare with "
                                            "the head printed at run time using --expect-head")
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
        if args.head_out is not None:
            _outside(args.ledger.parent, args.head_out, "--head-out")
        if args.head_file is not None:
            args.expect_head = _read_head_file(_outside(args.ledger.parent, args.head_file, "--head-file"))
        if args.expect_head is not None:
            problems = ledger.problems(args.expect_head)
            if problems:
                raise ValueError("the ledger does not match the head given with --expect-head: " + "; ".join(problems))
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
        if args.head_out is not None:
            args.head_out.parent.mkdir(parents=True, exist_ok=True)
            args.head_out.write_text(result.ledger_head + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(result.as_dict(), sort_keys=True))
        print("ledger head (keep a copy outside this folder; check later with --expect-head): "
              + result.ledger_head, file=sys.stderr)
    except (OSError, ValueError, LedgerError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
