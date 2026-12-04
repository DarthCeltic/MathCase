"""Explicit, inspectable consent for optional provider routing.

The public MathCase pipeline never uses this module. It exists for callers
that deliberately inject a provider router and want a portable record of what
may leave the local process, which OAuth scopes are involved, and the hard
per-call cost ceiling the user accepted. Tokens and credentials are never
stored in the record.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Mapping


SCHEMA = "mathcase-provider-consent-v1"


def _canonical(value: Mapping[str, Any]) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


@dataclass(frozen=True)
class ProviderConsent:
    """A user-readable grant for one explicit provider route."""

    provider_id: str
    purpose: str
    data_fields: tuple[str, ...]
    oauth_scopes: tuple[str, ...] = ()
    max_cost_usd: Decimal = Decimal("0")
    allow_network: bool = False
    user_confirmed: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.provider_id, str) or not self.provider_id.strip():
            raise ValueError("provider_id must be nonempty")
        if not isinstance(self.purpose, str) or not self.purpose.strip():
            raise ValueError("purpose must be nonempty")
        if not isinstance(self.data_fields, tuple) or not self.data_fields:
            raise ValueError("data_fields must name what may leave the process")
        if any(not isinstance(item, str) or not item.strip() for item in self.data_fields):
            raise ValueError("data_fields must contain nonempty strings")
        if len(set(self.data_fields)) != len(self.data_fields):
            raise ValueError("data_fields must not contain duplicates")
        if not isinstance(self.oauth_scopes, tuple):
            raise ValueError("oauth_scopes must be a tuple")
        if any(not isinstance(item, str) or not item.strip() for item in self.oauth_scopes):
            raise ValueError("oauth_scopes must contain nonempty strings")
        if len(set(self.oauth_scopes)) != len(self.oauth_scopes):
            raise ValueError("oauth_scopes must not contain duplicates")
        if not isinstance(self.max_cost_usd, Decimal) or not self.max_cost_usd.is_finite() or self.max_cost_usd < 0:
            raise ValueError("max_cost_usd must be a finite, nonnegative Decimal")
        if not isinstance(self.allow_network, bool) or not isinstance(self.user_confirmed, bool):
            raise ValueError("allow_network and user_confirmed must be booleans")

    @property
    def consent_id(self) -> str:
        return hashlib.sha256(_canonical(self._payload())).hexdigest()

    def _payload(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "provider_id": self.provider_id,
            "purpose": self.purpose,
            "data_fields": list(self.data_fields),
            "oauth_scopes": list(self.oauth_scopes),
            "max_cost_usd": format(self.max_cost_usd, "f"),
            "allow_network": self.allow_network,
            "user_confirmed": self.user_confirmed,
        }

    def record(self) -> dict[str, Any]:
        """Return a safe disclosure record suitable for a UI or receipt."""
        return {
            **self._payload(),
            "status": "CONSENT_GRANTED" if self.user_confirmed else "PENDING_CONFIRMATION",
            "user_confirmed": self.user_confirmed,
            "consent_id": self.consent_id,
            "credentials_stored": False,
            "note": "OAuth tokens, API keys, prompts, and provider responses are not stored in this record.",
        }

    @classmethod
    def from_record(cls, record: Mapping[str, Any]) -> "ProviderConsent":
        if not isinstance(record, Mapping) or record.get("schema") != SCHEMA:
            raise ValueError("unsupported provider consent record")
        try:
            consent = cls(
                provider_id=record["provider_id"],
                purpose=record["purpose"],
                data_fields=tuple(record["data_fields"]),
                oauth_scopes=tuple(record.get("oauth_scopes", ())),
                max_cost_usd=Decimal(record["max_cost_usd"]),
                allow_network=record["allow_network"],
                user_confirmed=record["user_confirmed"],
            )
        except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
            raise ValueError("invalid provider consent fields") from exc
        if record.get("consent_id") != consent.consent_id:
            raise ValueError("provider consent digest mismatch")
        if record.get("credentials_stored") is not False:
            raise ValueError("provider consent record must not store credentials")
        expected_status = "CONSENT_GRANTED" if consent.user_confirmed else "PENDING_CONFIRMATION"
        if record.get("status") != expected_status:
            raise ValueError("provider consent status does not match confirmation")
        return consent
