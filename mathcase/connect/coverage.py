"""Engine-owned coverage map for the plain-question and catalog surfaces.

The map is deliberately a small, deterministic contract: a kind is only
advertised with an example, a state, and the checker/evidence boundary that
supports it.  It is returned by MCP and can be rendered by the visitor site;
it is not a claim that every wording in a mathematical subject is supported.
"""

from __future__ import annotations

from typing import Any

from mathcase.connect import projection


SCHEMA = "mathcase-coverage-map-v1"
SOURCE = "mathcase/connect/coverage.py"


_ROWS: tuple[dict[str, Any], ...] = (
    {
        "kind": "exact arithmetic",
        "state": "answers",
        "examples": ["What is 2 + 2?", "Is 7 times 8 equal to 54?"],
        "checked_by": "bounded-concrete-math and decimal-rational receipt replay",
        "boundary": "finite exact integers and decimals; unsupported notation declines",
    },
    {
        "kind": "formal rational expressions",
        "state": "recognised_not_yet_checkable",
        "examples": [
            "kind=evaluate, problem='1/2 + 1/3', answer='5/6'",
            "kind=identity, problem='(x + 1)^2', answer='x^2 + 2*x + 1'",
            "kind=simplify, problem='(x^2 - 1)/(x - 1)', answer='x + 1'",
        ],
        "checked_by": "mathcase_check_math exact rational parser, canonical polynomial comparison and bounded rational witnesses",
        "boundary": "formal notation only; evaluate is closed, identity/simplify support up to six variables, degree 12 and bounded witness values",
    },
    {
        "kind": "polynomial roots",
        "state": "recognised_not_yet_checkable",
        "examples": ["kind=roots, problem='x^2 - 5*x + 6', answer='2, 3'"],
        "checked_by": "mathcase_check_math exact substitution and quadratic discriminant",
        "boundary": "formal degree-one/two polynomials with rational roots; irrational roots decline",
    },
    {
        "kind": "factorization",
        "state": "recognised_not_yet_checkable",
        "examples": ["kind=factorization, problem='x^2 - 5*x + 6', answer='(x - 2)*(x - 3)'"],
        "checked_by": "mathcase_check_math exact expansion and canonical comparison",
        "boundary": "the factors are expanded and checked; irreducibility is not inferred",
    },
    {
        "kind": "linear systems",
        "state": "recognised_not_yet_checkable",
        "examples": ["kind=linear_system, problem='x+y=5; x-y=1', answer='x=3; y=2'"],
        "checked_by": "mathcase_check_math exact determinant and substitution",
        "boundary": "one- or two-variable systems with a non-zero determinant; singular systems decline",
    },
    {
        "kind": "linear inequalities",
        "state": "recognised_not_yet_checkable",
        "examples": ["kind=inequality, problem='2*x+3 < 11', answer='x < 4'"],
        "checked_by": "mathcase_check_math exact coefficient sign and boundary comparison",
        "boundary": "one-variable linear inequalities over rationals; constant or nonlinear forms decline",
    },
    {
        "kind": "number properties",
        "state": "answers",
        "examples": ["Is 91 prime?", "What is the gcd of 84 and 126?", "What is 15% of 80?"],
        "checked_by": "typed bounded-concrete-math receipt",
        "boundary": "allowlisted finite inputs and exact integer arithmetic",
    },
    {
        "kind": "roots and factors",
        "state": "answers",
        "examples": ["What is the square root of 144?", "Factor 1001"],
        "checked_by": "integer and quadratic root/factor receipts",
        "boundary": "whole-number roots and bounded integer factorization only",
    },
    {
        "kind": "circle area",
        "state": "answers",
        "examples": [
            "What is the area of a circle with radius 3?",
            "Find the area of a circle with radius 3.",
            "Calculate the area of a circle of radius 3.",
            "A circle has radius 3. What is its area?",
            "Circle area for radius 3?",
        ],
        "checked_by": "exact coefficient-of-pi receipt and replay",
        "boundary": "typed nonnegative radius; pi stays symbolic and units are not inferred",
    },
    {
        "kind": "geometry basics",
        "state": "answers",
        "examples": [
            "What is the area of a rectangle with width 5 and height 3?",
            "A rectangle is 5 by 3. What is its area?",
            "What is the perimeter of a rectangle with width 5 and height 3?",
            "A rectangle is 5 by 3. What is its perimeter?",
            "What is the area of a triangle with base 6 and height 4?",
        ],
        "checked_by": "exact rectangle and triangle geometry receipts with replay",
        "boundary": "nonnegative exact dimensions in compatible units; no diagram inference or measurement uncertainty",
    },
    {
        "kind": "ratios and rates",
        "state": "answers",
        "examples": [
            "What is the ratio of 12 to 18?",
            "Simplify the ratio 12:18",
            "What is the ratio of 4 to 6?",
            "What is the unit rate for 120 miles in 3 hours?",
            "A car travels 60 kilometers in 2 hours.",
        ],
        "checked_by": "exact ratio reduction and unit-rate receipts with replay",
        "boundary": "positive integer ratios and positive exact rates; units are labels, not inferred conversions",
    },
    {
        "kind": "triangle midpoint",
        "state": "recognised_not_yet_checkable",
        "examples": ["Check a right-triangle midpoint"],
        "checked_by": "typed coordinate midpoint checker is available through MCP",
        "boundary": "plain-language route needs the three integer-coordinate points before checking",
    },
    {
        "kind": "probability",
        "state": "answers",
        "examples": ["What is the probability of exactly two heads in three coin flips?"],
        "checked_by": "finite binomial probability receipt",
        "boundary": "finite independent-trial models with stated assumptions",
    },
    {
        "kind": "symbolic polynomial calculus",
        "state": "answers",
        "examples": ["What is the derivative of x^3?"],
        "checked_by": "bounded polynomial coefficient differentiation receipt",
        "boundary": "finite integer-coefficient polynomials; no arbitrary expressions",
    },
    {
        "kind": "linear inequalities",
        "state": "recognised_not_yet_checkable",
        "examples": ["If x < 5 and y < 3, is x + y < 8 for integers?"],
        "checked_by": "linear SMT checker is available for typed bounds",
        "boundary": "plain-language route asks for explicit domain/bounds before checking",
    },
    {
        "kind": "research and open problems",
        "state": "not_yet",
        "examples": ["Is every even number greater than 2 the sum of two primes?", "Is there a largest prime number?"],
        "checked_by": "Explore links and bounded saved evidence, never an unrestricted proof",
        "boundary": "open claims decline or point to scoped evidence up to N",
    },
    {
        "kind": "guided proof and revision",
        "state": "recognised_not_yet_checkable",
        "examples": ["Odd numbers build squares (TS01)", "n^2+n+41 counterexample (TS12)", "gcd certificate (TS14)"],
        "checked_by": "ordered provider-free session records linked to replayed checker receipts",
        "boundary": "the caller supplies wording and methods; the first slice is limited to TS01, TS12 and TS14",
    },
)


def get_map() -> dict[str, Any]:
    """Return a copy-safe, deterministic map for MCP and the visitor site."""
    return projection.envelope(
        {
            "schema": SCHEMA,
            "entries": [dict(row, examples=list(row["examples"])) for row in _ROWS],
            "states": {
                "answers": "The engine can produce an exact result and replayable receipt.",
                "recognised_not_yet_checkable": "The wording is recognised, but a typed assumption or checker input is still needed.",
                "not_yet": "No safe current route; use the named next step or Explore evidence.",
            },
            "policy": "A kind is covered only when this row, its checker boundary, and tests ship together.",
        },
        sources=[SOURCE],
    )
