"""Local Phone Number Risk & Format Checker for ScamLens (Phase 5).

Validates numbering format and metadata using the `phonenumbers` library.
Explicitly avoids claiming caller identity, SIM status, spoofing, or spam reputation.
"""

from __future__ import annotations

import re
from typing import Any

import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberFormat, PhoneNumberType

from detection.scorer import get_risk_level

_REPEATED_DIGITS_RE = re.compile(r"(\d)\1{5,}")
_SEQUENTIAL_DIGITS = ("0123456789", "1234567890", "9876543210")

EXPLICIT_LIMITATIONS = [
    "Format validation only: ScamLens cannot identify actual caller identity or subscriber ownership.",
    "ScamLens cannot detect SIM status, caller-ID spoofing, or live spam/scam reputation.",
    "An unusual format or pattern indicator is not proof that a number belongs to a scammer.",
]


def check_phone_number(raw_phone: str, country: str = "IN") -> dict[str, Any]:
    """Validate a phone number locally and flag structural/formatting anomalies."""
    cleaned = (raw_phone or "").strip()
    if not cleaned:
        raise ValueError("Phone number must not be empty.")

    region = (country or "IN").strip().upper() or "IN"
    indicators: list[dict[str, Any]] = []

    def add_indicator(name: str, severity: str, points: int, reason: str, evidence_item: str) -> None:
        indicators.append(
            {
                "name": name,
                "severity": severity,
                "points": points,
                "reason": reason,
                "evidence": [evidence_item],
            }
        )

    # Check suspicious non-standard characters before parsing
    if re.search(r"[A-Za-z]", cleaned):
        add_indicator(
            "Alphabetic characters in number",
            "medium",
            15,
            "Phone input contains letters, which is non-standard for direct dialing.",
            cleaned,
        )

    parsed = None
    parse_error = ""
    try:
        parsed = phonenumbers.parse(cleaned, region)
    except NumberParseException as exc:
        parse_error = str(exc)

    if parsed is None:
        add_indicator(
            "Unparseable phone format",
            "high",
            35,
            "Input could not be parsed as a valid phone number for the selected region.",
            parse_error or "invalid syntax",
        )
        risk_score = min(100, sum(i["points"] for i in indicators))
        return {
            "normalized_number": cleaned,
            "country": region,
            "detected_region": None,
            "format_validation": {
                "is_possible": False,
                "is_valid": False,
                "number_type": "unknown",
            },
            "indicators": indicators,
            "evidence": [i["evidence"][0] for i in indicators],
            "explanation": "Number could not be parsed into a standard telephone format.",
            "risk_score": risk_score,
            "risk_level": get_risk_level(risk_score),
            "recommendations": [
                "Verify the country code and digit length before returning any call or message.",
                "Use official directory numbers rather than unverified numbers sent in messages.",
            ],
            "limitations": EXPLICIT_LIMITATIONS,
        }

    is_possible = phonenumbers.is_possible_number(parsed)
    is_valid = phonenumbers.is_valid_number(parsed)
    detected_region = phonenumbers.region_code_for_number(parsed) or region
    num_type = phonenumbers.number_type(parsed)
    e164 = phonenumbers.format_number(parsed, PhoneNumberFormat.E164)
    national_digits = str(parsed.national_number)

    type_labels = {
        PhoneNumberType.MOBILE: "mobile",
        PhoneNumberType.FIXED_LINE: "fixed_line",
        PhoneNumberType.FIXED_LINE_OR_MOBILE: "fixed_line_or_mobile",
        PhoneNumberType.TOLL_FREE: "toll_free",
        PhoneNumberType.PREMIUM_RATE: "premium_rate",
        PhoneNumberType.SHARED_COST: "shared_cost",
        PhoneNumberType.VOIP: "voip",
        PhoneNumberType.PERSONAL_NUMBER: "personal_number",
        PhoneNumberType.PAGER: "pager",
        PhoneNumberType.UAN: "uan",
        PhoneNumberType.VOICEMAIL: "voicemail",
        PhoneNumberType.UNKNOWN: "unknown",
    }
    type_name = type_labels.get(num_type, "unknown")

    if not is_possible:
        add_indicator(
            "Malformed number length",
            "high",
            30,
            f"Digit length ({len(national_digits)}) does not match possible numbering lengths for {detected_region}.",
            f"length {len(national_digits)}",
        )
    elif not is_valid:
        add_indicator(
            "Invalid numbering format",
            "medium",
            25,
            f"Number length is plausible, but prefix/structure is invalid for {detected_region}.",
            e164,
        )

    if detected_region and region and detected_region != region:
        add_indicator(
            "Unexpected country code",
            "medium",
            15,
            f"Number resolves to region '{detected_region}' rather than selected country '{region}'.",
            f"+{parsed.country_code}",
        )

    if num_type in {PhoneNumberType.PREMIUM_RATE, PhoneNumberType.SHARED_COST}:
        add_indicator(
            "Premium-rate or shared-cost prefix",
            "high",
            25,
            f"Numbering metadata classifies this prefix as '{type_name}', which can incur elevated charges.",
            type_name,
        )
    elif num_type == PhoneNumberType.VOIP:
        add_indicator(
            "VoIP numbering prefix",
            "low",
            10,
            "Numbering metadata indicates a VoIP prefix, which is frequently used by internet-based callers.",
            "voip",
        )

    if _REPEATED_DIGITS_RE.search(national_digits):
        add_indicator(
            "Repeated digit pattern",
            "medium",
            15,
            "Contains 6 or more identical consecutive digits, which is unusual for standard subscriber numbers.",
            "repeated digits",
        )

    if any(seq in national_digits for seq in _SEQUENTIAL_DIGITS):
        add_indicator(
            "Sequential digit pattern",
            "medium",
            15,
            "Contains a long sequential digit run (e.g. 1234567890).",
            "sequential digits",
        )

    risk_score = min(100, sum(i["points"] for i in indicators))
    risk_level = get_risk_level(risk_score)
    evidence = [ev for i in indicators for ev in i["evidence"]]

    if indicators:
        explanation = (
            f"Phone format check returned {risk_level} risk ({risk_score}/100) with {len(indicators)} "
            "structural or metadata indicator(s)."
        )
    else:
        explanation = (
            f"Number matches standard {detected_region} ({type_name}) formatting rules. "
            "Valid formatting does not confirm caller identity or trustworthiness."
        )

    recommendations = [
        "Valid numbering format does not verify who is calling or texting.",
        "If someone claims to be from a bank or government agency, hang up and call their official published number.",
    ]
    if num_type in {PhoneNumberType.PREMIUM_RATE, PhoneNumberType.SHARED_COST}:
        recommendations.append("Avoid calling back unfamiliar premium-rate or shared-cost numbers.")

    return {
        "normalized_number": e164,
        "country": region,
        "detected_region": detected_region,
        "format_validation": {
            "is_possible": is_possible,
            "is_valid": is_valid,
            "number_type": type_name,
        },
        "indicators": indicators,
        "evidence": evidence,
        "explanation": explanation,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "recommendations": recommendations,
        "limitations": EXPLICIT_LIMITATIONS,
    }
