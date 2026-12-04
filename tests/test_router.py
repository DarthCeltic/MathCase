from __future__ import annotations

import unittest
from decimal import Decimal

from mathcase.provider_consent import ProviderConsent
from mathcase.router import (
    DeterministicModelRouter,
    ModelRoutePolicy,
    Provider,
    RoutePolicyViolation,
    Task,
)


class ProviderConsentTests(unittest.TestCase):
    def _provider(self) -> Provider:
        return Provider(
            provider_id="demo-provider",
            capabilities=frozenset({Task.PROOF_SUGGESTION}),
            max_cost_usd=Decimal("0.02"),
            uses_network=True,
            generate=lambda prompt: f"proposal for {prompt}",
        )

    def _consent(self, confirmed: bool = True) -> ProviderConsent:
        return ProviderConsent(
            provider_id="demo-provider",
            purpose="suggest a proof outline after the user reviews the disclosure",
            data_fields=("prompt", "formal_target"),
            oauth_scopes=("model:invoke",),
            max_cost_usd=Decimal("0.02"),
            allow_network=True,
            user_confirmed=confirmed,
        )

    def test_pending_consent_is_visible_but_router_refuses(self):
        pending = self._consent(False)
        record = pending.record()
        self.assertEqual(record["status"], "PENDING_CONFIRMATION")
        self.assertEqual(record["oauth_scopes"], ["model:invoke"])
        self.assertFalse(record["credentials_stored"])
        router = DeterministicModelRouter(
            {"demo-provider": self._provider()},
            ModelRoutePolicy(
                {Task.PROOF_SUGGESTION: "demo-provider"},
                max_cost_usd=Decimal("0.02"),
                allow_network=True,
                consent=pending,
            ),
        )
        with self.assertRaisesRegex(RoutePolicyViolation, "explicit provider consent"):
            router.route(Task.PROOF_SUGGESTION, "prove 2 + 2 = 4")

    def test_confirmed_consent_binds_provider_data_and_cost(self):
        consent = self._consent()
        restored = ProviderConsent.from_record(consent.record())
        self.assertEqual(restored, consent)
        router = DeterministicModelRouter(
            {"demo-provider": self._provider()},
            ModelRoutePolicy(
                {Task.PROOF_SUGGESTION: "demo-provider"},
                max_cost_usd=Decimal("0.02"),
                allow_network=True,
                consent=restored,
            ),
        )
        response = router.route(Task.PROOF_SUGGESTION, "prove 2 + 2 = 4")
        self.assertEqual(response.provider_id, "demo-provider")
        self.assertIn("2 + 2", response.text)

    def test_changed_consent_and_missing_prompt_are_refused(self):
        consent = self._consent()
        changed = consent.record()
        changed["max_cost_usd"] = "0.03"
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            ProviderConsent.from_record(changed)
        pending = self._consent(False).record()
        pending["user_confirmed"] = True
        pending["status"] = "CONSENT_GRANTED"
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            ProviderConsent.from_record(pending)
        missing_prompt = ProviderConsent(
            provider_id="demo-provider", purpose="review", data_fields=("formal_target",),
            max_cost_usd=Decimal("0.02"), allow_network=True, user_confirmed=True,
        )
        router = DeterministicModelRouter(
            {"demo-provider": self._provider()},
            ModelRoutePolicy(
                {Task.PROOF_SUGGESTION: "demo-provider"},
                max_cost_usd=Decimal("0.02"), allow_network=True, consent=missing_prompt,
            ),
        )
        with self.assertRaisesRegex(RoutePolicyViolation, "does not disclose the prompt"):
            router.route(Task.PROOF_SUGGESTION, "prove 2 + 2 = 4")


if __name__ == "__main__":
    unittest.main()
