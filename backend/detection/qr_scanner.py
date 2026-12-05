"""Local QR Code & Image Scanner for ScamLens (Phase 5).

Validates uploaded images in memory (JPG/JPEG, PNG, WEBP, max 5 MB),
decodes QR codes locally using OpenCV, and forwards any decoded URL
to the local URL checker without ever saving files or opening URLs.
"""

from __future__ import annotations

import io
import re
from typing import Any

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

from detection.url_checker import analyze_url, validate_and_parse_url

MAX_IMAGE_BYTES = 5 * 1024 * 1024
SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

_WIFI_PASS_RE = re.compile(r"(P:)([^;]+)(;)", re.IGNORECASE)
_URL_START_RE = re.compile(r"^(?:https?://|www\.)", re.IGNORECASE)


def _classify_qr_content(decoded_text: str) -> str:
    """Classify decoded QR payload into url, upi, wifi, tel, or text."""
    stripped = decoded_text.strip()
    lower = stripped.lower()
    if _URL_START_RE.match(stripped):
        return "url"
    if lower.startswith("upi://"):
        return "upi_payment"
    if lower.startswith("wifi:"):
        return "wifi_config"
    if lower.startswith("tel:"):
        return "phone_link"
    if lower.startswith("mailto:"):
        return "email_link"

    valid_url, _, _ = validate_and_parse_url(stripped)
    if valid_url and "." in stripped and " " not in stripped:
        return "url"
    return "plain_text"


def _mask_sensitive_qr_fields(decoded_text: str, content_type: str) -> str:
    """Mask Wi-Fi passwords or sensitive tokens before returning decoded content."""
    if content_type == "wifi_config":
        return _WIFI_PASS_RE.sub(r"\1[REDACTED]\3", decoded_text)
    return decoded_text


def scan_qr_image(file_bytes: bytes, filename: str = "") -> dict[str, Any]:
    """Validate an uploaded image in memory and scan it for QR codes."""
    if not file_bytes:
        raise ValueError("Uploaded image file is empty.")

    if len(file_bytes) > MAX_IMAGE_BYTES:
        raise ValueError("Image exceeds maximum allowed size of 5 MB.")

    if filename:
        lower_name = filename.lower()
        if "." in lower_name:
            ext = "." + lower_name.rsplit(".", 1)[-1]
            if ext not in SUPPORTED_EXTENSIONS:
                raise ValueError("Unsupported file extension. Allowed: JPG, JPEG, PNG, WEBP.")

    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            img_format = (img.format or "").upper()
            if img_format not in SUPPORTED_FORMATS:
                raise ValueError("Unsupported image format. Allowed: JPG/JPEG, PNG, WEBP.")
            img.verify()

        with Image.open(io.BytesIO(file_bytes)) as img:
            rgb_img = img.convert("RGB")
            width, height = rgb_img.size
            np_img = np.array(rgb_img)
    except ValueError:
        raise
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Corrupted or unreadable image file.") from exc

    bgr_img = cv2.cvtColor(np_img, cv2.COLOR_RGB2BGR)
    detector = cv2.QRCodeDetector()
    decoded_text, points, _ = detector.detectAndDecode(bgr_img)

    if not decoded_text:
        return {
            "scan_status": "no_qr_detected",
            "qr_detected": False,
            "image_info": {"format": img_format, "width": width, "height": height},
            "content_type": None,
            "decoded_content": None,
            "url_analysis": None,
            "risk_score": None,
            "risk_level": None,
            "recommendations": [
                "No QR code was detected in this image. Ensure the QR code is sharp and uncropped.",
                "If this image came from an untrusted source, verify any embedded text or links manually.",
            ],
            "limitations": [
                "Local QR decoding only; OCR on arbitrary image text is not performed in this MVP.",
            ],
        }

    content_type = _classify_qr_content(decoded_text)
    safe_content = _mask_sensitive_qr_fields(decoded_text, content_type)

    url_analysis = None
    risk_score = None
    risk_level = None
    recommendations = [
        "Successful QR decoding does not mean the destination or payload is safe.",
        "Always inspect the decoded destination before opening links or approving payments.",
    ]

    if content_type == "url":
        try:
            url_analysis = analyze_url(decoded_text)
            risk_score = url_analysis["risk_score"]
            risk_level = url_analysis["risk_level"]
            recommendations = url_analysis["recommendations"]
        except ValueError:
            url_analysis = None
    elif content_type == "upi_payment":
        recommendations.append(
            "Verify the payee name and amount carefully before authorizing any UPI QR payment."
        )

    return {
        "scan_status": "decoded",
        "qr_detected": True,
        "qr_box_detected": points is not None,
        "image_info": {"format": img_format, "width": width, "height": height},
        "content_type": content_type,
        "decoded_content": safe_content,
        "url_analysis": url_analysis,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "recommendations": recommendations,
        "limitations": [
            "ScamLens never opens decoded QR URLs or executes embedded payloads.",
            "A successfully decoded QR code is not verified as safe.",
        ],
    }
