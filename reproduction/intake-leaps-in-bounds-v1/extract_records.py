"""Write records.json from a checkout of daniel-munro/leaps-in-bounds at the pinned revision.

Usage: python -I -B extract_records.py PATH_TO_CHECKOUT [--check]

Only the data files are read (CSV and YAML, every YAML scalar as a string, so no
value passes through a float).  Nothing in the checkout is imported or executed.
Writes records.json and certificates.json (the verified and attested
certificates, without who submitted them); --check compares both.
Needs PyYAML.  Line endings are read as LF, as the source's repository holds them.
"""

from __future__ import annotations

import csv
import hashlib
import io
import itertools
import json
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from mathcase.connect import records  # noqa: E402

REVISION = "22e9f80d262db710717d876bfe548e08340c7a94"
URL = "https://github.com/daniel-munro/leaps-in-bounds"
DATE_BASIS = "a date the registry records for this value on this side"
READ_ON = "2026-12-23"
CREDIT = "Leaps in Bounds, Copyright (c) 2025 Daniel Munro, MIT License"
LOADER = getattr(yaml, "CBaseLoader", yaml.BaseLoader)


def one_line(value: object) -> str:
    return " ".join(str(value or "").split())


def build(checkout: Path) -> dict[str, str]:
    used: dict[str, str] = {}

    def raw(relative: str) -> bytes:
        data = (checkout / relative).read_bytes().replace(b"\r\n", b"\n")
        used[relative] = hashlib.sha256(data).hexdigest()
        return data

    def read(relative: str):
        return yaml.load(raw(relative).decode("utf-8"), Loader=LOADER)

    families = read("constants/families.yml")
    categories = read("constants/categories.yml")
    sources = read("literature/sources.yml")
    verified = read("certificates/verified.yml")
    licence = (HERE / "UPSTREAM-LICENSE").read_bytes()
    if raw("LICENSE") != licence:
        raise SystemExit("the licence in the checkout is not the packaged UPSTREAM-LICENSE")

    subject = {family: {"msc": category["msc"], "name": category["name"]}
               for category in categories for family in category["families"]}
    constants: dict[str, dict] = {}
    for family_id, family in families.items():
        def add(constant: str, name: str, definition: str) -> None:
            constants[constant] = {"name": one_line(name), "family": family_id,
                                   "subject_class": f"MSC {subject[family_id]['msc']} {subject[family_id]['name']}",
                                   "definition": one_line(definition)}
        if not family.get("parameters"):
            add(family_id, family["name"], family["description"])
            continue
        for values in family["parameter_values"]:
            ranges = [range(int(v[0]), int(v[1]) + 1) if isinstance(v, list) else [int(v)] for v in values]
            for chosen in itertools.product(*ranges):
                given = dict(zip(family["parameters"], chosen))
                add(family["id_template"].format(**given), family["name_template"].format(**given),
                    family["description_template"].format(**given))

    references: dict[str, dict] = {}

    def reference(key: str) -> None:
        if key and key not in references:
            entry = sources[key]
            found = {"citation": one_line(entry.get("string")), "date": one_line(entry.get("date"))}
            for field in ("doi", "url"):
                if entry.get(field):
                    found[field] = one_line(entry[field])
            references[key] = found

    certificates, submitters = [], set()
    certificate_hashes = hashlib.sha256()
    for path in sorted((checkout / "certificates").glob("*/*.yml"), key=lambda p: p.relative_to(checkout).as_posix()):
        relative = path.relative_to(checkout).as_posix()
        data = path.read_bytes().replace(b"\r\n", b"\n")
        certificate_hashes.update(f"{relative}\0{hashlib.sha256(data).hexdigest()}\n".encode())
        found = yaml.load(data.decode("utf-8"), Loader=LOADER)
        who = found["submitted_by"]
        submitters.update([who] if isinstance(who, str) else who.values())
        status = "verified" if path.stem in verified else "attested" if "attestation" in found else None
        if status:
            certificates.append({"id": path.stem, "path": relative, "status": status, "constant": found["constant"],
                                 "side": found["bound"], "value": found["value"], "date": one_line(found["date"]),
                                 "source": one_line(found.get("source"))})

    rows: list[dict] = []
    skipped = {"certificates neither verified nor attested": 0,
               "certificates for constants outside the registry's ranges": 0,
               "certificates restating a bound that has a literature row": 0,
               "further certificates for the same constant, side and value": 0,
               "certificates that improve on no earlier record": 0}

    def add_row(locator: str, constant: str, side: str, value: str, source: str, via: str, date: str) -> None:
        rows.append({"n": len(rows) + 1, "locator": locator, "statement": {
            "type": "bound", "constant": constant, "side": side, "value": value, "source": source, "via": via,
            "date": date, "date_basis": DATE_BASIS, "registry_evidence": ""}})

    files = []
    for path in sorted((checkout / "literature" / "bounds").glob("*.csv"), key=lambda p: p.name):
        relative = f"literature/bounds/{path.name}"
        data = raw(relative)
        files.append({"path": relative, "sha256": used[relative]})
        lines = list(csv.reader(io.StringIO(data.decode("utf-8"), newline="")))
        if "".join(",".join(line) + "\n" for line in lines).encode("utf-8") != data:
            raise SystemExit(f"{relative} is not plain comma-separated lines")
        if lines[0] != ["constant", "lower_bound", "upper_bound", "source", "via"]:
            raise SystemExit(f"{relative} has other columns")
        for number, (constant, lower, upper, source, via) in enumerate(lines[1:], 2):
            if bool(lower) == bool(upper):
                raise SystemExit(f"{relative} line {number} does not give exactly one bound")
            reference(source)
            reference(via)
            add_row(f"{relative} line {number}", constant, "lower" if lower else "upper", lower or upper,
                    source, via, references[source]["date"] if source else "")

    # A row takes the earliest date the registry records for its value on its side.
    lines: dict[tuple, list] = {}
    for row in rows:
        s = row["statement"]
        lines.setdefault((s["constant"], s["side"]), []).append((s["date"], s["value"]))
    held: dict[tuple, list] = {}
    for cert in certificates:
        held.setdefault((cert["constant"], cert["side"]), []).append(cert)

    def discovery(cert: dict) -> bool:
        """Whether the registry counts the certificate as a discovery of its own: stronger,
        to seven figures, than every record before it.  It reads a certificate before a
        source of the same date, and an undated source before both."""
        side = cert["side"]
        key = (cert["constant"], side)
        mine = records.seven_figures(cert["value"], certificate=True)
        before = [records.seven_figures(value) for date, value in lines.get(key, []) if not date or date < cert["date"]]
        before += [records.seven_figures(c["value"], certificate=True) for c in held[key] if c["date"] < cert["date"]]
        return mine is not None and all(
            other is None or (mine > other if side == "lower" else mine < other) for other in before)

    def place(row: dict) -> None:
        """When a certificate of exactly this value was recorded, and, for a dated source, the
        certificate's date in its place where the registry records that as the discovery."""
        s = row["statement"]
        same = sorted((c for c in held.get((s["constant"], s["side"]), [])
                       if records.compare_exact(c["value"], s["value"]) == 0), key=lambda c: (c["date"], c["path"]))
        if not same:
            return
        s["certificate_recorded"] = same[0]["date"]
        for cert in same:
            if s["date"] and records._earlier(cert["date"], s["date"]) and discovery(cert):
                s["date"], s["date_from"] = cert["date"], cert["path"]
                return

    literature = {(r["statement"]["constant"], r["statement"]["side"], r["statement"]["value"]) for r in rows}
    not_carried: dict[str, dict[str, int]] = {}

    def leave(cert: dict, reason: str, total: str) -> None:
        skipped[total] += 1
        why = not_carried.setdefault(cert["constant"], {})
        why[reason] = why.get(reason, 0) + 1
    skipped["certificates neither verified nor attested"] = sum(1 for _ in (checkout / "certificates").glob("*/*.yml")) - len(certificates)
    taken = set()
    # What is already recorded for a constant and side: (date, value).
    recorded: dict[tuple[str, str], list] = {}
    for row in rows:
        s = row["statement"]
        recorded.setdefault((s["constant"], s["side"]), []).append((s["date"], s["value"]))
        place(row)
    # A certificate without a literature row is a bound of its own only where the registry lists it as
    # one: it improves on every earlier record.  In date order, the verified one first on a date.
    for cert in sorted(certificates, key=lambda c: (c["date"], c["status"] != "verified", c["id"])):
        key = (cert["constant"], cert["side"], cert["value"])
        if cert["constant"] not in constants:
            leave(cert, "out of range", "certificates for constants outside the registry's ranges")
        elif key in literature:
            leave(cert, "duplicate", "certificates restating a bound that has a literature row")
            # It still records that value on its date, so a later, weaker one improves nothing.
            recorded.setdefault(key[:2], []).append((cert["date"], cert["value"]))
        elif key in taken:
            leave(cert, "duplicate", "further certificates for the same constant, side and value")
        elif not records.improves(cert["side"], cert["value"], cert["date"], recorded.get(key[:2], [])):
            leave(cert, "non-improving", "certificates that improve on no earlier record")
        else:
            taken.add(key)
            recorded.setdefault(key[:2], []).append((cert["date"], cert["value"]))
            name = f"certificate:{cert['id']}"
            references[name] = {"citation": f"Certificate {cert['id']} in the registry; its page there gives the credit."
                                            + (f" It cites the registry source {cert['source']}." if cert["source"] else ""),
                                "date": cert["date"], "url": f"{URL}/blob/{REVISION}/{cert['path']}"}
            add_row(cert["path"], cert["constant"], cert["side"], cert["value"], name, "", cert["date"])
            place(rows[-1])

    records.assign_registry_evidence(rows, certificates)
    used_constants = {r["statement"]["constant"] for r in rows}
    constants = {key: constants[key] for key in sorted(used_constants) if key in constants}
    used["certificates/*/*.yml"] = certificate_hashes.hexdigest()

    head = {"schema": records.SCHEMA, "source": {
        "id": "leaps-in-bounds", "name": "Leaps in Bounds", "url": URL, "revision": REVISION,
        "content_sha256": hashlib.sha256("".join(f"{k}\0{v}\n" for k, v in sorted(used.items())).encode()).hexdigest(),
        "license": "MIT", "license_sha256": hashlib.sha256(licence).hexdigest(),
        "license_terms_url": f"{URL}/blob/{REVISION}/LICENSE",
        "attribution": "Leaps in Bounds, Copyright (c) 2025 Daniel Munro, MIT License. Bounds, citations, dates and "
                       "constant definitions copied and reformatted by MathCase.",
        "rights_status": "CLEARED", "allowed_uses": ["LOCAL_STORAGE", "PUBLIC_EXPORT"],
        "read_on": READ_ON, "credit": CREDIT},
        "skipped": skipped, "not_carried": dict(sorted(not_carried.items())), "files": files, "counts": records.bound_counts(rows, constants)}

    def compact(value) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    def block(mapping: dict) -> str:
        return "{\n" + ",\n".join(f"{compact(k)}:{compact(v)}" for k, v in mapping.items()) + "\n}"

    text = json.dumps(head, indent=1, ensure_ascii=False)[:-2]
    text += ',\n "constants": ' + block(constants)
    text += ',\n "references": ' + block(dict(sorted(references.items())))
    text += ',\n "records": [\n' + ",\n".join(compact(r) for r in rows) + "\n]\n}\n"
    table = [[c["path"], c["constant"], c["side"], c["value"], c["status"], c["date"]] for c in certificates]
    certified = (f'{{"revision":"{REVISION}",\n"fields":["path","constant","side","value","status","date"],\n"certificates":[\n'
                 + ",\n".join(compact(entry) for entry in table) + "\n]}\n")

    # No submitter's name is carried.  A published source keeps its own author line.
    held = {k: v for k, v in references.items() if k.startswith("certificate:")}
    bare = [[r["locator"], {**r["statement"], "source": ""}] for r in rows]
    carried = (compact([held, bare, constants]) + certified).replace("github.com/daniel-munro/leaps-in-bounds", "")
    named = sum(bool(re.search(rf"(?<![\w-]){re.escape(who)}(?![\w-])", carried, re.IGNORECASE)) for who in submitters)
    if named or "submitted by" in (text + certified).casefold():
        raise SystemExit(f"{named} submitter names would be carried")
    return {"records.json": text, "certificates.json": certified}


def main(argv: list[str]) -> int:
    if len(argv) not in (1, 2) or argv[1:] not in ([], ["--check"]):
        print("usage: extract_records.py PATH_TO_CHECKOUT [--check]")
        return 2
    fresh = {name: text.encode("utf-8") for name, text in build(Path(argv[0])).items()}
    if argv[1:]:
        same = all((HERE / name).is_file() and (HERE / name).read_bytes() == data for name, data in fresh.items())
        print("PASS_INTAKE_EXTRACT" if same else "INTAKE_RECORDS_OUT_OF_DATE")
        return 0 if same else 1
    for name, data in fresh.items():
        (HERE / name).write_bytes(data)
    print("WROTE records.json and certificates.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
