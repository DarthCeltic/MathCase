"""Replay the portable receipt used by the fraction checker and board."""

from __future__ import annotations

from typing import Any

from mathcase.connect import fractions, projection


def verify_fraction_receipt(receipt: object) -> dict[str, Any]:
    """Recompute a v1 receipt and return the same result as the original check.

    A valid receipt can describe either an equal or an unequal fraction sum.
    Invalid or mismatched receipts raise ConnectRefusal.
    """
    if not isinstance(receipt, dict) or receipt.get("schema") != fractions.SCHEMA:
        raise projection.ConnectRefusal(
            "FRACTION_RECEIPT_INVALID", "Use a MathCase fraction identity v1 receipt."
        )
    denominators = receipt.get("denominators")
    if not isinstance(denominators, list):
        raise projection.ConnectRefusal(
            "FRACTION_RECEIPT_INVALID", "Use a JSON array of denominators."
        )
    try:
        checked = fractions.check_fraction(receipt.get("n"), denominators)
    except projection.ConnectRefusal as error:
        raise projection.ConnectRefusal("FRACTION_RECEIPT_INVALID", error.why) from error
    if any(receipt.get(key) != value for key, value in checked["data"]["receipt"].items()):
        raise projection.ConnectRefusal(
            "FRACTION_RECEIPT_MISMATCH",
            "The receipt's denominator order, verdict, or fingerprint differs from the fresh check.",
        )
    return checked
