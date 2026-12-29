"""Generate Lean checks for 24 four-edge inputs and their reversed controls.

Use a new offline index built from a trusted Std export. This disclosed
exercise tests composition only. Lean must check the output separately.
"""
from contextlib import closing
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from proof_navigation.route import proof_chain
from proof_navigation.router import Router
from proof_navigation.shifts import policy


def exercise(router, ty, dvd, pos):
    # Moving the strict edge tests both directions of mixed transitivity.
    # Divisibility instead permutes the binders of the same four facts.
    op = "∣" if dvd else "<"
    order = list(range(4))
    if dvd:
        order = order[pos:] + order[:pos]
    label = f"chain{ty.replace(' ', '')}_{'dvd' if dvd else 'lt'}_{pos}"
    goal = f"a {op} e"
    variables = f"(a b c d e : {ty})"
    out = []
    for reverse in (False, True):
        premises = []
        for j in order:
            x, y = "abcde"[j : j + 2]
            if reverse and j == pos:
                x, y = y, x
            rel = op if dvd or j == pos else "≤"
            premises.append(f"{x} {rel} {y}")
        binders = variables + " " + " ".join(
            f"(h{j} : {p})" for j, p in zip(order, premises)
        )
        item = dict(binders=binders, goal=goal)
        found = proof_chain(router, item, policy(label, []))
        if not reverse:
            if not found or found["proof_credit"] or found["dispatch_allowed"]:
                raise ValueError(f"{label} needs an unchecked proposal")
            out.append(f"theorem {label} {binders} : {goal} := by\n  {found['tactic']}")
            out.append("#print axioms " + label)
            continue
        if found:
            raise ValueError(f"unexpected proposal for reversed premise in {label}")
        # Verify a genuine counterexample independently of the router.
        a, e = ("2", "1") if dvd else (("true", "false") if ty == "Bool" else ("1", "0"))
        values = [a] * (pos + 1) + [e] * (4 - pos)
        args = " ".join(f"({x} : {ty})" for x in values)
        claim = " → ".join(premises + [goal])
        out.append(
            f"theorem {label}_reverse : ¬ (∀ {variables}, {claim}) := by\n"
            f"  intro h\n  have bad := h {args}" + " (by decide)" * 4 +
            f"\n  exact (by decide : ¬ (({a} : {ty}) {op} ({e} : {ty}))) bad"
        )
        out.append("#print axioms " + label + "_reverse")
    return out


if __name__ == "__main__":
    index, output = map(Path, sys.argv[1:])
    lines = ["import Std", "set_option autoImplicit false"]
    with closing(Router(index)) as router:
        for dvd in (False, True):
            types = ("Nat", "Int") if dvd else ("Nat", "Int", "Bool", "Fin 2")
            for ty in types:
                for j in range(4):
                    lines.extend(exercise(router, ty, dvd, j))
    with output.open("x", encoding="utf-8", newline="\n") as f:
        f.write("\n\n".join(lines) + "\n")
