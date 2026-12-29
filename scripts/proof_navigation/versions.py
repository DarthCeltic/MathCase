"""Keep local statement revisions alongside an immutable navigation index.

Only explicit updates change the active edition. Historical records stay out of
search results and are available through the history, diff and source commands.
"""

import argparse
import difflib
import hashlib
import json
import sqlite3
import sys
import zlib
from collections import deque
from contextlib import closing, contextmanager
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "proof_navigation"

from . import shapes
from .records import digest

SCHEMA = """
CREATE TABLE edition(seq INTEGER PRIMARY KEY, token TEXT UNIQUE NOT NULL,
    created TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));
CREATE TABLE change(seq INTEGER REFERENCES edition, id TEXT, revision TEXT NOT NULL,
    record TEXT, vector_key TEXT, PRIMARY KEY(id,seq), UNIQUE(id,revision));
CREATE TABLE embedding(key TEXT PRIMARY KEY, dense BLOB NOT NULL);
CREATE TABLE current(id TEXT PRIMARY KEY, seq INTEGER NOT NULL,
    FOREIGN KEY(id,seq) REFERENCES change(id,seq));
"""


def directory(base):
    return base.with_name(base.name + ".editions")


def _file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _head(db):
    return db.execute(
        "SELECT seq,token FROM edition ORDER BY seq DESC LIMIT 1"
    ).fetchone()


class Editions:
    def __init__(self, base, *, initialize=False):
        self.base = Path(base).resolve(strict=True)
        self.folder = directory(self.base)
        self.file = self.folder / "history.sqlite"
        self.stat = self._stamp()
        self.base_id = digest(
            [
                "proof-navigation.editions.v1",
                _file_hash(self.base),
                _file_hash(Path(shapes.__file__)),
            ]
        )
        if initialize:
            with closing(
                sqlite3.connect(self.base.as_uri() + "?mode=ro", uri=True)
            ) as check:
                if not check.execute(
                    "SELECT 1 FROM metadata WHERE key='vectors'"
                ).fetchone():
                    raise ValueError("expected a complete proof index")
            self.folder.mkdir()
            with closing(sqlite3.connect(self.file)) as db, db:
                db.executescript(SCHEMA)
                db.execute(
                    "INSERT INTO edition(seq,token) VALUES(0,?)", (self.base_id,)
                )
        with self._transaction() as db:
            if (
                db.execute(
                    "SELECT count(*) FROM original.metadata WHERE key='vectors'"
                ).fetchone()[0]
                != 1
            ):
                raise ValueError("expected a complete proof index")

    def _stamp(self):
        s = self.base.stat()
        for ext in ("-wal", "-journal"):
            if Path(str(self.base) + ext).exists():
                raise ValueError("base must be a sealed snapshot")
        return s.st_ino, s.st_size, s.st_mtime_ns

    @contextmanager
    def _transaction(self, write=False):
        # Both paths must already exist. A missing history must never create
        # an empty database and silently resurrect entries from the base.
        mode = "rw" if write else "ro"
        with (
            closing(
                sqlite3.connect(self.file.as_uri() + "?mode=" + mode, uri=True)
            ) as db,
            db,
        ):
            db.execute("PRAGMA foreign_keys=ON")
            db.execute(
                "ATTACH DATABASE ? AS original", (self.base.as_uri() + "?mode=ro",)
            )
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            if self._stamp() != self.stat or db.execute(
                "SELECT token FROM edition WHERE seq=0"
            ).fetchone() != (self.base_id,):
                raise ValueError("base or encoder changed. Refuse to mix editions")
            yield db
            if self._stamp() != self.stat:
                raise ValueError("base changed during lookup")

    def head(self):
        with self._transaction() as db:
            n, h = _head(db)
            return dict(edition=n, token=h)

    def current(self, key):
        """Inspect an ID, including why a proof is missing from the active index."""
        with self._transaction() as db:
            seq, token = _head(db)
            row = self._at(db, key, seq)
            if row["edition"] == 0 and row["record"] and seq:
                cause = db.execute(
                    """WITH RECURSIVE deps(id) AS (
                    SELECT ? UNION SELECT e.dst FROM deps JOIN original.edge e
                    ON e.src=deps.id WHERE e.kind='proof')
                    SELECT id FROM deps JOIN current USING(id) ORDER BY id LIMIT 1""",
                    (key,),
                ).fetchone()
                if cause:
                    row.update(
                        record=None, status="suspended", changed_dependency=cause[0]
                    )
            return dict(row, current=token, proof_credit=False)

    def impact(self, key, *, limit=50, references=None):
        """Explain the withdrawal of one source in the *original* proof graph.

        A path is an evidence dependency, never an assertion of mathematical
        necessity. Do not count an overwritten source as a suspended proof.
        One shortest path per affected ID, deterministic even for cycles.
        """
        if not isinstance(key, str) or not key.strip():
            raise ValueError("expected a source ID")
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        with self._transaction() as db:
            seq, token = _head(db)
            root = self._at(db, key, seq)
            endpoint = None
            if root["status"] == "absent" and references is not None:
                from .dependency_audit import reference

                endpoint = reference(db, key, references)
                root["status"] = "reference_only"
            if root["status"] == "absent":
                raise ValueError("unknown source ID")
            changed = bool(root["edition"])
            previous = {key: None}
            queue = deque([key])
            rows = []
            suspended = superseded = missing = 0
            while queue:
                via = queue.popleft()
                for (user,) in db.execute(
                    "SELECT src FROM original.edge WHERE dst=? AND kind='proof' ORDER BY src",
                    (via,),
                ):
                    if user in previous:
                        continue
                    previous[user] = via
                    queue.append(user)
                    record = self._at(db, user, seq)
                    if not record["edition"] and record["status"] == "absent":
                        # A missing endpoint may still have incoming links.
                        missing += 1
                        continue
                    if record["edition"]:
                        status = "superseded"
                        superseded += 1
                    elif changed:
                        status = "suspended"
                        suspended += 1
                    else:
                        status = "recorded_use"
                    if len(rows) < limit:
                        path = [user]
                        while previous[path[-1]] is not None:
                            path.append(previous[path[-1]])
                        rows.append(dict(id=user, status=status, path=path))
            return dict(
                source_id=key,
                source_status=root["status"],
                reference=endpoint,
                edition=seq,
                current=token,
                changed=changed,
                registered_uses=len(previous) - 1 - missing,
                missing_nodes=missing,
                suspended=suspended,
                superseded=superseded,
                rows=rows,
                proof_credit=False,
                truncated=len(previous) - 1 - missing > len(rows),
            )

    def _at(self, db, key, at):
        row = db.execute(
            "SELECT seq,revision,record FROM change WHERE id=? AND seq<=? "
            "ORDER BY seq DESC LIMIT 1",
            (key, at),
        ).fetchone()
        if row:
            n, revision, data = row
            return dict(
                id=key,
                edition=n,
                revision=revision,
                status="deleted" if data is None else "present",
                record=json.loads(data) if data is not None else None,
            )
        raw = db.execute(
            "SELECT statement,domain,kind,method,verified,anchor_sha,ast,areas "
            "FROM original.node WHERE id=?",
            (key,),
        ).fetchone()
        if not raw:
            return dict(id=key, edition=0, revision=None, status="absent", record=None)
        doc = dict(
            zip(
                (
                    "statement",
                    "domain",
                    "kind",
                    "method",
                    "verified",
                    "anchor_sha",
                    "ast",
                    "areas",
                ),
                raw,
            )
        )
        return dict(
            id=key, edition=0, revision=self.base_id, status="present", record=doc
        )

    def history(self, key):
        with self._transaction() as db:
            events = [0] + [
                r[0]
                for r in db.execute(
                    "SELECT seq FROM change WHERE id=? ORDER BY seq", (key,)
                )
            ]
            return [
                dict(
                    self._at(db, key, n),
                    history_only=True,
                    proof_credit=False,
                    recorded=db.execute(
                        "SELECT created FROM edition WHERE seq=?", (n,)
                    ).fetchone()[0],
                )
                for n in events
            ]

    def diff(self, key, before=None, after=None):
        with self._transaction() as db:
            top, token = _head(db)
            if after is None:
                after = top
            if before is None:
                row = db.execute(
                    "SELECT max(seq) FROM change WHERE id=? AND seq<=?", (key, after)
                ).fetchone()
                before = max(0, (row[0] or 0) - 1)
            if not 0 <= before <= after <= top:
                raise ValueError("invalid edition interval")
            left, right = (self._at(db, key, n) for n in (before, after))

            def lines(v):
                return ((v["record"] or {}).get("statement") or "").splitlines(
                    keepends=True
                )

            return dict(
                source_id=key,
                current=token,
                compared=[before, after],
                before=left,
                after=right,
                history_only=True,
                proof_credit=False,
                diff=list(
                    difflib.unified_diff(
                        lines(left), lines(right), str(before), str(after), lineterm=""
                    )
                ),
            )

    def publish(self, parent, changes):
        """Compare and swap a batch. Deletions are explicit, never inferred from missing rows."""
        if not isinstance(changes, list) or not changes:
            raise ValueError("empty publication")
        if any(
            isinstance(c, dict) and str(c.get("id", "")).startswith("manifest:")
            for c in changes
        ):
            raise ValueError("manifest IDs can only be updated by sync")
        with self._transaction(True) as db:
            return self._batch(db, parent, changes)

    def source(self, feed, at=None):
        """Latest source snapshot at an edition. No fetch and no writes on read."""
        with self._transaction() as db:
            if not db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='observation'"
            ).fetchone():
                return None
            row = db.execute(
                """SELECT seq,token,fingerprint,payload FROM observation
                JOIN edition USING(seq) WHERE feed=? AND seq<=? ORDER BY seq DESC LIMIT 1""",
                (feed, _head(db)[0] if at is None else at),
            ).fetchone()
            if not row:
                return None
            seq, token, stamp, raw = row
            payload = json.loads(zlib.decompress(raw))
            if digest([feed, payload]) != stamp:
                raise ValueError("source receipt mismatch")
            return dict(edition=seq, token=token, receipt=stamp, payload=payload)

    def sync(self, manifest):
        """Detect changes in a sealed, complete source manifest. Preserve missing IDs as tombstones."""
        if (
            not isinstance(manifest, dict)
            or set(manifest) != {"source", "revision", "records", "sha256"}
            or not isinstance(manifest["records"], list)
        ):
            raise ValueError("expected a sealed complete manifest")
        if (
            digest({k: v for k, v in manifest.items() if k != "sha256"})
            != manifest["sha256"]
        ):
            raise ValueError("manifest digest mismatch")
        name, rev = manifest["source"], manifest["revision"]
        if not all(
            isinstance(x, str) and x and x.strip() == x and len(x) <= 160
            for x in (name, rev)
        ):
            raise ValueError("bad source identity")
        parent = self.head()["token"]
        feed = "manifest:" + name
        previous = self.source(feed)
        old = previous["payload"] if previous else {}

        def images(data):
            out = {}
            for row in data.get("records", []):
                if (
                    not isinstance(row, dict)
                    or set(row) != {"id", "statement", "domain"}
                    or not isinstance(row["id"], str)
                    or not row["id"].strip()
                ):
                    raise ValueError("bad source record")
                key = feed + ":" + digest([name, row["id"]])
                if key in out:
                    raise ValueError("duplicate source ID")
                out[key] = dict(statement=row["statement"], domain=row["domain"])
            return out

        return self._observe(parent, feed, manifest, images(old), images(manifest), rev)

    def observe(self, parent, feed, payload, before, after):
        """Atomically record a complete source delta and rotate the query cache.

        The two maps cover the same fully enumerated scope (e.g. changed files).
        Omit unchanged files from BOTH. Only an explicit before image can retire
        a record. A first encounter preserves that image for historical diffs.
        """
        if (
            not isinstance(feed, str)
            or not feed.strip()
            or not isinstance(payload, dict)
            or feed.startswith("manifest:")
            or any(
                not isinstance(k, str) or k.startswith("manifest:")
                for k in before.keys() | after.keys()
            )
        ):
            raise ValueError("bad source receipt")
        return self._observe(parent, feed, payload, before, after, None)

    @staticmethod
    def _ensure_revisions(db):
        """Bind revisions recorded before the revision table was introduced.

        Run once inside the same write transaction as the manifest update.
        A corrupted observation or conflicting historical binding aborts it.
        """
        if db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='source_revision'"
        ).fetchone():
            return
        db.execute("""CREATE TABLE source_revision(
            feed TEXT, revision TEXT, fingerprint TEXT NOT NULL, PRIMARY KEY(feed,revision))""")
        rows = db.execute(
            "SELECT feed, fingerprint, payload FROM observation WHERE feed GLOB 'manifest:*' ORDER BY seq"
        )
        for feed, stamp, raw in rows:
            try:
                payload = json.loads(zlib.decompress(raw))
            except (ValueError, zlib.error) as exc:
                raise ValueError("invalid stored manifest") from exc
            if (
                not isinstance(payload, dict)
                or digest([feed, payload]) != stamp
                or feed.removeprefix("manifest:") != payload.get("source")
                or not isinstance(payload.get("revision"), str)
                or not payload["revision"].strip()
                or digest({k: v for k, v in payload.items() if k != "sha256"})
                != payload.get("sha256")
            ):
                raise ValueError("stored manifest digest mismatch")
            Editions._bind_revision(db, feed, payload["revision"], stamp)

    @staticmethod
    def _bind_revision(db, feed, revision, stamp):
        known = db.execute(
            "SELECT fingerprint FROM source_revision WHERE feed=? AND revision=?",
            (feed, revision),
        ).fetchone()
        if known and known != (stamp,):
            raise ValueError("source revision changed in place")
        if not known:
            db.execute(
                "INSERT INTO source_revision VALUES(?,?,?)", (feed, revision, stamp)
            )

    def _observe(self, parent, feed, payload, before, after, revision):
        stamp = digest([feed, payload])
        with self._transaction(True) as db:
            n, old = _head(db)
            if old != parent:
                raise ValueError("stale parent")
            db.execute("""CREATE TABLE IF NOT EXISTS observation(
                seq INTEGER PRIMARY KEY REFERENCES edition, feed TEXT NOT NULL,
                fingerprint TEXT NOT NULL, payload BLOB NOT NULL)""")
            last = db.execute(
                "SELECT fingerprint FROM observation WHERE feed=? ORDER BY seq DESC LIMIT 1",
                (feed,),
            ).fetchone()
            if revision is not None:
                self._ensure_revisions(db)
                self._bind_revision(db, feed, revision, stamp)
            seed, updates = [], []
            for key in sorted(before.keys() | after.keys()):
                a, b = before.get(key), after.get(key)
                if any(
                    not isinstance(d, dict) or set(d) != {"statement", "domain"}
                    for d in (a, b)
                    if d is not None
                ):
                    raise ValueError("expected unverified source images")
                row = self._at(db, key, n)
                prior = row["record"]
                if (
                    row["status"] == "absent"
                    and a
                    and revision is None
                    and last != (stamp,)
                ):
                    seed.append(
                        dict(id=key, revision=digest([old, stamp, "before"]), **a)
                    )
                elif (prior and {k: prior[k] for k in ("statement", "domain")}) != a:
                    raise ValueError(
                        "source before image disagrees with current memory"
                    )
                if a != b:
                    updates.append(
                        dict(
                            id=key,
                            revision=digest([old, stamp, "after"]),
                            **(b or {"delete": True}),
                        )
                    )
            if last == (stamp,):
                if before != after:
                    raise ValueError("reused receipt for a change")
                return dict(
                    edition=n,
                    token=old,
                    changed=0,
                    embedded=0,
                    receipt=stamp,
                    reused=True,
                )
            if seed:
                old = self._batch(db, old, seed)["token"]
            result = self._batch(db, old, updates, stamp)
            db.execute(
                "INSERT INTO observation VALUES(?,?,?,?)",
                (
                    result["edition"],
                    feed,
                    stamp,
                    zlib.compress(
                        json.dumps(
                            payload, ensure_ascii=False, separators=(",", ":")
                        ).encode()
                    ),
                ),
            )
            return dict(result, receipt=stamp, reused=False, seeded=len(seed))

    def _batch(self, db, parent, changes, stamp=None):
        n, old = _head(db)
        if old != parent:
            raise ValueError("stale parent")
        pending = {}
        for patch in changes:
            if not isinstance(patch, dict) or not {"id", "revision"} <= patch.keys():
                raise ValueError("expected id and source revision")
            key, rev = patch["id"], patch["revision"]
            if not all(
                isinstance(v, str) and v.strip() == v and 0 < len(v) <= 512
                for v in (key, rev)
            ):
                raise ValueError("bad identity")
            if key in pending or rev == self.base_id:
                raise ValueError("duplicate or reserved revision")
            previous = self._at(db, key, n)
            record = previous["record"]
            if patch.get("delete") is True and set(patch) == {
                "id",
                "revision",
                "delete",
            }:
                if record is None:
                    raise ValueError("absent record")
                pending[key] = (rev, None, None)
                continue
            if set(patch) != {"id", "revision", "domain", "statement"}:
                raise ValueError("only unverified source statements can be published")
            text, domain = patch["statement"], patch["domain"]
            if (
                not isinstance(text, str)
                or not text.strip()
                or not isinstance(domain, str)
                or not domain.strip()
                or domain == "unknown"
                or not shapes.signature(text)
            ):
                raise ValueError("bad source statement")
            if record and (text, domain) == (record["statement"], record["domain"]):
                raise ValueError("no change")
            doc = dict(
                statement=text,
                domain=domain,
                kind="statement",
                verified=0,
                method=None,
                anchor_sha=None,
                ast=None,
                areas=None,
            )
            pending[key] = (rev, doc, digest([shapes.signature(text), None]))
        token = digest([old, sorted(pending.items())] + ([stamp] if stamp else []))
        db.execute("INSERT INTO edition(seq,token) VALUES(?,?)", (n + 1, token))
        embedded = 0
        for key, (rev, doc, vector) in pending.items():
            if doc:
                sig = shapes.signature(doc["statement"])
                if not db.execute(
                    "SELECT 1 FROM embedding WHERE key=?", (vector,)
                ).fetchone():
                    plain = db.execute(
                        "SELECT v.dense FROM original.vector v JOIN original.node n "
                        "ON n.id=v.id WHERE v.id=? AND v.signature=? AND n.method IS NULL",
                        (key, sig),
                    ).fetchone()
                    dense = plain[0] if plain else shapes.packed(sig)
                    embedded += int(not plain)
                    db.execute("INSERT INTO embedding VALUES(?,?)", (vector, dense))
            db.execute(
                "INSERT INTO change VALUES(?,?,?,?,?)",
                (
                    n + 1,
                    key,
                    rev,
                    None if doc is None else json.dumps(doc, ensure_ascii=False),
                    vector,
                ),
            )
            db.execute(
                "INSERT INTO current VALUES(?,?) ON CONFLICT(id) DO UPDATE SET seq=excluded.seq",
                (key, n + 1),
            )
        return dict(edition=n + 1, token=token, changed=len(pending), embedded=embedded)

    def _snapshot(self, db, memory):
        # Only this process's in-memory copy is changed. Every SQL lookup in
        # route.plan, including proof dependencies, sees the same current view.
        db.backup(memory, name="original")
        memory.execute("PRAGMA temp_store=MEMORY")
        now = {
            k: (rev, json.loads(text) if text else None, blob)
            for k, rev, text, blob in db.execute(
                "SELECT c.id,c.revision,c.record,b.dense FROM current a JOIN change c USING(id,seq) "
                "LEFT JOIN embedding b ON b.key=c.vector_key"
            )
        }
        memory.execute("CREATE TEMP TABLE withdrawn(id TEXT PRIMARY KEY)")
        memory.executemany("INSERT INTO withdrawn VALUES(?)", ((k,) for k in now))
        memory.execute("""WITH RECURSIVE invalid(id) AS (
            SELECT id FROM withdrawn UNION
            SELECT edge.src FROM invalid JOIN edge ON edge.dst=invalid.id WHERE edge.kind='proof')
            INSERT OR IGNORE INTO withdrawn SELECT id FROM invalid""")
        memory.execute("DELETE FROM edge WHERE src IN withdrawn OR dst IN withdrawn")
        memory.execute("DELETE FROM vector WHERE id IN withdrawn")
        memory.execute("DELETE FROM node WHERE id IN withdrawn")
        for key, (_, doc, blob) in now.items():
            if doc is None:
                continue
            memory.execute(
                "INSERT INTO node(id,domain,kind,statement) VALUES(?,?,?,?)",
                (key, doc["domain"], "statement", doc["statement"]),
            )
            text = doc["statement"]
            sig = shapes.signature(text)
            memory.execute(
                "INSERT INTO vector VALUES(?,?,?,?,?,?)",
                (
                    key,
                    sig,
                    digest(sig.encode()),
                    digest(text.encode()),
                    "surface",
                    blob,
                ),
            )
        memory.execute("INSERT INTO metadata VALUES('live_edition',?)", (_head(db)[1],))
        memory.commit()
        memory.execute("PRAGMA query_only=ON")
        return now

    def plan(self, request, *, manifest=None):
        from .route import plan
        from .router import Router
        from .shifts import validate

        observed = (
            self.sync(json.loads(Path(manifest).read_text(encoding="utf-8-sig")))
            if manifest
            else None
        )
        with self._transaction() as db:
            seq, token = _head(db)
            if observed and token != observed["token"]:
                raise ValueError("source changed before lookup")
            reviews = request.get("reviewed_obstructions", [])
            if seq == 0:
                r = Router(self.base, reviews)
            else:
                # The frozen router owns a read-only file. Bind the same policy
                # methods to a transient, current-only database for this request.
                class Current(Router):
                    def __init__(self, view):
                        self.db = view
                        self.receipts = [validate(x) for x in reviews]
                        self.exclusions = None
                        self.index = shapes.Index(view)

                view = sqlite3.connect(":memory:")
                try:
                    self._snapshot(db, view)
                    r = Current(view)
                except BaseException:
                    view.close()
                    raise
            try:
                out = plan(r, request)
                for hit in out["context"]:
                    revision = self._at(db, hit["id"], seq)
                    hit["source_revision"] = revision["revision"]
                    hit["changed_at"] = revision["edition"]
                out["current_memory"] = dict(
                    edition=seq, token=token, base=self.base_id, history_included=False
                )
                if observed:
                    out["current_memory"]["source_receipt"] = observed["receipt"]
                out["cache_key"] = digest(
                    [
                        token,
                        out["query_sha256"],
                        out["policy"],
                        out["route_sha256"],
                        _file_hash(Path(__file__)),
                    ]
                )
                return out
            finally:
                r.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("index", type=Path)
    cmds = p.add_subparsers(dest="command", required=True)
    for name in (
        "init",
        "head",
        "publish",
        "sync",
        "source",
        "current",
        "history",
        "diff",
        "impact",
    ):
        sub = cmds.add_parser(name)
        if name in ("publish", "sync"):
            sub.add_argument("batch", type=Path)
        if name == "source":
            sub.add_argument("feed")
            sub.add_argument("--at", type=int)
        if name in ("current", "history", "diff", "impact"):
            sub.add_argument("id")
        if name == "impact":
            sub.add_argument("--limit", type=int, default=50)
            sub.add_argument("--references", type=Path)
        if name == "diff":
            sub.add_argument("--before", type=int)
            sub.add_argument("--after", type=int)
    a = p.parse_args()
    store = Editions(a.index, initialize=a.command == "init")
    if a.command == "publish":
        data = json.loads(a.batch.read_text(encoding="utf-8-sig"))
        result = store.publish(data["parent"], data["changes"])
    elif a.command == "sync":
        result = store.sync(json.loads(a.batch.read_text(encoding="utf-8-sig")))
    elif a.command == "source":
        result = store.source(a.feed, a.at)
    elif a.command == "current":
        result = store.current(a.id)
    elif a.command == "impact":
        result = store.impact(a.id, limit=a.limit, references=a.references)
    elif a.command == "history":
        result = store.history(a.id)
    elif a.command == "diff":
        result = store.diff(a.id, a.before, a.after)
    else:
        result = store.head()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
