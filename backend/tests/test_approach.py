"""Unit and integration tests for ScamLens Phase 3 Approach Detection Engine."""

import unittest

from detection.approach import analyze_approach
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


class ApproachDetectionTests(unittest.TestCase):
    """Verify Stage 1 Approach detection across scam and benign scenarios."""

    def test_1_fake_bank_kyc_sms(self):
        text = (
            "Dear customer, your HDFC Bank account KYC has expired. "
            "Click https://bit.ly/hdfc-kyc-now and share your OTP to avoid suspension."
        )
        result = analyze_approach(text, channel="sms")

        self.assertEqual(result["channel"], "SMS")
        self.assertEqual(result["claimed_identity"], "Bank")
        self.assertIn("HDFC", result["impersonation_target"].upper())
        self.assertIn("KYC/banking fraud", result["scam_categories"])
        self.assertIn("OTP", result["requested_actions"])
        self.assertIn("Clicking a suspicious URL", result["requested_actions"])
        self.assertTrue(len(result["evidence"]) > 0)

    def test_2_whatsapp_job_registration_offer(self):
        text = (
            "Hi! Our HR team found your profile on WhatsApp for a work from home part-time job. "
            "Pay a registration fee of $25 to start earning $300 daily."
        )
        result = analyze_approach(text, channel="auto")

        self.assertEqual(result["channel"], "WhatsApp")
        self.assertEqual(result["claimed_identity"], "Employer/recruiter")
        self.assertIn("Job scam", result["scam_categories"])
        self.assertIn("Advance or registration fee", result["requested_actions"])
        self.assertIn("Payment/advance-fee scam", result["scam_categories"])

    def test_3_fake_courier_payment_message(self):
        text = (
            "FedEx Alert: Your package is held at customs. "
            "Pay a customs fee via our payment link https://fedex-clear.example.com/pay"
        )
        result = analyze_approach(text, channel="sms")

        self.assertEqual(result["channel"], "SMS")
        self.assertEqual(result["claimed_identity"], "Courier/delivery company")
        self.assertEqual(result["impersonation_target"], "FedEx")
        self.assertIn("Courier scam", result["scam_categories"])
        self.assertIn("Advance or registration fee", result["requested_actions"])
        self.assertIn("Payment through a link", result["requested_actions"])

    def test_4_fake_police_impersonation_message(self):
        text = (
            "Caller: This is Cyber Crime Police Department. An arrest warrant has been issued. "
            "Transfer money immediately to settle the penalty and share your Aadhaar."
        )
        result = analyze_approach(text, channel="auto")

        self.assertEqual(result["channel"], "Phone-call transcript")
        self.assertEqual(result["claimed_identity"], "Police")
        self.assertIn("Police", result["impersonation_target"])
        self.assertIn("Impersonation scam", result["scam_categories"])
        self.assertIn("Money transfer", result["requested_actions"])
        self.assertIn("Sharing personal information", result["requested_actions"])

    def test_5_investment_offer(self):
        text = (
            "Apex Capital trading platform guarantees 40% weekly returns on crypto investment. "
            "Deposit funds today to double your money."
        )
        result = analyze_approach(text, channel="social")

        self.assertEqual(result["channel"], "Social media")
        self.assertEqual(result["claimed_identity"], "Investment company")
        self.assertEqual(result["impersonation_target"], "Apex Capital")
        self.assertIn("Investment scam", result["scam_categories"])
        self.assertIn("Money transfer", result["requested_actions"])

    def test_6_email_requesting_account_credentials(self):
        text = (
            "Subject: Urgent Security Alert\n"
            "From: support@paypal-security.example\n"
            "Please sign in and enter your password and username and password to verify your account."
        )
        result = analyze_approach(text, channel="auto")

        self.assertEqual(result["channel"], "Email")
        self.assertIn("Credential theft", result["scam_categories"])
        self.assertIn("Password", result["requested_actions"])
        self.assertIn("Login credentials", result["requested_actions"])

    def test_7_website_advertisement_with_suspicious_payment_request(self):
        text = (
            "Sponsored ad: Limited-time online offer! "
            "Click here https://deal-now.example.com and complete payment via the link below."
        )
        result = analyze_approach(text, channel="auto")

        self.assertEqual(result["channel"], "Website")
        self.assertIn("Fake website/advertisement", result["scam_categories"])
        self.assertIn("Payment through a link", result["requested_actions"])
        self.assertIn("Clicking a suspicious URL", result["requested_actions"])

    def test_8_normal_delivery_update_is_benign(self):
        text = "Your FedEx package #12345 is out for delivery today between 2 PM and 5 PM."
        result = analyze_approach(text, channel="sms")

        self.assertEqual(result["channel"], "SMS")
        self.assertEqual(result["claimed_identity"], "Courier/delivery company")
        self.assertEqual(result["requested_actions"], [])
        self.assertEqual(result["scam_categories"], ["Unknown"])
        self.assertEqual(result["indicators"], [])

    def test_9_benign_bank_mention_is_not_classified_as_fraud(self):
        text = "I visited HDFC Bank this afternoon to update my passbook and check my balance."
        result = analyze_approach(text, channel="auto")

        self.assertEqual(result["claimed_identity"], "Bank")
        self.assertEqual(result["requested_actions"], [])
        self.assertEqual(result["scam_categories"], ["Unknown"])
        self.assertEqual(result["indicators"], [])

    def test_10_unknown_or_ambiguous_message(self):
        text = "Hey, are we still meeting at 5?"
        result = analyze_approach(text, channel="auto")

        self.assertEqual(result["channel"], "Other/unknown")
        self.assertEqual(result["claimed_identity"], "Other/unknown")
        self.assertEqual(result["requested_actions"], [])
        self.assertEqual(result["scam_categories"], ["Unknown"])
        self.assertEqual(result["indicators"], [])

    def test_api_integration_and_secret_redaction(self):
        tmp_dir, _app, client = make_test_app_and_client()
        self.addCleanup(tmp_dir.cleanup)

        resp = client.post(
            "/api/analyze",
            json={
                "text": "SBI Bank alert: share your OTP 849201 immediately.",
                "channel": "sms",
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()

        self.assertEqual(data["status"], "completed")
        self.assertIsInstance(data["risk_score"], int)
        self.assertIn(data["risk_level"], {"Low", "Moderate", "High", "Critical"})
        self.assertIsInstance(data["hooks"], list)
        self.assertIn("OTP", data["approach"]["requested_actions"])
        # Ensure raw 6-digit OTP is redacted from stored evidence
        self.assertNotIn("849201", str(data["evidence"]))


if __name__ == "__main__":
    unittest.main()
