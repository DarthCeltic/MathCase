"""Examples a model proposes during plain-question intake.

A model's example is a lead, not a fact about the person's question. Until a person
confirms it, it carries the label `unconfirmed` and is not offered as part of the
question. Confirmation names the person and must come from someone other than the
proposer.
"""
from __future__ import annotations

from typing import Iterable, Sequence

UNCONFIRMED = "unconfirmed"
CONFIRMED = "confirmed_by_person"


def label_examples(examples: Iterable[str], proposer_id: str) -> list[dict[str, str]]:
    """Label each example as proposed by `proposer_id` and not yet confirmed."""
    if not isinstance(proposer_id, str) or not proposer_id.strip():
        raise ValueError("a proposed example needs the id of its proposer")
    out = []
    for text in examples:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("an example must be non-empty text")
        out.append({"example": text.strip(), "source": "model", "proposer_id": proposer_id,
                    "status": UNCONFIRMED, "confirmed_by": ""})
    return out


def confirm(labelled: Sequence[dict[str, str]], person_id: str, indexes: Iterable[int]) -> list[dict[str, str]]:
    """Return a copy in which the examples at `indexes` are confirmed by `person_id`."""
    if not isinstance(person_id, str) or not person_id.strip():
        raise ValueError("a confirmation needs the id of the person")
    chosen = set(indexes)
    if any(isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < len(labelled) for i in chosen):
        raise ValueError("a confirmation names an example that does not exist")
    out = []
    for i, item in enumerate(labelled):
        item = dict(item)
        if i in chosen:
            if person_id == item["proposer_id"]:
                raise ValueError("a proposer cannot confirm its own example")
            item["status"], item["confirmed_by"] = CONFIRMED, person_id
        out.append(item)
    return out


def usable(labelled: Iterable[dict[str, str]]) -> list[str]:
    """The examples a person has confirmed; unconfirmed ones are never returned."""
    return [i["example"] for i in labelled if i.get("status") == CONFIRMED and i.get("confirmed_by")]


def note_text(item: dict[str, str]) -> str:
    """One neutral ledger line for an example, with its label first."""
    return f"Example ({item['status'].replace('_', ' ')}, proposed by a model): {item['example']}"
