"""Stage 2 Hook Detection Engine for ScamLens.

Identifies psychological manipulation tactics, urgency, threats, secrecy,
and high-pressure financial/credential hooks in suspicious messages.
"""

from __future__ import annotations

import re
from typing import Any

_SECRET_DIGITS_PATTERN = re.compile(r"\b\d{4,16}\b")

# (hook_name, severity, weight_hint, explanation, patterns)
_HOOK_RULES: list[tuple[str, str, int, str, list[re.Pattern[str]]]] = [
    (
        "Urgency and deadlines",
        "medium",
        10,
        "Uses time pressure or strict deadlines to push rapid action before verification.",
        [
            re.compile(
                r"\b(?:urgent(?:ly)?|immediately|right\s+now|within\s+\d+\s+(?:minutes?|hours?|hrs?)|"
                r"today\s+only|last\s+chance|expires?\s+(?:today|soon|in\s+\d+)|act\s+now|asap)\b",
                re.IGNORECASE,
            ),
        ],
    ),
    (
        "Fear and threats",
        "high",
        15,
        "Uses intimidation, legal consequences, or penalty threats to induce panic.",
        [
            re.compile(
                r"\b(?:legal\s+action|prosecution|court\s+summons|police\s+case|penalty|"
                r"severe\s+consequences|blacklisted|permanently\s+closed|frozen)\b",
                re.IGNORECASE,
            ),
        ],
    ),
    (
        "Secrecy and isolation",
        "medium",
        10,
        "Encourages secrecy or discourages consulting family, colleagues, or official channels.",
        [
            re.compile(
                r"\b(?:keep\s+(?:this|it)\s+(?:secret|confidential|between\s+us)|do\s+not\s+(?:tell|inform|share\s+with)\s+(?:anyone|family|bank|police)|"
                r"stay\s+on\s+the\s+(?:line|call)|confidential\s+matter|don't\s+tell\s+anyone)\b",
                re.IGNORECASE,
            ),
        ],
    ),
    (
        "Emotional manipulation",
        "medium",
        10,
        "Appeals to distress, emergency, family loyalty, or sympathy to bypass skepticism.",
        [
            re.compile(
                r"\b(?:in\s+trouble|emergency|hospital|accident|help\s+me|stranded|desperate|"
                r"lost\s+my\s+phone|please\s+trust\s+me|congratulations\s+you\s+won)\b",
                re.IGNORECASE,
            ),
        ],
    ),
    (
        "Financial pressure",
        "medium",
        10,
        "Pressures the target with financial loss, missed payouts, or account charges.",
        [
            re.compile(
                r"\b(?:lose\s+your\s+(?:money|funds|bonus|slot)|forfeit|late\s+fee|"
                r"unclaimed\s+(?:prize|refund|funds)|avoid\s+(?:extra\s+)?charges)\b",
                re.IGNORECASE,
            ),
        ],
    ),
    (
        "Advance-fee requests",
        "high",
        20,
        "Requires an upfront fee before releasing a job, parcel, loan, or prize.",
        [
            re.compile(
                r"\b(?:registration|processing|application|onboarding|customs|clearance|release|security)\s+fee\b",
                re.IGNORECASE,
            ),
            re.compile(r"\bpay\s+(?:a\s+)?(?:small\s+)?fee\b", re.IGNORECASE),
        ],
    ),
    (
        "Guaranteed or unrealistic investment returns",
        "high",
        15,
        "Promises guaranteed profits, risk-free gains, or unusually high returns.",
        [
            re.compile(
                r"\b(?:guaranteed\s+(?:profit|profits|returns)|risk[- ]free\s+returns|"
                r"double\s+your\s+money|\d+%\s+(?:daily|weekly|monthly)\s+returns?|"
                r"earn\s+\$?\d+\s+(?:daily|per\s+day))\b",
                re.IGNORECASE,
            ),
        ],
    ),
    (
        "OTP/PIN/password pressure",
        "critical",
        25,
        "Pressures the recipient to disclose authentication secrets (OTP, PIN, or password).",
        [
            re.compile(
                r"\b(?:share|send|enter|provide|verify|confirm)\b[^.!\n]{0,40}\b(?:otp|pin|password|passcode|cvv)\b",
                re.IGNORECASE,
            ),
        ],
    ),
    (
        "Account suspension or arrest threats",
        "high",
        15,
        "Threatens imminent account suspension, KYC deactivation, or arrest.",
        [
            re.compile(
                r"\b(?:account\s+(?:will\s+be\s+)?(?:suspended|blocked|deactivated|frozen)|"
                r"avoid\s+suspension|arrest\s+warrant|warrant\s+issued|under\s+arrest)\b",
                re.IGNORECASE,
            ),
        ],
    ),
    (
        "Immediate money-transfer pressure",
        "high",
        20,
        "Demands an immediate transfer, deposit, or payment without verification.",
        [
            re.compile(
                r"\b(?:transfer|send|wire|deposit|pay)\b[^.!\n]{0,45}\b(?:immediately|now|today|asap|within\s+\d+)\b",
                re.IGNORECASE,
            ),
            re.compile(
                r"\b(?:immediately|now)\b[^.!\n]{0,30}\b(?:transfer|send|wire|deposit|pay)\b",
                re.IGNORECASE,
            ),
        ],
    ),
]


def _sanitize_phrase(phrase: str) -> str:
    """Redact potential secret numeric codes from matched evidence."""
    cleaned = " ".join(phrase.strip().split())
    return _SECRET_DIGITS_PATTERN.sub("[REDACTED]", cleaned)


def detect_hooks(text: str) -> list[dict[str, Any]]:
    """Detect psychological and pressure hooks in message text."""
    hooks: list[dict[str, Any]] = []

    for hook_name, severity, weight_hint, explanation, patterns in _HOOK_RULES:
        evidence: list[str] = []
        for pattern in patterns:
            for match in pattern.finditer(text):
                snippet = _sanitize_phrase(match.group(0))
                if snippet and snippet not in evidence:
                    evidence.append(snippet)

        if evidence:
            hooks.append(
                {
                    "name": hook_name,
                    "severity": severity,
                    "weight_hint": weight_hint,
                    "explanation": explanation,
                    "evidence": evidence,
                }
            )

    return hooks
