"""Check the published prime to square-root record and exercise a hypothetical correction.

No dependency on model responses, private inputs or a network. This script requires
the current navigation package and pinned Lean 4.35.0 Std. It never runs code from
a receipt, imports old oleans or rewrites the historical evidence.
"""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import hashlib
import json
import re
import sqlite3
import subprocess
import sys

RECORD = "c8fbbbb28d9f8ad6312f4155d58bdd0d1d7b54b2008fdb30ccaa3ae1e5acfa16"
PORT = "36aaa2445af265e9da2d80e401bdda9dd9ac13f996e63a6dd2650c649546b8a9"
ROOT = "mathcase_candidate"
SIBLING = "cancel_even_numerator"
FINAL = "sqrt_two_irrational"
STEPS = [
    "two_dvd_square_implies_two_dvd",
    "no_positive_integer_pair",
    "no_natural_square_root_two",
    "no_rational_square_root_two",
    FINAL,
]
DECLS = [STEPS[0], SIBLING] + STEPS[1:]


def check(test, reason):
    if not test:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, expected, *, text=False):
    raw = path.read_bytes()
    if text:
        lf = raw.replace(b"\r\n", b"\n")
        raw = lf if sha(lf) == expected else lf.replace(b"\n", b"\r\n")
    check(sha(raw) == expected, "wrong digest: " + path.name)
    return raw


def records(repo):
    base = repo / "proofs/first-rung/evidence/prime-sqrt2-model-reuse-r2"
    raw = pinned(base / "run-record.json", RECORD, text=True)
    rec = json.loads(raw)
    parent, child = rec["provider_parent"], rec["child_module"]
    for m in (parent, child):
        pinned(base / m["compiled_module_path"], m["compiled_module_sha256"])
    receipt = (
        repo
        / "docs/portable-hero/evidence"
        / parent["run_id"]
        / "lean-receipts"
        / (parent["standard_lean_receipt_id"] + ".json")
    )
    original = json.loads(
        pinned(receipt, parent["standard_lean_receipt_sha256"], text=True)
    )
    source = pinned(
        base / "MathCaseCandidate.lean", parent["generated_source_sha256"], text=True
    )
    check(
        original["kernel_passed"]
        and original["axioms_passed"]
        and original["generated_source_sha256"] == sha(source),
        "wrong parent receipt",
    )
    body = pinned(
        base / "MathCaseSqrtTwoInfiniteDescent.lean", child["source_sha256"], text=True
    ).decode()
    stdout = pinned(
        base / "sqrt2-child-compile.stdout.txt",
        child["compile_stdout_sha256"],
        text=True,
    )
    check(
        child["application"] in body
        and child["compile_exit_code"] == 0
        and child["compiled_theorem"] in stdout.decode(),
        "child mismatch",
    )
    # This is a source-level map of explicit references in ONE pinned file.
    # Reject a different file instead of claiming a general Lean dependency parser.
    clean = re.sub(r"/-.*?-/", "", body, flags=re.S).split("#print")[0]
    dec = list(re.finditer(r"(?m)^theorem (\w+)", clean))
    check([m[1] for m in dec] == DECLS, "unexpected declaration list")
    statements = {ROOT: rec["source_binding"]["statement"]}
    edges = []
    for i, m in enumerate(dec):
        part = clean[m.end() : dec[i + 1].start() if i + 1 < len(dec) else None]
        ty, proof = part.split(":= by", 1)
        statements[m[1]] = " ".join(ty.split())
        for dep in [ROOT] + DECLS:
            if re.search(r"\b" + dep + r"\b", proof):
                edges.append((m[1], dep))
    check(
        set(edges) == set(zip(STEPS, [ROOT] + STEPS[:-1])) | {(STEPS[1], SIBLING)},
        "dependency drift",
    )
    return rec, statements, edges


def recheck(lean, work, statements):
    source = pinned(Path(__file__).with_name("Repair.lean"), PORT, text=True)
    text = source.decode()
    for key in DECLS[:4]:
        ty = text.split("theorem " + key, 1)[1].split(":= by", 1)[0]
        check(" ".join(ty.split()) == statements[key], "arithmetic target changed")

    def invoke(*command):
        proc = subprocess.run(
            [str(lean), *command],
            cwd=work,
            timeout=90,
            encoding="utf-8",
            capture_output=True,
            stdin=subprocess.DEVNULL,
        )
        check(
            proc.returncode == 0 and not proc.stderr.strip(),
            (proc.stdout + proc.stderr)[-800:],
        )
        return proc.stdout.strip()

    version = invoke("--version")
    check(version.startswith("Lean (version 4.35.0,"), "requires Lean 4.35.0")
    (work / "Repair.lean").write_bytes(source)
    lines = invoke("-j1", "Repair.lean").splitlines()
    names = ["positive_divisor_fails"] + [
        "MathCaseInfiniteDescent." + k for k in DECLS[:4]
    ]
    check(len(lines) == len(names), "unexpected compiler output")
    for line, name in zip(lines, names):
        match = re.fullmatch(
            r"'" + re.escape(name) + r"' depends on axioms: \[([^]]+)\]", line
        )
        check(
            match
            and set(match[1].split(", "))
            <= {"propext", "Quot.sound", "Classical.choice"},
            "unexpected axiom, declaration or message",
        )
    return dict(version=version, source=PORT, logs=lines)


def run(repo, lean, work):
    sys.path.insert(0, str(repo))
    from scripts.proof_navigation.versions import Editions
    from scripts.proof_navigation.catalogue import SCHEMA
    from scripts.proof_navigation import shapes

    record, statements, edges = records(repo)
    current = recheck(lean, work, statements)
    index = work / "example.db"
    with closing(sqlite3.connect(index)) as db:
        db.executescript(SCHEMA)
        for key, ty in statements.items():
            db.execute(
                "INSERT INTO node(id,domain,kind,statement) VALUES(?,'number_theory','historical',?)",
                (key, ty),
            )
        db.executemany("INSERT INTO edge VALUES(?,?,'proof')", edges)
        # This separate anchor is the freshly checked counterexample. Never
        # promote a historical module or a statement-only edit to verified.
        negative = "¬ (∀ p n : Nat, 0 < p → p ∣ n ^ 2 → p ∣ n)"
        db.execute(
            "INSERT INTO node(id,domain,kind,statement,verified,anchor_sha) "
            "VALUES('positive_divisor_fails','number_theory','repair',?,1,?)",
            (negative, PORT),
        )
        shapes.build(db)
    mem = Editions(index, initialize=True)
    original = mem.impact(ROOT)
    check(
        original["registered_uses"] == 5 and not original["suspended"],
        "bad original graph",
    )
    proposed = statements[ROOT].replace("p.Prime", "0 < p")

    def observe(m, before, after):
        def image(x):
            return {ROOT: dict(domain="number_theory", statement=x)}

        return m.observe(
            m.head()["token"],
            "case:prime",
            {"source": RECORD, "statement": after},
            image(before),
            image(after),
        )

    change = observe(mem, statements[ROOT], proposed)
    # Reopen the persistent journal. Repeating exactly the same publication is a no-op.
    mem = Editions(index)
    repeat = observe(mem, proposed, proposed)
    check(repeat["reused"] and repeat["token"] == change["token"], "duplicate")
    diff = mem.diff(ROOT)
    check(
        diff["before"]["record"]["statement"] == statements[ROOT]
        and diff["after"]["record"]["statement"] == proposed
        and diff["diff"]
        and diff["history_only"]
        and not diff["proof_credit"],
        "wrong correction diff",
    )
    impact = mem.impact(ROOT)
    check(
        impact["suspended"] == 5
        and impact["rows"][-1]["path"] == list(reversed(STEPS)) + [ROOT],
        "missed dependency",
    )
    check(all(mem.current(x)["status"] == "suspended" for x in STEPS), "stale answer")
    check(mem.current(SIBLING)["status"] == "present", "unrelated step lost")
    with mem._transaction() as db, closing(sqlite3.connect(":memory:")) as active:
        mem._snapshot(db, active)
        ids = {row[0] for row in active.execute("SELECT id FROM node")}
        check(ids == {ROOT, SIBLING, "positive_divisor_fails"}, "wrong current view")
        check(
            ids == {row[0] for row in active.execute("SELECT id FROM vector")},
            "stale vector",
        )
    observe(mem, proposed, statements[ROOT])
    check(
        mem.current(ROOT)["record"]["verified"] == 0
        and mem.impact(ROOT)["suspended"] == 5,
        "restored text incorrectly restored proofs",
    )
    check(len(mem.history(ROOT)) == 3, "lost or duplicate change")
    return dict(
        historical_record_lf=RECORD,
        original_toolchain=record["environment"]["toolchain"],
        recorded_statement=statements[ROOT],
        hypothetical_edit=proposed,
        counterexample=dict(p=4, n=2, square_remainder=2**2 % 4, root_remainder=2 % 4),
        explicit_reference_edges=edges,
        affected=impact["rows"],
        preserved=[SIBLING],
        unchanged_repeat_reused=True,
        history_length=3,
        statement_only_restores_credit=False,
        arithmetic_repair=current,
        historical_only=STEPS[3:],
        original_results_modified=False,
        independent_review=False,
    )


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("repo", "lean", "scratch"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(dir=args.scratch) as folder:
        data = run(args.repo.resolve(), args.lean.resolve(), Path(folder))
    print(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2))
