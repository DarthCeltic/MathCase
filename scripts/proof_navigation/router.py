"""Only a winning independent, checked bridge can release a treatment attempt."""

import re
import sqlite3
from pathlib import Path

from .graph import distance
from .records import digest
from .station import TOURNAMENT, TYPES, norm, operators, repeated, station, tournament


def slate(db, item, candidates, seen, policy, *, instances=()):
    goal = item["goal"]
    selected = []
    families = set()
    forms = set()
    denied = []
    old = distance(db, item["id"])
    for rec in candidates:
        family = rec["method"]
        ty = rec["statement"]
        if family in families or family not in TYPES or norm(ty) in forms:
            continue
        trusted = db.execute(
            "SELECT statement,method,verified,anchor_sha FROM node WHERE id=?",
            (rec["id"],),
        ).fetchone()
        if not trusted or tuple(trusted) != (ty, family, 1, rec["anchor_sha"]):
            continue
        new = distance(db, rec["id"])
        sketch = station(
            goal,
            ty,
            rec,
            policy["ban"],
            policy["boost"],
            seen,
            [old, new] if old is not None and new is not None else None,
            binders=item.get("binders", ""),
        )
        # A vetoed high-ranking hit must not displace a usable sibling.
        if sketch["denied"]:
            denied.append(sketch)
            continue
        # A concrete residual match outranks a soft family preference.
        # Denied sketches stay ineligible, even if the formula matches.
        if rec["id"] in instances and not sketch["denied"]:
            sketch["score"][0] = 2
        selected.append(sketch)
        families.add(family)
        forms.add(norm(ty))
        if len(selected) == 5:
            break
    for sketch in denied:
        if len(selected) == 5:
            break
        family = sketch["family"]
        form = norm(sketch["subgoal"])
        if family not in families and form not in forms:
            selected.append(sketch)
            families.add(family)
            forms.add(form)
    if len(selected) < 3:
        return dict(
            schema_version=TOURNAMENT,
            sketches=selected,
            duels=[],
            winner=None,
            reason="insufficient diversity",
        )
    return tournament(selected)


class Router:
    def __init__(self, path, receipts=(), exclusions=None):
        from .shapes import Index
        from .shifts import validate

        self.path = Path(path).resolve(strict=True)
        self.db = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)
        self.receipts = [validate(x) for x in receipts]
        self.index = Index(self.db)
        self.exclusions = exclusions
        if exclusions is not None:
            catalogue = dict(self.db.execute("SELECT key,value FROM metadata"))
            if digest(catalogue) != exclusions["catalogue_sha"]:
                raise ValueError("changed anchor catalogue")
            blocked = set(exclusions["blocked"])
            for i, row in enumerate(self.index.rows):
                if row["id"] in blocked:
                    self.index.anchor[i] = False

    def fingerprint(self):
        base = Path(__file__).parent
        names = [
            "station.py",
            "router.py",
            "route.py",
            "graph.py",
            "shapes.py",
            "shifts.py",
            "records.py",
        ]
        return dict(
            code={n: digest((base / n).read_bytes()) for n in names},
            exclusions=digest(self.exclusions),
            catalogue=dict(self.db.execute("SELECT key,value FROM metadata")),
            receipts=digest(self.receipts),
            device=self.index.device,
        )

    def _signatures(self):
        if not hasattr(self, "_verified"):
            # Reuse the existing mask. Never inspect excluded signatures here.
            self._verified = {}
            for i, eligible in enumerate(self.index.anchor):
                if not eligible:
                    continue
                key = self.index.rows[i]["id"]
                row = self.db.execute(
                    "SELECT statement FROM node WHERE id=? AND verified=1", (key,)
                ).fetchone()
                if row and row[0] and len(row[0].encode()) <= 245:
                    self._verified[key] = row[0]
        return self._verified

    def matches(self, item, goal):
        from .route import arithmetic_tree, instance_of

        tree = arithmetic_tree(goal)
        if not isinstance(tree, tuple):
            return set()
        types = operators(item["binders"] + " " + item["goal"])
        return {
            key for key, s in self._signatures().items() if instance_of(s, tree, types)
        }

    def relations(self, item):
        from .route import relation_analogues, relation_shape

        target = relation_shape(item["binders"], item["goal"])
        if not target or len(target[1]) < 3:
            return set()
        return relation_analogues(target, self._signatures())

    def select(self, item, turn, generate, feedback, seen, *, analogies=None, tried=()):
        from .shifts import policy

        state = policy(item["id"], self.receipts, seen, item.get("state_slice", "root"))
        query = item["binders"] + " ⊢ " + item["goal"]
        # Preserve the original target. On a retry also retrieve for the first
        # concrete residual goal printed by the compiler, if present.
        goals = re.findall(r"(?m)^⊢ ([^\n]{1,250})$", feedback)
        residual = next(
            (g for g in goals if not repeated(item["goal"], g, item["binders"])), None
        )
        search = query + (" ⊢ " + residual if residual else "")
        preferred = self.matches(item, residual) if residual else set()
        analogues = self.relations(item)

        # Keep the external quota in the retrieval. Prefer applicable heads over unrelated types.
        def fit(x):
            head = x["id"].split(":", 1)[-1].split(".")[0]
            local = head in operators(query)
            shared = (operators(search) & operators(x["statement"])) - {"=", "∀", "→"}
            return (
                4 * int(x["id"] in preferred)
                + 2 * int(x["method"] in state["boost"])
                + int(x["id"] in analogues),
                int(local),
                len(shared),
                x["match"],
            )

        for size in (40, 100):
            hits = self.index.search(
                search,
                item["domain"],
                size,
                state,
                verified=True,
                preferred=preferred | analogues,
            )
            hits.sort(key=fit, reverse=True)
            for hit in hits:
                _, same, overlap, _ = fit(hit)
                hit["match"] += same * 450 + overlap * 100
            result = slate(self.db, item, hits, seen, state, instances=preferred)
            if result["winner"]:
                break
        result.update(
            shift=state,
            retrieval=[x["id"] for x in hits],
            retry=turn,
            feedback_sha=digest(feedback),
        )
        w = result["winner"]
        if w or analogies is not None:
            from .route import discovery

            evidence = discovery(
                self, item, hits, state, w, residual, analogies=analogies, tried=tried
            )
        if w:
            name = w["bridge"].removeprefix("lean:")
            result["guidance"] = (
                w["attack"]
                + "\nConsider this imported Std lemma, adapting its hypotheses: "
                + name
                + " : "
                + w["subgoal"]
                + "\nUse only applicable lemmas. Prove the original goal."
            )
            if w["bridge"] in preferred:
                evidence = dict(
                    residual=residual, instance_hint=w["bridge"], proof_credit=False
                )
                evidence["hint"] = (
                    "Try applying this lemma to the reported subgoal. Check its types in Lean."
                )
            elif w["bridge"] in analogues:
                evidence = dict(
                    residual=residual,
                    relation_analogue=w["bridge"],
                    proof_credit=False,
                    hint="The premises and conclusion have the same variable pattern on a different type. "
                    "Follow the shared variables through the hypotheses. Use a rule for the target type.",
                )
                result["guidance"] = (
                    "Analogy only. Do not apply this lemma directly. "
                    + name
                    + " : "
                    + w["subgoal"]
                )
            result["discovery"] = evidence
            result["guidance"] += "\n" + evidence["hint"]
        return result

    def close(self):
        self.db.close()
