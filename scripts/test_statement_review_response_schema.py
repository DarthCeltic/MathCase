from __future__ import annotations

import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry, Resource


class StatementReviewResponseSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        root = Path(__file__).resolve().parents[1]
        cls.schema = json.loads(
            (root / "schemas" / "statement-review-response-v1.schema.json").read_text(encoding="utf-8")
        )
        attestation = json.loads(
            (root / "schemas" / "reviewer-attestation-v1.schema.json").read_text(encoding="utf-8")
        )
        Draft202012Validator.check_schema(cls.schema)
        registry = Registry().with_resource(attestation["$id"], Resource.from_contents(attestation))
        cls.validator = Draft202012Validator(cls.schema, registry=registry)

    @staticmethod
    def response() -> dict[str, object]:
        statement_digest = "a" * 64
        recorded_at = "2026-10-25T20:42:00Z"
        return {
            "schema_version": "mathcase-statement-review-response-v1",
            "status": "UNVERIFIED_RESPONSE_DRAFT",
            "problem_id": "mathlib_mul_one_div",
            "problem_statement_sha256": statement_digest,
            "request_sha256": "b" * 64,
            "reviewer": {
                "reviewer_id": "synthetic-browser-test",
                "issuer": "Synthetic QA fixture",
                "subject": "not-a-person",
            },
            "recorded_at": recorded_at,
            "disposition": "PASS",
            "back_translation": "Synthetic schema fixture; no human review was performed.",
            "rationale": "This fixture validates shape only.",
            "differences": [],
            "unresolved_assumptions": [],
            "reviewer_attestation": {
                "schema_version": "mathcase-reviewer-attestation-v1",
                "evidence_id": "synthetic_attestation_1",
                "reviewer_id": "synthetic-browser-test",
                "issuer": "Synthetic QA fixture",
                "subject": "not-a-person",
                "problem_statement_sha256": statement_digest,
                "recorded_at": recorded_at,
            },
            "response_schema": "schemas/statement-review-response-v1.schema.json",
            "trust_registry_schema": "schemas/reviewer-trust-registry-v1.schema.json",
            "boundary": {
                "identity_status": "NOT_VERIFIED",
                "gate_effect": "NONE",
                "queue_effect": "NONE",
                "training_use": "NOT_AUTHORIZED",
            },
        }

    def test_valid_unverified_response_resolves_attestation_schema(self) -> None:
        self.validator.validate(self.response())

    def test_out_of_scope_is_a_recorded_reviewer_disposition(self) -> None:
        response = self.response()
        response["disposition"] = "OUT_OF_SCOPE"
        self.validator.validate(response)

    def test_response_requires_its_schema_binding_and_fail_closed_boundary(self) -> None:
        missing_binding = self.response()
        del missing_binding["response_schema"]
        with self.assertRaises(ValidationError):
            self.validator.validate(missing_binding)

        unauthorized_training = self.response()
        unauthorized_training["boundary"]["training_use"] = "AUTHORIZED"  # type: ignore[index]
        with self.assertRaises(ValidationError):
            self.validator.validate(unauthorized_training)


if __name__ == "__main__":
    unittest.main()
