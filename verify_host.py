"""Check the published core tools and both board receipt fingerprints over HTTP."""

import argparse
import base64
import json
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def check_endpoint(endpoint, host=None):
    url = urlsplit(endpoint)
    if url.scheme != "https" and not (url.scheme == "http" and url.hostname in {"127.0.0.1", "localhost"}):
        raise ValueError("Use an HTTPS endpoint or a loopback URL")
    if host and url.hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("Host simulation is for loopback tests")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": "2025-11-25",
    }
    if host:
        headers.update({"Host": host, "Origin": "https://" + host})

    def send(method, params, request_id=None):
        body = {"jsonrpc": "2.0", "method": method, "params": params}
        if request_id is not None:
            body["id"] = request_id
        request = Request(endpoint, data=json.dumps(body).encode(), headers=headers)
        with urlopen(request, timeout=120) as response:
            payload = response.read()
        if request_id is not None:
            message = json.loads(payload)
            if message.get("id") != request_id or "result" not in message:
                raise ValueError(f"{method} failed: {message}")
            return message["result"]

    init = send("initialize", {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "mathcase-host-check", "version": "1"},
    }, 1)
    headers["MCP-Protocol-Version"] = init["protocolVersion"]
    send("notifications/initialized", {})
    names = sorted(tool["name"] for tool in send("tools/list", {}, 2)["tools"])
    core = {"mathcase_check_fraction", "mathcase_find_fraction_case", "mathcase_get_fraction_evidence",
            "mathcase_start_pipeline", "mathcase_continue_pipeline", "mathcase_pipeline_status"}
    if not core.issubset(names):
        raise ValueError(f"Missing core tools: {core.difference(names)}")
    checks = []
    for index, (den, verdict, left, right, digest) in enumerate([
        ("6575160", "IDENTITY_VERIFIED", "2202941606400", "2202941606400",
         "894e5a10a1ed91898bc6fd0f58e24e5449fc275e55a079f7039586ad68495b02"),
        ("6575161", "IDENTITY_FALSE", "2202941941440", "2202941941438",
         "2fb1e2e1bf58a9444de7b98c7bd85d1eef50537a0413dd288581769f10bc516e"),
    ], 3):
        args = {"n": "157", "denominators": ["40", "2094", den]}
        answer = send("tools/call", {"name": "mathcase_check_fraction", "arguments": args}, index)
        data = answer["structuredContent"]["data"]
        board = data["board_url"]
        board_parts = urlsplit(board)
        if (board_parts.scheme, board_parts.netloc, board_parts.path) != (
            "https", "darthceltic.github.io", "/mathcase/visitor/"
        ) or not board_parts.fragment.startswith("fraction-receipt="):
            raise ValueError("Unexpected board destination")
        fragment = board_parts.fragment.removeprefix("fraction-receipt=")
        decoded = json.loads(base64.urlsafe_b64decode(fragment + "=" * (-len(fragment) % 4)))
        if (data["cross_products"] != {"left": left, "right": right} or data["verdict"] != verdict
                or data["receipt"]["receipt_sha256"] != digest or decoded["receipt_sha256"] != digest
                or decoded["verdict"] != verdict or decoded["denominators"] != args["denominators"]):
            raise ValueError("Fraction result or board fingerprint mismatch")
        checks.append({"verdict": verdict, "board_url": board, "receipt_sha256": digest})
    return {"server": init["serverInfo"], "tools": names, "checks": checks, "endpoint": endpoint,
            "simulated_host": host}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("endpoint")
    parser.add_argument("--simulate-host", help="Use an assigned-host analogue on loopback")
    options = parser.parse_args()
    print(json.dumps(check_endpoint(options.endpoint, options.simulate_host), indent=2))
