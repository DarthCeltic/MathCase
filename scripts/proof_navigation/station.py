"""Pre-execution station. Decisions are search priorities, never proof receipts."""

import ast
import re
from collections import Counter
from itertools import combinations

from .records import digest

STATION = "m6.taste_station.v1"
TOURNAMENT = "m6.taste_tournament.v1"
TYPES = {
    "cases": "Split a sum or a logical alternative before simplifying.",
    "induction": "Strengthen the statement over a decreasing argument and induct.",
    "composition": "Factor through a typed intermediate proposition and compose.",
    "contradiction": "Assume the negation and derive incompatible constraints.",
    "extensionality": "Reduce an equality to pointwise evaluation.",
    "rewrite": "Orient a structural equation at a strict subterm.",
    "direct": "Instantiate the matching constructor or library lemma.",
}


def poly(n):
    # Natural semiring fragment. No truncating subtraction, division or float algebra.
    if isinstance(n, ast.Name):
        return {(n.id,): 1}
    if isinstance(n, ast.Constant) and type(n.value) is int and 0 <= n.value < 2**32:
        return {(): n.value}
    if not isinstance(n, ast.BinOp):
        raise ValueError()
    if isinstance(n.op, ast.Pow):
        if (
            not isinstance(n.right, ast.Constant)
            or type(n.right.value) is not int
            or n.right.value not in range(6)
        ):
            raise ValueError()
        p = {(): 1}
        for _ in range(n.right.value):
            p = mul(p, poly(n.left))
        return p
    x, y = poly(n.left), poly(n.right)
    if isinstance(n.op, ast.Add):
        return dict(Counter(x) + Counter(y))
    if isinstance(n.op, ast.Mult):
        return mul(x, y)
    raise ValueError()


def mul(x, y):
    if len(x) * len(y) > 256:
        raise ValueError()
    r = Counter()
    for a, m in x.items():
        for b, n in y.items():
            if len(a + b) > 32 or m.bit_length() + n.bit_length() > 256:
                raise ValueError()
            r[tuple(sorted(a + b))] += m * n
    return dict(r)


def norm(text):
    s = " ".join(text.split())
    if len(s) < 320 and re.fullmatch(r"[\w+*^() =]+", s) and s.count("=") == 1:
        try:
            left, right = [
                poly(ast.parse(x.strip().replace("^", "**"), mode="eval").body)
                for x in s.split("=")
            ]
            diff = Counter(left)
            diff.subtract(right)
            v = sorted((k, m) for k, m in diff.items() if m)
            return ("semiring", tuple((k, -m if v[0][1] < 0 else m) for k, m in v))
        except (SyntaxError, ValueError, RecursionError):
            pass
    if s.count("=") == 1 and not any(
        v in s for v in ("∀", "∃", "→", "∧", "∨", "↔", ":=", "=>", "<=", ">=")
    ):
        return ("symmetric", tuple(sorted(p.strip() for p in s.split("="))))
    return ("surface", s)


def operators(s):
    return set(
        re.findall(
            r"[∃∀∧∨≠∈≤≥∣→↔<>=+*%^∘]|[.][a-zA-Z]+|\b(?:Nat|List|Int|Fin|Bool|Array|Option|Vector)\b",
            s,
        )
    )


def _tokens(text):
    # Preserve application boundaries. In particular f x and fx are different.
    t = re.findall(r"[\w']+|[^\w\s]", text)
    while t and t[0] == "(" and t[-1] == ")":
        depth = 0
        for i, x in enumerate(t):
            depth += (x == "(") - (x == ")")
            if depth == 0:
                break
        if depth or i != len(t) - 1:
            break
        t = t[1:-1]
    # Lean prints a single quantified binder in parentheses even if the
    # supplied statement had none. Keep nested binder types intact.
    if (
        len(t) > 7
        and t[0] in ("∀", "∃")
        and t[1] == "("
        and t[3] == ":"
        and t[5:7] == [")", ","]
    ):
        t = [t[0], *t[2:5], *t[6:]]
    return t


def assumptions(binders):
    """Outer binder types only. A colon inside (h : (x : Nat) = y) is nested."""
    stack = []
    for i, c in enumerate(binders):
        if c in "({[":
            if not stack:
                start = i + 1
            stack.append(c)
        elif c in ")}]":
            if not stack or "({[".index(stack.pop()) != ")}]".index(c):
                return
            if not stack:
                names, sep, prop = binders[start:i].partition(":")
                if sep:
                    yield names.split(), prop.strip()


def repeated(goal, prop, binders=""):
    """A routing veto only. Definitional checks belong to the Lean diagnostic."""
    t = _tokens(prop)
    key = norm(" ".join(t))

    def same(other):
        other_tokens = _tokens(other)
        if t == other_tokens:
            return True
        # Use the station's existing arithmetic check, but do not collapse
        # unrelated identities just because both differences reduce to zero.
        return (
            key[0] in ("symmetric", "semiring")
            and bool(key[1])
            and key == norm(" ".join(other_tokens))
        )

    if same(goal):
        return "target_copy"
    if any(same(p) for _, p in assumptions(binders)):
        return "given"
    return None


def station(
    goal, h, anchor, blocked=(), boosted=(), previous=(), distance=None, *, binders=""
):
    family = anchor["method"]
    same = norm(goal) == norm(h) or repeated(goal, h, binders)
    new = sorted(operators(h) - operators(goal))
    closes = distance is not None and 0 <= distance[1] < distance[0]
    tags = set(anchor.get("features", ())) | {family}
    reasons = []
    if not anchor.get("verified") or not anchor.get("anchor_sha"):
        reasons.append("unverified")
    if same or not (closes or new):
        reasons.append("lateral")
    if tags & set(blocked):
        reasons.append("obstruction")
    if family in previous:
        reasons.append("failed_family")
    if family not in TYPES:
        reasons.append("unknown_family")
    leverage = 0 if reasons else int(closes) + int(bool(new))
    score = [int(bool(tags & set(boosted))), leverage, anchor.get("match", 0), -len(h)]
    return dict(
        schema_version=STATION,
        family=family,
        bridge=anchor["id"],
        subgoal=h,
        evidence=anchor.get("anchor_sha"),
        graft_leverage=leverage,
        distance=distance,
        new_structure=new,
        denied=reasons,
        score=score,
        attack=TYPES.get(family, ""),
        falsifier=dict(
            test="compile_target_with_feedback",
            seconds=24,
            fail="reject this proof on compiler error or nonstandard axiom",
        ),
    )


def tournament(sketches):
    if not 3 <= len(sketches) <= 5 or len({x["family"] for x in sketches}) != len(
        sketches
    ):
        raise ValueError("expected three to five independent method families")
    if len({norm(x["subgoal"]) for x in sketches}) != len(sketches):
        raise ValueError("duplicate sketch")
    if any(
        x["schema_version"] != STATION or not 0 < x["falsifier"]["seconds"] < 60
        for x in sketches
    ):
        raise ValueError("invalid station")
    allowed = [
        s for s in sketches if not s["denied"] and s["graft_leverage"] and s["evidence"]
    ]
    votes = Counter()
    duels = []
    for x, y in combinations(allowed, 2):
        win = max((x, y), key=lambda v: (v["score"], v["bridge"]))
        votes[win["family"]] += 1
        duels.append([x["family"], y["family"], win["family"]])
    winner = max(allowed, key=lambda x: votes[x["family"]], default=None)
    return dict(
        schema_version=TOURNAMENT,
        sketches=sketches,
        duels=duels,
        winner=winner,
        slate_sha256=digest(sketches),
    )
