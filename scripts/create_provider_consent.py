"""Create a safe, inspectable MathCase provider-consent record.

This command never accepts credentials and never contacts a provider.  It is a
convenience for a user or operator who has already chosen a route and wants a
reviewable disclosure before wiring an external adapter into ``router.py``.
The resulting record is pending unless ``--confirm`` is supplied explicitly.
"""

from __future__ import annotations

import argparse
import json
from decimal import Decimal
from pathlib import Path
import sys
from typing import Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mathcase.provider_consent import ProviderConsent


def _items(values: Sequence[str]) -> tuple[str, ...]:
    result: list[str] = []
    for value in values:
        for item in value.split(","):
            item = item.strip()
            if item:
                result.append(item)
    return tuple(result)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create a secret-free MathCase provider consent disclosure."
    )
    parser.add_argument("--provider", required=True, help="Provider or adapter identifier.")
    parser.add_argument("--purpose", required=True, help="One sentence explaining why data may be sent.")
    parser.add_argument(
        "--data-field",
        action="append",
        required=True,
        help="A field that may leave the device; repeat or use comma-separated values.",
    )
    parser.add_argument(
        "--oauth-scope",
        action="append",
        default=[],
        help="Exact OAuth scope(s), if any; repeat or use comma-separated values.",
    )
    parser.add_argument("--max-cost-usd", default="0", help="Hard per-call ceiling, e.g. 0.25.")
    parser.add_argument(
        "--allow-network",
        action="store_true",
        help="Disclose that the selected route may send data over the network.",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Grant this exact disclosure. Without it the record stays pending.",
    )
    parser.add_argument("--output", type=Path, help="Write the JSON record here as well as stdout.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        consent = ProviderConsent(
            provider_id=args.provider,
            purpose=args.purpose,
            data_fields=_items(args.data_field),
            oauth_scopes=_items(args.oauth_scope),
            max_cost_usd=Decimal(args.max_cost_usd),
            allow_network=args.allow_network,
            user_confirmed=args.confirm,
        )
        record = consent.record()
        payload = json.dumps(record, indent=2, sort_keys=True) + "\n"
        if args.output is not None:
            if args.output.exists():
                raise ValueError("output exists; choose a new path rather than overwriting a record")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(payload, encoding="utf-8", newline="\n")
    except (OSError, ValueError, ArithmeticError) as exc:
        print(f"CONSENT_INVALID: {exc}")
        return 1
    print(payload, end="")
    print(
        "Review this record before dispatch. It contains no token, key, prompt, "
        "or provider response; MathCase made no network or paid call.",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
