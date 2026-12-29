"""Check one routing result against its checksum and the local schemas."""

import argparse
import json
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "proof_navigation"

from .records import read


def validate_route(path):
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource

    from .station import STATION, TOURNAMENT

    root = Path(__file__).resolve().parent
    registry = Registry()
    for name in (STATION, TOURNAMENT):
        schema = json.loads((root / (name + ".schema.json")).read_text("utf8"))
        Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(schema["$id"], Resource.from_contents(schema))

    result = read(path)
    decision = result["tournament"]
    Draft202012Validator(schema, registry=registry).validate(decision)
    if result["proof_credit"] is not False or result["dispatch_allowed"] is not bool(
        decision["winner"]
    ):
        raise ValueError("inconsistent routing flags")
    if decision["winner"] and decision["winner"] not in decision["sketches"]:
        raise ValueError("winner outside the supplied candidates")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    validate_route(parser.parse_args().receipt)
    print("Checksum and routing schema passed")
