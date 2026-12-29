"""Audit one-hop Std dependencies with pinned Lean. Never expand the benchmark candidate pool."""

from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import sqlite3
import subprocess
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "proof_navigation"

from .records import digest, read

# Only a list of names goes to Lean. Never execute index text as code.
_DRIVER = r"""
set_option maxHeartbeats 0 in
run_cmd Lean.Elab.Command.liftTermElabM do
  let env ← getEnv
  let modules := env.header.moduleNames
  let imports := reachable env (reachable env {} `Init) `Std
  let mut wants : Std.HashSet String := {}
  for line in (← IO.FS.lines "names.txt") do
    wants := wants.insert line.trimAscii.toString
  let mut selected : Array Name := #[]
  for (n, ci) in env.constants do
    let .thmInfo _ := ci | continue
    if ci.isUnsafe || !wants.contains n.toString then continue
    let some idx := env.getModuleIdxFor? n | continue
    unless imports.contains modules[idx]! do continue
    selected := selected.push n
  for n in selected.qsort Name.lt do
    let some (.thmInfo v) := env.find? n | continue
    let some idx := env.getModuleIdxFor? n | continue
    let refs := v.value.getUsedConstants.qsort Name.lt
    let deps := (refs.filter (theoremRef env)).map (fun d => d.toString)
    let axioms ← Lean.collectAxioms n
    let obj := Json.mkObj [
      ("name", toJson n.toString), ("module", toJson modules[idx]!.toString),
      ("type", toJson (toString (← Lean.Meta.ppExpr v.type))),
      ("deps", toJson deps), ("axioms", toJson (axioms.map (fun d => d.toString))),
      ("internal", toJson (n.isInternalDetail || isPrivateName n))]
    IO.println obj.compress

end SteeringExport
"""


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def inventory(db, schema="main"):
    if schema not in ("main", "original"):
        raise ValueError("unexpected database")
    nodes = {
        name: ty
        for name, ty in db.execute(
            f"SELECT id, statement FROM {schema}.node WHERE verified=1 AND kind='Std'"
        )
    }
    edges = {}
    for src, dst in db.execute(
        f"SELECT src,dst FROM {schema}.edge WHERE kind='proof' ORDER BY src,dst"
    ):
        if src in nodes:
            edges.setdefault(src, set()).add(dst)
    require(nodes and edges, "empty Std proof graph")
    return nodes, edges


def reference(db, key, receipt):
    """Look up evidence only. Metadata and hashes bind it to the original corpus."""
    data = read(receipt)
    require(
        data["usable_for_routing"] is False and data["proof_credit"] is False,
        "only inspection evidence accepted",
    )
    meta = dict(db.execute("SELECT key,value FROM original.metadata"))
    require(
        digest(meta) == data["index_metadata_sha"], "mismatched dependency inventory"
    )
    nodes, edges = inventory(db, "original")
    require(
        digest({k: sorted(v) for k, v in edges.items()}) == data["original_edges_sha"],
        "mismatched dependency edges",
    )
    require(any(key in v for v in edges.values()), "unreferenced declaration")
    matches = [row for row in data["endpoints"] if row["id"] == key]
    require(
        len(matches) == 1 and key not in nodes and matches[0]["registered"] is False,
        "expected one missing endpoint",
    )
    return matches[0]


def inspect_edges(nodes, edges, lines):
    refs = Counter(x for dests in edges.values() for x in dests)
    wanted = set(nodes) | refs.keys()
    evidence = {}
    for line in lines:
        row = json.loads(line)
        key = "lean:" + row["name"]
        require(
            key in wanted and key not in evidence, "unknown or ambiguous declaration"
        )
        require(row["module"].split(".")[0] in {"Std", "Init"}, "non-Std module")
        require(
            not set(row["axioms"]) - {"propext", "Quot.sound", "Classical.choice"},
            "unexpected axiom",
        )
        if key in nodes:
            require(nodes[key] == row["type"], "registered statement drift: " + key)
            require(
                edges.get(key, set()) == {"lean:" + d for d in row["deps"]},
                "recorded proof dependencies differ: " + key,
            )
        evidence[key] = dict(
            id=key,
            module=row["module"],
            type_sha=digest(row["type"].encode()),
            used_by=refs[key],
            internal=row["internal"],
            axioms=sorted(row["axioms"]),
            registered=key in nodes,
            dependencies_sha=digest(sorted(row["deps"])),
        )
    require(
        not (set(nodes) - evidence.keys()),
        "registered theorem missing in pinned imports",
    )
    extra = refs.keys() - nodes.keys()
    return dict(
        original_nodes=len(nodes),
        original_edges=sum(refs.values()),
        previously_connected=sum(refs[k] for k in nodes),
        resolved_edges=sum(refs[k] for k in evidence),
        missing_endpoints=len(extra),
        resolved_endpoints=len(extra & evidence.keys()),
        unresolved=sorted(wanted - evidence.keys()),
        most_used_new=sorted(
            (evidence[k] for k in extra & evidence.keys()),
            key=lambda x: (-x["used_by"], x["id"]),
        )[:20],
        endpoints=[evidence[k] for k in sorted(evidence)],
        proof_credit=False,
        usable_for_routing=False,
        scope="one-hop Std declarations only",
    )


def run(db_path, lean, scratch):
    binary = str(lean.resolve(strict=True))
    export = Path(__file__).with_name("Export.lean").read_text(encoding="utf-8")
    preface, marker, _ = export.partition("set_option maxHeartbeats 0 in")
    require(marker and "def theoremRef" in preface, "unexpected exporter")
    driver = preface + _DRIVER
    with closing(
        sqlite3.connect(db_path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.execute("BEGIN")
        nodes, edges = inventory(db)
        meta = dict(db.execute("SELECT key,value FROM metadata"))
    names = sorted(set(nodes).union(*edges.values()))
    require(
        all(
            n.startswith("lean:")
            and n[5:]
            and len(n) < 2048
            and not any(c in n for c in "\n\r\0")
            for n in names
        ),
        "invalid name",
    )
    with TemporaryDirectory(dir=scratch) as temp:

        def command(args):
            p = subprocess.run(
                [binary] + args,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                cwd=temp,
                timeout=180,
                encoding="utf8",
            )
            require(
                p.returncode == 0 and not p.stderr.strip(),
                (p.stdout + p.stderr)[-1400:],
            )
            return p.stdout

        version = command(["--version"]).strip()
        require(version.startswith("Lean (version 4.35.0,"), "expected Lean 4.35.0")
        Path(temp, "OneHop.lean").write_text(driver, encoding="utf8")
        Path(temp, "names.txt").write_text(
            "".join(n[5:] + "\n" for n in names), encoding="utf8"
        )
        lines = command(["-j1", "OneHop.lean"])
    out = inspect_edges(nodes, edges, lines.splitlines())
    return dict(
        out,
        version=version,
        driver_sha=digest(driver.encode()),
        index_metadata_sha=digest(meta),
        original_edges_sha=digest({k: sorted(v) for k, v in edges.items()}),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("index", "lean", "scratch", "output"):
        ap.add_argument(name, type=Path)
    args = ap.parse_args()
    data = run(args.index, args.lean, args.scratch)
    with args.output.open("x", encoding="utf8") as f:
        json.dump(
            dict(data=data, sha256=digest(data)), f, ensure_ascii=False, sort_keys=True
        )
    print({k: v for k, v in data.items() if not isinstance(v, list)})
