from __future__ import annotations

import json
import importlib
import re
import sys
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

from .gemini_service import GEMINI_API_KEY, GEMINI_MODEL_NAME


class IntelligentInsightError(RuntimeError):
    """Raised when intelligent insight generation fails."""


def _ensure_news_modules_importable() -> None:
    project_root = Path(__file__).resolve().parents[2]
    news_updates_path = str(project_root / "news_updates")
    if news_updates_path not in sys.path:
        sys.path.insert(0, news_updates_path)


def _extract_keywords_from_description(description: str) -> list[str]:
    _ensure_news_modules_importable()

    keywords: list[str] = []
    try:
        parser_module = importlib.import_module("parser")
        parse_business_description = getattr(parser_module, "parse_business_description")

        parsed = parse_business_description(description)
        keywords.extend(str(parsed.business_type).split())
        keywords.extend(parsed.materials)
        keywords.extend(parsed.goals)
        if parsed.location:
            keywords.append(parsed.location)
    except Exception:
        pass

    if not keywords:
        tokens = re.findall(r"[a-zA-Z]{4,}", description.lower())
        keywords.extend(tokens[:20])

    normalized = []
    seen = set()
    for item in keywords:
        token = str(item).strip().lower()
        if token and token not in seen:
            seen.add(token)
            normalized.append(token)

    desc = description.lower()
    restaurant_signals = {
        "restaurant",
        "cafe",
        "hotel",
        "eatery",
        "kitchen",
        "food",
        "dining",
    }
    if any(signal in desc for signal in restaurant_signals):
        for token in [
            "lpg",
            "cooking gas",
            "commercial cylinder",
            "fuel inflation",
            "input cost inflation",
            "food input costs",
            "commodity prices",
            "energy prices",
            "operating margin pressure",
        ]:
            if token not in seen:
                seen.add(token)
                normalized.append(token)

    return normalized[:20]


def _sanitize_currency_text(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _sanitize_currency_text(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_sanitize_currency_text(item) for item in value]
    if isinstance(value, str):
        normalized = value
        normalized = re.sub(r"\bUS\$\b", "INR", normalized, flags=re.IGNORECASE)
        normalized = re.sub(r"\bUSD\b", "INR", normalized, flags=re.IGNORECASE)
        normalized = normalized.replace("$", "₹")
        return normalized
    return value


def _run_scraper_pipeline(business_description: str) -> dict[str, Any]:
    _ensure_news_modules_importable()
    try:
        coordinator_module = importlib.import_module("coordinator")
        Coordinator = getattr(coordinator_module, "Coordinator")

        coordinator = Coordinator(gemini_api_key=GEMINI_API_KEY)
        return coordinator.analyze_business(business_description)
    except Exception as exc:
        error_text = str(exc)
        if "location" in error_text.lower() and "identify" in error_text.lower():
            try:
                coordinator_module = importlib.import_module("coordinator")
                Coordinator = getattr(coordinator_module, "Coordinator")
                coordinator = Coordinator(gemini_api_key=GEMINI_API_KEY)
                global_fallback_description = (
                    f"{business_description.strip()}\n"
                    "Business location: Global\n"
                    "Focus on worldwide and macro market developments."
                )
                global_result = coordinator.analyze_business(global_fallback_description)
                global_result["used_global_location_fallback"] = True
                return global_result
            except Exception as retry_exc:
                return {
                    "news_insights": [],
                    "scraper_error": f"{error_text}; global fallback failed: {retry_exc}",
                }

        return {
            "news_insights": [],
            "scraper_error": error_text,
        }


def _fallback_ranking(obligations: list[dict[str, Any]], current_cash: float) -> list[dict[str, Any]]:
    ordered = sorted(
        obligations,
        key=lambda item: (
            item.get("payment_timeline_days") or 30,
            -(item.get("interest_rate") or 0),
            -(item.get("late_payment_penalty_rate") or 0),
        ),
    )

    output: list[dict[str, Any]] = []
    remaining_cash = float(current_cash)
    for index, item in enumerate(ordered, start=1):
        due_amount = float(item.get("emi_amount") or (item.get("loan_amount") or 0) * 0.05 or 0)
        pay_now = min(remaining_cash, due_amount)
        remaining_cash = max(0.0, remaining_cash - pay_now)
        arrange = max(0.0, due_amount - pay_now)

        output.append(
            {
                "loan_name": item.get("loan_name") or f"Obligation {index}",
                "rank": index,
                "pay_now": round(pay_now, 2),
                "arrange": round(arrange, 2),
                "defer": round(max(0.0, due_amount - pay_now), 2),
                "reasoning": "Fallback ranking used due to unavailable AI ranking output.",
            }
        )
    return output


def generate_intelligent_obligation_insights(
    business_description: str,
    obligations: list[dict[str, Any]],
    current_cash_available: float,
) -> dict[str, Any]:
    if not business_description.strip():
        raise IntelligentInsightError("Business description is required for intelligent insights.")

    keywords = _extract_keywords_from_description(business_description)
    scraped_result = _run_scraper_pipeline(business_description)

    news_insights = scraped_result.get("news_insights", [])
    compact_news = []
    for insight in news_insights[:10]:
        compact_news.append(
            {
                "title": insight.get("title"),
                "what_happened": insight.get("what_happened"),
                "impact": insight.get("impact"),
                "why_it_matters": insight.get("why_it_matters"),
                "action": insight.get("action"),
            }
        )

    prompt = {
        "role": "financial_risk_ranker",
        "task": (
            "Using business keywords, scraped news signals, and obligations, produce an AI-ranked payment order. "
            "Return only JSON. Select the most important macro/micro insights and apply them to payment order and pay/arrange/defer amounts."
        ),
        "currency": "INR",
        "currency_instruction": (
            "All money references must be in INR only. Never use USD or $ in output text. "
            "If you mention currency in reasoning, use INR or ₹."
        ),
        "business_keywords": keywords,
        "current_cash_available": float(current_cash_available),
        "obligations": obligations,
        "news_insights": compact_news,
        "expected_output_json_schema": {
            "important_insights": [
                {
                    "headline": "string",
                    "impact_level": "HIGH|MEDIUM|LOW",
                    "reason": "string",
                }
            ],
            "ai_ranking": [
                {
                    "loan_name": "string",
                    "rank": 1,
                    "pay_now": 0.0,
                    "arrange": 0.0,
                    "defer": 0.0,
                    "reasoning": "string",
                }
            ],
            "overall_reasoning": "string",
        },
        "guardrails": [
            "Keep pay_now + arrange + defer approximately equal to each obligation due amount.",
            "If war or commodity spike related insight exists, prioritize obligations with higher exposure sensitivity.",
            "If business keywords indicate restaurant/food service, explicitly evaluate LPG/cooking gas and food-input inflation impact on cash flow.",
            "Compare incremental late-payment damage against expected LPG/input-cost pressure when ranking obligations.",
            "Do not output markdown.",
        ],
    }

    ai_output: dict[str, Any] = {}
    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model=GEMINI_MODEL_NAME,
            contents=[
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=json.dumps(prompt))],
                )
            ],
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
        )
        ai_output = json.loads((response.text or "{}").strip() or "{}")
    except Exception:
        ai_output = {}

    ai_ranking = ai_output.get("ai_ranking") if isinstance(ai_output, dict) else None
    if not isinstance(ai_ranking, list) or not ai_ranking:
        ai_ranking = _fallback_ranking(obligations, float(current_cash_available))

    important_insights = ai_output.get("important_insights") if isinstance(ai_output, dict) else None
    if not isinstance(important_insights, list):
        important_insights = [
            {
                "headline": item.get("title") or "Market signal",
                "impact_level": item.get("impact") or "MEDIUM",
                "reason": item.get("why_it_matters") or item.get("what_happened") or "",
            }
            for item in compact_news[:5]
        ]

    overall_reasoning = ""
    if isinstance(ai_output, dict):
        overall_reasoning = str(ai_output.get("overall_reasoning") or "").strip()
    if not overall_reasoning:
        overall_reasoning = "AI reasoning unavailable; showing best-effort ranking with available scraped insights."

    important_insights = _sanitize_currency_text(important_insights)
    ai_ranking = _sanitize_currency_text(ai_ranking)
    overall_reasoning = str(_sanitize_currency_text(overall_reasoning))

    return {
        "keywords": keywords,
        "important_insights": important_insights,
        "ai_ranking": ai_ranking,
        "overall_reasoning": overall_reasoning,
        "scraped_news_count": len(compact_news),
        "scraper_error": scraped_result.get("scraper_error"),
        "used_global_location_fallback": bool(scraped_result.get("used_global_location_fallback")),
    }
