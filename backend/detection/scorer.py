"""Heuristic Risk Scoring Engine for ScamLens (Phase 4).

Combines Stage 1 Approach findings and Stage 2 Hook findings into a
transparent 0-100 risk score without double-counting.
"""

from __future__ import annotations

from typing import Any

TRUSTED_IDENTITIES = {
    "Bank",
    "Police",
    "Government authority",
    "Courier/delivery company",
    "Employer/recruiter",
    "Investment company",
    "Family member/known person",
    "Customer support",
}


def get_risk_level(score: int) -> str:
    """Map numeric 0-100 score to ScamLens risk band."""
    if score >= 75:
        return "Critical"
    if score >= 50:
        return "High"
    if score >= 25:
        return "Moderate"
    return "Low"


def _build_recommendations(
    approach: dict[str, Any],
    hook_names: set[str],
    risk_level: str,
) -> list[str]:
    """Generate actionable, non-prescriptive protective recommendations."""
    recs: list[str] = []
    actions = set(approach.get("requested_actions", []))
    claimed = approach.get("claimed_identity", "Other/unknown")

    if actions & {"OTP", "PIN", "Password", "Login credentials", "Bank details"} or (
        "OTP/PIN/password pressure" in hook_names
    ):
        recs.append(
            "Never share OTPs, PINs, passwords, or card/account details in response to unsolicited messages."
        )

    if actions & {"Clicking a suspicious URL", "Payment through a link", "Installing an application"}:
        recs.append(
            "Do not click unverified links or install apps from messages; navigate directly to the official website or app."
        )

    if actions & {"Money transfer", "Advance or registration fee"} or (
        hook_names & {"Advance-fee requests", "Immediate money-transfer pressure"}
    ):
        recs.append(
            "Pause before sending money or paying any registration, customs, or processing fee."
        )

    if claimed in TRUSTED_IDENTITIES and risk_level in {"Moderate", "High", "Critical"}:
        recs.append(
            f"Independently verify this {claimed} claim using an official phone number or website you look up yourself."
        )

    if "Secrecy and isolation" in hook_names:
        recs.append(
            "Consult a trusted family member, friend, or official authority when pressured to keep a request secret."
        )

    if not recs:
        recs.append(
            "No major scam indicators were triggered, but always verify unexpected requests through official channels."
        )

    return recs


def calculate_risk(approach: dict[str, Any], hooks: list[dict[str, Any]]) -> dict[str, Any]:
    """Combine Approach and Hook results into a transparent 0-100 risk assessment."""
    actions = set(approach.get("requested_actions", []))
    scam_categories = set(approach.get("scam_categories", []))
    claimed_identity = approach.get("claimed_identity", "Other/unknown")
    hook_names = {h.get("name", "") for h in hooks}

    contributions: list[dict[str, Any]] = []

    # 1. Credential / secret request (+25)
    if (
        actions & {"OTP", "PIN", "Password", "Login credentials", "Bank details"}
        or "OTP/PIN/password pressure" in hook_names
    ):
        contributions.append(
            {
                "factor": "OTP/PIN/password or credential request",
                "points": 25,
                "reason": "Requests authentication secrets, login credentials, or sensitive banking details.",
            }
        )

    # 2. Payment or advance fee (+20)
    if (
        actions & {"Money transfer", "Advance or registration fee", "Payment through a link"}
        or hook_names & {"Advance-fee requests", "Immediate money-transfer pressure", "Financial pressure"}
    ):
        contributions.append(
            {
                "factor": "Payment or advance-fee pressure",
                "points": 20,
                "reason": "Requests a money transfer, upfront fee, or payment via a link.",
            }
        )

    # 3. Trusted identity impersonation (+20) — only when paired with suspicious signals
    has_suspicious_signals = bool(actions or hook_names or (scam_categories - {"Unknown"}))
    if claimed_identity in TRUSTED_IDENTITIES and has_suspicious_signals:
        target = approach.get("impersonation_target") or claimed_identity
        contributions.append(
            {
                "factor": "Trusted identity impersonation",
                "points": 20,
                "reason": f"Claims to represent a trusted entity ({target}) alongside suspicious requests or pressure.",
            }
        )

    # 4. Threat / fear (+15)
    if hook_names & {"Fear and threats", "Account suspension or arrest threats"}:
        contributions.append(
            {
                "factor": "Threat, fear, or suspension coercion",
                "points": 15,
                "reason": "Uses account suspension, arrest, or legal threat language to force compliance.",
            }
        )

    # 5. Guaranteed or unrealistic returns (+15)
    if (
        "Guaranteed or unrealistic investment returns" in hook_names
        or "Investment scam" in scam_categories
    ):
        contributions.append(
            {
                "factor": "Guaranteed or unrealistic return claim",
                "points": 15,
                "reason": "Promises guaranteed profits or unusually high investment returns.",
            }
        )

    # 6. Urgency / deadline (+10)
    if "Urgency and deadlines" in hook_names:
        contributions.append(
            {
                "factor": "Urgency or strict deadline",
                "points": 10,
                "reason": "Applies time pressure to discourage careful verification.",
            }
        )

    # 7. Secrecy / isolation (+10)
    if "Secrecy and isolation" in hook_names:
        contributions.append(
            {
                "factor": "Secrecy or isolation tactic",
                "points": 10,
                "reason": "Discourages discussing the message with others or official channels.",
            }
        )

    # 8. Suspicious URL or app install (+10)
    if actions & {"Clicking a suspicious URL", "Installing an application"}:
        contributions.append(
            {
                "factor": "Suspicious URL or app installation prompt",
                "points": 10,
                "reason": "Directs the user to an external/shortened link or an app installation.",
            }
        )

    raw_score = sum(item["points"] for item in contributions)
    risk_score = min(100, raw_score)
    risk_level = get_risk_level(risk_score)

    recommendations = _build_recommendations(approach, hook_names, risk_level)

    if contributions:
        top_factors = ", ".join(item["factor"].lower() for item in contributions[:3])
        explanation = (
            f"Assessed as {risk_level} risk ({risk_score}/100) based on {len(contributions)} "
            f"heuristic indicator(s), including {top_factors}."
        )
    else:
        explanation = (
            "Assessed as Low risk (0/100) because no suspicious requests or manipulation hooks were detected. "
            "Low risk does not guarantee safety; always verify unexpected messages independently."
        )

    return {
        "risk_score": risk_score,
        "risk_level": risk_level,
        "score_breakdown": {
            "total": risk_score,
            "uncapped_total": raw_score,
            "max_score": 100,
            "contributions": contributions,
        },
        "recommendations": recommendations,
        "explanation": explanation,
        "disclaimer": (
            "Heuristic assessment only: a Low score does not guarantee a message is safe, "
            "and ScamLens does not verify sender identity."
        ),
    }
