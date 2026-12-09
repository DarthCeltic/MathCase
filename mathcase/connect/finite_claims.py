"""Exhaustive check of one claim over a declared finite domain (structured door).

The caller supplies a domain, ``x in range(0, 50); y in range(0, 50)``, and a
claim, a boolean expression over those names.  MathCase evaluates the claim at
every point of the domain with a small interpreter of its own (no ``eval``, no
imports, no attributes, no strings) and reports either that the claim held at
all N points or the first point where it failed.  A domain larger than the
declared limit is refused, not sampled.
"""

from __future__ import annotations

import ast
import functools
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import re
from typing import Any

from mathcase.connect import projection

CASE_ID = "finite-claim"
SCHEMA = "mathcase-finite-claim-v1"
SOURCE = "mathcase/connect/finite_claims.py"
VERDICTS = ("FINITE_TRUE", "FINITE_FALSE")
SCOPE = (
    "One boolean claim, written in a small integer/tuple/set expression language, checked at every point of a "
    "declared finite domain; it says nothing about points outside the domain or about any English statement "
    "the claim was written from."
)
MAX_CHARS = 500
MAX_VARIABLES = 4
MAX_DOMAIN_POINTS = 100_000
MAX_COLLECTION = 100_000
MAX_STEPS = 1_000_000
MAX_INT_BITS = 256
MAX_SHIFT = 64
LIMITS = {
    "expression_characters": MAX_CHARS,
    "variables": MAX_VARIABLES,
    "domain_points": MAX_DOMAIN_POINTS,
    "collection_size": MAX_COLLECTION,
    "evaluation_steps": MAX_STEPS,
    "integer_bits": MAX_INT_BITS,
}
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,15}$")
_DECLARATION = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_]{0,15})\s+in\s+(.+?)\s*$", re.S)


def _refusal(code: str, message: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, message)


CACHE_ENV = "MATHCASE_OEIS_CACHE"
MAX_BFILE_BYTES = 50 * 1024 * 1024
MAX_BFILE_TERMS = 200_000
EVIDENCE_NOTE = (
    "Sequence data comes from a saved OEIS b-file, named in the receipt by its SHA-256. A claim that holds on it "
    "is evidence up to the last term of that file, not a proof for larger n."
)


class _Data:
    """Saved OEIS b-files a claim reads through oeis(A-number, n); read from disk, never fetched."""

    def __init__(self) -> None:
        self.loaded: dict[int, dict[str, Any]] = {}

    def term(self, number: int, n: int) -> int:
        if not 1 <= number <= 999_999:
            raise _refusal("FINITE_DATA_UNAVAILABLE", "oeis takes an A-number between 1 and 999999, written without the A.")
        entry = self.loaded.get(number) or self._load(number)
        if n not in entry["terms"]:
            raise _refusal(
                "FINITE_DATA_RANGE",
                f"A{number:06d}'s saved b-file holds n = {entry['first']} to {entry['last']}; n = {n} is outside it.",
            )
        value = entry["terms"][n]
        if value is None:
            raise _refusal("FINITE_ARITHMETIC_LIMIT", f"A{number:06d}(n = {n}) is an integer past {MAX_INT_BITS} bits, which the claim language does not hold.")
        return value

    def _load(self, number: int) -> dict[str, Any]:
        folder = os.environ.get(CACHE_ENV, "").strip()
        name = f"b{number:06d}.txt"
        path = Path(folder) / name if folder else None
        if path is None or not path.is_file():
            raise _refusal(
                "FINITE_DATA_UNAVAILABLE",
                f"This machine holds no saved b-file for A{number:06d} ({CACHE_ENV} names the folder). "
                "Fetch it with scripts/oeis_bfile_sweep.py from a checkout; a hosted checker never downloads.",
            )
        if path.stat().st_size > MAX_BFILE_BYTES:
            raise _refusal("FINITE_DATA_UNAVAILABLE", f"The saved b-file for A{number:06d} is larger than {MAX_BFILE_BYTES} bytes.")
        raw = path.read_bytes()
        terms: dict[int, int] = {}
        for line in raw.decode("ascii", "replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            try:
                index = int(parts[0])
                digits = parts[1].lstrip("+-")
                # A term too large for the claim language is kept as None and refused only if a claim reads it,
                # so a long b-file (Fibonacci to n = 1000) is still usable for its small terms.
                value = int(parts[1]) if len(digits) <= 100 else None
                if value is not None and value.bit_length() > MAX_INT_BITS:
                    value = None
            except (ValueError, IndexError):
                raise _refusal("FINITE_DATA_UNAVAILABLE", f"A line of the b-file for A{number:06d} is not 'n a(n)'.") from None
            if len(terms) >= MAX_BFILE_TERMS:
                raise _refusal("FINITE_DATA_UNAVAILABLE", f"The b-file for A{number:06d} has more than {MAX_BFILE_TERMS} terms.")
            terms[index] = value
        if not terms:
            raise _refusal("FINITE_DATA_UNAVAILABLE", f"The saved b-file for A{number:06d} holds no terms.")
        entry = {"terms": terms, "first": min(terms), "last": max(terms), "sha256": hashlib.sha256(raw).hexdigest()}
        self.loaded[number] = entry
        return entry

    def used(self) -> list[dict[str, Any]]:
        return [
            {"sequence": f"A{number:06d}", "bfile_sha256": entry["sha256"], "first_n": entry["first"], "last_n": entry["last"]}
            for number, entry in sorted(self.loaded.items())
        ]


class _Work:
    def __init__(self) -> None:
        self.steps = 0

    def tick(self) -> None:
        self.add(1)

    def add(self, amount: int) -> None:
        """Charge ``amount`` steps; a function that builds or walks a collection pays once per element."""
        self.steps += amount
        if self.steps > MAX_STEPS:
            raise _refusal("FINITE_WORK_EXCEEDED", f"The check needs more than {MAX_STEPS} evaluation steps; shrink the domain or the claim.")


def _int(value: Any) -> int:
    if isinstance(value, bool) or isinstance(value, int):
        return int(value)
    raise _refusal("FINITE_TYPE_ERROR", "An integer was expected here.")


def _bounded(value: int) -> int:
    if value.bit_length() > MAX_INT_BITS:
        raise _refusal("FINITE_ARITHMETIC_LIMIT", f"An integer grew past {MAX_INT_BITS} bits.")
    return value


def _collection(items: list[Any]) -> tuple:
    if len(items) > MAX_COLLECTION:
        raise _refusal("FINITE_COLLECTION_LIMIT", f"A collection grew past {MAX_COLLECTION} elements.")
    return tuple(items)


def _sequence(value: Any) -> tuple:
    if isinstance(value, tuple):
        return value
    if isinstance(value, frozenset):
        return tuple(sorted(value, key=_key))
    raise _refusal("FINITE_TYPE_ERROR", "A tuple or set was expected here.")


def _key(value: Any) -> tuple:
    if isinstance(value, tuple):
        return (1, tuple(_key(item) for item in value))
    if isinstance(value, frozenset):
        return (2, tuple(sorted(_key(item) for item in value)))
    return (0, int(value))


def _order(left: Any, right: Any) -> int:
    """Order two integers (true/false count as integers) or two tuples element-wise; nothing else.

    A whole number is not above or below a tuple, and a set has no order, so any other pairing is refused.
    """
    if isinstance(left, (bool, int)) and isinstance(right, (bool, int)):
        return (int(left) > int(right)) - (int(left) < int(right))
    if isinstance(left, tuple) and isinstance(right, tuple):
        for a, b in zip(left, right):
            if not _same(a, b):
                return _order(a, b)
        return (len(left) > len(right)) - (len(left) < len(right))
    raise _refusal("FINITE_TYPE_ERROR", "Only two whole numbers, or two tuples, can be put in order; a number and a tuple cannot, and sets have no order.")


def _same(left: Any, right: Any) -> bool:
    if isinstance(left, (bool, int)) and isinstance(right, (bool, int)):
        return int(left) == int(right)
    return type(left) is type(right) and left == right


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    raise _refusal("FINITE_NOT_BOOLEAN", "A true/false value was expected here; compare with ==, <, in and so on.")


def _size(value: Any) -> int:
    """How many elements a value holds, counted through nesting (one for a whole number)."""
    if isinstance(value, (tuple, frozenset)):
        return 1 + sum(_size(item) for item in value)
    return 1


def _cost(name: str, args: list[Any], keywords: dict[str, Any]) -> int:
    """The steps a call is charged before it runs: one per element it builds or walks.

    A call that is about to be refused for its arguments costs one step; the function itself says why.
    """
    try:
        sizes = [len(arg) for arg in args if isinstance(arg, (tuple, frozenset))]
        if name == "range":
            count = _range_count([_int(arg) for arg in args])
            return count + 1 if count <= MAX_COLLECTION else 1
        if name == "product":
            if not sizes or len(sizes) != len(args):
                return 1
            count = math.prod(sizes) ** max(1, min(_int(keywords.get("repeat", 1)), 64))
            return count + 1 if count <= MAX_COLLECTION else 1
        if name == "permutations":
            n, r = sizes[0], (sizes[0] if len(args) < 2 else _int(args[1]))
            count = _capped_perm(n, r)
            return count * max(1, r) + 1 if count <= MAX_COLLECTION else 1
        if name == "combinations":
            n, r = sizes[0], _int(args[1])
            count = _capped_comb(n, r)
            return count * max(1, r) + 1 if count <= MAX_COLLECTION else 1
        if name == "subsets":
            return 4 * 2 ** min(sizes[0], 17) + 1
        if name == "sorted":
            return sizes[0] * max(1, sizes[0].bit_length()) + 1
        if name in ("len", "sum", "min", "max", "all", "any", "tuple", "set", "frozenset"):
            return sizes[0] + 1
    except (IndexError, TypeError, ValueError, OverflowError, MemoryError):
        pass
    return 1


def _range_count(numbers: list[int]) -> int:
    start, stop, step = (0, numbers[0], 1) if len(numbers) == 1 else (numbers[0], numbers[1], numbers[2] if len(numbers) == 3 else 1)
    if step > 0:
        return max(0, (stop - start + step - 1) // step)
    return max(0, (start - stop - step - 1) // -step)


def _capped_perm(n: int, r: int) -> int:
    """n!/(n-r)!, or a number just above the collection limit as soon as it is past it."""
    if not 0 <= r <= n:
        return 0
    count = 1
    for index in range(r):
        count *= n - index
        if count > MAX_COLLECTION:
            return MAX_COLLECTION + 1
    return count


def _capped_comb(n: int, r: int) -> int:
    if not 0 <= r <= n:
        return 0
    r = min(r, n - r)
    count = 1
    for index in range(1, r + 1):
        count = count * (n - r + index) // index
        if count > MAX_COLLECTION:
            return MAX_COLLECTION + 1
    return count


def _check_count(count: int) -> None:
    if count > MAX_COLLECTION:
        raise _refusal("FINITE_COLLECTION_LIMIT", f"A collection would exceed {MAX_COLLECTION} elements.")


def _range(*args: Any) -> tuple:
    numbers = [_int(item) for item in args]
    if not 1 <= len(numbers) <= 3 or (len(numbers) == 3 and numbers[2] == 0):
        raise _refusal("FINITE_TYPE_ERROR", "range takes one to three integers and a nonzero step.")
    _check_count(_range_count(numbers))
    return tuple(range(*numbers))


def _product(*args: Any, repeat: int = 1) -> tuple:
    times = _int(repeat)
    if times > 64:
        raise _refusal("FINITE_COLLECTION_LIMIT", "product accepts repeat= up to 64.")
    parts = [_sequence(item) for item in args] * max(0, times)
    _check_count(math.prod(len(part) for part in parts) if parts else 1)
    return tuple(itertools.product(*parts))


def _permutations(sequence: Any, size: Any = None) -> tuple:
    items = _sequence(sequence)
    r = len(items) if size is None else _int(size)
    _check_count(_capped_perm(len(items), r))
    return tuple(itertools.permutations(items, r))


def _combinations(sequence: Any, size: Any) -> tuple:
    items = _sequence(sequence)
    r = _int(size)
    _check_count(_capped_comb(len(items), r))
    return tuple(itertools.combinations(items, r))


def _subsets(sequence: Any) -> tuple:
    items = _sequence(sequence)
    if len(items) > 16:
        raise _refusal("FINITE_COLLECTION_LIMIT", "subsets is limited to sixteen elements.")
    return tuple(frozenset(chosen) for r in range(len(items) + 1) for chosen in itertools.combinations(items, r))


def _all(items: Any) -> bool:
    return all(_bool(item) for item in _sequence(items))


def _any(items: Any) -> bool:
    return any(_bool(item) for item in _sequence(items))


def _extreme(function: Any, items: Any) -> Any:
    values = _sequence(items)
    if not values:
        raise _refusal("FINITE_TYPE_ERROR", "min and max need a non-empty collection.")
    return function(values, key=functools.cmp_to_key(_order))


def _sorted(items: Any) -> tuple:
    return tuple(sorted(_sequence(items), key=functools.cmp_to_key(_order)))


def _freeze(value: Any) -> Any:
    if isinstance(value, (tuple, frozenset)):
        return value
    raise _refusal("FINITE_TYPE_ERROR", "A tuple or set was expected here.")


_FUNCTIONS = {
    "range": _range,
    "len": lambda value: len(_sequence(value)),
    "sum": lambda items: _bounded(sum(_int(item) for item in _sequence(items))),
    "min": lambda items: _extreme(min, items),
    "max": lambda items: _extreme(max, items),
    "abs": lambda value: abs(_int(value)),
    "all": _all,
    "any": _any,
    "sorted": _sorted,
    "tuple": lambda items: _sequence(items),
    "set": lambda items: frozenset(_sequence(items)),
    "frozenset": lambda items: frozenset(_sequence(items)),
    "product": _product,
    "permutations": _permutations,
    "combinations": _combinations,
    "subsets": _subsets,
    "implies": lambda left, right: (not _bool(left)) or _bool(right),
    "gcd": lambda left, right: math.gcd(_int(left), _int(right)),
}
_BIN = {
    ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.FloorDiv: "//", ast.Mod: "%", ast.Pow: "**",
    ast.BitAnd: "&", ast.BitOr: "|", ast.BitXor: "^", ast.LShift: "<<", ast.RShift: ">>",
}


class _Interpreter:
    def __init__(self, work: _Work, data: _Data | None = None) -> None:
        self.work = work
        self.data = data or _Data()

    def run(self, node: ast.AST, scope: dict[str, Any]) -> Any:
        self.work.tick()
        method = getattr(self, "_" + type(node).__name__, None)
        if method is None:
            raise _refusal("FINITE_UNSUPPORTED", f"{type(node).__name__} is not part of the claim language.")
        return method(node, scope)

    def _Expression(self, node: ast.Expression, scope: dict[str, Any]) -> Any:
        return self.run(node.body, scope)

    def _Constant(self, node: ast.Constant, scope: dict[str, Any]) -> Any:
        if isinstance(node.value, (bool, int)):
            return _bounded(int(node.value)) if not isinstance(node.value, bool) else node.value
        raise _refusal("FINITE_UNSUPPORTED", "Only integers and true/false are allowed as constants.")

    def _Name(self, node: ast.Name, scope: dict[str, Any]) -> Any:
        if node.id in ("True", "False"):
            return node.id == "True"
        if node.id not in scope:
            raise _refusal("FINITE_NAME_UNKNOWN", f"{node.id} is not a declared variable.")
        return scope[node.id]

    def _Tuple(self, node: ast.Tuple, scope: dict[str, Any]) -> Any:
        return _collection([self.run(item, scope) for item in node.elts])

    _List = _Tuple

    def _Set(self, node: ast.Set, scope: dict[str, Any]) -> Any:
        return frozenset(_collection([self.run(item, scope) for item in node.elts]))

    def _UnaryOp(self, node: ast.UnaryOp, scope: dict[str, Any]) -> Any:
        value = self.run(node.operand, scope)
        if isinstance(node.op, ast.Not):
            return not _bool(value)
        if isinstance(node.op, ast.USub):
            return _bounded(-_int(value))
        if isinstance(node.op, ast.UAdd):
            return _int(value)
        if isinstance(node.op, ast.Invert):
            return ~_int(value)
        raise _refusal("FINITE_UNSUPPORTED", "That unary operator is not part of the claim language.")

    def _BinOp(self, node: ast.BinOp, scope: dict[str, Any]) -> Any:
        symbol = _BIN.get(type(node.op))
        if symbol is None:
            raise _refusal("FINITE_UNSUPPORTED", "Use // for exact integer division; / is not part of the claim language.")
        left, right = self.run(node.left, scope), self.run(node.right, scope)
        if isinstance(left, tuple) and isinstance(right, tuple) and symbol == "+":
            self.work.add(len(left) + len(right))
            return _collection(list(left + right))
        if isinstance(left, frozenset) and isinstance(right, frozenset) and symbol in "-&|^":
            self.work.add(len(left) + len(right))
            return {"-": left - right, "&": left & right, "|": left | right, "^": left ^ right}[symbol]
        a, b = _int(left), _int(right)
        if symbol in ("//", "%") and b == 0:
            raise _refusal("FINITE_ARITHMETIC_LIMIT", "A division by zero occurred.")
        if symbol == "**":
            if not 0 <= b <= MAX_SHIFT * 4 or abs(a).bit_length() * b > MAX_INT_BITS:
                raise _refusal("FINITE_ARITHMETIC_LIMIT", "A power is outside the allowed size.")
            return a ** b
        if symbol in ("<<", ">>"):
            if not 0 <= b <= MAX_SHIFT:
                raise _refusal("FINITE_ARITHMETIC_LIMIT", "A shift must be between 0 and 64.")
            return _bounded(a << b if symbol == "<<" else a >> b)
        return _bounded({"+": a + b, "-": a - b, "*": a * b, "//": a // b if b else 0, "%": a % b if b else 0,
                         "&": a & b, "|": a | b, "^": a ^ b}[symbol])

    def _BoolOp(self, node: ast.BoolOp, scope: dict[str, Any]) -> Any:
        is_and = isinstance(node.op, ast.And)
        for item in node.values:
            value = _bool(self.run(item, scope))
            if is_and and not value:
                return False
            if not is_and and value:
                return True
        return is_and

    def _IfExp(self, node: ast.IfExp, scope: dict[str, Any]) -> Any:
        return self.run(node.body if _bool(self.run(node.test, scope)) else node.orelse, scope)

    def _Compare(self, node: ast.Compare, scope: dict[str, Any]) -> Any:
        left = self.run(node.left, scope)
        for operator, comparator in zip(node.ops, node.comparators):
            right = self.run(comparator, scope)
            if isinstance(operator, (ast.Eq, ast.NotEq)):
                self.work.add(_size(left) + _size(right))
                ok = (left == right) == isinstance(operator, ast.Eq)
            elif isinstance(operator, (ast.In, ast.NotIn)):
                if not isinstance(right, (tuple, frozenset)):
                    raise _refusal("FINITE_TYPE_ERROR", "in needs a tuple or set on its right.")
                self.work.add(len(right))
                ok = (left in right) == isinstance(operator, ast.In)
            elif isinstance(operator, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)):
                self.work.add(min(_size(left), _size(right)))
                order = _order(left, right)
                ok = {ast.Lt: order < 0, ast.LtE: order <= 0, ast.Gt: order > 0, ast.GtE: order >= 0}[type(operator)]
            else:
                raise _refusal("FINITE_UNSUPPORTED", "That comparison is not part of the claim language.")
            if not ok:
                return False
            left = right
        return True

    def _Subscript(self, node: ast.Subscript, scope: dict[str, Any]) -> Any:
        items = self.run(node.value, scope)
        if not isinstance(items, tuple):
            raise _refusal("FINITE_TYPE_ERROR", "Only tuples can be indexed.")
        if isinstance(node.slice, ast.Slice):
            parts = [None if part is None else _int(self.run(part, scope)) for part in (node.slice.lower, node.slice.upper, node.slice.step)]
            if parts[2] == 0:
                raise _refusal("FINITE_TYPE_ERROR", "A slice step cannot be zero.")
            self.work.add(len(items))
            return items[slice(*parts)]
        index = _int(self.run(node.slice, scope))
        if not -len(items) <= index < len(items):
            raise _refusal("FINITE_INDEX_RANGE", "An index is outside its tuple.")
        return items[index]

    def _Call(self, node: ast.Call, scope: dict[str, Any]) -> Any:
        if isinstance(node.func, ast.Name) and node.func.id == "oeis" and "oeis" not in scope:
            if len(node.args) != 2 or node.keywords:
                raise _refusal("FINITE_TYPE_ERROR", "oeis takes an A-number and an index: oeis(45, n) is A000045 at n.")
            loaded = len(self.data.loaded)
            number, index = _int(self.run(node.args[0], scope)), _int(self.run(node.args[1], scope))
            value = self.data.term(number, index)
            if len(self.data.loaded) > loaded:
                self.work.add(len(self.data.loaded[number]["terms"]))  # reading a b-file is charged once, per term
            return value
        if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCTIONS or node.func.id in scope:
            raise _refusal("FINITE_UNSUPPORTED", "Only the documented functions can be called.")
        if any(isinstance(arg, ast.Starred) for arg in node.args) or any(kw.arg != "repeat" or node.func.id != "product" for kw in node.keywords):
            raise _refusal("FINITE_UNSUPPORTED", "Only product accepts a keyword, repeat=.")
        args = [self.run(arg, scope) for arg in node.args]
        keywords = {kw.arg: self.run(kw.value, scope) for kw in node.keywords}
        self.work.add(_cost(node.func.id, args, keywords))
        try:
            return _FUNCTIONS[node.func.id](*args, **keywords)
        except TypeError as exc:
            raise _refusal("FINITE_TYPE_ERROR", f"{node.func.id} was called with the wrong arguments.") from exc

    def _comprehension(self, node: Any, generators: list[ast.comprehension], scope: dict[str, Any]) -> list[Any]:
        if not generators:
            return [self.run(node.elt, scope)]
        head, rest = generators[0], generators[1:]
        out: list[Any] = []
        for value in _sequence(self.run(head.iter, scope)):
            inner = dict(scope)
            self._bind(head.target, value, inner)
            if all(_bool(self.run(test, inner)) for test in head.ifs):
                out.extend(self._comprehension(node, rest, inner))
                _check_count(len(out))
        return out

    @staticmethod
    def _bind(target: ast.AST, value: Any, scope: dict[str, Any]) -> None:
        if isinstance(target, ast.Name):
            if target.id in _FUNCTIONS or target.id in ("True", "False"):
                raise _refusal("FINITE_UNSUPPORTED", f"{target.id} cannot be used as a variable name.")
            scope[target.id] = value
        elif isinstance(target, ast.Tuple) and isinstance(value, tuple) and len(target.elts) == len(value):
            for part, item in zip(target.elts, value):
                _Interpreter._bind(part, item, scope)
        else:
            raise _refusal("FINITE_UNSUPPORTED", "A loop variable must be a name or a tuple of names matching the items.")

    def _ListComp(self, node: ast.ListComp, scope: dict[str, Any]) -> Any:
        return tuple(self._comprehension(node, node.generators, scope))

    _GeneratorExp = _ListComp

    def _SetComp(self, node: ast.SetComp, scope: dict[str, Any]) -> Any:
        return frozenset(self._comprehension(node, node.generators, scope))


def _parse(text: Any, label: str) -> ast.Expression:
    if not isinstance(text, str) or not text.strip():
        raise _refusal("FINITE_INPUT_INVALID", f"{label} must be a non-empty formal expression.")
    if len(text) > MAX_CHARS:
        raise _refusal("FINITE_INPUT_INVALID", f"{label} is longer than {MAX_CHARS} characters.")
    try:
        return ast.parse(text.strip(), mode="eval")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        raise _refusal("FINITE_SYNTAX", f"{label} is not a valid expression in the claim language.") from exc


def _declarations(problem: Any) -> list[tuple[str, ast.Expression]]:
    if not isinstance(problem, str) or not problem.strip():
        raise _refusal("FINITE_INPUT_INVALID", "The domain must be a non-empty declaration such as 'x in range(0, 50)'.")
    if len(problem) > MAX_CHARS:
        raise _refusal("FINITE_INPUT_INVALID", f"The domain is longer than {MAX_CHARS} characters.")
    found: list[tuple[str, ast.Expression]] = []
    for part in problem.split(";"):
        match = _DECLARATION.match(part)
        if match is None or not _NAME.match(match.group(1)):
            raise _refusal("FINITE_INPUT_INVALID", "Declare each variable as 'name in <finite set>', separated by semicolons.")
        name = match.group(1)
        if name in _FUNCTIONS or name == "oeis" or name in ("True", "False") or any(name == seen for seen, _ in found):
            raise _refusal("FINITE_INPUT_INVALID", f"{name} is reserved or declared twice.")
        found.append((name, _parse(match.group(2), f"The domain of {name}")))
    if len(found) > MAX_VARIABLES:
        raise _refusal("FINITE_INPUT_INVALID", f"A check declares at most {MAX_VARIABLES} variables.")
    return found


def _json(value: Any) -> Any:
    if isinstance(value, bool):
        return value
    if isinstance(value, tuple):
        return [_json(item) for item in value]
    if isinstance(value, frozenset):
        return [_json(item) for item in sorted(value, key=_key)]
    return int(value)


def _show(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, tuple):
        return "(" + ", ".join(_show(item) for item in value) + (",)" if len(value) == 1 else ")")
    if isinstance(value, frozenset):
        return "{" + ", ".join(_show(item) for item in sorted(value, key=_key)) + "}" if value else "{}"
    return str(value)


def _canonical(core: dict[str, Any]) -> bytes:
    return json.dumps(core, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def check_finite(kind: str, problem: str, answer: str) -> dict[str, Any]:
    """Check the claim ``answer`` at every point of the domain ``problem``."""
    if kind != "finite_claim":
        raise _refusal("STRUCTURED_KIND_UNSUPPORTED", "The finite-claim checker handles kind finite_claim only.")
    try:
        return _check(kind, problem, answer)
    except RecursionError as exc:
        raise _refusal("FINITE_SYNTAX", "An expression is nested too deeply.") from exc


def _check(kind: str, problem: str, answer: str) -> dict[str, Any]:
    declared = _declarations(problem)
    claim = _parse(answer, "The claim")
    work = _Work()
    data = _Data()
    interpreter = _Interpreter(work, data)
    domains: list[tuple[Any, ...]] = []
    for name, expression in declared:
        values = _sequence(interpreter.run(expression, {}))
        if any(isinstance(item, bool) for item in values) and not all(isinstance(item, bool) for item in values):
            raise _refusal("FINITE_TYPE_ERROR", f"The domain of {name} mixes true/false with integers.")
        domains.append(values)
    sizes = [len(values) for values in domains]
    points = math.prod(sizes)
    if points > MAX_DOMAIN_POINTS:
        raise _refusal(
            "FINITE_DOMAIN_TOO_LARGE",
            f"The declared domain has {points} points; this check handles at most {MAX_DOMAIN_POINTS}. Nothing was sampled.",
        )
    names = [name for name, _ in declared]
    counterexample: dict[str, Any] | None = None
    checked = 0
    for point in itertools.product(*domains):
        scope = dict(zip(names, point))
        checked += 1
        if not _bool(interpreter.run(claim, scope)):
            counterexample = {name: _json(value) for name, value in scope.items()}
            shown = ", ".join(f"{name} = {_show(value)}" for name, value in scope.items())
            break
    verdict = "FINITE_FALSE" if counterexample is not None else "FINITE_TRUE"
    core = {
        "schema": SCHEMA,
        "case_id": CASE_ID,
        "kind": kind,
        "problem": problem,
        "answer": answer,
        "variables": names,
        "domain_sizes": sizes,
        "domain_points": points,
        "points_checked": checked,
        "verdict": verdict,
        "result": {"counterexample": counterexample},
        "scope": SCOPE,
        "limits": LIMITS,
    }
    sources = data.used()
    if sources:
        core["data"] = sources
    receipt = {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}
    if counterexample is None:
        sentence = f"True on the whole declared domain: {answer} held at all {points} points of {problem}."
        worked = [
            f"Read the domain: {', '.join(f'{name} has {size} values' for name, size in zip(names, sizes))}.",
            f"Counted {points} points, within the limit of {MAX_DOMAIN_POINTS}.",
            f"Evaluated the claim at each of the {points} points; it was true every time.",
        ]
    else:
        sentence = f"False: at {shown} the claim {answer} fails."
        worked = [
            f"Read the domain: {', '.join(f'{name} has {size} values' for name, size in zip(names, sizes))}.",
            f"Counted {points} points, within the limit of {MAX_DOMAIN_POINTS}.",
            f"Evaluated the claim in order; the first point where it is false is {shown} (point {checked} of {points}).",
        ]
    return projection.envelope(
        {
            "case_id": CASE_ID,
            "kind": kind,
            "verdict": verdict,
            "answer_sentence": sentence,
            "how_worked": worked,
            "not_checked": "Only the declared finite domain was checked; nothing outside it, and no English wording of the claim, was."
            + (" " + EVIDENCE_NOTE if sources else ""),
            "scope": SCOPE,
            "limits": LIMITS,
            "receipt": receipt,
            "board_url": "https://darthceltic.github.io/mathcase/visitor/",
        },
        sources=[SOURCE],
        untrusted=["problem", "answer", "answer_sentence", "how_worked", "not_checked"],
    )


def replay(packet: object) -> dict[str, Any]:
    if not isinstance(packet, dict) or packet.get("schema") != SCHEMA:
        raise _refusal("REPLAY_UNSUPPORTED", f"Use schema {SCHEMA}.")
    try:
        expected = check_finite(packet["kind"], packet["problem"], packet["answer"])["data"]["receipt"]
    except KeyError as exc:
        raise _refusal("FINITE_RECEIPT_INVALID", "The finite-claim receipt is missing a required field.") from exc
    if _canonical(packet) != _canonical(expected):
        raise _refusal("FINITE_RECEIPT_MISMATCH", "The saved finite-claim receipt differs from exact recomputation.")
    return projection.envelope(
        {"verdict": "RECEIPT_VERIFIED", "case_id": CASE_ID, "receipt": expected,
         "board_url": "https://darthceltic.github.io/mathcase/visitor/", "scope": SCOPE},
        sources=[SOURCE],
    )
