"""Register imported Lean theorems separately from bibliographic and recorded edges."""

import argparse
import collections
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "proof_navigation"

from .records import digest
from .station import norm


def domain(name):
    root = name.split(".")[0]
    if root in ("List", "Array", "Vector"):
        return "combinatorics"
    if root in ("Int", "Nat"):
        return "number_theory"
    if root == "Fin":
        return "finite_structures"
    if root in ("Option", "Prod", "Sum"):
        return "type_theory"
    if root == "Function":
        return "functions"
    return "logic"


def register(db, lines, excluded):
    if db.execute("SELECT count(*) FROM node WHERE verified=1").fetchone()[0]:
        raise ValueError("already registered")
    used = 0
    for raw in lines:
        obj = json.loads(raw)
        if set(obj["axioms"]) - {"propext", "Quot.sound", "Classical.choice"}:
            raise ValueError("nonstandard axiom")
        ty = obj["type"]
        if norm(ty) in excluded or norm(ty.split(", ")[-1]) in excluded:
            continue
        name = "lean:" + obj["id"]
        db.execute(
            "INSERT INTO node VALUES(?,?,?,?,?,?,?,?,?)",
            (
                name,
                domain(obj["id"]),
                None,
                "Std",
                ty,
                obj["method"],
                obj["shape"],
                1,
                digest(obj),
            ),
        )
        db.executemany(
            "INSERT OR IGNORE INTO edge VALUES(?,?,'proof')",
            ((name, "lean:" + s) for s in obj["deps"]),
        )
        used += 1
    db.execute("CREATE INDEX e_reverse ON edge(dst,kind)")
    db.execute("CREATE INDEX anchors ON node(verified,method) WHERE verified=1")
    return used


def distance(db, ref, limit=5):
    """Only proof-use edges count. Absence of a path is unknown."""
    pending = collections.deque([(ref, 0)])
    seen = set()
    while pending:
        x, d = pending.popleft()
        if x in seen:
            continue
        seen.add(x)
        row = db.execute("SELECT verified FROM node WHERE id=?", (x,)).fetchone()
        if row and row[0] == 1:
            return d
        if d < limit:
            pending.extend(
                (y, d + 1)
                for (y,) in db.execute(
                    "SELECT dst FROM edge WHERE src=? AND kind='proof'", (x,)
                )
            )
    return None


def build_index(path, export=None, catalogue=None):
    """Create a new index. Only trusted export records can serve as theorem anchors."""
    from .catalogue import SCHEMA, ingest
    from .shapes import build

    raw = export.read_bytes() if export is not None else None
    path.touch(exist_ok=False)
    try:
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript(SCHEMA)
            if catalogue is not None:
                ingest(db, catalogue)
            if raw is None:
                build(db, allow_empty=True)
                return 0
            count = register(db, raw.decode("utf-8-sig").splitlines(), set())
            db.execute("INSERT INTO metadata VALUES(?,?)", ("export", digest(raw)))
            build(db)
            return count
    except BaseException:
        path.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path, help="New SQLite file")
    parser.add_argument(
        "--catalogue", type=Path, help="Root of a local manifest collection"
    )
    parser.add_argument(
        "--export", type=Path, help="Trusted Export.lean output in JSON Lines format"
    )
    parser.add_argument(
        "--empty", action="store_true", help="Start with no imported records"
    )
    args = parser.parse_args()
    if args.empty == bool(args.export or args.catalogue):
        parser.error("choose --empty or at least one of --export and --catalogue")
    count = build_index(args.index, args.export, args.catalogue)
    print("Registered", count, "theorem anchors")
