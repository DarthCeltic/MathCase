"""Structural retrieval only. Dense feature sketches are not proof or equivalence tests."""

import hashlib
import heapq
import math
import re
import sqlite3
import struct
import sys
from functools import lru_cache
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "proof_navigation"

try:
    import numpy as np
except ModuleNotFoundError:
    np = None

from .records import digest

D = 128
TOKEN = re.compile(
    r"[\w]+(?:\.[\w]+)*|↔|→|∧|∨|∀|∃|≠|≤|≥|∈|⊆|∘|∣|[=<>+*/%\-^:()\[\]{}]|[\\][a-z]+"
)
CANON = {
    "forall": "∀",
    "exists": "∃",
    "implies": "→",
    "iff": "↔",
    "and": "∧",
    "or": "∨",
    "le": "≤",
    "lt": "<",
    "ge": "≥",
    "gt": ">",
    "eq": "=",
    "ne": "≠",
    "in": "∈",
    "dvd": "∣",
    "div": "/",
    "mul": "*",
    "add": "+",
    "sub": "-",
    "neg": "-",
    "pow": "^",
    "sum": "sum",
    "prod": "product",
    "gcd": "gcd",
    "lcm": "lcm",
    "filter": "select",
    "foldl": "fold",
    "foldr": "fold",
    "length": "size",
    "reverse": "reverse",
    "map": "map",
    "card": "size",
    "mod": "%",
    "mem": "∈",
    "append": "concat",
    "nodup": "distinct",
    "injective": "injective",
    "surjective": "surjective",
    "lt_iff": "↔",
}


def signature(text):
    # Retain identities of repeated variables through first-occurrence numbers.
    text = (
        text.split("|-", 1)[-1]
        .replace("->", "→")
        .replace("++", " concat ")
        .replace("e. ", "∈ ")
    )
    ids = {}
    out = []
    for word in TOKEN.findall(text[:4096]):
        if word.isdecimal():
            v = word if word in ("0", "1", "2") else "#"
        elif word[0].isalpha() or word.startswith(("_", "\\")):
            last = word.split(".")[-1].lstrip("\\").lower()
            v = CANON.get(last) or (
                "concat"
                if last == "concat"
                else ids.setdefault(word, "v" + str(len(ids)))
            )
        else:
            v = word
        out.append(v)
    return " ".join(out)


@lru_cache(maxsize=32768)
def projection(token):
    raw = hashlib.shake_256(token.encode()).digest(D // 8)
    return tuple(
        1 if byte & (1 << bit) else -1 for byte in raw for bit in range(7, -1, -1)
    )


def embed(sig, method=None, boost=()):
    s = sig.split()
    keys = set("u:" + x for x in s)
    keys.update("b:" + x + "," + y for x, y in zip(s, s[1:]))
    ops = [x for x in s if not x.startswith("v")]
    keys.update("p:" + x + y for x, y in zip(ops, ops[1:]))
    v = [0] * D

    def add(key, weight):
        for i, value in enumerate(projection(key)):
            v[i] += weight * value

    for k in sorted(keys):
        add(k, 2 if k.startswith("u:") and not k.startswith("u:v") else 1)
    if method:
        add("method:" + method, 2)
    for tag in sorted(boost):
        add("method:" + tag, 2)
    length = max(1, math.sqrt(sum(x * x for x in v)))
    return tuple(x / length for x in v)


VECTOR = struct.Struct(f"<{D}e")


def packed(sig, method=None):
    return VECTOR.pack(*embed(sig, method))


def build(db, *, allow_empty=False):
    if (
        not allow_empty
        and not db.execute("SELECT count(*) FROM node WHERE verified=1").fetchone()[0]
    ):
        raise ValueError("register graph first")
    with db:
        db.execute("""CREATE TABLE vector(id TEXT PRIMARY KEY REFERENCES node(id),
                      signature TEXT,shape_sha TEXT,type_sha TEXT,encoding TEXT,dense BLOB) WITHOUT ROWID""")
        rolling = hashlib.sha256()
        rows = db.execute(
            "SELECT id,statement,ast,method FROM node WHERE statement IS NOT NULL ORDER BY id"
        )
        for name, text, ast, method in rows:
            sig = signature(text)
            if not sig:
                continue
            encoding = "kernel-skeleton" if ast else "surface"
            vec = packed(sig, method)
            fields = (
                name,
                sig,
                digest((ast or sig).encode()),
                digest(text.encode()),
                encoding,
            )
            rolling.update(digest(fields).encode() + vec)
            db.execute("INSERT INTO vector VALUES(?,?,?,?,?,?)", fields + (vec,))
        db.execute("CREATE INDEX shape_key ON vector(shape_sha)")
        db.execute("CREATE INDEX type_key ON vector(type_sha)")
        db.execute("INSERT INTO metadata VALUES('vectors',?)", (rolling.hexdigest(),))


def quota(rows, domain, k):
    if not domain or domain == "unknown" or type(k) is not int or not 1 <= k <= 100:
        raise ValueError("known domain and k in 1..100 required")
    out = []
    same = 0
    for x in rows:
        if x["domain"] == "unknown":
            continue
        inside = domain in x.get("domains", [x["domain"]])
        if inside and same >= k // 2:
            continue
        out.append(x)
        same += int(inside)
        if len(out) == k:
            break
    # Never fill a reserved external slot with a native or unclassified row.
    if 2 * same > len(out):
        cut = 2 * same - len(out)
        for i in range(len(out) - 1, -1, -1):
            if not cut:
                break
            if domain in out[i].get("domains", [out[i]["domain"]]):
                out.pop(i)
                cut -= 1
    return out


class Index:
    def __init__(self, db):
        self.db = db
        self.rows = []
        vec = []
        from .shifts import features

        for (
            key,
            domain,
            areas,
            method,
            verified,
            ev,
            sig,
            v,
        ) in db.execute("""SELECT v.id,n.domain,n.areas,n.method,
          n.verified,n.anchor_sha,v.signature,v.dense FROM vector v JOIN node n ON n.id=v.id
          WHERE domain!='unknown' ORDER BY v.id"""):
            self.rows.append(
                dict(
                    id=key,
                    domain=domain.replace("-", "_"),
                    domains=(areas or domain).replace("-", "_").split(","),
                    method=method,
                    verified=verified,
                    anchor_sha=ev,
                    sig=sig,
                    features=sorted(features(sig)),
                )
            )
            vec.append(v)
        self.anchor = [bool(r["verified"]) for r in self.rows]
        self.device = "numpy" if np is not None else "python"
        # Embedding and storage are identical in both modes. NumPy only accelerates scoring.
        self.v = (
            np.frombuffer(b"".join(vec), dtype="<f2")
            .astype(np.float64)
            .reshape(len(vec), D)
            if np is not None
            else [VECTOR.unpack(v) for v in vec]
        )

    def same_signature(self, statement):
        """Shortlist for structural comparison independent of dense rank or boosts."""
        sig = signature(statement)
        return [
            self.rows[i]["id"]
            for i, eligible in enumerate(self.anchor)
            if eligible and self.rows[i]["sig"] == sig
        ]

    def search(self, query, domain, k, policy, verified=False, preferred=()):
        sig = signature(query)
        v = embed(sig, boost=policy["boost"])
        labels = policy.get("mechanisms", {})
        scores = (
            self.v @ v
            if np is not None
            else [sum(x * y for x, y in zip(row, v)) for row in self.v]
        )
        # Rank dense candidates, then rescore operator overlap, mechanism and novelty.
        numbers = [
            i
            for i, score in enumerate(scores)
            if math.isfinite(score) and (not verified or self.anchor[i])
        ]
        if len(numbers) > 2048:
            promote = set(policy["boost"])
            extra = (
                [
                    i
                    for i in numbers
                    if promote.intersection(self.rows[i]["features"])
                    or self.rows[i]["id"] in preferred
                    or promote.intersection(labels.get(self.rows[i]["id"], ()))
                ]
                if promote or preferred
                else []
            )
            numbers = sorted(
                set(heapq.nlargest(2048, numbers, key=scores.__getitem__)).union(extra)
            )
        hits = []
        ops = set(sig.split()) - {x for x in sig.split() if x.startswith("v")}
        for i in numbers:
            x = self.rows[i]
            if x["id"] in labels:
                x = dict(x, features=sorted(set(x["features"]).union(labels[x["id"]])))
            tags = set(x["features"]) | {x["method"]}
            if tags.intersection(policy["ban"]) or x["sig"] == sig:
                continue
            share = ops.intersection(x["sig"].split()) - set("()[]{}:")
            weight = (
                round(1000 * float(scores[i]))
                + 60 * len(share)
                + 350 * len(tags.intersection(policy["boost"]))
            )
            hits.append(dict(x, match=weight + (10000 if x["id"] in preferred else 0)))
        hits.sort(key=lambda x: (-x["match"], x["id"]))
        if verified:
            # Preserve a diverse shortlist even when one boosted family dominates.
            top = {}
            for row in hits:
                top.setdefault(row["method"], row)
            hits = list(top.values()) + [
                row for row in hits if top[row["method"]] is not row
            ]
        out = quota(hits, domain, k)
        for r in out:
            r["statement"] = self.db.execute(
                "SELECT statement FROM node WHERE id=?", (r["id"],)
            ).fetchone()[0]
        return out


if __name__ == "__main__":
    import sys

    with sqlite3.connect(sys.argv[1]) as c:
        build(c)
        print(
            list(
                c.execute(
                    "SELECT encoding,count(*),count(distinct shape_sha) FROM vector GROUP BY encoding"
                )
            )
        )
