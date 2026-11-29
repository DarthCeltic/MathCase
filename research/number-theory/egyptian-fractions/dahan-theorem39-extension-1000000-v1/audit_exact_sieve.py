"""Independently verify the pinned Dahan archive with an exact prime sieve."""

from __future__ import annotations

import hashlib
import json
from math import gcd, isqrt
from pathlib import Path
import sys
from time import perf_counter

EXPECTED_SHA = "ca484fbbd44d597fb45e24f6703cab3b3309ce475f53bcdc3c18bcc562c4badb"
EXPECTED_ROWS = 1_000_000
LAST = 141_724_897
FIRST = 73
BOUND = 40


def require(condition: bool, detail: str) -> None:
    if not condition:
        raise ValueError(detail)


def primes_one_mod_24(limit: int):
    """Sieve k in 24k + 1 by the exact prime divisors up to sqrt(limit)."""
    root = isqrt(limit)
    small_composites = bytearray(root + 1)
    for divisor in range(2, isqrt(root) + 1):
        if small_composites[divisor]:
            continue
        first = divisor * divisor
        small_composites[first::divisor] = b"\x01" * ((root - first) // divisor + 1)

    composite = bytearray((limit - 1) // 24 + 1)
    composite[0] = 1
    for prime in range(5, root + 1):
        if small_composites[prime]:
            continue
        residue = -pow(24, -1, prime) % prime
        first_candidate = (prime * prime - 1) // 24
        first = first_candidate + (residue - first_candidate) % prime
        if first < len(composite):
            composite[first::prime] = b"\x01" * ((len(composite) - 1 - first) // prime + 1)
    return (24 * index + 1 for index, marked in enumerate(composite) if not marked)


def verify_record(row: dict, expected_prime: int | None) -> None:
    n, a, u, s, v, c, alpha = (row[key] for key in ("n", "a", "u", "s", "v", "c", "alpha"))
    require(all(type(number) is int and number > 0 for number in (n, a, u, s, v, c, alpha)),
            "Nonpositive or non-integer witness field")
    require(n == expected_prime, f"Expected eligible prime {expected_prime}, got {n}")
    require(max(a, u) <= BOUND and gcd(a, u) == 1, f"Invalid parameter pair at {n}")
    require(s * v == a * n + u and (s + 1) % (4 * u * a) == 0, f"Invalid divisor at {n}")
    require(a * c == u + v and n + c == 4 * alpha * u * v, f"Invalid reconstruction at {n}")
    x, y, z = alpha * u * v, a * n * alpha * u, a * n * alpha * v
    require(4 * x * y * z == n * (x * y + x * z + y * z), f"Invalid unit fractions at {n}")


def verify(path: Path) -> dict:
    started = perf_counter()
    digest = hashlib.sha256()
    expected = primes_one_mod_24(LAST)
    count, first, last = 0, None, None
    prefix, record = bytearray(), bytearray()
    # The archival format has a single flat object per indented record block.
    # Binding the entire input digest also binds all header and trailer bytes.
    with path.open("rb", buffering=1 << 20) as stream:
        for line in stream:
            digest.update(line)
            prefix.extend(line)
            if line == b'  "records": [\n':
                break
        else:
            raise ValueError("Records array marker not found")
        for line in stream:
            digest.update(line)
            if line == b"  ],\n":
                require(not record, "Incomplete final record")
                break
            record.extend(line)
            if line in (b"    },\n", b"    }\n"):
                row = json.loads(record.rstrip(b",\n"))
                verify_record(row, next(expected, None))
                count += 1
                last = row["n"]
                if first is None:
                    first = last
                record.clear()
        else:
            raise ValueError("Records array did not end")
        tail = stream.read()
        digest.update(tail)

    archive_sha = digest.hexdigest()
    require(archive_sha == EXPECTED_SHA, "Archive digest mismatch")
    require(next(expected, None) is None, "At least one eligible prime had no record")
    info = json.loads(bytes(prefix) + b"  ],\n" + tail)
    require(info["count"] == info["successes"] == count == EXPECTED_ROWS and info["failures"] == 0,
            "Unexpected report totals")
    require(info["first_n"] == first == FIRST and info["last_n"] == last == LAST,
            "Unexpected endpoints")
    require(info["pairs"] == "coprime u,a <= 40", "Unexpected recorded parameter bound")
    return {
        "status": "PASS",
        "coverage": "every prime n == 1 mod 24 through 141724897",
        "exact_arithmetic_witnesses_checked": count,
        "first_n": first,
        "last_n": last,
        "archive_sha256": archive_sha,
        "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "elapsed_seconds": round(perf_counter() - started, 6),
        "external_spend_usd": 0,
    }


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), indent=2))
