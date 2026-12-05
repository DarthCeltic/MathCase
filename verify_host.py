"""Verify the current MathCase catalog or a supported historical HTTP deployment."""

import argparse
import base64
from copy import deepcopy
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
CATALOG = {"find_case", "get_evidence", "check_case", "replay"}
CATALOG_SURFACE = CATALOG | {"start_pipeline", "continue_pipeline", "pipeline_status", "check_fraction"}
LINEAR = "linear-integer-implication"
CASE_IDS = {"egyptian-fractions", "right-triangle-midpoint", "rational-arithmetic", LINEAR}
V15_CASE_IDS = CASE_IDS | {
    "kit-order", "finite-binomial-probability", "polynomial-derivative",
    "orbital-escape-speed-squared", "integer-primality-factorization", "quadratic-rational-roots",
}
V16_CASE_IDS = V15_CASE_IDS | {"odd-sum-parity"}
ISING = "ising-fixed-eight-by-eight-cut-counts"
MODULAR = "diagonal-quadratic-modular-descent"
LEAN_TRACE = "r0b-nat-add-assoc-v1"
V17_CASE_IDS = V16_CASE_IDS | {ISING, MODULAR}
CONCRETE_MATH = "bounded-concrete-math"
V19_CASE_IDS = V17_CASE_IDS | {CONCRETE_MATH}
RESEARCH_RELEASES = {"1.7.0", "1.8.0", "1.9.0", "1.9.1", "1.9.2"}
V15_VERDICTS = {
    "finite-binomial-probability": "PROBABILITY_VERIFIED",
    "polynomial-derivative": "DERIVATIVE_VERIFIED",
    "orbital-escape-speed-squared": "MODEL_RELATION_VERIFIED",
    "integer-primality-factorization": "COMPOSITE",
    "quadratic-rational-roots": "EXACT_RATIONAL_SOLUTIONS",
}
# Each pair is the immutable Git LF blob hash and the equivalent CRLF checkout
# hash for the pinned checker source in this preview release.
CHECKER_SOURCE_HASHES = {
    "egyptian-fractions": {
        "866c7b1996d66597bd0521aa9209670d511cff8efa12af0a123c4eb7b3cf50d6",
        "02384855e6d4168552f75cd5293682e5ef68f76e09f6289bcd1d63dafcad8f94",
    },
    "right-triangle-midpoint": {
        "bee4c44387cbf5e16b6d6fff7e61f5e36e2d74481f254f7475f47bb7e519ad1c",
        "3213d315179b09f824b9d1d693c9d2691a9d0b43cafb771da41acfd2153a71c2",
    },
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


def catalog_replays(tool, release):
    case_ids = V19_CASE_IDS if release in {"1.9.0", "1.9.1", "1.9.2"} else V17_CASE_IDS if release in RESEARCH_RELEASES else V16_CASE_IDS if release == "1.6.0" else V15_CASE_IDS if release == "1.5.0" else CASE_IDS | {"kit-order"} if release == "1.4.0" else CASE_IDS
    matches = tool("find_case")["data"]["matches"]
    expect("live catalog case IDs", sorted(row["case_id"] for row in matches if row["tool"] == "mathcase_check_case"), sorted(case_ids))
    examples = {}
    for case_id in sorted(case_ids):
        data = tool("get_evidence", case_id=case_id)["data"]
        expect("catalog evidence identity", data["case_id"], case_id)
        examples[case_id] = data["example_input"]
    results = {}
    for case_id, wanted in (
        ("egyptian-fractions", "IDENTITY_VERIFIED"), ("right-triangle-midpoint", "RIGHT_ANGLE_EQUAL_DISTANCES"),
        ("rational-arithmetic", "ARITHMETIC_TRUE"), (LINEAR, "TRUE"),
    ):
        data = tool("check_case", case_id=case_id, inputs=examples[case_id])["data"]
        native = data["receipt"]
        expect("catalog " + case_id, data.get("verdict", data.get("status")), wanted)
        if case_id == LINEAR and release in {"1.6.0", *RESEARCH_RELEASES}:
            expect("legacy bounded integer receipt unchanged", native["receipt_sha256"],
                   "d1956c7e92fa76b6741b738becda942820b87aed4e96ffc01fe778b4fb46a94a")
        replay = tool("replay", packet=native)["data"]
        expect("catalog replay " + case_id, replay["verdict"], "RECEIPT_VERIFIED")
        results[case_id] = {"verdict": wanted, "receipt_sha256": native["receipt_sha256"]}

    if release in {"1.5.0", "1.6.0", *RESEARCH_RELEASES}:
        for case_id, wanted in V15_VERDICTS.items():
            checked = tool("check_case", case_id=case_id, inputs=examples[case_id])["data"]
            expect("catalog " + case_id, checked.get("verdict", checked.get("status")), wanted)
            native = checked["receipt"]
            replay = tool("replay", packet=native)["data"]
            expect("catalog replay " + case_id, replay["verdict"], "RECEIPT_VERIFIED")
            results[case_id] = {"verdict": wanted, "receipt_sha256": native["receipt_sha256"]}

        probes = []
        for claim, verdict, left, right in (
            ("0.1 + 0.2 = 0.3", "ARITHMETIC_TRUE", "3/10", "3/10"),
            ("10/4 = 2.5", "ARITHMETIC_TRUE", "5/2", "5/2"),
            ("0.1 + 0.2 = 0.30000000000000004", "ARITHMETIC_FALSE", "3/10", "7500000000000001/25000000000000000"),
        ):
            checked = tool("check_case", case_id="rational-arithmetic", inputs={"claim": claim})["data"]
            expect("exact decimal verdict " + claim, checked["verdict"], verdict)
            native = checked["receipt"]
            expect("exact decimal left " + claim, native["left"], left)
            expect("exact decimal right " + claim, native["right"], right)
            replay = tool("replay", packet=native)["data"]
            expect("exact decimal replay " + claim, replay["verdict"], "RECEIPT_VERIFIED")
            probes.append({"claim": claim, "verdict": verdict, "receipt_sha256": native["receipt_sha256"]})
        results["rational-arithmetic"]["exact_decimal_probes"] = probes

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
    # Rehash the edited output so this checks semantic replay as well as byte integrity.
    def formal_digest(record):
        fields = {k: v for k, v in record.items() if k != "receipt_sha256"}
        return hashlib.sha256((json.dumps(fields, separators=(",", ":"), sort_keys=True) + "\n").encode()).hexdigest()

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

    if release in {"1.6.0", *RESEARCH_RELEASES}:
        affine_question = "If x < 5 and y < 3, is x + y < 8 for integers?"
        affine_matches = tool("find_case", question=affine_question)["data"]["matches"]
        affine_route = next((row for row in affine_matches if row["case_id"] == LINEAR), None)
        expect("unbounded implication discovery", isinstance(affine_route, dict), True)
        expect("unbounded discovery wording", "no bounds assumed" in affine_route["routing_note"], True)
        evidence = tool("get_evidence", case_id=LINEAR)["data"]
        unbounded = evidence["unbounded_example_input"]
        expect("unbounded input kind", unbounded["kind"], evidence["unbounded_claim_kind"])
        expect("unbounded variables omit bounds", all(set(item) == {"name", "type"} for item in unbounded["variables"]), True)
        proved = tool("check_case", case_id=LINEAR, inputs=unbounded)["data"]
        expect("unbounded affine implication", proved["verdict"], "TRUE")
        unbounded_replay = tool("replay", packet=proved["receipt"])["data"]
        expect("unbounded proof replay", unbounded_replay["verdict"], "RECEIPT_VERIFIED")

        false_unbounded = deepcopy(unbounded)
        false_unbounded["conclusion"]["constant"] = 0
        disproved = tool("check_case", case_id=LINEAR, inputs=false_unbounded)["data"]
        expect("unbounded counterexample verdict", disproved["verdict"], "FALSE")
        witness = disproved["receipt"]["counterexample"]
        expect("unbounded counterexample uses integer model", all(type(value) is int for value in witness.values()), True)
        expect("counterexample satisfies original upper bounds", witness["x"] < 5 and witness["y"] < 3, True)
        expect("counterexample refutes conclusion", witness["x"] + witness["y"] >= 0, True)
        expect("unbounded counterexample replay", tool("replay", packet=disproved["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

        negative_domain = {
            "kind": evidence["unbounded_claim_kind"],
            "variables": [{"name": "x", "type": "Int"}],
            "premises": [{"type": "affine_integer_inequality", "coefficients": {"x": 1},
                          "relation": "<", "constant": -1_000_000}],
            "conclusion": {"type": "affine_integer_inequality", "coefficients": {"x": 1},
                           "relation": ">=", "constant": -1_000_000},
        }
        negative_result = tool("check_case", case_id=LINEAR, inputs=negative_domain)["data"]
        expect("all-integers negative counterexample", negative_result["verdict"], "FALSE")
        expect("negative witness is outside the legacy bound", negative_result["receipt"]["counterexample"]["x"] < -1_000_000, True)
        expect("negative witness replay", tool("replay", packet=negative_result["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")

        invalid_witness = deepcopy(disproved["receipt"])
        invalid_witness["counterexample"]["x"] = 5
        invalid_witness["receipt_sha256"] = formal_digest(invalid_witness)
        rejected_witness = tool("replay", packet=invalid_witness)
        expect("rehash does not validate a bad integer witness", rejected_witness.get("code"), "UNBOUNDED_REPLAY_MISMATCH")

        half_bounded = deepcopy(unbounded)
        half_bounded["variables"][0]["lower"] = 0
        refusal = tool("check_case", case_id=LINEAR, inputs=half_bounded)
        expect("partial bound refusal", refusal.get("code"), "UNBOUNDED_INPUT_INVALID")

        parity_question = "The sum of two odd numbers is always even."
        parity_route = tool("find_case", question=parity_question)["data"]["matches"]
        expect("odd-sum discovery", parity_route[0]["case_id"], "odd-sum-parity")
        parity_evidence = tool("get_evidence", case_id="odd-sum-parity")["data"]
        parity_true = tool("check_case", case_id="odd-sum-parity", inputs=parity_evidence["example_input"])["data"]
        expect("odd plus odd exact identity", parity_true["verdict"], "PARITY_VERIFIED")
        expect("odd plus odd replay", tool("replay", packet=parity_true["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        parity_false = tool("check_case", case_id="odd-sum-parity", inputs=parity_evidence["false_control_input"])["data"]
        expect("false odd parity conclusion", parity_false["verdict"], "PARITY_CLAIM_FALSE")
        expect("false parity counterexample", parity_false["receipt"]["counterexample"]["sum"], 2)
        bad_parity_receipt = deepcopy(parity_false["receipt"])
        bad_parity_receipt["verdict"] = "PARITY_VERIFIED"
        rejected_parity = tool("replay", packet=bad_parity_receipt)
        expect("altered parity receipt refusal", rejected_parity.get("code"), "PARITY_REPLAY_MISMATCH")

        affine_pipeline = tool("start_pipeline", claim=affine_question)["data"]
        expect("pipeline exposes unbounded exact check", affine_pipeline["typed_checks"]["unbounded_affine_integer"]["verdict"], "TRUE")
        expect("pipeline does not claim Lean", affine_pipeline["typed_checks"]["unbounded_affine_integer"]["lean_status"], "NOT_RUN")
        expect("pipeline guidance points to replay", "replay" in affine_pipeline["question_guidance"]["next_step"], True)
        expect("pipeline response keeps typed result outside checkpoint", "typed_checks" not in affine_pipeline["checkpoint"], True)

        parity_pipeline = tool("start_pipeline", claim="The sum of two odd numbers is always odd.")["data"]
        expect("pipeline exposes parity false control", parity_pipeline["typed_checks"]["odd_sum_parity"]["verdict"], "PARITY_CLAIM_FALSE")
        expect("pipeline parity result is not Lean", parity_pipeline["typed_checks"]["odd_sum_parity"]["lean_status"], "NOT_RUN")
        results["unbounded_integer_and_parity"] = {
            "proof": proved["verdict"], "counterexample": witness,
            "negative_witness": negative_result["receipt"]["counterexample"],
            "odd_sum": parity_true["verdict"], "false_parity": parity_false["verdict"],
            "bad_witness_refused": rejected_witness["code"],
            "partial_bounds_refused": refusal["code"],
            "altered_parity_refused": rejected_parity["code"],
        }

    if release in RESEARCH_RELEASES:
        matches = tool("find_case")["data"]["matches"]
        expect("empty catalog research first", matches[0]["case_id"], ISING)
        question = "What are the 8x8 Ising boundary counts at 116, 118 and 120?"
        natural = tool("find_case", question=question)["data"]["matches"]
        expect("natural Ising discovery", natural[0]["case_id"], ISING)
        broad_ising = tool("find_case", question="Does the two-dimensional Ising model have a phase transition?")["data"]["matches"]
        expect("broad Ising theorem not routed to finite recount", ISING not in [row["case_id"] for row in broad_ising], True)
        other_grid = tool("find_case", question="What are the counts on a 12x12 Ising torus?")["data"]["matches"]
        expect("other grid not routed to fixed recount", ISING not in [row["case_id"] for row in other_grid], True)
        evidence = tool("get_evidence", case_id=ISING)["data"]
        expect("Ising live finite boundary", evidence["availability"], "live-finite-computation")
        expect("Ising pinned source revision", evidence["source_commit"], "4d1aea2f1124e60371a50265e739b740f03bcdbe")
        checked = tool("check_case", case_id=ISING, inputs=evidence["example_input"])["data"]
        native = checked["receipt"]
        expect("live Ising verdict", checked["verdict"], "FINITE_COUNTS_VERIFIED")
        expect("live 8x8 counts", native["cut_counts"], {"116":37504, "118":2048, "120":1920})
        expect("finite log-concavity violation", native["log_concavity_violation"], True)
        replayed = tool("replay", packet=native)["data"]
        expect("live Ising receipt replay", replayed["verdict"], "RECEIPT_VERIFIED")
        expect("live Ising receipt unchanged", replayed["receipt"], native)
        damaged = deepcopy(native)
        damaged["cut_counts"]["118"] = 2049
        refusal = tool("replay", packet=damaged)
        expect("altered Ising receipt refusal", refusal.get("code"), "ISING_REPLAY_MISMATCH")
        invalid = tool("check_case", case_id=ISING, inputs={"side":10,"marked_sites":50,"max_deficit":12})
        expect("variable Ising size refusal", invalid.get("code"), "ISING_INPUT_INVALID")
        results[ISING] = {"cut_counts": native["cut_counts"], "receipt_sha256": native["receipt_sha256"],
                          "altered_receipt_code": refusal["code"], "variable_size_code": invalid["code"]}
        claim = "Prove that the equation 5y² − 4x² = 2z² has no non-zero integer solutions."
        modular_matches = tool("find_case", question=claim)["data"]["matches"]
        expect("exact Diophantine discovery", modular_matches[0]["case_id"], MODULAR)
        raw_equation = tool("find_case", question="5y^2 - 4x^2 = 2z^2")
        expect("raw Diophantine equation remains unsupported", raw_equation["data"]["matches"], [])
        modular_evidence = tool("get_evidence", case_id=MODULAR)["data"]
        descent = tool("check_case", case_id=MODULAR, inputs=modular_evidence["example_input"])["data"]
        expect("modular descent exact verdict", descent["verdict"], "ONLY_ZERO_INTEGER_SOLUTION")
        expect("modular descent finite residue search", descent["receipt"]["residue_triples_checked"], 15625)
        expect("modular descent receipt replay", tool("replay", packet=descent["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        modular_pipeline = tool("start_pipeline", claim=claim)["data"]
        expect("pipeline keeps modular typed result separate", modular_pipeline["typed_checks"]["diagonal_quadratic_modular_descent"]["verdict"], "ONLY_ZERO_INTEGER_SOLUTION")
        expect("pipeline does not claim a Lean compile", modular_pipeline["typed_checks"]["diagonal_quadratic_modular_descent"]["lean_status"], "NOT_RUN")
        expect("pipeline checkpoint excludes modular projection", "typed_checks" not in modular_pipeline["checkpoint"], True)
        results[MODULAR] = {"verdict": descent["verdict"], "receipt_sha256": descent["receipt"]["receipt_sha256"],
                            "raw_equation_matches": [], "pipeline_lean_status": "NOT_RUN"}

    if release in {"1.8.0", "1.9.0", "1.9.1", "1.9.2"}:
        equation = tool("check_case", case_id="quadratic-rational-roots", inputs={"coefficients": [1, -5, 6]})["data"]
        native = equation["receipt"]
        expect("quadratic witness", native["witness"]["discriminant"], "1")
        expect("quadratic roots", native["roots"], ["2", "3"])
        expect("explanation binds receipt", equation["explanation"]["receipt_sha256"], native["receipt_sha256"])
        expect("replay renders the same steps", tool("replay", packet=native)["data"]["explanation"], equation["explanation"])
        damaged = deepcopy(native)
        del damaged["receipt_sha256"]
        damaged["witness"]["discriminant"] = "9"
        encoded = (json.dumps(damaged, sort_keys=True, separators=(",", ":")) + "\n").encode()
        damaged["receipt_sha256"] = hashlib.sha256(encoded).hexdigest()
        expect("rehashed wrong witness refused", tool("replay", packet=damaged).get("code"), "EQUATION_RECEIPT_MISMATCH")

        known = tool("start_pipeline", claim="Is 0.1 + 0.2 = 0.3?")["data"]
        explained = tool("continue_pipeline", action="request_explanation", checkpoint=known["checkpoint"])["data"]
        evidence = explained["explanation_evidence"]
        expect("checked explanation status", evidence["status"], "CHECKED_EVIDENCE_AVAILABLE")
        expect("checked explanation receipt", evidence["evidence"][0]["receipt_sha256"],
               known["bounded_check"]["receipt"]["receipt_sha256"])
        unknown = tool("start_pipeline", claim="Prove Goldbach's conjecture.")["data"]
        explanation = tool("continue_pipeline", action="request_explanation", checkpoint=unknown["checkpoint"])["data"]
        expect("unresolved explanation stays open", explanation["explanation_evidence"]["status"], "NO_CHECKED_EVIDENCE")
        trace_question = "Show the saved Lean goal trace for natural-number addition associativity."
        trace_discovery = tool("find_case", question=trace_question)["data"]["matches"]
        expect("Lean trace discovery", (trace_discovery[0]["case_id"], trace_discovery[0]["tool"]), (LEAN_TRACE, "mathcase_get_evidence"))
        trace = tool("get_evidence", case_id=LEAN_TRACE)["data"]
        expect("Lean trace is recorded evidence", trace["execution_status"], "SAVED_RECORD_READ")
        expect("compiler runs belonged to the recorded replay", trace["lean_status"], "NOT_RUN_ON_HOST")
        runs = trace["trace_receipt"]["runs"]
        expect("saved trace original and changed exits", [runs[name]["exit_code"] for name in ("MathCaseR0b.lean", "R0bTrace.lean", "R0bBroken.lean")], [0, 0, 1])
        expect("saved compiler checkpoints", len(runs["R0bTrace.lean"]["checkpoints"]), 3)
        if release in {"1.9.0", "1.9.1", "1.9.2"}:
            controls = trace["verified_controls"]
            broken = controls["broken_control"]
            expect("broken control line replacement", (broken["original_source_line"], broken["changed_line"], broken["replaces"], broken["replacement"]), (14, 17, "rw [ih]", "rfl"))
            expect("verified broken raw diagnostic", (broken["error_line"], broken["diagnostic_utf8_sha256"]), (17, "7573743b3a9ecac8d34dc7cca8e4100d3b399f4c388d76723e8c06fe552d66f7"))
            expect("broken raw diagnostic text", "Tactic `rfl` failed" in broken["raw_diagnostic"], True)
            worker = controls["fresh_local_worker"]
            expect("fresh local worker status", worker["status"], "FRESH_WORKER_PASS_LOCAL_OFFLINE")
            expect("fresh worker does not run on host", worker["host_execution_status"], "NOT_RUN_ON_HOST")
            expect("fresh worker exact source and output pins", (worker["worker_source_sha256"], worker["stdout_sha256"]),
                   ("994db22a6c265938404f9c3e1f449add8ec86528d8136ba0fe734076d7f0e64b", "a147b0d56f000a127004fb5ab12168871b210cf04e4b178fb2dc8a601ecbc673"))
            expect("fresh worker replay after rewrite", worker["post_rewrite_trace_data"], "")
            expect("fresh worker resource cap", worker["worker_limits"]["process_memory_bytes"], 536870912)
            negative = worker["fresh_negative_control"]
            expect("fresh worker rejected broken control", (negative["status"], negative["exit_code"], negative["matches_saved_stdout"]),
                   ("FRESH_WORKER_NEGATIVE_CONTROL_PASS", 1, True))
            expect("fresh worker failure diagnostic hash", negative["diagnostic_utf8_sha256"], broken["diagnostic_utf8_sha256"])
        expect("saved trace does not offer new Lean execution", tool("check_case", case_id=LEAN_TRACE, inputs={}).get("code"), "CASE_SAVED_EVIDENCE_ONLY")
        proof = tool("start_pipeline", claim=trace_question)["data"]
        proof_explanation = tool("continue_pipeline", action="request_explanation", checkpoint=proof["checkpoint"])["data"]["explanation_evidence"]
        expect("request explanation links the saved Lean trace", proof_explanation["status"], "SAVED_LEAN_TRACE_AVAILABLE")
        results["verified_explanation"] = {"quadratic_receipt": native["receipt_sha256"],
                                            "supported_pipeline": evidence["status"],
                                            "unresolved_pipeline": explanation["explanation_evidence"]["status"],
                                            "lean_trace_receipt": trace["receipt_file_sha256"]}
    if release in {"1.9.0", "1.9.1", "1.9.2"}:
        exact = tool("get_evidence", case_id=CONCRETE_MATH)["data"]
        expected_ops = ["arithmetic_mean", "linear_interpolation", "bisection_step", "lorentz_factor", "bayes_positive_test",
                        "fair_coin_entropy", "constant_acceleration_displacement", "hooke_force", "constant_speed_time",
                        "gas_pressure", "snell_refraction", "polynomial_derivative_identity", "polynomial_local_value"]
        expect("bounded exact operation registry", exact["supported_operations"], expected_ops)
        checks = [
            ({"operation":"arithmetic_mean","values":[2,4,6]}, ("4","1")),
            ({"operation":"linear_interpolation","x0":0,"x1":2,"y0":0,"y1":4,"x":1}, ("2","1")),
            ({"operation":"bisection_step","coefficients":[-2,0,1],"left":1,"right":2}, ("3","2")),
            ({"operation":"lorentz_factor","speed_over_c":"0.6"}, ("5","4")),
            ({"operation":"bayes_positive_test","prevalence":"1/100","sensitivity":"19/20","false_positive_rate":"1/20"}, ("19","118")),
            ({"operation":"fair_coin_entropy","heads_probability":"0.5"}, ("1","1")),
            ({"operation":"constant_acceleration_displacement","acceleration":2,"time":3}, ("9","1")),
            ({"operation":"hooke_force","spring_constant":3,"extension":4}, ("12","1")),
            ({"operation":"constant_speed_time","distance":300,"speed":6}, ("50","1")),
            ({"operation":"gas_pressure","nrt":12,"volume":4}, ("3","1")),
            ({"operation":"snell_refraction","n1":1,"n2":2,"incident_sine":"1/2"}, ("1","4")),
        ]
        concrete_receipts = []
        for inputs, pair in checks:
            checked = tool("check_case", case_id=CONCRETE_MATH, inputs=inputs)["data"]
            receipt = checked["receipt"]
            expect("bounded model exact result", (str(receipt["result"]["numerator"]), str(receipt["result"]["denominator"])), pair)
            expect("bounded model receipt replay", tool("replay", packet=receipt)["data"]["verdict"], "RECEIPT_VERIFIED")
            changed = deepcopy(receipt)
            changed["result"]["numerator"] += 1
            expect("altered bounded model receipt refusal", tool("replay", packet=changed).get("code"), "CONCRETE_MATH_REPLAY_MISMATCH")
            concrete_receipts.append(receipt["receipt_sha256"])
        identity_inputs = {"operation":"polynomial_derivative_identity","coefficients":[0,0,0,1],"expected_coefficients":[0,0,3]}
        identity = tool("check_case", case_id=CONCRETE_MATH, inputs=identity_inputs)["data"]
        expect("exact polynomial derivative identity", identity["verdict"], "EXACT_IDENTITY_TRUE")
        expect("polynomial identity replay", tool("replay", packet=identity["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        false_identity = {**identity_inputs, "expected_coefficients":[0,0,4]}
        expect("false polynomial identity", tool("check_case", case_id=CONCRETE_MATH, inputs=false_identity)["data"]["verdict"], "EXACT_IDENTITY_FALSE")

        for question in (
            "What is the arithmetic mean of 2, 4, and 6?",
            "Using linear interpolation of f(x)=x² from x=0 to x=2, estimate f(1).",
            "After one bisection step for x²−2 on [1,2], which interval still brackets the positive root?",
            "A condition has prevalence 1%, a test has 95% sensitivity and 5% false positives. What is the probability of the condition after a positive result?",
            "What is the Lorentz factor at speed 0.6c?",
            "What is the Shannon entropy in bits of one fair coin flip?",
            "Prove the derivative identity d/dx(x^3)=3x² for all real x.",
        ):
            matches = tool("find_case", question=question)["data"]["matches"]
            expect("scoped numeric first route " + question, (matches[0]["case_id"], matches[0]["tool"]), (CONCRETE_MATH, "mathcase_check_case"))
        for question in (
            "Is the prime number theorem true?", "Can every even integer greater than 2 be a sum of two primes?",
            "Factor x² − 5x + 6", "What is the square root of x?", "Does the two-dimensional Ising model have a phase transition?",
        ):
            expect("unsupported query abstains " + question, tool("find_case", question=question)["data"]["matches"], [])
        complex_route = tool("find_case", question="Find the complex roots of x^2 + 1 = 0.")["data"]["matches"][0]
        expect("complex-root refusal route", (complex_route["case_id"], complex_route["availability"]), ("quadratic-rational-roots", "typed-refusal"))
        complex_refusal = tool("check_case", case_id="quadratic-rational-roots", inputs={"coefficients":[1,0,1]})
        expect("complex-root typed refusal", complex_refusal.get("code"), "EQUATION_COMPLEX_ROOTS_UNSUPPORTED")

        r66_route = tool("find_case", question="Find the saved proof of the known Ramsey bound R(6,6) >= 102.")["data"]["matches"][0]
        expect("R66 routed as saved evidence", (r66_route["case_id"], r66_route["tool"]), ("ramsey-r66-paley101-v1", "mathcase_get_evidence"))
        r66 = tool("get_evidence", case_id="ramsey-r66-paley101-v1")["data"]
        expect("R66 evidence status is explicit", (r66["availability"], r66["checker_status"], r66["fresh_compilation_status"]),
               ("package-replay", "NOT_EXECUTED_BY_HOSTED_SERVICE", "NOT_RUN"))
        expect("R66 claim boundary", "not the exact value" in r66["scope"], True)
        if release in {"1.9.1", "1.9.2"}:
            attribution_query = "Who constructed the 101-vertex graph used in the known lower bound R(6,6) >= 102, and what source can I inspect?"
            attribution_route = tool("find_case", question=attribution_query)["data"]["matches"][0]
            expect("R66 attribution wording handoff", (attribution_route["case_id"], attribution_route["tool"]),
                   ("ramsey-r66-paley101-v1", "mathcase_get_evidence"))
            expect("R66 original Pages source URL", r66["source_readme"],
                   "https://github.com/DarthCeltic/DarthCeltic.github.io/blob/558625c51c3a083826681222728ae0b296906da7/evidence/finite-graphs/ramsey-r66-paley101/README.md")
            expect("R66 public MathCase snapshot URL", r66["public_artifact_snapshot"]["url"],
                   "https://github.com/DarthCeltic/MathCase/blob/9d44cbe937d0c55149c80e004c72b0caa9dc46f8/reproduction/ramsey-r66-paley101-v1/README.md")
        sqrt2 = tool("get_evidence", case_id="prime-sqrt2-source-replay-v1")["data"]
        expect("sqrt2 evidence boundary", "no fresh Lean/Mathlib compile" in sqrt2["scope"], True)

        question = "What is the arithmetic mean of 2, 4, and 6?"
        pipeline_result = tool("start_pipeline", claim=question)["data"]
        typed = pipeline_result["typed_checks"]["bounded_concrete_math"]
        expect("plain question exact subtask", typed["status"], "EXACT_MODEL_SUBTASK_CHECKED")
        expect("plain question not Lean", typed["lean_status"], "NOT_RUN")
        expect("plain question receipt replay", tool("replay", packet=typed["receipt"])["data"]["verdict"], "RECEIPT_VERIFIED")
        expect("plain projection outside checkpoint", "typed_checks" not in pipeline_result["checkpoint"], True)
        results[CONCRETE_MATH] = {"replayed_receipts": len(concrete_receipts) + 1,
                                  "incorrect_symbolic_control": "EXACT_IDENTITY_FALSE",
                                  "complex_refusal": complex_refusal["code"],
                                  "saved_r66": r66["availability"]}
    return results


def verify(target, receipt, allow_loopback, expect_version=None):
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
    if expect_version:
        expect("server version", init["serverInfo"].get("version"), expect_version)
    receipt["protocol"] = init["protocolVersion"]
    rpc("notifications/initialized", {}, True)
    listed = rpc("tools/list", {})["tools"]
    catalog = any(t["name"] == "mathcase_find_case" for t in listed)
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
    if catalog:
        release = receipt["server"].get("version")
        expect("catalog release", release in {"1.3.0", "1.3.1", "1.3.2", "1.4.0", "1.5.0", "1.6.0", *RESEARCH_RELEASES}, True)
        if release in {"1.3.2", "1.4.0", "1.5.0", "1.6.0", *RESEARCH_RELEASES}:
            descriptions = {
                f"{entry['name']}.{arg}": field.get("description", "")
                for entry in listed for arg, field in entry["inputSchema"]["properties"].items()
            }
            expect("described tool arguments", len(descriptions), 16)
            expect("nonempty argument descriptions", all(text.strip() for text in descriptions.values()), True)
            receipt["input_descriptions"] = descriptions
        receipt["icon_sha256"] = verify_icons(url, receipt["server"], loopback)
        receipt["catalog_replays"] = catalog_replays(tool, release)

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

    if catalog and release in {"1.4.0", "1.5.0", "1.6.0", *RESEARCH_RELEASES}:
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
    for legacy, verdict in (
        ({"schema": "mathcase-decimal-rational-equality-v1", "claim": ".5 * 2 = 1", "left": "10", "right": "1", "verdict": "ARITHMETIC_FALSE", "receipt_sha256": "eb6391e7095e35c6045b68c98bd917460fb2729293298295ec420380dd693117"}, "LEGACY_RECEIPT_SUPERSEDED"),
        ({"schema": "mathcase-decimal-rational-equality-v1", "claim": ".5 * 2 = 10", "left": "10", "right": "10", "verdict": "ARITHMETIC_TRUE", "receipt_sha256": "658bbd1463ab671f547252b78d43c7c802a40c4d4761ca0b4ad9d17fc01def66"}, "LEGACY_RECEIPT_SUPERSEDED"),
        ({"schema": "mathcase-decimal-rational-equality-v1", "claim": "0.5 * 2 = 1", "left": "1", "right": "1", "verdict": "ARITHMETIC_TRUE", "receipt_sha256": "590765deeff868676c9842e4c29038ccb9123e90175aa7cd1f9b4aa39f2372d2"}, "RECEIPT_VERIFIED"),
        ({"schema": "mathcase-decimal-rational-equality-v1", "claim": "1 = 0.999...", "left": "1", "right": "999/1000", "verdict": "ARITHMETIC_FALSE", "receipt_sha256": "bf9a9ff4326ae4c94767c5f0e8c1be75d9b070d902f60f5a160457902cfa7d41"}, "LEGACY_RECEIPT_REVIEW_REQUIRED"),
        ({"schema": "mathcase-decimal-rational-equality-v1", "claim": "3 = 3!", "left": "3", "right": "3", "verdict": "ARITHMETIC_TRUE", "receipt_sha256": "81d9bc7f20cf68a7d402c6516045e07d9a43440929848a9b9e50c3a2cd953e68"}, "LEGACY_RECEIPT_REVIEW_REQUIRED"),
    ):
        expect("legacy arithmetic classification", tool("verify_arithmetic_receipt", receipt=legacy)["data"]["verdict"], verdict)
    receipt["arithmetic_receipt"] = saved

    # Fixed expectations match the public exact-case-v1 fixtures, so the
    # deployment cannot supply both sides of its own comparison.
    receipt["case_replays"] = []
    for case_id, inputs, verdict, native_hash in (
        (
            "egyptian-fractions", {"n": "157", "denominators": ["40", "2094", "6575160"]},
            "IDENTITY_VERIFIED", "894e5a10a1ed91898bc6fd0f58e24e5449fc275e55a079f7039586ad68495b02",
        ),
        (
            "right-triangle-midpoint", {"A": [0, 0], "B": [1, 0], "C": [1, 2]},
            "NOT_RIGHT_ANGLE", "8f8b5c37d01b9fecec12be161006584fc8846c6d4fd009bae12e1beef3da8277",
        ),
    ):
        captured = tool("check_case", case_id=case_id, inputs=inputs)["data"]
        packet = captured.get("case_packet")
        expect("captured exact-case packet", isinstance(packet, dict), True)
        expect("captured packet schema", packet.get("schema"), "mathcase-exact-case-v1")
        expect("captured packet case", packet.get("case_id"), case_id)
        expect("captured packet input", packet.get("input"), inputs)
        expected = packet.get("expected")
        expect("captured packet expected fields", isinstance(expected, dict), True)
        expect("captured packet verdict", expected.get("verdict"), verdict)
        expect("captured packet native receipt", expected.get("receipt_sha256"), native_hash)
        expect("captured packet checker source", expected.get("checker_sha256") in CHECKER_SOURCE_HASHES[case_id], True)
        checker_hash = expected["checker_sha256"]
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

    expect("called tools", sorted(called), sorted(TOOLS | (CATALOG if catalog else set())))

    status, _, _ = request(url, "GET", "/diagnostics")
    receipt["unauthenticated_diagnostics_http"] = status
    expect("operator diagnostics gate", status, 401)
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
    version = receipt["server"].get("version")
    surface = "CATALOG_THIRTEEN" if catalog and version in RESEARCH_RELEASES else "CATALOG_ELEVEN" if catalog and version == "1.6.0" else "CATALOG_TEN" if catalog and version == "1.5.0" else "CATALOG_EIGHT" if catalog else "TWELVE"
    if catalog and version in {"1.9.0", "1.9.1", "1.9.2"}:
        surface = "CATALOG_FOURTEEN"
    receipt["status"] = prefix + surface


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("endpoint", help="Assigned HTTPS origin or /mcp URL")
    parser.add_argument("--expect-version", help="Fail on a different server version during rollout")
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
        verify(args.endpoint, receipt, args.allow_loopback, args.expect_version)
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
