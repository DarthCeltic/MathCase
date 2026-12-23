"""Write records.json from a checkout of teorth/equational_theories at the pinned revision.

Usage: python -I -B extract_records.py PATH_TO_CHECKOUT

Nothing from the checkout is executed: law lines, the Lean comment holding each
operation table, the Facts lists and theorem headers are read as text.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVISION = "c680a76783d26778c910823416cc40a48df7518d"
NONIMPLICATIONS = 220
PER_TABLE = 2
MAX_ORDER = 4

TABLE = re.compile(r"operator table:\s*(\[\[[0-9,\s\[\]]*\]\])")
FACTS = re.compile(r"Facts G \[([0-9,\s]*)\] \[([0-9,\s]*)\]")
IMPLIES = re.compile(
    r"theorem Equation(\d+)_implies_Equation(\d+)\s*\(G\s*:\s*Type[^)]*\)\s*\[Magma G\]\s*"
    r"\((\w+)\s*:\s*Equation\1 G\)\s*:\s*Equation\2 G\s*:="
)


def main(checkout: Path) -> int:
    used: dict[str, str] = {}

    def read(relative: str) -> str:
        raw = (checkout / relative).read_bytes()
        used[relative] = hashlib.sha256(raw).hexdigest()
        return raw.decode("utf-8")

    laws = read("data/equations.txt").split("\n")
    licence = (checkout / "LICENSE").read_bytes()
    tables = []
    folder = "equational_theories/Generated/All4x4Tables"
    skipped = {"operation tables of an order above 4": 0}
    for path in sorted((checkout / folder).glob("Refutation*.lean"), key=lambda p: int(p.stem[10:])):
        text = (path).read_text(encoding="utf-8")
        found, facts = TABLE.search(text), FACTS.search(text)
        if not found or not facts:
            continue
        table = json.loads(found.group(1))
        if len(table) > MAX_ORDER:
            skipped["operation tables of an order above 4"] += 1
            continue
        tables.append((len(table), int(path.stem[10:]), f"{folder}/{path.name}", table,
                       [int(x) for x in facts.group(1).split(",")], [int(x) for x in facts.group(2).split(",")]))

    records, seen, referenced = [], set(), set()

    def add(record: dict) -> None:
        records.append({"n": len(records) + 1, **record})

    def pair(a: int, b: int) -> dict:
        referenced.update((a, b))
        return {"law_a": laws[a - 1], "law_b": laws[b - 1], "number_a": a, "number_b": b}

    chosen = 0
    for order, _, relative, table, holds, fails in sorted(tables, key=lambda t: (t[0], t[1])):
        taken = 0
        for index, a in enumerate(holds):
            if taken == PER_TABLE or chosen == NONIMPLICATIONS:
                break
            # Spread the refuted law across the list so one law does not fill the package.
            for offset in range(len(fails)):
                b = fails[(chosen * 37 + index * 11 + offset) % len(fails)]
                if (a, b) not in seen and a != b:
                    break
            else:
                continue
            seen.add((a, b))
            read(relative)
            add({"locator": f"{relative}: Facts lists law {a} as holding and law {b} as failing",
                 "statement": {"type": "magma_nonimplication", **pair(a, b), "table": table}})
            chosen += 1
            taken += 1

    subgraph = read("equational_theories/Subgraph.lean")
    stated = sorted({(int(a), int(b)) for a, b, _ in IMPLIES.findall(subgraph)})
    numbered = sum(1 for law in laws if law.strip())
    positive = [(a, b) for a, b in stated if a <= numbered and b <= numbered]
    skipped["implications naming a law outside the numbered list"] = len(stated) - len(positive)
    for a, b in positive:
        add({"locator": f"equational_theories/Subgraph.lean: theorem Equation{a}_implies_Equation{b}",
             "source_text": "The source states this implication with a Lean proof. MathCase has not built or replayed it.",
             "statement": {"type": "implication", **pair(a, b)}})
    for number in sorted(referenced):
        add({"locator": f"data/equations.txt line {number}",
             "statement": {"type": "law", "number": number, "law": laws[number - 1]}})

    skipped["laws not named by a selected record"] = sum(1 for law in laws if law.strip()) - len(referenced)
    source = {
        "id": "equational-theories",
        "name": "Equational Theories Project",
        "url": "https://github.com/teorth/equational_theories",
        "revision": REVISION,
        "content_sha256": hashlib.sha256("".join(f"{k}\t{v}\n" for k, v in sorted(used.items())).encode()).hexdigest(),
        "license": "Apache-2.0",
        "license_sha256": hashlib.sha256(licence).hexdigest(),
        "license_terms_url": f"https://github.com/teorth/equational_theories/blob/{REVISION}/LICENSE",
        "attribution": "Equational Theories Project, Terence Tao and contributors. Laws, implication names and "
                       "operation tables copied and reformatted by MathCase under the Apache License 2.0.",
        "rights_status": "CLEARED",
        "allowed_uses": ["LOCAL_STORAGE", "PUBLIC_EXPORT"],
    }
    head = json.dumps({"schema": "mathcase-intake-records-v1", "source": source, "skipped": skipped},
                      ensure_ascii=False, indent=1)[:-2]
    body = ",\n".join(json.dumps(record, ensure_ascii=False, separators=(",", ":")) for record in records)
    (HERE / "records.json").write_bytes(f'{head},\n "records": [\n{body}\n]}}\n'.encode("utf-8"))
    print(f"records={len(records)} nonimplications={chosen} implications={len(positive)} laws={len(referenced)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
