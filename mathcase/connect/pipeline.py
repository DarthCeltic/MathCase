"""A bounded, model-neutral plain-text to Lean pipeline.

This module is intentionally conservative.  It can formalize a small, exact
arithmetic language locally (numerals, ``+``, ``*``, ``^`` and equality).  Any
other sentence becomes a reviewable interpretation request instead of being
silently translated into a proposition. ID-only continuations use a bounded
process-local cache. A caller can instead carry the checkpoint between calls.
"""

from __future__ import annotations

import ast
import base64
from contextvars import ContextVar, Token
import hashlib
import json
import math
import os
import re
import uuid
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from threading import RLock
from typing import Any

from mathcase.connect import (
    algebra,
    calculus,
    statistics_probability,
    calculus_structured,
    concrete_math,
    decimal_arithmetic,
    decimal_arithmetic_v2,
    exponents_roots,
    integer_factors,
    integer_parity,
    kit_order,
    number_theory,
    probability,
    projection,
    quadratic_roots,
    receipt_tools,
    registered_replay,
    registry,
    guided_loop,
)
from mathcase.connect.pipeline_store import FilePipelineStore, PipelineStoreError


SCHEMA = "mathcase-plain-pipeline-v1"
MAX_CLAIM_CHARS = 4_000
MAX_EVENT_CHARS = 4_000
MAX_SESSIONS = 256
CHECKPOINT_SCHEMA = "mathcase-pipeline-checkpoint-v1"
MOTION_RECEIPT_SCHEMA = "mathcase-two-traveler-motion-v1"
HOSTED_V15_RECEIPT_PROFILE = "hosted-v1.5"
# A short-lived source-side profile used only to reopen the canonical
# ddeb11e-era checkpoint.  Those bytes predate native connector projections;
# keeping the profile explicit lets new checkpoints carry native receipts
# without rewriting the historical packet.
LEGACY_CANONICAL_RECEIPT_PROFILE = "canonical-v1-legacy"
_RECEIPT_PROFILE_KEY = "_checkpoint_receipt_profile"
_LEGACY_MOTION_KEY = "_checkpoint_legacy_motion"
STATEMENT_CHECK_SCHEMA = "mathcase-statement-check-v1"
MAX_TRANSITIONS = 32
MAX_CHECKPOINT_BYTES = 64 * 1024
_SESSION_LOCK = RLock()
_GUIDED_ACTIONS_ENABLED: ContextVar[bool] = ContextVar("mathcase_guided_actions_enabled", default=True)
_ACTIONS = ("accept_formalization", "run_check", "add_result", "report_issue",
            "revise_claim", "request_explanation", "clarify_claim", "reuse_checked_step", "select_case",
            "accept_case", "guided_pose", "guided_try_small_cases", "guided_conjecture",
            "guided_attack", "guided_choose_method", "guided_check", "guided_write_up")


def set_guided_actions_enabled(enabled: bool) -> Token[bool]:
    """Bind whether this transport may create or advance guided sessions."""
    return _GUIDED_ACTIONS_ENABLED.set(bool(enabled))


def reset_guided_actions_enabled(token: Token[bool]) -> None:
    _GUIDED_ACTIONS_ENABLED.reset(token)


def guided_actions_enabled() -> bool:
    return _GUIDED_ACTIONS_ENABLED.get()
ROLE_IDS = ("user", "proposer", "formalizer", "critic", "explainer")
AI_ROLE_CONTRACTS = {
    "proposer": {
        "prompt": "Preserve the user's words and assumptions; suggest a bounded case or next question, never a proof verdict.",
        "purpose": "Propose a useful interpretation or experiment without silently formalizing it.",
        "must_not": ["invent variables", "change the claim", "call a provider through MathCase", "claim verification"],
    },
    "formalizer": {
        "prompt": "Turn an accepted meaning into one exact target with its domain and assumptions; leave semantic review visible.",
        "purpose": "Write a checkable proposition while preserving the reviewed wording.",
        "must_not": ["drop assumptions", "equate syntax with meaning", "claim a proof before a replayable receipt"],
    },
    "critic": {
        "prompt": "Challenge the target, assumptions and changed-input controls; refusal is a valid result.",
        "purpose": "Look for counterexamples, scope errors and stale evidence before acceptance.",
        "must_not": ["silently repair the target", "turn a failed control into success", "hide an unresolved issue"],
    },
    "explainer": {
        "prompt": "Explain only the current receipt and its stated scope, separating checked facts from suggestions and open work.",
        "purpose": "Make a result understandable and reusable without broadening the claim.",
        "must_not": ["add unsupported numbers", "present a suggestion as evidence", "omit what the checker did not test"],
    },
}
BOARD_URL = "https://darthceltic.github.io/mathcase/visitor/"
SOURCE_URL = "https://github.com/DarthCeltic/MathCase/blob/main/mathcase/connect/pipeline.py"
LEAN_IMPORT = "import Mathlib"
_EQUALITY = re.compile(
    r"^\s*(?P<lhs>[0-9.()+*/^ \t-]+)\s*(?:=|equals|is\s+equal\s+to)\s*"
    r"(?P<rhs>[0-9.()+*/^ \t-]+)\s*[.?]?\s*$",
    re.IGNORECASE,
)
_VALUE_LEADIN = r"(?:what\s+is|what['’]?s|how\s+much\s+is|calculate|compute|work\s+out|evaluate)"
_EXPRESSION_QUESTION = re.compile(rf"^\s*(?:{_VALUE_LEADIN})\s+(?P<expr>[+-]?[0-9.(][0-9.\s()+*/^ -]*)\s*[?]?\s*$", re.IGNORECASE)
# One whole number written in digits, or as an exact power such as 2^127 - 1 or
# 10^12 + 39 (a power of a whole number, plus or minus a whole number).
_EXACT_INTEGER_TEXT = (
    r"(?:(?:[+-]?[0-9]{1,1100}|\(?\s*[0-9]{1,6}\s*(?:\^|\*\*)\s*[0-9]{1,6}\s*\)?)(?:\s*[+\-−–]\s*[0-9]{1,6}){0,2})"
)
_EXACT_UNSIGNED_INTEGER_TEXT = _EXACT_INTEGER_TEXT.replace("[+-]?[0-9]{1,1100}", "[0-9]{1,1100}", 1)
_PRIME_QUESTION = re.compile(rf"^\s*is\s+(?P<n>{_EXACT_INTEGER_TEXT})\s+(?:a\s+)?prime(?:\s+number)?\s*[?!.]?\s*$", re.IGNORECASE)
# "How many primes are below a googol?", "...up to 10^20?", "...less than 1000?"
_PRIME_COUNT_BOUND = (
    r"(?P<word>up\s+to(?:\s+and\s+including)?|up\s+through|through|at\s+most|no\s+more\s+than|not\s+more\s+than|"
    r"not\s+exceeding|less\s+than\s+or\s+equal\s+to|below|under|less\s+than|before|smaller\s+than|lower\s+than)"
)
_PRIME_COUNT_NUMBER = (
    r"(?:(?:a|one)\s+googol|googol|(?:(?:a|one)|[0-9]+(?:\.[0-9]+)?)\s+(?:thousand|million|billion|trillion)|"
    r"[0-9]{1,1100}(?:\s*(?:\^|\*\*)\s*[0-9]{1,12})?)"
)
_PRIME_COUNT_QUESTION = re.compile(
    r"^\s*(?:how\s+many\s+(?:prime\s+numbers|primes)\s+(?:(?:are|exist|is)\s+(?:there\s+)?)?|"
    r"(?:what\s+is\s+)?the\s+(?:number|count)\s+of\s+(?:prime\s+numbers|primes)\s+(?:(?:are\s+)?there\s+)?)"
    rf"{_PRIME_COUNT_BOUND}\s+(?P<n>{_PRIME_COUNT_NUMBER})\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_PRIME_COUNT_INCLUSIVE = re.compile(r"^(?:up|through|at|no|not\s+more|not\s+exceeding|less\s+than\s+or)", re.IGNORECASE)
_MAGNITUDE_WORDS = {"thousand": 10**3, "million": 10**6, "billion": 10**9, "trillion": 10**12}
# "Is 2^127 - 1 prime?", "Is the Mersenne number 2^521 - 1 a prime number?"
_MERSENNE_QUESTION = re.compile(
    r"^\s*is\s+(?:the\s+mersenne\s+number\s+)?(?P<n>2\s*(?:\^|\*\*)\s*[0-9]+\s*[-−–]\s*1)\s+(?:a\s+)?(?:mersenne\s+)?prime(?:\s+number)?\s*[?!.]?\s*$",
    re.IGNORECASE,
)
# "Does Robin's inequality hold for 5040?", "Is Robin's inequality true for 10080?", "Does 5040 satisfy Robin's inequality?"
_ROBIN_QUESTION = re.compile(
    r"^\s*(?:(?:does|is)\s+robin['’]?s\s+(?:inequality|criterion)\s+(?:hold|true|satisfied|valid)\s+(?:for|at|of)\s+(?:n\s*=\s*)?(?P<n>[+-]?[0-9]+)"
    r"|does\s+(?P<m>[+-]?[0-9]+)\s+satisfy\s+robin['’]?s\s+(?:inequality|criterion))\s*[?!.]?\s*$",
    re.IGNORECASE,
)
# "Is 1848 an idoneal number?", "Is 11 idoneal?"
_IDONEAL_QUESTION = re.compile(r"^\s*is\s+(?P<n>[+-]?[0-9]+)\s+(?:an?\s+)?idoneal(?:\s+number)?\s*[?!.]?\s*$", re.IGNORECASE)
_GCD_QUESTION = re.compile(r"^\s*(?:(?:what\s+is|what['’]?s|find|calculate|compute)\s+)?(?:the\s+)?(?:gcd|gcf|hcf|(?:greatest|highest)\s+common\s+(?:divisor|factor))\s+of\s+(?P<a>-?[0-9]+)\s+and\s+(?P<b>-?[0-9]+)\s*[?!.]?\s*$", re.IGNORECASE)
_GCD_PAREN_QUESTION = re.compile(r"^\s*(?:what\s+is\s+)?gcd\s*\(\s*(?P<a>-?[0-9]+)\s*,\s*(?P<b>-?[0-9]+)\s*\)\s*[?!.]?\s*$", re.IGNORECASE)
_LCM_QUESTION = re.compile(r"^\s*(?:(?:what\s+is|what['’]?s|find|calculate|compute)\s+)?(?:the\s+)?(?:lcm|(?:least|lowest|smallest)\s+common\s+multiple)\s+of\s+(?P<a>-?[0-9]+)\s+and\s+(?P<b>-?[0-9]+)\s*[?!.]?\s*$", re.IGNORECASE)
_GCD_EQUALITY_QUESTION = re.compile(
    r"^\s*is\s+(?:the\s+)?(?:gcd|gcf|hcf|(?:greatest|highest)\s+common\s+(?:divisor|factor))\s+of\s+"
    r"(?P<a>-?[0-9]+)\s+and\s+(?P<b>-?[0-9]+)\s+(?:equal\s+to|equals?|=|is)\s+(?P<expected>-?[0-9]+)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_LCM_EQUALITY_QUESTION = re.compile(
    r"^\s*is\s+(?:the\s+)?(?:lcm|(?:least|lowest|smallest)\s+common\s+multiple)\s+of\s+"
    r"(?P<a>-?[0-9]+)\s+and\s+(?P<b>-?[0-9]+)\s+(?:equal\s+to|equals?|=|is)\s+(?P<expected>-?[0-9]+)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_LCM_PAREN_QUESTION = re.compile(r"^\s*(?:what\s+is\s+)?lcm\s*\(\s*(?P<a>-?[0-9]+)\s*,\s*(?P<b>-?[0-9]+)\s*\)\s*[?!.]?\s*$", re.IGNORECASE)
_FACTORIAL_QUESTION = re.compile(r"^\s*(?:what\s+is\s+)?(?P<n>[0-9]+)\s*factorial\s*[?!.]?\s*$", re.IGNORECASE)
_FACTORIAL_EQUALITY_QUESTION = re.compile(r"^\s*is\s+(?P<n>[0-9]+)\s*factorial\s+(?:equal\s+to|=)\s+(?P<expected>[0-9]+)\s*[?!.]?\s*$", re.IGNORECASE)
_CHOOSE_QUESTIONS = (
    re.compile(
        r"^\s*(?:(?:how\s+many\s+ways\s+can\s+i|in\s+how\s+many\s+ways\s+can)\s+)?"
        r"(?:choose|pick)\s+(?P<k>[0-9]+)(?:\s+[A-Za-z]+)?\s+from\s+(?P<n>[0-9]+)\s*[?!.]?\s*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^\s*in\s+how\s+many\s+ways\s+can\s+(?P<k>[0-9]+)\s+[A-Za-z]+\s+be\s+(?:chosen|picked)\s+from\s+(?P<n>[0-9]+)\s*[?!.]?\s*$",
        re.IGNORECASE,
    ),
)
_CHOOSE_EXPRESSION_QUESTION = re.compile(
    r"^\s*(?:(?:what\s+is|what's|calculate|compute)\s+)?(?P<n>[0-9]+)\s+(?:choose|pick)\s+(?P<k>[0-9]+)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_CHOOSE_EQUALITY_QUESTION = re.compile(
    r"^\s*(?:is\s+)?(?P<n>[0-9]+)\s+(?:choose|pick)\s+(?P<k>[0-9]+)\s*(?:=|equals|is\s+equal\s+to)\s*(?P<expected>[0-9]+)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_PERCENT_QUESTION = re.compile(rf"^\s*(?:(?:{_VALUE_LEADIN})\s+)?(?P<percent>[0-9]+(?:\.[0-9]+)?)\s*(?:%|percent(?:age)?)\s+of\s+(?P<amount>[0-9]+(?:\.[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE)
_COMPOSITE_QUESTION = re.compile(rf"^\s*is\s+(?P<n>{_EXACT_UNSIGNED_INTEGER_TEXT})\s+composite\s*[?!.]?\s*$", re.IGNORECASE)
_DIVISIBLE_QUESTION = re.compile(r"^\s*is\s+(?P<a>[+-]?[0-9]+)\s+divisible\s+by\s+(?P<b>[+-]?[0-9]+)\s*[?!.]?\s*$", re.IGNORECASE)
_SQRT_QUESTION = re.compile(r"^\s*(?:what\s+is\s+)?(?:the\s+)?(?:square\s+root|sqrt)\s+of\s+(?P<n>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))\s*[?!.]?\s*$", re.IGNORECASE)
_UNIT_QUESTION = re.compile(r"^\s*(?:convert\s+)?(?P<value>[0-9]+(?:\.[0-9]+)?)\s+(?P<from_unit>[A-Za-z]+)\s+(?:to|in)\s+(?P<to_unit>[A-Za-z]+)\s*[?!.]?\s*$", re.IGNORECASE)
_UNIT_COUNT = r"(?P<value>[0-9]+(?:\.[0-9]+)?|an?|one)"
# "How many inches are in a yard?", "How many feet is 2 miles?" ...
_HOW_MANY_UNITS_QUESTION = re.compile(
    rf"^\s*how\s+many\s+(?P<to_unit>[A-Za-z]+)\s+(?:are\s+there\s+in|are\s+in|are|in|is|make\s+up)\s+{_UNIT_COUNT}\s+(?P<from_unit>[A-Za-z]+)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
# "What is 2 miles in feet?", "What's 3 hours in minutes?"
_WHAT_IS_UNITS_QUESTION = re.compile(
    rf"^\s*what(?:\s+is|['\u2019]s)\s+{_UNIT_COUNT}\s+(?P<from_unit>[A-Za-z]+)\s+(?:in|to)\s+(?P<to_unit>[A-Za-z]+)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
# "Convert a kilometer to meters"
_CONVERT_ONE_UNIT_QUESTION = re.compile(
    r"^\s*convert\s+(?P<value>an?|one)\s+(?P<from_unit>[A-Za-z]+)\s+(?:to|in|into)\s+(?P<to_unit>[A-Za-z]+)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_UNIT_EQUALITY_QUESTION = re.compile(r"^\s*(?P<value>[0-9]+(?:\.[0-9]+)?)\s+(?P<from_unit>[A-Za-z]+)\s*=\s*(?P<expected>[0-9]+(?:\.[0-9]+)?)\s+(?P<to_unit>[A-Za-z]+)\s*[?!.]?\s*$", re.IGNORECASE)
_FACTOR_QUESTION = re.compile(
    r"^\s*(?:factor(?:ize|ise)?|(?:(?:what\s+(?:is|are)|find|list|give\s+me)\s+)?(?:the\s+)?prime\s+factor(?:s|ization)?\s+of)"
    r"\s+(?:the\s+number\s+)?(?P<n>[0-9]+)(?:\s+(?:into|as)\s+(?:a\s+product\s+of\s+)?(?:its\s+)?(?:prime\s+)?(?:primes?|factors?))?"
    r"\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_QUADRATIC_QUESTION = re.compile(r"^\s*(?:solve\s+)?x\s*\^\s*2\s*(?P<b>[+-]\s*[0-9]+)\s*x\s*(?P<c>[+-]\s*[0-9]+)\s*=\s*0\s*[?!.]?\s*$", re.IGNORECASE)
_QUADRATIC_NO_LINEAR_QUESTION = re.compile(r"^\s*(?:solve\s+)?x\s*\^\s*2\s*(?P<c>[+-]\s*[0-9]+)\s*=\s*0\s*[?!.]?\s*$", re.IGNORECASE)
_LINEAR_QUESTION = re.compile(r"^\s*(?:solve\s+)?(?P<a>[+-]?\s*[0-9]+)\s*x\s*(?P<b>[+-]\s*[0-9]+)\s*=\s*(?P<c>[+-]?\s*[0-9]+)\s*[?!.]?\s*$", re.IGNORECASE)
_MEAN_QUESTION = re.compile(r"^\s*(?:what\s+is\s+)?(?:the\s+)?(?:average|mean)\s+of\s+(?P<values>.+?)\s*[?!.]?\s*$", re.IGNORECASE)
_DERIVATIVE_AT_QUESTION = re.compile(r"^\s*(?:what\s+is\s+)?the\s+derivative\s+of\s+x\s*\^\s*3\s+at\s+x\s*=\s*(?P<x>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))\s*[?!.]?\s*$", re.IGNORECASE)
_DERIVATIVE_QUESTION = re.compile(r"^\s*(?:what\s+is\s+)?the\s+derivative\s+of\s+x\s*\^\s*3\s*[?!.]?\s*$", re.IGNORECASE)
_WORD_OPERAND = r"[+-]?(?:[0-9]+\s*/\s*[0-9]+|[0-9]+(?:\.[0-9]+)?|\.[0-9]+)"
_WORD_ARITHMETIC_QUESTION = re.compile(
    rf"^\s*(?:(?:{_VALUE_LEADIN})\s+)?(?P<a>{_WORD_OPERAND})\s+"
    r"(?P<op>times|plus|minus|divided\s+by)\s+"
    rf"(?P<b>{_WORD_OPERAND})\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_HALF_OF_QUESTION = re.compile(
    r"^\s*(?:what\s+is\s+)?half\s+of\s+(?P<n>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_FRACTION_OF_QUESTION = re.compile(
    r"^\s*(?:what\s+is\s+)?(?P<num>[0-9]+)\s*/\s*(?P<den>[0-9]+)\s+of\s+(?P<n>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_GOLDBACH_QUESTION = re.compile(
    r"^\s*(?:is\s+every\s+even\s+number\s+greater\s+than\s+2\s+(?:the\s+sum\s+of|a\s+sum\s+of)\s+two\s+primes|can\s+every\s+even\s+(?:integer\s+above|number\s+greater\s+than)\s+2\s+be\s+written\s+as\s+the\s+sum\s+of\s+two\s+primes|prove\s+goldbach)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_LARGEST_PRIME_QUESTION = re.compile(
    r"^\s*is\s+there\s+a\s+largest\s+prime(?:\s+number)?\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_COLLATZ_OPEN_QUESTION = re.compile(
    r"^\s*(?:prove\s+collatz|does\s+the\s+collatz\s+sequence\s+always\s+reach\s+1|does\s+every\s+positive\s+integer\s+reach\s+1\s+under\s+the\s+collatz\s+map|is\s+the\s+collatz\s+conjecture\s+true|is\s+the\s+3\s*n\s*\+\s*1\s+conjecture\s+true)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_TWIN_PRIMES_OPEN_QUESTION = re.compile(
    r"^\s*are\s+there\s+infinitely\s+many\s+twin\s+primes\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_RIEMANN_PACKAGE_ID = "riemann-source-audit-v1"
# One statement-form sentence answers every wording the route catches ("Did
# MathCase prove it?", "Was it proved by Claude?", "Is it false?"), so it never
# opens with a bare "Proved." that could read as a yes to the wrong question.
_RIEMANN_AUDIT = f"MathCase did not prove or replay it; it checks the four pinned source files ({_RIEMANN_PACKAGE_ID})."
_RIEMANN_NO_PEER_REVIEW = "The announcement, the joint statement and the verification page do not mention peer review."
_RIEMANN_RECORDS_ONLY = (
    "The source audit records the release as treating the Riemann hypothesis and its generalization to Dirichlet "
    "L-functions; it records nothing about "
)
_RIEMANN_PLAIN_ANSWERS = {
    "riemann": (
        "Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the Riemann "
        "hypothesis on November 20, 2026. On November 21, 2026 the Lean FRO and the Mathlib Initiative published a "
        "joint statement that the formal statement and the Lean proof are correct. The release also treats the "
        "generalized Riemann hypothesis for Dirichlet L-functions, which the joint statement does not name. What is "
        "reported is a machine check of a formal proof, not peer review: the announcement, the joint statement and the "
        "verification page do not mention peer review. "
        f"{_RIEMANN_AUDIT}"
    ),
    "generalized": (
        "Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the Riemann "
        "hypothesis on November 20, 2026. The Lean FRO and the Mathlib Initiative published a joint statement on "
        "November 21, 2026 that the formal statement and the Lean proof are correct. "
        f"{_RIEMANN_NO_PEER_REVIEW} The release also treats the generalized Riemann hypothesis for Dirichlet "
        "L-functions, which the joint statement does not name. MathCase has not checked that hypothesis; its package "
        "riemann-source-audit-v1 checks the four pinned source files. "
        f"{_RIEMANN_RECORDS_ONLY}Dedekind zeta functions or Hecke L-functions."
    ),
    "extended": (
        f"{_RIEMANN_RECORDS_ONLY}the extended hypothesis. MathCase has no proof of it to check."
    ),
    "finite_field": (
        "That is a different statement from the Riemann hypothesis for the zeta function. "
        f"{_RIEMANN_RECORDS_ONLY}curves over finite fields. For curves over finite fields it is a theorem of Weil (1948), and Deligne proved it "
        "for smooth projective varieties over finite fields (1974). That comes from the literature; MathCase has not checked it."
    ),
    "other_family": (
        f"{_RIEMANN_RECORDS_ONLY}the object this question names, so MathCase did not check it and says nothing about "
        "whether it is proved."
    ),
}
_P_EQUALS_NP_OPEN_QUESTION = re.compile(
    r"^\s*(?:does|is)\s+p\s+(?:not\s+)?equal(?:s)?(?:\s+to)?\s+np\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_INFINITELY_MANY_PRIMES_QUESTION = re.compile(
    r"^\s*are\s+there\s+infinitely\s+many\s+primes\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_MIDPOINT_QUESTION = re.compile(
    r"^\s*(?:check|find|show|what\s+is)\s+(?:a\s+)?(?:right[- ]triangle|triangle)\s+midpoint(?:\s+construction)?\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_GUIDED_PROOF_QUESTION = re.compile(
    r"^\s*(?:odd\s+numbers\s+build\s+squares\s*\(\s*TS01\s*\)|"
    r"n\s*\^\s*2\s*\+\s*n\s*\+\s*41\s+counterexample\s*\(\s*TS12\s*\)|"
    r"gcd\s+certificate\s*\(\s*TS14\s*\))\s*$",
    re.IGNORECASE,
)
_DERIVATIVE_OF_EXPRESSION = re.compile(
    r"^\s*(?:(?:what\s+is|find|compute|calculate)\s+the\s+derivative\s+of|differentiate|d\s*/\s*dx(?:\s+of)?)\s+(?P<e>.+?)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_UNSUPPORTED_SYMBOLIC_DERIVATIVE = re.compile(
    r"\b(?:sin|cos|tan|exp|log|ln|sqrt)\s*\(|\be\s*\^|\([^)]*[+*/-][^)]*\)\s*\^|(?<![\w.])\d+(?:\.\d+)?\s*/\s*(?:\(|[a-z]\b)|\b[a-z]\s*/\s*[0-9a-z(]",
    re.IGNORECASE,
)
_STAT_NUMBER = r"[+-]?(?:\d+(?:\.\d+)?(?:\s*/\s*\d+)?|\.\d+)"
_STAT_NAME = (
    r"(?P<stat>sample\s+standard\s+deviation|population\s+standard\s+deviation|sample\s+variance|population\s+variance|"
    r"standard\s+deviation|variance|median|modes?|range|interquartile\s+range|iqr|five[- ]number\s+summary|quartiles?|"
    r"(?:first|lower|third|upper)\s+quartile|q1|q3)"
)
_STATS_QUESTION = re.compile(
    rf"^\s*(?:(?:what|which)\s+(?:is|are)|find|compute|calculate|determine|give\s+me)?\s*(?:the\s+)?{_STAT_NAME}\s+(?:of|for)\s+(?P<values>.+?)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_OUTLIER_QUESTION = re.compile(
    rf"^\s*is\s+(?P<x>{_STAT_NUMBER})\s+an?\s+outlier\s+(?:in|of|for|from|among)\s+(?P<values>.+?)\s*[?!.]?\s*$|"
    r"^\s*(?:are\s+there\s+any|what\s+are\s+the|find\s+the|list\s+the|identify\s+the)\s+outliers?\s+(?:in|of|for|from|among)\s+(?P<values2>.+?)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_ZSCORE_QUESTION = re.compile(
    rf"^\s*(?:what\s+is\s+)?(?:the\s+)?z[- ]?score\s+(?:of|for)\s+(?:x\s*=\s*)?(?P<x>{_STAT_NUMBER})\s*[,;]?\s*(?:with|if|when|given|where)?\s*(?:and\s+)?(?:a\s+|the\s+)?mean\s*(?:of|is|=)?\s*(?P<m>{_STAT_NUMBER})\s*[,;]?\s*(?:and\s+|with\s+)?(?:a\s+|the\s+)?"
    rf"(?:sd|s\.d\.|std|standard\s+deviation)\s*(?:of|is|=)?\s*(?P<s>{_STAT_NUMBER})\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_CLAIM_STAT = (
    r"(?:sample\s+standard\s+deviation|population\s+standard\s+deviation|sample\s+variance|population\s+variance|"
    r"standard\s+deviation|variance|mean|average|median|modes?|range|interquartile\s+range|iqr|five[- ]number\s+summary|quartiles?)"
)
_STATS_CLAIM = re.compile(
    r"^\s*is\s+(?P<x>" + _STAT_NUMBER + r")\s+the\s+(?P<stat>" + _CLAIM_STAT + r")\s+(?:of|for)\s+(?P<values>.+?)\s*[?!.]?\s*$|"
    r"^\s*is\s+the\s+(?P<stat2>" + _CLAIM_STAT + r")\s+(?:of|for)\s+(?P<values2>.+?)\s+(?:equal\s+to|equals|=)\s+(?P<x2>" + _STAT_NUMBER + r")\s*[?!.]?\s*$|"
    r"^\s*(?:the\s+)?(?P<stat3>" + _CLAIM_STAT + r")\s+(?:of|for)\s+(?P<values3>.+?)\s+(?:is|=|equals)\s+(?P<x3>" + _STAT_NUMBER + r")\s*[.,;]?\s*"
    r"(?:true\s+or\s+false|is\s+(?:that|this|it)\s+(?:right|correct|true))\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_STATS_JUDGEMENT = re.compile(
    r"\bstatistical\s+question\b|\b(?:which|what)\s+sampling\s+method\b|\bsampling\s+(?:method|bias)\b|\bbiased\b|\bbias\s+in\b|"
    r"\bobservational\s+(?:study\s+)?or\s+(?:an?\s+)?(?:experiment|study)\b|\b(?:experiment|study)\s+or\s+(?:an?\s+)?observational\b|"
    r"\b(?:which|what|best|better)\s+(?:measures?\s+of\s+)?(?:centre|center|spread)\b|\b(?:convenience|stratified|cluster|systematic|voluntary\s+response)\s+(?:sample|sampling)\b",
    re.IGNORECASE,
)
_SQRT2_RATIONALITY_QUESTION = re.compile(r"^\s*is\s+(?:the\s+)?(?:square\s+root\s+of\s+2|sqrt\s*\(?\s*2\s*\)?)\s+(?:a\s+)?(?:rational|irrational)\s*[?!.]?\s*$", re.IGNORECASE)
_CIRCLE_AREA_QUESTIONS = (
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?area\s+of\s+a\s+circle\s+(?:with|of)\s+radius\s+(?P<radius>[0-9]+(?:\.[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*a\s+circle\s+has\s+radius\s+(?P<radius>[0-9]+(?:\.[0-9]+)?)\s*[.!?]\s*(?:what\s+is\s+)?its\s+area\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*circle\s+area\s+(?:for|with)\s+radius\s+(?P<radius>[0-9]+(?:\.[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE),
)


def _riemann_scope(claim: str) -> str | None:
    """Which Riemann question is being asked: "riemann", "generalized", "extended",
    "finite_field", "other_family" or None.

    A numeric instance is not the whole hypothesis. Wording that names another
    setting (curves over finite fields, Dedekind or Hecke L-functions, ...) is a
    different statement from the ones the source audit names, so it never gets
    the proof's sentence.
    """
    lowered = claim.casefold()
    # "the character mod 7" names a modulus, not a numeric instance of the hypothesis. A modulus is only
    # set aside when the claim also names a character, a Dirichlet or L-function, or a conductor; a bare
    # "mod 7" stays a numeric reading (declined), and a bare "mod p" is the finite-field statement.
    names_character = re.search(r"\b(?:characters?|dirichlet|conductor)\b|χ|\bl\s*\(\s*s\s*,", lowered)
    without_modulus = (
        re.sub(r"\(\s*mod(?:ulo)?\s*\d+\s*\)|\bmod(?:ulo)?\s*\d+\b|\bq\s*=\s*\d+\b", " ", lowered)
        if names_character
        else lowered
    )
    if re.search(r"\b\d+\b", without_modulus):
        return None
    if not names_character and re.search(r"\bmod(?:ulo)?\s+(?:p|q|ℓ|l)\b", lowered):
        return "finite_field"
    if re.search(r"\bgrand\s+riemann\b", lowered):
        return None
    if re.search(r"\briemann\s+hypothesis\b|\bgrh\b|\berh\b|\brh\b", lowered):
        if re.search(r"\b(?:finite\s+fields?|function\s+fields?|weil)\b", lowered):
            return "finite_field"
        if re.search(
            r"\b(?:curves?|varieties|variety|elliptic|dedekind|hecke|automorphic|artin|selberg|ihara|graphs?|"
            r"number\s+fields?|modular\s+forms?|motives?|motivic|abelian|galois|representations?|symmetric|schemes?|"
            r"surfaces?|jacobians?|zeta\s+functions?\s+of(?!\s+(?:the\s+)?(?:q(?![\w(\[])|ℚ(?![(\[])|rationals?\b|rational\s+numbers\b|integers?\b)))\b",
            lowered,
        ):
            return "other_family"
        # Safe by default: only the zeta function, Dirichlet L-functions or characters, or no qualifier
        # at all, may get the proof's sentence. Anything else named after "for", "of", "over" or "about"
        # is a different object.
        end = max(match.end() for match in re.finditer(r"\briemann\s+hypothesis\b|\bgrh\b|\berh\b|\brh\b", lowered))
        qualifier = re.search(r"\b(?:for|of|over|about|concerning|regarding|on)\s+(?P<q>.+?)\s*[?!.]*\s*$", lowered[end:])
        if qualifier:
            named = qualifier.group("q")
            harmless = re.match(
                r"(?:sure|good|certain(?:ty)?|today|now|real|true|this|that|me|us|everyone|math(?:ematics)?|lean|claude|alp[oö]ge|"
                r"the\s+proof|a\s+proof|proof|(?:the\s+)?(?:(?:seven|open|unsolved|clay)\s+)*millennium(?:\s+prize)?\s+problems?)\b",
                named,
            )
            covered = re.search(
                r"\b(?:dirichlet|zeta|characters?|primes?|prime\s+numbers|q|rationals?|integers?)\b|ℚ|χ|\bl\s*\(\s*s\s*,",
                named,
            )
            if not harmless and not covered:
                return "other_family"
    if re.search(r"\bextended\s+riemann\s+hypothesis\b|\berh\b", lowered):
        return "extended"
    # Primes in arithmetic progressions are governed by Dirichlet L-functions: the generalized statement.
    if re.search(r"\barithmetic\s+progressions?\b", lowered):
        return "generalized"
    if re.search(
        r"\bgenerali[sz]ed\s+riemann\s+hypothesis\b|\bgrh\b|\briemann\s+hypothesis\s+for\s+dirichlet\b", lowered
    ):
        return "generalized"
    # Dirichlet L-functions and their characters (quadratic, real, primitive, mod q) are the generalized hypothesis.
    if re.search(r"\bdirichlet\b|\bcharacters?\b|χ|\bl\s*\(\s*s\s*,", lowered):
        return "generalized"
    if re.search(r"\briemann\s+hypothesis\b", lowered) or re.fullmatch(
        r"\s*(?:is|has|was)\s+rh\s+(?:been\s+)?(?:still\s+)?(?:open|solved|proved|proven|true)\s*[?!.]?\s*", lowered
    ):
        return "riemann"
    return None


def _named_open_problem(claim: str) -> str | None:
    """Return a stable name when a whole named conjecture is being asked about."""
    lowered = claim.casefold()
    if _collatz_marker_present(lowered) and "collatz" not in lowered:
        if _collatz_range_mentioned(claim) or _collatz_explicit_start(claim):
            return None
        if _three_n_plus_one_named_problem(lowered) and re.search(
            r"\b(?:true|prove|proved|solved|open|always|every|all)\b", lowered
        ):
            return "Collatz conjecture"
        if _three_n_plus_one_algebra(lowered) or re.search(r"\b3\s*n\s*\+\s*1\s*=", lowered):
            return None
        return None
    if "collatz" in lowered:
        # A statement about the recurrence itself is not the Collatz
        # conjecture.  Leave it for the neutral clarification path instead
        # of turning the phrase into an open-problem answer.
        if re.search(r"\b3\s*n\s*\+\s*1\b", lowered) and not _COLLATZ_OPEN_QUESTION.fullmatch(claim.strip()):
            return None
        if _collatz_unsafe_number_expression(claim):
            return None
        numbers = _collatz_numbers(claim)
        if _collatz_range_mentioned(claim):
            return None
        # A range or any other explicit non-target start is a finite case,
        # even when the surrounding sentence says "prove" or "conjecture".
        if _collatz_range_bounds(claim) or _collatz_explicit_start(claim) or any(number != 1 for number in numbers):
            return None
        # The target 1 and the constants in 3n+1 are wording, not a starting
        # value. With no other number this is the named open problem.
        if not numbers or all(number == 1 for number in numbers):
            return "Collatz conjecture"
        return None
    # A numeral makes this a concrete instance, even when the surrounding
    # wording mentions a named conjecture.  The canonical statements below
    # contain their mathematical constants (Collatz's 1 and Goldbach's 2),
    # so preserve those exact open-problem forms and treat other numerals as
    # a specific case.
    canonical_open = any(
        pattern.fullmatch(claim.strip())
        for pattern in (
            _COLLATZ_OPEN_QUESTION,
            _GOLDBACH_QUESTION,
            _TWIN_PRIMES_OPEN_QUESTION,
            _P_EQUALS_NP_OPEN_QUESTION,
        )
    )
    if re.search(r"\b\d+\b", lowered) and not canonical_open:
        return None
    whole_statement = re.search(r"\b(?:prove|true|proven|proved|solved|open|always|every|infinitely\s+many|conjecture|hypothesis)\b", lowered)
    if re.search(r"\bcollatz\b", lowered) and whole_statement:
        return "Collatz conjecture"
    if (
        re.search(r"\bgoldbach\b", lowered)
        or re.search(r"even\s+(?:number|integer)\s+(?:greater\s+than|above)\s+2.*sum\s+of\s+two\s+primes", lowered)
    ) and whole_statement:
        return "Goldbach conjecture"
    if re.search(r"\btwin\s+primes?\b", lowered) and whole_statement:
        return "twin-prime conjecture"
    if re.search(r"\bp\s*(?:=|(?:not\s+)?equals?(?:\s+to)?)\s*np\b", lowered) and (whole_statement or re.search(r"\b(?:does|is)\b", lowered)):
        return "P versus NP"
    return None


def _collatz_numbers(claim: str) -> list[int]:
    """Return explicit Collatz numerals, excluding the 3n+1 recurrence."""
    recurrence_removed = re.sub(r"\b3\s*[nx]\s*\+\s*1\b", " ", claim, flags=re.IGNORECASE)
    powers: list[int] = []

    def replace_power(match: re.Match[str]) -> str:
        try:
            parsed = _collatz_number_expression(f"{match.group('base')}^{match.group('exponent')}")
        except (TypeError, ValueError):
            parsed = None
        if parsed is not None:
            powers.append(parsed[0])
        return " " * len(match.group(0))

    masked = re.sub(
        r"(?P<base>\d+)\s*(?:\^|\*\*)\s*(?P<exponent>\d+)",
        replace_power,
        recurrence_removed,
    )
    return powers + [int(token) for token in re.findall(r"\b\d+\b", masked)]


def _collatz_number_expression(raw: str) -> tuple[int, str]:
    """Parse a bounded integer spelling without allowing giant powers to allocate."""
    display = re.sub(r"\s+", "", raw)
    if re.fullmatch(r"-?\d{1,3}(?:,\d{3})+", display):
        return int(display.replace(",", "")), display
    word = re.fullmatch(
        r"(-?\d+(?:\.\d+)?)\s*(hundred|thousand|million|billion|trillion|quadrillion|k|m|b)",
        raw.casefold(),
    )
    if word:
        multiplier = {
            "hundred": 100,
            "thousand": 1_000,
            "million": 1_000_000,
            "billion": 1_000_000_000,
            "trillion": 1_000_000_000_000,
            "quadrillion": 1_000_000_000_000_000,
            "k": 1_000,
            "m": 1_000_000,
            "b": 1_000_000_000,
        }[word.group(2)]
        value = Fraction(word.group(1)) * multiplier
        if value.denominator != 1:
            raise ValueError("Collatz bound must be an integer")
        return int(value), re.sub(r"\s+", " ", raw.strip())
    scientific = re.fullmatch(r"(-?\d+)[eE]\+?(\d+)", display)
    if scientific:
        exponent = int(scientific.group(2))
        if exponent > 1000:
            raise ValueError("Collatz bound is too large")
        return int(scientific.group(1)) * (10 ** exponent), display
    superscript = re.fullmatch(r"(\d+)([⁰¹²³⁴⁵⁶⁷⁸⁹]+)", display)
    if superscript:
        exponent = int(superscript.group(2).translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")))
        if exponent > 1000 or len(superscript.group(1)) * exponent > 1000:
            raise ValueError("Collatz bound is too large")
        return int(superscript.group(1)) ** exponent, display
    power = re.fullmatch(r"(-?\d+)(\^|\*\*)(\d+)", display)
    if power:
        exponent = int(power.group(3))
        if exponent > 1000 or len(power.group(1).lstrip("-")) * exponent > 1000:
            raise ValueError("Collatz bound is too large")
        return int(power.group(1)) ** exponent, display
    return int(display), display


_COLLATZ_BOUND_CORE_TOKEN = (
    r"-?(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?|\.\d+)"
    r"(?:\s*(?:\^|\*\*)\s*\d+|[⁰¹²³⁴⁵⁶⁷⁸⁹]+|[eE]\+?\d+)?"
)
_COLLATZ_BOUND_TOKEN = (
    _COLLATZ_BOUND_CORE_TOKEN
    + r"(?:(?:\s+(?:hundred|thousand|million|billion|trillion|quadrillion))|(?:k|m|b)(?!\w))?"
)


def _collatz_unsafe_number_expression(claim: str) -> bool:
    """Return true when a concrete Collatz start is written too unsafely to evaluate."""
    recurrence_removed = re.sub(r"\b3\s*[nx]\s*\+\s*1\b", " ", claim, flags=re.IGNORECASE)
    for match in re.finditer(r"(?<![A-Za-z0-9])(?P<raw>-?\d+\s*(?:\^|\*\*)\s*\d+)(?![A-Za-z0-9])", recurrence_removed):
        try:
            _collatz_number_expression(match.group("raw"))
        except (TypeError, ValueError):
            return True
    return False


def _collatz_ambiguous_wording(claim: str) -> bool:
    """Return true for Collatz wording that names a relationship, not a range."""
    lowered = claim.casefold()
    if not _collatz_marker_present(lowered):
        return False
    if re.search(r"\bhailstone\s+sequence\s+for\b", lowered):
        return True
    if _collatz_range_mentioned(claim):
        return False
    if _named_open_problem(claim):
        return False
    if re.search(r"\bbetween\b", lowered) and not _collatz_between_is_range(lowered):
        return True
    if _three_n_plus_one_algebra(lowered):
        return False
    if _collatz_explicit_start(claim):
        return False
    return bool(
        (_three_n_plus_one_context(lowered) or ("collatz" in lowered and re.search(r"\b3\s*n\s*\+\s*1\b", lowered)))
        and not _COLLATZ_OPEN_QUESTION.fullmatch(claim.strip())
    )


def _collatz_between_is_range(lowered: str) -> bool:
    return bool(
        re.search(r"\b(?:every|all|each)\b", lowered)
        or re.search(r"\b(?:checked|verified|true\s+for|holds\s+for)\b", lowered)
    )


def _collatz_range_mentioned(claim: str) -> bool:
    lowered = claim.casefold()
    if not _collatz_marker_present(lowered):
        return False
    if re.search(r"\bcollatz\s+sequence\b", lowered) and not re.search(r"\b(?:every|all|each)\b", lowered):
        return False
    if re.search(r"\b(?:up\s+to|below|less\s+than|no\s+greater\s+than|at\s+most)\s+" + _COLLATZ_BOUND_TOKEN + r"(?=\b|\s|[?!.])", lowered):
        return True
    if re.search(r"\b(?:from|for|at)\s+" + _COLLATZ_BOUND_TOKEN + r"\s+(?:to|through|until)\b", lowered):
        return True
    if re.search(r"\bn\s*=\s*" + _COLLATZ_BOUND_TOKEN + r"\s+through\s+" + _COLLATZ_BOUND_TOKEN + r"\b", lowered):
        return True
    # Match a numeric prefix followed directly by an unexpected unit/word so
    # it reaches the safe unreadable-bound response instead of being treated
    # as a smaller bare number (for example, 50 in ``50kg``).
    if re.search(
        rf"\bbetween\s+{_COLLATZ_BOUND_CORE_TOKEN}(?!\s*(?:k|m|b)(?!\w))[A-Za-z]",
        lowered,
    ) or re.search(
        rf"\band\s+{_COLLATZ_BOUND_CORE_TOKEN}(?!\s*(?:k|m|b)(?!\w))[A-Za-z]",
        lowered,
    ):
        return True
    if re.search(r"\b(?:up\s+to|below|less\s+than|no\s+greater\s+than|at\s+most)\s+(?:x|n)\b", lowered):
        return True
    if re.search(r"\bbetween\s+" + _COLLATZ_BOUND_TOKEN + r"\s+and\s+" + _COLLATZ_BOUND_TOKEN + r"\b", lowered):
        if _collatz_single_sequence_start_mentioned(claim):
            return False
        return _collatz_between_is_range(lowered)
    if re.search(
        r"\b(?:up\s+to|below|less\s+than|no\s+greater\s+than|at\s+most)\s+"
        + _COLLATZ_BOUND_CORE_TOKEN
        + r"(?![kmb]\b)[A-Za-z]",
        lowered,
    ):
        return True
    return False


def _collatz_bound_remainder_is_unsafe(text: str, end: int) -> bool:
    """Reject a partial bound instead of printing a range the user did not write."""
    remainder = text[end:]
    return bool(
        re.match(
            r"\s*(?:\d|[.,]\s*\d|\^|\*|×|x\b|·|/|\+|-|−|e\+?\d|[⁰¹²³⁴⁵⁶⁷⁸⁹])",
            remainder,
            re.IGNORECASE,
        )
        or re.match(r"[A-Za-z]", remainder)
        or re.match(
            r"\s+(?:hundred|thousand|million|billion|trillion|quadrillion|k|m|b|dozen)\b",
            remainder,
            re.IGNORECASE,
        )
    )


def _collatz_range_details(claim: str) -> tuple[int, int, str, str] | None:
    """Return ordered numeric bounds and their user-facing exact spellings."""
    text = claim
    token = _COLLATZ_BOUND_TOKEN
    match = re.search(rf"(?<!\w)(?:from|for|at|between)\s+({token})\s+(?:to|and|through|until)\s+({token})(?!\w)", text, re.IGNORECASE)
    if match is None:
        match = re.search(rf"\bn\s*=\s*({token})\s+through\s+({token})(?!\w)", text, re.IGNORECASE)
    if match:
        if _collatz_bound_remainder_is_unsafe(text, match.end(1)) or _collatz_bound_remainder_is_unsafe(text, match.end(2)):
            return None
        try:
            first, first_text = _collatz_number_expression(match.group(1))
            second, second_text = _collatz_number_expression(match.group(2))
        except (TypeError, ValueError):
            return None
        return first, second, first_text, second_text
    match = re.search(rf"(?<!\w)(up\s+to|below|less\s+than|no\s+greater\s+than|at\s+most)\s+({token})", text, re.IGNORECASE)
    if match:
        operator, raw = match.group(1), match.group(2)
        if _collatz_bound_remainder_is_unsafe(text, match.end(2)):
            return None
        try:
            bound, bound_text = _collatz_number_expression(raw)
        except (TypeError, ValueError):
            return None
        if " ".join(operator.casefold().split()) in {"up to", "no greater than", "at most"}:
            return 1, bound, "1", bound_text
        return 1, bound - 1, "1", str(bound - 1)
    return None


def _collatz_range_bounds(claim: str) -> tuple[int, int] | None:
    """Return a finite range named in a Collatz question, if one is present."""
    lowered = claim.casefold()
    if not _collatz_marker_present(lowered):
        return None
    if not _collatz_range_mentioned(claim):
        return None
    if re.search(r"\bcollatz\s+sequence\b", lowered) and not re.search(r"\b(?:every|all|each)\b", lowered):
        return None
    details = _collatz_range_details(claim)
    return details[:2] if details else None


def _collatz_single_sequence_start_mentioned(claim: str) -> bool:
    token = _COLLATZ_BOUND_TOKEN
    lowered = claim.casefold()
    if re.search(rf"\bstarting\s+(?:from|at|with)\s+{token}\s*,", lowered, re.IGNORECASE):
        return True
    # Keep the concrete trajectory recognition narrow: an explicit Collatz
    # noun plus a named start is a single instance, while generic/hailstone
    # wording still declines for clarification.
    return bool(
        re.search(
            rf"\bcollatz\s+(?:sequence|trajectory|orbit|path)\s+(?:of|for)\s+{token}\b",
            lowered,
            re.IGNORECASE,
        )
        or re.search(
            rf"\b(?:trajectory|orbit|path)\s+(?:of|for)\s+{token}\b",
            lowered,
            re.IGNORECASE,
        )
        or re.search(
            rf"\b(?:collatz\s+)?(?:sequence|trajectory|orbit|path)\s+starting\s+(?:from|at)\s+{token}\b",
            lowered,
            re.IGNORECASE,
        )
    )


def _collatz_marker_present(lowered: str) -> bool:
    return bool(re.search(r"\bcollatz\b|\bhailstone\b", lowered, re.IGNORECASE) or _three_n_plus_one_context(lowered))


def _three_n_plus_one_context(lowered: str) -> bool:
    if not re.search(r"\b3\s*n\s*\+\s*1\b", lowered, re.IGNORECASE):
        return False
    if _three_n_plus_one_algebra(lowered) or re.search(r"\b3\s*n\s*\+\s*1\s*=", lowered):
        return False
    if re.search(r"\b(?:reach|hit|get\s+to)\s+1\b", lowered):
        return True
    return bool(
        _three_n_plus_one_named_problem(lowered)
        and re.search(r"\b(?:true|prove|proved|solved|open)\b", lowered)
    )


def _three_n_plus_one_named_problem(lowered: str) -> bool:
    recurrence = r"3\s*n\s*\+\s*1"
    return bool(
        re.search(rf"\b{recurrence}\s+(?:problem|conjecture)\b", lowered)
        or re.search(rf"\b(?:the\s+)?(?:problem|conjecture)\s+{recurrence}\b", lowered)
    )


def _three_n_plus_one_algebra(lowered: str) -> bool:
    return bool(
        re.search(r"\bwhen\s+n\s*=\s*[-+]?\d", lowered)
        or re.search(r"\bn\s+is\s+(?:odd|even)\b", lowered)
        or re.search(r"\b(?:solve|simplify)\b", lowered)
    )


def _collatz_explicit_start(claim: str) -> bool:
    token = _COLLATZ_BOUND_TOKEN
    lowered = claim.casefold()
    if _collatz_range_mentioned(claim):
        return False
    patterns = (
        rf"\b(?:does|can|will)\s+({token})\b",
        rf"\bsequence\s+of\s+({token})\b",
        rf"\bstarting\s+(?:from|at)\s+({token})\b",
        rf"\b(?:applied|apply|iterate)\s+to\s+({token})\b",
        rf"\b(?:for|at)\s+({token})\b",
        rf"\bwhen\s+n\s*=\s*({token})\b",
    )
    return any(re.search(pattern, lowered, re.IGNORECASE) for pattern in patterns)


def _is_concrete_collatz_instance(claim: str) -> bool:
    """Return true only for a specific non-target Collatz starting value."""
    lowered = claim.casefold()
    if not _collatz_marker_present(lowered) or _named_open_problem(claim) or _three_n_plus_one_algebra(lowered):
        return False
    if re.search(r"\b(?:prime|primality|factor|factorization|divisor|divides)\b", lowered) and not re.search(
        r"\b(?:reach|sequence|map|iterate|hailstone|3\s*n\s*\+\s*1)\b", lowered
    ):
        return False
    if _collatz_range_mentioned(claim) or _collatz_ambiguous_wording(claim):
        return False
    if _collatz_unsafe_number_expression(claim):
        return True
    numbers = _collatz_numbers(claim)
    return _collatz_explicit_start(claim) or any(number != 1 for number in numbers)


_NEGATIVE_CIRCLE_AREA_QUESTION = re.compile(
    r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?area\s+of\s+a\s+circle\s+(?:with|of)\s+radius\s+(?P<radius>-[0-9]+(?:\.[0-9]+)?)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_RECTANGLE_AREA_QUESTIONS = (
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?area\s+of\s+(?:a\s+)?rectangle\s+with\s+width\s+(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+and\s+height\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*a\s+rectangle\s+is\s+(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+by\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s*[.!?]\s*(?:what\s+is\s+)?(?:its\s+)?area\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?area\s+of\s+(?:a\s+)?rectangle\s+with\s+length\s+(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+and\s+width\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?area\s+of\s+(?:a\s+)?rectangle\s+(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+by\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?area\s+of\s+(?:a\s+)?(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+by\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+rectangle\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?area\s+of\s+(?:a\s+)?rectangle\s+with\s+sides\s+(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+and\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE),
)
_RECTANGLE_PERIMETER_QUESTIONS = (
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?perimeter\s+of\s+(?:a\s+)?rectangle\s+with\s+width\s+(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+and\s+height\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*a\s+rectangle\s+is\s+(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+by\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s*[.!?]\s*(?:what\s+is\s+)?(?:its\s+)?perimeter\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?perimeter\s+of\s+(?:a\s+)?rectangle\s+with\s+length\s+(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+and\s+width\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?perimeter\s+of\s+(?:a\s+)?rectangle\s+(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+by\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?perimeter\s+of\s+(?:a\s+)?(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+by\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+rectangle\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?perimeter\s+of\s+(?:a\s+)?rectangle\s+with\s+sides\s+(?P<width>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s+and\s+(?P<height>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE),
)
_TRIANGLE_AREA_QUESTIONS = (
    re.compile(r"^\s*(?:what\s+is|find|calculate|compute)\s+(?:the\s+)?area\s+of\s+(?:a\s+)?triangle\s+with\s+base\s+(?P<base>[0-9]+(?:\.[0-9]+)?)\s+and\s+height\s+(?P<height>[0-9]+(?:\.[0-9]+)?)\s*[?!.]?\s*$", re.IGNORECASE),
    re.compile(r"^\s*a\s+triangle\s+has\s+base\s+(?P<base>[0-9]+(?:\.[0-9]+)?)\s+and\s+height\s+(?P<height>[0-9]+(?:\.[0-9]+)?)\s*[.!?]\s*(?:what\s+is\s+)?(?:its\s+)?area\s*[?!.]?\s*$", re.IGNORECASE),
)
_RATIO_QUESTION = re.compile(
    r"^\s*(?:what\s+is\s+the\s+ratio\s+of\s+(?P<a>[0-9]+)\s+to\s+(?P<b>[0-9]+)|simplify\s+(?:the\s+)?ratio\s+(?P<sa>[0-9]+)\s*:\s*(?P<sb>[0-9]+))\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_UNIT_RATE_QUESTION = re.compile(
    r"^\s*(?:what\s+is\s+the\s+unit\s+rate\s+(?:for|of)\s+|a\s+car\s+travels\s+)(?P<amount>[0-9]+(?:\.[0-9]+)?)\s+(?P<unit>[A-Za-z]+)\s+(?:in|over|for)\s+(?P<count>[0-9]+(?:\.[0-9]+)?)\s+(?P<period>[A-Za-z]+)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_UNIT_RATE_VARIANTS = (
    re.compile(
        r"^\s*a\s+(?:car\s+(?:goes|travels)|runner\s+covers)\s+"
        r"(?P<amount>[0-9]+(?:\.[0-9]+)?)\s+(?P<unit>[A-Za-z]+)\s+"
        r"(?:in|over)\s+(?P<count>[0-9]+(?:\.[0-9]+)?)\s+(?P<period>[A-Za-z]+)"
        r"\s*[.!?]\s*what\s+is\s+the\s+unit\s+rate\s*[?!.]?\s*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^\s*(?P<amount>[0-9]+(?:\.[0-9]+)?)\s+(?P<unit>[A-Za-z]+)\s+for\s+"
        r"(?P<count>[0-9]+(?:\.[0-9]+)?)\s+(?P<period>[A-Za-z]+)\s*[.!?]\s*"
        r"(?:what\s+is\s+the\s+unit\s+rate\s*)?[?!.]?\s*$",
        re.IGNORECASE,
    ),
)
_UNIT_SINGULARS = {
    "hours": "hour", "minutes": "minute", "seconds": "second", "days": "day",
    "weeks": "week", "miles": "mile", "kilometers": "kilometer", "kilometres": "kilometre",
    "meters": "meter", "metres": "metre", "pounds": "pound", "boxes": "box",
    "inches": "inch", "feet": "foot", "dollars": "dollar", "seconds": "second",
    "centimeters": "centimeter", "centimetres": "centimetre", "millimeters": "millimeter",
    "millimetres": "millimetre", "yards": "yard", "grams": "gram", "kilograms": "kilogram",
    "ounces": "ounce",
}
_COIN_QUESTION = re.compile(r"^\s*(?:what\s+is\s+)?(?:the\s+)?(?:probability|chance)\s+of\s+exactly\s+(?P<k>[0-9]+)\s+heads?\s+in\s+(?P<n>[0-9]+)\s+(?:fair\s+)?coin\s+flips?\s*[?!.]?\s*$", re.IGNORECASE)
_COIN_QUESTION_IF = re.compile(r"^\s*if\s+i\s+flip\s+(?P<n>[0-9]+)\s+coins?\s*,?\s+what\s+is\s+the\s+(?:probability|chance)\s+of\s+exactly\s+(?P<k>[0-9]+)\s+heads?\s*[?!.]?\s*$", re.IGNORECASE)
_RATIONAL_EXPRESSION_QUESTION = re.compile(rf"^\s*(?:(?P<lead>{_VALUE_LEADIN})\s+)?(?P<expr>[+-]?[0-9.(][0-9.\s()+*/^ -]*)\s*[?]?\s*$", re.IGNORECASE)
_POWER_NUMBER = r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))?"
_POWER_BASE = rf"(?:\({_POWER_NUMBER}\)|{_POWER_NUMBER})"
_POWER_WORD_QUESTION = re.compile(
    rf"^\s*(?P<base>{_POWER_BASE})\s+(?P<word>squared|cubed)\s*$", re.IGNORECASE
)
_POWER_OF_QUESTION = re.compile(
    rf"^\s*(?P<base>{_POWER_BASE})\s+to\s+the\s+power\s+of\s+(?P<exponent>[+-]?(?:[0-9]+(?:\.[0-9]+)?(?:\s*/\s*[+-]?[0-9]+)?))\s*$",
    re.IGNORECASE,
)
_POWER_ORDINAL_QUESTION = re.compile(
    rf"^\s*(?P<base>{_POWER_BASE})\s+to\s+the\s+(?P<exponent>[+-]?(?:[0-9]+(?:\.[0-9]+)?(?:\s*/\s*[+-]?[0-9]+)?))(?:st|nd|rd|th)\s+power\s*$",
    re.IGNORECASE,
)
_POWER_CARET_QUESTION = re.compile(
    rf"^\s*(?P<base>{_POWER_BASE})\s*\^\s*(?P<exponent>[+-]?(?:[0-9]+(?:\s*/\s*[+-]?[0-9]+)?))\s*$",
    re.IGNORECASE,
)
_POWER_TERM = r"[0-9]+(?:\.[0-9]+)?\s+(?:squared|cubed)"
_POWER_SUM_QUESTION = re.compile(
    rf"^\s*(?P<lead>(?:{_VALUE_LEADIN})\s+)?(?P<a>{_POWER_TERM})\s+(?P<op>plus|minus|times|divided\s+by)\s+(?P<b>{_POWER_TERM})\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_FRACTION_TO_DECIMAL_QUESTION = re.compile(
    r"^\s*(?:(?:convert|change|write|express|turn)\s+|(?:what\s+is|what['’]?s)\s+)?(?:the\s+fraction\s+)?"
    r"(?P<num>[0-9]+)\s*/\s*(?P<den>[0-9]+)\s+(?:to|as|into|in)\s+(?:a\s+)?decimal(?:\s+(?:form|number))?\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_MIXED_NUMBER_QUESTION = re.compile(
    rf"^\s*(?:(?:{_VALUE_LEADIN})\s+)?[0-9.()+*/^\s-]*(?:(?:plus|minus|times|divided\s+by)[0-9.()+*/^\s-]*)*[?!.]?\s*$",
    re.IGNORECASE,
)
_MIXED_NUMBER = re.compile(r"(?<![0-9/.])(?P<whole>[0-9]+)\s+(?P<num>[0-9]+)\s*/\s*(?P<den>[0-9]+)(?![0-9/.])")
_SQUARE_EQUALS_QUESTION = re.compile(
    r"^\s*(?:solve\s+)?x\s*\^\s*2\s*=\s*(?P<expected>[+-]?\s*[0-9]+)\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_SPACED_MULTIPLICATION_EQUALITY = re.compile(
    r"^\s*(?P<a>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))\s+[x×*]\s+(?P<b>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))\s*(?:=|equals|is\s+equal\s+to)\s*(?P<expected>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))\s*[?!.]?\s*$",
    re.IGNORECASE,
)
_NUMERIC_TOKEN = re.compile(r"(?<![A-Za-z0-9.])(?P<token>[+-]?[0-9](?:[0-9,]*[0-9])?)(?![A-Za-z0-9.])")
_NUMBER_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
}
_SESSIONS: dict[object, dict[str, Any]] = {}
_STORE_ENV = "MATHCASE_PIPELINE_STORE"
_TENANT_CONTEXT: ContextVar[str] = ContextVar("mathcase_pipeline_tenant", default="")


def set_tenant_context(tenant: str) -> Token[str]:
    """Bind an authenticated HTTP tenant for the current request context."""
    return _TENANT_CONTEXT.set(tenant)


def reset_tenant_context(token: Token[str]) -> None:
    """Restore the previous request tenant after a transport call."""
    _TENANT_CONTEXT.reset(token)


def _session_key(pipeline_id: str) -> object:
    tenant = _TENANT_CONTEXT.get()
    return (tenant, pipeline_id) if tenant else pipeline_id


def _configured_store() -> FilePipelineStore | None:
    """Return the opt-in local store, preserving the stateless default."""
    root = os.environ.get(_STORE_ENV, "").strip()
    if not root:
        return None
    tenant = _TENANT_CONTEXT.get()
    if tenant:
        tenant_root = Path(root) / "tenants" / hashlib.sha256(tenant.encode("utf-8")).hexdigest()
        root = str(tenant_root)
    try:
        return FilePipelineStore(root)
    except PipelineStoreError as exc:
        raise _refusal("PIPELINE_STORE_INVALID", str(exc)) from exc


def _persist(state: dict[str, Any]) -> None:
    store = _configured_store()
    if store is None:
        return
    try:
        store.put(state["pipeline_id"], _checkpoint(state))
    except PipelineStoreError as exc:
        raise _refusal("PIPELINE_STORE_WRITE", str(exc)) from exc


def _load_persisted(pipeline_id: str) -> dict[str, Any] | None:
    store = _configured_store()
    if store is None:
        return None
    try:
        packet = store.get(pipeline_id)
    except PipelineStoreError as exc:
        raise _refusal("PIPELINE_STORE_READ", str(exc)) from exc
    if packet is None:
        return None
    try:
        return _restore(packet)
    except projection.ConnectRefusal:
        raise
    except Exception as exc:  # pragma: no cover - defensive store boundary
        raise _refusal("PIPELINE_STORE_CORRUPT", "Stored pipeline checkpoint could not be restored.") from exc


def _decorate(claim: str, formalization: dict[str, Any]) -> dict[str, Any]:
    """Attach a small, model-neutral teaching and routing plan."""
    lowered = claim.casefold()
    named_open_problem = _named_open_problem(claim)
    collatz_range = _collatz_range_bounds(claim)
    if named_open_problem:
        category, subcategory = "open problem", named_open_problem
    elif _LARGEST_PRIME_QUESTION.fullmatch(claim) or _INFINITELY_MANY_PRIMES_QUESTION.fullmatch(claim):
        category, subcategory = "number theory", "settled theorem"
    elif formalization.get("native_case_id") == "two-traveler-motion" or formalization.get("motion_review"):
        category, subcategory = "motion", "rate, distance and time"
    elif formalization.get("kind") == "arithmetic":
        category, subcategory = "arithmetic", "closed exact arithmetic"
    elif formalization.get("kind") == "concrete":
        category, subcategory = "everyday exact mathematics", formalization.get("domain", "typed finite operation")
    elif collatz_range:
        category, subcategory = "number theory", "Collatz finite range"
    elif "collatz" in lowered and re.search(r"\b\d+\b", lowered):
        category, subcategory = "number theory", "Collatz instance"
    elif re.search(r"\b(?:integral|module) lattices?\b|\blattice[- ]based\b", lowered):
        category, subcategory = "lattice mathematics", "lattice family, parameters, and hypotheses"
    elif "riemann zeta" in lowered or "riemann hypothesis" in lowered:
        category, subcategory = "number theory", "analytic functions and their zeros"
    elif any(word in lowered for word in ("prime", "divides", "divisor", "integer", "number")):
        category, subcategory = "number theory", "definitions and divisibility"
    elif any(word in lowered for word in ("triangle", "angle", "circle", "distance", "geometry")):
        category, subcategory = "geometry", "diagram, quantities, and invariants"
    elif any(word in lowered for word in ("probability", "chance", "random", "expected")):
        category, subcategory = "probability", "sample space and event"
    elif any(word in lowered for word in ("graph", "vertex", "edge", "coloring", "path")):
        category, subcategory = "discrete mathematics", "objects, constraints, and finite search"
    elif any(word in lowered for word in ("derivative", "integral", "limit", "continuous")):
        category, subcategory = "calculus", "domain, hypotheses, and quantified conclusion"
    else:
        category, subcategory = "unmatched question", "mathematical kind and exact target still needed"
    exact_stage = (
        "Recheck the attached receipt before sharing it"
        if formalization.get("kind") == "concrete"
        else "Attach a recorded Lean receipt before calling the target proved"
        if formalization.get("formal_target")
        else "Choose an exact proposition before selecting a checker"
    )
    if formalization.get("kind") == "arithmetic":
        interpretation = "A closed equality over natural-number arithmetic."
        domain = "Nat"
        assumptions = ["The numerals and operations use the small exact arithmetic grammar.", "No units or variables were supplied."]
        clarification_required = False
    elif formalization.get("kind") == "concrete":
        interpretation = formalization.get("proposed_meaning", "An exact typed everyday-mathematics operation.")
        domain = formalization.get("domain", "typed finite operation")
        assumptions = list(formalization.get("assumptions", []))
        clarification_required = False
    else:
        interpretation = "No unique exact proposition has been selected from the wording."
        domain = "unspecified"
        assumptions = []
        clarification_required = True
    breakdown = [
        "Read the question and preserve the user's own words",
        f"Classify it as {category} ({subcategory})",
        "State the domain and assumptions needed for a safe check",
        "Propose an exact target only when the wording supports it",
        exact_stage,
        "Record the result or the next clarification",
    ]
    if isinstance(formalization.get("native_breakdown"), list) and formalization["native_breakdown"]:
        breakdown = list(formalization["native_breakdown"])
    elif formalization.get("native_receipt"):
        receipt = formalization["native_receipt"]
        case_id = formalization.get("native_case_id", "the typed checker")
        operation = formalization.get("native_inputs", {}).get("operation") if isinstance(formalization.get("native_inputs"), dict) else None
        breakdown = [
            "Read the question and preserved the original wording",
            f"Parsed the typed inputs for {operation or case_id}",
            "Ran the exact bounded checker",
            f"Attached receipt {receipt.get('receipt_sha256', '')}",
        ]
    elif formalization.get("kind") == "review" and isinstance(formalization.get("breakdown"), list) and formalization["breakdown"]:
        # A review that names its own steps (a settled question routed to a
        # package) keeps them instead of the generic "needs clarification".
        breakdown = list(formalization["breakdown"])
    elif formalization.get("kind") == "review":
        breakdown = ["Read the question", "No checker ran; the wording needs clarification."]
    collatz_ambiguous = _collatz_ambiguous_wording(claim)
    collatz_instance = _is_concrete_collatz_instance(claim)
    if collatz_ambiguous:
        formalization = {
            **formalization,
            "plain_answer": (
                "I could not identify a single Collatz claim to check from that wording. "
                "Please name one starting value or ask about every number in an explicit finite range."
            ),
            "questions": [
                "Which single starting value should I use?",
                "Or should I check every number from 1 to 1000 as bounded evidence?",
            ],
            "case_suggestions": [],
            "case_suggestion_status": "NOT_REQUESTED",
            "case_suggestion_explanation": "The wording describes a relationship or recurrence, not one supported Collatz target.",
        }
        return formalization
    elif collatz_instance and formalization.get("kind") == "review":
        unsafe = _collatz_unsafe_number_expression(claim)
        if unsafe:
            plain_answer = (
                "I could not safely read that starting value. It is one concrete Collatz input, "
                "not the conjecture; please use a smaller whole number or a saved bounded record."
            )
            questions = [
                "Would you like to name a smaller whole-number starting value?",
                "Or should I open a saved bounded Collatz evidence record?",
            ]
            explanation = "The concrete starting value is too large for this exact front door to read safely."
        else:
            plain_answer = (
                "This is a concrete Collatz instance. The plain front door does not run this instance as a checked receipt yet; "
                "the saved Collatz records are bounded evidence, not a proof."
            )
            # Do not offer an unbound action.  The catalog row below is
            # explain-only for this arbitrary starting value; callers can
            # inspect it, but no live checker accepts this sentence.
            questions = []
            explanation = (
                "I found a saved Collatz record, but I did not run it because this concrete instance is not a live plain-language checker."
            )
        from mathcase.connect import catalog
        catalog_rows = catalog.find_case("What happens to 7 under the Collatz map?")["data"].get("registry_matches", [])
        catalog_row = next(
            (row for row in catalog_rows if row.get("case_id") == "collatz-23-14-monotone-envelope-v1"),
            None,
        )
        availability = catalog_row.get("availability", "explain-only") if catalog_row else "explain-only"
        formalization = {
            **formalization,
            "plain_answer": plain_answer,
            "questions": questions,
            "case_suggestions": [{
                "case_id": "collatz-23-14-monotone-envelope-v1",
                "title": "saved Collatz finite-evidence record",
                "availability": availability,
                "tool": "mathcase_get_evidence",
                "reason": "The saved record is bounded evidence for listed Collatz families; it does not check this specific plain sentence.",
            }],
            "case_suggestion_status": "MATCHED",
            "case_suggestion_explanation": explanation,
        }
    if _collatz_marker_present(lowered) and _collatz_range_mentioned(claim) and not collatz_range and formalization.get("kind") == "review":
        formalization = {
            **formalization,
            "plain_answer": (
                "I could not safely read that finite Collatz bound. Give a positive whole-number bound, "
                "such as 1 to 1000, and I can route it to the bounded evidence path."
            ),
            "questions": [
                "What positive whole-number upper bound should I use?",
                "Would you like to name one specific starting value instead?",
            ],
            "case_suggestions": [],
            "case_suggestion_status": "NOT_REQUESTED",
            "case_suggestion_explanation": "The bound was too large, chained, or used notation this finite route cannot read safely.",
        }
        return formalization
    if collatz_range and formalization.get("kind") == "review":
        low, high, low_text, high_text = _collatz_range_details(claim) or (*collatz_range, str(collatz_range[0]), str(collatz_range[1]))
        if high < 1:
            formalization = {
                **formalization,
                "plain_answer": "There are no positive Collatz starting values below 1; the range is empty.",
                "questions": ["Would you like to name a positive starting value to check?"],
                "case_suggestions": [],
                "case_suggestion_status": "NOT_REQUESTED",
                "case_suggestion_explanation": "A finite Collatz range needs at least one positive starting value.",
            }
            return formalization
        if low < 1:
            formalization = {
                **formalization,
                "plain_answer": (
                    f"Collatz starts are positive whole numbers; should I check the positive part, 1 to {high_text}?"
                ),
                "questions": [
                    f"Should I use the positive range 1 to {high_text}?",
                    "Or should I name one specific positive starting value?",
                ],
                "case_suggestions": [],
                "case_suggestion_status": "NOT_REQUESTED",
                "case_suggestion_explanation": "The requested range includes non-positive starting values.",
            }
            return formalization
        if low > high:
            formalization = {
                **formalization,
                "plain_answer": (
                    f"That finite Collatz range is empty because its lower bound {low_text} is greater than its upper bound {high_text}."
                ),
                "questions": [
                    "Would you like to reverse those bounds?",
                    "Or should I name one specific starting value instead?",
                ],
                "case_suggestions": [],
                "case_suggestion_status": "NOT_REQUESTED",
                "case_suggestion_explanation": "The requested finite range has no values in it.",
            }
            return formalization
        formalization = {
            **formalization,
            "plain_answer": (
                f"This is a finite Collatz range ({low_text} to {high_text}), not the conjecture; "
                "the plain front door does not run it as a checked receipt yet."
            ),
            "questions": [
                "Would you like to open Explore and save bounded Collatz evidence for this range?",
                "Or should I check one specific starting value?",
            ],
            "case_suggestions": [],
            "case_suggestion_status": "NOT_REQUESTED",
            "case_suggestion_explanation": "No live plain-language checker is registered for an arbitrary Collatz range.",
        }
    structured_kind_hint = None
    recognized_label = None
    fraction_division_decline = formalization.get("kind") == "review" and _is_fraction_division_decline(claim)
    if formalization.get("kind") == "review" and not named_open_problem and not _LARGEST_PRIME_QUESTION.fullmatch(claim):
        if re.search(r"\b(?:gcd|greatest common divisor)\b", lowered):
            structured_kind_hint = "gcd"
        elif re.search(r"\b(?:lcm|least common multiple)\b", lowered):
            structured_kind_hint = "lcm"
        elif re.search(r"\b(?:modular inverse|inverse modulo)\b", lowered):
            structured_kind_hint = "modular_inverse"
        elif re.search(r"\b(?:congruence|congruent|modulo|mod)\b", lowered):
            structured_kind_hint = "modular"
        elif re.search(r"\b(?:divides|divisibility)\b", lowered):
            structured_kind_hint = "divisibility"
        elif re.search(r"\b(?:prime|primality)\b", lowered):
            structured_kind_hint = "primality"
        elif re.search(r"\b(?:factor|factorise|factorize)\b", lowered):
            structured_kind_hint = "factorization"
        elif re.search(r"\b(?:log|logarithm|logarithms)\b", lowered):
            structured_kind_hint = "log"
        elif re.search(r"\b(?:base|binary|hexadecimal|hex)\b", lowered):
            structured_kind_hint = "base_conversion"
        elif re.search(r"\b(?:factorial)\b", lowered):
            structured_kind_hint = "factorial"
        elif re.search(r"\b(?:choose|combination|permutation|arrangements)\b", lowered):
            structured_kind_hint = "choose"
        elif re.search(r"\b(?:sequence|arithmetic progression|geometric progression)\b", lowered) and not collatz_instance:
            structured_kind_hint = "sequence_sum"
        elif re.search(r"\b(?:derivative|differentiate|d/dx)\b", lowered):
            structured_kind_hint = "derivative"
        elif re.search(r"\b(?:antiderivative|indefinite integral|integrate)\b", lowered):
            structured_kind_hint = "antiderivative"
        elif re.search(r"\b(?:definite integral|integral from)\b", lowered):
            structured_kind_hint = "definite_integral"
        elif re.search(r"\b(?:limit|tends to|approaches)\b", lowered):
            structured_kind_hint = "limit"
        elif re.search(r"\b(?:tangent line|tangent)\b", lowered):
            structured_kind_hint = "tangent_line"
        elif re.search(r"\b(?:matrix|matrices|determinant|eigenvalue|eigenvector|rank|inverse matrix)\b", lowered):
            structured_kind_hint = "matrix_sum"
        elif re.search(r"\b(?:mean|average|median|mode|range|variance|standard deviation|probability|binomial|iqr|quartiles?|outliers?|z-score|five-number summary)\b", lowered):
            structured_kind_hint = "mean"
        elif re.search(r"\b(?:system|equations|simultaneous)\b", lowered) and re.search(r"\bx\d*\s*=|\by\d*\s*=|\bz\d*\s*=|\bmatrix\b", lowered):
            structured_kind_hint = "linear_systems"
        elif re.search(r"\b(?:circle|rectangle|triangle|cube|hypotenuse|distance|slope|midpoint|line through|convert|conversion|kilometers?|miles?|meters?|feet|inches)\b", lowered) and re.search(r"\d", lowered):
            structured_kind_hint = "circle_area" if "circle" in lowered else "unit_conversion" if "convert" in lowered else "pythagoras"
        elif re.search(r"\b(?:ratio|proportion|unit rate|percent change|percentage change|simple interest)\b", lowered):
            structured_kind_hint = "ratio_simplify"
        elif fraction_division_decline:
            # The wording was read as a fraction division and declined only
            # because its grouping is ambiguous; it is not an unmatched question.
            recognized_label = "exact rational arithmetic"
        elif re.search(
            r"(?:\d*\.\d+\s*(?:\.\.\.|…)|(?:(?:repeating|recurring)(?:\s+\w+){0,3}\s+decimal)|(?:decimal(?:\s+\w+){0,3}\s+(?:repeating|recurring)))",
            lowered,
        ):
            # This is a recognised plain-language family, but there is no
            # structured-math kind for the notation yet.  Keep the label so
            # the caller gets a useful next step without promising a door
            # that check_math cannot open.
            recognized_label = "exact rational arithmetic"
        elif re.search(r"\b(?:kit|kits)\b", lowered) and re.search(r"\b(?:pack|packs)\b", lowered):
            recognized_label = "pack and kit order"
        elif re.search(r"\b(?:sin|cos|tan|sec|csc|cot)\s*\(", lowered):
            structured_kind_hint = next(
                (name for name in ("sin", "cos", "tan") if re.search(rf"\b{name}\s*\(", lowered)),
                None,
            )
        elif re.search(r"\b(?:power|powers|exponent|exponents|raised to|squared|cubed|square of|cube of)\b", lowered):
            structured_kind_hint = "power"
        elif re.search(r"\b(?:log|logarithm|logarithms)\b", lowered):
            structured_kind_hint = "log"
        elif re.search(r"\b(?:square root|cube root|root)\b", lowered) and not re.search(r"\bx\s*\^|quadratic", lowered):
            structured_kind_hint = "root"
        elif re.search(r"\b(?:solve|root|roots)\b", lowered) and re.search(r"\bx\s*\^|quadratic", lowered):
            structured_kind_hint = "roots"
        elif re.search(r"\b(?:system|simultaneous)\b", lowered) or lowered.count("=") > 1:
            structured_kind_hint = "linear_system"
        elif re.search(r"(?:<=|>=|<|>)", lowered) and re.search(r"(?:\bx\b|[0-9)]x)", lowered):
            structured_kind_hint = "inequality"
        elif re.search(r"\b(?:simplify|reduce|canonical)\b", lowered):
            structured_kind_hint = "simplify"
        elif re.search(r"\b[a-z]\b|[a-z]\s*\^|[a-z]\s*[+*/-]", lowered) and re.search(r"=|equals?", lowered):
            structured_kind_hint = "identity"
        # A generic question is not evidence that a mathematical kind was
        # recognized.  Leave the hint empty so the board can distinguish an
        # unmatched sentence from a known kind that needs more input.
    questions = list(formalization.get("questions", []))
    if structured_kind_hint or recognized_label:
        structured_labels = {
            "gcd": "greatest-common-divisor",
            "lcm": "least-common-multiple",
            "modular_inverse": "modular inverse",
            "modular": "modular arithmetic",
            "divisibility": "divisibility",
            "primality": "prime-number check",
            "factorization": "factorization",
            "base_conversion": "base conversion",
            "factorial": "factorial",
            "choose": "counting choices",
            "sequence_sum": "sequence sum",
            "derivative": "polynomial derivative",
            "antiderivative": "polynomial antiderivative",
            "definite_integral": "definite polynomial integral",
            "limit": "polynomial limit",
            "tangent_line": "polynomial tangent line",
            "matrix_sum": "rational matrix calculation",
            "mean": "summary statistics",
            "linear_systems": "linear equations",
            "circle_area": "geometry calculation",
            "unit_conversion": "unit conversion",
            "pythagoras": "right-triangle calculation",
            "ratio_simplify": "ratio or rate",
            "rational_arithmetic": "exact rational arithmetic",
            "kit_order": "pack and kit order",
            "trigonometry": "trigonometry",
            "sin": "trigonometry",
            "cos": "trigonometry",
            "tan": "trigonometry",
            "power": "powers",
            "log": "logarithms",
            "root": "whole-number square roots",
            "roots": "polynomial roots",
            "linear_system": "linear equations",
            "inequality": "inequality",
            "simplify": "symbolic simplification",
            "identity": "symbolic identity",
            "evaluate": "exact expression evaluation",
        }
        label = recognized_label or structured_labels.get(structured_kind_hint, "the requested mathematical kind")
        if structured_kind_hint and str(formalization.get("teaching", "")).startswith("I could not identify the mathematical kind"):
            # The kind is already known, so ask only for the piece that is missing: the exact numbers.
            example = {
                "primality": "for example 'Is 97 prime?' or 'Is 2^127 - 1 prime?'",
                "derivative": "for example 'What is the derivative of x^3?'",
                "gcd": "for example 'What is the greatest common factor of 36 and 48?'",
                "lcm": "for example 'What is the least common multiple of 4 and 6?'",
                "factorial": "for example 'What is 5 factorial?'",
                "mean": "for example 'What is the median of 3, 8, 1, 9, 4?' or 'Is 4 the median of 3, 8, 1, 9, 4?'",
            }.get(structured_kind_hint)
            reason = (
                "could not match this wording to a statistic and a list of numbers I can read exactly"
                if structured_kind_hint == "mean" else "could not read its exact numbers from this wording"
            )
            generic = ("Which kind is this", "What inputs, domain, or assumptions", "What exact result should I check")
            questions = [item for item in questions if not str(item).startswith(generic)]
            questions.insert(
                0,
                f"I recognised a {label} question, but I {reason}. "
                f"Please write it with the numbers spelled out{', ' + example if example else ''}.",
            )
            formalization = {
                **formalization,
                "teaching": f"I recognised a {label} question, but I {reason}, so I did not run a checker.",
            }
        open_statement = bool(
            re.search(r"\b(?:prove|proof|theorem|conjecture|every|always|goldbach)\b|\bfor all\b", lowered)
            or "largest prime" in lowered
        )
        if not open_statement and structured_kind_hint != "power":
            if structured_kind_hint:
                questions.append(
                    f"Use a structured form for {label}, with a problem and an answer; I do not interpret the plain sentence automatically."
                )
            elif label == "pack and kit order":
                questions.append(
                    "Use the kit-order checker with target kits, on-hand kits, kits per pack, unusable kits per pack, and a fixed-per-pack loss assumption."
                )
            elif label == "exact rational arithmetic" and not fraction_division_decline:
                questions.append(
                    "Use an exact rational expression without recurring-decimal notation, or clarify the intended fraction."
                )
        if category == "unmatched question":
            category, subcategory = label, label
    return {
        **formalization,
        "proposed_meaning": interpretation,
        "assumptions": assumptions,
        "domain": domain,
        "exact_target": formalization.get("exact_target", formalization.get("formal_target", "")),
        "clarification_required": clarification_required,
        "case_suggestion_status": "NOT_REQUESTED",
        "case_suggestion_explanation": (
            "Clarify the meaning, domain and assumptions before MathCase searches its bounded catalog."
        ),
        "problem_category": category,
        "problem_subcategory": subcategory,
        "breakdown": breakdown,
        "structured_kind_hint": structured_kind_hint,
        "questions": questions,
        "ai_guidance": deepcopy(AI_GUIDANCE),
    }


AI_GUIDANCE = {
    "role": "MathCase helper",
    "must_preserve": ["the original claim", "all assumptions", "the category label", "the user's corrections"],
    "may_do": ["ask clarifying questions", "suggest a candidate target", "explain a checker result", "propose a next experiment"],
    "must_not_do": ["silently invent variables", "claim a Lean proof before a receipt", "call an AI service through MathCase", "spend paid credits"],
}
_COST_POLICY_NOTE = (
    "This public pipeline is local and model-neutral. A connected AI may propose text, "
    "but MathCase does not call an AI service or spend credits here."
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _refusal(code: str, why: str) -> projection.ConnectRefusal:
    return projection.ConnectRefusal(code, why)


def _normalize_role(role: str | None) -> str:
    """Validate the producer label while keeping old calls as user events."""
    normalized = (role or "user").strip().casefold()
    if not normalized:
        normalized = "user"
    if normalized not in ROLE_IDS:
        raise _refusal(
            "PIPELINE_ROLE_INVALID",
            f"Choose one role: {', '.join(ROLE_IDS)}.",
        )
    return normalized


def _role_contract_projection() -> dict[str, dict[str, Any]]:
    """Return safe prompts for a connected AI; no keys, tools or receipts."""
    return {role: deepcopy(contract) for role, contract in AI_ROLE_CONTRACTS.items()}


_SHARING_NOTE = (
    "The board restores the claim and formalization. Save data.checkpoint to resume this history "
    "after a restart; it contains your claim, revisions and notes."
)


def session_contract() -> dict[str, Any]:
    """Return the fixed session text that pipeline replies no longer repeat.

    Every pipeline reply used to carry the four role prompts and the sharing
    note, about 1.4 KB twice over on the wire. They are the same on every call,
    so they are read once here, through mathcase_get_coverage section=session.
    """
    return projection.envelope(
        {
            "ai_roles": _role_contract_projection(),
            "ai_guidance": deepcopy(AI_GUIDANCE),
            "sharing": _SHARING_NOTE,
            "cost_policy_note": _COST_POLICY_NOTE,
        },
        sources=[SOURCE_URL],
    )


def _classify_checker_verdict(verdict: Any) -> str:
    if not isinstance(verdict, str):
        return "not_run"
    normalized = verdict.upper()
    if normalized in {"NOT_RUN", "NOT_CHECKED", "UNKNOWN", "TOOLCHAIN_UNAVAILABLE"}:
        return "not_run"
    if normalized.endswith(("_VERIFIED", "_PASS", "_TRUE")) or normalized in {
        "DETERMINISTIC_CHECKED_TRUE", "NATIVE_CHECKED_TRUE", "CONCRETE_COMPUTED",
    }:
        return "accepted"
    if normalized.endswith(("_FALSE", "_REJECTED", "_FAIL")) or normalized in {
        "DETERMINISTIC_CHECKED_FALSE", "NATIVE_CHECKED_FALSE",
    }:
        return "rejected"
    return "unknown"


def _role_event_summary(state: dict[str, Any]) -> dict[str, dict[str, int]]:
    """Count event producers and checker outcomes without altering receipts."""
    summary = {
        role: {"events": 0, "checker_attempts": 0, "accepted": 0, "rejected": 0, "not_run": 0, "unknown": 0}
        for role in ROLE_IDS
    }
    for event in state.get("events", []):
        role = event.get("role", "user")
        if role not in summary:
            role = "user"
        row = summary[role]
        row["events"] += 1
        if event.get("type") != "run_check":
            continue
        row["checker_attempts"] += 1
        outcome = _classify_checker_verdict(event.get("checker_verdict"))
        row[outcome] += 1
    # A role that produced no event has nothing to report; the all-zero rows
    # were about a third of this field on every reply.
    return {role: row for role, row in summary.items() if row["events"]}


def _native_check(case_id: str, inputs: dict[str, Any]) -> dict[str, Any]:
    """Run one of the allowlisted native checkers used by the pipeline."""
    if case_id == concrete_math.CASE_ID:
        return concrete_math.check(inputs)
    if case_id == algebra.CASE_ID:
        return algebra.check_algebra(
            inputs["kind"], inputs["problem"], inputs["answer"]
        )
    if case_id == probability.CASE_ID:
        return probability.check(inputs)
    if case_id == "rational-arithmetic":
        return decimal_arithmetic_v2.check_arithmetic(inputs["claim"])
    if case_id == integer_factors.CASE_ID:
        return integer_factors.check(inputs)
    if case_id == quadratic_roots.CASE_ID:
        return quadratic_roots.check(inputs)
    if case_id == integer_parity.CASE_ID:
        return integer_parity.check(inputs)
    if case_id == calculus.CASE_ID:
        return calculus.check(inputs)
    if case_id == statistics_probability.CASE_ID:
        return statistics_probability.check_statistics(inputs["kind"], inputs["problem"], inputs["answer"])
    if case_id == calculus_structured.CASE_ID:
        return calculus_structured.check_calculus(inputs["kind"], inputs["problem"], inputs["answer"])
    if case_id == exponents_roots.CASE_ID:
        return exponents_roots.check_exponents(
            inputs["kind"], inputs["problem"], inputs["answer"]
        )
    if case_id == kit_order.CASE_ID:
        return kit_order.check(inputs)
    if case_id == "linear-integer-implication":
        from mathcase.connect import linear_smt
        return linear_smt.check(inputs)
    raise _refusal("PIPELINE_NATIVE_CASE_UNSUPPORTED", f"No native statement control is allowlisted for {case_id}.")


def _changed_expected(value: Any) -> Any | None:
    """Return a type-preserving false expected value for a concrete result."""
    if type(value) is bool:
        return not value
    if type(value) is int:
        return value + 1
    if isinstance(value, dict):
        if "numerator" in value and "denominator" in value:
            changed = deepcopy(value)
            try:
                changed["numerator"] = str(int(changed["numerator"]) + 1)
            except (TypeError, ValueError):
                return None
            return changed
        if "coefficient" in value and isinstance(value["coefficient"], dict):
            changed = deepcopy(value)
            changed["coefficient"] = _changed_expected(changed["coefficient"])
            return changed if changed["coefficient"] is not None else None
    return None


def _control_summary(
    inputs: dict[str, Any],
    checked: dict[str, Any],
    label: str,
    *,
    control_verdict: str | None = None,
    comparison: dict[str, Any] | None = None,
) -> dict[str, Any]:
    data = checked["data"]
    receipt = data.get("receipt") if isinstance(data, dict) else None
    summary = {
        "label": label,
        "inputs": deepcopy(inputs),
        "verdict": data.get("verdict") if isinstance(data, dict) else None,
        "receipt_sha256": receipt.get("receipt_sha256") if isinstance(receipt, dict) else None,
    }
    if control_verdict is not None:
        summary["control_verdict"] = control_verdict
    if comparison is not None:
        summary["comparison"] = deepcopy(comparison)
    return summary


def _factor_control_inputs(inputs: dict[str, Any], expected_factors: Any) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Find a nearby factor input whose exact factor list is different."""
    try:
        original = int(inputs["n"])
    except (KeyError, TypeError, ValueError):
        return None
    for delta in (1, -1, 2, -2, 3, -3):
        candidate = original + delta
        if candidate < 2 or candidate > integer_factors.MAX_N:
            continue
        changed_inputs = {"n": str(candidate)}
        try:
            changed_checked = _native_check(integer_factors.CASE_ID, changed_inputs)
        except projection.ConnectRefusal:
            continue
        changed_receipt = changed_checked["data"].get("receipt", {})
        actual_factors = changed_receipt.get("factors")
        if actual_factors != expected_factors:
            return changed_inputs, changed_checked
    return None


def _roots_control_inputs(inputs: dict[str, Any], expected_roots: Any) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Find a nearby accepted equation with a different rational-root list."""
    coefficients = inputs.get("coefficients") if isinstance(inputs, dict) else None
    if not isinstance(coefficients, list) or len(coefficients) != 3:
        return None
    original = [int(value) for value in coefficients]
    # Keep the degree fixed and search a tiny deterministic neighborhood. A
    # refusal (irrational/complex roots) is not a changed-result control.
    for radius in range(1, 7):
        for delta_b in range(-radius, radius + 1):
            for delta_c in range(-radius, radius + 1):
                if max(abs(delta_b), abs(delta_c)) != radius:
                    continue
                candidate = [original[0], original[1] + delta_b, original[2] + delta_c]
                changed_inputs = {"coefficients": candidate}
                try:
                    changed_checked = _native_check(quadratic_roots.CASE_ID, changed_inputs)
                except projection.ConnectRefusal:
                    continue
                changed_receipt = changed_checked["data"].get("receipt", {})
                actual_roots = changed_receipt.get("roots")
                if actual_roots != expected_roots:
                    return changed_inputs, changed_checked
    return None


def _statement_check_record(
    *,
    claim: str,
    target: str,
    domain: str,
    assumptions: list[str],
    case_id: str,
    positive: dict[str, Any] | None = None,
    changed: dict[str, Any] | None = None,
    reason: str = "",
) -> dict[str, Any]:
    """Build a separate machine meaning record; never call it a proof."""
    record: dict[str, Any] = {
        "schema": STATEMENT_CHECK_SCHEMA,
        "status": "MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING" if positive and changed else "MEANING_REVIEW_REQUIRED",
        "control_status": "PASS_TRUE_AND_FALSE" if positive and changed else "NOT_AVAILABLE",
        "original_words": claim,
        "formal_statement": target,
        "domain": domain,
        "assumptions": list(assumptions),
        "checker": case_id,
        "review": {
            "machine": "MathCase conservative typed parser plus the allowlisted exact checker",
            "human": "PENDING",
            "note": "This record checks typed examples; it is not a proof of semantic equivalence between English and the formal statement.",
        },
    }
    if positive and changed:
        record["controls"] = {"positive": positive, "changed": changed}
    else:
        record["reason"] = reason or "The selected route has no expected-value false-control in the current bounded connector."
    record["record_sha256"] = _sha(record)
    return record


def _statement_check_for_native(
    *,
    claim: str,
    case_id: str,
    inputs: dict[str, Any],
    receipt: dict[str, Any],
    target: str,
    domain: str,
    assumptions: list[str],
    result: Any,
) -> dict[str, Any]:
    """Make positive/changed controls only where the checker has a false value."""
    positive: dict[str, Any] | None = None
    changed: dict[str, Any] | None = None
    if case_id == concrete_math.CASE_ID:
        altered = _changed_expected(result)
        if altered is not None:
            positive_inputs = deepcopy(inputs)
            positive_inputs["expected"] = deepcopy(result)
            changed_inputs = deepcopy(inputs)
            changed_inputs["expected"] = altered
            positive = _control_summary(positive_inputs, _native_check(case_id, positive_inputs), "typed result is true")
            changed = _control_summary(changed_inputs, _native_check(case_id, changed_inputs), "changed expected result is false")
    elif case_id == probability.CASE_ID:
        exact = receipt.get("exact_probability")
        if isinstance(exact, dict) and {"numerator", "denominator"} <= set(exact):
            positive_inputs = deepcopy(inputs)
            positive_inputs["expected_numerator"] = exact["numerator"]
            positive_inputs["expected_denominator"] = exact["denominator"]
            changed_inputs = deepcopy(positive_inputs)
            changed_inputs["expected_denominator"] = str(int(exact["denominator"]) + 1)
            positive = _control_summary(positive_inputs, _native_check(case_id, positive_inputs), "exact probability is true")
            changed = _control_summary(changed_inputs, _native_check(case_id, changed_inputs), "changed denominator is false")
    elif case_id == "rational-arithmetic":
        try:
            left = Fraction(receipt["left"])
        except (KeyError, TypeError, ValueError):
            left = None
        if left is not None:
            positive_inputs = {"claim": f"{left} = {left}"}
            changed_inputs = {"claim": f"{left} = {left + 1}"}
            positive = _control_summary(positive_inputs, _native_check(case_id, positive_inputs), "typed equality is true")
            changed = _control_summary(changed_inputs, _native_check(case_id, changed_inputs), "changed right side is false")
    elif case_id == integer_parity.CASE_ID:
        positive_inputs = deepcopy(inputs)
        positive_inputs["conclusion_parity"] = "even"
        changed_inputs = deepcopy(inputs)
        changed_inputs["conclusion_parity"] = "odd"
        positive = _control_summary(
            positive_inputs, _native_check(case_id, positive_inputs),
            "the even conclusion matches the symbolic identity",
        )
        changed = _control_summary(
            changed_inputs, _native_check(case_id, changed_inputs),
            "the changed odd conclusion is rejected",
        )
    elif case_id == integer_factors.CASE_ID:
        expected_factors = receipt.get("factors")
        changed_control = _factor_control_inputs(inputs, expected_factors)
        if isinstance(expected_factors, list) and changed_control is not None:
            positive = _control_summary(
                deepcopy(inputs), _native_check(case_id, deepcopy(inputs)),
                "typed factorization matches the checked input",
                control_verdict="TYPED_RESULT_TRUE",
                comparison={"field": "factors", "relation": "equal", "expected": expected_factors},
            )
            changed_inputs, changed_checked = changed_control
            actual_factors = changed_checked["data"]["receipt"].get("factors")
            changed = _control_summary(
                changed_inputs, changed_checked,
                "nearby changed integer has a different factorization",
                control_verdict="TYPED_RESULT_FALSE",
                comparison={
                    "field": "factors", "relation": "different",
                    "expected": expected_factors, "actual": actual_factors,
                },
            )
    elif case_id == quadratic_roots.CASE_ID:
        expected_roots = receipt.get("roots")
        changed_control = _roots_control_inputs(inputs, expected_roots)
        if isinstance(expected_roots, list) and changed_control is not None:
            positive = _control_summary(
                deepcopy(inputs), _native_check(case_id, deepcopy(inputs)),
                "typed roots match the checked equation",
                control_verdict="TYPED_RESULT_TRUE",
                comparison={"field": "roots", "relation": "equal", "expected": expected_roots},
            )
            changed_inputs, changed_checked = changed_control
            actual_roots = changed_checked["data"]["receipt"].get("roots")
            changed = _control_summary(
                changed_inputs, changed_checked,
                "nearby changed equation has different rational roots",
                control_verdict="TYPED_RESULT_FALSE",
                comparison={
                    "field": "roots", "relation": "different",
                    "expected": expected_roots, "actual": actual_roots,
                },
            )
    elif case_id == calculus.CASE_ID:
        if "computed_coefficients" in receipt and "x" not in inputs:
            positive_inputs = deepcopy(inputs)
            positive = _control_summary(
                positive_inputs, _native_check(case_id, positive_inputs),
                "typed symbolic derivative is true",
                control_verdict="TYPED_RESULT_TRUE",
                comparison={"field": "computed_coefficients", "relation": "equal", "expected": receipt.get("computed_coefficients")},
            )
            changed_inputs = deepcopy(inputs)
            changed_coefficients = list(changed_inputs["coefficients"])
            changed_coefficients[-1] += 1
            changed_inputs["coefficients"] = changed_coefficients
            changed_checked = _native_check(case_id, changed_inputs)
            changed = _control_summary(
                changed_inputs, changed_checked,
                "changed polynomial coefficient is rejected",
                control_verdict="TYPED_RESULT_FALSE",
                comparison={
                    "field": "computed_coefficients", "relation": "different",
                    "expected": receipt.get("computed_coefficients"),
                    "actual": changed_checked["data"]["receipt"].get("computed_coefficients"),
                },
            )
        else:
            positive_inputs = deepcopy(inputs)
            positive = _control_summary(
                positive_inputs, _native_check(case_id, positive_inputs),
                "typed derivative value is true",
                control_verdict="TYPED_RESULT_TRUE",
                comparison={"field": "computed_derivative", "relation": "equal", "expected": receipt.get("computed_derivative")},
            )
            changed_inputs = deepcopy(inputs)
            changed_x = dict(changed_inputs["x"])
            changed_x["numerator"] = int(changed_x["numerator"]) + 1
            changed_inputs["x"] = changed_x
            changed_checked = _native_check(case_id, changed_inputs)
            changed = _control_summary(
                changed_inputs, changed_checked,
                "changed evaluation point is not the saved derivative result",
                control_verdict="TYPED_RESULT_FALSE",
                comparison={
                    "field": "computed_derivative", "relation": "different",
                    "expected": receipt.get("computed_derivative"),
                    "actual": changed_checked["data"]["receipt"].get("computed_derivative"),
                },
            )
    reason = (
        "The checker produced no safe nearby changed-result control; meaning review remains pending."
        if case_id in {integer_factors.CASE_ID, quadratic_roots.CASE_ID}
        else "The checker did not expose the exact value needed for a safe changed-input control."
    )
    return _statement_check_record(
        claim=claim, target=target, domain=domain, assumptions=assumptions,
        case_id=case_id, positive=positive, changed=changed, reason=reason,
    )


def _statement_check_pending(
    *, claim: str, target: str, domain: str, assumptions: list[str], reason: str,
) -> dict[str, Any]:
    return _statement_check_record(
        claim=claim, target=target, domain=domain, assumptions=assumptions,
        case_id="not-selected", reason=reason,
    )


def _reuse_target(receipt: dict[str, Any]) -> str | None:
    """Return the target identity that a supported receipt actually binds."""
    claim = receipt.get("claim")
    if isinstance(claim, str) and claim.strip():
        return claim.strip()
    package_id = receipt.get("package_id")
    if isinstance(package_id, str) and package_id.strip():
        return package_id.strip()
    formal_target = receipt.get("formal_target")
    if isinstance(formal_target, str) and formal_target.strip():
        return formal_target.strip()
    return None


def _replay_reuse_receipt(receipt: object) -> tuple[dict[str, Any], str]:
    """Replay one supported native/registered receipt and expose its target.

    Reuse deliberately delegates to the same catalog replay boundary as the
    public CLI and MCP.  It never treats a digest or a caller-supplied status
    as mathematical evidence.
    """
    if not isinstance(receipt, dict):
        raise _refusal("PIPELINE_REUSE_RECEIPT_INVALID", "source_receipt must be a JSON object.")
    target = _reuse_target(receipt)
    if target is None:
        raise _refusal(
            "PIPELINE_REUSE_TARGET_UNSUPPORTED",
            "The supplied receipt has no supported claim, package, or formal-target binding.",
        )
    digest = receipt.get("receipt_sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise _refusal("PIPELINE_REUSE_RECEIPT_INVALID", "source_receipt must carry a lowercase receipt_sha256.")
    try:
        from mathcase.connect import catalog

        replayed = catalog.replay(receipt)
    except projection.ConnectRefusal as exc:
        raise _refusal(
            "PIPELINE_REUSE_RECEIPT_REJECTED",
            f"The supplied receipt could not be replayed: {exc}.",
        ) from exc
    except (KeyError, TypeError, ValueError) as exc:
        raise _refusal(
            "PIPELINE_REUSE_RECEIPT_REJECTED",
            "The supplied receipt is not a supported MathCase receipt.",
        ) from exc
    if not isinstance(replayed, dict):  # pragma: no cover - defensive adapter boundary
        raise _refusal("PIPELINE_REUSE_RECEIPT_REJECTED", "The receipt replay did not return a MathCase envelope.")
    replay_data = replayed.get("data") if isinstance(replayed.get("data"), dict) else {}
    replay_verdict = replay_data.get("verdict")
    if replay_verdict != "RECEIPT_VERIFIED":
        code = (
            "PIPELINE_REUSE_RECEIPT_SUPERSEDED"
            if replay_verdict in {"LEGACY_RECEIPT_SUPERSEDED", "LEGACY_RECEIPT_REVIEW_REQUIRED"}
            else "PIPELINE_REUSE_RECEIPT_REJECTED"
        )
        raise _refusal(
            code,
            "The supplied receipt is not current verified evidence; reopen it for the corrected arithmetic check before reuse.",
        )
    return replayed, target


def _source_pipeline_receipt(source_case: str) -> dict[str, Any]:
    """Load a same-process/source-store native receipt for reference checks."""
    try:
        source_state = _load(source_case, None)
    except projection.ConnectRefusal as exc:
        raise _refusal(
            "PIPELINE_REUSE_SOURCE_UNAVAILABLE",
            "The source pipeline is not available here; supply its full supported receipt for verified reuse.",
        ) from exc
    receipt = source_state.get("formalization", {}).get("native_receipt")
    if not isinstance(receipt, dict):
        raise _refusal(
            "PIPELINE_REUSE_SOURCE_UNSUPPORTED",
            "The source pipeline has no supported receipt to reference.",
        )
    return receipt


def _select_case(case_id: str) -> dict[str, Any]:
    """Bind a reviewable pipeline to a retained registry case without running it."""
    normalized = case_id.strip()
    if not normalized or len(normalized) > 200:
        raise _refusal("PIPELINE_CASE_INVALID", "Supply one non-empty registry case ID.")
    package = registry.get(normalized)
    if package is None:
        # The catalog also exposes a small allowlisted set of native
        # connectors (fraction, midpoint, probability, calculus, orbital and
        # bounded arithmetic/SMT). They are live routes even when they do not
        # have a reproduction-package row; keep their provenance explicit.
        from mathcase.connect import catalog

        if normalized not in catalog.TITLES:
            raise _refusal("PIPELINE_CASE_UNKNOWN", "That case ID is not in the committed MathCase registry or native catalog.")
        pointer = registry.package_for_connector(normalized)
        path = pointer["path"] if pointer else "mathcase.connect.catalog"
        return {
            "case_id": normalized,
            "title": catalog.TITLES[normalized],
            "availability": "live",
            "status": "runnable",
            "capability": "bounded native connector",
            "evidence_class": "native-checked",
            "path": path,
            "next_action": "Run the matching native mathcase_check_* tool with its declared inputs, then preserve the receipt.",
        }
    live = registered_replay.is_live(normalized) and package["status"] == "runnable"
    availability = "live" if live else (
        "package-replay"
        if normalized in registered_replay.FLAGSHIPS or package["status"] == "runnable"
        else "explain-only"
    )
    return {
        "case_id": normalized,
        "title": package["title"],
        "availability": availability,
        "status": package["status"],
        "capability": package["capability"],
        "evidence_class": package["evidence_class"],
        "path": package["path"],
        "next_action": (
            "Run mathcase_check_case with {action: run}, then replay the returned receipt."
            if live else "Open the package README and use its recorded replay command; this selection does not run it."
        ),
    }


def _accept_suggested_case(state: dict[str, Any], case_id: str) -> dict[str, Any]:
    """Accept a reviewed catalog suggestion, only when it is unambiguous.

    This is intentionally narrower than ``select_case``: a caller may accept
    the sole suggestion without copying an ID, or name one of the suggestions
    explicitly. Arbitrary registry IDs and ambiguous suggestions remain on the
    explicit review path.
    """
    suggestions = state["formalization"].get("case_suggestions", [])
    suggested_ids = [
        item.get("case_id") for item in suggestions
        if isinstance(item, dict) and isinstance(item.get("case_id"), str)
    ]
    if not suggested_ids:
        raise _refusal("PIPELINE_CASE_SUGGESTIONS_REQUIRED", "Clarify the claim first so MathCase can propose a bounded case.")
    normalized = case_id.strip()
    if normalized:
        if normalized not in suggested_ids:
            raise _refusal("PIPELINE_CASE_NOT_SUGGESTED", "Accept only a case that appears in this claim's bounded suggestions.")
    elif len(suggested_ids) == 1:
        normalized = suggested_ids[0]
    else:
        raise _refusal("PIPELINE_CASE_AMBIGUOUS", "Several bounded cases match. Review them and use select_case with one case ID.")
    return _select_case(normalized)


def _suggest_cases(claim: str, clarification: dict[str, Any]) -> list[dict[str, Any]]:
    """Return bounded catalog suggestions without selecting or running a case.

    This is deliberately a proposal step: keyword/catalog matching may help a
    person find an existing checker, but it is not a formalization and never
    executes a backend.  Keep the payload small enough for portable
    checkpoints and expose the same availability labels as the catalog.
    """
    query = " ".join(
        [
            claim,
            clarification.get("meaning", ""),
            clarification.get("domain", ""),
            clarification.get("exact_target", ""),
            *clarification.get("assumptions", []),
        ]
    ).strip()
    if not query:
        return []
    try:
        # Import lazily to keep the pipeline's small local intake path free of
        # catalog initialization until a user has explicitly clarified a case.
        from mathcase.connect import catalog

        # Checkpoint v1 fingerprints the suggestions derived at the time of
        # clarification. Keep its original discovery semantics for both fresh
        # and restored pipeline transitions; richer routing stays in the
        # separate catalog projection.
        matches = catalog._find_case_legacy(query)["data"].get("matches", [])
    except (KeyError, TypeError, ValueError, projection.ConnectRefusal):
        return []
    suggestions: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in matches:
        if not isinstance(row, dict):
            continue
        case_id = row.get("case_id")
        title = row.get("title")
        if not isinstance(case_id, str) or not case_id or case_id in seen:
            continue
        if not isinstance(title, str) or not title:
            continue
        seen.add(case_id)
        suggestions.append(
            {
                "case_id": case_id,
                "title": title,
                "availability": row.get("availability", "live"),
                "tool": row.get("tool", "mathcase_check_case"),
                "reason": "Catalog keyword match; review scope and assumptions before selecting.",
            }
        )
        if len(suggestions) >= 5:
            break
    return suggestions


def _case_suggestion_explanation(suggestions: list[dict[str, Any]]) -> tuple[str, str]:
    """Explain the bounded proposal outcome without implying formalization."""
    if suggestions:
        count = len(suggestions)
        return (
            "MATCHED",
            f"I found {count} bounded catalog suggestion{'s' if count != 1 else ''}. "
            "Review each scope and assumption before selecting a checker; no checker ran.",
        )
    return (
        "NO_MATCH",
        "No committed MathCase case matched this clarified wording. The claim remains open: "
        "choose an exact target, add a missing assumption, or supply a checker/package. No checker ran.",
    )


def _validate_text(value: Any, *, name: str, limit: int) -> str:
    if not isinstance(value, str):
        raise _refusal("PIPELINE_INPUT_INVALID", f"{name} must be text.")
    # Browser textareas and MCP clients may send any of LF, CRLF or CR.  Make
    # those line breaks ordinary spaces before parsing, while still rejecting
    # every other control character.
    normalized = re.sub(r"\r\n?|\n", " ", value).strip()
    if not normalized:
        raise _refusal("PIPELINE_INPUT_INVALID", f"{name} must not be empty.")
    if len(normalized) > limit:
        raise _refusal("PIPELINE_INPUT_INVALID", f"{name} is limited to {limit} characters.")
    if any(ord(char) < 32 and char not in "\n\t" for char in normalized):
        raise _refusal("PIPELINE_INPUT_INVALID", f"{name} contains an unsupported control character.")
    return normalized


def _safe_integer_expression(text: str) -> tuple[str, int] | None:
    """Parse and evaluate the deliberately tiny arithmetic grammar."""
    compact = re.sub(r"\s+", "", text)
    if not compact or len(compact) > 240 or not re.fullmatch(r"[0-9()+*^]+", compact):
        return None
    python_text = compact.replace("^", "**")
    try:
        tree = ast.parse(python_text, mode="eval")
    except SyntaxError:
        return None

    def visit(node: ast.AST) -> int:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
            if node.value < 0 or node.value > 10**100:
                raise ValueError("number-limit")
            return node.value
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mult, ast.Pow)):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                result = left + right
            elif isinstance(node.op, ast.Mult):
                result = left * right
            else:
                if right > 100 or (left not in (0, 1) and len(str(left)) * max(right, 1) > 100):
                    raise ValueError("power-limit")
                result = left**right
            if result > 10**100:
                raise ValueError("result-limit")
            return result
        raise ValueError("unsupported-expression")

    try:
        value = visit(tree)
    except ValueError:
        return None
    lean = compact.replace("^", " ^ ")
    lean = re.sub(r"\s*([+*])\s*", r" \1 ", lean)
    return lean, value


def _exact_integer_from_text(text: str) -> int | None:
    """Read one whole number written in digits or as an exact power, or None.

    None means the number is larger than the 1,000 digits the primality
    checker accepts.  A power is computed only after its size is known, so a
    huge exponent never turns into a huge computation.
    """
    compact = re.sub(r"\s+", "", text).replace("−", "-").replace("–", "-")
    limit = 10 ** number_theory.MAX_PRIMALITY_DIGITS
    head = re.match(r"\(?(\d+)(?:\^|\*\*)(\d+)\)?", compact)
    if head is not None:
        base, exponent = int(head.group(1)), int(head.group(2))
        if base >= 2 and exponent * (base.bit_length() - 1) > 3400:
            return None
        value = base**exponent
    else:
        head = re.match(r"[+-]?\d+", compact)
        if head is None:
            return None
        value = int(head.group(0))
        if not -limit < value < limit:
            return None
    # up to two further small additions or subtractions: 2^127 - 1 + 0
    for sign, digits in re.findall(r"([+-])(\d+)", compact[head.end():]):
        value = value + int(digits) if sign == "+" else value - int(digits)
    return value if -limit < value < limit else None


def _prime_size_review(claim: str) -> dict[str, Any]:
    return _review_formalization(
        "That number has more than 1,000 digits, which is beyond what MathCase checks exactly, so I did not run a checker.",
        ["Use a whole number of at most 1,000 digits, such as 2^127 - 1."],
        plain_answer="That number has more than 1,000 digits, which is beyond what MathCase checks exactly.",
    )


def _prime_certification_review(n: int, word: str) -> dict[str, Any] | None:
    """Decline a number too large to certify as prime that showed no small witness."""
    if abs(n) <= number_theory.MAX_ABS or len(str(abs(n))) <= number_theory.PRIMALITY_CERTIFIED_DIGITS:
        return None
    sentence = number_theory.primality_decline_sentence(number_theory.primality_probe_count(abs(n)))
    return _review_formalization(
        sentence + " I did not run a checker that could answer.",
        [f"Use a number of at most {number_theory.PRIMALITY_CERTIFIED_DIGITS} digits, such as 2^127 - 1."],
        plain_answer=sentence,
    )


def _match_unit_conversion(claim: str) -> tuple[str, str, str] | None:
    """Return (value, from_unit, to_unit) for a unit-conversion question, else None."""
    for pattern in (_UNIT_QUESTION, _HOW_MANY_UNITS_QUESTION, _WHAT_IS_UNITS_QUESTION, _CONVERT_ONE_UNIT_QUESTION):
        match = pattern.fullmatch(claim)
        if match:
            value = match.group("value")
            return (
                "1" if value.casefold() in {"a", "an", "one"} else value,
                match.group("from_unit").casefold(),
                match.group("to_unit").casefold(),
            )
    return None


def _unit_table_review() -> dict[str, Any]:
    return _review_formalization(
        "I recognize a unit-conversion request, but those units or words are not in the exact conversion table.",
        [
            "Which allowlisted units should I convert?",
            "For a working example, try 'Convert 10 kilometers to miles'?",
        ],
        plain_answer="These units are not checked by the current exact conversion table.",
    )


def _unit_dimension_review(from_unit: str, to_unit: str) -> dict[str, Any] | None:
    """Decline, with a true sentence, a conversion between different kinds of unit."""
    source, target = concrete_math.unit_dimension(from_unit), concrete_math.unit_dimension(to_unit)
    if source is None or target is None or source[0] == target[0]:
        return None
    sentence = f"{source[1].capitalize()} measure {source[0]} and {target[1]} measure {target[0]}, so they cannot be converted."
    return _review_formalization(
        f"{sentence} I did not run a checker.",
        [
            "Which two units of the same kind should I convert?",
            "For a working example, try 'How many feet are in a mile?'",
        ],
        plain_answer=sentence,
    )


def _native_formalization(
    claim: str,
    *,
    case_id: str,
    inputs: dict[str, Any],
    meaning: str,
    domain: str,
    assumptions: list[str],
    target: str,
) -> dict[str, Any] | None:
    """Run one typed native connector after an unambiguous sentence match."""
    try:
        checked = _native_check(case_id, inputs)
    except projection.ConnectRefusal:
        # A conservative sentence match is still only a proposal if its
        # typed value exceeds a connector's declared bounds or uses an
        # unsupported unit. Return to the normal clarify/decline path.
        return None
    data = checked["data"]
    receipt = data["receipt"]
    verdict = data["verdict"]
    pipeline_verdict = (
        "DETERMINISTIC_CHECKED_TRUE" if verdict.endswith("_TRUE") else
        "DETERMINISTIC_CHECKED_FALSE" if verdict.endswith("_FALSE") else
        verdict
    ) if case_id == "rational-arithmetic" else verdict
    if case_id == exponents_roots.CASE_ID:
        native_result = receipt.get("computed")
    else:
        native_result = data.get(
            "result",
            data.get(
                "exact_probability",
                data.get("computed_derivative", data.get("receipt", {}).get("right")),
            ),
        )
    formalization = {
        "kind": "concrete",
        "formalization_status": "NATIVE_CHECKED",
        "deterministic_verdict": pipeline_verdict,
        "native_verdict": verdict,
        "formal_target": "",
        "lean_source": "",
        "native_case_id": case_id,
        "native_inputs": inputs,
        "native_result": native_result,
        "native_receipt": receipt,
        "plain_answer": _plain_answer_for_native(claim, case_id, inputs, receipt),
        "proposed_meaning": meaning,
        "domain": domain,
        "assumptions": assumptions,
        "exact_target": target,
        "clarification_required": False,
        "teaching": (
            f"MathCase checked the exact values it read{number_theory.rests_caveat(receipt)}. "
            "The receipt can be checked again; it does not prove a broader theorem and no AI service was called."
        ),
        "questions": [
            "Do these typed inputs and assumptions match what you meant?",
            "Would you like the exact receipt replayed or a different input checked?",
        ],
        "statement_check": _statement_check_for_native(
            claim=claim, case_id=case_id, inputs=inputs, receipt=receipt,
            target=target, domain=domain, assumptions=assumptions, result=native_result,
        ),
    }
    # Keep receipt-bound left-associative division visible only when a spaced
    # slash sits between two fraction operands.  This is guidance only; the
    # receipt remains bound to the expression actually checked.
    if case_id == "rational-arithmetic":
        hint = _spaced_fraction_division_hint(claim)
        if hint:
            formalization["questions"] = [hint, *formalization["questions"]]
    if inputs.get("operation") == "unit_rate":
        formalization["model_note"] = (
            "Checked the exact amount/count arithmetic. Unit words are copied from the question; "
            "no unit conversion was checked. Not yet proved in Lean."
        )
    return formalization


def _review_formalization(
    teaching: str, questions: list[str], *, plain_answer: str | None = None
) -> dict[str, Any]:
    """Return a safe, answer-free interpretation review for unsupported input."""
    result: dict[str, Any] = {
        "kind": "review",
        "formalization_status": "NEEDS_REVIEW",
        "deterministic_verdict": "NOT_INTERPRETED",
        "formal_target": "",
        "lean_source": "",
        "teaching": teaching,
        "questions": questions,
    }
    if plain_answer is not None:
        result["plain_answer"] = plain_answer
    return result


def _review_with_route(
    teaching: str,
    questions: list[str],
    *,
    case_id: str,
    title: str,
    availability: str = "live",
    reason: str = "Review the missing typed inputs before selecting this checker.",
) -> dict[str, Any]:
    """Name an existing checker while keeping an incomplete sentence unverified."""
    result = _review_formalization(teaching, questions)
    result["case_suggestions"] = [{
        "case_id": case_id,
        "title": title,
        "availability": availability,
        "tool": "mathcase_get_evidence" if availability != "live" else "mathcase_check_case",
        "reason": reason,
    }]
    result["case_suggestion_status"] = "MATCHED"
    result["case_suggestion_explanation"] = (
        f"I found the {title} check, but I did not run it because the sentence still needs the inputs listed above."
    )
    return result


def _fraction_display(value: Any) -> str:
    if not isinstance(value, dict) or "numerator" not in value or "denominator" not in value:
        return str(value)
    numerator = str(value["numerator"])
    denominator = str(value["denominator"])
    return numerator if denominator == "1" else f"{numerator}/{denominator}"


def _is_terminating_fraction(value: Any) -> bool:
    if not isinstance(value, dict) or "numerator" not in value or "denominator" not in value:
        return False
    try:
        numerator = int(value["numerator"])
        denominator = abs(int(value["denominator"]))
    except (TypeError, ValueError):
        return False
    if denominator == 0:
        return False
    # Only the denominator in lowest terms decides: 3/6 = 1/2 and 0/7 = 0 terminate.
    denominator //= math.gcd(numerator, denominator)
    for factor in (2, 5):
        while denominator % factor == 0:
            denominator //= factor
    return denominator == 1


def _decimal_display(value: Any) -> str:
    if not isinstance(value, dict) or "numerator" not in value or "denominator" not in value:
        return str(value)
    try:
        numerator = int(value["numerator"])
        denominator = int(value["denominator"])
        if denominator == 0:
            raise ZeroDivisionError
        # A terminating decimal is exact.  Only round non-terminating values;
        # displaying '=' for a rounded conversion would turn an estimate into
        # a false equality.
        reduced_denominator = abs(denominator)
        for factor in (2, 5):
            while reduced_denominator % factor == 0:
                reduced_denominator //= factor
        if reduced_denominator == 1:
            from decimal import Decimal, localcontext
            with localcontext() as context:
                context.prec = max(32, len(str(abs(numerator))) + len(str(abs(denominator))) + 8)
                rendered = format(Decimal(numerator) / Decimal(denominator), "f")
            # Trailing zeros are only padding after a decimal point; a whole
            # number such as 3000 keeps its own zeros.
            return (rendered.rstrip("0").rstrip(".") if "." in rendered else rendered) or "0"
        rendered = f"{numerator / denominator:.5f}".rstrip("0").rstrip(".")
    except (TypeError, ValueError, ZeroDivisionError):
        return _fraction_display(value)
    return rendered or "0"


def _exact_value_display(text: Any, *, include_fraction: bool = True) -> str:
    """Render a receipt value without turning a repeating decimal into an equality."""
    raw = str(text)
    try:
        value = Fraction(raw)
    except (TypeError, ValueError, ZeroDivisionError):
        return raw
    fraction = str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"
    if value.denominator == 1:
        return fraction
    payload = {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if _is_terminating_fraction(payload):
        decimal = _decimal_display(payload)
        return f"{fraction} = {decimal}" if include_fraction else decimal
    # A bare fraction is exact and does not imply that a decimal expansion was
    # shown.  Only an actual repeating decimal should carry a repeating note.
    return fraction


def _concrete_decimal_literal(value: str) -> str | None:
    """Convert a terminating rational spelling to an exact decimal literal."""
    compact = value.replace(" ", "")
    if "/" not in compact:
        return compact
    try:
        numerator_text, denominator_text = compact.split("/", 1)
        numerator, denominator = int(numerator_text), int(denominator_text)
        if denominator == 0:
            return None
        denominator = abs(denominator)
        sign = -1 if numerator * (1 if int(denominator_text) > 0 else -1) < 0 else 1
        numerator = abs(numerator)
        twos = fives = 0
        scaled_denominator = denominator
        while scaled_denominator % 2 == 0:
            scaled_denominator //= 2
            twos += 1
        while scaled_denominator % 5 == 0:
            scaled_denominator //= 5
            fives += 1
        if scaled_denominator != 1:
            return None
        places = max(twos, fives)
        scaled = Fraction(numerator, denominator) * (10 ** places)
        if scaled.denominator != 1:
            return None
        digits = str(abs(scaled.numerator)).rjust(places + 1, "0")
        if places:
            digits = digits[:-places] + "." + digits[-places:]
            digits = digits.rstrip("0").rstrip(".")
        return ("-" if sign < 0 else "") + (digits or "0")
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _display_expression(expression: str) -> str:
    rendered = re.sub(r"\s+", " ", expression.strip())
    rendered = re.sub(r"\btimes\b", "×", rendered, flags=re.IGNORECASE)
    rendered = re.sub(r"\bplus\b", "+", rendered, flags=re.IGNORECASE)
    rendered = re.sub(r"\bminus\b", "-", rendered, flags=re.IGNORECASE)
    # A fraction on either side of a division reads as a division sign, so
    # "1/2 divided by 1/4" is not mistaken for the chain 1/2/1/4.
    rendered = re.sub(r"(?P<fraction>\d+\s*/\s*\d+)\s+divided\s+by\s+", r"\g<fraction> ÷ ", rendered, flags=re.IGNORECASE)
    rendered = re.sub(r"\s+divided\s+by\s+(?=[+-]?\d+\s*/\s*\d)", " ÷ ", rendered, flags=re.IGNORECASE)
    rendered = re.sub(r"\bdivided\s+by\b", "/", rendered, flags=re.IGNORECASE)
    rendered = re.sub(r"(?<=\d)\s+[x×]\s+(?=[+-]?\d)", " × ", rendered, flags=re.IGNORECASE)
    rendered = re.sub(r"\s*\*\s*", " × ", rendered)
    rendered = re.sub(r"(?<=\d)\s*\+\s*(?=[+-]?\d)", " + ", rendered)
    rendered = re.sub(r"(?<=\d)\s*-\s*(?=\d)", " - ", rendered)
    # A chained division is left associative. Keep every slash in a chain
    # rendered the same way; spacing only the first slash changes the visible
    # grouping and can make a true receipt read like a different expression.
    if rendered.count("/") < 2:
        rendered = re.sub(r"(?P<numerator>\d{2,})\s*/\s*(?=[+-]?\d)", r"\g<numerator> / ", rendered)
    return re.sub(r"\s+", " ", rendered).strip()


def _match_unit_rate_question(claim: str) -> re.Match[str] | None:
    for pattern in (_UNIT_RATE_QUESTION, *_UNIT_RATE_VARIANTS):
        match = pattern.fullmatch(claim)
        if match is not None:
            return match
    return None


def _idoneal_formalization(claim: str, n: int) -> dict[str, Any] | None:
    if n < 1:
        return _review_formalization(
            "Idoneal numbers are positive whole numbers, so there is nothing to check for 0 or a negative number. I did not run a checker.",
            ["Use a positive whole number, such as 1848."],
            plain_answer="Idoneal numbers are positive whole numbers, so there is nothing to check for 0 or a negative number.",
        )
    if n > number_theory.IDONEAL_MAX:
        return _review_formalization(
            f"That number is above {number_theory.IDONEAL_MAX}, the most MathCase checks for idoneal numbers, so I did not run a checker.",
            [f"Use a number of at most {number_theory.IDONEAL_MAX}."],
            plain_answer=f"That number is above {number_theory.IDONEAL_MAX}, the most MathCase checks for idoneal numbers.",
        )
    inputs = {"operation": "is_idoneal", "arguments": {"n": n}, "expected": None}
    formalized = _native_formalization(
        claim, case_id=concrete_math.CASE_ID, inputs=inputs,
        meaning=f"Determine whether {n} is an idoneal number.", domain="integers",
        assumptions=[
            "A positive whole number n is idoneal exactly when it cannot be written as ab + bc + ca with whole numbers 0 < a < b < c.",
            "Definition as in Kani (2011), after Cox p. 65; the triple form is Kani's Remark 35(b), p. 20 (Rains 2007, a restatement of Grube's Criterion): idoneal exactly when no such triple exists. This check makes no claim about how many idoneal numbers there are.",
        ],
        target=f"is_idoneal({n})",
    )
    if formalized is not None:
        return formalized
    sentence = f"No way to write {n} as ab + bc + ca was found within the search limit, and the search for a number this size is too long to finish here, so MathCase gives no answer."
    return _review_formalization(sentence + " I did not run a checker that could answer.", ["Use a number of at most 10^12 whose search can finish."], plain_answer=sentence)


def _mersenne_formalization(claim: str, exponent: int) -> dict[str, Any] | None:
    if exponent > number_theory.MERSENNE_MAX_EXPONENT:
        sentence = (
            f"That exponent is above {number_theory.MERSENNE_MAX_EXPONENT}, the most MathCase checks with the Lucas–Lehmer test "
            "inside the time this service allows."
        )
        return _review_formalization(
            sentence + " I did not run a checker.",
            [f"Use an exponent of at most {number_theory.MERSENNE_MAX_EXPONENT}."],
            plain_answer=sentence,
        )
    if exponent < number_theory._MERSENNE_FIRST_BEYOND_TRIAL_DIVISION:
        n = (1 << exponent) - 1
        inputs = {"operation": "is_prime", "arguments": {"n": n}, "expected": None}
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID, inputs=inputs,
            meaning=f"Determine whether 2^{exponent} - 1 = {n} is prime.", domain="integers",
            assumptions=["The input is the exact integer 2^p - 1; primes are whole numbers greater than 1."],
            target=f"is_prime({n})",
        )
    inputs = {"operation": "is_mersenne_prime", "arguments": {"p": exponent}, "expected": None}
    return _native_formalization(
        claim, case_id=concrete_math.CASE_ID, inputs=inputs,
        meaning=f"Determine whether 2^{exponent} - 1 is prime, by the Lucas–Lehmer test or an exact factor.", domain="integers",
        assumptions=["The input is the exact integer 2^p - 1; primes are whole numbers greater than 1."],
        target=f"is_mersenne_prime({exponent})",
    )


def _prime_count_limit_from_text(text: str) -> int | None:
    """Read the number a prime count stops at; None when it is beyond 10^1000.

    A power is computed only after its size is known, so a huge exponent never
    becomes a huge computation.
    """
    compact = re.sub(r"\s+", " ", text.strip().casefold())
    if compact in {"googol", "a googol", "one googol"}:
        return 10**100
    word = re.fullmatch(r"(a|one|[0-9]+(?:\.[0-9]+)?) (thousand|million|billion|trillion)", compact)
    if word:
        amount = Fraction(1) if word.group(1) in {"a", "one"} else Fraction(word.group(1))
        scaled = amount * _MAGNITUDE_WORDS[word.group(2)]
        return int(scaled) if scaled.denominator == 1 else 0
    power = re.fullmatch(r"([0-9]+) ?(?:\^|\*\*) ?([0-9]+)", compact)
    if power:
        base, exponent = int(power.group(1)), int(power.group(2))
        if base >= 2 and exponent * (base.bit_length() - 1) > 3400:
            return None
        value = base**exponent
    else:
        value = int(compact)
    return value if value <= 10 ** (number_theory.MAX_PRIME_COUNT_DIGITS + 1) else None


def _prime_count_formalization(claim: str, match: re.Match[str]) -> dict[str, Any]:
    inclusive = _PRIME_COUNT_INCLUSIVE.match(match.group("word")) is not None
    limit = _prime_count_limit_from_text(match.group("n"))
    if limit is None or limit > 10**number_theory.MAX_PRIME_COUNT_DIGITS:
        reason = (
            f"That number is above 10^{number_theory.MAX_PRIME_COUNT_DIGITS}, the most MathCase counts primes up to, "
            "so I did not run a checker."
        )
        return _review_formalization(
            reason,
            [f"Use a number of at most 10^{number_theory.MAX_PRIME_COUNT_DIGITS}, such as a googol (10^100)."],
            plain_answer=f"That number is above 10^{number_theory.MAX_PRIME_COUNT_DIGITS}, the most MathCase counts primes up to.",
        )
    if limit < 2:
        return _review_formalization(
            "Primes are whole numbers greater than 1, so there is nothing to count up to a number below 2. I did not run a checker.",
            ["Use a number of at least 2, for example 'How many primes are below 100?'."],
            plain_answer="Primes are whole numbers greater than 1, so count up to a number of at least 2.",
        )
    label = number_theory._count_number_text(limit)
    inputs = {"operation": "prime_count", "arguments": {"limit": str(limit), "inclusive": inclusive}, "expected": None}
    return _native_formalization(
        claim, case_id=concrete_math.CASE_ID, inputs=inputs,
        meaning=f"Count the primes {'up to' if inclusive else 'below'} {label}.", domain="integers",
        assumptions=[
            "A prime is a whole number greater than 1 with no divisors other than 1 and itself.",
            f"Up to {number_theory.PRIME_COUNT_EXACT_LIMIT} the count is exact. Above it the answer is a range guaranteed by "
            f"Schoenfeld's 1976 bound, which holds if the Riemann hypothesis holds. {number_theory.RH_RELEASE}",
        ],
        target=f"prime_count({label})",
    )


def _robin_formalization(claim: str, n: int) -> dict[str, Any] | None:
    if n < 3:
        sentence = (
            "Robin's inequality compares sigma(n) with e^gamma n ln ln n. ln ln n is not defined for n = 1 (ln 1 = 0) and is negative for n = 2, "
            "and a bound that is not positive says nothing here, so MathCase starts at n = 3."
        )
        return _review_formalization(sentence + " I did not run a checker.", ["Use a whole number from 3 to 10^12, such as 5040."], plain_answer=sentence)
    if n > number_theory.ROBIN_MAX:
        return _review_formalization(
            f"That number is above {number_theory.ROBIN_MAX}, the most MathCase checks Robin's inequality for, so I did not run a checker.",
            [f"Use a number of at most {number_theory.ROBIN_MAX}."],
            plain_answer=f"That number is above {number_theory.ROBIN_MAX}, the most MathCase checks Robin's inequality for.",
        )
    inputs = {"operation": "robin_inequality", "arguments": {"n": n}, "expected": None}
    return _native_formalization(
        claim, case_id=concrete_math.CASE_ID, inputs=inputs,
        meaning=f"Compare sigma({n}) with e^gamma {n} ln ln {n}.", domain="integers",
        assumptions=[
            "sigma(n) is the sum of the divisors of n and gamma is Euler's constant.",
            f"Robin (1984): the inequality for every n above 5040 is equivalent to the Riemann hypothesis. {number_theory.RH_RELEASE}",
        ],
        target=f"robin_inequality({n})",
    )


def _singular_unit(word: str) -> str:
    return _UNIT_SINGULARS.get(word.casefold(), word)


def _unit_name_for(amount: Any, unit: Any) -> Any:
    """Use the singular unit name when the amount is exactly 1 ("1 foot", not "1 feet")."""
    if not isinstance(unit, str):
        return unit
    try:
        if isinstance(amount, dict):
            exactly_one = Fraction(int(amount["numerator"]), int(amount["denominator"])) == 1
        else:
            exactly_one = Fraction(str(amount).strip()) == 1
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return unit
    return _singular_unit(unit) if exactly_one else unit


def _spaced_fraction_division_hint(claim: str) -> str | None:
    parts = _spaced_fraction_division_parts(claim)
    if parts is None:
        return None
    left, right = parts
    return f"Did you mean ({left}) / ({right})?"


def _spaced_fraction_division_parts(claim: str) -> tuple[str, str] | None:
    """Return operands when whitespace makes a fraction division grouping ambiguous."""
    number = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)"
    fraction = rf"{number}/{number}"
    operand = rf"(?:{fraction}|[+-]?\d+)"
    for pattern in (
        rf"(?<![\d./])(?P<left>{operand})\s+/\s*(?P<right>{fraction})",
        rf"(?<![\d./])(?P<left>{operand})\s*/\s+(?P<right>{fraction})",
    ):
        match = re.search(pattern, claim)
        if match is not None:
            return match.group("left"), match.group("right")
    return None


def _is_fraction_division_decline(claim: str) -> bool:
    """Whether the wording is one of the fraction divisions declined for an unclear grouping."""
    return any(
        review(claim) is not None
        for review in (
            _spaced_fraction_division_review,
            _mixed_number_division_review,
            _decimal_fraction_division_review,
        )
    )


def _spaced_fraction_division_review(claim: str) -> dict[str, Any] | None:
    """Decline an unparenthesized ``a/b / c/d`` before it can be misread."""
    parts = _spaced_fraction_division_parts(claim)
    if parts is None:
        return None
    left, right = parts
    if "." in left or "." in right:
        return _review_formalization(
            "I did not check this spaced fraction division because the slash grouping is ambiguous.",
            ["Which grouping did you mean? Add parentheses, for example (0.5/2) / (1/4)."],
            plain_answer="I did not check this spaced fraction division because the slash grouping is ambiguous.",
        )
    try:
        if "/" in left:
            left_num, left_den = (int(part) for part in left.split("/"))
        else:
            left_num, left_den = int(left), 1
        right_num, right_den = (int(part) for part in right.split("/"))
        if left_den == 0 or right_num == 0 or right_den == 0:
            return None
        grouped = Fraction(left_num, left_den) / Fraction(right_num, right_den)
        left_to_right = Fraction(left_num, left_den * right_num * right_den)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    grouped_text = _fraction_display({"numerator": str(grouped.numerator), "denominator": str(grouped.denominator)})
    left_to_right_text = _fraction_display(
        {"numerator": str(left_to_right.numerator), "denominator": str(left_to_right.denominator)}
    )
    return _review_formalization(
        "I did not check this spaced fraction division because the slash grouping is ambiguous.",
        [
            f"Did you mean ({left}) / ({right}) = {grouped_text}?",
            f"Or did you mean (({left}) / {right.split('/')[0]}) / {right.split('/')[1]} = {left_to_right_text}?",
        ],
        plain_answer="I did not check this spaced fraction division because the slash grouping is ambiguous.",
    )


_MIXED_NUMBER_FRACTION = re.compile(
    r"(?<![A-Za-z0-9.])(?P<whole>[+-]?\d+)\s+(?P<numerator>\d+)\s*/\s*(?P<denominator>\d+)(?![A-Za-z0-9/])"
)
_DECIMAL_FRACTION_DIVISION = re.compile(
    r"(?<![A-Za-z0-9./])(?P<decimal>[+-]?(?:\d+\.\d*|\.\d+))\s+/\s*"
    r"(?P<numerator>[+-]?\d+)\s*/\s*(?P<denominator>[+-]?\d+)(?![A-Za-z0-9./])"
)


def _mixed_number_division_review(claim: str) -> dict[str, Any] | None:
    match = _MIXED_NUMBER_FRACTION.search(claim)
    if match is None or re.match(r"^\s*/", claim[match.end():]) is None:
        return None
    literal = f"{match.group('whole')} {match.group('numerator')}/{match.group('denominator')}"
    teaching = (
        f"I read {literal} as a mixed number, but this division needs explicit grouping, so I did not run a checker."
    )
    return _review_formalization(
        teaching,
        [
            "Can you add parentheses around the mixed number and the divisor?",
            "Or should I apply the divisions left to right after you write the mixed number as an improper fraction?",
        ],
        plain_answer=teaching,
    )


def _decimal_fraction_division_review(claim: str) -> dict[str, Any] | None:
    match = _DECIMAL_FRACTION_DIVISION.search(claim)
    if match is None:
        return None
    # A decimal that follows an earlier slash is already the right-hand
    # operand of a left-associative chain, not the ambiguous leading value.
    if claim[:match.start("decimal")].rstrip().endswith("/"):
        return None
    left = match.group("decimal")
    fraction = f"{match.group('numerator')}/{match.group('denominator')}"
    teaching = (
        f"I left {left} / {fraction} unchecked because a decimal divided by a fraction needs explicit grouping."
    )
    return _review_formalization(
        teaching,
        [
            f"Should I divide {left} by ({fraction})?",
            "Or should I apply the divisions left to right?",
        ],
        plain_answer=teaching,
    )


def _value_question_expression(claim: str) -> str:
    expression = re.sub(
        rf"^\s*(?:{_VALUE_LEADIN})\s+",
        "",
        claim,
        flags=re.IGNORECASE,
    )
    return expression.rstrip(" ?.! ").strip()


def _symbolic_derivative_input(claim: str) -> tuple[list[int], str] | None:
    match = re.fullmatch(
        r"\s*(?:what\s+is\s+)?the\s+derivative\s+of\s+(.+?)\s*[?!.]?\s*",
        claim,
        flags=re.IGNORECASE,
    )
    if not match:
        return None
    return calculus.parse_symbolic_expression(match.group(1))


def _expand_power_words(claim: str) -> str:
    """Read "5 squared minus 3 squared" as 5^2 - 3^2 when two plain powers meet one operator.

    One power beside a plain number ("12 squared plus 5") keeps its explicit
    parentheses request; only a pair of powers is read here.
    """
    match = _POWER_SUM_QUESTION.fullmatch(claim)
    if match is None:
        return claim

    def term(text: str) -> str:
        number, word = text.split()
        return f"{number}^{'2' if word.casefold() == 'squared' else '3'}"

    operator = {"plus": "+", "minus": "-", "times": "*", "divided by": "/"}[re.sub(r"\s+", " ", match.group("op").casefold())]
    return f"{match.group('lead') or ''}{term(match.group('a'))} {operator} {term(match.group('b'))}"


def _expand_mixed_numbers(claim: str) -> str:
    """Read "1 1/2" as (1 + 1/2) in a bare value question; leave any other wording alone."""
    if not _MIXED_NUMBER_QUESTION.fullmatch(claim) or not _MIXED_NUMBER.search(claim):
        return claim
    # A mixed number divided by something has no unambiguous grouping in this
    # reading, so only the other three word operators are spelled out.
    if re.search(r"\bdivided\s+by\b", claim, re.IGNORECASE):
        return claim
    expanded = _MIXED_NUMBER.sub(lambda m: f"({m['whole']} + {m['num']}/{m['den']})", claim)
    for word, symbol in (("plus", "+"), ("minus", "-"), ("times", "*")):
        expanded = re.sub(rf"\b{word}\b", symbol, expanded, flags=re.IGNORECASE)
    return expanded


def _mixed_display(text: Any) -> str:
    """Show a rational as a mixed number next to its improper fraction."""
    try:
        value = Fraction(str(text))
    except (TypeError, ValueError, ZeroDivisionError):
        return str(text)
    if value.denominator == 1 or abs(value) < 1:
        return _exact_value_display(text)
    whole, remainder = divmod(abs(value.numerator), value.denominator)
    sign = "-" if value < 0 else ""
    return f"{sign}{whole} {remainder}/{value.denominator} ({value.numerator}/{value.denominator})"


def _plain_answer_for_native(
    claim: str, case_id: str, inputs: dict[str, Any], receipt: dict[str, Any]
) -> str:
    """Build the one human-facing answer shared by pipeline clients and board."""
    verdict = str(receipt.get("verdict", ""))
    if case_id == algebra.CASE_ID and inputs.get("kind") == "inequality":
        result = receipt.get("result", {})
        problem = str(inputs.get("problem", receipt.get("problem", "")))
        return algebra._answer_sentence("inequality", problem, str(inputs.get("answer", "true")), verdict, result)
    if case_id == exponents_roots.CASE_ID:
        label = str(inputs.get("display_label", "the supplied power"))
        computed = str(receipt.get("computed", ""))
        convention = receipt.get("convention")
        suffix = " by convention" if convention else ""
        if inputs.get("display_mode") == "claim":
            claimed = str(inputs.get("display_claimed", receipt.get("answer", "")))
            if verdict == "EXPONENT_TRUE":
                return f"True — {label} = {computed}{suffix}"
            return f"False — {label} = {computed}{suffix}, not {claimed}"
        return f"{label} = {computed}{suffix}"
    if case_id == statistics_probability.CASE_ID:
        if inputs.get("claimed") is not None:
            return statistics_probability.claim_sentence(receipt, inputs["claimed"])
        return statistics_probability.plain_sentence(receipt, inputs.get("target_value"))
    if case_id == calculus_structured.CASE_ID:
        return f"Derivative of {receipt.get('problem')} = {receipt.get('computed')}"
    if case_id == calculus.CASE_ID:
        if "computed_coefficients" in receipt:
            return f"Derivative of {_display_expression(_value_question_expression(claim).replace('the derivative of ', ''))} = {receipt.get('computed_polynomial')}"
        computed = receipt.get("computed_derivative", {})
        point = inputs.get("x", {}) if isinstance(inputs, dict) else {}
        return f"Derivative of x^3 at x = {_fraction_display(point)} = {_fraction_display(computed)}"
    if case_id == integer_parity.CASE_ID:
        return (
            "True — the sum of two odd numbers is always even (1 + 1 = 2)"
            if verdict == "PARITY_VERIFIED"
            else "False — the sum of two odd numbers is always even (1 + 1 = 2)"
        )
    if case_id == quadratic_roots.CASE_ID:
        roots = receipt.get("roots", [])
        if isinstance(roots, list) and roots:
            return "Roots: " + " and ".join(str(root) for root in roots)
    if case_id == probability.CASE_ID:
        probability_value = receipt.get("exact_probability") or receipt.get("expected_probability")
        if probability_value is not None:
            return f"Probability: {_fraction_display(probability_value)}"
    if case_id == integer_factors.CASE_ID:
        factors = receipt.get("factors", [])
        if isinstance(factors, list) and factors:
            number = receipt.get("input", {}).get("n", inputs.get("n", "the number"))
            if verdict == "PRIME" and len(factors) == 1 and int(factors[0].get("exponent", 1)) == 1:
                return f"{number} is prime"
            rendered = " × ".join(
                str(factor.get("prime"))
                if int(factor.get("exponent", 1)) == 1
                else f"{factor.get('prime')}^{factor.get('exponent')}"
                for factor in factors
            )
            return f"{number} = {rendered}"
    if case_id == "rational-arithmetic":
        left, right = receipt.get("left", ""), receipt.get("right", "")
        to_decimal = _FRACTION_TO_DECIMAL_QUESTION.fullmatch(claim)
        if to_decimal:
            return f"{int(to_decimal.group('num'))}/{int(to_decimal.group('den'))} = {_exact_value_display(right, include_fraction=False)}"
        is_value_question = bool(re.match(rf"^\s*{_VALUE_LEADIN}\b", claim, re.IGNORECASE))
        is_bare_expression = bool(
            re.fullmatch(r"\s*[+\-0-9A-Za-z.,()*/^×x\s]+\s*[?!.]?\s*", claim, re.IGNORECASE)
            and re.search(r"\d", claim)
            and not re.match(r"^\s*(?:is|are|does|do|can|will|should)\b", claim, re.IGNORECASE)
            and not re.search(r"=|\bequals?\b|\bis\s+equal\s+to\b", claim, re.IGNORECASE)
        )
        claimed_equality = bool(re.search(r"(?:=|\bequals?\b|\bis\s+equal\s+to\b)", claim, re.IGNORECASE))
        is_worded_expression = bool(re.fullmatch(
            r"\s*(?:[-+]?\d+(?:\.\d+)?(?:\s*/\s*\d+)?\s+(?:plus|minus|times|divided\s+by)\s+[-+]?\d+(?:\.\d+)?(?:\s*/\s*\d+)?|half\s+of\s+[-+]?\d+(?:\.\d+)?|[-+]?\d+\s*/\s*[-+]?\d+\s+of\s+[-+]?\d+(?:\.\d+)?)\s*[?.!]?\s*",
            claim,
            re.IGNORECASE,
        ))
        if (is_value_question and not claimed_equality) or is_worded_expression or is_bare_expression:
            expression = _value_question_expression(claim)
            if re.fullmatch(r"0\s*\^\s*0", expression, re.IGNORECASE):
                return "0^0 = 1 by convention"
            if _MIXED_NUMBER.search(expression):
                return f"{_display_expression(expression)} = {_mixed_display(right)}"
            normalized_claim = receipt.get("normalized_claim")
            # Preserve the historical wording for grouped numbers and the
            # learner-friendly word forms.  Magnitude suffixes and bare
            # expressions use the normalized receipt claim so the expanded
            # reading is visible in the answer.
            fraction_words = bool(_WORD_ARITHMETIC_QUESTION.fullmatch(expression) and "/" in expression)
            power_words = bool(_POWER_SUM_QUESTION.fullmatch(expression))
            preserve_input = is_worded_expression or fraction_words or power_words or "," in expression
            if re.fullmatch(r"[+-]?\d+/1", expression.replace(" ", "")):
                return _fraction_display({"numerator": right, "denominator": "1"})
            if not preserve_input and isinstance(normalized_claim, str) and normalized_claim.count("=") == 1:
                expression = normalized_claim.split("=", 1)[0].strip()
            magnitude_decimal = bool(re.search(
                r"[+-]?\d+\.\d+\s*(?:[kKMB]|thousand|million|billion)\b",
                claim,
                re.IGNORECASE,
            ))
            include_fraction = not ("^" in expression and "." in expression) and not magnitude_decimal
            return f"{_display_expression(expression)} = {_exact_value_display(right, include_fraction=include_fraction)}"
        equal = verdict == "ARITHMETIC_TRUE"
        if equal and re.search(r"\b0\s*\^\s*0\b", claim, re.IGNORECASE):
            return "True — 0^0 = 1 by convention"
        # The receipt is the source of truth for an accepted equality.  Do not
        # re-parse the caller's prose here: it may use a spelling (x, times,
        # plus, grouped numbers, ...) that the sentence parser already
        # normalized before producing this receipt.
        normalized_claim = receipt.get("normalized_claim")
        if isinstance(normalized_claim, str) and normalized_claim.count("=") == 1:
            raw_lhs, raw_rhs = (part.strip() for part in normalized_claim.split("=", 1))
            lhs = _display_expression(raw_lhs)
            computed_left = _fraction_display(left)
            if re.fullmatch(r"[+-]?\d*\.\d+", raw_rhs):
                # A decimal was claimed, so show the true value as a decimal too
                # (3/8 = 0.375, not 0.38) when it ends; otherwise keep the fraction.
                computed_left = _exact_value_display(left, include_fraction=False)
            # Keep the claimed value exactly as the receipt recorded it.  In
            # particular, do not insert display spaces into a fractional
            # right-hand side: callers and replay tests use that exact token.
            # A claimed rational is a single value, so keep its canonical
            # fraction token (11/6), while still using × for compound
            # expressions such as 3*2.
            if re.fullmatch(r"[+-]?\d+\s*/\s*[+-]?\d+", raw_rhs):
                claimed_right = re.sub(r"\s+", "", raw_rhs)
            else:
                claimed_right = _display_expression(raw_rhs)
            if equal:
                return f"True — {lhs} = {claimed_right}"
            return f"False — {lhs} = {computed_left}, not {claimed_right}"
        if re.search(r"\btimes\b|\bx\b|\*", claim, flags=re.IGNORECASE):
            expression = re.sub(r"^\s*is\s+", "", claim, flags=re.IGNORECASE)
            expression = re.sub(r"\s+(?:equals?(?:\s+to)?|is\s+equal\s+to)\s+", " = ", expression, flags=re.IGNORECASE)
            expression = expression.rstrip(" ?.! ")
            if "=" in expression:
                lhs, rhs = expression.split("=", 1)
                return f"{'True' if equal else 'False'} — {_display_expression(lhs)} {'=' if equal else '≠'} {rhs.strip()}"
        return f"{'True' if equal else 'False'} — {left} {'=' if equal else '≠'} {right}"
    operation = inputs.get("operation") if isinstance(inputs, dict) else None
    arguments = inputs.get("arguments", {}) if isinstance(inputs, dict) else {}
    result = receipt.get("result")
    if operation == "integer_sqrt":
        return f"√{arguments.get('n')} = {result}"
    if operation == "is_idoneal":
        return number_theory.idoneal_sentence(int(arguments["n"]), receipt["evidence"])
    if operation == "is_mersenne_prime":
        return number_theory.mersenne_sentence(int(arguments["p"]), receipt["evidence"])
    if operation == "prime_count":
        shown = number_theory._count_number_text(int(arguments["limit"]))
        return number_theory.prime_count_sentence(receipt["evidence"], shown=shown, inclusive=bool(arguments["inclusive"]))
    if operation == "robin_inequality":
        return number_theory.robin_sentence(int(arguments["n"]), receipt["evidence"])
    if operation in {"is_prime", "is_composite"}:
        noun = "prime" if operation == "is_prime" else "composite"
        if operation == "is_prime" and int(arguments.get("n", 0)) < 2:
            return "False — primes are whole numbers greater than 1"
        evidence = receipt.get("evidence")
        if isinstance(evidence, dict):
            typed_match = (_PRIME_QUESTION if operation == "is_prime" else _COMPOSITE_QUESTION).fullmatch(claim)
            typed = re.sub(r"\s+", " ", typed_match.group("n")).strip() if typed_match else None
            return number_theory.primality_sentence(
                int(arguments["n"]), evidence, noun, typed=typed if typed and re.search(r"\^|\*\*", typed) else None
            )
        return f"{'True' if result else 'False'} — {arguments.get('n')} is {'not ' if not result else ''}{noun}"
    if operation == "is_divisible":
        return f"{'True' if result else 'False'} — {arguments.get('a')} is {'not ' if not result else ''}divisible by {arguments.get('b')}"
    if operation in {"gcd", "lcm"}:
        text = f"{operation}({arguments.get('a')}, {arguments.get('b')}) = {result}"
        expected = inputs.get("expected") if isinstance(inputs, dict) else None
        if expected is not None:
            return f"True — {text}" if result == expected else f"False — {text}, not {expected}"
        return text
    if operation == "factorial":
        n = arguments.get("n")
        expected = inputs.get("expected") if isinstance(inputs, dict) else None
        if expected is not None:
            if result == expected:
                return f"True — {n}! = {result}"
            return f"False — {n}! = {result}, not {expected}"
        return f"{n}! = {result}"
    if operation == "choose":
        expected = inputs.get("expected") if isinstance(inputs, dict) else None
        if expected is not None:
            if result == expected:
                return f"True — {arguments.get('n')} choose {arguments.get('k')} = {result}"
            return f"False — {arguments.get('n')} choose {arguments.get('k')} = {result}, not {expected}"
        return f"Choices: {result}"
    if operation == "percent":
        return f"{arguments.get('percent')}% of {arguments.get('amount')} = {_fraction_display(result)}"
    if operation == "mean":
        values = arguments.get("values", [])
        if isinstance(values, list) and values:
            rendered_values = [str(value) for value in values]
            if len(rendered_values) == 1:
                value_text = rendered_values[0]
            elif len(rendered_values) == 2:
                value_text = " and ".join(rendered_values)
            else:
                value_text = ", ".join(rendered_values[:-1]) + " and " + rendered_values[-1]
            return f"Mean of {value_text} = {_fraction_display(result)}"
        return f"Mean: {_fraction_display(result)}"
    if operation == "circle_area":
        coefficient = result.get("coefficient") if isinstance(result, dict) else result
        return f"Area: {_fraction_display(coefficient)}π"
    if operation in {"rectangle_area", "rectangle_perimeter"}:
        dimensions = receipt.get("arguments", {})
        width = dimensions.get("width")
        height = dimensions.get("height")
        if operation == "rectangle_perimeter":
            return f"Perimeter of a {width} by {height} rectangle = 2 × ({width} + {height}) = {_fraction_display(result)}"
        return f"Area of rectangle {width} × {height} = {_fraction_display(result)}"
    if operation == "triangle_area":
        dimensions = receipt.get("arguments", {})
        return f"Area of triangle with base {dimensions.get('base')} and height {dimensions.get('height')} = {_fraction_display(result)}"
    if operation == "ratio_simplify":
        dimensions = receipt.get("arguments", {})
        return f"Ratio {dimensions.get('a')}:{dimensions.get('b')} = {result.get('a')}:{result.get('b')}"
    if operation == "unit_rate":
        dimensions = receipt.get("arguments", {})
        if dimensions.get("unit") and dimensions.get("period"):
            unit = dimensions["unit"]
            period = _singular_unit(dimensions["period"])
            return f"Unit rate: {_fraction_display(result)} {unit} per {period}"
        rate_match = _match_unit_rate_question(claim)
        if rate_match:
            unit = rate_match.group("unit")
            period = _singular_unit(rate_match.group("period"))
            return f"Unit rate: {_fraction_display(result)} {unit} per {period}"
        return f"Unit rate: {_fraction_display(result)} per 1 (from {dimensions.get('amount')} per {dimensions.get('count')})"
    if operation == "unit_convert":
        exact = _fraction_display(result)
        rounded = _decimal_display(result)
        from_unit = _unit_name_for(arguments.get("value"), arguments.get("from_unit"))
        to_unit = _unit_name_for(result, arguments.get("to_unit"))
        if isinstance(result, dict) and _is_terminating_fraction(result):
            return f"{arguments.get('value')} {from_unit} = {rounded} {to_unit}"
        return (
            f"{arguments.get('value')} {from_unit} = {exact} {to_unit} "
            f"(≈ {rounded} {arguments.get('to_unit')}, rounded to 5 decimal places)"
        )
    return str(result)


def _prepare_grouped_numbers(claim: str) -> tuple[str, str | None]:
    """Strip only valid thousands separators; refuse decimal-looking commas."""
    # Commas inside the two explicit binary function forms are argument
    # separators, never decimal punctuation or thousands grouping.
    if _GCD_PAREN_QUESTION.fullmatch(claim) or _LCM_PAREN_QUESTION.fullmatch(claim):
        return claim, None
    for match in _NUMERIC_TOKEN.finditer(claim):
        token = match.group("token")
        if "," in token and not re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+", token):
            return claim, token
    return re.sub(r"(?<=\d),(?=\d)", "", claim), None


_MAGNITUDE_FACTORS = {
    "k": 1_000,
    "m": 1_000_000,
    "b": 1_000_000_000,
    "thousand": 1_000,
    "million": 1_000_000,
    "billion": 1_000_000_000,
}


def _expand_magnitude_literals(claim: str) -> str:
    """Expand an exact numeric magnitude suffix before routing the sentence.

    The expansion is deliberately lexical and finite: a number immediately
    followed by K/M/B or thousand/million/billion is replaced by the exact
    integer it denotes.  The expanded text becomes the receipt-bound claim,
    so the answer makes the interpretation visible instead of silently
    treating a magnitude word as an identifier.
    """

    # Structured routes own their units and mathematical nouns.  Expanding a
    # bare ``m`` in a geometry or number-theory question would silently turn
    # metres (or an identifier) into millions before that route can decline.
    if re.search(
        r"\b(?:area|perimeter|rectangle|triangle|circle|shape|unit|mean|average|gcd|lcm|"
        r"factor|factorial|prime|divisib(?:le|ility)|square\s+root|squared)\b",
        claim,
        re.IGNORECASE,
    ):
        return claim

    pattern = re.compile(
        r"(?<![A-Za-z0-9.])(?P<number>[+-]?(?:\d+(?:\.\d+)?|\.\d+))"
        r"(?:(?P<word>\s*(?i:thousand|million|billion))|(?P<letter>[kKMB]))(?![A-Za-z0-9])",
    )

    def replace(match: re.Match[str]) -> str:
        try:
            number = Fraction(match.group("number"))
            suffix = match.group("word")
            if suffix is not None:
                suffix = suffix.strip().casefold()
            else:
                # The compact letter form is intentionally case-sensitive:
                # m/b are ordinary letters, while K/M/B are magnitude marks.
                suffix = match.group("letter").casefold()
            expanded = number * _MAGNITUDE_FACTORS[suffix]
        except (KeyError, ValueError, ZeroDivisionError):
            return match.group(0)
        if expanded.denominator != 1:
            return _decimal_display({"numerator": str(expanded.numerator), "denominator": str(expanded.denominator)})
        return str(expanded.numerator)

    return pattern.sub(replace, claim)


_DIVISOR_LITERAL = re.compile(
    r"/\s*(?:(?P<parenthesized>\(\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)\s*\))"
    r"|(?P<bare>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?![\d.()+*^-])))"
)


def _has_zero_divisor(claim: str) -> bool:
    """Return whether a slash is followed by a numeric zero value.

    The old guard looked only at the first character after ``/`` and therefore
    treated ``0.5`` and ``0.25`` as zero.  Inspect each literal operand after a
    slash and let ``Fraction`` decide its exact value instead.
    """
    for match in _DIVISOR_LITERAL.finditer(claim):
        token = (match.group("parenthesized") or match.group("bare")).strip().strip("()").strip()
        try:
            if Fraction(token) == 0:
                return True
        except (TypeError, ValueError, ZeroDivisionError):
            continue
    return False


def _sqrt_review(claim: str, raw: str) -> dict[str, Any]:
    try:
        value = Fraction(raw)
    except (ValueError, ZeroDivisionError):
        return _review_formalization(
            "I could not read that square-root input as an exact number.",
            ["Use a nonnegative integer such as 144 if you want a whole-number square root."],
        )
    if value < 0:
        teaching = f"The square root of {raw} is not a real whole number because the input is negative."
        return _review_formalization(
            teaching,
            ["Use a nonnegative integer if you want a whole-number square root."],
            plain_answer=teaching,
        )
    if value.denominator != 1:
        lower = math.isqrt(value.numerator // value.denominator)
        while (lower + 1) ** 2 * value.denominator <= value.numerator:
            lower += 1
        while lower ** 2 * value.denominator > value.numerator:
            lower -= 1
        teaching = f"The square root of {raw} is not a whole number; it lies between {lower} and {lower + 1}."
        return _review_formalization(
            teaching,
            ["Use a whole-number input whose square root you want checked."],
            plain_answer=teaching,
        )
    integer = value.numerator
    root = math.isqrt(integer)
    if root * root != integer:
        teaching = f"The square root of {raw} is not a whole number; it lies between {root} and {root + 1}."
        return _review_formalization(
            teaching,
            ["Use a perfect square such as 144 or 1,024 if you want a whole-number root."],
            plain_answer=teaching,
        )
    return {}


def _power_expression_parts(expression: str) -> dict[str, str] | None:
    """Parse one numeric power spelling without interpreting a larger expression."""
    text = expression.strip().rstrip(" ?.! ").strip()
    word_match = _POWER_WORD_QUESTION.fullmatch(text)
    if word_match:
        base = word_match.group("base").strip()
        word = word_match.group("word").casefold()
        exponent = "2" if word == "squared" else "3"
        return {
            "base": base,
            "exponent": exponent,
            "label": f"{base.replace(' ', '')} {word}",
            "mode": "value",
        }
    for pattern, mode in ((_POWER_OF_QUESTION, "power"), (_POWER_ORDINAL_QUESTION, "power"), (_POWER_CARET_QUESTION, "caret")):
        match = pattern.fullmatch(text)
        if match:
            base = match.group("base").strip()
            exponent = re.sub(r"\s+", "", match.group("exponent"))
            if mode == "caret":
                label = f"{base.replace(' ', '')}^{exponent}"
            else:
                label = f"{base.replace(' ', '')} to the power of {exponent}"
            return {"base": base, "exponent": exponent, "label": label, "mode": "value"}
    # The natural-language variant "the square of 12" is deliberately kept
    # separate so the output uses the same learner-facing label as "12 squared".
    square_of = re.fullmatch(rf"the\s+square\s+of\s+(?P<base>{_POWER_BASE})", text, re.IGNORECASE)
    if square_of:
        base = square_of.group("base").strip()
        return {"base": base, "exponent": "2", "label": f"{base.replace(' ', '')} squared", "mode": "value"}
    return None


def _power_review(reason: str, questions: list[str]) -> dict[str, Any]:
    return _review_formalization(reason, questions, plain_answer=reason)


def _normalize_word_power_expression(expression: str) -> str:
    """Translate the small word-power grammar to the exact arithmetic grammar."""
    normalized = expression
    normalized = re.sub(
        rf"(?P<base>{_POWER_BASE})\s+squared\b",
        r"(\g<base>)^2",
        normalized,
        flags=re.IGNORECASE,
    )
    normalized = re.sub(
        rf"(?P<base>{_POWER_BASE})\s+cubed\b",
        r"(\g<base>)^3",
        normalized,
        flags=re.IGNORECASE,
    )
    normalized = re.sub(r"\bplus\b", "+", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\bminus\b", "-", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\btimes\b", "*", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\bdivided\s+by\b", "/", normalized, flags=re.IGNORECASE)
    return normalized.strip()


def _plain_power_formalization(claim: str) -> dict[str, Any] | None:
    """Translate one closed power expression into the existing exact checker."""
    cleaned = claim.strip().rstrip(" ?.! ").strip()
    if re.search(r"\b(?:derivative|differentiate|integral|integrate|limit|solve|equation)\b", cleaned, re.IGNORECASE):
        return None
    prefix_match = re.match(
        r"^(?:what\s+is|what['’]?s|how\s+much\s+is|calculate|compute|evaluate)\s+(.+)$",
        cleaned,
        re.IGNORECASE,
    )
    if prefix_match:
        cleaned = prefix_match.group(1).strip()

    # Equality forms are parsed before value forms, but only after removing a
    # yes/no prefix.  This keeps the exact same base/exponent interpretation on
    # both sides of the front door.
    claim_mode = False
    expected_text: str | None = None
    expression = cleaned
    equality = re.match(r"^(?:is|does)\s+(.+?)\s+(?:equal\s+to|equals?)\s+(.+)$", cleaned, re.IGNORECASE)
    if equality is None:
        equality = re.match(r"^(?:is|does)\s+(.+?)\s*=\s*(.+)$", cleaned, re.IGNORECASE)
    if equality is not None:
        claim_mode = True
        expression, expected_text = equality.group(1).strip(), equality.group(2).strip()
    elif "=" in cleaned:
        left, right = cleaned.split("=", 1)
        expression, expected_text, claim_mode = left.strip(), right.strip(), True

    # The compact question form "Is 5 squared 24?" is a claim, not a request
    # for a rewrite.  Normalize it to the same exact arithmetic receipt used
    # by explicit equality forms.
    missing_equal = re.fullmatch(
        rf"(?:is|does)\s+(?P<base>{_POWER_BASE})\s+(?P<word>squared|cubed)\s+(?P<expected>[+-]?\d+(?:\.\d+)?)",
        cleaned,
        re.IGNORECASE,
    )
    if missing_equal:
        base, word, expected = missing_equal.group("base"), missing_equal.group("word"), missing_equal.group("expected")
        exponent = "2" if word.casefold() == "squared" else "3"
        try:
            base_value = Fraction(base.replace(" ", "").strip("()"))
            canonical_base = str(base_value.numerator) if base_value.denominator == 1 else f"{base_value.numerator}/{base_value.denominator}"
        except (ValueError, ZeroDivisionError):
            return _power_review(
                "I could not read the power base as one exact number, so I did not run a checker.",
                ["Which numeric base should I use?", "For a working example, try 'What is 12 squared?'"],
            )
        problem = json.dumps(
            {"base": canonical_base, "exponent": int(exponent)},
            sort_keys=True,
            separators=(",", ":"),
        )
        native_inputs = {
            "kind": "power",
            "problem": problem,
            "answer": expected.replace(" ", ""),
            "display_label": f"{canonical_base}^{exponent}",
            "display_mode": "claim",
            "display_claimed": expected.replace(" ", ""),
        }
        return _native_formalization(
            claim,
            case_id=exponents_roots.CASE_ID,
            inputs=native_inputs,
            meaning=f"Compare the exact power {base}^{exponent} with the claimed value {expected}.",
            domain="exact rational powers",
            assumptions=["The power uses the exact numeric base and an integer exponent."],
            target=f"{canonical_base}^{exponent} = {expected.replace(' ', '')}",
        )

    # Word powers can participate in a short arithmetic expression.  Evaluate
    # both sides from the normalized expression so value and yes/no questions
    # use exactly the same interpretation.
    if (
        claim_mode
        and re.search(r"\b(?:squared|cubed)\b", expression, re.IGNORECASE)
        and (_power_expression_parts(expression) is None or "^" in (expected_text or ""))
    ):
        normalized_expression = _normalize_word_power_expression(expression)
        normalized_expected = _normalize_word_power_expression(expected_text or "")
        try:
            decimal_arithmetic_v2._expression(normalized_expression)
            decimal_arithmetic_v2._expression(normalized_expected)
        except projection.ConnectRefusal:
            pass
        else:
            native_claim = f"{normalized_expression} = {normalized_expected}"
            return _native_formalization(
                claim,
                case_id="rational-arithmetic",
                inputs={"claim": native_claim},
                meaning="Compare the exact power expression and claimed value.",
                domain="exact rational arithmetic",
                assumptions=["Word powers and arithmetic operators are interpreted in the order written."],
                target=native_claim,
            )

    # A fractional exponent of one half is the principal square root.  Route
    # it through the existing exact root checker instead of treating it as an
    # unsupported integer-power expression.
    root_power = re.fullmatch(
        rf"(?P<base>{_POWER_BASE})\s*\^\s*\(?\s*(?P<exponent>[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[+-]?[0-9]+)?)\s*\)?",
        expression,
        re.IGNORECASE,
    )
    if claim_mode and root_power and expected_text:
        try:
            root_exponent = Fraction(root_power.group("exponent").replace(" ", ""))
            radicand = Fraction(root_power.group("base").strip().strip("()"))
            Fraction(expected_text.replace(" ", ""))
        except (ValueError, ZeroDivisionError):
            root_exponent = None
        if root_exponent == Fraction(1, 2):
            problem = json.dumps(
                {"index": 2, "radicand": str(radicand.numerator) if radicand.denominator == 1 else f"{radicand.numerator}/{radicand.denominator}"},
                sort_keys=True,
                separators=(",", ":"),
            )
            base_label = str(radicand.numerator) if radicand.denominator == 1 else f"{radicand.numerator}/{radicand.denominator}"
            display_label = f"√{base_label}" if radicand.denominator == 1 else f"√({base_label})"
            return _native_formalization(
                claim,
                case_id=exponents_roots.CASE_ID,
                inputs={
                    "kind": "root",
                    "problem": problem,
                    "answer": expected_text.replace(" ", ""),
                    "display_label": display_label,
                    "display_mode": "claim",
                    "display_claimed": expected_text.replace(" ", ""),
                },
                meaning=f"Check the principal square root of {base_label}.",
                domain="exact principal square roots",
                assumptions=["The exponent 1/2 denotes the nonnegative principal square root."],
                target=f"principal_sqrt({base_label}) = {expected_text.replace(' ', '')}",
            )

    # Preserve the established arithmetic route for caret notation.  The
    # plain-power addition owns the learner-friendly word forms, while the
    # versioned arithmetic receipt remains the compatibility contract for `^`.
    if "^" in expression:
        return None

    # A yes/no claim without an equality word is still recognizable, but it
    # needs one unambiguous rewrite before the checker can run.
    # Number words are not silently converted: make the missing input clear.
    if re.search(r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\s+(?:squared|cubed)\b", expression, re.IGNORECASE):
        return _power_review(
            "I could not read the base as one exact number, so I did not run a checker.",
            ['Write the number in digits, like "What is 12 squared?"'],
        )

    parts = _power_expression_parts(expression)
    if parts is None:
        if re.search(r"\b(?:squared|cubed|to\s+the\s+(?:power|[0-9]))\b|\^", expression, re.IGNORECASE):
            if re.search(r"\b(?:squared|cubed)\b.*\b(?:squared|cubed)\b", expression, re.IGNORECASE):
                return _power_review(
                    "I can check one exact power at a time; this mixed expression needs explicit parentheses.",
                    ["Which single power should I check?", "For a working example, try 'What is 12 squared?'"],
                )
            if re.search(r"\b(?:squared|cubed)\b", expression, re.IGNORECASE) and re.search(r"(?:[+*/-]\s*[0-9]|\b(?:plus|minus|times|divided\s+by)\b)", expression, re.IGNORECASE):
                return _power_review(
                    "I can check one exact power at a time; this mixed expression needs explicit parentheses.",
                    ["Which single power should I check?", "For a working example, try 'What is 12 squared?'"],
                )
            if re.search(r"\bto\s+the\s+(?:power|[0-9]+(?:st|nd|rd|th))\b", expression, re.IGNORECASE) and re.search(r"\b(?:plus|minus|times|divided\s+by)\s+[+-]?\d", expression, re.IGNORECASE):
                return _power_review(
                    "I can check one exact power at a time; this mixed expression needs explicit parentheses.",
                    ["Which single power should I check?", "For a working example, try 'What is 12 squared?'"],
                )
            return _power_review(
                "I can only check a power whose base is a number written in digits, like 12, 1.5 or (2/3).",
                ["Which numeric base and whole-number exponent should I use?", "For a working example, try 'What is 12 squared?'"],
            )
        return None

    base_text = parts["base"]
    compact_base = base_text.strip()
    parenthesized = compact_base.startswith("(") and compact_base.endswith(")")
    base_literal = compact_base[1:-1] if parenthesized else compact_base
    if not parenthesized and base_literal.startswith("-") and parts["exponent"] in {"2", "3"}:
        return _power_review(
            "A negative base without parentheses is ambiguous, so I did not run a checker.",
            ["Did you mean '(-3) squared'?", "Or did you mean '-(3 squared)'?"],
        )
    try:
        base = Fraction(re.sub(r"\s+", "", base_literal))
    except (ValueError, ZeroDivisionError):
        return _power_review(
            "I could not read the base as one exact number, so I did not run a checker.",
            ["Which numeric base should I use?", "For a working example, try 'What is 12 squared?'"],
        )
    exponent_text = parts["exponent"]
    try:
        exponent_fraction = Fraction(exponent_text)
    except (ValueError, ZeroDivisionError):
        exponent_fraction = None
    if exponent_fraction is None or exponent_fraction.denominator != 1:
        return _power_review(
            "This power uses a non-whole-number exponent; the plain checker handles whole-number exponents only.",
            ["Can you give a whole-number exponent?", "For a working example, try 'What is 2 to the power of 10?'"],
        )
    exponent = exponent_fraction.numerator
    if base == 0 and exponent < 0:
        return _power_review(
            "Zero to a negative power divides by zero, so it is undefined.",
            ["Use a nonzero base for a negative exponent.", "For a working example, try 'What is 2 to the power of -1?'"],
        )
    if abs(exponent) > exponents_roots.MAX_EXPONENT:
        return _power_review(
            "That exponent is outside the exact checker size limit, so I did not run a checker.",
            ["Use an exponent from -1000 through 1000.", "For a working example, try 'What is 2 to the power of 10?'"],
        )
    try:
        computed = base**exponent
    except (OverflowError, ZeroDivisionError):
        return _power_review(
            "That exact power is outside the checker size limit, so I did not run a checker.",
            ["Use a smaller base or exponent.", "For a working example, try 'What is 2 to the power of 10?'"],
        )
    if abs(computed.numerator) > exponents_roots.MAX_ABS or computed.denominator > exponents_roots.MAX_ABS:
        return _power_review(
            "That exact power is outside the checker size limit, so I did not run a checker.",
            ["Use a smaller base or exponent.", "For a working example, try 'What is 2 to the power of 10?'"],
        )
    computed_text = _fraction_display({"numerator": str(computed.numerator), "denominator": str(computed.denominator)})
    answer_text = computed_text
    display_claimed = None
    if claim_mode:
        if not expected_text:
            return _power_review(
                "I could not read the claimed value, so I did not run a checker.",
                ["What exact value should I compare with the power?", "For a working example, try 'Is 12 squared equal to 144?'"],
            )
        try:
            claimed = Fraction(re.sub(r"\s+", "", expected_text))
        except (ValueError, ZeroDivisionError):
            return _power_review(
                "I could not read the claimed value as one exact number, so I did not run a checker.",
                ["What exact numeric value should I compare?", "For a working example, try 'Is 12 squared equal to 144?'"],
            )
        display_claimed = expected_text.replace(" ", "")
        answer_text = _fraction_display({"numerator": str(claimed.numerator), "denominator": str(claimed.denominator)})
    canonical_base = str(base.numerator) if base.denominator == 1 else f"{base.numerator}/{base.denominator}"
    canonical_problem = json.dumps(
        {"base": canonical_base, "exponent": exponent}, sort_keys=True, separators=(",", ":")
    )
    inputs: dict[str, Any] = {
        "kind": "power",
        "problem": canonical_problem,
        "answer": answer_text,
        "display_label": parts["label"],
        "display_mode": "claim" if claim_mode else "value",
    }
    if display_claimed is not None:
        inputs["display_claimed"] = display_claimed
    return _native_formalization(
        claim,
        case_id=exponents_roots.CASE_ID,
        inputs=inputs,
        meaning=f"Evaluate the exact power {parts['label']}.",
        domain="exact rational powers",
        assumptions=["The base is the exact rational number written and the exponent is a whole number."],
        target=f"{parts['label']} = {computed_text}",
    )


def _decode_native_claim(claim: str) -> dict[str, Any] | None:
    """Recognize only fixed, conservative sentence shapes for live connectors."""
    spaced_number = re.search(r"(?<![A-Za-z0-9])[+-]?\d{1,3}(?:\s+\d{3})+(?![A-Za-z0-9])", claim)
    if spaced_number:
        token = spaced_number.group(0)
        teaching = (
            f"I left {token} unread because spaces are not a supported thousands separator. "
            "I did not run a checker."
        )
        return _review_formalization(
            teaching,
            [
                "Did you mean a thousands separator, as in 1,000?",
                "Or is the space separating two numbers in a list?",
            ],
            plain_answer=teaching,
        )
    if re.search(r"\bcube\s+root\b|\bcbrt\b", claim, re.IGNORECASE):
        return _review_formalization(
            "Cube roots are not checked by the current exact front door, so I did not run a checker.",
            [
                "Use a supported square-root question, such as 'What is the square root of 144?', for a whole-number check.",
                "Or provide a recorded cube-root checker and its exact domain.",
            ],
            plain_answer="Cube roots are not checked by the current exact front door.",
        )
    hex_match = re.search(r"(?<![A-Za-z0-9])0x[0-9A-Fa-f]+(?![A-Za-z0-9])", claim)
    if hex_match:
        token = hex_match.group(0)
        return _review_formalization(
            f"I did not read {token} as a decimal number because it uses a hexadecimal 0x prefix.",
            [
                "Should this be a hexadecimal number, such as 0x10?",
                "Or should I use the decimal value, such as 16?",
            ],
            plain_answer=f"I did not read {token} as a decimal number because it uses a hexadecimal 0x prefix.",
        )
    claim_for_math, invalid_comma = _prepare_grouped_numbers(claim)
    if invalid_comma is not None:
        teaching = (
            f"I left the number {invalid_comma} unread because its comma is not valid thousands grouping. "
            "It may be using a comma as a decimal point instead."
        )
        return _review_formalization(
            teaching,
            [
                "Should the comma be a decimal point, as in 1.5?",
                "Or did you mean a thousands separator, as in 1,500?",
            ],
            plain_answer=teaching,
        )
    mixed_number_review = _mixed_number_division_review(claim)
    if mixed_number_review is not None:
        return mixed_number_review
    decimal_fraction_review = _decimal_fraction_division_review(claim)
    if decimal_fraction_review is not None:
        return decimal_fraction_review
    claim_for_math = _expand_magnitude_literals(claim_for_math)
    claim_for_math = _expand_mixed_numbers(_expand_power_words(claim_for_math))
    if _has_zero_divisor(claim_for_math):
        return _review_formalization(
            "Division by zero is undefined, so I did not run a checker.",
            ["Use a nonzero denominator, for example 1/2, if you want an exact division checked."],
            plain_answer="Division by zero is undefined.",
        )
    spaced_fraction_review = _spaced_fraction_division_review(claim)
    if spaced_fraction_review is not None:
        return spaced_fraction_review
    power = _plain_power_formalization(claim_for_math)
    if power is not None:
        return power
    has_grouped_integer = bool(re.search(r"(?<=\d),(?=\d)", claim))
    claim_for_math = re.sub(r"(?<=\d)\s*[x×]\s*(?=[+-]?\d)", "*", claim_for_math, flags=re.IGNORECASE)
    parity_inputs = integer_parity.parse_question(claim_for_math)
    if parity_inputs is not None:
        conclusion = parity_inputs["conclusion_parity"]
        return _native_formalization(
            claim, case_id=integer_parity.CASE_ID, inputs=parity_inputs,
            meaning=f"Check whether the sum of two odd integers is {conclusion}.",
            domain="integer parity",
            assumptions=["Both inputs are arbitrary integers with odd parity."],
            target=f"(2a + 1) + (2b + 1) is {conclusion}",
        )
    if _SQRT2_RATIONALITY_QUESTION.fullmatch(claim_for_math):
        asked_irrational = "irrational" in claim_for_math.casefold()
        return _review_with_route(
            "MathCase has a saved Lean proof for this. It can replay the saved proof, but it does not run Lean again here.",
            [
                "Open the saved prime/square-root-of-two replay and its exact source limit.",
                "If you need a fresh proof, state the Lean/Mathlib environment that should run it.",
            ],
            case_id="prime-sqrt2-source-replay-v1",
            title="saved square-root-of-two source replay",
            availability="package-replay",
            reason=(
                "The saved record addresses the standard irrationality statement. "
                f"Your wording asks whether the square root of 2 is {'irrational' if asked_irrational else 'rational'}; review that limit before reusing it."
            ),
        )
    if re.fullmatch(r"\s*sqrt\s*\(\s*2\s*\)\s*[?!.]?\s*", claim_for_math, re.IGNORECASE):
        result = _review_with_route(
            "This is √2. It is irrational, so I did not run a fresh exact-rational checker for the bare expression.",
            [
                "Would you like the saved square-root-of-two replay opened?",
                "For a working exact check, try 'Is the square root of 2 rational?'",
            ],
            case_id="prime-sqrt2-source-replay-v1",
            title="saved square-root-of-two source replay",
            availability="package-replay",
            reason="The bare expression names the saved √2 irrationality record; it is not a new numeric equality.",
        )
        result["plain_answer"] = "√2 is irrational; I did not run a fresh checker for this bare expression."
        return result
    if _GOLDBACH_QUESTION.fullmatch(claim_for_math):
        result = _review_formalization(
            "This is Goldbach's conjecture. MathCase does not claim a proof from a bounded search; Explore can record evidence up to a chosen limit.",
            [
                "What upper bound N should a finite Goldbach search test?",
                "Would you like to open Explore and save the bounded run as evidence up to N?",
            ],
            plain_answer="Goldbach's conjecture remains open; a bounded search is evidence up to N, not a proof.",
        )
        result["explore_url"] = "https://darthceltic.github.io/mathcase/explore-archive.html"
        result["explore_label"] = "Explore bounded evidence for open questions"
        result["open_problem_name"] = "Goldbach's conjecture"
        return result
    if _INFINITELY_MANY_PRIMES_QUESTION.fullmatch(claim_for_math):
        return _review_formalization(
            "There are infinitely many primes; this is a settled theorem, not an open problem.",
            ["Ask about a specific integer if you want a bounded primality check."],
            plain_answer="There are infinitely many primes.",
        )
    if _LARGEST_PRIME_QUESTION.fullmatch(claim_for_math):
        result = _review_formalization(
            "This asks whether the primes have an endpoint. MathCase does not check that unbounded claim here; Explore keeps the statement and its evidence limit visible.",
            [
                "Would you like to open Explore for the saved prime evidence and source limit?",
                "Or should I check a specific integer for primality?",
            ],
            plain_answer="There is no largest prime; MathCase routes the general statement to its scoped Explore record.",
        )
        result["explore_url"] = "https://darthceltic.github.io/mathcase/explore-archive.html"
        result["explore_label"] = "Explore the saved number-theory evidence"
        return result
    riemann_scope = _riemann_scope(claim_for_math)
    if riemann_scope in {"finite_field", "other_family"}:
        result = _review_formalization(
            f"{_RIEMANN_RECORDS_ONLY}this statement. MathCase has not checked it.",
            ["Did you mean the Riemann hypothesis for the zeta function, or the generalized Riemann hypothesis for Dirichlet L-functions? Others report that the release treats both."],
            plain_answer=_RIEMANN_PLAIN_ANSWERS[riemann_scope],
        )
        result["breakdown"] = [
            "Read the question as a Riemann-type statement about a different object than the zeta function or Dirichlet L-functions",
            "Compared it with what the source audit records the release as treating",
            "No checker ran; the source audit records nothing about that statement",
        ]
        result["model_note"] = f"MathCase has no check of this statement, and the source audit records nothing about it. {_RIEMANN_NO_PEER_REVIEW}"
        return result
    if riemann_scope == "extended":
        result = _review_formalization(
            f"{_RIEMANN_RECORDS_ONLY}the extended hypothesis. MathCase has no proof of it to check.",
            ["Did you mean the Riemann hypothesis, or its generalization to Dirichlet L-functions? Others report that the release treats both."],
            plain_answer=_RIEMANN_PLAIN_ANSWERS["extended"],
        )
        result["breakdown"] = [
            "Read the question as the extended Riemann hypothesis",
            "Compared it with what the source audit records the release as treating",
            "No checker ran; the source audit records nothing about the extended hypothesis",
        ]
        result["model_note"] = f"MathCase has no proof or check of the extended Riemann hypothesis. {_RIEMANN_NO_PEER_REVIEW}"
        return result
    if riemann_scope is not None:
        result = _review_with_route(
            (
                "Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of the "
                "Riemann hypothesis on November 20, 2026, and on November 21, 2026 the Lean FRO and the Mathlib "
                "Initiative published a joint statement that the formal statement and the Lean proof are correct."
                if riemann_scope == "riemann"
                else "Reported by others, not checked by MathCase: Levent Alpöge announced a Claude-assisted proof of "
                "the Riemann hypothesis on November 20, 2026. The Lean FRO and the Mathlib Initiative published a "
                "joint statement on November 21, 2026 that the formal statement and the Lean proof are correct. "
                f"{_RIEMANN_NO_PEER_REVIEW} The release also treats the generalized Riemann hypothesis for Dirichlet "
                "L-functions, which the joint statement does not name. "
                f"{_RIEMANN_RECORDS_ONLY}other L-functions."
            )
            + (f" {_RIEMANN_NO_PEER_REVIEW} MathCase did not replay the proof" if riemann_scope == "riemann" else " MathCase did not check it")
            + "; its own package compares four pinned upstream source files by length and SHA-256.",
            [
                "Would you like the pinned source audit opened, with the four upstream files and how to check them yourself?",
                "Or should I check a finite instance, which MathCase can do exactly?",
            ],
            case_id=_RIEMANN_PACKAGE_ID,
            title="Riemann hypothesis source audit",
            availability="package-replay",
            reason="The package compares four commit-pinned upstream source files. It does not replay the proof.",
        )
        result["plain_answer"] = _RIEMANN_PLAIN_ANSWERS[riemann_scope]
        result["breakdown"] = [
            "Read the question as the Riemann hypothesis"
            if riemann_scope == "riemann"
            else "Read the question as the generalized Riemann hypothesis",
            f"Matched it to the pinned source audit, {_RIEMANN_PACKAGE_ID}",
            "Others report checking the proof; MathCase did not replay it"
            if riemann_scope == "riemann"
            else "The source audit records that the release treats it and the joint statement does not name it; MathCase did not check it",
        ]
        result["model_note"] = (
            (
                "Reported correct by the Lean FRO and Mathlib Initiative joint statement; not replayed by MathCase. "
                if riemann_scope == "riemann"
                else "The source audit records that the release treats it and the joint statement does not name it; MathCase did not check it. "
            )
            + "The audit compares four pinned source files and does not check any proof. "
            + _RIEMANN_NO_PEER_REVIEW
        )
        result["case_suggestion_explanation"] = (
            "I found the Riemann hypothesis source audit. It compares four pinned upstream files; "
            "I did not run it for this question, and it does not replay the upstream proof."
        )
        return result
    named_open_problem = _named_open_problem(claim_for_math)
    if named_open_problem:
        result = _review_formalization(
            "This is an open problem. MathCase does not claim a proof from a bounded search; Explore can record evidence up to a chosen limit.",
            [
                "Would you like to open Explore and save a bounded run as evidence up to N?",
                "What finite bound N or specific instance should be checked?",
            ],
            plain_answer=f"{named_open_problem} remains open; Explore keeps saved finite evidence with its explicit bound, not a proof.",
        )
        result["explore_url"] = "https://darthceltic.github.io/mathcase/explore-archive.html"
        result["explore_label"] = "Explore bounded evidence for open questions"
        result["open_problem_name"] = named_open_problem
        return result
    comparison = re.fullmatch(
        r"\s*(?:is|does)\s+(?P<left>.+?)\s+"
        r"(?P<operator>less\s+than\s+or\s+equal\s+to|greater\s+than\s+or\s+equal\s+to|no\s+greater\s+than|no\s+more\s+than|no\s+less\s+than|less\s+than|greater\s+than|at\s+least|at\s+most|below|above)\s+"
        r"(?P<right>.+?)\s*[?!.]?\s*",
        claim_for_math,
        re.IGNORECASE,
    )
    if comparison:
        operator = {
            "less than": "<", "below": "<", "greater than": ">", "above": ">",
            "less than or equal to": "<=", "no greater than": "<=", "no more than": "<=",
            "greater than or equal to": ">=", "no less than": ">=",
            "at least": ">=", "at most": "<=",
        }[re.sub(r"\s+", " ", comparison.group("operator").casefold()).strip()]
        left_text = re.sub(r"\s*[x×]\s*", "*", comparison.group("left"), flags=re.IGNORECASE)
        right_text = re.sub(r"\s*[x×]\s*", "*", comparison.group("right"), flags=re.IGNORECASE)
        for word, symbol in (("times", "*"), ("plus", "+"), ("minus", "-")):
            left_text = re.sub(rf"\b{word}\b", symbol, left_text, flags=re.IGNORECASE)
            right_text = re.sub(rf"\b{word}\b", symbol, right_text, flags=re.IGNORECASE)
        try:
            left_value = decimal_arithmetic_v2._expression(left_text)
            right_value = decimal_arithmetic_v2._expression(right_text)
        except projection.ConnectRefusal as exc:
            if exc.code == "ARITHMETIC_DIVISION_BY_ZERO":
                return _review_formalization(
                    "Division by zero is undefined.",
                    [
                        "What non-zero denominator should I use?",
                        "For a working example, try 'Is 4/2 greater than 1?'",
                    ],
                    plain_answer="Division by zero is undefined.",
                )
            return _review_formalization(
                "I recognised a comparison, but both sides must be closed exact expressions before I can check it.",
                [
                    "Can you give one finite numeric expression on each side?",
                    "For a working example, try 'Is 3/4 less than 7/8?'",
                ],
                plain_answer="This comparison needs closed exact expressions on both sides.",
            )

        def _display(value: Fraction) -> str:
            return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"

        inputs = {
            "kind": "inequality",
            "problem": f"{left_text} {operator} {right_text}",
            "answer": "true",
            "display_left": _display(left_value),
            "display_right": _display(right_value),
            "display_operator": operator,
        }
        result = _native_formalization(
            claim,
            case_id=algebra.CASE_ID,
            inputs=inputs,
            meaning="Compare two closed exact expressions using the relation written in the question.",
            domain="closed exact rational comparison",
            assumptions=["Both sides are finite exact rational expressions; no variables or estimates are inferred."],
            target=f"{left_text} {operator} {right_text}",
        )
        if result is not None:
            result["native_breakdown"] = [
                f"Evaluated the left expression exactly as {_display(left_value)}.",
                f"Evaluated the right expression exactly as {_display(right_value)}.",
                f"Compared the values with {operator}; the receipt records the resulting True or False verdict.",
            ]
        return result
    if _MIDPOINT_QUESTION.fullmatch(claim_for_math):
        return _review_with_route(
            "I recognise a triangle-midpoint question, but I need the three integer-coordinate points before the typed checker can run.",
            [
                "What are the coordinates of A, B and C?",
                "For a working example, try A=(0,0), B=(1,0), C=(0,2).",
            ],
            case_id="right-triangle-midpoint",
            title="right-triangle midpoint checker",
            reason="The coordinate checker needs three explicit integer-coordinate points; it does not infer a diagram.",
        )
    if _GUIDED_PROOF_QUESTION.fullmatch(claim_for_math):
        return _review_with_route(
            "I recognise a guided proof-and-revision session, but the session must link receipts from registered checkers rather than checking the prose itself.",
            [
                "Which registered checker receipt should the session link first?",
                "For a working example, run a typed checker and supply its receipt to the guided check step.",
            ],
            case_id="rational-arithmetic",
            title="receipt-linked guided session",
            reason="The guided loop records caller wording and replays linked checker receipts; it never interprets a proof claim by keywords.",
        )
    if re.search(r"\b(?:sin|cos|tan|exp|log|ln)\s*\(", claim_for_math, re.IGNORECASE) and not re.search(r"\b(?:derivative|differentiate)\b|d\s*/\s*dx", claim_for_math, re.IGNORECASE):
        return _review_formalization(
            "I cannot check this through the plain route, so I did not run a checker.",
            [
                "Can you state an exact claim, or ask for a derivative such as 'What is the derivative of sin(x^2)?'",
            ],
            plain_answer="I do not check values of trigonometric, exponential or logarithmic expressions here, so I did not run a checker.",
        )
    if re.search(r"\b(?:derivative|differentiate)\b|^\s*d\s*/\s*dx", claim_for_math, re.IGNORECASE) and _UNSUPPORTED_SYMBOLIC_DERIVATIVE.search(claim_for_math):
        # The same exact symbolic checker the structured door uses; if it cannot parse or guards the
        # expression, the plain route still says so below.
        wide = _DERIVATIVE_OF_EXPRESSION.fullmatch(claim_for_math)
        if wide is not None:
            expression = wide.group("e").strip().replace("**", "^")
            # The checker writes the exponential as exp(...): read e^x and e^(2x) the same way.
            expression = re.sub(r"\be\s*\^\s*\(([^()]*)\)", r"exp(\1)", expression)
            expression = re.sub(r"\be\s*\^\s*([A-Za-z0-9.]+)", r"exp(\1)", expression)
            try:
                answer = calculus_structured.derivative_text(expression)
            except projection.ConnectRefusal:
                answer = None
            if answer is not None:
                native = _native_formalization(
                    claim, case_id=calculus_structured.CASE_ID,
                    inputs={"kind": "derivative", "problem": expression, "answer": answer},
                    meaning=f"Differentiate {expression} symbolically and exactly.",
                    domain="exact symbolic differentiation",
                    assumptions=["The expression is in x; exp, ln, sin, cos, tan and sqrt are differentiated by their exact rules."],
                    target=f"derivative({expression}) = {answer}",
                )
                if native is not None:
                    return native
        return _review_formalization(
            "I could not read or differentiate this expression exactly. I can differentiate expressions in x built from numbers, powers, sin, cos, tan, exp, ln and sqrt.",
            [
                "Can you write it with those pieces, for example 'What is the derivative of sin(x^2)?'",
                "Or would you like a supported example such as 'What is the derivative of x^3?'",
            ],
            plain_answer="I could not read or differentiate that expression exactly, so I did not run a checker.",
        )
    word_operation = _WORD_ARITHMETIC_QUESTION.fullmatch(claim_for_math)
    half_of = _HALF_OF_QUESTION.fullmatch(claim_for_math)
    fraction_of = _FRACTION_OF_QUESTION.fullmatch(claim_for_math)
    if word_operation or half_of or fraction_of:
        if word_operation:
            left, right = word_operation.group("a"), word_operation.group("b")
            operation = re.sub(r"\s+", " ", word_operation.group("op").casefold())
            operator = {"times": "*", "plus": "+", "minus": "-", "divided by": "/"}[operation]
            # A fraction operand is one number: keep it whole so
            # "1/2 divided by 1/4" is (1/2) / (1/4), not 1/2/1/4.
            left, right = (f"({side})" if "/" in side else side for side in (left, right))
            try:
                zero_divisor = operator == "/" and decimal_arithmetic_v2._expression(right) == 0
            except projection.ConnectRefusal:
                zero_divisor = True
            if zero_divisor:
                return _review_formalization(
                    "I cannot divide by zero, so I did not run a checker.",
                    ["Use a nonzero divisor if you want an exact division checked."],
                    plain_answer="Division by zero is undefined.",
                )
            expression = f"{left} {operator} {right}"
            meaning = f"Evaluate the exact expression {expression}."
        elif half_of:
            left, right, expression = "1", half_of.group("n"), f"1/2 * {half_of.group('n')}"
            meaning = f"Evaluate half of {right} exactly."
        else:
            numerator, denominator, right = fraction_of.group("num"), fraction_of.group("den"), fraction_of.group("n")
            if int(denominator) == 0:
                return _review_formalization(
                    "I cannot divide by zero, so I did not run a checker.",
                    ["Use a nonzero denominator if you want an exact fraction checked."],
                    plain_answer="A fraction with denominator zero is undefined.",
                )
            left, expression = f"{numerator}/{denominator}", f"{numerator}/{denominator} * {right}"
            meaning = f"Evaluate {left} of {right} exactly."
        exact = decimal_arithmetic_v2._expression(expression)
        native_claim = f"{expression} = {exact.numerator}/{exact.denominator}"
        return _native_formalization(
            claim,
            case_id="rational-arithmetic",
            inputs={"claim": native_claim},
            meaning=meaning,
            domain="exact rational arithmetic",
            assumptions=["The numbers are exact finite decimals or fractions; no measurement uncertainty is inferred."],
            target=native_claim,
        )
    derivative_at = _DERIVATIVE_AT_QUESTION.fullmatch(claim_for_math)
    if derivative_at:
        x_value = Fraction(derivative_at.group("x"))
        derivative_value = 3 * x_value**2
        x_input = {"numerator": x_value.numerator, "denominator": x_value.denominator}
        expected = {"numerator": derivative_value.numerator, "denominator": derivative_value.denominator}
        return _native_formalization(
            claim, case_id=calculus.CASE_ID,
            inputs={"coefficients": [0, 0, 0, 1], "x": x_input, "expected": expected},
            meaning=f"Evaluate the derivative of x^3 at x = {derivative_at.group('x')}.",
            domain="rational polynomial differentiation",
            assumptions=["The polynomial is x^3 and the evaluation point is the exact rational value written."],
            target=f"(x^3)' at x={derivative_at.group('x')} = {derivative_value}",
        )
    symbolic_derivative = _symbolic_derivative_input(claim_for_math)
    if symbolic_derivative is not None:
        coefficients, normalized = symbolic_derivative
        derivative_coefficients = [index * value for index, value in enumerate(coefficients)][1:] or [0]
        return _native_formalization(
            claim,
            case_id=calculus.CASE_ID,
            inputs={"coefficients": coefficients},
            meaning=f"Differentiate the finite polynomial {normalized} symbolically.",
            domain="symbolic polynomial differentiation",
            assumptions=["The expression is a finite polynomial in x with integer coefficients."],
            target=f"derivative({normalized}) = {calculus.format_polynomial(derivative_coefficients)}",
        )
    if _DERIVATIVE_QUESTION.fullmatch(claim_for_math):
        return _review_with_route(
            "I found the polynomial-derivative checker, but this sentence does not say where to evaluate the derivative.",
            [
                "Which point should I use, for example: 'What is the derivative of x^3 at x = 2?'",
                "Should the answer be a symbolic derivative rather than a value at one point?",
            ],
            case_id=calculus.CASE_ID,
            title="exact derivative of a polynomial",
            reason="The live checker evaluates a finite polynomial at a supplied rational point; it does not guess a symbolic output.",
        )
    match = _CHOOSE_EQUALITY_QUESTION.fullmatch(claim_for_math)
    if match:
        n, k, expected = int(match.group("n")), int(match.group("k")), int(match.group("expected"))
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID,
            inputs={"operation": "choose", "arguments": {"n": n, "k": k}, "expected": expected},
            meaning=f"Check whether {n} choose {k} equals {expected}.", domain="finite combinatorics",
            assumptions=["Order does not matter and each item can be chosen at most once."],
            target=f"binomial({n}, {k}) = {expected}",
        )
    match = _CHOOSE_EXPRESSION_QUESTION.fullmatch(claim_for_math)
    if match:
        n, k = int(match.group("n")), int(match.group("k"))
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID,
            inputs={"operation": "choose", "arguments": {"n": n, "k": k}, "expected": None},
            meaning=f"Compute the number of {k}-element choices from {n} items.", domain="finite combinatorics",
            assumptions=["Order does not matter and each item can be chosen at most once."],
            target=f"binomial({n}, {k})",
        )
    # Keep the original spelling here: the general arithmetic normalizer
    # intentionally turns ``x``/``×`` into ``*`` earlier, but this route is
    # the guard that distinguishes a bare multiplication claim from a linear
    # equation such as ``2x + 3 = 11``.
    match = _SPACED_MULTIPLICATION_EQUALITY.fullmatch(claim)
    if match:
        a, b, expected = match.group("a"), match.group("b"), match.group("expected")
        native_claim = f"{a} * {b} = {expected}"
        return _native_formalization(
            claim, case_id="rational-arithmetic", inputs={"claim": native_claim},
            meaning=f"Check the exact multiplication {a} × {b} against {expected}.",
            domain="exact rational arithmetic",
            assumptions=["The x or multiplication symbol separates two exact numeric factors."],
            target=native_claim,
        )
    match = _IDONEAL_QUESTION.fullmatch(claim_for_math)
    if match:
        return _idoneal_formalization(claim, int(match.group("n")))
    match = _MERSENNE_QUESTION.fullmatch(claim_for_math)
    if match:
        return _mersenne_formalization(claim, number_theory.mersenne_exponent(match.group("n")))
    match = _PRIME_COUNT_QUESTION.fullmatch(claim_for_math)
    if match:
        return _prime_count_formalization(claim, match)
    match = _ROBIN_QUESTION.fullmatch(claim_for_math)
    if match:
        return _robin_formalization(claim, int(match.group("n") or match.group("m")))
    match = _PRIME_QUESTION.fullmatch(claim_for_math)
    if match:
        n = _exact_integer_from_text(match.group("n"))
        if n is None:
            return _prime_size_review(claim)
        inputs = {"operation": "is_prime", "arguments": {"n": n}, "expected": None}
        formalized = _native_formalization(
            claim, case_id=concrete_math.CASE_ID, inputs=inputs,
            meaning=f"Determine whether {n} is prime.", domain="integers",
            assumptions=["The input is the exact integer written in the question; primes are whole numbers greater than 1."],
            target=f"is_prime({n})",
        )
        return formalized if formalized is not None else _prime_certification_review(n, "prime")
    match = _FRACTION_TO_DECIMAL_QUESTION.fullmatch(claim_for_math)
    if match:
        numerator, denominator = int(match.group("num")), int(match.group("den"))
        fraction = f"{numerator}/{denominator}"
        payload = {"numerator": str(numerator), "denominator": str(denominator)}
        if not _is_terminating_fraction(payload):
            return _review_formalization(
                f"In lowest terms the denominator of {fraction} has a prime factor other than 2 and 5, which is the exact test for a repeating decimal, so no finite decimal equals it exactly and I did not run a checker.",
                [
                    "How many decimal places should I round to?",
                    "Or would you like the exact fraction in lowest terms instead?",
                ],
                plain_answer=f"{fraction} has no exact finite decimal; it repeats forever.",
            )
        decimal = _decimal_display(payload)
        equality = f"{fraction} = {decimal}"
        return _native_formalization(
            claim, case_id="rational-arithmetic", inputs={"claim": equality},
            meaning=f"Write {fraction} as an exact finite decimal.", domain="exact rational arithmetic",
            assumptions=["The fraction ends as a decimal, so the decimal is exactly equal to it, not rounded."],
            target=equality,
        )
    for operation, pattern in (("gcd", _GCD_EQUALITY_QUESTION), ("lcm", _LCM_EQUALITY_QUESTION)):
        match = pattern.fullmatch(claim_for_math)
        if match:
            a, b, expected = int(match.group("a")), int(match.group("b")), int(match.group("expected"))
            return _native_formalization(
                claim, case_id=concrete_math.CASE_ID,
                inputs={"operation": operation, "arguments": {"a": a, "b": b}, "expected": expected},
                meaning=f"Check whether {operation}({a}, {b}) equals {expected}.", domain="integers",
                assumptions=["The result is the nonnegative " + ("greatest common divisor." if operation == "gcd" else "least common multiple.")],
                target=f"{operation}({a}, {b}) = {expected}",
            )
    match = _GCD_PAREN_QUESTION.fullmatch(claim_for_math) or _GCD_QUESTION.fullmatch(claim_for_math)
    if match:
        a, b = int(match.group("a")), int(match.group("b"))
        inputs = {"operation": "gcd", "arguments": {"a": a, "b": b}, "expected": None}
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID, inputs=inputs,
            meaning=f"Compute gcd({a}, {b}).", domain="integers",
            assumptions=["The result is the nonnegative greatest common divisor."],
            target=f"gcd({a}, {b})",
        )
    match = _LCM_PAREN_QUESTION.fullmatch(claim_for_math) or _LCM_QUESTION.fullmatch(claim_for_math)
    if match:
        a, b = int(match.group("a")), int(match.group("b"))
        inputs = {"operation": "lcm", "arguments": {"a": a, "b": b}, "expected": None}
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID, inputs=inputs,
            meaning=f"Compute lcm({a}, {b}).", domain="integers",
            assumptions=["The result uses the nonnegative least common multiple convention."],
            target=f"lcm({a}, {b})",
        )
    match = _FACTORIAL_EQUALITY_QUESTION.fullmatch(claim_for_math)
    if match:
        n, expected = int(match.group("n")), int(match.group("expected"))
        inputs = {"operation": "factorial", "arguments": {"n": n}, "expected": expected}
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID, inputs=inputs,
            meaning=f"Check whether {n}! equals {expected}.", domain="nonnegative integers",
            assumptions=["Factorial uses the standard n! convention for a nonnegative integer n."],
            target=f"factorial({n}) = {expected}",
        )
    match = _FACTORIAL_QUESTION.fullmatch(claim_for_math)
    if match:
        n = int(match.group("n"))
        inputs = {"operation": "factorial", "arguments": {"n": n}, "expected": None}
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID, inputs=inputs,
            meaning=f"Compute {n}! exactly.", domain="nonnegative integers",
            assumptions=["Factorial uses the standard n! convention for a nonnegative integer n."],
            target=f"factorial({n})",
        )
    match = None
    for candidate in _CHOOSE_QUESTIONS:
        match = candidate.fullmatch(claim_for_math)
        if match:
            break
    if match:
        k, n = int(match.group("k")), int(match.group("n"))
        inputs = {"operation": "choose", "arguments": {"n": n, "k": k}, "expected": None}
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID, inputs=inputs,
            meaning=f"Compute the number of {k}-element choices from {n} items.", domain="finite combinatorics",
            assumptions=["Order does not matter and each item can be chosen at most once."],
            target=f"binomial({n}, {k})",
        )
    match = _PERCENT_QUESTION.fullmatch(claim_for_math)
    if match:
        percent, amount = match.group("percent"), match.group("amount")
        inputs = {"operation": "percent", "arguments": {"percent": percent, "amount": amount}, "expected": None}
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID, inputs=inputs,
            meaning=f"Compute {percent}% of {amount} exactly.", domain="exact rational arithmetic",
            assumptions=["The percent and amount are exact decimal quantities, not measurements with uncertainty."],
            target=f"({percent}/100) * {amount}",
        )
    unit_request = _match_unit_conversion(claim_for_math)
    if unit_request is not None:
        value, from_unit, to_unit = unit_request
        mismatch = _unit_dimension_review(from_unit, to_unit)
        if mismatch is not None:
            return mismatch
        inputs = {"operation": "unit_convert", "arguments": {"value": value, "from_unit": from_unit, "to_unit": to_unit}, "expected": None}
        formalized = _native_formalization(
            claim, case_id=concrete_math.CASE_ID, inputs=inputs,
            meaning=f"Convert {value} {from_unit} to {to_unit} using an allowlisted exact factor.", domain="exact unit conversion",
            assumptions=["The named units use MathCase's allowlisted exact factors; no location, temperature, or measurement uncertainty is inferred."],
            target=f"convert({value}, {from_unit}, {to_unit})",
        )
        return formalized if formalized is not None else _unit_table_review()
    match = _UNIT_EQUALITY_QUESTION.fullmatch(claim_for_math)
    if match:
        value, from_unit, expected, to_unit = (
            match.group("value"), match.group("from_unit"), match.group("expected"), match.group("to_unit")
        )
        return _native_formalization(
            claim,
            case_id=concrete_math.CASE_ID,
            inputs={"operation": "unit_convert", "arguments": {"value": value, "from_unit": from_unit, "to_unit": to_unit}, "expected": None},
            meaning=f"Convert {value} {from_unit} to {to_unit}; the written {expected} is treated as a rounded estimate.",
            domain="exact unit conversion",
            assumptions=["The named units use MathCase's allowlisted exact factors; the displayed decimal is rounded, not an exact equality."],
            target=f"convert({value}, {from_unit}, {to_unit})",
        )
    statistics_native = _statistics_native(claim_for_math)
    if statistics_native is not None:
        return statistics_native
    match = _MEAN_QUESTION.fullmatch(claim_for_math)
    if match:
        original_mean = _MEAN_QUESTION.fullmatch(claim)
        original_values = original_mean.group("values") if original_mean else match.group("values")
        grouped_tokens = re.findall(r"[+-]?\d{1,3}(?:,\d{3})+", original_values)
        # A grouped token followed by a comma-separated list is ambiguous:
        # ``1,000, 200 and 300`` could be one scalar plus two list entries or
        # four entries. Keep the user's wording visible and ask which meaning
        # they intended instead of silently changing the list.
        grouped_pair = bool(
            re.fullmatch(
                r"\s*[+-]?\d{1,3}(?:,\d{3})+\s+and\s+[+-]?\d{1,3}(?:,\d{3})+\s*",
                original_values,
            )
        )
        if grouped_tokens and not grouped_pair and (len(grouped_tokens) > 1 or re.search(r",\s", original_values)):
            return _review_formalization(
                "I found a comma-grouped number inside a list, so I did not guess whether the comma is part of a number or a list separator.",
                [
                    "Should the comma be a thousands separator inside one number?",
                    "Or should I read each comma-separated item as a separate list value?",
                ],
            )
        raw_values = [part.strip() for part in re.split(r",|\band\b", match.group("values"), flags=re.IGNORECASE) if part.strip()]
        if len(raw_values) >= 2 and all(re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", value) for value in raw_values):
            inputs = {"operation": "mean", "arguments": {"values": raw_values}, "expected": None}
            return _native_formalization(
                claim, case_id=concrete_math.CASE_ID, inputs=inputs,
                meaning=f"Compute the exact arithmetic mean of {', '.join(raw_values)}.", domain="exact rational arithmetic",
                assumptions=["Each listed value is exact and all values receive equal weight."],
                target=f"mean({', '.join(raw_values)})",
            )
    if re.fullmatch(r"\s*area\s*:\s*1\s*/\s*4\s*(?:π|pi)\s*[?!.]?\s*", claim_for_math, re.IGNORECASE):
        return _review_formalization(
            "I read the expression as π/4, but the wording is ambiguous and I did not run a checker.",
            [
                "Should I use π/4 as the exact expression?",
                "Or did you mean a geometric area with a specified shape and dimensions?",
            ],
            plain_answer="I read 1/4π as π/4, but I need you to confirm that reading before checking.",
        )
    match = next(
        (
            candidate_match
            for candidate in _CIRCLE_AREA_QUESTIONS
            if (candidate_match := candidate.fullmatch(claim_for_math)) is not None
        ),
        None,
    )
    negative_circle = _NEGATIVE_CIRCLE_AREA_QUESTION.fullmatch(claim_for_math)
    if negative_circle:
        return _review_formalization(
            "A circle radius cannot be negative, so I did not run the area checker.",
            [
                "Use a nonnegative radius, such as 3, if you want the exact area checked.",
                "If -2 was meant as a coordinate or signed quantity, please name that different model.",
            ],
            plain_answer="A circle radius cannot be negative.",
        )
    if match:
        radius = match.group("radius")
        inputs = {"operation": "circle_area", "arguments": {"radius": radius}, "expected": None}
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID, inputs=inputs,
            meaning=f"Compute the exact area of a circle of radius {radius}, represented as a coefficient of pi.",
            domain="Euclidean plane geometry",
            assumptions=["The figure is a Euclidean circle and pi is kept symbolic; no measurement uncertainty is inferred."],
            target=f"area(circle, radius={radius}) = pi*({radius})^2",
        )
    match = next(
        (
            candidate_match
            for candidate in _RECTANGLE_AREA_QUESTIONS
            if (candidate_match := candidate.fullmatch(claim_for_math)) is not None
        ),
        None,
    )
    if match:
        width, height = match.group("width"), match.group("height")
        width_decimal = _concrete_decimal_literal(width)
        height_decimal = _concrete_decimal_literal(height)
        if width_decimal is None or height_decimal is None:
            return _review_formalization(
                "I recognized a rectangle, but its dimensions are not terminating exact decimals in the current checker.",
                [
                    "Can you write each side as a terminating decimal?",
                    "For a working example, try 'What is the area of a rectangle with length 6 and width 4?'",
                ],
                plain_answer="This rectangle dimension spelling is not checked yet.",
            )
        inputs = {"operation": "rectangle_area", "arguments": {"width": width_decimal, "height": height_decimal}, "expected": None}
        return _native_formalization(
            claim,
            case_id=concrete_math.CASE_ID,
            inputs=inputs,
            meaning=f"Compute the exact area of a rectangle with width {width} and height {height}.",
            domain="Euclidean plane geometry",
            assumptions=["Width and height are nonnegative exact numbers; the figure is a Euclidean rectangle."],
            target=f"area(rectangle, width={width}, height={height})",
        )
    match = next(
        (
            candidate_match
            for candidate in _RECTANGLE_PERIMETER_QUESTIONS
            if (candidate_match := candidate.fullmatch(claim_for_math)) is not None
        ),
        None,
    )
    if match:
        width, height = match.group("width"), match.group("height")
        width_decimal = _concrete_decimal_literal(width)
        height_decimal = _concrete_decimal_literal(height)
        if width_decimal is None or height_decimal is None:
            return _review_formalization(
                "I recognized a rectangle, but its dimensions are not terminating exact decimals in the current checker.",
                [
                    "Can you write each side as a terminating decimal?",
                    "For a working example, try 'A rectangle is 5 by 3. What is its perimeter?'",
                ],
                plain_answer="This rectangle dimension spelling is not checked yet.",
            )
        inputs = {"operation": "rectangle_perimeter", "arguments": {"width": width_decimal, "height": height_decimal}, "expected": None}
        return _native_formalization(
            claim,
            case_id=concrete_math.CASE_ID,
            inputs=inputs,
            meaning=f"Compute the exact perimeter of a rectangle with width {width} and height {height}.",
            domain="Euclidean plane geometry",
            assumptions=["Width and height are nonnegative exact numbers; the figure is a Euclidean rectangle."],
            target=f"perimeter(rectangle, width={width}, height={height})",
        )
    match = next(
        (
            candidate_match
            for candidate in _TRIANGLE_AREA_QUESTIONS
            if (candidate_match := candidate.fullmatch(claim_for_math)) is not None
        ),
        None,
    )
    if match:
        base, height = match.group("base"), match.group("height")
        inputs = {"operation": "triangle_area", "arguments": {"base": base, "height": height}, "expected": None}
        return _native_formalization(
            claim,
            case_id=concrete_math.CASE_ID,
            inputs=inputs,
            meaning=f"Compute the exact area of a triangle with base {base} and height {height}.",
            domain="Euclidean plane geometry",
            assumptions=["Base and height are nonnegative exact numbers measured in compatible units."],
            target=f"area(triangle, base={base}, height={height})",
        )
    match = _RATIO_QUESTION.fullmatch(claim_for_math)
    if match:
        a = match.group("a") or match.group("sa")
        b = match.group("b") or match.group("sb")
        inputs = {"operation": "ratio_simplify", "arguments": {"a": int(a), "b": int(b)}, "expected": None}
        return _native_formalization(
            claim,
            case_id=concrete_math.CASE_ID,
            inputs=inputs,
            meaning=f"Reduce the exact ratio {a}:{b} by its greatest common divisor.",
            domain="positive integer ratios",
            assumptions=["Both ratio parts are positive integers and the ratio is dimensionless."],
            target=f"ratio({a}, {b})",
        )
    match = _match_unit_rate_question(claim_for_math)
    if match:
        amount, unit, count, period = match.group("amount", "unit", "count", "period")
        inputs = {"operation": "unit_rate", "arguments": {"amount": amount, "count": count}, "expected": None}
        return _native_formalization(
            claim,
            case_id=concrete_math.CASE_ID,
            inputs=inputs,
            meaning=f"Compute the exact rate {amount} {unit} per {count} {period}.",
            domain="exact ratios and rates",
            assumptions=["The amount and count are exact quantities and the count is positive."],
            target=f"rate({amount}, {count})",
        )
    match = _COMPOSITE_QUESTION.fullmatch(claim_for_math)
    if match:
        n = _exact_integer_from_text(match.group("n"))
        if n is None:
            return _prime_size_review(claim)
        formalized = _native_formalization(
            claim, case_id=concrete_math.CASE_ID,
            inputs={"operation": "is_composite", "arguments": {"n": n}, "expected": None},
            meaning=f"Determine whether {n} is composite.", domain="integers",
            assumptions=["Composite means an integer at least 2 that is not prime."], target=f"is_composite({n})",
        )
        return formalized if formalized is not None else _prime_certification_review(n, "composite")
    match = _DIVISIBLE_QUESTION.fullmatch(claim_for_math)
    if match:
        a, b = int(match.group("a")), int(match.group("b"))
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID,
            inputs={"operation": "is_divisible", "arguments": {"a": a, "b": b}, "expected": None},
            meaning=f"Determine whether {a} is divisible by {b}.", domain="integers",
            assumptions=["Divisibility uses exact integer remainder and the divisor is nonzero."], target=f"{b} ∣ {a}",
        )
    match = _SQRT_QUESTION.fullmatch(claim_for_math)
    if match:
        raw = match.group("n")
        review = _sqrt_review(claim, raw)
        if review:
            return review
        n = int(Fraction(raw))
        return _native_formalization(
            claim, case_id=concrete_math.CASE_ID,
            inputs={"operation": "integer_sqrt", "arguments": {"n": n}, "expected": None},
            meaning=f"Compute the integer square root of {n}.", domain="nonnegative integers",
            assumptions=["The input is a perfect square and the result is its whole-number square root."], target=f"sqrt({n})",
        )
    match = _FACTOR_QUESTION.fullmatch(claim_for_math)
    if match:
        n = match.group("n")
        if n == "1":
            return _review_formalization(
                "1 is the multiplicative identity and has no prime factors; I did not run the factor checker.",
                [
                    "Use an integer at least 2 for prime factorization, such as 97.",
                    "Or ask whether 1 is prime if that is the question you meant.",
                ],
                plain_answer="1 has no prime factors.",
            )
        return _native_formalization(
            claim, case_id=integer_factors.CASE_ID, inputs={"n": n},
            meaning=f"Factor the exact positive integer {n}.", domain="positive integers",
            assumptions=["The input is the exact positive base-10 integer written in the question."],
            target=f"factor({n})",
        )
    if re.search(r"\b(?:kit|kits)\b", claim_for_math, re.IGNORECASE) and re.search(r"\b(?:pack|packs)\b", claim_for_math, re.IGNORECASE):
        return _review_with_route(
            "I found the kit-order checker, but a guaranteed pack count needs the kits already on hand and the exact fixed loss per pack.",
            [
                "How many usable kits do you already have, and how many kits are unusable in each pack?",
                "Should the loss be a fixed per-pack count rather than a historical average?",
            ],
            case_id=kit_order.CASE_ID,
            title="minimum whole-pack order",
            reason="The checker refuses to infer stock or a loss guarantee from a natural-language order request.",
        )
    if re.search(r"\b(?:integer|integers)\b", claim_for_math, re.IGNORECASE) and re.search(r"[<>]", claim_for_math):
        return _review_with_route(
            "I found the bounded linear-integer implication checker, but it needs closed lower and upper bounds for every variable.",
            [
                "What lower bounds should I use for x and y?",
                "Should the conclusion be checked over a finite integer box such as 0 ≤ x < 5 and 0 ≤ y < 3?",
            ],
            case_id="linear-integer-implication",
            title="bounded linear-integer implication",
            reason="The live Z3 checker reports on quantified claims only over explicitly supplied finite integer bounds; it does not infer missing lower bounds.",
        )
    match = _SQUARE_EQUALS_QUESTION.fullmatch(claim_for_math)
    if match:
        expected = int(match.group("expected").replace(" ", ""))
        inputs = {"coefficients": [1, 0, -expected]}
        return _native_formalization(
            claim, case_id=quadratic_roots.CASE_ID, inputs=inputs,
            meaning=f"Solve x^2 = {expected} over the rationals.", domain="rational roots",
            assumptions=["x is a rational variable and both rational square roots are reported."],
            target=f"x^2 = {expected}",
        )
    match = _QUADRATIC_NO_LINEAR_QUESTION.fullmatch(claim)
    if match:
        c = int(match.group("c").replace(" ", ""))
        inputs = {"coefficients": [1, 0, c]}
        return _native_formalization(
            claim, case_id=quadratic_roots.CASE_ID, inputs=inputs,
            meaning=f"Solve x^2 {c:+d} = 0 over the rationals.", domain="rational roots",
            assumptions=["x is a rational variable and the equation has rational roots."],
            target=f"x^2 {c:+d} = 0",
        )
    match = _QUADRATIC_QUESTION.fullmatch(claim)
    if match:
        b = int(match.group("b").replace(" ", ""))
        c = int(match.group("c").replace(" ", ""))
        inputs = {"coefficients": [1, b, c]}
        return _native_formalization(
            claim, case_id=quadratic_roots.CASE_ID, inputs=inputs,
            meaning=f"Solve x^2 {b:+d}x {c:+d} = 0 over the rationals.", domain="rational roots",
            assumptions=["x is a rational variable and the equation has rational roots."],
            target=f"x^2 {b:+d}*x {c:+d} = 0",
        )
    match = _LINEAR_QUESTION.fullmatch(claim)
    if match:
        a = int(match.group("a").replace(" ", ""))
        b = int(match.group("b").replace(" ", ""))
        c = int(match.group("c").replace(" ", ""))
        inputs = {"coefficients": [0, a, b - c]}
        return _native_formalization(
            claim, case_id=quadratic_roots.CASE_ID, inputs=inputs,
            meaning=f"Solve {a}x {b:+d} = {c} over the rationals.", domain="rational roots",
            assumptions=["x is a rational variable and the coefficient of x is nonzero."],
            target=f"{a}*x {b:+d} = {c}",
        )
    # Symbolic division is intentionally left associative, matching the
    # value-question path.  The word form "divided by" is handled separately
    # above; callers who need a different grouping can use explicit brackets.
    normalized_equality = decimal_arithmetic_v2.normalize_claim(claim_for_math)
    normalized_equality = re.sub(r"\s+equals?\s+to\s+|\s+equal\s+to\s+|\s+is\s+equal\s+to\s+", " = ", normalized_equality, flags=re.IGNORECASE)
    if "=" in normalized_equality and re.fullmatch(r"[0-9.()+*/^ \t-]+=[0-9.()+*/^ \t-]+", normalized_equality):
        try:
            decimal_arithmetic_v2.check_arithmetic(normalized_equality)
        except projection.ConnectRefusal as exc:
            if exc.code == "ARITHMETIC_DIVISION_BY_ZERO":
                return _review_formalization(
                    "Division by zero is undefined, so I did not run a checker.",
                    ["Use a nonzero denominator, for example 1/2, if you want an exact division checked."],
                    plain_answer="Division by zero is undefined.",
                )
        return _native_formalization(
            claim, case_id="rational-arithmetic", inputs={"claim": normalized_equality},
            meaning="Compare the two exact rational expressions in the question.", domain="exact rational arithmetic",
            assumptions=["Finite decimal literals are interpreted exactly, not as binary floating-point values."],
            target=normalized_equality,
        )
    normalized_coin_claim = claim
    for word, number in _NUMBER_WORDS.items():
        normalized_coin_claim = re.sub(rf"\b{word}\b", number, normalized_coin_claim, flags=re.IGNORECASE)
    match = _COIN_QUESTION.fullmatch(normalized_coin_claim) or _COIN_QUESTION_IF.fullmatch(normalized_coin_claim)
    if match:
        k, n = int(match.group("k")), int(match.group("n"))
        if k > n:
            return None
        probability_value = Fraction(math.comb(n, k), 2**n)
        inputs = {
            "n": n, "k": k,
            "expected_numerator": str(probability_value.numerator),
            "expected_denominator": str(probability_value.denominator),
        }
        return _native_formalization(
            claim, case_id=probability.CASE_ID, inputs=inputs,
            meaning=f"Compute the probability of exactly {k} heads in {n} independent fair flips.", domain="finite fair-trial probability",
            assumptions=["The flips are independent and each has probability 1/2 of heads."],
            target=f"P(exactly {k} heads in {n} fair flips)",
        )
    match = _RATIONAL_EXPRESSION_QUESTION.fullmatch(claim_for_math)
    if match:
        expression = match.group("expr").strip()
        lead = (match.group("lead") or "").casefold()
        integer_value = _safe_integer_expression(expression)
        if integer_value is not None and (has_grouped_integer or "(" in expression or ")" in expression):
            _, value = integer_value
            equality = f"{expression} = {value}"
            return _native_formalization(
                claim, case_id="rational-arithmetic", inputs={"claim": equality},
                meaning=f"Evaluate the exact natural-number expression {expression}.", domain="exact natural-number arithmetic",
                assumptions=["The expression uses only nonnegative integers, parentheses, +, *, and integer powers."],
                target=equality,
            )
        if integer_value is not None:
            _, value = integer_value
            equality = f"{expression} = {value}"
            # Bare closed expressions and all recognized value lead-ins are
            # first-class value questions.
            if lead == "what is":
                return None
            return _native_formalization(
                claim,
                case_id="rational-arithmetic",
                inputs={"claim": equality},
                meaning=f"Evaluate the exact natural-number expression {expression}.",
                domain="exact natural-number arithmetic",
                assumptions=["The expression uses only nonnegative integers, parentheses, +, *, and integer powers."],
                target=equality,
            )
        if not any(symbol in expression for symbol in "/-."):
            return None
        try:
            value = decimal_arithmetic_v2._expression(expression)
        except projection.ConnectRefusal as exc:
            if exc.code == "ARITHMETIC_DIVISION_BY_ZERO":
                return _review_formalization(
                    "Division by zero is undefined, so I did not run a checker.",
                    ["Use a nonzero denominator, for example 1/2, if you want an exact division checked."],
                    plain_answer="Division by zero is undefined.",
                )
            return None
        equality = f"{expression} = {value.numerator}/{value.denominator}"
        return _native_formalization(
            claim, case_id="rational-arithmetic", inputs={"claim": equality},
            meaning=f"Evaluate the exact rational expression {expression}.", domain="exact rational arithmetic",
            assumptions=["The expression uses only integers, parentheses, +, -, *, /, and integer powers."],
            target=equality,
        )
    return None


def _stat_values(text: str) -> list[str] | None:
    """Read 3, 8, 1, 9 and 4 (with or without 'and', brackets or a leading 'the data') as exact values, else None."""
    text = re.sub(r"^\s*(?:the\s+)?(?:(?:data\s*set|data|numbers?|values?|scores?|set|list)\s*[:\-]?\s*)+", "", text, flags=re.IGNORECASE)
    text = text.strip().strip("{}[]()").strip()
    parts = [part.strip() for part in re.split(r",|;|&|\band\b", text, flags=re.IGNORECASE) if part.strip()]
    if not parts or len(parts) > 200 or not all(re.fullmatch(_STAT_NUMBER, part) for part in parts):
        return None
    return [re.sub(r"\s+", "", part).lstrip("+") for part in parts]


def _stat_kind(stat: str) -> tuple[str, str | None]:
    """The checker kind for a written statistic name, and 'standard deviation' or 'variance' when it was not said which one."""
    name = re.sub(r"\s+", " ", stat.casefold()).replace("-", " ")
    qualifier = "sample" if name.startswith("sample") else "population" if name.startswith("population") else None
    if name.endswith("standard deviation"):
        return ("sample_standard_deviation" if qualifier == "sample" else "standard_deviation"), ("standard deviation" if qualifier is None else None)
    if name.endswith("variance"):
        return ("sample_variance" if qualifier == "sample" else "variance"), ("variance" if qualifier is None else None)
    if name in {"mean", "average", "median", "range"}:
        return ("mean" if name == "average" else name), None
    if name in {"mode", "modes"}:
        return "mode", None
    if name in {"interquartile range", "iqr"}:
        return "iqr", None
    if name.startswith("five number"):
        return "five_number_summary", None
    return "quartiles", None


def _statistics_claim(claim: str, match: re.Match[str]) -> dict[str, Any] | None:
    """'Is 4 the median of 3, 8, 1, 9, 4?' and 'Is the median of ... equal to 4?': checked, never a 'could not read'."""
    values = _stat_values(match.group("values") or match.group("values2") or match.group("values3") or "")
    stat = match.group("stat") or match.group("stat2") or match.group("stat3")
    claimed = re.sub(r"\s+", "", match.group("x") or match.group("x2") or match.group("x3")).lstrip("+")
    kind, both = _stat_kind(stat)
    if values is None:
        return None
    if kind in {"mode", "quartiles", "five_number_summary"}:
        message = (
            "That claims a list-valued statistic (a mode, the quartiles or the five-number summary). "
            "Ask it as 'What is the ... of ...?' and MathCase gives the exact answer to compare with."
        )
        return _review_formalization(message, ["Which statistic and which list of numbers?"], plain_answer=message)
    if kind == "iqr" and len(values) < 2:
        return None
    problem = json.dumps(values, separators=(",", ":"))
    kinds = [kind]
    if both is not None and len(values) >= 2:
        kinds = [kind, "sample_standard_deviation" if both == "standard deviation" else "sample_variance"]
    results = []
    for candidate in kinds:
        try:
            results.append((candidate, statistics_probability.check_statistics(candidate, problem, claimed)["data"]["receipt"]))
        except projection.ConnectRefusal:
            return None
    chosen = next((item for item in results if item[1]["verdict"] == "STATISTICS_TRUE"), results[0])
    native = _native_formalization(
        claim, case_id=statistics_probability.CASE_ID, inputs={"kind": chosen[0], "problem": problem, "answer": claimed, "claimed": claimed},
        meaning=f"Whether {claimed} is the {chosen[0].replace('_', ' ')} of {', '.join(values)}.", domain="exact descriptive statistics",
        assumptions=["Each listed value is exact; a decimal claim is compared exactly, not rounded."], target=f"{chosen[0]}({', '.join(values)}) = {claimed}",
    )
    if native is not None and len(results) > 1:
        other = next(item for item in results if item is not chosen)
        native["plain_answer"] = native["plain_answer"] + ". The other figure: " + statistics_probability.plain_sentence(other[1]) + "."
    return native


def _statistics_native(claim: str) -> dict[str, Any] | None:
    """Plain statistics questions over a written list, answered by the same exact checker the structured door uses."""
    if _STATS_JUDGEMENT.search(claim):
        message = "That is a judgement about wording or study design, not a calculation; MathCase checks calculations."
        return _review_formalization(
            message,
            [
                "Is there a calculation inside it, for example a median, a mean or a standard deviation of a list of numbers?",
                "If so, write the list, for example 'What is the median of 3, 8, 1, 9, 4?'",
            ],
            plain_answer=message,
        )
    zmatch = _ZSCORE_QUESTION.fullmatch(claim)
    if zmatch:
        x, mean, sd = (re.sub(r"\s+", "", zmatch.group(name)).lstrip("+") for name in ("x", "m", "s"))
        try:
            if Fraction(sd) <= 0:
                return None
        except (ValueError, ZeroDivisionError):
            return None
        problem = json.dumps({"x": x, "mean": mean, "sd": sd}, separators=(",", ":"))
        try:
            answer = statistics_probability.compute_answer("z_score", problem)
        except projection.ConnectRefusal:
            return None
        return _native_formalization(
            claim, case_id=statistics_probability.CASE_ID, inputs={"kind": "z_score", "problem": problem, "answer": answer},
            meaning=f"The z-score of {x} for mean {mean} and standard deviation {sd}.", domain="exact descriptive statistics",
            assumptions=["The mean and standard deviation are the given exact numbers."], target=f"({x} - {mean}) / {sd}",
        )
    omatch = _OUTLIER_QUESTION.fullmatch(claim)
    if omatch:
        values = _stat_values(omatch.group("values") or omatch.group("values2") or "")
        if values is None or len(values) < 2:
            return None
        target_value = omatch.group("x")
        problem = json.dumps(values, separators=(",", ":"))
        try:
            answer = statistics_probability.compute_answer("outliers", problem)
        except projection.ConnectRefusal:
            return None
        inputs: dict[str, Any] = {"kind": "outliers", "problem": problem, "answer": answer}
        if target_value is not None:
            inputs["target_value"] = re.sub(r"\s+", "", target_value).lstrip("+")
        return _native_formalization(
            claim, case_id=statistics_probability.CASE_ID, inputs=inputs,
            meaning="Find the values outside the 1.5 x IQR fences, with quartiles by the median-of-halves method.",
            domain="exact descriptive statistics",
            assumptions=["Quartiles use the median-of-halves method; other conventions give other fences."],
            target=f"outliers({', '.join(values)})",
        )
    claimed_match = _STATS_CLAIM.fullmatch(claim)
    if claimed_match:
        return _statistics_claim(claim, claimed_match)
    match = _STATS_QUESTION.fullmatch(claim)
    if not match:
        return None
    values = _stat_values(match.group("values"))
    if values is None:
        return None
    kind, both = _stat_kind(match.group("stat"))
    if kind in {"quartiles", "iqr", "five_number_summary"} and len(values) < 2:
        return None
    problem = json.dumps(values, separators=(",", ":"))
    try:
        answer = statistics_probability.compute_answer(kind, problem)
    except projection.ConnectRefusal:
        return None
    meaning = f"The {kind.replace('_', ' ')} of {', '.join(values)}."
    assumptions = ["Each listed value is exact; the list is the whole data set it is asked about."]
    if kind in {"quartiles", "iqr", "five_number_summary"}:
        assumptions.append("Quartiles use the median-of-halves method; other conventions give other values.")
    native = _native_formalization(
        claim, case_id=statistics_probability.CASE_ID, inputs={"kind": kind, "problem": problem, "answer": answer},
        meaning=meaning, domain="exact descriptive statistics", assumptions=assumptions, target=f"{kind}({', '.join(values)})",
    )
    if native is not None and both is not None:
        population = native["native_receipt"]
        sample_kind = "sample_standard_deviation" if both == "standard deviation" else "sample_variance"
        sample = None
        if len(values) >= 2:
            sample = statistics_probability.check_statistics(
                sample_kind, problem, statistics_probability.compute_answer(sample_kind, problem)
            )["data"]["receipt"]
            native["also_receipts"] = [sample]
        native["plain_answer"] = statistics_probability.both_sentence(population, sample, both)
    return native


def _specific_unmatched_review(claim: str) -> dict[str, Any] | None:
    """Give a recognized kind a concrete boundary instead of a generic decline."""
    lowered = claim.casefold()
    if re.search(r"\b(?:integral|limit)\b", lowered):
        return _review_formalization(
            "I recognize an integral or limit, but this plain route does not check those, so I did not run a checker.",
            [
                "Use the structured form for an integral or limit, with a problem and an answer.",
                "For a working plain example, try 'What is the derivative of x^3?'",
            ],
            plain_answer="I do not check integrals or limits through this plain route.",
        )
    if re.search(r"\b(?:derivative|differentiate)\b|d\s*/\s*dx", lowered):
        return _review_formalization(
            "I recognize a derivative, but I could not read the expression exactly, so I did not run a checker. I can differentiate expressions in x built from numbers, powers, sin, cos, tan, exp, ln and sqrt.",
            [
                "Can you write it with those pieces, for example 'What is the derivative of sin(x^2)?'",
                "Or would you like a supported example such as 'What is the derivative of x^3?'",
            ],
            plain_answer="I could not read or differentiate that expression exactly, so I did not run a checker.",
        )
    if re.search(r"\b(?:sin|cos|tan|exp|log|ln)\s*\(|\be\s*\^", lowered):
        return _review_formalization(
            "I cannot check this through the plain route, so I did not run a checker.",
            [
                "Can you state an exact claim, or ask for a derivative such as 'What is the derivative of sin(x^2)?'",
            ],
            plain_answer="I do not check values of trigonometric, exponential or logarithmic expressions here, so I did not run a checker.",
        )
    if re.search(r"\b(?:area|perimeter|volume|hypotenuse|angle|triangle|rectangle|circle)\b", lowered):
        return _review_formalization(
            "I recognize a geometry question, but this wording does not give a supported shape and all its dimensions.",
            [
                "Which shape and dimensions should I use?",
                "For a working example, try 'What is the area of a circle with radius 3?'",
            ],
            plain_answer="Geometry is recognised, but this shape or dimension set is not checked yet.",
        )
    if re.search(r"\b(?:probability|chance|odds)\b", lowered):
        return _review_formalization(
            "I recognize a probability question, but I need a finite experiment and its assumptions.",
            [
                "What finite outcomes and probabilities should I use?",
                "For a working example, try 'What is the probability of exactly two heads in three fair coin flips?'",
            ],
            plain_answer="Probability is recognised, but this experiment is not specified for a checker.",
        )
    if re.search(r"\b(?:common\s+(?:factor|divisor|multiple)|gcf|gcd|hcf|lcm)\b", lowered):
        return _review_formalization(
            "I recognize a common-factor or common-multiple question, but I answer it only in the forms "
            "'What is the greatest common factor of A and B?' and 'Is the GCF of A and B equal to N?', with whole numbers.",
            [
                "Can you put it as 'What is the greatest common factor of A and B?' with two whole numbers?",
                "For a working example, try 'What is the greatest common factor of 36 and 48?'",
            ],
            plain_answer="I check common factors and multiples in the form 'What is the GCF of A and B?', for two whole numbers.",
        )
    if re.search(r"\b(?:equation|solve|root|factor)\b", lowered):
        return _review_formalization(
            "I recognize an equation or factorisation request, but its notation is outside the exact forms I can check.",
            [
                "Can you write the equation with explicit integer coefficients?",
                "For a working example, try 'Solve x^2 - 5x + 6 = 0'?",
            ],
            plain_answer="This equation form is not checked yet.",
        )
    if re.search(r"\b(?:decimal|fraction|percent(?:age)?)\b", lowered) and re.search(r"\b(?:convert|change|write|express|turn)\b", lowered):
        return _review_formalization(
            "I recognize a request to change a number between fraction, decimal and percent forms, but this form of it is not checked yet.",
            [
                "Which exact fraction or decimal should I start from?",
                "For a working example, try 'Convert 3/8 to a decimal'.",
            ],
            plain_answer="This fraction, decimal or percent conversion is not checked yet.",
        )
    if re.search(r"\b(?:convert|kilometer|kilometre|mile|meter|foot|inch)\b", lowered):
        return _unit_table_review()
    return None


_MOTION_TRAVELER = r"(?:trains?|cars?|bus(?:es)?|trucks?|vans?|cyclists?|bikes?|motorbikes?|runners?|joggers?|walkers?|hikers?|planes?|ships?|boats?|barges?|ferr(?:y|ies)|taxis?|lorr(?:y|ies)|travel(?:l)?ers?|people|persons?)"
_MOTION_QUERY = re.compile(r"\b(?:meet|collid\w*|collision|catch(?:es|ing)?(?:\s+up)?|overtak\w*|how (?:long|far)|when|where)\b", re.I)
_MOTION_QUANTITY = re.compile(
    r"(?<![\w.,/+−-])(?P<number>[+−-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))\s*"
    r"(?:(?P<kmh>km\s*/\s*(?:h|hr)|kmh|kph|kilomet(?:er|re)s?\s+per\s+hour)"
    r"|(?P<mph>mph|miles?\s+per\s+hour)|(?P<mps>m\s*/\s*s|met(?:er|re)s?\s+per\s+second)"
    r"|(?P<km>km|kilomet(?:er|re)s?)|(?P<mi>mi|miles?)|(?P<m>m|met(?:er|re)s?))"
    r"(?![\w/]|\s+per\b)", re.I,
)
_MOTION_UNITS = {
    "kmh": ("km/h", "km", "hours"),
    "mph": ("mph", "mi", "hours"),
    "mps": ("m/s", "m", "seconds"),
}
_MOTION_TOWARD = re.compile(r"\b(?:towards?|approach(?:es|ing)?) (?:each other|one another)\b|\bhead[- ]on\b")
_MOTION_PURSUIT = r"catch(?:es|ing)?(?:\s+up(?: with| to)?|\s+(?:the|a|an)\s+\w+)?|overtak(?:e[sn]?|ing)"
_MOTION_POSITION = r"behind|ahead of|in front of"
_MOTION_NAMED_TRAVELER = re.compile(rf"\b{_MOTION_TRAVELER} [a-z]\b")
_MOTION_DETERMINERS = {"a", "an", "the", "this", "that", "these", "those", "another", "second"}
_MOTION_FINITE_SUBJECT_PREDICATE = re.compile(
    r"\b(?:am|is|are|was|were|be|been|being|has|have|had|do|does|did|will|would|can|could|shall|should|may|might|must"
    r"|[a-z][a-z'-]*s)\b",
    re.I,
)


def _motion_relative_object_speed_index(
    text: str,
    object_end: int,
    speeds: tuple[re.Match[str], re.Match[str]],
    subject_noun: str,
    object_noun: str,
) -> int | None:
    """Bind an object speed by clause order, independent of words before it.

    The object owns a speed after its noun and before the main subject's finite
    predicate. Without that predicate and a later speed, leave role binding to
    an explicit noun-to-speed match or decline the wording.
    """
    for speed_index, speed in enumerate(speeds):
        if speed.start() <= object_end or speed_index + 1 >= len(speeds):
            continue
        next_speed = speeds[speed_index + 1]
        between = text[speed.end():next_speed.start()]
        intervening_noun = re.search(rf"\b{_MOTION_TRAVELER}\b", between, re.I)
        if intervening_noun is not None:
            noun = intervening_noun.group(0).casefold()
            if noun == subject_noun.casefold():
                return speed_index
            if noun == object_noun.casefold():
                return speed_index + 1
            continue
        predicate = _MOTION_FINITE_SUBJECT_PREDICATE.search(between)
        if predicate is None:
            continue
        return speed_index
    return None


def _motion_review(reason: str) -> dict[str, Any]:
    return {
        **_review_formalization(
            reason,
            ["What are the two speeds, the starting gap, and the direction of travel?"],
        ),
        "motion_review": True,
    }


def _motion_trailing_traveler(
    text: str, first: re.Match[str], second: re.Match[str], speed_first: Fraction, speed_second: Fraction,
) -> bool | None:
    """Return which speed is trailing, or decline when the wording conflicts."""
    # Bind a position word to the traveler named in the same clause, then bind
    # that traveler to the speed whose clause names it.  Falling back to speed
    # order is unsafe: a faster traveler may be ahead or behind.
    nouns = list(re.finditer(rf"\b{_MOTION_TRAVELER}\b", text, re.I))
    speed_nouns: list[int | None] = []
    for speed in (first, second):
        preceding = [index for index, noun in enumerate(nouns) if noun.end() <= speed.start()]
        speed_nouns.append(preceding[-1] if preceding else None)

    # In "a runner behind a jogger runs ... while the jogger runs ...", the
    # nearest noun before the first speed is the object of the position
    # phrase, not the subject whose verb owns that speed.  Bind the two
    # clauses explicitly when a position phrase gives us both nouns.
    relation_clause = re.search(
        rf"\b(?P<subject>{_MOTION_TRAVELER})\b[^.!?;]*?\b(?P<relation>behind|ahead of|in front of)\b"
        rf"\s+(?:(?:the|a|an)\s+)?(?P<object>{_MOTION_TRAVELER})\b",
        text, re.I,
    )
    if relation_clause:
        relation_nouns = [
            index for index, noun in enumerate(nouns)
            if noun.start() >= relation_clause.start() and noun.end() <= relation_clause.end()
        ]
        if len(relation_nouns) >= 2:
            subject_index, object_index = relation_nouns[0], relation_nouns[-1]
            object_end = nouns[object_index].end()
            relative_speed_index = _motion_relative_object_speed_index(
                text, object_end, (first, second), relation_clause["subject"], relation_clause["object"],
            )
            if relative_speed_index is None and first.start() > relation_clause.end():
                return None
            else:
                for speed_index, speed in enumerate((first, second)):
                    if speed_index == relative_speed_index:
                        # A speed inside a relative clause belongs to its object:
                        # "behind a truck that drives 60 km/h".
                        speed_nouns[speed_index] = object_index
                    elif speed.start() > relation_clause.end():
                        # A later speed in the main clause belongs to the subject.
                        speed_nouns[speed_index] = subject_index
            trailing_index = subject_index if relation_clause["relation"].casefold() == "behind" else object_index
            relation_speeds = [index for index, noun_index in enumerate(speed_nouns) if noun_index == trailing_index]
            if len(relation_speeds) == 1:
                return relation_speeds[0] == 0

    def speed_owner(words: tuple[str, str]) -> list[str | None]:
        owners: list[str | None] = []
        for speed in (first, second):
            candidates = [
                match.group(0)
                for match in re.finditer(r"\b[a-z][a-z'-]*\b", text[:speed.start()], re.I)
                if match.group(0).casefold() in words
            ]
            owners.append(candidates[-1].casefold() if candidates else None)
        return owners

    # Explicit named or common-noun clauses such as "Alice is 5 km ahead of
    # Bob" provide a safer role binding than speed order.  The speed closest
    # to each named traveler owns that traveler's value.
    named_relation = re.search(
        r"\b(?P<subject>[a-z][a-z'-]*)\s+is\s+[^.!?;]*?\b"
        r"(?P<relation>behind|ahead of)\s+(?:the\s+)?(?P<object>[a-z][a-z'-]*)\b",
        text, re.I,
    )
    if named_relation:
        subject = named_relation["subject"].casefold()
        object_name = named_relation["object"].casefold()
        owners = speed_owner((subject, object_name))
        if subject in _MOTION_DETERMINERS or object_name in _MOTION_DETERMINERS:
            owners = [None, None]
        if owners[0] and owners[1] and owners[0] != owners[1]:
            trailing_name = subject if named_relation["relation"].casefold() == "behind" else object_name
            if trailing_name in owners:
                return owners.index(trailing_name) == 0

    # A relation-first clause ("Behind the van, 5 km back, a car ...") has
    # no traveler noun before the relation for role_noun to find.  Bind the
    # first traveler after the relation as the subject.
    relation_first = re.search(
        rf"\b(?P<relation>behind|ahead of)\s+(?:the\s+)?(?P<object>{_MOTION_TRAVELER})\b",
        text, re.I,
    )
    if relation_first:
        object_candidates = [
            index for index, noun in enumerate(nouns)
            if noun.group(0).casefold() == relation_first["object"].casefold()
            and noun.end() <= relation_first.end()
        ]
        subject_candidates = [
            index for index, noun in enumerate(nouns)
            if noun.start() >= relation_first.end()
        ]
        if object_candidates and subject_candidates:
            object_index = object_candidates[-1]
            subject_index = subject_candidates[0]
            object_speeds = [index for index, noun_index in enumerate(speed_nouns) if noun_index == object_index]
            subject_speeds = [index for index, noun_index in enumerate(speed_nouns) if noun_index == subject_index]
            if not object_speeds:
                object_speeds = [
                    index for index, noun_index in enumerate(speed_nouns)
                    if noun_index is not None and nouns[noun_index].group(0).casefold() == relation_first["object"].casefold()
                ]
            if not subject_speeds:
                subject_speeds = [
                    index for index, noun_index in enumerate(speed_nouns)
                    if noun_index is not None and nouns[noun_index].group(0).casefold() == nouns[subject_index].group(0).casefold()
                ]
            if not subject_speeds and first.start() > relation_first.end() and first.start() < second.start():
                subject_speeds = [0]
            if not object_speeds and second.start() > relation_first.end():
                object_speeds = [1]
            if len(object_speeds) == 1 and len(subject_speeds) == 1 and object_speeds != subject_speeds:
                trailing_speed = subject_speeds[0] if relation_first["relation"].casefold() == "behind" else object_speeds[0]
                return trailing_speed == 0

    # In a construction such as "30 km behind it a car drives ...", the
    # pronoun names the traveler already introduced and the traveler after
    # the relation is the subject of that relation.  The generic relation
    # scan below cannot tell those roles apart: it would bind the noun before
    # "behind" and invert the speeds.  Resolve only the unambiguous form and
    # otherwise leave the question for clarification.
    pronoun_relation = re.compile(
        rf"\b(?P<relation>behind|ahead of|in front of)\s+"
        rf"(?:it|her|him|them)\b",
        re.I,
    )
    for relation_match in pronoun_relation.finditer(text):
        before = [
            index for index, noun in enumerate(nouns)
            if noun.end() <= relation_match.start()
        ]
        after = [
            index for index, noun in enumerate(nouns)
            if noun.start() >= relation_match.end() and noun.end() <= second.end()
        ]
        if not before or not after:
            continue  # A subject before the pronoun is handled by role_noun.
        object_index = before[-1]
        subject_index = after[0]
        object_speeds = [index for index, noun_index in enumerate(speed_nouns) if noun_index == object_index]
        subject_speeds = [index for index, noun_index in enumerate(speed_nouns) if noun_index == subject_index]
        if len(object_speeds) != 1 or len(subject_speeds) != 1 or object_speeds == subject_speeds:
            return None
        # Only use the pronoun reading when the noun before the relation had
        # already been assigned its own speed.  In "The car, 30 km behind it,
        # drives ...", that noun is the subject, not the pronoun's referent.
        object_speed = object_speeds[0]
        if (first, second)[object_speed].start() >= relation_match.start():
            continue
        subject_speed = subject_speeds[0]
        if relation_match["relation"].casefold() == "behind":
            return subject_speed == 0
        return object_speed == 0

    def role_noun(relation: str) -> tuple[int, str] | None:
        for match in re.finditer(rf"\b{_MOTION_TRAVELER}\b[^.!?;]*?\b(?:{relation})\b", text, re.I):
            candidates = [index for index, noun in enumerate(nouns) if noun.start() >= match.start() and noun.end() <= match.end()]
            if candidates:
                index = candidates[-1]
                return index, nouns[index].group(0).casefold()
        return None

    trailing_noun = role_noun("behind")
    leading_noun = role_noun("ahead of|in front of")
    if trailing_noun is None and leading_noun is not None:
        matching = [index for index, noun_index in enumerate(speed_nouns) if noun_index == leading_noun[0]]
        if not matching:
            matching = [index for index, noun_index in enumerate(speed_nouns) if noun_index is not None and nouns[noun_index].group(0).casefold() == leading_noun[1]]
        if len(matching) == 1:
            return matching[0] == 1
    if trailing_noun is not None:
        matching = [index for index, noun_index in enumerate(speed_nouns) if noun_index == trailing_noun[0]]
        if not matching:
            matching = [index for index, noun_index in enumerate(speed_nouns) if noun_index is not None and nouns[noun_index].group(0).casefold() == trailing_noun[1]]
        if len(matching) == 1:
            return matching[0] == 0

    # Preserve explicit named-traveler wording where the relation is attached
    # to a name rather than to the generic noun.
    names_first = _MOTION_NAMED_TRAVELER.findall(text[:first.start()])
    names_second = _MOTION_NAMED_TRAVELER.findall(text[first.end():second.start()])
    if names_first and names_second and names_first[-1] != names_second[-1]:
        name_roles = {names_first[-1]: 0, names_second[-1]: 1}
        named_order = re.search(
            rf"\b(?P<subject>{'|'.join(re.escape(name) for name in name_roles)})\b"
            rf"(?:\s+{_MOTION_TRAVELER})?\s+(?:is|starts?|rides?)\s+[^.!?]*?"
            rf"\b(?P<relation>{_MOTION_POSITION})\b", text,
        )
        if named_order:
            return name_roles[named_order["subject"]] == (0 if named_order["relation"] == "behind" else 1)
    return None


def _motion_formalization(claim: str) -> dict[str, Any] | None:
    named_walkers = re.search(r"\b[a-z][a-z'-]*\s+and\s+[a-z][a-z'-]*\s+walk(?:s|ed)?\b", claim, re.I)
    if not (re.search(rf"\b{_MOTION_TRAVELER}\b", claim, re.I) or named_walkers) or not _MOTION_QUERY.search(claim):
        return None
    text = " ".join(claim.casefold().replace("’", "'").split())
    if re.search(r"\bcatch\s+(?:a|an)\s+(?:cold|break|fire|bus)\b", text):
        return _motion_review("I can check when two travelers meet or catch up, not an ordinary use of 'catch'.")
    if re.search(r"\b(?:cross(?:es|ing)?|intersect\w*|junction|degrees?|perpendicular)\b|°", text):
        return _motion_review("I can check two travelers on one straight route. Crossing routes need a different model.")
    if re.search(
        r"\b(?:later|earlier|head[- ]start|stagger\w*|delay\w*|first,? then|then (?:leaves?|starts?|departs?)"
        r"|(?:leaves?|starts?|departs?) first|different (?:start|departure) times|o'clock|noon|midnight)\b"
        r"|\d:\d|\d\s*[ap]\.?m\b|\bnot (?:start |leave |depart )?(?:together|at the same time)\b", text,
    ) or re.search(r"\b(?:after|before) (?!how\s+(?:long|many|much)\b|they meet\b|they catch up\b|starting\b)\w+", text):
        return _motion_review("The start times may differ. This calculation needs both travelers to start at the same time.")
    if re.search(
        r"\b(?:accelera\w*|decelera\w*|slows? down|speeds? up|stops?|variable speed|average speed"
        r"|changes? (?:from|speed|its speed|their speed))\b", text,
    ):
        return _motion_review("This calculation needs each traveler to keep a constant speed.")
    if re.search(r"\b(?:about|approximately|roughly|at least|at most)\s+(?:[0-9]|\.[0-9])|[~≈]\s*[0-9]", text):
        return _motion_review("Give exact speeds and an exact starting gap for this calculation.")
    names = set(_MOTION_NAMED_TRAVELER.findall(text))
    introductions = re.findall(rf"\b(?:a|an|another|the other) (?:{_MOTION_TRAVELER}\b|(?=leaves?\b))", text)
    if len(names) > 2 or len(introductions) > 2 or re.search(
        rf"\b(?:three|four|five|six|seven|eight|nine|ten|third|fourth|additional)\s+{_MOTION_TRAVELER}\b"
        rf"|\b(?:a|the) (?:second|third|fourth)\s+{_MOTION_TRAVELER}\b(?!\s+(?:behind|ahead of|in front of)\s+(?:her|him|them|it)\b)"
        rf"|\btwo {_MOTION_TRAVELER} (?:and|plus) (?:a|an|another) {_MOTION_TRAVELER}\b", text,
    ):
        return _motion_review("This calculation needs exactly two travelers.")
    quantities = list(_MOTION_QUANTITY.finditer(text))
    speeds = [match for match in quantities if match.lastgroup in _MOTION_UNITS]
    gaps = [match for match in quantities if match.lastgroup not in _MOTION_UNITS]
    if len(speeds) != 2 or len(gaps) != 1 or re.search(r"\d", _MOTION_QUANTITY.sub("", text)):
        return _motion_review("I need exactly two speeds and one stated starting gap, each with a supported unit.")
    first, second = speeds
    gap_token, = gaps
    if re.search(r"\bor\b", text[first.end():second.start()]):
        return _motion_review("Which speed belongs to each traveler? I need one exact speed for each.")
    speed_unit, distance_unit, time_unit = _MOTION_UNITS[first.lastgroup]
    if first.lastgroup != second.lastgroup or gap_token.lastgroup != distance_unit:
        return _motion_review("The speeds and gap use different units. Give them in matching units for this calculation.")
    numerals = [match["number"].replace("−", "-") for match in (first, second, gap_token)]
    if any(sum(digit.isdigit() for digit in token) > 18 for token in numerals):
        return _motion_review("Use at most 18 digits per speed or distance.")
    speed_first, speed_second, gap = map(Fraction, numerals)
    if min(speed_first, speed_second, gap) <= 0:
        return _motion_review("Both speeds and the starting gap must be positive.")
    if not re.search(rf"\b(?:apart|gap|separat\w*|opposite ends|between (?:them|(?:the )?(?:two )?{_MOTION_TRAVELER})|{_MOTION_POSITION})\b", text):
        return _motion_review("Which distance separates the two travelers when they start?")
    toward = _MOTION_TOWARD.search(text) or re.search(r"\bopposite ends\b", text)
    catch_up = re.search(rf"\b(?:same direction|same way|{_MOTION_PURSUIT})\b", text)
    two_departures = re.search(
        r"\b(?:leaves?|departs?|starts?)\s+.*\b(?:leaves?|departs?|starts?)\s+"
        r"|\b(?:leave|depart|start) (?:from )?(?:cities|stations|towns|opposite ends)\b", text,
    )
    meet_question = re.search(r"\b(?:when|where)\b[^?]*\b(?:meet|collide)\b", text)
    incompatible = re.search(
        r"\b(?:away from (?:each other|one another)|different (?:directions|routes|tracks)|whether|either"
        r"|(?:north|south|east|west)(?:bound|wards?)?|closest|farthest)\b", text,
    )
    uncertainty = re.search(
        r"\b(?:not|never|may|might|could|aren't|don't|won't|cannot|can't)\s+(?:be\s+)?"
        r"(?:mov\w*|travel\w*|head\w*|go\w*)\b", text,
    )
    if (toward and catch_up) or incompatible or uncertainty or ("opposite directions" in text and not toward):
        return _motion_review("Which single direction applies: toward each other, or both traveling in the same direction?")
    if not (toward or catch_up or (two_departures and meet_question)):
        return _motion_review("The direction is unclear. Do they move toward each other on one straight route, or is one following the other?")

    first_trails = None
    assumptions = ["Both travelers start at the same time and keep constant speeds on one straight route."]
    if catch_up:
        leader_question = re.search(
            rf"\b(?:when|where)\s+(?:does|will)\s+(?:the\s+)?(?P<actor>{_MOTION_TRAVELER})\s+"
            rf"(?:catch|overtake)\s+(?:the\s+)?(?P<target>{_MOTION_TRAVELER})\b",
            text,
        )
        leader_relation = re.search(
            rf"\b(?P<trailing>{_MOTION_TRAVELER})\b[^.!?;]*?\bbehind\b\s+(?:the\s+)?(?P<leading>{_MOTION_TRAVELER})\b",
            text,
        )
        if leader_question and leader_relation:
            if (
                leader_question["actor"] == leader_relation["leading"]
                and leader_question["target"] == leader_relation["trailing"]
            ):
                return _motion_review(
                    "The named traveler starts ahead, so this route does not compute that catch-up direction."
                )
        first_trails = _motion_trailing_traveler(text, first, second, speed_first, speed_second)
        if first_trails is None:
            return _motion_review("Which traveler starts behind? The two starting positions must be clear.")
        trailing = "first" if first_trails else "second"
        assumptions.append(f"They travel in the same direction, with the {trailing} traveler starting behind.")
        trailing_speed, leading_speed = (speed_first, speed_second) if first_trails else (speed_second, speed_first)
        closing = trailing_speed - leading_speed
        lhs, rhs, operation = trailing_speed, leading_speed, "-"
        reading = f"the {trailing} traveler starts behind and both move in the same direction"
    else:
        assumptions.append("They start at opposite ends of the stated gap and move toward each other.")
        closing = speed_first + speed_second
        lhs, rhs, operation = speed_first, speed_second, "+"
        reading = "the travelers move toward each other from opposite ends of the stated gap"

    def lean_number(value: Fraction) -> str:
        return str(value) if value.denominator == 1 else f"({value.numerator} / {value.denominator})"

    named_labels: list[str] = []
    named_relation = re.search(
        r"\b(?P<subject>[a-z][a-z'-]*)\s+is\s+[^.!?;]*?\b"
        r"(?P<relation>behind|ahead of)\s+(?:the\s+)?(?P<object>[a-z][a-z'-]*)\b",
        text, re.I,
    )
    if named_relation:
        names = (named_relation["subject"].casefold(), named_relation["object"].casefold())
        common_nouns = any(re.fullmatch(_MOTION_TRAVELER, name, re.I) for name in names)
        if not common_nouns:
            for speed in (first, second):
                occurrences = [
                    match.group(0).casefold()
                    for match in re.finditer(r"\b[a-z][a-z'-]*\b", text[:speed.start()], re.I)
                    if match.group(0).casefold() in names
                ]
                named_labels.append(occurrences[-1] if occurrences else "")
        if len(named_labels) != 2 or not all(named_labels) or named_labels[0] == named_labels[1]:
            named_labels = []

    traveler_nouns = list(re.finditer(rf"\b{_MOTION_TRAVELER}\b", text, re.I))
    owner_nouns: list[int | None] = []
    for speed in (first, second):
        preceding = [index for index, noun in enumerate(traveler_nouns) if noun.end() <= speed.start()]
        owner_nouns.append(preceding[-1] if preceding else None)
    relation_clause = re.search(
        rf"\b(?P<subject>{_MOTION_TRAVELER})\b[^.!?;]*?\b(?:behind|ahead of|in front of)\b"
        rf"\s+(?:(?:the|a|an)\s+)?(?P<object>{_MOTION_TRAVELER})\b",
        text, re.I,
    )
    if relation_clause:
        relation_nouns = [
            index for index, noun in enumerate(traveler_nouns)
            if noun.start() >= relation_clause.start() and noun.end() <= relation_clause.end()
        ]
        if len(relation_nouns) >= 2:
            subject_index, object_index = relation_nouns[0], relation_nouns[-1]
            object_end = traveler_nouns[object_index].end()
            relative_speed_index = _motion_relative_object_speed_index(
                text, object_end, (first, second), relation_clause["subject"], relation_clause["object"],
            )
            if relative_speed_index is None and first.start() > relation_clause.end():
                return _motion_review(
                    "I could not find the subject's speed after its own verb, so I did not assign these speeds."
                )
            else:
                for speed_index, speed in enumerate((first, second)):
                    if speed_index == relative_speed_index:
                        owner_nouns[speed_index] = object_index
                    elif speed.start() > relation_clause.end():
                        owner_nouns[speed_index] = subject_index
    relation_first = re.search(
        rf"\b(?:behind|ahead of|in front of)\s+(?:the\s+)?(?P<object>{_MOTION_TRAVELER})\b"
        rf"[^.!?;]*?\b(?P<subject>{_MOTION_TRAVELER})\b",
        text, re.I,
    )
    if relation_first and first.start() > relation_first.end():
        subject_candidates = [
            index for index, noun in enumerate(traveler_nouns)
            if noun.start() >= relation_first.end() and noun.end() <= first.start()
        ]
        object_candidates = [
            index for index, noun in enumerate(traveler_nouns)
            if noun.group(0).casefold() == relation_first["object"].casefold()
            and noun.end() <= relation_first.end()
        ]
        if subject_candidates and object_candidates:
            owner_nouns[0] = subject_candidates[0]
            owner_nouns[1] = object_candidates[-1]

    def traveler_label(speed: re.Match[str], fallback: str) -> str:
        speed_index = 0 if speed is first else 1
        owner_index = owner_nouns[speed_index]
        if owner_index is not None:
            return traveler_nouns[owner_index].group(0)
        preceding = [noun.group(0) for noun in re.finditer(rf"\b{_MOTION_TRAVELER}\b", text[:speed.start()], re.I)]
        return preceding[-1] if preceding else fallback

    first_label = named_labels[0] if named_labels else traveler_label(first, "first traveler")
    second_label = named_labels[1] if named_labels else traveler_label(second, "second traveler")
    use_named_labels = (
        first_label != second_label
        and bool(named_labels or re.search(rf"\b{_MOTION_POSITION}\b", text, re.I))
    )
    if use_named_labels:
        if named_labels:
            first_label = first_label[:1].upper() + first_label[1:]
            second_label = second_label[:1].upper() + second_label[1:]
        else:
            first_label = first_label if first_label.startswith("the ") else f"the {first_label}"
            second_label = second_label if second_label.startswith("the ") else f"the {second_label}"
    else:
        first_label, second_label = "the first traveler", "the second"

    lhs_typed = f"({lean_number(lhs).strip('()')} : ℚ)"
    time = gap / closing if closing > 0 else None
    result = {"closing_speed": str(closing), "time": None, "first_distance": None, "second_distance": None}
    if time is None:
        verdict = "MOTION_NO_MEETING"
        answer = (
            "The gap never closes, so they never meet. "
            + ("Both travelers have the same speed." if closing == 0 else "The traveler behind is slower.")
        )
        target = f"0 < ({lean_number(gap)} : ℚ) ∧ {lhs_typed} - {lean_number(rhs)} ≤ 0"
        steps = [f"The trailing speed minus the leading speed is {closing} {speed_unit}."]
    else:
        verdict = "MOTION_COMPUTED"
        first_distance, second_distance = speed_first * time, speed_second * time
        result.update(time=str(time), first_distance=str(first_distance), second_distance=str(second_distance))
        duration_unit = time_unit[:-1] if time == 1 and time_unit.endswith("s") else time_unit
        duration = f"{time} {duration_unit}"
        exact_minutes = time * 60
        details = []
        if time.denominator != 1:
            time_value = {"numerator": time.numerator, "denominator": time.denominator}
            if _is_terminating_fraction(time_value):
                details.append(f"{_decimal_display(time_value)} {time_unit}")
            if time_unit == "hours" and exact_minutes.denominator == 1:
                hours, minutes = divmod(exact_minutes.numerator, 60)
                details.append(f"{hours} h {minutes} min")
        if details:
            duration += f" ({', or '.join(details)})"
        answer = (
            f"They meet after {duration}. {first_label if named_labels else first_label.capitalize()} covers {first_distance} {distance_unit} "
            f"and {second_label} covers {second_distance} {distance_unit}. They meet {first_distance} {distance_unit} "
            f"from {first_label}'s start."
        )
        time_factor = lean_number(time)
        target = f"{lhs_typed} * {time_factor} {operation} {lean_number(rhs)} * {time_factor} = {lean_number(gap)}"
        steps = [
            f"The gap closes at {closing} {speed_unit}.",
            f"Time is the starting gap divided by the closing speed: {gap} ÷ {closing} = {duration}.",
            f"Multiply each speed by that time to get the two distances: {first_distance} and {second_distance} {distance_unit}.",
        ]

    inputs = {
        "mode": "catch_up" if catch_up else "toward_each_other",
        "speed_first": str(speed_first), "speed_second": str(speed_second), "gap": str(gap),
        "speed_unit": speed_unit, "distance_unit": distance_unit, "time_unit": time_unit,
        "first_trails": first_trails,
    }
    core = {
        "schema": MOTION_RECEIPT_SCHEMA, "case_id": "two-traveler-motion",
        "question": claim, "inputs": inputs, "result": result, "assumptions": assumptions,
        "verdict": verdict, "formal_target": target,
    }
    interpretation = f"I read this as both travelers starting at the same time and keeping constant speeds. In this reading, {reading}."
    return {
        "kind": "concrete", "formalization_status": "NATIVE_CHECKED", "deterministic_verdict": verdict,
        "native_case_id": core["case_id"], "native_verdict": verdict,
        "native_inputs": inputs, "native_result": result, "native_receipt": {**core, "receipt_sha256": _sha(core)},
        "domain": "exact rational speeds, times and distances", "assumptions": assumptions,
        "proposed_meaning": interpretation, "plain_answer": answer, "teaching": f"{interpretation} {answer}",
        "native_breakdown": [*(f"Assumption: {assumption}" for assumption in assumptions), *steps],
        "model_note": "The receipt checks the arithmetic under the stated reading. The Lean statement is a candidate.",
        "formal_target": target, "lean_source": f"import Mathlib\n\ntheorem mathcase_pipeline_claim : {target} := by\n  norm_num\n",
        "questions": ["Does this reading match the travelers' starting positions and directions?"],
    }


def replay_motion_receipt(packet: dict[str, Any]) -> dict[str, Any]:
    claim = _validate_text(packet.get("question"), name="question", limit=MAX_CLAIM_CHARS)
    formalization = _motion_formalization(claim)
    fresh = formalization.get("native_receipt") if formalization else None
    if fresh is None or _canonical(packet) != _canonical(fresh):
        raise _refusal("REPLAY_MISMATCH", "The saved motion receipt differs from exact recomputation.")
    return projection.envelope(
        {"verdict": "RECEIPT_VERIFIED", "case_id": fresh["case_id"], "receipt": fresh, "board_url": None},
        sources=["mathcase/connect/pipeline.py"],
    )


def _decode_claim(claim: str, *, legacy_motion: bool = False) -> dict[str, Any]:
    native = _decode_native_claim(claim)
    if native is not None:
        return native
    if not legacy_motion:
        motion = _motion_formalization(claim)
        if motion is not None:
            return motion
    claim_for_math = re.sub(r"(?<=\d),(?=\d)", "", claim)
    claim_for_math = _expand_magnitude_literals(claim_for_math)
    claim_for_math = _expand_mixed_numbers(_expand_power_words(claim_for_math))
    claim_for_math = re.sub(r"(?<=\d)\s*[x×]\s*(?=[+-]?\d)", "*", claim_for_math, flags=re.IGNORECASE)
    cleaned = re.sub(r"^\s*(?:what\s+is|show\s+that|prove\s+that|check\s+whether|is)\s+", "", claim_for_math, flags=re.IGNORECASE)
    # A few everyday spellings are safe aliases for the tiny arithmetic
    # grammar.  Anything outside these exact substitutions remains reviewable.
    cleaned = re.sub(r"\bmultiplied\s+by\b", "*", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\btimes\b", "*", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bplus\b", "+", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bminus\b", "-", cleaned, flags=re.IGNORECASE)
    # Parenthesize fraction operands so "1/2 divided by 1/4" means
    # (1/2)/(1/4), rather than the left-associative 1/2/1/4.
    _word_number = r"[+-]?(?:\d[\d,]*(?:\.\d+)?(?:\s*/\s*[+-]?\d[\d,]*(?:\.\d+)?)?|\.\d+)"
    cleaned = re.sub(
        rf"(?P<a>{_word_number})\s+divided\s+by\s+(?P<b>{_word_number})",
        r"(\g<a>) / (\g<b>)",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\bdivided\s+by\b", "/", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bequal\s+to\b", "=", cleaned, flags=re.IGNORECASE)
    match = _EQUALITY.fullmatch(cleaned)
    if not match:
        question = _EXPRESSION_QUESTION.fullmatch(claim_for_math)
        if question:
            expression = _safe_integer_expression(question.group("expr"))
            if expression is not None:
                match = _EQUALITY.fullmatch(f"{question.group('expr')} = {expression[1]}")
            elif any(symbol in question.group("expr") for symbol in ".-/"):
                try:
                    exact = decimal_arithmetic_v2._expression(question.group("expr"))
                except projection.ConnectRefusal:
                    exact = None
                if exact is not None:
                    match = _EQUALITY.fullmatch(
                        f"{question.group('expr')} = {exact.numerator}/{exact.denominator}"
                    )
    if match:
        candidate = f"{match.group('lhs')} = {match.group('rhs')}"
        # Keep the historical natural-number path byte-compatible, but route
        # decimals, fractions, negatives and division through the versioned
        # exact-rational checker so punctuation cannot silently change meaning.
        if any(symbol in candidate for symbol in ".-/"):
            return _native_formalization(
                claim,
                case_id="rational-arithmetic",
                inputs={"claim": candidate},
                meaning="Compare the two exact rational expressions in the question.",
                domain="exact rational arithmetic",
                assumptions=["Finite decimal literals are interpreted exactly, not as binary floating-point values."],
                target=candidate,
            ) or {
                "kind": "review",
                "formalization_status": "NEEDS_REVIEW",
                "deterministic_verdict": "NOT_INTERPRETED",
                "formal_target": "",
                "lean_source": "",
                "teaching": "The exact-rational check declined this notation; I left the original wording unchanged.",
                "questions": ["Rewrite the equality with supported finite rational notation."],
            }
    if not match:
        specific = _specific_unmatched_review(claim)
        if specific is not None:
            return specific
        return {
            "kind": "review",
            "formalization_status": "NEEDS_REVIEW",
            "deterministic_verdict": "NOT_INTERPRETED",
            "formal_target": "",
            "lean_source": "",
            "teaching": (
                "I could not identify the mathematical kind and exact result from this wording, so I did not run a checker."
            ),
            "questions": [
            "Which kind is this: arithmetic, geometry, probability, or something else?",
            "What inputs, domain, or assumptions should I use?",
            "What exact result should I check?",
            ],
        }
    left = _safe_integer_expression(match.group("lhs"))
    right = _safe_integer_expression(match.group("rhs"))
    if left is None or right is None:
        return {
            "kind": "review",
            "formalization_status": "NEEDS_REVIEW",
            "deterministic_verdict": "NOT_INTERPRETED",
            "formal_target": "",
            "lean_source": "",
            "teaching": (
                "I recognized an equality shape, but one side is outside the small exact arithmetic form. "
                "I left it unchanged rather than guessing what it means."
            ),
            "questions": ["Rewrite the claim with explicit definitions and assumptions."],
        }
    left_lean, left_value = left
    right_lean, right_value = right
    target = f"({left_lean} : Nat) = {right_lean}"
    verdict = "DETERMINISTIC_CHECKED_TRUE" if left_value == right_value else "DETERMINISTIC_CHECKED_FALSE"
    proof_hint = "norm_num" if verdict.endswith("TRUE") else "-- norm_num should reject this false target"
    source = f"{LEAN_IMPORT}\n\ntheorem mathcase_pipeline_claim : {target} := by\n  {proof_hint}\n"
    teaching = (
        f"I parsed both sides as natural-number arithmetic and evaluated them exactly: "
        f"left = {left_value}, right = {right_value}. "
        "That is an exact arithmetic result, not yet a Lean proof. "
        "The formal target is kept separately if you need a recorded proof."
    )
    native_claim = f"{match.group('lhs')} = {match.group('rhs')}"
    native_receipt = decimal_arithmetic_v2.check_arithmetic(native_claim)["data"]["receipt"]
    statement_check = _statement_check_for_native(
        claim=claim, case_id="rational-arithmetic", inputs={"claim": native_claim},
        receipt=native_receipt, target=target, domain="Nat",
        assumptions=["The numerals and operations use the small exact arithmetic grammar.", "No units or variables were supplied."],
        result={"left": native_receipt["left"], "right": native_receipt["right"]},
    )
    return {
        "kind": "arithmetic",
        "formalization_status": "READY_FOR_LEAN_CHECK",
        "deterministic_verdict": verdict,
        "formal_target": target,
        "lean_source": source,
        "native_case_id": "rational-arithmetic",
        "native_inputs": {"claim": native_claim},
        "native_result": {"left": native_receipt["left"], "right": native_receipt["right"]},
        "native_receipt": native_receipt,
        "plain_answer": _plain_answer_for_native(claim, "rational-arithmetic", {"claim": native_claim}, native_receipt),
        "statement_check": statement_check,
        "teaching": teaching,
        "questions": [
            "Does the natural-number interpretation match what you meant?",
            "If you need a kernel proof, attach a recorded Lean receipt for this exact target.",
        ],
    }


def _receipt(state: dict[str, Any], *, profile: str | None = None) -> dict[str, Any]:
    profile = profile or state.get(_RECEIPT_PROFILE_KEY, "canonical")
    core = {
        "schema": SCHEMA,
        "pipeline_id": state["pipeline_id"],
        "iteration": state["iteration"],
        "claim_sha256": _sha(state["claim"]),
        "status": state["status"],
        "formalization_status": state["formalization"]["formalization_status"],
        "deterministic_verdict": state["formalization"]["deterministic_verdict"],
    }
    if state["formalization"]["formal_target"]:
        core["formal_target_sha256"] = _sha(state["formalization"]["formal_target"])
        core["lean_source_sha256"] = _sha(state["formalization"]["lean_source"])
    native_receipt = state["formalization"].get("native_receipt")
    if native_receipt and profile not in {
        HOSTED_V15_RECEIPT_PROFILE,
        LEGACY_CANONICAL_RECEIPT_PROFILE,
    }:
        core["native_case_id"] = state["formalization"].get("native_case_id")
        core["native_verdict"] = state["formalization"].get(
            "native_verdict", state["formalization"].get("deterministic_verdict")
        )
        core["native_receipt_sha256"] = native_receipt.get("receipt_sha256")
    if state.get("selected_case"):
        core["selected_case_id"] = state["selected_case"]["case_id"]
        core["selected_case_availability"] = state["selected_case"]["availability"]
    clarification = state["formalization"].get("clarification")
    if clarification is not None:
        core["clarification_sha256"] = _sha(clarification)
    suggestions = state["formalization"].get("case_suggestions", [])
    if suggestions:
        core["case_suggestions_sha256"] = _sha(suggestions)
    suggestion_status = state["formalization"].get("case_suggestion_status")
    if suggestion_status and (profile != HOSTED_V15_RECEIPT_PROFILE or suggestion_status != "NOT_REQUESTED"):
        core["case_suggestion_status"] = state["formalization"]["case_suggestion_status"]
        core["case_suggestion_explanation_sha256"] = _sha(
            state["formalization"].get("case_suggestion_explanation", "")
        )
    if state["formalization"].get("evidence_status") == "INVALIDATED":
        core["evidence_status"] = "INVALIDATED"
        core["evidence_invalidated_sha256"] = _sha(
            state["formalization"].get("evidence_invalidated", {})
        )
    guided_session = state.get("guided_session")
    if isinstance(guided_session, dict):
        core["guided_session_sha256"] = _sha(guided_session)
    return {**core, "receipt_sha256": hashlib.sha256(_canonical(core)).hexdigest()}


def _board_url(state: dict[str, Any]) -> str:
    # The board takes only the claim from a link and runs it again. The complete
    # teaching plan and session history stay in the MCP response.
    formalization = state["formalization"]
    board_fields = (
        "formalization_status", "deterministic_verdict", "formal_target", "lean_source", "teaching", "questions",
        "proposed_meaning", "assumptions", "domain", "exact_target", "clarification_required",
        "case_suggestions", "case_suggestion_status", "case_suggestion_explanation",
        "explore_url", "explore_label",
        "evidence_status", "evidence_invalidated", "native_case_id", "native_inputs", "native_result", "plain_answer",
        "native_receipt", "statement_check",
    )
    compact = {
        "pipeline_id": state["pipeline_id"],
        "claim": state["claim"],
        "formalization": {key: formalization[key] for key in board_fields if key in formalization},
    }
    shared = compact["formalization"]
    check = shared.get("statement_check")
    if isinstance(check, dict) and check.get("assumptions") == shared.get("assumptions"):
        # The same sentences are already in the token once.
        shared["statement_check"] = {key: value for key, value in check.items() if key != "assumptions"}
    selected = state.get("selected_case")
    if selected:
        # Share only the registry identity and availability. The browser can
        # rehydrate the bounded card from its pinned case index; package
        # inputs, receipts, notes and private paths never enter the URL.
        compact["selected_case"] = {
            "case_id": selected["case_id"],
            "availability": selected["availability"],
        }
    token = base64.urlsafe_b64encode(_canonical(compact)).rstrip(b"=").decode("ascii")
    if len(token) <= 7_000:
        return f"{BOARD_URL}#pipeline={token}"
    # Too big to carry whole: the question-only link, which is all the board reads.
    return projection.claim_share_url(BOARD_URL, state["claim"]) or BOARD_URL


def _bounded_check_projection(claim: str) -> dict[str, Any] | None:
    """Expose an exact equality check without changing stored pipeline state."""
    from mathcase.connect import catalog

    if not catalog._closed_numeric_equality(claim):
        return None
    try:
        checked = catalog.check_case(catalog.ARITHMETIC, {"claim": claim})["data"]
    except projection.ConnectRefusal as error:
        return {"case_id": "rational-arithmetic", "status": "INPUT_REFUSED", **error.as_dict()}
    receipt = checked["receipt"]
    return {
        "case_id": "rational-arithmetic",
        "status": "EXACT_RATIONAL_EQUALITY_CHECKED",
        "verdict": checked["verdict"],
        "explanation": (
            f"Exact rational comparison: left = {receipt['left']}, right = {receipt['right']}. "
            "This receipt checks only the stated equality; it is not a Lean proof."
        ),
        "receipt": receipt,
    }


def _question_guidance_projection(claim: str) -> dict[str, Any]:
    """Project bounded discovery guidance without storing it in checkpoint v1."""
    from mathcase.connect import catalog

    try:
        data = catalog.find_case(claim)["data"]
    except projection.ConnectRefusal:
        return {
            "discovery_tool": "mathcase_find_case",
            "status": "QUESTION_OUTSIDE_DISCOVERY_LIMIT",
            "next_step": "Use mathcase_find_case with a focused question of at most 500 characters; no check ran.",
            "matches": [],
        }
    matches = []
    for row in data.get("matches", []):
        if not isinstance(row, dict):
            continue
        matches.append({
            key: row[key]
            for key in ("case_id", "title", "availability", "tool", "reason", "routing_note")
            if key in row
        })
    reason = data.get("question_routing", {})
    if reason:
        return {
            "discovery_tool": "mathcase_find_case",
            "status": reason["reason_code"],
            "next_step": reason["next_step"],
            "matches": matches,
        }
    return {
        "discovery_tool": "mathcase_find_case",
        "status": "CANDIDATE_ROUTES_FOUND" if matches else "NO_TYPED_MATCH",
        "next_step": (
            "Review the listed evidence, assumptions and availability before choosing a check. No check ran."
            if matches
            else "Clarify the variables, domain and exact requested conclusion; no check ran."
        ),
        "matches": matches,
    }


def _public_state(state: dict[str, Any]) -> dict[str, Any]:
    state["receipt"] = _receipt(state)
    checkpoint = _checkpoint(state)
    if len(state["events"]) <= MAX_TRANSITIONS:
        available_actions = [
            action for action in _ACTIONS
            if guided_actions_enabled() or not action.startswith("guided_")
        ]
        # A new legacy-guided session starts with one honest next step.  Once
        # pose has been recorded, the guided loop supplies exactly the next
        # ordered action; advertising all seven at intake invited callers to
        # skip the saved-session contract.
        if guided_actions_enabled() and not isinstance(state.get("guided_session"), dict):
            available_actions = [action for action in available_actions if not action.startswith("guided_")]
            available_actions.append("guided_pose")
    else:
        available_actions = []
    result = {
        "pipeline": {key: value for key, value in state.items() if key not in {_RECEIPT_PROFILE_KEY, _LEGACY_MOTION_KEY}},
        "claim_tree": _claim_tree(state),
        "checkpoint": checkpoint,
        "next_actions": (
            [] if isinstance(state.get("guided_session"), dict) and state["guided_session"].get("status") == "FINISHED"
            else [f"guided_{state['guided_session']['next_step']}"]
            if isinstance(state.get("guided_session"), dict) and state["guided_session"].get("next_step")
            else available_actions
        ),
        "cost_policy": {
            "provider_calls": 0,
            "paid_credits_used": 0,
            "network_calls": 0,
        },
        "board_url": _board_url(state),
        "role_event_summary": _role_event_summary(state),
    }
    bounded_check = (
        None
        if state["formalization"].get("clarification")
        else _bounded_check_projection(state["claim"])
    )
    if bounded_check is not None:
        result["bounded_check"] = bounded_check
    if not state["formalization"].get("clarification"):
        result["question_guidance"] = _question_guidance_projection(state["claim"])
    if state["status"] == "EXPLANATION_READY":
        result["explanation_evidence"] = projection.pipeline_explanation(result)
    return result


def _claim_tree(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Project a small, portable claim tree from the event history."""
    formalization = state["formalization"]
    nodes: list[dict[str, Any]] = [
        {
            "id": "original-question",
            "kind": "root",
            "statement": state["events"][0]["claim"],
            "status": "CAPTURED",
            "evidence": {"claim_sha256": state["events"][0]["claim_sha256"]},
        },
        {
            "id": f"interpretation-{state['iteration']}",
            "kind": "interpretation",
            "statement": formalization.get("exact_target") or formalization.get("proposed_meaning", ""),
            "status": (
                "CLARIFIED"
                if formalization.get("clarification_status") == "RECORDED"
                else "NEEDS_CLARIFICATION"
                if formalization.get("clarification_required")
                else "PROPOSED"
            ),
            "domain": formalization.get("domain", "unspecified"),
            "assumptions": list(formalization.get("assumptions", [])),
            "evidence": {
                "formalization_status": formalization.get("formalization_status"),
                "deterministic_verdict": formalization.get("deterministic_verdict"),
                "evidence_status": formalization.get("evidence_status", "CURRENT"),
                "statement_check_status": formalization.get("statement_check", {}).get("status")
                if isinstance(formalization.get("statement_check"), dict) else None,
                "clarification_sha256": _sha(formalization["clarification"])
                if formalization.get("clarification") is not None else None,
            },
        },
    ]
    statement_check = formalization.get("statement_check")
    if isinstance(statement_check, dict):
        nodes.append({
            "id": f"statement-check-{state['iteration']}",
            "kind": "statement-check",
            "statement": (
                "Typed positive and changed controls passed; a person still needs to review whether the formal statement matches the words."
                if statement_check.get("control_status") == "PASS_TRUE_AND_FALSE" else
                "The formal statement remains meaning-review work; no safe changed-input control is available for this route."
            ),
            "status": statement_check.get("status", "MEANING_REVIEW_REQUIRED"),
            "evidence": {
                "record_sha256": statement_check.get("record_sha256"),
                "control_status": statement_check.get("control_status"),
                "human_review": statement_check.get("review", {}).get("human")
                if isinstance(statement_check.get("review"), dict) else "PENDING",
            },
        })
    suggestions = formalization.get("case_suggestions", [])
    if suggestions:
        nodes.append(
            {
                "id": f"case-suggestions-{state['iteration']}",
                "kind": "case-suggestions",
                "statement": "Review bounded catalog suggestions before selecting a checker.",
                "status": "CASE_OPTIONS_PROPOSED",
                "evidence": {
                    "case_ids": [item.get("case_id") for item in suggestions],
                    "suggestions_sha256": _sha(suggestions),
                },
            }
        )
    elif formalization.get("case_suggestion_status") == "NO_MATCH":
        explanation = formalization.get("case_suggestion_explanation", "No bounded catalog case matched.")
        nodes.append(
            {
                "id": f"case-suggestions-{state['iteration']}",
                "kind": "case-suggestions",
                "statement": explanation,
                "status": "CASE_OPTIONS_EMPTY",
                "evidence": {
                    "suggestion_status": "NO_MATCH",
                    "suggestion_explanation_sha256": _sha(explanation),
                },
            }
        )
    if state.get("selected_case"):
        selected = state["selected_case"]
        nodes.append({
            "id": f"case-selection-{state['iteration']}",
            "kind": "case-selection",
            "statement": f"Route this question through {selected['title']}.",
            "status": (
                "CASE_ACCEPTED"
                if state.get("status", "").startswith("CASE_ACCEPTED")
                else "CASE_SELECTED"
            ),
            "evidence": {
                "case_id": selected["case_id"],
                "availability": selected["availability"],
                "path": selected["path"],
            },
        })
    reuse_index = 0
    result_index = 0
    issue_index = 0
    result_status_by_sha = {
        item.get("sha256"): item.get("status", "USER_RESULT_ATTACHED")
        for item in state.get("results", [])
        if item.get("sha256")
    }
    for event in state["events"][1:]:
        if event["type"] == "reuse_checked_step":
            reuse = event.get("reuse", {})
            mode = reuse.get("reuse_mode", "legacy")
            status = (
                "REUSED_CHECKED_RECEIPT"
                if mode == "verified_receipt"
                else "REFERENCE_ONLY_NOT_REPLAYED"
                if mode == "reference_only"
                else "REUSED_USER_SUPPLIED_EVIDENCE"
            )
            nodes.append({
                "id": f"reused-step-{reuse_index}",
                "kind": "reused-step",
                "statement": (
                    f"Reuse checked step {reuse.get('step_id', '')} from {reuse.get('source_case', '')}; "
                    "the receipt is replayed, but applicability to this claim remains open."
                    if mode == "verified_receipt" else
                    f"Reference step {reuse.get('step_id', '')} from {reuse.get('source_case', '')}; "
                    "the digest is retained without treating it as verified evidence."
                    if mode == "reference_only" else
                    f"Reuse checked step {reuse.get('step_id', '')} from {reuse.get('source_case', '')}."
                ),
                "status": status,
                "evidence": {
                    "source_case": reuse.get("source_case"),
                    "step_id": reuse.get("step_id"),
                    "source_receipt_sha256": reuse.get("source_receipt_sha256"),
                    "source_target": reuse.get("source_target"),
                    "source_target_sha256": reuse.get("source_target_sha256"),
                    "reuse_mode": mode,
                    "replay_status": reuse.get("replay_status"),
                },
            })
            reuse_index += 1
        elif event["type"] == "add_result":
            result_status = result_status_by_sha.get(
                event.get("note_sha256"), "USER_RESULT_ATTACHED"
            )
            if (
                result_status == "USER_RESULT_ATTACHED"
                and formalization.get("evidence_status") == "INVALIDATED"
            ):
                result_status = "STALE_AFTER_CLARIFICATION"
            nodes.append({
                "id": f"result-{result_index}",
                "kind": "observation",
                "statement": event.get("note", ""),
                "status": result_status,
                "evidence": {
                    "note_sha256": event.get("note_sha256"),
                    "evidence_status": formalization.get("evidence_status", "CURRENT"),
                    "evidence_invalidated": formalization.get("evidence_invalidated"),
                },
            })
            result_index += 1
        elif event["type"] == "report_issue":
            nodes.append({
                "id": f"issue-{issue_index}",
                "kind": "debug",
                "statement": event.get("note", ""),
                "status": "DEBUG_REVIEW",
                "evidence": {"note_sha256": event.get("note_sha256")},
            })
            issue_index += 1
    return nodes


def _envelope(state: dict[str, Any]) -> dict[str, Any]:
    return projection.envelope(
        _public_state(state),
        sources=[SOURCE_URL],
        untrusted=["pipeline.claim", "pipeline.events", "pipeline.formalization.lean_source", "checkpoint"],
    )


def _initial_state(pipeline_id: str, claim: str, title: str, *, legacy_motion: bool = False) -> dict[str, Any]:
    claim = _validate_text(claim, name="claim", limit=MAX_CLAIM_CHARS)
    if title:
        title = _validate_text(title, name="title", limit=200)
    formalization = _decorate(claim, _decode_claim(claim, legacy_motion=legacy_motion))
    return {
        **({_LEGACY_MOTION_KEY: True} if legacy_motion else {}),
        "schema": SCHEMA,
        "pipeline_id": pipeline_id,
        "title": title or "MathCase pipeline",
        "claim": claim,
        "iteration": 0,
        "status": (
            "READY_FOR_LEAN_CHECK"
            if formalization["kind"] == "arithmetic"
            else "NATIVE_CHECKED"
            if formalization["kind"] == "concrete"
            else "NEEDS_FORMALIZATION_REVIEW"
        ),
        "formalization": formalization,
        "events": [
            {
                "type": "intake",
                "role": "user",
                "iteration": 0,
                "claim": claim,
                "claim_sha256": _sha(claim),
            }
        ],
        "issues": [],
        "results": [],
        "selected_case": None,
        "guided_session": None,
        "receipt": None,
    }


def _invalidate_semantic_evidence(state: dict[str, Any], event: dict[str, Any], reason: str) -> None:
    """Clear results that depended on an interpretation which just changed.

    The original question and event history remain intact.  The current
    formalization must not continue to display a verdict, Lean source, or
    selected checker that was computed for a different meaning or target.
    """
    formalization = state["formalization"]
    fields = [
        name
        for name in (
            "deterministic_verdict", "native_verdict", "formal_target", "lean_source", "native_case_id",
            "native_inputs", "native_result", "native_receipt", "statement_check",
        )
        if formalization.get(name)
        and not (name == "deterministic_verdict" and formalization.get(name) == "NOT_INTERPRETED")
    ]
    selected = state.get("selected_case")
    if selected is not None:
        fields.append("selected_case")
    stale_results = sum(1 for item in state.get("results", []) if item.get("status") != "STALE_AFTER_CLARIFICATION")
    if stale_results:
        fields.append("results")
        for item in state["results"]:
            item["status"] = "STALE_AFTER_CLARIFICATION"
    if not fields:
        return
    formalization["deterministic_verdict"] = "NOT_INTERPRETED"
    formalization["formal_target"] = ""
    formalization["lean_source"] = ""
    for name in ("native_verdict", "native_case_id", "native_inputs", "native_result", "native_receipt", "plain_answer", "statement_check"):
        formalization.pop(name, None)
    formalization["evidence_status"] = "INVALIDATED"
    formalization["evidence_invalidated"] = {
        "reason": reason,
        "fields": fields,
        "stale_result_count": stale_results,
    }
    state["selected_case"] = None
    event["invalidated_evidence"] = formalization["evidence_invalidated"]


def _apply_action(
    state: dict[str, Any],
    action: str,
    note: str = "",
    revision: str = "",
    *,
    legacy_reuse: bool = False,
    role: str = "user",
) -> None:
    if len(state["events"]) > MAX_TRANSITIONS:
        raise _refusal("PIPELINE_HISTORY_LIMIT", f"Each pipeline supports up to {MAX_TRANSITIONS} transitions.")
    if action not in _ACTIONS:
        raise _refusal("PIPELINE_ACTION_INVALID", f"Choose one of: {', '.join(_ACTIONS)}.")
    if action.startswith("guided_") and not guided_actions_enabled():
        raise _refusal("GUIDED_ACTIONS_DISABLED", "Guided actions are not enabled on this hosted profile.")
    if note:
        note = _validate_text(note, name="note", limit=MAX_EVENT_CHARS)
    if revision:
        revision = _validate_text(revision, name="revision", limit=MAX_CLAIM_CHARS)
    event: dict[str, Any] = {
        "type": action,
        "role": _normalize_role(role),
        "iteration": state["iteration"],
    }
    if note:
        event["note"] = note
        event["note_sha256"] = _sha(note)
    if action == "revise_claim":
        if not revision:
            raise _refusal("PIPELINE_REVISION_REQUIRED", "Provide revision text when revising a claim.")
        state["iteration"] += 1
        state["claim"] = revision
        state["formalization"] = _decorate(revision, _decode_claim(revision, legacy_motion=state.get(_LEGACY_MOTION_KEY, False)))
        state["selected_case"] = None
        for item in state.get("results", []):
            item["status"] = "STALE_AFTER_REVISION"
        state["status"] = (
            "READY_FOR_LEAN_CHECK"
            if state["formalization"]["kind"] == "arithmetic"
            else "NATIVE_CHECKED"
            if state["formalization"]["kind"] == "concrete"
            else "NEEDS_FORMALIZATION_REVIEW"
        )
        event["iteration"] = state["iteration"]
        event["claim"] = revision
        event["claim_sha256"] = _sha(revision)
    elif action == "accept_formalization":
        if state["formalization"]["formalization_status"] not in {"READY_FOR_LEAN_CHECK", "NATIVE_CHECKED"}:
            raise _refusal("PIPELINE_FORMALIZATION_UNAVAILABLE", "There is no conservative formalization to accept yet.")
        state["status"] = "FORMALIZATION_ACCEPTED"
    elif action == "run_check":
        if state["formalization"].get("kind") == "concrete" and state["formalization"].get("native_receipt"):
            state["status"] = "NATIVE_CHECK_RECORDED"
            native_receipt = state["formalization"].get("native_receipt", {})
            event["checker_verdict"] = state["formalization"].get(
                "native_verdict", native_receipt.get("verdict", "NOT_RUN")
            )
            if native_receipt.get("receipt_sha256"):
                event["checker_receipt_sha256"] = native_receipt["receipt_sha256"]
            event["check_boundary"] = "The typed connector ran locally and attached a receipt that can be checked again; MCP started no Lean process and called no AI service."
            state["events"].append(event)
            return
        if not state["formalization"].get("formal_target"):
            raise _refusal(
                "PIPELINE_FORMALIZATION_UNAVAILABLE",
                "Clarification changed the proposed meaning or target; review it before running a checker.",
            )
        state["status"] = "CHECK_READY_LOCAL_ONLY" if state["formalization"]["kind"] == "arithmetic" else "NEEDS_FORMALIZATION_REVIEW"
        event["checker_verdict"] = "NOT_RUN"
        event["check_boundary"] = "The local arithmetic interpretation ran; MCP started no Lean process and called no AI service."
    elif action == "add_result":
        if not note:
            raise _refusal("PIPELINE_RESULT_REQUIRED", "Provide a short result or observation in note.")
        state["results"].append({"text": note, "sha256": _sha(note), "iteration": state["iteration"]})
        state["status"] = "USER_RESULT_ATTACHED"
    elif action == "report_issue":
        if not note:
            raise _refusal("PIPELINE_ISSUE_REQUIRED", "Describe the issue in note.")
        state["issues"].append({"text": note, "sha256": _sha(note), "iteration": state["iteration"]})
        state["status"] = "DEBUG_REVIEW"
    elif action == "request_explanation":
        state["status"] = "EXPLANATION_READY"
    elif action == "clarify_claim":
        try:
            clarification = json.loads(note)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise _refusal(
                "PIPELINE_CLARIFICATION_INVALID",
                "Clarification must be JSON with meaning, domain and assumptions.",
            ) from exc
        if not isinstance(clarification, dict):
            raise _refusal("PIPELINE_CLARIFICATION_INVALID", "Clarification must be a JSON object.")
        allowed = {"meaning", "domain", "assumptions", "exact_target"}
        if not set(clarification) <= allowed or not {"meaning", "domain", "assumptions"} <= set(clarification):
            raise _refusal(
                "PIPELINE_CLARIFICATION_INVALID",
                "Clarification requires meaning, domain and assumptions; exact_target is optional.",
            )
        meaning = _validate_text(clarification["meaning"], name="meaning", limit=1_000)
        domain = _validate_text(clarification["domain"], name="domain", limit=160)
        assumptions = clarification["assumptions"]
        if not isinstance(assumptions, list) or len(assumptions) > 12:
            raise _refusal("PIPELINE_CLARIFICATION_INVALID", "assumptions must be a list of at most 12 text items.")
        normalized_assumptions = [
            _validate_text(item, name="assumption", limit=500) for item in assumptions
        ]
        exact_target = clarification.get("exact_target", "")
        if not isinstance(exact_target, str):
            raise _refusal("PIPELINE_CLARIFICATION_INVALID", "exact_target must be text when supplied.")
        exact_target = exact_target.strip()
        if len(exact_target) > 2_000:
            raise _refusal("PIPELINE_CLARIFICATION_INVALID", "exact_target is limited to 2,000 characters.")
        normalized = {
            "meaning": meaning,
            "domain": domain,
            "assumptions": normalized_assumptions,
            "exact_target": exact_target,
        }
        suggestions = _suggest_cases(state["claim"], normalized)
        suggestion_status, suggestion_explanation = _case_suggestion_explanation(suggestions)
        formalization = state["formalization"]
        _invalidate_semantic_evidence(
            state,
            event,
            "Clarification may change the meaning, domain, assumptions or exact target.",
        )
        formalization = state["formalization"]
        formalization["clarification"] = normalized
        formalization["clarification_status"] = "RECORDED"
        formalization["proposed_meaning"] = meaning
        formalization["domain"] = domain
        formalization["assumptions"] = normalized_assumptions
        formalization["exact_target"] = exact_target
        formalization["case_suggestions"] = suggestions
        formalization["case_suggestion_status"] = suggestion_status
        formalization["case_suggestion_explanation"] = suggestion_explanation
        formalization["clarification_required"] = False
        formalization["formalization_status"] = "PROPOSED_TARGET_REVIEW" if exact_target else "CLARIFICATION_RECORDED"
        formalization["statement_check"] = _statement_check_pending(
            claim=state["claim"], target=exact_target, domain=domain,
            assumptions=normalized_assumptions,
            reason=(
                "Review the proposed formal target against the original words before selecting a checker."
                if exact_target else
                "No exact target has been selected, so a meaning control cannot run yet."
            ),
        )
        formalization["breakdown"] = list(formalization.get("breakdown", []))
        if len(formalization["breakdown"]) >= 5:
            formalization["breakdown"][3] = (
                "Review the user-supplied exact target against the original wording"
                if exact_target else "Choose an exact proposition after recording the clarification"
            )
            formalization["breakdown"][4] = (
                "Choose a recorded checker and save its receipt"
                if exact_target else "Choose an exact proposition before running Lean"
            )
        if exact_target:
            formalization["teaching"] = (
                "I recorded your meaning, domain and assumptions and kept your exact target as a proposal. "
                "MathCase has not proved that target; review it against the original wording, then choose a "
                "recorded checker or proof source."
            )
            formalization["questions"] = [
                "Does this exact target faithfully express the clarified question?",
                "Which recorded checker or proof source should test it?",
            ]
            state["status"] = "FORMALIZATION_PROPOSED"
        else:
            formalization["teaching"] = (
                "I recorded your meaning, domain and assumptions without inventing an exact target. "
                "Choose the conclusion that should be checked before asking for a proof or calculation."
            )
            formalization["questions"] = [
                "What exact conclusion should the selected checker or Lean proposition test?",
            ]
            state["status"] = "CLARIFICATION_RECORDED"
        if suggestions:
            count = len(suggestions)
            formalization["teaching"] += (
                f" I found {count} bounded catalog suggestion{'s' if count != 1 else ''}; "
                "review the scope before selecting one."
            )
            formalization["questions"].append(
                "Does one of the suggested bounded cases match your clarified question?"
            )
        else:
            formalization["teaching"] += " " + suggestion_explanation
            formalization["questions"].append(
                "Would you like to revise the assumptions or provide a checker for this question?"
            )
        event["clarification"] = normalized
        if suggestions:
            event["case_suggestions"] = suggestions
    elif action == "select_case":
        selected = _select_case(note)
        state["selected_case"] = selected
        state["status"] = "CASE_SELECTED_LIVE" if selected["availability"] == "live" else "CASE_SELECTED_REVIEW"
        event["case"] = selected
    elif action == "accept_case":
        selected = _accept_suggested_case(state, note)
        state["selected_case"] = selected
        state["status"] = "CASE_ACCEPTED_LIVE" if selected["availability"] == "live" else "CASE_ACCEPTED_REVIEW"
        event["case"] = selected
        event["selection_mode"] = "sole_suggestion" if not note else "named_suggestion"
    elif action.startswith("guided_"):
        step = action.removeprefix("guided_")
        session, record = guided_loop.apply_step(
            state.get("guided_session"), state["claim"], step, note,
        )
        state["guided_session"] = session
        state["status"] = "GUIDED_FINISHED" if session["status"] == "FINISHED" else f"GUIDED_{session['next_step'].upper()}"
        event["guided_step"] = step
        event["guided_record"] = record
        event["guided_session_sha256"] = _sha(session)
    elif action == "reuse_checked_step":
        if not note:
            raise _refusal("PIPELINE_REUSE_REQUIRED", "Supply a JSON note with source_case, step_id and source_receipt_sha256.")
        try:
            reuse = json.loads(note)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise _refusal("PIPELINE_REUSE_INVALID", "The reuse note must be a JSON object.") from exc
        base_keys = {"source_case", "step_id", "source_receipt_sha256"}
        allowed_keys = base_keys | {"source_receipt", "source_target", "source_target_sha256"}
        if not isinstance(reuse, dict) or not base_keys <= set(reuse) or not set(reuse) <= allowed_keys:
            raise _refusal(
                "PIPELINE_REUSE_INVALID",
                "Reuse requires source_case, step_id and source_receipt_sha256; verified reuse also requires source_receipt, source_target and source_target_sha256.",
            )
        for key in ("source_case", "step_id"):
            if not isinstance(reuse[key], str) or not reuse[key].strip() or len(reuse[key]) > 200:
                raise _refusal("PIPELINE_REUSE_INVALID", f"{key} must be non-empty text up to 200 characters.")
        if not isinstance(reuse["source_receipt_sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", reuse["source_receipt_sha256"]):
            raise _refusal("PIPELINE_REUSE_INVALID", "source_receipt_sha256 must be a lowercase SHA-256 digest.")
        has_receipt = "source_receipt" in reuse
        if not has_receipt:
            # Old checkpoint packets had only a digest.  Their bytes remain
            # reopenable through this explicit compatibility path, but a new
            # action never turns that reference into STEP_REUSED evidence.
            if legacy_reuse:
                event["reuse"] = reuse
                state["status"] = "STEP_REUSED"
            else:
                source_receipt = _source_pipeline_receipt(reuse["source_case"])
                if source_receipt.get("receipt_sha256") != reuse["source_receipt_sha256"]:
                    raise _refusal(
                        "PIPELINE_REUSE_RECEIPT_MISMATCH",
                        "The digest-only reference does not match the available source receipt.",
                    )
                event["reuse"] = {
                    **reuse,
                    "reuse_mode": "reference_only",
                    "replay_status": "REFERENCE_ONLY_NOT_REPLAYED",
                }
                state["status"] = "STEP_REFERENCE_ONLY"
        else:
            required_verified = {"source_receipt", "source_target", "source_target_sha256"}
            if not required_verified <= set(reuse):
                raise _refusal(
                    "PIPELINE_REUSE_INVALID",
                    "Verified reuse requires source_receipt, source_target and source_target_sha256.",
                )
            target = reuse["source_target"]
            target_digest = reuse["source_target_sha256"]
            if not isinstance(target, str) or not target.strip() or len(target) > MAX_CLAIM_CHARS:
                raise _refusal("PIPELINE_REUSE_TARGET_INVALID", "source_target must be non-empty text up to 4,000 characters.")
            if not isinstance(target_digest, str) or not re.fullmatch(r"[a-f0-9]{64}", target_digest):
                raise _refusal("PIPELINE_REUSE_TARGET_INVALID", "source_target_sha256 must be a lowercase SHA-256 digest.")
            if _sha(target) != target_digest:
                raise _refusal("PIPELINE_REUSE_TARGET_MISMATCH", "source_target_sha256 does not match source_target.")
            replayed, receipt_target = _replay_reuse_receipt(reuse["source_receipt"])
            if receipt_target != target.strip():
                raise _refusal(
                    "PIPELINE_REUSE_TARGET_MISMATCH",
                    "The supplied receipt is valid, but it is bound to a different source target.",
                )
            if reuse["source_receipt"].get("receipt_sha256") != reuse["source_receipt_sha256"]:
                raise _refusal(
                    "PIPELINE_REUSE_RECEIPT_MISMATCH",
                    "source_receipt_sha256 does not match the replayed receipt.",
                )
            # When the source pipeline is available, bind the supplied packet
            # to that pipeline's original target as an additional check.  A
            # fresh process may still verify an exported receipt through the
            # explicit target/hash binding above.
            try:
                source_state = _load(reuse["source_case"], None)
            except projection.ConnectRefusal:
                source_state = None
            if source_state is not None:
                source_formalization = source_state.get("formalization", {})
                source_target = (
                    source_formalization.get("native_inputs", {}).get("claim")
                    if isinstance(source_formalization.get("native_inputs"), dict)
                    else None
                ) or source_formalization.get("exact_target") or source_formalization.get("formal_target")
                if isinstance(source_target, str) and source_target.strip() and source_target.strip() != target.strip():
                    raise _refusal(
                        "PIPELINE_REUSE_TARGET_MISMATCH",
                        "The supplied receipt target does not match the source pipeline's original target.",
                    )
            event["reuse"] = {
                "source_case": reuse["source_case"],
                "step_id": reuse["step_id"],
                "source_receipt_sha256": reuse["source_receipt_sha256"],
                "source_target": target.strip(),
                "source_target_sha256": target_digest,
                "reuse_mode": "verified_receipt",
                "replay_status": (
                    replayed.get("data", {}).get("status")
                    if isinstance(replayed.get("data"), dict)
                    else None
                ) or replayed.get("status") or "REPLAYED",
            }
            state["status"] = "STEP_REUSED"
    state["events"].append(event)


def _checkpoint(state: dict[str, Any], *, receipt_profile: str | None = None) -> dict[str, Any]:
    actions = []
    for event in state["events"][1:]:
        item = {"action": event["type"]}
        # Keep historical/user checkpoint bytes stable.  New AI-role events
        # carry their producer label so a fresh client can audit the handoff.
        if event.get("role", "user") != "user":
            item["role"] = event["role"]
        if "note" in event:
            item["note"] = event["note"]
        if event["type"] == "revise_claim":
            item["revision"] = event["claim"]
        actions.append(item)
    # Default/user labels are semantic metadata, not a new receipt profile.
    # Omit them from the state fingerprint so pre-role checkpoints reopen byte
    # for byte while explicitly labelled AI events remain bound.
    fingerprint_events = deepcopy(state["events"])
    for fingerprint_event in fingerprint_events:
        if fingerprint_event.get("role", "user") == "user":
            fingerprint_event.pop("role", None)
            # These derived fields were added with role reporting.  Omitting
            # them for default/user events keeps pre-role checkpoint packets
            # readable without weakening the current receipt/status checks.
            fingerprint_event.pop("checker_verdict", None)
            fingerprint_event.pop("checker_receipt_sha256", None)
    body = {
        "schema": CHECKPOINT_SCHEMA,
        "pipeline_id": state["pipeline_id"],
        "title": state["title"],
        "original_claim": state["events"][0]["claim"],
        "actions": actions,
        "state_sha256": _sha({"title": state["title"], "events": fingerprint_events,
                              "receipt": _receipt(state, profile=receipt_profile)}),
    }
    packet = {**body, "checkpoint_sha256": _sha(body)}
    if len(_canonical(packet)) > MAX_CHECKPOINT_BYTES:
        raise _refusal("PIPELINE_CHECKPOINT_LIMIT", "This history exceeds the 64 KiB portable checkpoint limit. Your previous checkpoint remains valid.")
    return packet


def _restore(packet: dict[str, Any]) -> dict[str, Any]:
    invalid = "PIPELINE_CHECKPOINT_INVALID"
    keys = {"schema", "pipeline_id", "title", "original_claim", "actions", "state_sha256", "checkpoint_sha256"}
    if not isinstance(packet, dict) or packet.keys() != keys or packet["schema"] != CHECKPOINT_SCHEMA:
        raise _refusal(invalid, "Expected a version 1 pipeline checkpoint.")
    pipeline_id = packet["pipeline_id"]
    if not isinstance(pipeline_id, str) or not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", pipeline_id):
        raise _refusal(invalid, "Invalid checkpoint pipeline_id.")
    for name, limit in (("original_claim", MAX_CLAIM_CHARS), ("title", 200)):
        if not isinstance(packet[name], str) or not 1 <= len(packet[name]) <= limit:
            raise _refusal(invalid, f"Invalid checkpoint {name}.")
    for name in ("state_sha256", "checkpoint_sha256"):
        if not isinstance(packet[name], str) or not re.fullmatch(r"[0-9a-f]{64}", packet[name]):
            raise _refusal(invalid, f"Invalid checkpoint {name}.")
    actions = packet["actions"]
    if not isinstance(actions, list) or len(actions) > MAX_TRANSITIONS:
        raise _refusal(invalid, "Invalid checkpoint transition list.")
    for item in actions:
        if not isinstance(item, dict) or not item.keys() <= {"action", "role", "note", "revision"} or item.get("action") not in _ACTIONS:
            raise _refusal(invalid, "Invalid checkpoint action.")
        for name in item.keys() - {"action", "role"}:
            if not isinstance(item[name], str) or not 1 <= len(item[name]) <= MAX_EVENT_CHARS:
                raise _refusal(invalid, f"Invalid checkpoint action {name}.")
        if "role" in item:
            _normalize_role(item["role"])
    if len(_canonical(packet)) > MAX_CHECKPOINT_BYTES:
        raise _refusal("PIPELINE_CHECKPOINT_LIMIT", "Checkpoint exceeds the 64 KiB limit.")
    if _sha({k: v for k, v in packet.items() if k != "checkpoint_sha256"}) != packet["checkpoint_sha256"]:
        raise _refusal("PIPELINE_CHECKPOINT_MISMATCH", "Checkpoint fingerprint differs from its contents.")
    questions = [packet["original_claim"], *(item["revision"] for item in actions if "revision" in item)]
    for legacy_motion in (False, True):
        # When a once-unmatched motion question now computes an answer, keep
        # its historical checkpoint readable with its original interpretation.
        if legacy_motion and not any(_motion_formalization(question) for question in questions):
            break
        state = _initial_state(pipeline_id, packet["original_claim"], packet["title"], legacy_motion=legacy_motion)
        try:
            for item in actions:
                legacy_reuse = False
                if item.get("action") == "reuse_checked_step":
                    try:
                        reuse_note = json.loads(item.get("note", ""))
                    except (TypeError, ValueError, json.JSONDecodeError):
                        reuse_note = None
                    legacy_reuse = isinstance(reuse_note, dict) and "source_receipt" not in reuse_note
                action_item = dict(item)
                action_role = action_item.pop("role", "user")
                _apply_action(state, legacy_reuse=legacy_reuse, role=action_role, **action_item)
        except projection.ConnectRefusal:
            # A historical action can be rejected by the current interpretation;
            # try the legacy motion profile before declaring the packet invalid.
            if not legacy_motion:
                continue
            raise
        if _checkpoint(state) == packet:
            return state
        # Infer an older profile only after the whole packet regenerates.
        for profile in (HOSTED_V15_RECEIPT_PROFILE, LEGACY_CANONICAL_RECEIPT_PROFILE):
            if _checkpoint(state, receipt_profile=profile) == packet:
                state[_RECEIPT_PROFILE_KEY] = profile
                return state
    raise _refusal("PIPELINE_CHECKPOINT_MISMATCH", "Replaying the inputs did not regenerate this checkpoint.")


def _load(pipeline_id: str, checkpoint: dict[str, Any] | None) -> dict[str, Any]:
    if checkpoint is not None:
        state = _restore(checkpoint)
        if pipeline_id and pipeline_id != state["pipeline_id"]:
            raise _refusal("PIPELINE_CHECKPOINT_MISMATCH", "The supplied pipeline_id and checkpoint belong to different runs.")
        return state
    if not isinstance(pipeline_id, str) or not re.fullmatch(r"[0-9a-f-]{36}", pipeline_id):
        raise _refusal("PIPELINE_ID_INVALID", "Supply the pipeline_id or the checkpoint returned by start_pipeline.")
    state = _SESSIONS.get(_session_key(pipeline_id))
    if state is None:
        state = _load_persisted(pipeline_id)
        if state is not None:
            _SESSIONS[_session_key(pipeline_id)] = deepcopy(state)
    if state is None:
        raise _refusal("PIPELINE_NOT_FOUND", "This server no longer has that run. Pass its saved checkpoint to resume.")
    # Failed actions or abandoned copies must never mutate a committed cache entry.
    return deepcopy(state)


def start_pipeline(claim: str, title: str = "") -> dict[str, Any]:
    state = _initial_state(str(uuid.uuid4()), claim, title)
    result = _envelope(state)
    _persist(state)
    with _SESSION_LOCK:
        if len(_SESSIONS) >= MAX_SESSIONS:
            _SESSIONS.pop(next(iter(_SESSIONS)))
        _SESSIONS[_session_key(state["pipeline_id"])] = deepcopy(state)
    return result


def guided_prompt() -> dict[str, Any]:
    """Expose the provider-free guided-loop prompt and claim rules."""
    return projection.envelope(
        {"schema": "mathcase-guided-prompt-envelope-v1", "prompt": guided_loop.prompt()},
        sources=[SOURCE_URL],
    )


def pipeline_status(pipeline_id: str = "", checkpoint: dict[str, Any] | None = None) -> dict[str, Any]:
    with _SESSION_LOCK:
        return _envelope(_load(pipeline_id, checkpoint))


def continue_pipeline(pipeline_id: str = "", action: str = "", note: str = "", revision: str = "",
                      checkpoint: dict[str, Any] | None = None, role: str = "user") -> dict[str, Any]:
    with _SESSION_LOCK:
        state = _load(pipeline_id, checkpoint)
        _apply_action(state, action, note, revision, role=role)
        result = _envelope(state)
        if checkpoint is None:
            _persist(state)
            _SESSIONS[_session_key(pipeline_id)] = deepcopy(state)
        return result


def guided_step(pipeline_id: str = "", step: str = "", note: str = "",
                checkpoint: dict[str, Any] | None = None, role: str = "user") -> dict[str, Any]:
    """Run one ordered provider-free guided-loop step through the pipeline.

    The explicit wrapper keeps the MCP contract discoverable while the same
    action implementation remains replayable through ``continue_pipeline``.
    """
    if step not in guided_loop.STEPS:
        raise _refusal("GUIDED_STEP_INVALID", f"Choose one of: {', '.join(guided_loop.STEPS)}.")
    with _SESSION_LOCK:
        state = _load(pipeline_id, checkpoint)
        _apply_action(state, f"guided_{step}", note, role=role)
        result = _envelope(state)
        if checkpoint is None:
            _persist(state)
            _SESSIONS[_session_key(state["pipeline_id"])] = deepcopy(state)
        return result

