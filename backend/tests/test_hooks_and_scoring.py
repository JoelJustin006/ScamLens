"""Unit and integration tests for ScamLens Phase 4 Hook Detection & Risk Scoring."""

import unittest

from detection.approach import analyze_approach
from detection.hooks import detect_hooks
from detection.scorer import calculate_risk, get_risk_level
from tests.helpers import make_test_app_and_client


def _make_config() -> AppConfig:
    return AppConfig(
        llm_provider="rules",
        groq_api_key="",
        groq_model="",
        ollama_base_url="http://localhost:11434",
        ollama_model="qwen2.5:3b",
        frontend_origin="http://localhost:5174",
    )


class HookDetectionTests(unittest.TestCase):
    """Verify Stage 2 Hook detection across all 10 manipulation categories."""

    def test_detects_urgency_fear_secrecy_and_suspension_threats(self):
        text = (
            "URGENT: Your account will be suspended within 2 hours due to legal action. "
            "Keep this confidential and do not tell anyone."
        )
        hook_names = {h["name"] for h in detect_hooks(text)}
        self.assertIn("Urgency and deadlines", hook_names)
        self.assertIn("Fear and threats", hook_names)
        self.assertIn("Secrecy and isolation", hook_names)
        self.assertIn("Account suspension or arrest threats", hook_names)

    def test_detects_emotional_financial_advance_fee_and_transfer_pressure(self):
        text = (
            "Please help me, I am stranded in an emergency! "
            "Pay a registration fee or transfer money immediately so you don't lose your funds."
        )
        hook_names = {h["name"] for h in detect_hooks(text)}
        self.assertIn("Emotional manipulation", hook_names)
        self.assertIn("Advance-fee requests", hook_names)
        self.assertIn("Immediate money-transfer pressure", hook_names)
        self.assertIn("Financial pressure", hook_names)

    def test_detects_investment_returns_and_otp_pressure(self):
        text = (
            "Guaranteed returns: double your money in 7 days! "
            "Share your OTP 991122 to activate."
        )
        hooks = detect_hooks(text)
        hook_names = {h["name"] for h in hooks}
        self.assertIn("Guaranteed or unrealistic investment returns", hook_names)
        self.assertIn("OTP/PIN/password pressure", hook_names)
        self.assertNotIn("991122", str(hooks))


class RiskScoringTests(unittest.TestCase):
    """Verify heuristic risk scoring, guardrails, and full pipeline integration."""

    def test_risk_bands(self):
        self.assertEqual(get_risk_level(0), "Low")
        self.assertEqual(get_risk_level(24), "Low")
        self.assertEqual(get_risk_level(25), "Moderate")
        self.assertEqual(get_risk_level(49), "Moderate")
        self.assertEqual(get_risk_level(50), "High")
        self.assertEqual(get_risk_level(74), "High")
        self.assertEqual(get_risk_level(75), "Critical")
        self.assertEqual(get_risk_level(100), "Critical")

    def test_urgency_only_guardrail_never_triggers_critical(self):
        text = "Please submit the quarterly report urgently today before 5 PM."
        approach = analyze_approach(text, channel="email")
        hooks = detect_hooks(text)
        scoring = calculate_risk(approach, hooks)

        self.assertEqual(scoring["risk_score"], 10)
        self.assertEqual(scoring["risk_level"], "Low")
        self.assertNotEqual(scoring["risk_level"], "Critical")

    def test_benign_message_is_low_risk_not_labelled_safe(self):
        text = "I visited HDFC Bank this afternoon to update my passbook."
        approach = analyze_approach(text, channel="auto")
        hooks = detect_hooks(text)
        scoring = calculate_risk(approach, hooks)

        self.assertEqual(scoring["risk_score"], 0)
        self.assertEqual(scoring["risk_level"], "Low")
        self.assertIn("does not guarantee", scoring["disclaimer"].lower())

    def test_critical_scam_capped_at_100_without_double_counting(self):
        text = (
            "URGENT HDFC Bank KYC Alert: Your account will be suspended today! "
            "Keep this secret, click https://bit.ly/kyc-fake, share your OTP and PIN, "
            "and transfer money immediately or pay a registration fee for guaranteed returns."
        )
        approach = analyze_approach(text, channel="sms")
        hooks = detect_hooks(text)
        scoring = calculate_risk(approach, hooks)

        self.assertLessEqual(scoring["risk_score"], 100)
        self.assertEqual(scoring["risk_level"], "Critical")
        self.assertTrue(len(scoring["score_breakdown"]["contributions"]) >= 5)

    def test_full_pipeline_api_response(self):
        tmp_dir, _app, client = make_test_app_and_client()
        self.addCleanup(tmp_dir.cleanup)

        resp = client.post(
            "/api/analyze",
            json={
                "text": (
                    "FedEx Alert: Your package is held at customs. "
                    "Pay a customs fee immediately via https://fedex-clear.example.com/pay"
                ),
                "channel": "sms",
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "completed")
        self.assertGreaterEqual(data["risk_score"], 50)
        self.assertIn(data["risk_level"], {"High", "Critical"})
        self.assertTrue(len(data["hooks"]) > 0)
        self.assertTrue(len(data["recommendations"]) > 0)
        self.assertTrue(len(data["score_breakdown"]["contributions"]) > 0)


if __name__ == "__main__":
    unittest.main()
