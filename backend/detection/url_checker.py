"""Safe local URL Fraud Checker for ScamLens (Phase 5).

Analyses URLs purely via local parsing and deterministic heuristics.
Never fetches, opens, redirects, or executes submitted URLs.
"""

from __future__ import annotations

import ipaddress
import re
from typing import Any
from urllib.parse import urlparse

from detection.scorer import get_risk_level

URL_SHORTENERS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "ow.ly",
    "rb.gy",
    "cutt.ly",
    "is.gd",
    "shorturl.at",
    "rebrand.ly",
    "buff.ly",
}

SUSPICIOUS_TLDS = {
    "xyz",
    "top",
    "click",
    "tk",
    "ml",
    "ga",
    "cf",
    "gq",
    "buzz",
    "work",
    "zip",
    "mov",
}

KNOWN_BRANDS = (
    "hdfc",
    "sbi",
    "icici",
    "axis",
    "kotak",
    "paypal",
    "amazon",
    "google",
    "microsoft",
    "apple",
    "netflix",
    "fedex",
    "dhl",
    "usps",
    "ups",
    "whatsapp",
    "instagram",
    "facebook",
)

LOOKALIKE_BRAND_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("paypal", re.compile(r"paypa[1l]|p[a@]ypal", re.IGNORECASE)),
    ("amazon", re.compile(r"arnazon|amaz0n|am[a@]zon", re.IGNORECASE)),
    ("google", re.compile(r"g00gle|goog1e", re.IGNORECASE)),
    ("microsoft", re.compile(r"micros0ft|rnicrosoft", re.IGNORECASE)),
    ("apple", re.compile(r"app1e|appl3", re.IGNORECASE)),
    ("hdfc", re.compile(r"hdf[c0]-|hdfcbank-", re.IGNORECASE)),
    ("sbi", re.compile(r"sbi-|onlinesbi-", re.IGNORECASE)),
]

DANGEROUS_EXTENSIONS = (
    ".exe",
    ".apk",
    ".scr",
    ".bat",
    ".cmd",
    ".msi",
    ".js",
    ".vbs",
    ".hta",
    ".ps1",
    ".zip",
    ".rar",
)

SENSITIVE_PATH_KEYWORDS = (
    "login",
    "signin",
    "verify",
    "kyc",
    "secure",
    "update",
    "account",
    "password",
    "otp",
    "wallet",
    "claim",
    "refund",
    "customs",
    "payment",
    "pay",
)

_PERCENT_ENCODING_RE = re.compile(r"%[0-9A-Fa-f]{2}")


def _is_ip_address(host: str) -> bool:
    """Return True if host is an IPv4 or IPv6 literal."""
    cleaned = host.strip("[]")
    try:
        ipaddress.ip_address(cleaned)
        return True
    except ValueError:
        return False


def validate_and_parse_url(raw_url: str) -> tuple[bool, Any, str]:
    """Validate and parse a URL safely without network access."""
    candidate = (raw_url or "").strip()
    if not candidate:
        return False, None, "URL must not be empty."
    if any(ch.isspace() for ch in candidate):
        return False, None, "URL must not contain whitespace."

    if "://" not in candidate:
        candidate = f"http://{candidate}"

    try:
        parsed = urlparse(candidate)
    except ValueError:
        return False, None, "Malformed URL syntax."

    if parsed.scheme.lower() not in {"http", "https"}:
        return False, None, "Only HTTP and HTTPS URLs are supported."

    if not parsed.netloc or not parsed.hostname:
        return False, None, "URL must include a valid hostname."

    host = parsed.hostname.lower()
    if not _is_ip_address(host) and "." not in host:
        return False, None, "Hostname must be a valid domain or IP address."

    try:
        _ = parsed.port
    except ValueError:
        return False, None, "URL contains an invalid port."

    return True, parsed, ""


def analyze_url(raw_url: str) -> dict[str, Any]:
    """Run local deterministic URL fraud heuristics."""
    valid, parsed, err = validate_and_parse_url(raw_url)
    if not valid:
        raise ValueError(err)

    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    port = parsed.port
    path = parsed.path or "/"
    query = parsed.query or ""
    full_path = f"{path}?{query}" if query else path
    labels = [lbl for lbl in host.split(".") if lbl]
    tld = labels[-1] if labels and not _is_ip_address(host) else ""
    subdomain_count = max(0, len(labels) - 2) if not _is_ip_address(host) else 0

    normalized_url = f"{scheme}://{parsed.netloc}{path}"
    if query:
        normalized_url = f"{normalized_url}?{query}"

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

    # 1. IP-address-based URL
    if _is_ip_address(host):
        add_indicator(
            "IP-address-based URL",
            "high",
            25,
            "Uses a raw IP address instead of a registered domain name, common in ad-hoc phishing links.",
            host,
        )

    # 2. Suspicious URL shorteners
    if host in URL_SHORTENERS:
        add_indicator(
            "URL shortener",
            "medium",
            15,
            "Uses a link shortener that hides the true destination domain.",
            host,
        )

    # 3 & 4. Lookalike & misspelled brand patterns
    lookalike_hit = False
    for brand, pattern in LOOKALIKE_BRAND_PATTERNS:
        if pattern.search(host):
            lookalike_hit = True
            add_indicator(
                "Lookalike or misspelled brand domain",
                "high",
                25,
                f"Hostname resembles or mimics '{brand}' using character substitution or hyphenated prefixing.",
                host,
            )
            break

    if not lookalike_hit and not _is_ip_address(host):
        registered = labels[-2] if len(labels) >= 2 else host
        for brand in KNOWN_BRANDS:
            if brand in host and registered != brand and not host.endswith(f".{brand}.com"):
                add_indicator(
                    "Misleading brand name in domain",
                    "high",
                    20,
                    f"Brand keyword '{brand}' appears inside an unrelated or unofficial domain structure.",
                    host,
                )
                break

    # 5. Excessive or unusual subdomains
    if subdomain_count >= 3:
        add_indicator(
            "Excessive subdomains",
            "medium",
            10,
            f"Hostname contains {subdomain_count} subdomain levels, which can obscure the actual root domain.",
            host,
        )

    # 6. Suspicious '@' in URL authority
    if "@" in parsed.netloc:
        add_indicator(
            "Embedded '@' in URL",
            "high",
            20,
            "Contains '@' in the URL authority, which can mislead users about the actual destination host.",
            parsed.netloc,
        )

    # 7. Unusual port
    if port is not None and port not in (80, 443):
        add_indicator(
            "Unusual network port",
            "medium",
            15,
            f"Specifies non-standard port {port} instead of standard HTTP/HTTPS ports.",
            f":{port}",
        )

    # 8. Punycode / Unicode domain patterns
    if "xn--" in host or any(ord(ch) > 127 for ch in host):
        add_indicator(
            "Punycode or non-ASCII domain",
            "medium",
            15,
            "Uses Punycode ('xn--') or Unicode characters that may represent homograph spoofing.",
            host,
        )

    # 9. Excessive URL encoding
    encoded_matches = _PERCENT_ENCODING_RE.findall(raw_url)
    if len(encoded_matches) >= 4:
        add_indicator(
            "Excessive URL encoding",
            "medium",
            10,
            f"Contains {len(encoded_matches)} percent-encoded sequences, which can obfuscate parameters or paths.",
            f"{len(encoded_matches)} encoded sequences",
        )

    # 10. Unusual or misleading file extensions
    lower_path = path.lower()
    for ext in DANGEROUS_EXTENSIONS:
        if lower_path.endswith(ext):
            add_indicator(
                "Executable or archive file extension",
                "high",
                20,
                f"Path ends with '{ext}', which may trigger a file or app download.",
                ext,
            )
            break

    # 11. HTTP vs HTTPS (informational, low weight)
    if scheme == "http":
        add_indicator(
            "Unencrypted HTTP scheme",
            "low",
            5,
            "Uses unencrypted HTTP rather than HTTPS. HTTP alone does not prove malice, and HTTPS does not prove safety.",
            "http://",
        )

    # 12. Suspicious domain + path combination
    lower_full = full_path.lower()
    matched_keywords = [kw for kw in SENSITIVE_PATH_KEYWORDS if kw in lower_full]
    if matched_keywords and (tld in SUSPICIOUS_TLDS or host in URL_SHORTENERS or _is_ip_address(host) or "-" in host):
        add_indicator(
            "Suspicious domain and path combination",
            "medium",
            15,
            f"Combines sensitive action keywords ({', '.join(matched_keywords[:3])}) with an elevated-risk domain pattern.",
            ", ".join(matched_keywords[:3]),
        )

    risk_score = min(100, sum(item["points"] for item in indicators))
    risk_level = get_risk_level(risk_score)
    evidence = [ev for item in indicators for ev in item["evidence"]]

    if indicators:
        explanation = (
            f"URL assessed as {risk_level} risk ({risk_score}/100) with {len(indicators)} "
            f"heuristic indicator(s) observed from local URL structure."
        )
    else:
        explanation = (
            "URL assessed as Low risk (0/100) with no structural red flags detected locally. "
            "HTTPS and clean structure do not guarantee a site is legitimate."
        )

    recommendations = [
        "Do not enter passwords, OTPs, or payment details unless you independently verified the domain.",
        "Navigate to banks, couriers, or official services via bookmarks or official apps instead of links.",
    ]
    if host in URL_SHORTENERS:
        recommendations.append("Avoid clicking shortened links from unsolicited messages.")

    limitations = [
        "Local structural analysis only: ScamLens did not fetch, open, or follow redirects for this URL.",
        "HTTP alone does not prove a website is malicious, and HTTPS does not prove a website is safe.",
        "Suspicious URL indicators are heuristic signals and not definitive proof of phishing.",
    ]

    return {
        "normalized_url": normalized_url,
        "hostname": host,
        "domain_info": {
            "scheme": scheme,
            "port": port,
            "tld": tld,
            "subdomain_count": subdomain_count,
            "path": path,
            "is_ip": _is_ip_address(host),
        },
        "indicators": indicators,
        "evidence": evidence,
        "explanation": explanation,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "recommendations": recommendations,
        "limitations": limitations,
    }
