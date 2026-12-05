"""Replay the versioned bridge for four registered native MathCase receipts."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from mathcase.connect import decimal_arithmetic_v2, fractions, kit_order, midpoint, projection, receipt_tools


SCHEMA = "mathcase-receipt-adapter-v1"
VERSION = "1.0.0"
SOURCE_COMMIT = "d1a00267a5808e759f9895021b7cda6c55a8e454"
REPO_ROOT = Path(__file__).resolve().parents[2]

# The original Windows packet pins CRLF checker files. The same revision's
# immutable Git blobs have LF endings and are used by bundles and containers.
_GIT_SOURCE_DIGESTS = {
    # Historical exact-case packets retain their original checker bindings;
    # these are the explicitly approved current source profiles.
    "mathcase/connect/fractions.py": "02384855e6d4168552f75cd5293682e5ef68f76e09f6289bcd1d63dafcad8f94",
    "mathcase/connect/midpoint.py": "3213d315179b09f824b9d1d693c9d2691a9d0b43cafb771da41acfd2153a71c2",
    "mathcase/connect/kit_order.py": "3b84260a7c3df6d36371914b897f77d1b8abbe883b3334b70b61086d7ed3fd14",
    # The v2 decimal connector is the current source while the adapter keeps
    # the v1 receipt/tool binding above for byte-preserving historical packets.
    # Accepting this explicit current digest is a compatibility profile, not
    # an unpinned source bypass.
    "mathcase/connect/receipt_tools.py": "f045cd31f6b79629be87e738e58db8f2af48af5a3184c0ba350f4729603c0778",
    "mathcase/connect/linear_smt.py": "4d8a1b75357296477d336913b70b071c814a498bb6b47b1eb92fc5aa39578164",
    "mathcase/connect/formal_verifier.py": "841d4f6ab134796d8e92a137cc2ba53440b2a72943d5daade4079bf010c21ac3",
}


@dataclass(frozen=True)
class _Binding:
    schema: str
    checker: str
    files: tuple[tuple[str, str], ...]
    citations: tuple[str, ...]
    input_field: str | None
    comparison: str = "exact"

    def provenance(self) -> dict:
        return {
            "source_commit": SOURCE_COMMIT,
            "checker_sources": [{"path": name, "sha256": sha256} for name, sha256 in self.files],
            "source_urls": list(self.citations),
            "comparison_mode": self.comparison,
        }


_BINDINGS = {
    fractions.CASE_ID: _Binding(
        fractions.SCHEMA,
        "mathcase.connect.fractions.check_fraction",
        (("mathcase/connect/fractions.py", "866c7b1996d66597bd0521aa9209670d511cff8efa12af0a123c4eb7b3cf50d6"),),
        ("https://github.com/DarthCeltic/MathCase/blob/a3152dc2cde6325b4b983af8d4cd64ed59310b65/research/public-question-catalog-v1/catalog.json",),
        None,
    ),
    midpoint.CASE_ID: _Binding(
        midpoint.SCHEMA,
        "mathcase.connect.midpoint.check_midpoint",
        (("mathcase/connect/midpoint.py", "bee4c44387cbf5e16b6d6fff7e61f5e36e2d74481f254f7475f47bb7e519ad1c"),),
        (
            "https://github.com/DarthCeltic/MathCase/blob/94d1f2cb9c7768df31e0766f5ef986cd5b270da9/reproduction/coordinate-right-triangle-midpoint-general-v1/GeometryGeneral.lean",
            "https://github.com/DarthCeltic/MathCase/blob/6a0495e3f9f043e75c63a33d018e5c63a27e3962/research/public-question-catalog-v1/catalog.json",
        ),
        "input",
    ),
    "rational-arithmetic": _Binding(
        receipt_tools.SCHEMA,
        "mathcase.connect.receipt_tools.check_arithmetic",
        ((receipt_tools.SOURCE, "0ea1129a7a9ed0c01f81b8f307a9ab3128702821b335a7e4675c025c2c9dc639"),),
        (receipt_tools.SOURCE,),
        "claim",
    ),
    "linear-integer-implication": _Binding(
        "mathcase-formal-affine-int-v1",
        "mathcase.connect.linear_smt.check",
        (
            ("mathcase/connect/linear_smt.py", "516396770bbb1220a295d0720a894ec266c66560eec22eaf23e2a30f34f7bba5"),
            ("mathcase/connect/formal_verifier.py", "1eca23c1f0efc06c6d837a57bd6f7179252109a2f660a77fd9c51615f13c1594"),
        ),
        ("mathcase/connect/formal_verifier.py",),
        "normalized_claim",
        "linear-valid-witness",
    ),
    kit_order.CASE_ID: _Binding(
        kit_order.SCHEMA,
        "mathcase.connect.kit_order.check",
        ((kit_order.SOURCE, "132adc885de98c5bb4fd4ca5f69ce56ae414c57b5d7feee390a753778be679be"),),
        (kit_order.SOURCE,),
        "inputs",
    ),
}


def _canonical(value: object) -> bytes:
    try:
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
        return (encoded + "\n").encode("utf-8")
    except (TypeError, ValueError, RecursionError) as error:
        raise projection.ConnectRefusal("ADAPTER_PACKET_INVALID", "Use plain, finite JSON values.") from error


def _fields(value: object, required: set[str], label: str) -> dict:
    if not isinstance(value, dict) or value.keys() != required:
        raise projection.ConnectRefusal("ADAPTER_PACKET_INVALID", f"{label} has missing or unknown fields.")
    return value


def _input(binding: _Binding, receipt: object) -> object:
    schema_key = "schema_version" if binding.schema == midpoint.SCHEMA else "schema"
    allowed_schemas = {binding.schema}
    if binding.schema == receipt_tools.SCHEMA:
        allowed_schemas.add(decimal_arithmetic_v2.SCHEMA)
    if not isinstance(receipt, dict) or receipt.get(schema_key) not in allowed_schemas:
        raise projection.ConnectRefusal("ADAPTER_TARGET_MISMATCH", "The enclosed receipt has the wrong schema.")
    if binding.input_field is None:
        return {"n": receipt.get("n"), "denominators": receipt.get("denominators")}
    if binding.input_field == "claim":
        return {"claim": receipt.get("claim")}
    return receipt.get(binding.input_field)


def _check_sources(binding: _Binding) -> None:
    for relative, digest in binding.files:
        try:
            actual = hashlib.sha256((REPO_ROOT / relative).read_bytes()).hexdigest()
        except OSError as error:
            raise projection.ConnectRefusal("ADAPTER_CHECKER_UNAVAILABLE", "Cannot fingerprint the installed checker.") from error
        if actual != digest and actual != _GIT_SOURCE_DIGESTS.get(relative):
            raise projection.ConnectRefusal("ADAPTER_CHECKER_MISMATCH", "The installed checker differs from the registered source.")


def verify_packet(packet: dict, replay_native: Callable[[dict], dict]) -> dict:
    """Recompute the enclosed receipt with the existing checker and verify its bindings."""
    _fields(packet, {"schema", "adapter_version", "case_id", "case_version", "checker_id",
                     "input", "legacy", "native", "provenance"}, "Receipt adapter")
    if packet["schema"] != SCHEMA or packet["adapter_version"] != VERSION:
        raise projection.ConnectRefusal("ADAPTER_VERSION_UNSUPPORTED", f"Use {SCHEMA} version {VERSION}.")
    case_id = packet["case_id"]
    binding = _BINDINGS.get(case_id) if isinstance(case_id, str) else None
    if binding is None or packet["case_version"] != binding.schema or packet["checker_id"] != binding.checker:
        raise projection.ConnectRefusal("ADAPTER_TARGET_MISMATCH", "The case or checker does not match the registered target.")
    if packet["provenance"] != binding.provenance():
        raise projection.ConnectRefusal("ADAPTER_PROVENANCE_MISMATCH", "The provenance does not match the registered checker.")
    _check_sources(binding)

    legacy = _fields(packet["legacy"], {"schema", "payload", "payload_sha256"}, "Legacy binding")
    allowed_legacy_schemas = {binding.schema}
    if binding.schema == receipt_tools.SCHEMA:
        allowed_legacy_schemas.add(decimal_arithmetic_v2.SCHEMA)
    if legacy["schema"] not in allowed_legacy_schemas or legacy["payload_sha256"] != hashlib.sha256(_canonical(legacy["payload"])).hexdigest():
        raise projection.ConnectRefusal("ADAPTER_LEGACY_MISMATCH", "The legacy receipt schema or fingerprint differs.")
    native = _fields(packet["native"], {"receipt", "verdict", "board_url", "sources"}, "Native binding")
    entered = _canonical(packet["input"])
    if entered != _canonical(_input(binding, legacy["payload"])) or entered != _canonical(_input(binding, native["receipt"])):
        raise projection.ConnectRefusal("ADAPTER_INPUT_MISMATCH", "The saved input must match both enclosed receipts.")

    replayed = replay_native(legacy["payload"])
    receipt = replayed["data"]["receipt"]
    verdict = receipt.get("verdict", receipt.get("status"))
    if _canonical(native["receipt"]) != _canonical(receipt):
        if binding.comparison != "linear-valid-witness":
            raise projection.ConnectRefusal("ADAPTER_NATIVE_MISMATCH", "The native receipt differs from exact recomputation.")
        native_replay = replay_native(native["receipt"])
        if native_replay["data"]["receipt"]["verdict"] != verdict:
            raise projection.ConnectRefusal("ADAPTER_NATIVE_MISMATCH", "The saved solver verdicts differ.")
    board_url = replayed["data"].get("board_url")
    if native["verdict"] != verdict or native["board_url"] != board_url or native["sources"] != replayed["sources"]:
        raise projection.ConnectRefusal("ADAPTER_NATIVE_MISMATCH", "The saved verdict, board URL, or sources differ from replay.")
    return projection.envelope(
        {
            "status": "ADAPTER_REPLAY_MATCH",
            "case_id": case_id,
            "verdict": verdict,
            "legacy_preserved": True,
            "receipt": receipt,
            "board_url": board_url,
        },
        sources=replayed["sources"],
    )
