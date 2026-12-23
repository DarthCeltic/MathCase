"""Write records.json from a checkout of fredrik-johansson/fungrim at the pinned revision.

Usage: python -I -B extract_records.py PATH_TO_CHECKOUT

The entries are Python source.  They are read with ``ast`` and never imported or
executed: this file has its own small reader for the expression trees it takes.
Every entry it does not take is counted under one reason.
"""

from __future__ import annotations

import ast
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVISION = "b7c3ca6e565e1058638cab6ba2bc811090296767"

# Rows taken from each table: id -> (statement type, row filter).
TABLES = {
    "3009a7": ("factorial", lambda n: True),
    "fb5d88": ("choose", lambda n: n in (8, 10, 12, 15)),
    "8b2743": ("gcd", lambda n: n in (0, 12)),
    "a0d13f": ("lcm", lambda n: n in (0, 12)),
    "5404ce": ("prime_count", lambda n: True),
    "1e142c": ("nth_prime_power", lambda n: True),
    "a3035f": ("nth_prime", lambda n: n <= 30),
    "6d37c9": ("totient", lambda n: n <= 40),
    "85e42e": ("chebyshev", lambda n: n <= 12),
    "fd8310": ("chebyshev", lambda n: n <= 12),
}
# Names the reader can turn into an exact statement; anything else needs a checker MathCase lacks.
ELEMENTARY = {
    "Equal", "Add", "Sub", "Neg", "Mul", "Div", "Pow", "Parentheses", "Sqrt", "Abs", "Re", "Im", "Conjugate",
    "Sin", "Cos", "Tan", "Exp", "Log", "Pi", "ConstI", "Factorial", "Binomial", "GCD", "LCM", "Sum", "Product", "For",
}


def call(node: ast.AST) -> str | None:
    return node.func.id if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) else None


def constant(node: ast.AST) -> Fraction | None:
    """An exact rational written with integers, + - * /, Div and integer powers."""
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return Fraction(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        value = constant(node.operand)
        return None if value is None else -value
    if call(node) == "Div" and len(node.args) == 2:
        left, right = constant(node.args[0]), constant(node.args[1])
    elif isinstance(node, ast.BinOp):
        left, right = constant(node.left), constant(node.right)
    else:
        return None
    if left is None or right is None:
        return None
    if isinstance(node, ast.Call) or isinstance(node.op, ast.Div):
        return left / right if right else None
    if isinstance(node.op, ast.Add):
        return left + right
    if isinstance(node.op, ast.Sub):
        return left - right
    if isinstance(node.op, ast.Mult):
        return left * right
    if isinstance(node.op, ast.Pow) and right.denominator == 1 and 0 <= right <= 200:
        return left ** int(right)
    return None


def text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def pi_multiple(node: ast.AST) -> Fraction | None:
    """c when the node is c*Pi with rational c."""
    if isinstance(node, ast.Name) and node.id == "Pi":
        return Fraction(1)
    if isinstance(node, ast.BinOp):
        if isinstance(node.op, ast.Div):
            top, bottom = pi_multiple(node.left), constant(node.right)
            return None if top is None or not bottom else top / bottom
        if isinstance(node.op, ast.Mult):
            left, right = constant(node.left), pi_multiple(node.right)
            return None if left is None or right is None else left * right
    return Fraction(0) if constant(node) == 0 else None


ANGLE_NAMES = {Fraction(0): "0", Fraction(1, 6): "pi/6", Fraction(1, 4): "pi/4", Fraction(1, 3): "pi/3",
               Fraction(1, 2): "pi/2", Fraction(1): "pi", Fraction(3, 2): "3*pi/2"}


def surd(node: ast.AST) -> str | None:
    """An exact value: a rational, Sqrt(n), or Sqrt(n)/d."""
    value = constant(node)
    if value is not None:
        return text(value)
    if call(node) == "Sqrt":
        inside = constant(node.args[0])
        return None if inside is None else f"sqrt({text(inside)})"
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and call(node.left) == "Sqrt":
        top, bottom = surd(node.left), constant(node.right)
        return None if top is None or bottom is None else f"{top}/{text(bottom)}"
    return None


def gaussian(node: ast.AST) -> dict[str, str] | None:
    """A constant built from ConstI alone: i, -i, 1 or -1."""
    if isinstance(node, ast.Name) and node.id == "ConstI":
        return {"real": "0", "imag": "1"}
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        value = gaussian(node.operand)
        return None if value is None else {k: text(-Fraction(v)) for k, v in value.items()}
    value = constant(node)
    return None if value is None else {"real": text(value), "imag": "0"}


def formula_statements(form: ast.Call) -> list[tuple[dict, str]]:
    """(statement, note) pairs for one Equal(lhs, rhs), or an empty list."""
    if call(form) != "Equal" or len(form.args) != 2:
        return []
    lhs, rhs = form.args
    source = ast.unparse(form)
    head = call(lhs)
    if head == "Sin":
        angle, value = pi_multiple(lhs.args[0]), surd(rhs)
        if angle in ANGLE_NAMES and value is not None:
            return [({"type": "trig", "function": "sin", "angle": ANGLE_NAMES[angle], "value": value}, "")]
        return []
    i = {"real": "0", "imag": "1"}
    if source == "Equal(ConstI ** 2, -1)":
        return [({"type": "complex", "operation": "multiply", "left": i, "right": i, "result": {"real": "-1", "imag": "0"}}, "")]
    if source in ("Equal(ConstI ** 3, -ConstI)", "Equal(ConstI ** 4, 1)"):
        steps = [({"real": "-1", "imag": "0"}, {"real": "0", "imag": "-1"})]
        if "4" in source:
            steps.append(({"real": "0", "imag": "-1"}, {"real": "1", "imag": "0"}))
        chain = [({"real": "0", "imag": "1"}, {"real": "-1", "imag": "0"})] + steps
        return [("chain", [{"type": "complex", "operation": "multiply", "left": left, "right": i, "result": result}
                           for left, result in chain])]
    if source == "Equal(1 / ConstI, -ConstI)":
        return [({"type": "complex", "operation": "divide", "left": {"real": "1", "imag": "0"}, "right": i,
                  "result": {"real": "0", "imag": "-1"}}, "")]
    if source == "Equal(Conjugate(ConstI), -ConstI)":
        return [({"type": "complex", "operation": "conjugate", "left": i, "result": {"real": "0", "imag": "-1"}}, "")]
    if source == "Equal(Abs(ConstI), 1)":
        return [({"type": "complex", "operation": "modulus_squared", "left": i, "result": "1"},
                 "Checked as |i|^2 = 1; with |i| a nonnegative real this is the source's |i| = 1.")]
    if head in ("GCD", "LCM") and constant(rhs) is not None:
        a, b = constant(lhs.args[0]), constant(lhs.args[1])
        if a is not None and b is not None:
            return [({"type": head.lower(), "a": text(a), "b": text(b), "value": text(constant(rhs))}, "")]
    if head == "Factorial" and constant(lhs.args[0]) is not None and constant(rhs) is not None:
        return [({"type": "factorial", "n": text(constant(lhs.args[0])), "value": text(constant(rhs))}, "")]
    if source == "Equal(Pow(0, 0), 1)":
        return [({"type": "power", "base": "0", "exponent": 0, "value": "1"}, "")]
    if source in ("Equal(Pow(z, 0), 1)", "Equal(Pow(z, 1), z)"):
        return [({"type": "identity", "lhs": "z^" + source[source.index(", ") + 2], "rhs": "1" if "0)" in source else "z"}, "")]
    return []


def skip_reason(entry: dict) -> str:
    if "Formula" not in entry:
        return "a table this reader does not take" if "Table" in entry else "no formula: a definition, description or image entry"
    form = entry["Formula"].args[0]
    if call(form) != "Equal":
        return "not an equality (inequality, implication or another relation)"
    variables = {ast.unparse(a) for a in entry["Variables"].args} if "Variables" in entry else set()
    names = {n.id for n in ast.walk(form) if isinstance(n, ast.Name)} - variables
    special = {name for name in names if len(name) > 1 and name not in ELEMENTARY}
    if special:
        return "needs a function or object no MathCase checker takes"
    if variables:
        return "a statement for all values of its variables that is not a rational-function identity"
    return "a constant equality outside the exact forms the checkers take"


def main(checkout: Path) -> int:
    used: dict[str, str] = {}
    licence = (checkout / "LICENSE").read_bytes()
    entries: list[tuple[str, str, dict]] = []
    for path in sorted((checkout / "pygrim" / "formulas").glob("*.py")):
        raw = path.read_bytes()
        relative = f"pygrim/formulas/{path.name}"
        used[relative] = hashlib.sha256(raw).hexdigest()
        for node in ast.walk(ast.parse(raw.decode("utf-8"))):
            if call(node) == "make_entry":
                parts = {call(a): a for a in node.args if call(a)}
                entries.append((relative, parts["ID"].args[0].value, parts))

    records: list[dict] = []
    skipped: dict[str, int] = {}

    def count(reason: str, amount: int = 1) -> None:
        skipped[reason] = skipped.get(reason, 0) + amount

    def add(relative: str, ident: str, row: str, body: dict, source_text: str, conditions: str = "") -> None:
        record = {"n": len(records) + 1, "locator": f"{relative} entry {ident}{row}", "source_text": source_text[:600]}
        if conditions:
            record["conditions"] = {"text": conditions[:600]}
        record.update(body)
        records.append(record)

    for relative, ident, entry in entries:
        if ident in TABLES:
            kind, wanted = TABLES[ident]
            table = entry["Table"]
            rows = next(a for a in table.args if call(a) == "List").args
            title = ast.unparse(entry["Description"]) if "Description" in entry else ""
            previous: dict[int, str] = {}
            if kind in ("choose", "gcd", "lcm"):
                # A two-way table has no row label: row n is the n-th row and column k the k-th cell,
                # both counted from 0, as the headings 0..15 say.
                for n, row in enumerate(rows):
                    if not wanted(n):
                        count("table rows outside the selection", len(row.args))
                        continue
                    for k, cell in enumerate(row.args):
                        value = text(constant(cell))
                        body = ({"type": "choose", "n": str(n), "k": str(k), "value": value} if kind == "choose"
                                else {"type": kind, "a": str(n), "b": str(k), "value": value})
                        add(relative, ident, f", row n={n}, k={k}", {"statement": body}, title)
                continue
            for row in rows:
                if call(row) != "Tuple":
                    continue
                n = constant(row.args[0])
                if n is None:
                    count("table rows with a symbolic key")
                    continue
                n = int(n)
                if kind == "chebyshev":
                    previous[n] = ast.unparse(row.args[1]).replace("**", "^")
                    if not wanted(n):
                        count("table rows outside the selection")
                    elif n >= 2:
                        add(relative, ident, f", rows {n - 2} to {n}",
                            {"statement": {"type": "identity", "lhs": previous[n],
                                           "rhs": f"2*x*({previous[n - 1]}) - ({previous[n - 2]})"}},
                            f"{title}. This record is only that row {n} equals 2x times row {n - 1} minus row {n - 2}; "
                            "it does not check that the rows are the Chebyshev polynomials.")
                    else:
                        count("table rows that only start a recurrence")
                    continue
                if not wanted(n):
                    count("table rows outside the selection")
                    continue
                exact = constant(row.args[1])
                if exact is None:
                    count("table rows whose value is not a whole number")
                    continue
                value = text(exact)
                if kind == "factorial":
                    body = {"type": "factorial", "n": str(n), "value": value}
                elif kind == "prime_count":
                    body = {"type": "prime_count", "x": str(10**n), "value": value}
                elif kind == "nth_prime_power":
                    body = {"type": "nth_prime", "n": str(10**n), "value": value}
                elif kind == "nth_prime":
                    body = {"type": "nth_prime", "n": str(n), "value": value}
                else:
                    body = {"type": "totient", "n": str(n), "value": value}
                add(relative, ident, f", row n={n}", {"statement": body}, title)
            continue
        form = entry["Formula"].args[0] if "Formula" in entry else None
        found = formula_statements(form) if form is not None else []
        if not found:
            count(skip_reason(entry))
            continue
        conditions = ast.unparse(entry["Assumptions"]) if "Assumptions" in entry else ""
        for statement, note in found:
            source = ast.unparse(form) + (f" {note}" if isinstance(note, str) and note else "")
            if statement == "chain":
                body = {"parts": [{"name": f"step_{index + 1}", "statement": step} for index, step in enumerate(note)]}
            else:
                body = {"statement": statement}
            add(relative, ident, "", body, source, conditions)

    source = {
        "id": "fungrim",
        "name": "Fungrim",
        "url": "https://github.com/fredrik-johansson/fungrim",
        "revision": REVISION,
        "content_sha256": hashlib.sha256("".join(f"{k}\t{v}\n" for k, v in sorted(used.items())).encode()).hexdigest(),
        "license": "MIT",
        "license_sha256": hashlib.sha256(licence).hexdigest(),
        "license_terms_url": f"https://github.com/fredrik-johansson/fungrim/blob/{REVISION}/LICENSE",
        "attribution": "Fungrim. Copyright (c) 2019 Fredrik Johansson, MIT License (see UPSTREAM-LICENSE). "
                       "Entries translated into MathCase notation by MathCase.",
        "rights_status": "CLEARED",
        "allowed_uses": ["LOCAL_STORAGE", "PUBLIC_EXPORT"],
    }
    head = json.dumps({"schema": "mathcase-intake-records-v1", "source": source, "skipped": skipped},
                      ensure_ascii=False, indent=1)[:-2]
    body = ",\n".join(json.dumps(record, ensure_ascii=False, separators=(",", ":")) for record in records)
    (HERE / "records.json").write_bytes(f'{head},\n "records": [\n{body}\n]}}\n'.encode("utf-8"))
    print(f"entries={len(entries)} records={len(records)} skipped={skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
