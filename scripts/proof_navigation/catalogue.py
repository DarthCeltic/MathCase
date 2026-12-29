"""Import a manifest, never crawl the archive. Missing proof data stays missing."""

import argparse
import hashlib
import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
PRAGMA journal_mode=DELETE;
PRAGMA temp_store=MEMORY;
PRAGMA cache_size=-100000;
CREATE TABLE node(id TEXT PRIMARY KEY,domain TEXT NOT NULL,areas TEXT,kind TEXT NOT NULL,
    statement TEXT,method TEXT,ast TEXT,verified INTEGER DEFAULT 0 CHECK(verified IN (0,1)),
    anchor_sha TEXT) WITHOUT ROWID;
CREATE TABLE edge(src TEXT,dst TEXT,kind TEXT,PRIMARY KEY(src,dst,kind)) WITHOUT ROWID;
CREATE TABLE provenance(name TEXT PRIMARY KEY,sha256 TEXT,rows INTEGER);
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
"""


def verified_lines(base, name, wanted, db, pace=18):
    path = (base / name).resolve(strict=True)
    if not path.is_relative_to(base.resolve()):
        raise ValueError("outside manifest")
    h = hashlib.sha256()
    i = total = 0
    start = time.monotonic()
    with path.open("rb", buffering=2**20) as f:
        for row in f:
            h.update(row)
            total += len(row)
            i += 1
            if i % 4096 == 0 and pace:
                time.sleep(max(0, total / (pace * 2**20) - (time.monotonic() - start)))
            yield json.loads(row)
    expected = wanted.get("entries", wanted.get("lines"))
    if h.hexdigest() != wanted["sha256"] or type(expected) is not int or i != expected:
        raise ValueError("source changed: " + name)
    db.execute("INSERT INTO provenance VALUES(?,?,?)", (name, h.hexdigest(), i))


def ingest(db, root):
    cat = root / "library/catalogue"
    ext = root / "external"

    def manifest(name):
        raw = (cat / (name + ".json")).read_bytes()
        db.execute(
            "INSERT INTO metadata VALUES(?,?)", (name, hashlib.sha256(raw).hexdigest())
        )
        return json.loads(raw)

    summary = manifest("OVERVIEW")["collections"]
    groups = manifest("COLLECTIONS")["collections"]
    for g in groups:
        name = g["name"]
        if not g["entries"]:
            continue
        if db.execute(
            "SELECT 1 FROM metadata WHERE key=?", ("done:" + name,)
        ).fetchone():
            continue
        n = g["entries"] - summary[name]["no_area"]
        if n == 0:
            continue
        sources = (
            [(cat, name + ".jsonl", g)]
            if g["store"] == "repo"
            else [(ext, k["path"], k) for k in g["external"]["files"]]
        )
        total = 0
        for base, path, stamp in sources:
            batch = []
            for row in verified_lines(base, path, stamp, db):
                areas = row.get("areas") or {}
                if not areas:
                    continue
                if isinstance(areas, list):
                    areas = dict.fromkeys(areas, 1)
                domain = sorted(areas, key=lambda a: (-areas[a], a))[0]
                batch.append((row["id"], domain, ",".join(sorted(areas)), row["kind"]))
                total += 1
                if len(batch) == 5000:
                    db.executemany(
                        "INSERT INTO node(id,domain,areas,kind) VALUES(?,?,?,?)", batch
                    )
                    batch = []
            db.executemany(
                "INSERT INTO node(id,domain,areas,kind) VALUES(?,?,?,?)", batch
            )
        if total != n:
            raise ValueError((name, total, n))
        db.execute("INSERT INTO metadata VALUES(?,?)", ("done:" + name, str(total)))
        db.commit()
        print(name, total, flush=True)
    db.execute(
        "INSERT INTO metadata VALUES(?,?)",
        ("classified", db.execute("SELECT count(*) FROM node").fetchone()[0]),
    )
    for g in manifest("PACKAGES")["packages"]:
        name = g["name"]
        if name not in {
            "metamath-set-mm",
            "equational-theories",
            "stacks-project",
            "formal-conjectures",
            "pi-base",
            "antedb",
        }:
            continue
        if db.execute(
            "SELECT 1 FROM metadata WHERE key=?", ("pack:" + name,)
        ).fetchone():
            continue
        count = 0
        for part in g["files"]:
            for row in verified_lines(
                ext, "packages/" + name + "/" + part["name"], part, db
            ):
                count += 1
                text = (row.get("statement") or {}).get("text")
                if text:
                    db.execute(
                        """INSERT INTO node(id,domain,kind,statement) VALUES(?,'unknown','statement',?)
                      ON CONFLICT(id) DO UPDATE SET statement=excluded.statement""",
                        (row["id"], text),
                    )
                for e in row.get("relations", []):
                    db.execute(
                        "INSERT OR IGNORE INTO edge VALUES(?,?,?)",
                        # A source's relation cannot manufacture a theorem-use edge.
                        (row["id"], e["to"], "catalogue:" + e["type"]),
                    )
        if count != g["records"]:
            raise ValueError("package size mismatch: " + name)
        db.execute("INSERT INTO metadata VALUES(?,?)", ("pack:" + name, str(count)))
        db.commit()
        print("statements", name, flush=True)
    db.execute("INSERT INTO metadata VALUES('ingested','1')")
    db.commit()


def build(root, path):
    new = not path.exists()
    db = sqlite3.connect(path)
    try:
        if new:
            db.executescript(SCHEMA)
        elif db.execute("SELECT 1 FROM metadata WHERE key='ingested'").fetchone():
            raise FileExistsError(path)
        else:
            for name in ("OVERVIEW", "COLLECTIONS", "PACKAGES"):
                stamp = db.execute(
                    "SELECT value FROM metadata WHERE key=?", (name,)
                ).fetchone()
                if (
                    stamp
                    and stamp[0]
                    != hashlib.sha256(
                        (root / "library/catalogue" / (name + ".json")).read_bytes()
                    ).hexdigest()
                ):
                    raise ValueError("manifest drift")
            db.execute(
                "DELETE FROM metadata WHERE key IN ('COLLECTIONS','OVERVIEW','PACKAGES','classified')"
            )
        ingest(db, root)
    finally:
        db.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("catalogue", type=Path)
    p.add_argument("db", type=Path)
    a = p.parse_args()
    build(a.catalogue, a.db)
