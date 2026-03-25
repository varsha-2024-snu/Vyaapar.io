"""
Gemini-powered receipt extraction service for Stage 2A.

This module exposes a single utility function:
    extract_receipt_data(image_bytes: bytes) -> dict

The function sends receipt image bytes to Gemini (`gemini-1.5-flash`) and
requests strictly formatted JSON financial data, then validates and normalizes
that response for downstream transaction persistence.

Expected normalized output dictionary keys:
- amount (float)
- date (YYYY-MM-DD string)
- category (string)
- description (string)
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from google import genai
from google.genai import types

GEMINI_API_KEY = "AIzaSyDg49wYkzU7_w755rV8eNOnv35I7xnJj-E"
GEMINI_MODEL_NAME = "gemini-flash-lite-latest"


RECEIPT_EXTRACTION_PROMPT = """
You are a financial data extraction assistant.
Extract transaction data from the provided receipt image.

Return ONLY a JSON object with exactly these keys:
- amount: number (float)
- date: string in YYYY-MM-DD format
- category: string (e.g., software, utility, supplies, travel, food, rent)
- description: string (short and human-readable)

Rules:
- Do not include markdown.
- Do not include explanation text.
- Do not include extra keys.
- If a field is uncertain, infer the best likely value from visible receipt data.
""".strip()


class GeminiExtractionError(RuntimeError):
    """Raised when Gemini extraction fails or returns invalid structured data."""


def _coerce_and_validate_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Validate and normalize extracted JSON from Gemini.

    Parameters
    ----------
    payload:
        Raw dictionary parsed from Gemini JSON output.

    Returns
    -------
    dict[str, Any]
        Normalized dict containing keys: amount, date, category, description.

    Raises
    ------
    GeminiExtractionError
        If required keys are missing or field formats are invalid.
    """
    required_keys = {"amount", "date", "category", "description"}
    missing = required_keys - set(payload.keys())
    if missing:
        raise GeminiExtractionError(
            f"Gemini response missing required keys: {sorted(missing)}"
        )

    try:
        normalized_amount = float(payload["amount"])
    except (TypeError, ValueError) as exc:
        raise GeminiExtractionError("Gemini returned non-numeric amount.") from exc

    raw_date = str(payload["date"]).strip()
    try:
        parsed_date = date.fromisoformat(raw_date)
    except ValueError as exc:
        raise GeminiExtractionError(
            "Gemini returned date in invalid format; expected YYYY-MM-DD."
        ) from exc

    normalized_category = str(payload["category"]).strip().lower()
    normalized_description = str(payload["description"]).strip()

    if not normalized_category:
        raise GeminiExtractionError("Gemini returned an empty category.")
    if not normalized_description:
        raise GeminiExtractionError("Gemini returned an empty description.")

    return {
        "amount": normalized_amount,
        "date": parsed_date.isoformat(),
        "category": normalized_category,
        "description": normalized_description,
    }


def extract_receipt_data(image_bytes: bytes) -> dict[str, Any]:
    """
    Extract structured transaction details from a receipt image using Gemini.

    Parameters
    ----------
    image_bytes:
        Raw bytes of an uploaded receipt/invoice image.

    Returns
    -------
    dict[str, Any]
        Strictly normalized dictionary with keys:
        - amount: float
        - date: YYYY-MM-DD string
        - category: string
        - description: string

    Raises
    ------
    GeminiExtractionError
        If API key is missing, Gemini invocation fails, or JSON is invalid.

    Notes
    -----
    - Uses `gemini-1.5-flash` for fast multimodal extraction.
    - Enforces JSON output via `response_mime_type='application/json'`.
    - The caller should merge this result with business-specific fields
      (`business_id`, `type`, `source`) before saving to PostgreSQL.
    """
    api_key = GEMINI_API_KEY
    if not api_key:
        raise GeminiExtractionError(
            "GEMINI_API_KEY is not set. Configure it before using image extraction."
        )

    if not image_bytes:
        raise GeminiExtractionError("Empty image content received for extraction.")

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=GEMINI_MODEL_NAME,
            contents=[
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(text=RECEIPT_EXTRACTION_PROMPT),
                        types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
                    ],
                )
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0,
            ),
        )
    except Exception as exc:  # noqa: BLE001 - passing provider error context through
        raise GeminiExtractionError(f"Gemini request failed: {exc}") from exc

    raw_text = (response.text or "").strip()
    if not raw_text:
        raise GeminiExtractionError("Gemini returned an empty response payload.")

    try:
        parsed_payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise GeminiExtractionError(
            f"Gemini returned non-JSON response: {raw_text}"
        ) from exc

    if not isinstance(parsed_payload, dict):
        raise GeminiExtractionError("Gemini JSON response must be an object.")

    return _coerce_and_validate_payload(parsed_payload)
