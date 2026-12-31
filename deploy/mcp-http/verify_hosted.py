"""Verify a pinned release or integrated build of the MathCase HTTP service."""

import argparse
import base64
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import http.client
import itertools
import json
from pathlib import Path
import re
import sys
from time import monotonic, sleep
from urllib.parse import urlsplit

PROTOCOL = "2025-11-25"
MAX_RESPONSE_BYTES = 262_144
CANDIDATE_RESPONSE_BYTES = 1_048_576
CURRENT_CATALOG_RESPONSE_BYTES = 1_048_576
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
CATALOG = {"find_case", "get_evidence", "check_case", "replay"}
CATALOG_SURFACE = CATALOG | {
    "get_coverage", "plain_question", "start_pipeline", "continue_pipeline",
    "pipeline_status", "check_fraction", "check_math",
}
LINEAR = "linear-integer-implication"
ARITHMETIC = "rational-arithmetic"
R0B = "r0b-nat-add-assoc-v1"
SOURCE_ROOT = Path(__file__).resolve().parents[2]

# Reply budgets, in bytes on the wire (the JSON-RPC body as sent). The size
# test, this script and the six-hourly host check all read these names.
FIND_CASE_WIRE_BUDGET = 16_000
TOOLS_LIST_WIRE_BUDGET = 26_000
# A pipeline reply grows by its event history as a session goes on: the start
# reply (and a fresh status reply) is capped, and each later reply may be at
# most PIPELINE_STEP_GROWTH bytes larger than the one before it.
PIPELINE_START_BUDGET = 26_000
PIPELINE_STEP_GROWTH = 1_500
CALL_SECONDS_BUDGET = 5
# A registered package's own checker may take longer than a plain call; it still has a limit.
PACKAGE_RUN_SECONDS_BUDGET = 120
FIND_CASE_QUESTIONS = ("", "fraction", "Is 91 prime?", "prove", "Collatz", "case", " ".join(["the"] * 20))
PIPELINE_WALKS = (
    ("What is 1/2 + 1/3?", (
        ("accept_formalization", {}), ("run_check", {}), ("request_explanation", {}),
    )),
    ("Is every even number greater than 2 the sum of two primes?", (
        ("request_explanation", {}),
        ("add_result", {"note": "A reader's note on the explanation."}),
        ("report_issue", {"note": "A reader's question about the wording."}),
    )),
)


def source_version():
    """Read the release version from the source tree used to build the image."""
    source = (SOURCE_ROOT / "mathcase" / "connect" / "fraction_server.py").read_text(encoding="utf-8")
    for line in source.splitlines():
        if line.startswith("VERSION = "):
            return json.loads(line.partition("=")[2].strip())
    raise ValueError("mathcase/connect/fraction_server.py has no VERSION constant")


CURRENT_RELEASE = source_version()
RELEASES = {"1.2.0", "1.3.0", "1.3.1", "1.3.2", "1.4.0", CURRENT_RELEASE}
PROFILES = ("released", "integrated", "legacy", "candidate")
BASE_VERDICTS = {
    "egyptian-fractions": "IDENTITY_VERIFIED",
    "right-triangle-midpoint": "RIGHT_ANGLE_EQUAL_DISTANCES",
    "rational-arithmetic": "ARITHMETIC_TRUE",
    LINEAR: "TRUE",
}
INTEGRATED_VERDICTS = {
    "finite-binomial-probability": "PROBABILITY_VERIFIED",
    "polynomial-derivative": "DERIVATIVE_VERIFIED",
    "orbital-escape-speed-squared": "MODEL_RELATION_VERIFIED",
}
CANDIDATE_VERDICTS = {
    "integer-primality-factorization": "COMPOSITE",
    "quadratic-rational-roots": "EXACT_RATIONAL_SOLUTIONS",
}


def expect(label, actual, wanted):
    if actual != wanted:
        raise ValueError(f"{label}: expected {wanted!r}, received {actual!r}")


def check_question_contract(tool, path):
    """Compare the plain-question wire surface with the checked-in contract."""
    contract = json.loads(Path(path).read_text(encoding="utf-8"))
    expect("question contract schema", contract.get("schema"), "mathcase-question-contract-v1")
    rows = contract.get("questions")
    if not isinstance(rows, list) or not rows:
        raise ValueError("question contract must contain a non-empty questions list")
    named = set()
    for row in rows:
        question = row.get("question")
        if not isinstance(question, str) or not question:
            raise ValueError("question contract contains an invalid question")
        data = tool("plain_question", claim=question)["data"]
        expect(f"plain answer {question}", data.get("answer_sentence"), row["answer_sentence"])
        expect(f"plain status {question}", data.get("status"), row["status"])
        observed = (data.get("receipt") or {}).get("verdict")
        expect(f"plain verdict {question}", observed, row.get("verdict"))
        named |= named_case_ids(row["answer_sentence"])
    return {"schema": contract["schema"], "question_count": len(rows), "named_case_ids": sorted(named)}


AUDIT_CASE = "riemann-source-audit-v1"
# The questions a first visitor tries: a Mersenne number in notation, the same number in digits, a prime near
# 2^255, and a prime count above the exact limit. Each is answered, and each receipt must replay.
FLAGSHIP_QUESTIONS = (
    "Is 2^127 - 1 prime?",
    "Is 170141183460469231731687303715884105727 prime?",
    "Is 2^255 - 19 prime?",
    "How many primes are below 10^100?",
)
CASE_ID_IN_TEXT = re.compile(r"\b[a-z][a-z0-9]*(?:-[a-z0-9]+)*-v[0-9]+\b")


def named_case_ids(sentence):
    """Registered case ids that an answer sentence points the reader to."""
    return set(CASE_ID_IN_TEXT.findall(sentence)) if isinstance(sentence, str) else set()


def check_named_case_runs(tool, case_id):
    """Run the case an answer names and require a pass, so that a pointer in a sentence never leads to a broken page."""
    evidence = tool("get_evidence", case_id=case_id)
    expect(f"named case {case_id} has evidence", "data" in evidence, True)
    inputs = evidence["data"].get("example_input")
    if not isinstance(inputs, dict):
        inputs = {"action": "run"}
    result = tool("check_case", _budget=PACKAGE_RUN_SECONDS_BUDGET, case_id=case_id, inputs=inputs)
    expect(f"named case {case_id} refused", result.get("refused"), None)
    data = result["data"]
    verdict = data.get("verdict", data.get("status"))
    if data.get("status") == "PASS":
        expect(f"named case {case_id} verdict", verdict, "REGISTERED_REPLAY_PASS")
        reply = tool("replay", _budget=PACKAGE_RUN_SECONDS_BUDGET, packet=data["receipt"])
        expect(f"named case {case_id} replay refusal", reply.get("code"), None)
        replayed = reply["data"]
        expect(f"named case {case_id} replay", replayed.get("verdict", replayed.get("status")), "REGISTERED_REPLAY_MATCH")
    return {"case_id": case_id, "verdict": verdict}


def live_package_ids(tool):
    """Every registered package this deployment declares live, read from its own replay coverage pages."""
    found, offset = [], 0
    while offset is not None:
        page = tool("get_coverage", section="replays", offset=offset)["data"]
        found += [row["package_id"] for row in page["rows"] if row.get("availability") == "live"]
        offset = page.get("next_offset")
        if offset is not None and offset >= page["total"]:
            break
    return found


def check_hosted_pointers(tool, contract_ids):
    """Run every package the deployment declares live (and the Riemann source audit), ask the flagship questions, replay each receipt and run every case an answer names."""
    live = live_package_ids(tool)
    expect("the Riemann source audit is declared live", AUDIT_CASE in live, True)
    named = set(contract_ids) | set(live)
    flagships = []
    for question in FLAGSHIP_QUESTIONS:
        data = tool("plain_question", claim=question)["data"]
        expect(f"flagship status {question}", data.get("status"), "NATIVE_CHECKED")
        replayed = tool("replay", packet=data["receipt"])["data"]
        expect(f"flagship replay {question}", replayed.get("verdict"), "RECEIPT_VERIFIED")
        named |= named_case_ids(data.get("answer_sentence"))
        flagships.append({"question": question, "receipt_sha256": data["receipt"]["receipt_sha256"], "replay": replayed["verdict"]})
    runs = [check_named_case_runs(tool, case_id) for case_id in sorted(named)]
    expect("the Riemann source audit runs", AUDIT_CASE in {row["case_id"] for row in runs}, True)
    expect("every live package passes", [row["case_id"] for row in runs if row["verdict"] != "REGISTERED_REPLAY_PASS" and row["case_id"] in live], [])
    return {"flagships": flagships, "live_packages": sorted(live), "named_cases_run": runs}


def check_structured_contract(tool, path):
    """Compare the exact structured-math door with its checked-in contract."""
    contract = json.loads(Path(path).read_text(encoding="utf-8"))
    expect("structured contract schema", contract.get("schema"), "mathcase-structured-question-contract-v1")
    rows = contract.get("questions")
    if not isinstance(rows, list) or len(rows) < 60:
        raise ValueError("structured contract must contain at least 60 questions")
    counts = {"checked": 0, "refused": 0}
    for index, row in enumerate(rows):
        kind = row.get("kind")
        problem = row.get("problem")
        answer = row.get("answer")
        expected = row.get("expected")
        if not isinstance(kind, str) or not isinstance(problem, str) or not isinstance(answer, str):
            raise ValueError(f"structured row {index} has invalid formal inputs")
        if not isinstance(expected, dict):
            raise ValueError(f"structured row {index} has no expected verdict or refusal")
        observed = tool("check_math", kind=kind, problem=problem, answer=answer)
        if "verdict" in expected:
            data = observed.get("data")
            if not isinstance(data, dict):
                raise ValueError(f"structured row {index} returned no data")
            expect(f"structured verdict {index}", data.get("verdict"), expected["verdict"])
            receipt = data.get("receipt")
            if not isinstance(receipt, dict):
                raise ValueError(f"structured row {index} returned no receipt")
            replayed = tool("replay", packet=receipt)
            expect(f"structured replay {index}", replayed.get("data", {}).get("verdict"), "RECEIPT_VERIFIED")
            counts["checked"] += 1
        else:
            expect(f"structured refusal {index}", observed.get("refused"), True)
            expect(f"structured refusal code {index}", observed.get("code"), expected.get("code"))
            counts["refused"] += 1
    return {"schema": contract["schema"], "question_count": len(rows), "counts": counts}


# One record of each intake package and the tier it must still derive where it is served.
INTAKE_PROBES = {
    "intake-antedb-v1": ("intake:antedb:1", "partly checked"),
    "intake-equational-theories-v1": ("intake:equational-theories:1", "checked here"),
    "intake-fungrim-v1": ("intake:fungrim:188", "checked here"),
    "intake-leaps-in-bounds-v1": ("intake:leaps-in-bounds:ramsey-5-5", "as recorded"),
}


def check_intake(tool):
    """A deployment that lost the intake reader or a package must fail, not answer quietly without it."""
    state = tool("get_coverage")["data"].get("intake")
    expect("intake coverage block is present", isinstance(state, dict), True)
    expect("intake reader", state.get("reader"), "present")
    expect("rejected intake packages", state.get("packages_rejected"), {})
    expect("rejected intake records", state.get("records_rejected"), {})
    loaded = state.get("packages_loaded") or {}
    probes = {}
    for package, (case_id, tier) in sorted(INTAKE_PROBES.items()):
        expect(f"intake package {package} holds records", loaded.get(package, 0) > 0, True)
        data = tool("get_evidence", case_id=case_id).get("data") or {}
        expect(f"intake record {case_id}", data.get("tier"), tier)
        probes[case_id] = tier
    return {"coverage": state, "probes": probes}


def within(label, size, budget):
    if size > budget:
        raise ValueError(f"{label}: {size} wire bytes is over the {budget} budget")
    return size


def check_reply_budgets(tool, receipt):
    """Measure find_case and a pipeline session against the reply budgets."""
    requests = receipt["requests"]

    def wire():
        return requests[-1]["wire_bytes"]

    report = {"find_case": {}, "pipeline": []}
    for question in FIND_CASE_QUESTIONS:
        tool("find_case", **({"question": question} if question else {}))
        report["find_case"][question or "{}"] = within(f"find_case {question!r}", wire(), FIND_CASE_WIRE_BUDGET)
    for claim, steps in PIPELINE_WALKS:
        started = tool("start_pipeline", claim=claim)
        sizes = {"claim": claim, "start": within("start_pipeline", wire(), PIPELINE_START_BUDGET), "steps": []}
        pipeline_id = started["data"]["pipeline"]["pipeline_id"]
        last = sizes["start"]
        tool("pipeline_status", pipeline_id=pipeline_id)
        status = within("pipeline_status", wire(), PIPELINE_START_BUDGET)
        within("pipeline_status growth", status - last, PIPELINE_STEP_GROWTH)
        sizes["status"] = status
        last = status
        for action, extra in steps:
            answer = tool("continue_pipeline", pipeline_id=pipeline_id, action=action, **extra)
            if "data" not in answer:
                raise ValueError(f"continue_pipeline {action} was refused: {answer.get('code')}")
            size = wire()
            within(f"continue_pipeline {action} growth", size - last, PIPELINE_STEP_GROWTH)
            sizes["steps"].append({"action": action, "wire_bytes": size, "growth": size - last})
            last = size
        report["pipeline"].append(sizes)
    return report


# Where the most recent request() spent its time: the address reached and the
# milliseconds to connect, to wait for the reply headers and to read the body.
# Filled in as each phase ends, so a request that fails part-way still shows
# the phase it was in.
LAST_TIMING = {}


def request(url, method, path, body=None, headers=None, max_response_bytes=MAX_RESPONSE_BYTES):
    transport = (
        http.client.HTTPSConnection
        if url.scheme == "https"
        else http.client.HTTPConnection
    )
    LAST_TIMING.clear()
    connection = transport(url.hostname, url.port, timeout=120)
    try:
        begin = monotonic()
        connection.connect()
        connected = monotonic()
        LAST_TIMING.update(peer=connection.sock.getpeername()[0],
                           connect_ms=round(1000 * (connected - begin)))
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        replied = monotonic()
        LAST_TIMING["wait_ms"] = round(1000 * (replied - connected))
        payload = response.read(max_response_bytes + 1)
        LAST_TIMING["read_ms"] = round(1000 * (monotonic() - replied))
        if len(payload) > max_response_bytes:
            raise ValueError(f"Response exceeds {max_response_bytes} bytes for {method} {path}")
        return response.status, payload, response.getheader("X-Request-ID")
    finally:
        connection.close()


def timing_note(timing):
    """Say in words where a slow request spent its time, or nothing if unknown."""
    if not {"peer", "connect_ms", "wait_ms", "read_ms"} <= set(timing):
        return ""
    return (f" (connect {timing['connect_ms'] / 1000:.1f} s to {timing['peer']}, "
            f"reply {timing['wait_ms'] / 1000:.1f} s, body {timing['read_ms'] / 1000:.1f} s)")


def verify_icons(url, server, loopback):
    images = {
        "/mathcase-icon.png": "70c288fd9f8cfeaf2b04584c7e4640532f97f8790f86e737c897633286e4f963",
        "/favicon.ico": "ef72188e44cc92b27000f1c56c5a82e14dd6d1067a6858ea43833cf436669510",
    }
    for path, digest in images.items():
        status, data, _ = request(url, "GET", path)
        expect(path, status, 200)
        expect(path + " bytes", hashlib.sha256(data).hexdigest(), digest)
    icons = server["icons"]
    expect("server icon count", len(icons), 1)
    icon = icons[0]
    expect("icon media type", icon.get("mimeType"), "image/png")
    if loopback and icon["src"].startswith("data:image/png;base64,"):
        payload = base64.b64decode(icon["src"].partition(",")[2], validate=True)
        expect("offline icon", hashlib.sha256(payload).hexdigest(),
               "de3627e90a4fa1b16725ff999a68fb3be3b2319c5c31b79d1332d05ed8502068")
    else:
        expect("advertised icon", icon["src"], f"https://{url.netloc}/mathcase-icon.png")
    return images


def verification_profile(requested, release, loopback):
    if release not in RELEASES:
        raise ValueError(f"Unsupported verification version: {release}")
    if requested is None:
        return "integrated" if loopback and release in {"1.4.0", CURRENT_RELEASE} else "released"
    if requested not in PROFILES or (requested in {"integrated", "candidate"} and release not in {"1.4.0", CURRENT_RELEASE}):
        raise ValueError(f"Unsupported verification profile for {release}: {requested}")
    if requested == "candidate" and not loopback:
        raise ValueError("The candidate profile is loopback-only; it is not a released hosted profile.")
    return requested


def check_catalog(tool, release, profile):
    # Current builds are record-driven: verify the IDs this catalog actually
    # advertises. Historical releases retain their explicit compatibility
    # profiles below, but must not constrain the current catalog to a stale
    # count.
    if release == CURRENT_RELEASE:
        matches = tool("find_case")["data"]["matches"]
        advertised_ids = sorted(row["case_id"] for row in matches)
        if not advertised_ids or len(advertised_ids) != len(set(advertised_ids)):
            raise ValueError("current catalog must expose unique non-empty case IDs")
        return advertised_ids, None
    if profile == "integrated":
        verdicts = BASE_VERDICTS | INTEGRATED_VERDICTS
    elif profile == "candidate":
        verdicts = BASE_VERDICTS | INTEGRATED_VERDICTS | CANDIDATE_VERDICTS
    else:
        verdicts = BASE_VERDICTS
    case_ids = set(verdicts)
    matches = tool("find_case")["data"]["matches"]
    advertised_ids = sorted(row["case_id"] for row in matches)
    expect("catalog case IDs", advertised_ids, sorted(case_ids))
    return advertised_ids, verdicts


def check_catalog_counts(tool, health, case_ids):
    """/healthz and find_case give the same named counts, and typed_cases is the discovered case IDs."""
    counts = tool("find_case")["data"].get("counts")
    expect("health catalog counts", health["catalog"], counts)
    expect("health typed cases", health["catalog"]["typed_cases"], len(case_ids))
    return health["catalog"]


def check_saved_trace(data):
    """Compare the hosted goals with the checked-in receipt, without running Lean."""
    raw = (SOURCE_ROOT / "proofs/r0b/teaching-trace-v1/trace-receipt.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    expected = json.loads(raw)
    expect("R0b execution", data.get("execution_status"), "SAVED_RECORD_READ")
    expect("R0b Lean status", data.get("lean_status"), "NOT_RUN_ON_HOST")
    expect("R0b receipt digest", data.get("receipt_file_sha256"), digest)
    # Ignore JSON key order but distinguish JSON booleans, integers and strings.
    if json.dumps(data.get("trace_receipt"), sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("R0b saved trace differs from the pinned receipt")
    goals = expected["runs"]["R0bTrace.lean"]["checkpoints"]
    expect("R0b checkpoints", [row["label"] for row in goals],
           ["before-induction", "successor-before-simp", "successor-before-rewrite"])
    controls = data.get("verified_controls")
    if not isinstance(controls, dict):
        raise ValueError("R0b saved controls missing")
    expect("R0b saved replay", controls.get("saved_trace_replay"), "PASS_SAVED_R0B_TEACHING_TRACE")
    expect("R0b replay digest", controls.get("saved_trace_receipt_sha256"), digest)
    broken = controls.get("broken_control")
    if not isinstance(broken, dict) or not isinstance(broken.get("raw_diagnostic"), str):
        raise ValueError("R0b rejected rewrite diagnostic missing")
    expect("R0b failed rewrite", broken.get("error_line"), 17)
    expect("R0b rejected diagnostic", hashlib.sha256(broken["raw_diagnostic"].encode()).hexdigest(),
           expected["runs"]["R0bBroken.lean"]["error_utf8_sha256"])
    return {"receipt_sha256": digest, "checkpoints": len(goals), "lean_status": data["lean_status"]}


def catalog_replays(tool, release, profile):
    advertised_ids, verdicts = check_catalog(tool, release, profile)
    discovery = {
        row["case_id"]: row
        for row in tool("find_case")["data"].get("matches", [])
        if isinstance(row, dict) and isinstance(row.get("case_id"), str)
    }
    examples = {}
    results = {}
    for case_id in advertised_ids:
        evidence = tool("get_evidence", case_id=case_id)
        data = evidence.get("data")
        if evidence.get("refused") or not isinstance(data, dict):
            raise ValueError(f"catalog evidence unavailable for {case_id}: {evidence.get('code')}")
        expect("catalog evidence identity", data.get("case_id"), case_id)
        if case_id == R0B:
            expect("R0b is saved evidence only", data.get("example_input"), None)
            results[case_id] = check_saved_trace(data)
        examples[case_id] = data.get("example_input")
    replay_targets = (
        [(case_id, None) for case_id in advertised_ids]
        if verdicts is None
        else list(verdicts.items())
    )
    for case_id, wanted in replay_targets:
        inputs = examples[case_id]
        if inputs is None:
            results[case_id] = {
                "verdict": "SAVED_EVIDENCE_ONLY",
                "receipt_sha256": None,
                "replay": "NOT_RUN_BY_HOSTED_SERVICE",
                **results.get(case_id, {}),
            }
            continue
        if not isinstance(inputs, dict):
            raise ValueError(f"catalog evidence for {case_id} must include object example_input")
        data = tool("check_case", case_id=case_id, inputs=inputs)["data"]
        native = data["receipt"]
        observed = data.get("verdict", data.get("status"))
        if not isinstance(observed, str) or not observed:
            raise ValueError(f"catalog {case_id} returned no verdict/status")
        if wanted is not None:
            expect("catalog " + case_id, observed, wanted)
        replay = tool("replay", packet=native)["data"]
        replay_verdict = replay.get("verdict", replay.get("status"))
        expected_replay = (
            "REGISTERED_REPLAY_MATCH"
            if observed == "REGISTERED_REPLAY_PASS"
            else "RECEIPT_VERIFIED"
        )
        expect("catalog replay " + case_id, replay_verdict, expected_replay)
        results[case_id] = {"verdict": observed, "receipt_sha256": native["receipt_sha256"]}

    if profile == "candidate":
        decimal_probes = []
        for claim, verdict, left, right in (
            ("0.1 + 0.2 = 0.3", "ARITHMETIC_TRUE", "3/10", "3/10"),
            ("10/4 = 2.5", "ARITHMETIC_TRUE", "5/2", "5/2"),
            ("0.1 + 0.2 = 0.30000000000000004", "ARITHMETIC_FALSE", "3/10", "7500000000000001/25000000000000000"),
        ):
            checked = tool("check_case", case_id=ARITHMETIC, inputs={"claim": claim})["data"]
            expect("decimal equality verdict " + claim, checked["verdict"], verdict)
            receipt = checked["receipt"]
            expect("decimal equality left " + claim, receipt["left"], left)
            expect("decimal equality right " + claim, receipt["right"], right)
            replayed = tool("replay", packet=receipt)["data"]
            expect("decimal receipt replay " + claim, replayed["verdict"], "RECEIPT_VERIFIED")
            decimal_probes.append({
                "claim": claim,
                "verdict": verdict,
                "left": left,
                "right": right,
                "receipt_sha256": receipt["receipt_sha256"],
                "replay": replayed["verdict"],
            })
        results[ARITHMETIC]["exact_decimal_probes"] = decimal_probes

    # Rehash the edited output so the semantic control tests replay, rather
    # than merely trusting a caller-supplied digest.
    def formal_digest(record):
        fields = {k: v for k, v in record.items() if k != "receipt_sha256"}
        return hashlib.sha256((json.dumps(fields, separators=(",", ":"), sort_keys=True) + "\n").encode()).hexdigest()

    if LINEAR in examples:
        claim = examples[LINEAR]
        expect("Z3 integer bounds", claim["variables"], [
            {"name": n, "type": "Int", "lower": 0, "upper": 10} for n in ("x", "y")])
        expect("Z3 premise", claim["premises"], [
            {"type": "affine_integer_inequality", "coefficients": {"x":1,"y":-1}, "relation":"<=", "constant":0}])
        expect("Z3 conclusion", claim["conclusion"], {
            "type": "affine_integer_inequality", "coefficients": {"x":2,"y":-2}, "relation":"<=", "constant":0})
        false = deepcopy(claim)
        false["conclusion"]["constant"] = -1
        failed = tool("check_case", case_id=LINEAR, inputs=false)["data"]
        expect("strengthened implication", failed["verdict"], "FALSE")
        cert = failed["receipt"]
        model = cert["counterexample"]
        x, y = model["x"], model["y"]
        expect("typed counterexample", type(x) is int and type(y) is int, True)
        expect("counterexample meets bounds and premise", 0 <= x <= y <= 10, True)
        expect("counterexample falsifies strengthened conclusion", 2*x-2*y > -1, True)
        expect("solver engine", cert["solver"]["engine"], "z3")
        expect("counterexample replay", tool("replay", packet=cert)["data"]["verdict"], "RECEIPT_VERIFIED")
        edited = {**cert, "verdict":"TRUE"}
        expect("independent Z3 receipt digest", formal_digest(cert), cert["receipt_sha256"])
        edited["receipt_sha256"] = formal_digest(edited)
        rejection = tool("replay", packet=edited)
        expect("rehashed false verdict refused", rejection.get("refused"), True)
        expect("semantic replay refusal", rejection.get("code"), "REPLAY_MISMATCH")
        vacuous = deepcopy(claim)
        vacuous["premises"] = [{"type":"affine_integer_inequality", "coefficients":{"x":1},
                                "relation":"<", "constant":0}]
        empty = tool("check_case", case_id=LINEAR, inputs=vacuous)["data"]
        expect("inconsistent premise", empty["verdict"], "VACUOUS_PREMISES_UNSAT")
        results[LINEAR].update(counterexample=model, solver=cert["solver"],
                               changed_receipt_sha256=cert["receipt_sha256"],
                               changed_verdict=failed["verdict"], vacuous=empty["verdict"],
                               altered_receipt_code=rejection["code"])
    return results, advertised_ids


def verify(target, receipt, allow_loopback, expect_version=None, profile=None, question_contract=None,
           structured_contract=None):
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
    release = CURRENT_RELEASE if expect_version is None else expect_version
    profile = verification_profile(profile, release, loopback)
    receipt["verification_profile"] = profile
    receipt["expected_version"] = release
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": PROTOCOL,
    }
    serial = itertools.count(1)
    called = set()

    def rpc(method, params, notification=False, budget=CALL_SECONDS_BUDGET):
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notification:
            message["id"] = next(serial)
        label = params.get("name", method)
        start = monotonic()
        # Only the read-only plain-question call is safe to repeat here.
        # Retain each attempt in the receipt and enforce the total call budget.
        retryable = method == "tools/call" and params.get("name") == "mathcase_plain_question"
        for attempt in range(3):
            status, raw, request_id = request(
                url,
                "POST",
                "/mcp",
                json.dumps(message),
                headers,
                (
                    CANDIDATE_RESPONSE_BYTES
                    if profile == "candidate"
                    else CURRENT_CATALOG_RESPONSE_BYTES
                    if release == CURRENT_RELEASE and profile != "legacy"
                    else MAX_RESPONSE_BYTES
                ),
            )
            elapsed = monotonic() - start
            timing = dict(LAST_TIMING)
            receipt["requests"].append(
                {
                    "method": label,
                    "http": status,
                    "request_id": request_id,
                    "elapsed_ms": round(1000 * elapsed),
                    "wire_bytes": len(raw),
                    **timing,
                }
            )
            if not retryable or status not in (502, 503, 504) or attempt == 2:
                break
            if monotonic() - start + 0.5 * (attempt + 1) >= budget:
                break
            sleep(0.5 * (attempt + 1))
        expect(label, status, 202 if notification else 200)
        if elapsed > budget:
            raise ValueError(
                f"{label} took {elapsed:.1f} s; the limit is {budget} s{timing_note(timing)}")
        if notification:
            return
        answer = json.loads(raw)
        expect(label + " reply ID", answer.get("id"), message["id"])
        if "result" not in answer:
            raise ValueError(f"{label} returned a protocol error")
        return answer["result"]

    def tool(name, _budget=CALL_SECONDS_BUDGET, **args):
        result = rpc("tools/call", {"name": "mathcase_" + name, "arguments": args}, budget=_budget)
        expect(name + " protocol error", result.get("isError", False), False)
        called.add(name)
        return result["structuredContent"]

    status, raw, _ = request(url, "GET", "/healthz")
    expect("health", status, 200)
    health = json.loads(raw)
    expect("health status", health.get("status"), "ok")
    expect("health version", health.get("version"), release)
    commit = health.get("commit", "")
    if commit and (not isinstance(commit, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", commit)):
        raise ValueError(f"health commit: expected empty or 40-hex Render commit, received {commit!r}")
    receipt["health"] = health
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
    expect("server version", init["serverInfo"].get("version"), release)
    receipt["protocol"] = init["protocolVersion"]
    rpc("notifications/initialized", {}, True)
    listed = rpc("tools/list", {})["tools"]
    catalog = profile != "legacy" and release != "1.2.0"
    if catalog and release == CURRENT_RELEASE:
        receipt["tools_list_wire_bytes"] = within(
            "tools/list", receipt["requests"][-1]["wire_bytes"], TOOLS_LIST_WIRE_BUDGET,
        )
    surface = CATALOG_SURFACE if catalog else TOOLS
    expect(
        "complete discovery",
        sorted(t["name"] for t in listed),
        sorted("mathcase_" + n for n in surface),
    )
    for t in listed:
        expect(
            t["name"] + " output schema",
            t.get("outputSchema", {}).get("type"),
            "object",
        )
    receipt["tool_names"] = sorted(t["name"] for t in listed)
    if question_contract is not None:
        if "mathcase_plain_question" not in receipt["tool_names"]:
            raise ValueError("question contract requires mathcase_plain_question")
        receipt["question_contract"] = check_question_contract(tool, question_contract)
    contract_case_ids = (receipt.get("question_contract") or {}).get("named_case_ids", [])
    if structured_contract is not None:
        if "mathcase_check_math" not in receipt["tool_names"]:
            raise ValueError("structured contract requires mathcase_check_math")
        receipt["structured_question_contract"] = check_structured_contract(tool, structured_contract)
    if catalog:
        if release in {"1.3.2", "1.4.0", CURRENT_RELEASE}:
            descriptions = {
                f"{entry['name']}.{arg}": field.get("description", "")
                for entry in listed for arg, field in entry["inputSchema"]["properties"].items()
            }
            expected_descriptions = sum(
                len(entry["inputSchema"]["properties"]) for entry in listed
            )
            expect("described tool arguments", len(descriptions), expected_descriptions)
            expect("nonempty argument descriptions", all(text.strip() for text in descriptions.values()), True)
            receipt["input_descriptions"] = descriptions
            receipt["input_description_count"] = expected_descriptions
        receipt["icon_sha256"] = verify_icons(url, receipt["server"], loopback)
        receipt["catalog_replays"], receipt["catalog_case_ids"] = catalog_replays(tool, release, profile)
        if release == CURRENT_RELEASE:
            expect("saved R0b evidence advertised", R0B in receipt["catalog_case_ids"], True)
        if release == CURRENT_RELEASE and "catalog" in health:
            receipt["catalog_counts"] = check_catalog_counts(tool, health, receipt["catalog_case_ids"])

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

    if catalog and release in {"1.4.0", CURRENT_RELEASE}:
        kit_id = "kit-order"
        original = tool("get_evidence", case_id=kit_id)["data"]["example_input"]
        kit_records = []
        for claim, minimum, digest in (
            (original, 8, "0d9c82da3f4963409dab08f9aad1869525be14a833e4e9f62418883cac3707c9"),
            ({**original, "target_kits": 130}, 9, "b1bc780cb0c169148679b23364e1df42b1d2b882d9842d07f663cce05de5ddf8"),
        ):
            answer = tool("check_case", case_id=kit_id, inputs=claim)["data"]
            saved = answer["receipt"]
            expect("whole-pack minimum", saved["result"]["minimum_packs"], minimum)
            replayed = tool("replay", packet=saved)["data"]
            expect("whole-pack replay", replayed["verdict"], "RECEIPT_VERIFIED")
            expect("whole-pack replay receipt", replayed["receipt"], saved)
            check_board(answer, "/mathcase/visitor/kit-order.html", "kit-order-receipt", digest)
            kit_records.append(saved)
        changed = deepcopy(kit_records[1])
        changed["result"]["minimum_packs"] = 8
        del changed["receipt_sha256"]
        encoded = json.dumps(changed, sort_keys=True, separators=(",", ":")).encode("utf-8")
        changed["receipt_sha256"] = hashlib.sha256(encoded).hexdigest()
        refusal = tool("replay", packet=changed)
        expect("rehashed whole-pack result rejected", refusal.get("code"), "KIT_ORDER_RECEIPT_MISMATCH")
        average = tool("check_case", case_id=kit_id, inputs={**original, "loss_assumption": "historical-average"})
        expect("historical loss average rejected", average.get("code"), "KIT_ORDER_ASSUMPTION_REQUIRED")
        receipt["kit_order"] = {"replays": kit_records, "altered_receipt_code": refusal["code"],
                                "average_refusal_code": average["code"]}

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
    if catalog:
        cp = next_step["data"]["checkpoint"]
        expect("portable pipeline status", tool("pipeline_status", checkpoint=cp)["data"], next_step["data"])
        branch = tool("continue_pipeline", checkpoint=cp, action="revise_claim", revision="2+2=5")["data"]
        expect("revised branch precheck", branch["pipeline"]["formalization"]["deterministic_verdict"],
               "DETERMINISTIC_CHECKED_FALSE")
        expect("resumed portable branch", tool("pipeline_status", checkpoint=branch["checkpoint"])["data"], branch)
        bad = {**branch["checkpoint"], "title":"Changed checkpoint"}
        expect("altered checkpoint", tool("pipeline_status", checkpoint=bad).get("code"), "PIPELINE_CHECKPOINT_MISMATCH")
        receipt["portable_pipeline"] = {"schema":cp["schema"], "initial_sha256":cp["checkpoint_sha256"],
                                        "revised_sha256":branch["checkpoint"]["checkpoint_sha256"],
                                        "changed_verdict":"DETERMINISTIC_CHECKED_FALSE",
                                        "altered_checkpoint_code":"PIPELINE_CHECKPOINT_MISMATCH"}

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
    if release == CURRENT_RELEASE:
        case_specs = []
        for case_id, inputs in (
            ("egyptian-fractions", {"n": "157", "denominators": ["40", "2094", "6575160"]}),
            ("right-triangle-midpoint", {"A": [0, 0], "B": [1, 0], "C": [1, 2]}),
        ):
            checked = tool("check_case", case_id=case_id, inputs=inputs)["data"]
            packet = checked.get("case_packet")
            if not isinstance(packet, dict):
                raise ValueError(f"current {case_id} response lacks case_packet")
            expected = packet.get("expected", {})
            case_specs.append((
                case_id,
                inputs,
                checked.get("verdict", checked.get("status")),
                expected.get("receipt_sha256"),
                expected.get("checker_sha256"),
            ))
    else:
        case_specs = (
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
        )
    for case_id, inputs, verdict, native_hash, checker_hash in case_specs:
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

    if catalog and release == CURRENT_RELEASE:
        receipt["reply_budgets"] = check_reply_budgets(tool, receipt)
        receipt["hosted_pointers"] = check_hosted_pointers(tool, contract_case_ids)
        receipt["intake"] = check_intake(tool)

    expected_called = set(TOOLS) | (CATALOG if catalog else set())
    if catalog and release == CURRENT_RELEASE:
        expected_called.add("get_coverage")
    if question_contract is not None or (catalog and release == CURRENT_RELEASE):
        expected_called.add("plain_question")
    if structured_contract is not None:
        expected_called.update({"check_math", "replay"})
    expect("called tools", sorted(called), sorted(expected_called))

    status, _, _ = request(url, "GET", "/diagnostics")
    receipt["unauthenticated_diagnostics_http"] = status
    expected_diagnostics = (
        404
        if profile == "candidate" or (release == CURRENT_RELEASE and loopback)
        else 401
    )
    expect("operator diagnostics gate", status, expected_diagnostics)
    pages = {}
    for board in receipt["boards"]:
        link = urlsplit(board["board_url"])
        if loopback and link.path == "/mathcase/visitor/kit-order.html":
            continue  # The staged Pages route is exercised separately before deployment.
        if link.path not in pages:
            status, _, _ = request(link, "HEAD", link.path)
            expect("board page " + link.path, status, 200)
            pages[link.path] = status
    receipt["board_pages_http"] = pages
    prefix = "PASS_LOOPBACK_" if loopback else "PASS_PUBLIC_HTTPS_"
    if catalog:
        surface = (
            "CATALOG_CANDIDATE"
            if profile == "candidate"
            else f"CATALOG_{len(receipt.get('catalog_case_ids', []))}"
        )
    else:
        surface = "TWELVE"
    receipt["status"] = prefix + surface


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("endpoint", help="Assigned HTTPS origin or /mcp URL")
    parser.add_argument("--expect-version", default=CURRENT_RELEASE,
                        help=f"Require this exact release (default: {CURRENT_RELEASE})")
    parser.add_argument("--profile", choices=PROFILES,
                        help="Expected surface. HTTPS defaults to released and current HTTP loopback to integrated.")
    parser.add_argument(
        "--allow-loopback",
        action="store_true",
        help="Permit HTTP on loopback for local preflight",
    )
    parser.add_argument(
        "--question-contract",
        type=Path,
        help="Plain-question contract to replay through the current service (defaults to the source-tree contract)",
    )
    parser.add_argument(
        "--structured-contract",
        type=Path,
        help="Structured question contract to replay through mathcase_check_math and mathcase_replay",
    )
    args = parser.parse_args()
    receipt = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "status": "FAIL",
        "requests": [],
        "boards": [],
    }
    try:
        question_contract = args.question_contract
        if question_contract is None and args.expect_version == CURRENT_RELEASE:
            question_contract = SOURCE_ROOT / "config" / "plain_question_contract.json"
        verify(
            args.endpoint,
            receipt,
            args.allow_loopback,
            args.expect_version,
            args.profile,
            question_contract,
            args.structured_contract,
        )
    except (
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        OSError,
        http.client.HTTPException,
    ) as error:
        receipt["error"] = f"{type(error).__name__}: {error}"
        if LAST_TIMING:
            receipt["last_request_timing"] = dict(LAST_TIMING)
    print(json.dumps(receipt, indent=2))
    return 1 if receipt["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
