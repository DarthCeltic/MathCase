"""Live-run aid: sample declarations, ask Lean for `#print axioms`, and compare with the stored axiom lists.

Nothing here runs Lean. `make_probe` writes a .lean file; whoever runs it (in the no-network container, with the
target's toolchain) passes the printed output to `compare`.
"""
from __future__ import annotations

import json
import re
import sqlite3

ANSWER = re.compile(r"'([^']+)' (?:depends on axioms: \[(.*?)\]|does not depend on any axioms)")


def make_probe(conn: sqlite3.Connection, repo: str, n: int = 20, extra: list[str] | None = None) -> tuple[str, list[tuple[str, str]]]:
    """Pick a deterministic sample: every kind present, at least two inductives with one mutual block when they exist,
    and the declarations with the most axioms (the cases a wrong walk would get wrong). Returns (lean text, [(id, class)])."""
    rows = conn.execute(
        "SELECT decl_id, kind, ind_block, axioms_used, module FROM nodes WHERE repo=? AND fidelity='kernel_olean' "
        "AND is_private=0 AND is_auxiliary=0 ORDER BY decl_id", (repo,)).fetchall()
    chosen: list[tuple[str, str]] = []
    seen: set[str] = set()

    def take(decl_id: str, label: str) -> None:
        if decl_id not in seen and len(chosen) < n:
            seen.add(decl_id); chosen.append((decl_id, label))

    for decl_id in extra or []:
        take(decl_id, "requested")
    mutual = [r for r in rows if r[1] == "inductive" and r[2] and len(json.loads(r[2])) > 1]
    single = [r for r in rows if r[1] == "inductive" and not (r[2] and len(json.loads(r[2])) > 1)]
    for r in mutual[:1]:
        take(r[0], "mutual")
    for r in single[:2]:
        take(r[0], "inductive")
    for kind in ("axiom", "theorem", "def", "opaque", "constructor", "recursor"):
        for r in [x for x in rows if x[1] == kind][:2]:
            take(r[0], kind)
    heavy = sorted(rows, key=lambda r: (-len(json.loads(r[3] or "[]")), r[0]))
    for r in heavy:
        take(r[0], "many-axioms")
    mods = sorted({r[4] for r in rows if r[0] in seen})
    lines = [f"import {m}" for m in mods] + [""] + [f"#print axioms {d}" for d, _ in chosen]
    return "\n".join(lines) + "\n", chosen


def parse_output(text: str) -> dict[str, list[str]]:
    """Map name -> axiom list from Lean's messages (`'X' depends on axioms: [a, b]` / `does not depend on any axioms`)."""
    out: dict[str, list[str]] = {}
    for m in ANSWER.finditer(text):
        out[m.group(1)] = sorted(a.strip() for a in (m.group(2) or "").split(",") if a.strip())
    return out


def compare(conn: sqlite3.Connection, repo: str, lean_output: str) -> dict:
    printed = parse_output(lean_output)
    mismatches, matched, missing = [], 0, []
    for name, axioms in printed.items():
        row = conn.execute("SELECT axioms_used FROM nodes WHERE repo=? AND decl_id=? AND fidelity='kernel_olean'", (repo, name)).fetchone()
        if row is None:
            missing.append(name)
        elif sorted(json.loads(row[0])) == axioms:
            matched += 1
        else:
            mismatches.append({"decl_id": name, "stored": sorted(json.loads(row[0])), "printed": axioms})
    return {"compared": len(printed), "matched": matched, "mismatches": mismatches, "missing": missing}
