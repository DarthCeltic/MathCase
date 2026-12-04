"""MCP output schemas retain the legacy success and refusal wire envelopes."""

from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, RootModel


class Payload(BaseModel):
    model_config = ConfigDict(extra="allow", strict=True)


class Matches(Payload):
    matches: list[dict[str, str]]


class CatalogMatches(Payload):
    """Catalog rows retain typed registry metadata for MCP clients."""

    # Discovery includes booleans, evidence tags, and a bounded package
    # contract object. Legacy case-specific search keeps Matches above.
    matches: list[dict[str, Any]]


class Evidence(Payload):
    case_id: str
    scope: str
    example_input: dict[str, Any]
    citation: str


class FractionCheck(Payload):
    verdict: Literal["IDENTITY_VERIFIED", "IDENTITY_FALSE"]
    statement: str
    cross_products: dict[str, str]
    receipt: dict[str, Any]
    board_url: str


class MidpointCheck(Payload):
    status: Literal["RIGHT_ANGLE_EQUAL_DISTANCES", "NOT_RIGHT_ANGLE"]
    computed: dict[str, Any]
    receipt: dict[str, Any]
    board_url: str


class PipelineState(Payload):
    pipeline: dict[str, Any]
    checkpoint: dict[str, Any]
    next_actions: list[str]
    cost_policy: dict[str, Any]
    board_url: str


class ArithmeticReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_id: Literal["mathcase-rational-equality-v1"] = Field(alias="schema")
    claim: str
    left: str
    right: str
    verdict: Literal["ARITHMETIC_TRUE", "ARITHMETIC_FALSE"]
    receipt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ArithmeticCheck(Payload):
    verdict: Literal["ARITHMETIC_TRUE", "ARITHMETIC_FALSE"]
    receipt: ArithmeticReceipt


class ReceiptReplay(Payload):
    verdict: Literal["RECEIPT_VERIFIED"]
    receipt: ArithmeticReceipt


T = TypeVar("T", bound=Payload)


class Success(Payload, Generic[T]):
    contract: Literal["mathcase-connect-v1"]
    sources: list[str]
    data: T


class Refusal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    contract: Literal["mathcase-connect-v1"]
    refused: Literal[True]
    code: str
    why: str


class Result(RootModel[Success[T] | Refusal], Generic[T]):
    model_config = ConfigDict(json_schema_extra={"type": "object"})
