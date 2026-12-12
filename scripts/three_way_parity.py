#!/usr/bin/env python3
"""Compare the same plain questions across source, the browser board, and MCP.

This is a manual release check, not a scheduled job.  The source package owns
the answer sentence; the board and host must return that same sentence,
verdict, and receipt digest.  With ``--site-root`` the script serves a local
Pages checkout and injects the requested source checkout into its browser
engine.  Without it, ``--site-url`` is exercised as-is.
"""

from __future__ import annotations

import argparse
import contextlib
import functools
import http.server
import json
import os
from pathlib import Path
import sys
import time
from threading import Thread
from typing import Any, Iterator
from urllib.request import Request, urlopen
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
UNMATCHED_BOARD_QUESTIONS = (
    "hello",
    "asdf qwer",
    "What is the meaning of life?",
    "I need 3 kits of 12 pens for my class, how many pens?",
)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _load_contract(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("questions")
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{path} has no questions")
    return [row for row in rows if isinstance(row, dict) and isinstance(row.get("question"), str)]


def _projection(data: dict[str, Any]) -> dict[str, Any]:
    receipt = data.get("receipt")
    if not isinstance(receipt, dict):
        receipt = None
    return {
        "answer_sentence": data.get("answer_sentence"),
        "verdict": receipt.get("verdict") if receipt else None,
        "receipt_sha256": data.get("receipt_sha256") or (receipt or {}).get("receipt_sha256"),
        "status": data.get("status"),
    }


def _source_rows(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    from mathcase.connect import catalog
    from mathcase.connect.fraction_server import mathcase_plain_question

    observed: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    for row in rows:
        data = mathcase_plain_question(row["question"])["data"]
        projection = _projection(data)
        projection["question"] = row["question"]
        observed.append(projection)
        receipt = data.get("receipt")
        if isinstance(receipt, dict) and receipt.get("receipt_sha256"):
            replay = catalog.replay(receipt)
            replay_data = replay.get("data", replay)
            if replay_data.get("verdict") != "RECEIPT_VERIFIED":
                raise RuntimeError(f"source receipt did not replay: {row['question']}")
            receipts.append(receipt)
    return observed, receipts


def _replay_sample(receipts: list[dict[str, Any]], first: int = 5) -> list[dict[str, Any]]:
    """The first few receipts plus one per receipt family, so each family is replayed on the host.

    A fixed prefix of the question list missed every one of the 28 rows whose
    receipts differed once; a family here is a receipt schema.
    """
    chosen = list(receipts[:first])
    seen = {receipt.get("schema") for receipt in chosen}
    for receipt in receipts[first:]:
        if receipt.get("schema") not in seen:
            seen.add(receipt.get("schema"))
            chosen.append(receipt)
    return chosen


def _json_rpc(endpoint: str, name: str, arguments: dict[str, Any], request_id: int) -> dict[str, Any]:
    body = json.dumps({
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }).encode("utf-8")
    request = Request(endpoint, data=body, headers={
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    })
    with urlopen(request, timeout=180) as response:
        raw = response.read().decode("utf-8")
    data_lines = [line[6:] for line in raw.splitlines() if line.startswith("data: ")]
    return json.loads(data_lines[-1] if data_lines else raw)


def _structured(response: dict[str, Any]) -> dict[str, Any]:
    result = response.get("result", response)
    if result.get("isError"):
        raise RuntimeError(json.dumps(result, sort_keys=True))
    content = result.get("structuredContent")
    if isinstance(content, dict):
        return content
    blocks = result.get("content")
    if isinstance(blocks, list):
        text = next((block.get("text") for block in blocks if isinstance(block, dict) and block.get("type") == "text"), "")
        if text:
            return json.loads(text)
    raise RuntimeError(f"MCP response has no structured content: {response!r}")


def _host_rows(endpoint: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    observed: list[dict[str, Any]] = []
    for request_id, row in enumerate(rows, start=1):
        data = _structured(_json_rpc(endpoint, "mathcase_plain_question", {"claim": row["question"]}, request_id)).get("data", {})
        projection = _projection(data)
        projection["question"] = row["question"]
        observed.append(projection)
    return observed


class _SiteHandler(http.server.SimpleHTTPRequestHandler):
    site_root: Path
    source_root: Path | None = None

    def translate_path(self, path: str) -> str:
        path = urlsplit(path).path
        if path.startswith("/browser-source/") and self.source_root is not None:
            source_root = self.source_root.resolve()
            candidate = (source_root / Path(path.removeprefix("/browser-source/"))).resolve()
            try:
                candidate.relative_to(source_root)
            except ValueError:
                return str(source_root / "__mathcase_path_outside_source_root__")
            return str(candidate)
        return super().translate_path(path)

    def log_message(self, *_args: object) -> None:
        return


@contextlib.contextmanager
def _serve_site(site_root: Path, source_root: Path | None) -> Iterator[str]:
    _SiteHandler.site_root = site_root
    _SiteHandler.source_root = source_root
    handler = functools.partial(_SiteHandler, directory=str(site_root))
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def _site_rows(origin: str, source_root: Path | None, rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright is required for the board half of this check") from exc

    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="chrome")
        except Exception:
            # Public runners do not all ship Google Chrome. Playwright's
            # pinned Chromium is the same browser engine for this check.
            browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        page = context.new_page()
        console_errors: list[str] = []
        page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
        page.on("pageerror", lambda error: console_errors.append(str(error)))
        if source_root is not None:
            page.add_init_script(
                "window.MATHCASE_BROWSER_SOURCE_ROOT = " + json.dumps(origin + "/browser-source") + ";"
                "window.MATHCASE_BROWSER_SOURCE_REVISION = " + json.dumps("local-" + source_root.name) + ";"
            )
        page.goto(origin.rstrip("/") + "/mathcase/visitor/#board", wait_until="load")
        page.evaluate("localStorage.clear(); sessionStorage.clear();")
        page.reload(wait_until="load")
        observed: list[dict[str, Any]] = []
        for row in rows:
            question = row["question"]
            page.locator("#pipeline-claim").fill(question)
            page.locator("#pipeline-run").click()
            page.wait_for_function(
                "(question) => window.__MATHCASE_LAST_PIPELINE && window.__MATHCASE_LAST_PIPELINE.claim === question && window.__MATHCASE_LAST_PIPELINE.status !== 'LOADING'",
                arg=question,
                timeout=180_000,
            )
            state = page.evaluate("window.__MATHCASE_LAST_PIPELINE")
            formalization = state.get("formalization") if isinstance(state, dict) else {}
            native = formalization.get("native_receipt") if isinstance(formalization, dict) else {}
            observed.append({
                "question": question,
                "answer_sentence": page.locator("#pipeline-answer-headline").inner_text().strip(),
                "verdict": native.get("verdict") if isinstance(native, dict) else None,
                "receipt_sha256": state.get("receiptSha256") or (native.get("receipt_sha256") if isinstance(native, dict) else None),
                "status": state.get("status") if isinstance(state, dict) else None,
            })
        for question in UNMATCHED_BOARD_QUESTIONS:
            page.locator("#pipeline-claim").fill(question)
            page.locator("#pipeline-run").click()
            page.wait_for_function(
                "(question) => window.__MATHCASE_LAST_PIPELINE && window.__MATHCASE_LAST_PIPELINE.claim === question && window.__MATHCASE_LAST_PIPELINE.status !== 'LOADING'",
                arg=question,
                timeout=180_000,
            )
            heading = page.locator("#pipeline-result h3").inner_text().strip()
            if heading != "I can't check this one yet":
                raise RuntimeError(f"unmatched board question was not declined with the expected heading: {question!r}: {heading!r}")
        context.close()
        browser.close()
        return observed, console_errors


def _compare(source: list[dict[str, Any]], board: list[dict[str, Any]], host: list[dict[str, Any]]) -> list[dict[str, Any]]:
    table: list[dict[str, Any]] = []
    for index, (source_row, board_row, host_row) in enumerate(zip(source, board, host), start=1):
        keys = ("answer_sentence", "verdict", "receipt_sha256")
        equal = all(source_row.get(key) == board_row.get(key) == host_row.get(key) for key in keys)
        table.append({
            "number": index,
            "question": source_row["question"],
            "answer_sentence": source_row.get("answer_sentence"),
            "verdict": source_row.get("verdict"),
            "receipt_sha256": source_row.get("receipt_sha256"),
            "board_answer_sentence": board_row.get("answer_sentence"),
            "board_verdict": board_row.get("verdict"),
            "board_receipt_sha256": board_row.get("receipt_sha256"),
            "host_answer_sentence": host_row.get("answer_sentence"),
            "host_verdict": host_row.get("verdict"),
            "host_receipt_sha256": host_row.get("receipt_sha256"),
            "same_on_source_board_host": equal,
        })
    return table


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-url", default=os.environ.get("MATHCASE_SITE_URL"))
    parser.add_argument("--site-root", type=Path, help="serve this Pages checkout instead of --site-url")
    parser.add_argument("--source-root", type=Path, help="inject this MathCase checkout into a local board")
    parser.add_argument("--host-url", default=os.environ.get("MATHCASE_HOST_ENDPOINT"), required=False)
    parser.add_argument("--contract", type=Path, default=ROOT / "config" / "plain_question_contract.json")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.site_root is None and not args.site_url:
        parser.error("--site-url or --site-root is required")
    if not args.host_url:
        parser.error("--host-url is required")
    rows = _load_contract(args.contract.resolve())
    source_rows, receipts = _source_rows(rows)

    with _serve_site(args.site_root.resolve(), args.source_root.resolve() if args.source_root else None) if args.site_root else contextlib.nullcontext(args.site_url.rstrip("/")) as origin:
        board_rows, console_errors = _site_rows(origin, args.source_root.resolve() if args.source_root else None, rows)
    host_rows = _host_rows(args.host_url, rows)
    table = _compare(source_rows, board_rows, host_rows)
    differences = [row for row in table if not row["same_on_source_board_host"]]

    replay_rows: list[dict[str, Any]] = []
    for request_id, receipt in enumerate(_replay_sample(receipts), start=10_001):
        host = _structured(_json_rpc(args.host_url, "mathcase_replay", {"packet": receipt}, request_id)).get("data", {})
        replay_rows.append({
            "receipt_sha256": receipt["receipt_sha256"],
            "source_replay": "RECEIPT_VERIFIED",
            "host_replay": host.get("verdict"),
            "same": host.get("verdict") == "RECEIPT_VERIFIED",
        })
    output = {
        "schema": "mathcase-three-way-parity-v1",
        "question_count": len(table),
        "same_count": len(table) - len(differences),
        "difference_count": len(differences),
        "console_error_count": len(console_errors),
        "rows": table,
        "receipt_replays": replay_rows,
    }
    if args.out:
        args.out.write_text(json.dumps(output, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print("# source / board / host parity")
    print("| # | Question | Answer sentence | Verdict | Receipt | Same |")
    print("|---:|---|---|---|---|:---:|")
    for row in table:
        answer = str(row["answer_sentence"]).replace("|", "\\|")
        print(f"| {row['number']} | {row['question']} | {answer} | {row['verdict'] or '—'} | {row['receipt_sha256'] or '—'} | {'yes' if row['same_on_source_board_host'] else 'NO'} |")
    print(json.dumps({
        "questions": len(table),
        "same_on_all_three": len(table) - len(differences),
        "differences": len(differences),
        "console_errors": len(console_errors),
        "receipt_replays": replay_rows,
        "out": str(args.out) if args.out else None,
    }, indent=2))
    return 0 if not differences and not console_errors and all(row["same"] for row in replay_rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
