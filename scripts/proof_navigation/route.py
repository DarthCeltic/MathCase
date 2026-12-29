"""Offline typed dispatch decision. No service or model is started by this command."""

import argparse
import json
import re
import sys
from itertools import combinations
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "proof_navigation"

from .graph import distance
from .records import digest, save
from .router import Router
from .shifts import features, policy
from .station import TYPES, norm, operators, repeated, station, tournament

# Unlike the lossy vector signature, preserve punctuation, repeated arguments
# and complete field names. These are conjectures, never Lean substitutions.
TOKEN = re.compile(r"\.[^\W\d][\w'!?]*|[\w'!?]+|[^\w\s().{}\[\],]+|\S")
GROUP = re.compile(r"\s*(?:\([^(){}\[\]]+\)|\{[^(){}\[\]]+\}|\[[^(){}\[\]]+\])")


def flat_binders(s):
    if GROUP.sub("", s).strip():
        return None
    fields = {}
    for group in GROUP.finditer(s):
        prefix, colon, ty = group[0].strip()[1:-1].partition(":")
        if not colon or not prefix.strip() or not ty.strip():
            return None
        for name in prefix.split():
            if name in fields or not name.isidentifier():
                return None
            fields[name] = ty.strip()
    return fields


def arithmetic_tree(text):
    """Small infix fragment for retrieval. Unsupported syntax fails closed."""
    if len(text) > 320 or not re.fullmatch(r"[\w\s'().+*/%^=≤≥<>-]+", text):
        return None
    tokens = re.findall(r"[\w'.]+|[^\w\s]", text)
    if not tokens or len(tokens) > 100:
        return None
    levels = {
        "=": 1,
        "≤": 1,
        "≥": 1,
        "<": 1,
        ">": 1,
        "+": 2,
        "-": 2,
        "*": 3,
        "/": 3,
        "%": 3,
        "^": 4,
    }

    def parse(a):
        depth = 0
        split = -1
        best = 5
        outer = True
        for i, t in enumerate(a):
            if t == "(":
                depth += 1
            elif t == ")":
                depth -= 1
            if depth < 0:
                raise ValueError()
            if depth:
                continue
            if i + 1 < len(a):
                outer = False
            if t in levels and (levels[t] < best or (levels[t] == best and t != "^")):
                best = levels[t]
                split = i
        if depth or not a:
            raise ValueError()
        if split >= 0:
            return (a[split], parse(a[:split]), parse(a[split + 1 :]))
        if outer and a[0] == "(":
            return parse(a[1:-1])
        return " ".join(a)

    try:
        return parse(tokens)
    except ValueError:
        return None


def instance_of(statement, tree, types):
    """Match repeated arguments consistently, with no dropped premises.
    This is a hint only. Lean must still check the instantiation."""
    if not tree or isinstance(tree, str) or not statement.startswith("∀"):
        return False
    binders, comma, body = statement[1:].partition(",")
    fields = flat_binders(binders)
    if not comma or not fields or len(set(fields.values())) != 1:
        return False
    if not set(fields.values()) <= (set(types) & {"Nat", "Int"}):
        return False
    pattern = arithmetic_tree(body)
    if not isinstance(pattern, tuple) or pattern[0] != tree[0]:
        return False
    if isinstance(pattern[1], str) and isinstance(pattern[2], str):
        return False
    found = {}

    def match(p, x):
        if isinstance(p, str):
            if p in fields:
                return found.setdefault(p, x) == x
            return p == x
        return (
            isinstance(x, tuple)
            and p[0] == x[0]
            and match(p[1], x[1])
            and match(p[2], x[2])
        )

    return match(pattern, tree) and len(found) == len(fields)


def aligned_field(statement, item):
    """Match flat quantified binders and a single consistent change of projection."""
    if not statement.startswith("∀") or "⋯" in statement:
        return None
    binders, sep, body = statement[1:].partition(",")
    if not sep:
        return None
    left, right = flat_binders(binders), flat_binders(item["binders"])
    if not left or not right or len(left) != len(right):
        return None
    rename = dict(zip(left, right))

    def renamed(s):
        return [rename.get(t, t) for t in TOKEN.findall(s)]

    if renamed(binders) != TOKEN.findall(item["binders"]):
        return None
    a, b = renamed(body), TOKEN.findall(item["goal"])
    if len(a) != len(b) or set(a) & {"∀", "∃", "fun", "let", "↦", "=>"}:
        return None
    edits = {(x, y) for x, y in zip(a, b) if x != y}
    if len(edits) != 1:
        return None
    old, new = edits.pop()
    if not all(t.startswith(".") and t[1:].isidentifier() for t in (old, new)):
        return None
    if old in b or new in a or a.count(old) < 2:
        return None
    return old, new


def relation_shape(binders, goal, *, concrete_fin=False):
    """Preserve every premise, operator, variable incidence and direction."""
    fields = flat_binders(binders)
    if not fields:
        return None
    variables = {}
    clauses = []
    for name, ty in fields.items():
        parts = ty.split()
        if (len(parts) == 1 and ty.isidentifier()) or (
            len(parts) == 2 and parts[0].isidentifier() and parts[1] in variables
        ) or (concrete_fin and re.fullmatch(r"Fin (?:0|[1-9][0-9]*)", ty)):
            variables[name] = ty
        else:
            clauses.append(ty)
    clauses += goal.split("→")
    if len(clauses) < 2:
        return None
    positions = {}
    types = set()
    shape = []
    for clause in clauses:
        tokens = TOKEN.findall(clause)
        if len(tokens) != 3 or tokens[1] not in {
            "≤",
            "≥",
            "<",
            ">",
            "=",
            "≠",
            "∣",
            "∼",
        }:
            return None
        x, op, y = tokens
        if x not in variables or y not in variables:
            return None
        types.update((variables[x], variables[y]))
        shape.append(
            (
                positions.setdefault(x, len(positions)),
                op,
                positions.setdefault(y, len(positions)),
            )
        )
    if len(types) != 1:
        return None
    carrier = types.pop()
    # An unused binder can hide an extra premise. Keep only the carrier's
    # own parameter (e.g. n in Fin n) outside the relation clauses.
    if set(variables) - positions.keys() - set(carrier.split()):
        return None
    return carrier, shape


def relation_analogues(target, statements):
    """Match a sequence of premises and its conclusion on another carrier.
    Call only with the active index's verified, unmasked signatures."""
    if not target or len(target[1]) < 3:
        return set()
    found = set()
    for name, ty in statements.items():
        if not ty.startswith("∀") or "⋯" in ty:
            continue
        head, comma, body = ty[1:].partition(",")
        if not comma:
            continue
        other = relation_shape(head, body)
        if (
            other
            and other[1] == target[1]
            and other[0].split()[0] != target[0].split()[0]
        ):
            found.add(name)
    return found


def proof_chain(router, item, state, *, depth=4, max_checks=20000):
    """Construct an inspectable term from same-carrier implications.

    Restricted to named hypotheses over flat relations. A new fact joins
    subsequent steps only via its actual endpoints. Never infer new edges
    from an analogy or a related theorem name. No execution or proof credit.
    """
    if router.exclusions is not None:
        return None  # never expand a frozen retrieval experiment
    fields = flat_binders(item["binders"])
    target = relation_shape(item["binders"], item["goal"], concrete_fin=True)
    if not fields or not target or len(fields) > 22 or "→" in item["goal"]:
        return None
    carrier, shape = target
    pattern = r"(\w+)\s*(≤|≥|<|>|=|≠|∣|∼)\s*(\w+)"

    def clause(text):
        m = re.fullmatch(pattern, text.strip())
        return m.groups() if m else None

    goal = clause(item["goal"])
    facts = {clause(v): (k, ()) for k, v in fields.items() if clause(v)}
    if not goal or goal in facts or len(facts) < 2 or len(shape) != len(facts) + 1:
        return None
    if any(not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", k) for k in fields):
        return None
    rules = []
    blocked = set(state["ban"])
    for ref, ty in sorted(router._signatures().items()):
        if not ty.startswith("∀") or not re.fullmatch(r"lean:[\w.]+", ref):
            continue
        lhs, sep, rhs = ty[1:].partition(",")
        if not sep or "(" in lhs or "[" in lhs:
            continue
        source = relation_shape(lhs, rhs)
        if not source or source[0].split()[0] != carrier.split()[0]:
            continue
        # Only a single type parameter, and only the same parameterized type.
        if len(source[0].split()) != len(carrier.split()):
            continue
        pieces = [clause(part) for part in rhs.split("→")]
        if not 2 <= len(pieces) <= 3 or None in pieces:
            continue
        check = router.db.execute(
            "SELECT method, anchor_sha FROM node WHERE id=? "
            "AND statement=? AND verified=1",
            (ref, ty),
        ).fetchone()
        if not check or not check[1]:
            continue
        tags = features(ty) | {check[0]} | set(state["mechanisms"].get(ref, ()))
        if tags & blocked:
            continue
        rules.append((ref, pieces, check[1]))
    if not rules or len(rules) > 100:
        return None
    from itertools import product

    for _ in range(depth):
        known = {}
        for fact in facts:
            known.setdefault(fact[1], []).append(fact)
        old = len(facts)
        for ref, pieces, sha in rules:
            x, op, y = pieces[-1]
            # Prefer extending a previously built left-hand chain on a tie.
            for combo in product(*(known.get(p[1], ()) for p in reversed(pieces[:-1]))):
                args = combo[::-1]
                max_checks -= 1
                if max_checks < 0:
                    return None
                pairs = [
                    (var, term)
                    for p, a in zip(pieces, args)
                    for var, term in zip(p[::2], a[::2])
                ]
                env = dict(pairs)
                if x not in env or y not in env or any(env[k] != v for k, v in pairs):
                    continue
                out = env[x], op, env[y]
                if out in facts:
                    continue
                expression = (
                    "(" + ref[5:] + " " + " ".join(facts[a][0] for a in args) + ")"
                )
                if len(expression) > 1200:
                    continue
                trail = tuple(dict.fromkeys(row for a in args for row in facts[a][1]))
                trail += ((ref, sha, tuple(args), out),)
                if len(trail) > 12:
                    continue
                facts[out] = (expression, trail)
                if out == goal:
                    if len(trail) < 2:
                        return None
                    return dict(
                        tactic="exact " + expression,
                        steps=[
                            dict(
                                source=r,
                                source_sha=s,
                                uses=[" ".join(a) for a in aa],
                                concludes=" ".join(z),
                            )
                            for r, s, aa, z in trail
                        ],
                        status="needs Lean",
                        proof_credit=False,
                        dispatch_allowed=False,
                    )
        if len(facts) == old:
            break
    return None


def reference_checks(router, item, state):
    """A proof may cite a relevant theorem whose own type was never exported."""
    target = relation_shape(item["binders"], item["goal"])
    if router.exclusions is not None or not target or not target[0].isidentifier():
        return []
    rows = router.db.execute(
        """SELECT e.src,s.statement,s.method,s.anchor_sha,e.dst
        FROM edge e JOIN node s ON s.id=e.src LEFT JOIN node t ON t.id=e.dst
        WHERE e.kind='proof' AND s.verified=1 AND e.dst GLOB ? AND t.id IS NULL
        ORDER BY e.dst,e.src""",
        ("lean:" + target[0] + ".*",),
    )
    checks = {}
    for src, ty, method, sha, dst in rows:
        if (
            not sha
            or not ty
            or not ty.startswith("∀")
            or src.split(".", 1)[-1] != dst.split(".", 1)[-1]
        ):
            continue
        if not all(s.isidentifier() for s in dst[5:].split(".")):
            continue
        if method in state["ban"] or any(
            set(state["mechanisms"].get(k, ())) & set(state["ban"]) for k in (src, dst)
        ):
            continue
        prefix, _, body = ty[1:].partition(",")
        other = relation_shape(prefix, body)
        if not other or other[1] != target[1] or other[0].split()[0] == target[0]:
            continue
        if not src.startswith("lean:" + other[0].split()[0] + "."):
            continue
        checks.setdefault(
            dst,
            dict(
                check="#check " + dst[5:],
                status="MISSING_LOCAL_SIGNATURE",
                proof_credit=False,
                dispatch_allowed=False,
                sources=[],
            ),
        )["sources"].append(dict(theorem=src, theorem_sha=sha, statement=ty, uses=dst))
    return list(checks.values())


def transfer(router, item, sources, state, tried):
    """Follow direct proof uses and expose the *missing* analogue on the new case."""
    excluded = set((router.exclusions or {}).get("blocked", ()))
    blocked = set(state["ban"])

    def allowed(name, statement, method, sha):
        if name in excluded or not sha or not statement or "⋯" in statement:
            return False
        tags = features(statement) | {method} | set(state["mechanisms"].get(name, ()))
        return not tags & blocked

    suggestions = {}
    companions = {}
    for src in dict.fromkeys(sources):
        row = router.db.execute(
            "SELECT statement,method,anchor_sha FROM node WHERE id=? AND verified=1",
            (src,),
        ).fetchone()
        if not row or not allowed(src, *row):
            continue
        field = aligned_field(row[0], item)
        if not field:
            continue
        old, new = field
        companions[src] = []
        deps = router.db.execute(
            """SELECT n.id,n.statement,n.method,n.anchor_sha
             FROM edge e JOIN node n ON n.id=e.dst WHERE e.kind='proof'
             AND e.src=? AND n.verified=1 ORDER BY n.id""",
            (src,),
        )
        for key, ty, method, sha in deps:
            if not allowed(key, ty, method, sha) or new in TOKEN.findall(ty):
                continue
            claim = TOKEN.sub(lambda m: new if m[0] == old else m[0], ty)
            if len(claim) > 1024:
                continue
            if claim == ty:
                companions[src].append(
                    dict(theorem=src, uses=key, uses_sha=sha, statement=ty)
                )
                continue
            if norm(claim) == norm(item["goal"]) or repeated(
                item["goal"], claim, item["binders"]
            ):
                continue
            if claim.startswith("∀"):
                body = claim.partition(",")[2]
                if norm(body) == norm(item["goal"]) or repeated(
                    item["goal"], body, item["binders"]
                ):
                    continue
            identity = digest([item, norm(claim)])
            if identity in tried:
                continue
            lead = suggestions.setdefault(
                identity,
                dict(
                    id=identity,
                    subgoal=claim,
                    status="UNTESTED",
                    proof_credit=False,
                    dispatch_allowed=False,
                    sources=[],
                ),
            )
            lead["sources"].append(
                dict(
                    theorem=src,
                    theorem_sha=row[2],
                    uses=key,
                    uses_sha=sha,
                    field_change=[old, new],
                    original=ty,
                )
            )
    leads = list(suggestions.values())[:8]
    return leads, contrasts(leads, companions)


def companion_patterns(lead, op, companions):
    # Search the *same proofs* for other laws using the differing operator.
    patterns = {}
    for ref in lead["sources"]:
        for fact in companions[ref["theorem"]]:
            s = fact["statement"]
            if op not in TOKEN.findall(s):
                continue
            pattern = TOKEN.sub(lambda m: "⟨op⟩" if m[0] == op else m[0], s)
            patterns.setdefault(pattern, fact)
    return patterns


def contrasts(leads, companions):
    """Two distinct proofs may suggest the same missing law up to one operator."""
    result = []
    for x, y in combinations(leads, 2):
        a, b = TOKEN.findall(x["subgoal"]), TOKEN.findall(y["subgoal"])
        if len(a) != len(b):
            continue
        diff = [i for i, (u, v) in enumerate(zip(a, b)) if u != v]
        if len(diff) != 1:
            continue
        i = diff[0]
        if not all(re.fullmatch(r"[+*/%&|^⊕⊗∪∩⊓⊔-]+", op) for op in (a[i], b[i])):
            continue
        source = x["subgoal"]
        start, end = list(TOKEN.finditer(source))[i].span()
        left = companion_patterns(x, a[i], companions)
        right = companion_patterns(y, b[i], companions)
        overlap = [
            dict(pattern=p, sources=[left[p], right[p]])
            for p in sorted(left.keys() & right.keys())
            if left[p]["theorem"] != right[p]["theorem"]
        ]
        pattern = source[:start] + "⟨op⟩" + source[end:]
        result.append(
            dict(
                id=digest([pattern, sorted([x["id"], y["id"]])]),
                pattern=pattern,
                examples=[a[i], b[i]],
                candidates=[x["id"], y["id"]],
                also_check=overlap,
                question="Which operation, if any, makes this law hold for the target?",
                status="UNTESTED",
                proof_credit=False,
                dispatch_allowed=False,
            )
        )
    return result


def observed_operation(rows):
    """One observation gives left, right and combined values in a supplied example.

    A repeated input pair with conflicting results rules out *any* deterministic
    binary operation on these summaries, conditional on those examples.
    """
    if not isinstance(rows, list) or not 1 <= len(rows) <= 256:
        raise ValueError("expected 1..256 observation triples")
    if not all(
        isinstance(r, list)
        and len(r) == 3
        and all(type(v) is int and abs(v) < 2**63 for v in r)
        for r in rows
    ):
        raise ValueError("expected integer triples")
    table = {}
    conflict = asymmetry = None
    for i, (x, y, z) in enumerate(rows):
        for pair in ((x, y), (y, x)):
            if pair in table and rows[table[pair]][2] != z:
                witness = [table[pair], i]
                if pair == (x, y):
                    conflict = conflict or witness
                else:
                    asymmetry = asymmetry or witness
        table.setdefault((x, y), i)
    return dict(
        basis="caller_examples_only",
        observations_sha256=digest(rows),
        conflict_rows=conflict,
        reversed_pair_disagreement=asymmetry,
        witness=[rows[i] for i in conflict] if conflict else None,
        table=None if conflict else [rows[table[p]] for p in sorted(table)],
        proof_credit=False,
    )


def discovery(router, item, hits, state, winner, residual, *, analogies=None, tried=()):
    """Reuse the offline proof graph in an evaluated arm without sending
    an unverified signature or a reconstructed intermediate to the model."""
    statement = "∀ " + item["binders"] + ", " + item["goal"]
    ids = [r["id"] for r in hits]
    leads, patterns = transfer(
        router, item, router.index.same_signature(statement) + ids, state, set(tried)
    )
    if analogies is not None:
        analogies.extend((leads, patterns))
    if not winner:
        return {}
    evidence = dict(
        residual=residual,
        lead_ids=[c["id"] for c in leads],
        contrasts=[c["id"] for c in patterns],
        proof_credit=False,
    )
    # Only expose method cues. The model must formulate its own proposition.
    cue = ""
    if patterns:
        cue = "Look for a law combining two results, and test what operation would make it hold."
    elif leads:
        cue = "Adapt an auxiliary law used by a similar proof. Check the changed operation first."
    else:
        # Use only endpoints already admitted by this masked, scoped retrieval.
        available = {r["id"]: r for r in hits}
        target = operators(item["goal"] + " " + (residual or "")) - {
            "=",
            "∀",
            "→",
            "Nat",
            "List",
            "Int",
            "Fin",
            "Bool",
        }
        options = []
        for parent in ids:
            for (ref,) in router.db.execute(
                "SELECT dst FROM edge WHERE src=? AND kind='proof' ORDER BY dst",
                (parent,),
            ):
                dep = available.get(ref)
                if not dep or ref == winner["bridge"] or "⋯" in dep["statement"]:
                    continue
                shared = operators(dep["statement"]) & target
                if not shared or len(dep["statement"].encode()) > 245:
                    continue
                if repeated(item["goal"], dep["statement"], item["binders"]):
                    continue
                options.append(
                    (
                        int(parent == winner["bridge"]),
                        len(shared),
                        dep["match"],
                        parent,
                        ref,
                    )
                )
        if options:
            *_, parent, ref = max(options)
            evidence["proof_use"] = [parent, ref]
            cue = (
                "Another imported dependency to consider if applicable: "
                + ref[5:]
                + " : "
                + available[ref]["statement"]
            )
    advice = (
        "Use a smaller intermediate as have h : ... := by, prove it, then use h to finish. "
        "Never copy the target or a given hypothesis. If a direct proof works, skip have. "
        "For a recurrence, generalize over the changing index before induction. "
        "Check the intermediate against the original hypotheses before using it."
    )
    if residual:
        advice = "Address the remaining goal in the compiler output. " + advice
    evidence["hint"] = (cue + "\n" if cue else "") + advice
    return evidence


def plan(router, d):
    """Optional external slates must cite checked anchors returned for this query."""
    item = {k: d[k] for k in ("id", "domain", "goal", "binders")}
    if not all(
        isinstance(v, str) and v.strip() for k, v in item.items() if k != "binders"
    ):
        raise ValueError("missing goal or domain")
    if (
        not isinstance(item["binders"], str)
        or len(item["goal"]) + len(item["binders"]) > 4096
    ):
        raise ValueError("oversized query")
    item["state_slice"] = d.get("state_slice", "root")
    seen = set(d.get("failed_families", []))
    if seen - set(TYPES):
        raise ValueError("unknown method")
    state = policy(item["id"], router.receipts, seen, item["state_slice"])
    query = item["binders"] + " ⊢ " + item["goal"]
    context = router.index.search(query, item["domain"], d.get("k", 10), state)
    tried = d.get("tried_suggestions", [])
    if not isinstance(tried, list) or not all(
        isinstance(x, str) and re.fullmatch("[0-9a-f]{64}", x) for x in tried
    ):
        raise ValueError("invalid suggestion history")
    analogies = []
    if "proposals" not in d:
        decision = router.select(
            item,
            len(seen),
            None,
            d.get("compiler_feedback", ""),
            seen,
            analogies=analogies,
            tried=tried,
        )
    if "proposals" in d:
        proposals = d["proposals"]
        if not 3 <= len(proposals) <= 5:
            raise ValueError("three to five typed sketches required")
        analogues = router.relations(item)
        shortlist = {
            a["id"]: a
            for a in router.index.search(
                query, item["domain"], 100, state, verified=True, preferred=analogues
            )
        }
        stations = []
        for candidate in proposals:
            if candidate["anchor"] not in shortlist:
                raise ValueError("outside checked shortlist")
            a = shortlist[candidate["anchor"]].copy()
            h = candidate["subgoal"]
            if not isinstance(h, str) or not h.strip() or len(h) > 1024:
                raise ValueError("empty or oversized intermediate")
            # Proposed tags may disclose a veto, but cannot award their own boost.
            trusted = set(a["features"]) | {a["method"]}
            a["features"] = sorted(trusted | set(candidate["mechanisms"]))
            a["method"] = candidate["family"]
            start = distance(router.db, item["id"])
            target = router.db.execute(
                "SELECT id FROM node WHERE statement=? AND verified=1 LIMIT 1", (h,)
            ).fetchone()
            dist = (
                [start, distance(router.db, target[0])]
                if start is not None and target
                else None
            )
            s = station(
                item["goal"],
                h,
                a,
                state["ban"],
                trusted.intersection(state["boost"]),
                seen,
                dist,
                binders=item["binders"],
            )
            if not (operators(h) & operators(a["statement"]) - {"=", "∀", "→"}):
                s["denied"].append("no_shared_structure")
                s["graft_leverage"] = 0
            s["features"] = a["features"]
            s["falsifier"]["intermediate"] = h
            stations.append(s)
        decision = tournament(stations)
        decision["shift"] = state
    w = decision.get("winner")
    if "proposals" in d:
        sources = [s["bridge"] for s in decision["sketches"] if not s["denied"]]
        leads, patterns = transfer(router, item, sources, state, set(tried))
    else:
        leads, patterns = analogies
    observations = d.get("operation_observations", {})
    if not isinstance(observations, dict) or set(observations) - {
        p["id"] for p in patterns
    }:
        raise ValueError("unmatched operation observations")
    for pattern in patterns:
        if pattern["id"] in observations:
            check = observed_operation(observations[pattern["id"]])
            pattern["sample_check"] = check
            pattern["status"] = (
                "CONFLICT_IN_EXAMPLES" if check["conflict_rows"] else "SAMPLE_ONLY"
            )
            if check["conflict_rows"]:
                pattern["question"] = (
                    "Which distinction between the conflicting examples did the two inputs lose?"
                )
    # Compatibility with unreviewed named bridge candidates. Never convert a prior to a checked theorem.
    priors = []
    for old in d.get("priors", []):
        if (
            old.get("schema_version") != "mathcase-named-bridge-candidate-v1"
            or old.get("candidate_grade") != "UNREVIEWED"
            or old.get("solves_on_domain") is not None
            or old.get("returns_via") is not None
        ):
            raise ValueError("unsupported prior")
        priors.append(
            dict(
                candidate_id=old["candidate_id"],
                mechanism=old["mechanism_candidate"],
                proof_credit=False,
            )
        )
    extra = {}
    if d.get("derive_steps") is True:
        extra["proof_chain"] = proof_chain(router, item, state)
    return dict(
        query_sha256=digest(d),
        **extra,
        policy=router.fingerprint(),
        context=context,
        priors=priors,
        route_sha256=digest(Path(__file__).read_bytes()),
        suggestions=leads,
        contrasts=patterns,
        reference_checks=reference_checks(router, item, state),
        tournament=decision,
        dispatch_allowed=bool(w),
        proof_credit=False,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("index", type=Path)
    p.add_argument("request", type=Path)
    p.add_argument("receipt", type=Path)
    p.add_argument(
        "--require-current",
        action="store_true",
        help="Fail if the local edition journal is unavailable",
    )
    p.add_argument(
        "--source-manifest",
        type=Path,
        help="Sync a complete sealed local source before this lookup",
    )
    args = p.parse_args()
    request = json.loads(args.request.read_text(encoding="utf-8-sig"))
    from .versions import Editions, directory

    if (
        args.require_current
        or args.source_manifest
        or directory(args.index.resolve(strict=True)).exists()
    ):
        answer = Editions(args.index).plan(request, manifest=args.source_manifest)
    else:
        r = Router(args.index, request.get("reviewed_obstructions", []))
        try:
            answer = plan(r, request)
        finally:
            r.close()
    print(save(args.receipt, answer))
    if answer.get("proof_chain"):
        print("Unverified composition:", answer["proof_chain"]["tactic"])
    for ref in answer["reference_checks"]:
        print("Verify signature first:", ref["check"])
    for law in answer["contrasts"]:
        print("Open operation:", law["pattern"])
        for other in law["also_check"]:
            print("Also check:", other["pattern"])
        if "sample_check" in law:
            check = law["sample_check"]
            if check["witness"]:
                print("Conflicting examples:", check["witness"])
            else:
                print("Observed table:", check["table"])
        print(law["question"])
    for lead in answer["suggestions"]:
        print("Untested:", lead["subgoal"])
    winner = answer["tournament"].get("winner")
    print("Tactic shortlist winner:", winner["bridge"] if winner else "none")


if __name__ == "__main__":
    main()
