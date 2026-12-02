"""Check the twelve-tool MathCase deployment. Requires only Python 3.11+."""

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import http.client
import itertools
import json
import sys
from time import monotonic
from urllib.parse import urlsplit

PROTOCOL = "2025-11-25"
TOOLS = {
    "find_fraction_case",
    "get_fraction_evidence",
    "check_fraction",
    "start_pipeline",
    "continue_pipeline",
    "pipeline_status",
    "find_midpoint_case",
    "get_midpoint_evidence",
    "check_midpoint",
    "check_arithmetic",
    "verify_arithmetic_receipt",
    "verify_case",
}


def expect(label, actual, wanted):
    if actual != wanted:
        raise ValueError(f"{label}: expected {wanted!r}, received {actual!r}")


def request(url, method, path, body=None, headers=None):
    transport = (
        http.client.HTTPSConnection
        if url.scheme == "https"
        else http.client.HTTPConnection
    )
    connection = transport(url.hostname, url.port, timeout=120)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        payload = response.read(262145)
        if len(payload) > 262144:
            raise ValueError(f"Response exceeds 256 KiB for {method} {path}")
        return response.status, payload, response.getheader("X-Request-ID")
    finally:
        connection.close()


def verify(target, receipt, allow_loopback):
    url = urlsplit(target)
    loopback = url.scheme == "http" and url.hostname in {
        "localhost",
        "127.0.0.1",
        "::1",
    }
    if url.scheme != "https" and not (allow_loopback and loopback):
        raise ValueError("Supply the HTTPS service origin or its /mcp URL")
    if (
        not url.hostname
        or url.path.rstrip("/") not in ("", "/mcp")
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise ValueError(
            "The URL must contain just a hostname, optional port, and optional /mcp path"
        )
    origin = f"{url.scheme}://{url.netloc}"
    receipt["endpoint"] = origin + "/mcp"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": PROTOCOL,
    }
    serial = itertools.count(1)
    called = set()

    def rpc(method, params, notification=False):
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notification:
            message["id"] = next(serial)
        label = params.get("name", method)
        start = monotonic()
        status, raw, request_id = request(
            url, "POST", "/mcp", json.dumps(message), headers
        )
        receipt["requests"].append(
            {
                "method": label,
                "http": status,
                "request_id": request_id,
                "elapsed_ms": round(1000 * (monotonic() - start)),
            }
        )
        expect(label, status, 202 if notification else 200)
        if notification:
            return
        answer = json.loads(raw)
        expect(label + " reply ID", answer.get("id"), message["id"])
        if "result" not in answer:
            raise ValueError(f"{label} returned a protocol error")
        return answer["result"]

    def tool(name, **args):
        result = rpc("tools/call", {"name": "mathcase_" + name, "arguments": args})
        expect(name + " protocol error", result.get("isError", False), False)
        called.add(name)
        return result["structuredContent"]

    status, raw, _ = request(url, "GET", "/healthz")
    expect("health", status, 200)
    expect("health payload", json.loads(raw), {"status": "ok"})
    init = rpc(
        "initialize",
        {
            "protocolVersion": PROTOCOL,
            "capabilities": {},
            "clientInfo": {"name": "mathcase-public-preview-check", "version": "1"},
        },
    )
    expect("negotiated protocol", init["protocolVersion"], PROTOCOL)
    receipt["server"] = init["serverInfo"]
    receipt["protocol"] = init["protocolVersion"]
    rpc("notifications/initialized", {}, True)
    listed = rpc("tools/list", {})["tools"]
    expect(
        "complete discovery",
        sorted(t["name"] for t in listed),
        sorted("mathcase_" + n for n in TOOLS),
    )
    for t in listed:
        expect(
            t["name"] + " output schema",
            t.get("outputSchema", {}).get("type"),
            "object",
        )
    receipt["tool_names"] = sorted(t["name"] for t in listed)

    def check_board(data, route, fragment, digest):
        link = urlsplit(data["board_url"])
        expect(
            "board URL",
            (link.scheme, link.netloc, link.path, link.query),
            ("https", "darthceltic.github.io", route, ""),
        )
        field, sep, encoded = link.fragment.partition("=")
        expect("board fragment", (field, sep), (fragment, "="))
        decoded = json.loads(
            base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        )
        expect("decoded board receipt", decoded, data["receipt"])
        expect("board fingerprint", decoded["receipt_sha256"], digest)
        receipt["boards"].append(
            {
                "status": data.get("verdict", data.get("status")),
                "board_url": data["board_url"],
                "receipt_sha256": digest,
            }
        )

    case = tool(
        "find_fraction_case", question="Can 4/157 be expressed as three unit fractions?"
    )["data"]["matches"][0]["case_id"]
    expect(
        "fraction evidence",
        tool("get_fraction_evidence", case_id=case)["data"]["case_id"],
        "egyptian-fractions",
    )
    for denominator, verdict, left, right, digest in [
        (
            "6575160",
            "IDENTITY_VERIFIED",
            "2202941606400",
            "2202941606400",
            "894e5a10a1ed91898bc6fd0f58e24e5449fc275e55a079f7039586ad68495b02",
        ),
        (
            "6575161",
            "IDENTITY_FALSE",
            "2202941941440",
            "2202941941438",
            "2fb1e2e1bf58a9444de7b98c7bd85d1eef50537a0413dd288581769f10bc516e",
        ),
    ]:
        data = tool(
            "check_fraction", n="157", denominators=["40", "2094", denominator]
        )["data"]
        expect("fraction verdict", data["verdict"], verdict)
        expect("cross-products", data["cross_products"], {"left": left, "right": right})
        check_board(data, "/mathcase/visitor/", "fraction-receipt", digest)

    run = tool("start_pipeline", claim="2 + 2 = 4")["data"]["pipeline"]
    expect(
        "candidate precheck",
        run["formalization"]["deterministic_verdict"],
        "DETERMINISTIC_CHECKED_TRUE",
    )
    next_step = tool(
        "continue_pipeline",
        pipeline_id=run["pipeline_id"],
        action="add_result",
        note="Public replay checked this example.",
    )
    expect(
        "pipeline continuation",
        next_step["data"]["pipeline"]["status"],
        "USER_RESULT_ATTACHED",
    )
    expect(
        "pipeline status",
        tool("pipeline_status", pipeline_id=run["pipeline_id"]),
        next_step,
    )
    receipt["pipeline_receipt"] = next_step["data"]["pipeline"]["receipt"]

    case = tool(
        "find_midpoint_case", question="Check the midpoint of a right triangle"
    )["data"]["matches"][0]["case_id"]
    expect(
        "midpoint evidence",
        tool("get_midpoint_evidence", case_id=case)["data"]["case_id"],
        "right-triangle-midpoint",
    )
    tri = tool("check_midpoint", A=[0, 0], B=[1, 0], C=[0, 2])["data"]
    expect("midpoint verdict", tri["status"], "RIGHT_ANGLE_EQUAL_DISTANCES")
    check_board(
        tri,
        "/mathcase/visitor/midpoint.html",
        "midpoint-receipt",
        "22b1ddfa8bea62d22b332ff8f33e6704816812a2a8463ca888f9afd467239bcf",
    )
    expect(
        "changed angle",
        tool("check_midpoint", A=[0, 0], B=[1, 0], C=[1, 2])["data"]["status"],
        "NOT_RIGHT_ANGLE",
    )

    exact = tool("check_arithmetic", claim="(7/12 + 5/18) * 36 = 31")["data"]
    expect(
        "true arithmetic",
        (exact["verdict"], exact["receipt"]["left"], exact["receipt"]["right"]),
        ("ARITHMETIC_TRUE", "31", "31"),
    )
    expect(
        "false arithmetic",
        tool("check_arithmetic", claim="(7/12 + 5/18) * 36 = 32")["data"]["verdict"],
        "ARITHMETIC_FALSE",
    )
    expect(
        "zero denominator",
        tool("check_arithmetic", claim="1/0 = 0").get("code"),
        "ARITHMETIC_DIVISION_BY_ZERO",
    )
    saved = exact["receipt"]
    core = {k: v for k, v in saved.items() if k != "receipt_sha256"}
    expected_hash = hashlib.sha256(
        json.dumps(core, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    expect("arithmetic digest", saved["receipt_sha256"], expected_hash)
    expect(
        "valid arithmetic receipt",
        tool("verify_arithmetic_receipt", receipt=saved)["data"]["verdict"],
        "RECEIPT_VERIFIED",
    )
    expect(
        "altered arithmetic receipt",
        tool("verify_arithmetic_receipt", receipt={**saved, "right": "32"}).get("code"),
        "ARITHMETIC_RECEIPT_MISMATCH",
    )
    receipt["arithmetic_receipt"] = saved

    # Fixed expectations match the public exact-case-v1 fixtures, so the
    # deployment cannot supply both sides of its own comparison.
    receipt["case_replays"] = []
    for case_id, inputs, verdict, native_hash, checker_hash in (
        (
            "egyptian-fractions", {"n": "157", "denominators": ["40", "2094", "6575160"]},
            "IDENTITY_VERIFIED", "894e5a10a1ed91898bc6fd0f58e24e5449fc275e55a079f7039586ad68495b02",
            "866c7b1996d66597bd0521aa9209670d511cff8efa12af0a123c4eb7b3cf50d6",
        ),
        (
            "right-triangle-midpoint", {"A": [0, 0], "B": [1, 0], "C": [1, 2]},
            "NOT_RIGHT_ANGLE", "8f8b5c37d01b9fecec12be161006584fc8846c6d4fd009bae12e1beef3da8277",
            "bee4c44387cbf5e16b6d6fff7e61f5e36e2d74481f254f7475f47bb7e519ad1c",
        ),
    ):
        expected = {"verdict": verdict, "receipt_sha256": native_hash, "checker_sha256": checker_hash}
        packet = {"schema": "mathcase-exact-case-v1", "case_id": case_id, "input": inputs, "expected": expected}
        canonical = json.dumps(packet, separators=(",", ":"), sort_keys=True).encode()
        case_hash = hashlib.sha256(canonical).hexdigest()
        data = tool("verify_case", packet=packet)["data"]
        expect("case replay", (data["status"], data["case_id"], data["verdict"]), ("REPLAY_MATCH", case_id, verdict))
        expect("case fingerprint", data["case_sha256"], case_hash)
        expect("checker fingerprint", data["checker"]["sha256"], checker_hash)
        expect("native receipt", data["receipt"]["receipt_sha256"], native_hash)
        damaged = {**packet, "expected": {**expected, "receipt_sha256": "0" * 64}}
        rejection = tool("verify_case", packet=damaged)
        expect("altered case refusal", rejection.get("code"), "CASE_REPLAY_MISMATCH")
        receipt["case_replays"].append({
            "case_id": case_id, "verdict": verdict, "case_sha256": case_hash,
            "receipt_sha256": native_hash, "altered_receipt_code": rejection["code"],
        })

    expect("called tools", sorted(called), sorted(TOOLS))

    status, _, _ = request(url, "GET", "/diagnostics")
    receipt["unauthenticated_diagnostics_http"] = status
    expect("operator diagnostics gate", status, 401)
    pages = {}
    for board in receipt["boards"]:
        link = urlsplit(board["board_url"])
        if link.path not in pages:
            status, _, _ = request(link, "HEAD", link.path)
            expect("board page " + link.path, status, 200)
            pages[link.path] = status
    receipt["board_pages_http"] = pages
    receipt["status"] = (
        "PASS_LOOPBACK_TWELVE" if loopback else "PASS_PUBLIC_HTTPS_TWELVE"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("endpoint", help="Assigned HTTPS origin or /mcp URL")
    parser.add_argument(
        "--allow-loopback",
        action="store_true",
        help="Permit HTTP on loopback for local preflight",
    )
    args = parser.parse_args()
    receipt = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "status": "FAIL",
        "requests": [],
        "boards": [],
    }
    try:
        verify(args.endpoint, receipt, args.allow_loopback)
    except (
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        OSError,
        http.client.HTTPException,
    ) as error:
        receipt["error"] = f"{type(error).__name__}: {error}"
    print(json.dumps(receipt, indent=2))
    return 1 if receipt["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
