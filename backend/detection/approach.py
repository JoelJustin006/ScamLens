"""Stage 1 Approach Detection Engine for ScamLens.

Identifies how a message reaches the user (channel), who it claims to be
(claimed identity and impersonation target), relevant scam category indicators,
and requested user actions using deterministic, explainable Python rules.
"""

from __future__ import annotations

import re
from typing import Any

CHANNEL_MAP = {
    "sms": "SMS",
    "whatsapp": "WhatsApp",
    "email": "Email",
    "web": "Website",
    "website": "Website",
    "social": "Social media",
    "voice": "Phone-call transcript",
    "phone": "Phone-call transcript",
    "phone_call": "Phone-call transcript",
    "chat": "Other/unknown",
    "other": "Other/unknown",
}

_URL_PATTERN = re.compile(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+", re.IGNORECASE)
_SHORTENER_PATTERN = re.compile(
    r"\b(?:bit\.ly|tinyurl\.com|t\.co|goo\.gl|ow\.ly|rb\.gy|cutt\.ly|is\.gd)/[^\s]+",
    re.IGNORECASE,
)
_EMAIL_ADDRESS_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SECRET_DIGITS_PATTERN = re.compile(r"\b\d{4,16}\b")

# Ordered rules for cautious channel inference when channel == "auto".
_CHANNEL_INFERENCE_RULES: list[tuple[str, list[re.Pattern[str]]]] = [
    (
        "WhatsApp",
        [
            re.compile(r"\bwhatsapp\b", re.IGNORECASE),
            re.compile(r"\bwa\.me/\S+", re.IGNORECASE),
        ],
    ),
    (
        "Email",
        [
            re.compile(r"(?:^|\n)\s*(?:subject|from|to)\s*:", re.IGNORECASE),
            re.compile(r"\bunsubscribe\b", re.IGNORECASE),
            re.compile(r"\breply to this email\b", re.IGNORECASE),
            _EMAIL_ADDRESS_PATTERN,
        ],
    ),
    (
        "Phone-call transcript",
        [
            re.compile(r"(?:^|\n)\s*(?:caller|agent|officer|representative)\s*:", re.IGNORECASE),
            re.compile(r"\b(?:press\s+\d|recorded\s+call|calling\s+from|on\s+the\s+line)\b", re.IGNORECASE),
        ],
    ),
    (
        "Social media",
        [
            re.compile(r"\b(?:instagram|facebook|telegram|tiktok|twitter|dm\s+me|link\s+in\s+bio)\b", re.IGNORECASE),
        ],
    ),
    (
        "Website",
        [
            re.compile(r"\b(?:sponsored\s+ad|advertisement|checkout\s+page|visit\s+our\s+website|limited[- ]time\s+online\s+offer)\b", re.IGNORECASE),
        ],
    ),
    (
        "SMS",
        [
            re.compile(r"\b(?:sms|text\s+message|reply\s+stop)\b", re.IGNORECASE),
            re.compile(r"\b(?:dear\s+customer|a/c|acct)\b", re.IGNORECASE),
        ],
    ),
]

# Claimed identity patterns and known target extraction patterns.
_IDENTITY_RULES: list[tuple[str, list[re.Pattern[str]], list[re.Pattern[str]]]] = [
    (
        "Bank",
        [
            re.compile(r"\b(?:bank|banking|kyc\s+department|credit\s+card\s+department|debit\s+card)\b", re.IGNORECASE),
            re.compile(r"\b(?:hdfc|sbi|icici|axis|kotak|chase|wells\s+fargo|citibank|hsbc|barclays|bank\s+of\s+america)\b", re.IGNORECASE),
        ],
        [
            re.compile(r"\b((?:hdfc|sbi|icici|axis|kotak|chase|wells\s+fargo|citibank|hsbc|barclays|state\s+bank|bank\s+of\s+america)(?:\s+bank)?)\b", re.IGNORECASE),
        ],
    ),
    (
        "Police",
        [
            re.compile(r"\b(?:police|cyber\s*crime|law\s+enforcement|crime\s+branch|narcotics|constable|inspector)\b", re.IGNORECASE),
        ],
        [
            re.compile(r"\b((?:cyber\s*crime|local|federal|national)?\s*police(?:\s+department)?)\b", re.IGNORECASE),
            re.compile(r"\b(crime\s+branch)\b", re.IGNORECASE),
        ],
    ),
    (
        "Government authority",
        [
            re.compile(r"\b(?:irs|hmrc|income\s+tax|tax\s+authority|customs\s+(?:department|office|authority|agency)|immigration|social\s+security|government|ministry|passport\s+office)\b", re.IGNORECASE),
        ],
        [
            re.compile(r"\b(irs|hmrc|income\s+tax(?:\s+department)?|social\s+security(?:\s+administration)?|customs(?:\s+department)?)\b", re.IGNORECASE),
        ],
    ),
    (
        "Courier/delivery company",
        [
            re.compile(r"\b(?:courier|parcel|package|delivery|shipment|postal|freight)\b", re.IGNORECASE),
            re.compile(r"\b(?:fedex|dhl|ups|usps|royal\s+mail|blue\s*dart|india\s+post|aramex)\b", re.IGNORECASE),
        ],
        [
            re.compile(r"\b(fedex|dhl|ups|usps|royal\s+mail|blue\s*dart|india\s+post|aramex)\b", re.IGNORECASE),
        ],
    ),
    (
        "Employer/recruiter",
        [
            re.compile(r"\b(?:hr\s+team|recruiter|hiring\s+manager|talent\s+acquisition|job\s+offer|work\s+from\s+home|part[- ]time\s+job)\b", re.IGNORECASE),
        ],
        [
            re.compile(r"\b(hr\s+department|recruitment\s+team|hiring\s+team)\b", re.IGNORECASE),
        ],
    ),
    (
        "Investment company",
        [
            re.compile(r"\b(?:investment|trading\s+platform|crypto\s+exchange|forex|wealth\s+management|brokerage|guaranteed\s+returns)\b", re.IGNORECASE),
        ],
        [
            re.compile(r"\b([A-Z][A-Za-z0-9]+\s+(?:Capital|Investments|Trading|Crypto|FX))\b"),
        ],
    ),
    (
        "Family member/known person",
        [
            re.compile(r"\b(?:hi\s+mom|hi\s+dad|this\s+is\s+your\s+(?:son|daughter|brother|sister|cousin|friend)|lost\s+my\s+phone|new\s+number)\b", re.IGNORECASE),
        ],
        [
            re.compile(r"\b(mom|dad|son|daughter|brother|sister|friend)\b", re.IGNORECASE),
        ],
    ),
    (
        "Customer support",
        [
            re.compile(r"\b(?:customer\s+support|helpdesk|tech\s+support|support\s+team|service\s+desk)\b", re.IGNORECASE),
            re.compile(r"\b(?:amazon|paypal|microsoft|apple|netflix|google)\s+(?:support|security|team)\b", re.IGNORECASE),
        ],
        [
            re.compile(r"\b((?:amazon|paypal|microsoft|apple|netflix|google)(?:\s+(?:support|security|team))?)\b", re.IGNORECASE),
        ],
    ),
]

# Requested action rules: (action_name, reason, patterns)
_REQUESTED_ACTION_RULES: list[tuple[str, str, list[re.Pattern[str]]]] = [
    (
        "OTP",
        "Message asks the recipient to share or enter a one-time passcode (OTP).",
        [
            re.compile(r"\b(?:share|send|enter|provide|verify|confirm)\b[^.!\n]{0,40}\b(?:otp|one[- ]time\s+pass(?:word|code))\b", re.IGNORECASE),
            re.compile(r"\b(?:otp)\b[^.!\n]{0,30}\b(?:required|needed|code)\b", re.IGNORECASE),
        ],
    ),
    (
        "PIN",
        "Message requests a PIN code.",
        [
            re.compile(r"\b(?:share|send|enter|provide|verify|confirm)\b[^.!\n]{0,35}\b(?:pin|atm\s+pin|upi\s+pin)\b", re.IGNORECASE),
        ],
    ),
    (
        "Password",
        "Message asks for a password or passcode.",
        [
            re.compile(r"\b(?:enter|confirm|reset|update|provide|share)\b[^.!\n]{0,35}\b(?:password|passcode)\b", re.IGNORECASE),
        ],
    ),
    (
        "Login credentials",
        "Message requests account login or sign-in credentials.",
        [
            re.compile(r"\b(?:log\s*in|sign\s*in|verify\s+your\s+account|account\s+credentials|username\s+and\s+password)\b", re.IGNORECASE),
        ],
    ),
    (
        "Bank details",
        "Message asks for bank account, card, or CVV details.",
        [
            re.compile(r"\b(?:bank\s+account\s+(?:number|details)|card\s+number|cvv|iban|routing\s+number|kyc\s+details)\b", re.IGNORECASE),
        ],
    ),
    (
        "Money transfer",
        "Message requests sending or transferring money.",
        [
            re.compile(r"\b(?:transfer|send|wire|deposit)\b[^.!\n]{0,40}\b(?:money|funds|amount|payment|cash|crypto|bitcoin|usdt)\b", re.IGNORECASE),
            re.compile(r"\b(?:fine|penalty|bail|settlement)\s+(?:immediately|now|today)\b", re.IGNORECASE),
        ],
    ),
    (
        "Advance or registration fee",
        "Message asks for an upfront registration, processing, or customs fee.",
        [
            re.compile(r"\b(?:registration|processing|application|onboarding|customs|clearance|release|security)\s+fee\b", re.IGNORECASE),
            re.compile(r"\bpay\s+(?:a\s+)?(?:small\s+)?fee\b", re.IGNORECASE),
        ],
    ),
    (
        "Payment through a link",
        "Message directs the user to complete a payment via a link.",
        [
            re.compile(r"\b(?:pay|complete\s+payment|settle|claim)\b[^.!\n]{0,45}\b(?:link|url|portal|below|here)\b", re.IGNORECASE),
            re.compile(r"\bpayment\s+link\b", re.IGNORECASE),
        ],
    ),
    (
        "Clicking a suspicious URL",
        "Message includes a URL or urges clicking a link.",
        [
            _SHORTENER_PATTERN,
            _URL_PATTERN,
            re.compile(r"\b(?:click\s+(?:here|the\s+link|below)|tap\s+the\s+link)\b", re.IGNORECASE),
        ],
    ),
    (
        "Installing an application",
        "Message instructs the recipient to download or install an app or APK.",
        [
            re.compile(r"\b(?:download|install)\b[^.!\n]{0,40}\b(?:app|application|apk|anydesk|teamviewer|quicksupport)\b", re.IGNORECASE),
        ],
    ),
    (
        "Sharing personal information",
        "Message asks for personal or identity documents.",
        [
            re.compile(r"\b(?:share|send|upload|verify)\b[^.!\n]{0,40}\b(?:aadhaar|pan|ssn|passport|id\s+card|date\s+of\s+birth|personal\s+(?:details|info|information))\b", re.IGNORECASE),
        ],
    ),
]


def _sanitize_evidence(phrase: str) -> str:
    """Redact potential secret numbers or credentials from matched evidence."""
    cleaned = " ".join(phrase.strip().split())
    if _URL_PATTERN.match(cleaned) or _SHORTENER_PATTERN.match(cleaned):
        return cleaned
    return _SECRET_DIGITS_PATTERN.sub("[REDACTED]", cleaned)


def detect_channel(text: str, user_channel: str = "auto") -> tuple[str, str]:
    """Determine communication channel from user input or cautious text inference."""
    normalized = (user_channel or "auto").strip().lower()
    if normalized != "auto" and normalized in CHANNEL_MAP:
        return CHANNEL_MAP[normalized], "user_provided"

    for channel_name, patterns in _CHANNEL_INFERENCE_RULES:
        for pattern in patterns:
            if pattern.search(text):
                return channel_name, "inferred_from_text"

    if _URL_PATTERN.search(text) or _SHORTENER_PATTERN.search(text):
        return "Website", "inferred_from_text"

    return "Other/unknown", "not_determined"


def detect_identity(text: str) -> tuple[str, str]:
    """Identify claimed identity and impersonation target without treating it as verified."""
    for identity_label, identity_patterns, target_patterns in _IDENTITY_RULES:
        if any(p.search(text) for p in identity_patterns):
            target = "Not specified (unverified claim)"
            for target_pattern in target_patterns:
                match = target_pattern.search(text)
                if match:
                    target = match.group(1).strip()
                    break
            return identity_label, target

    return "Other/unknown", ""


def detect_requested_actions(text: str) -> tuple[list[str], list[dict[str, Any]]]:
    """Detect requested actions and build explainable indicator entries."""
    actions: list[str] = []
    indicators: list[dict[str, Any]] = []

    for action_name, reason, patterns in _REQUESTED_ACTION_RULES:
        matched_phrases: list[str] = []
        for pattern in patterns:
            for match in pattern.finditer(text):
                snippet = _sanitize_evidence(match.group(0))
                if snippet and snippet not in matched_phrases:
                    matched_phrases.append(snippet)

        if matched_phrases:
            actions.append(action_name)
            indicators.append(
                {
                    "type": "requested_action",
                    "name": action_name,
                    "reason": reason,
                    "evidence": matched_phrases,
                }
            )

    return actions, indicators


def _has_suspicious_context(text: str, requested_actions: list[str]) -> bool:
    """Return True if the message contains actionable or coercive fraud signals."""
    if requested_actions:
        return True
    coercive_patterns = [
        re.compile(r"\b(?:account\s+(?:suspended|blocked|frozen)|arrest\s+warrant|legal\s+action)\b", re.IGNORECASE),
        re.compile(r"\b(?:guaranteed\s+(?:profit|returns)|double\s+your\s+money)\b", re.IGNORECASE),
        re.compile(r"\b(?:kyc\s+(?:expired|pending|update\s+immediately))\b", re.IGNORECASE),
    ]
    return any(p.search(text) for p in coercive_patterns)


def detect_scam_categories(
    text: str,
    channel: str,
    claimed_identity: str,
    requested_actions: list[str],
) -> tuple[list[str], list[dict[str, Any]]]:
    """Infer scam category indicators only when suspicious signals are present."""
    if not _has_suspicious_context(text, requested_actions):
        return ["Unknown"], []

    categories: list[str] = []
    indicators: list[dict[str, Any]] = []

    def add_category(name: str, reason: str, evidence_phrases: list[str]) -> None:
        if name not in categories:
            categories.append(name)
            indicators.append(
                {
                    "type": "scam_category",
                    "name": name,
                    "reason": reason,
                    "evidence": evidence_phrases,
                }
            )

    action_set = set(requested_actions)

    # KYC / banking fraud
    if claimed_identity == "Bank" and (
        re.search(r"\bkyc\b", text, re.IGNORECASE)
        or action_set & {"OTP", "PIN", "Password", "Login credentials", "Bank details", "Clicking a suspicious URL"}
    ):
        add_category(
            "KYC/banking fraud",
            "Message claims bank/KYC context combined with sensitive credential or link requests.",
            [claimed_identity],
        )

    # Job scam
    if claimed_identity == "Employer/recruiter" or re.search(
        r"\b(?:job\s+offer|work\s+from\s+home|part[- ]time\s+job|earn\s+\$?\d+)\b",
        text,
        re.IGNORECASE,
    ):
        if action_set & {"Advance or registration fee", "Money transfer", "Sharing personal information", "Clicking a suspicious URL"}:
            add_category(
                "Job scam",
                "Message promotes employment or recruitment alongside fee, payment, or link requests.",
                ["job/recruitment offer"],
            )

    # Investment scam
    if claimed_identity == "Investment company" or re.search(
        r"\b(?:guaranteed\s+(?:profit|returns)|double\s+your\s+money|crypto\s+investment|trading\s+profits)\b",
        text,
        re.IGNORECASE,
    ):
        add_category(
            "Investment scam",
            "Message references investment or guaranteed returns with financial action requests.",
            ["investment/returns claim"],
        )

    # Courier scam
    if claimed_identity == "Courier/delivery company" and (
        action_set & {"Payment through a link", "Advance or registration fee", "Money transfer", "Clicking a suspicious URL"}
    ):
        add_category(
            "Courier scam",
            "Message claims a delivery/courier issue and requests payment, a fee, or clicking a link.",
            [claimed_identity],
        )

    # Fake website / advertisement
    if (
        channel == "Website"
        or re.search(r"\b(?:sponsored\s+ad|advertisement|limited[- ]time\s+online\s+offer)\b", text, re.IGNORECASE)
    ) and (action_set & {"Payment through a link", "Clicking a suspicious URL", "Advance or registration fee"}):
        add_category(
            "Fake website/advertisement",
            "Message references a web offer or advertisement directing to a payment or suspicious link.",
            ["website/ad payment prompt"],
        )

    # Impersonation scam
    if claimed_identity in {"Police", "Government authority", "Family member/known person", "Customer support"} and (
        action_set & {"Money transfer", "Advance or registration fee", "OTP", "Password", "Login credentials", "Installing an application", "Sharing personal information"}
        or re.search(r"\b(?:arrest|warrant|legal\s+action|suspended)\b", text, re.IGNORECASE)
    ):
        add_category(
            "Impersonation scam",
            f"Message claims to be {claimed_identity} while requesting sensitive actions or threatening consequences.",
            [claimed_identity],
        )

    # Credential theft
    if action_set & {"OTP", "PIN", "Password", "Login credentials"}:
        add_category(
            "Credential theft",
            "Message requests authentication secrets or login credentials.",
            sorted(action_set & {"OTP", "PIN", "Password", "Login credentials"}),
        )

    # Payment / advance-fee scam
    if action_set & {"Money transfer", "Advance or registration fee", "Payment through a link"}:
        add_category(
            "Payment/advance-fee scam",
            "Message requests a money transfer, upfront fee, or payment via a link.",
            sorted(action_set & {"Money transfer", "Advance or registration fee", "Payment through a link"}),
        )

    if not categories:
        categories.append("Unknown")

    return categories, indicators


def analyze_approach(text: str, channel: str = "auto") -> dict[str, Any]:
    """Run Stage 1 Approach detection on message text and return structured findings."""
    detected_channel, channel_source = detect_channel(text, channel)
    claimed_identity, impersonation_target = detect_identity(text)
    requested_actions, action_indicators = detect_requested_actions(text)
    scam_categories, category_indicators = detect_scam_categories(
        text=text,
        channel=detected_channel,
        claimed_identity=claimed_identity,
        requested_actions=requested_actions,
    )

    indicators = action_indicators + category_indicators

    evidence: list[str] = []
    for item in indicators:
        for phrase in item.get("evidence", []):
            if phrase not in evidence:
                evidence.append(phrase)

    return {
        "channel": detected_channel,
        "channel_source": channel_source,
        "claimed_identity": claimed_identity,
        "impersonation_target": impersonation_target,
        "scam_categories": scam_categories,
        "requested_actions": requested_actions,
        "indicators": indicators,
        "evidence": evidence,
    }
