"""Run the bounded plain-text MathCase pipeline without a provider key."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from mathcase.connect import pipeline, projection


def _load_checkpoint(path: Path) -> dict:
    """Read either a saved pipeline envelope or a bare checkpoint packet."""
    try:
        raw = path.read_text(encoding="utf-8")
        value = json.loads(raw)
    except (OSError, json.JSONDecodeError) as error:
        raise projection.ConnectRefusal(
            "PIPELINE_CHECKPOINT_FILE_INVALID",
            f"Cannot read checkpoint file {path}: {error}.",
        ) from error
    if not isinstance(value, dict):
        raise projection.ConnectRefusal(
            "PIPELINE_CHECKPOINT_FILE_INVALID",
            "The checkpoint file must contain a JSON object.",
        )
    data = value.get("data")
    if isinstance(data, dict) and isinstance(data.get("checkpoint"), dict):
        value = data["checkpoint"]
    elif isinstance(value.get("checkpoint"), dict):
        value = value["checkpoint"]
    if not isinstance(value, dict) or value.get("schema") != pipeline.CHECKPOINT_SCHEMA:
        raise projection.ConnectRefusal(
            "PIPELINE_CHECKPOINT_FILE_INVALID",
            "The file does not contain a mathcase-pipeline-checkpoint-v1 packet.",
        )
    return value


def _write_output(path: Path | None, encoded: str) -> None:
    if path is None:
        return
    try:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(encoded)
    except FileExistsError as error:
        raise projection.ConnectRefusal(
            "PIPELINE_OUTPUT_EXISTS",
            "Choose a new checkpoint filename; existing case files are never overwritten.",
        ) from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("start", help="Start a pipeline from plain text.")
    start.add_argument("claim")
    start.add_argument("--title", default="")
    start.add_argument("--output", type=Path, help="Write the JSON envelope to a new file.")
    check = commands.add_parser("check", help="Generate a candidate and run the pinned local Lean checker when installed.")
    check.add_argument("claim")
    check.add_argument("--title", default="")
    check.add_argument("--output", type=Path, help="Write the JSON envelope to a new file.")
    check.add_argument("--lake-project", type=Path, help="Use an already prepared Lake project; no dependencies are fetched.")
    status = commands.add_parser("status", help="Read a session or a saved portable checkpoint.")
    status.add_argument("pipeline_id", nargs="?", default="")
    status.add_argument("--checkpoint-file", type=Path)
    status.add_argument("--output", type=Path, help="Write the JSON envelope to a new file.")
    cont = commands.add_parser("continue", help="Append a bounded user event.")
    cont.add_argument("pipeline_id", nargs="?", default="")
    cont.add_argument("action", choices=[
        "accept_formalization", "run_check", "add_result", "report_issue",
        "revise_claim", "request_explanation", "clarify_claim", "select_case", "accept_case", "reuse_checked_step",
    ])
    cont.add_argument("--note", default="")
    cont.add_argument("--revision", default="")
    cont.add_argument("--role", choices=["user", "proposer", "formalizer", "critic", "explainer"], default="user",
                      help="Label the producer of this event; the default is user.")
    cont.add_argument("--checkpoint-file", type=Path)
    cont.add_argument("--output", type=Path, help="Write the JSON envelope to a new file.")
    args = parser.parse_args(argv)
    try:
        if args.command in {"start", "check"}:
            result = pipeline.start_pipeline(args.claim, args.title)
            if args.command == "check":
                state = result["data"]["pipeline"]
                if state["formalization"]["kind"] != "arithmetic":
                    result["data"]["lean_check"] = {
                        "status": "NOT_RUN_REVIEW_REQUIRED",
                        "why": "The claim did not yield a conservative exact target.",
                    }
                else:
                    root = Path(__file__).resolve().parents[2]
                    with tempfile.TemporaryDirectory(prefix="mathcase-pipeline-") as temp:
                        temp_root = Path(temp)
                        packet_path = temp_root / "pipeline.mathcase.json"
                        receipt_path = temp_root / "pipeline.receipt.json"
                        packet = {
                            "schema_version": "mathcase-visitor-case-v2",
                            "title": state["title"],
                            "statement": state["claim"],
                            "formal_target": state["formalization"]["formal_target"],
                            "theorem_name": "mathcase_pipeline_claim",
                            "source": state["formalization"]["lean_source"],
                            "filename": "PipelineClaim.lean",
                        }
                        packet_path.write_text(json.dumps(packet, ensure_ascii=False) + "\n", encoding="utf-8")
                        command = [sys.executable, "-B", str(root / "scripts" / "check_visitor_case.py"),
                                   "--case-packet", str(packet_path), "--receipt", str(receipt_path)]
                        if args.lake_project is not None:
                            command.extend(["--lake-project", str(args.lake_project)])
                        completed = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=135)
                        if receipt_path.exists():
                            checked = json.loads(receipt_path.read_text(encoding="utf-8"))
                        else:
                            checked = {
                                "status": "toolchain_error" if completed.returncode == 2 else "checker_failed",
                                "exit_code": completed.returncode,
                                "stdout": completed.stdout,
                                "stderr": completed.stderr,
                            }
                        raw_status = checked.get("status")
                        diagnostic = str(checked.get("stdout", "")) + "\n" + str(checked.get("stderr", ""))
                        if raw_status == "target_rejected" and "unknown module prefix 'Mathlib'" in diagnostic:
                            checked["raw_status"] = raw_status
                            checked["status"] = "TOOLCHAIN_UNAVAILABLE"
                            checked["boundary_note"] = "The pinned Lean executable is installed, but Mathlib is not available in the prepared project. No proof rejection was inferred."
                        result["data"]["lean_check"] = {
                            "status": checked.get("status", "unknown"),
                            "exit_code": checked.get("exit_code"),
                            "receipt": checked,
                            "command": command,
                            "note": "No provider call or network bootstrap was used; the checker only uses an already installed pinned toolchain/project.",
                        }
        elif args.command == "status":
            if bool(args.pipeline_id) == bool(args.checkpoint_file):
                raise projection.ConnectRefusal(
                    "PIPELINE_INPUT_INVALID",
                    "Supply exactly one pipeline_id or --checkpoint-file.",
                )
            checkpoint = _load_checkpoint(args.checkpoint_file) if args.checkpoint_file else None
            result = pipeline.pipeline_status(args.pipeline_id, checkpoint)
        else:
            if bool(args.pipeline_id) == bool(args.checkpoint_file):
                raise projection.ConnectRefusal(
                    "PIPELINE_INPUT_INVALID",
                    "Supply exactly one pipeline_id or --checkpoint-file.",
                )
            checkpoint = _load_checkpoint(args.checkpoint_file) if args.checkpoint_file else None
            result = pipeline.continue_pipeline(args.pipeline_id, args.action, args.note, args.revision, checkpoint, args.role)
    except projection.ConnectRefusal as error:
        encoded = json.dumps({"contract": projection.CONTRACT, **error.as_dict()}, separators=(",", ":")) + "\n"
        print(encoded, end="")
        return 2
    encoded = json.dumps(result, ensure_ascii=True, indent=2) + "\n"
    try:
        _write_output(getattr(args, "output", None), encoded)
    except projection.ConnectRefusal as error:
        print(json.dumps({"contract": projection.CONTRACT, **error.as_dict()}, separators=(",", ":")))
        return 2
    print(encoded, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

