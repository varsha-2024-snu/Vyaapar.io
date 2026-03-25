"""
News Analyzer Module: Analyze news articles using LLM reasoning (Google Gemini).

For each news article, generates:
- WHAT: What actually happened
- WHY: Why it matters to the business
- IMPACT: Severity level (HIGH/MEDIUM/LOW/NONE)
- ACTION: Recommended action to take
"""

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

import google.generativeai as genai

logger = logging.getLogger(__name__)


class NewsAnalyzer:
    """Analyze news articles using Google Gemini LLM."""

    def __init__(self, api_key: Optional[str] = None, model: str = "gemini-pro"):
        """
        Initialize News Analyzer.

        Args:
            api_key: Google Gemini API key (defaults to GEMINI_API_KEY env var)
            model: Model to use (default: gemini-pro)

        Raises:
            ValueError: If API key not provided and env var not set
        """
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")

        if not self.api_key:
            raise ValueError(
                "Google Gemini API key not provided. Set GEMINI_API_KEY environment variable "
                "or pass api_key parameter."
            )

        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel(model)
        self.model_name = model

    def analyze_article(self, article: Dict[str, Any], business_profile: Dict[str, Any]) -> Dict[str, str]:
        """
        Analyze a single news article for business impact.

        Args:
            article: Article with keys: title, snippet, source, link
            business_profile: Business info with keys: business_type, materials, location, goals

        Returns:
            Analysis dict with keys: what, why_it_matters, impact (HIGH/MEDIUM/LOW/NONE), action
        """
        prompt = self._build_analysis_prompt(article, business_profile)

        try:
            logger.info("Analyzing article: %s", article.get("title", "Unknown")[:50])
            response = self.model.generate_content(prompt)
            analysis_text = (response.text or "").strip()

            analysis = self._parse_analysis_response(analysis_text)
            analysis = self._normalize_analysis(article, analysis)

            logger.debug("Analysis result: %s", analysis)
            return analysis

        except Exception as error:
            logger.error("Error analyzing article: %s", error)
            return self._normalize_analysis(article, self._rule_based_fallback(article, business_profile))

    def analyze_articles_batch(
        self, articles: List[Dict[str, Any]], business_profile: Dict[str, Any]
    ) -> Dict[str, Dict[str, str]]:
        """
        Analyze multiple articles.

        Args:
            articles: List of articles
            business_profile: Business profile

        Returns:
            Dict mapping article titles to analysis dicts
        """
        analyses = {}

        for article in articles:
            title = article.get("title", "Unknown")
            analysis = self.analyze_article(article, business_profile)
            analyses[title] = analysis

        logger.info("Analyzed %d articles", len(analyses))
        return analyses

    def _build_analysis_prompt(self, article: Dict[str, Any], business_profile: Dict[str, Any]) -> str:
        """Build LLM prompt for analysis."""
        business_type = business_profile.get("business_type", "")
        materials = business_profile.get("materials", [])
        location = business_profile.get("location", "")
        goals = business_profile.get("goals", [])

        materials_str = ", ".join(materials) if materials else "various materials"
        goals_str = ", ".join(goals) if goals else "business optimization"

        return f"""
You are a business analyst.

Analyze how this news affects the given business.

BUSINESS:
Type: {business_type}
Materials: {materials_str}
Location: {location}
Goals: {goals_str}

NEWS:
Title: {article.get('title', '')}
Summary: {article.get('snippet', '')}

Instructions:

1. If NOT relevant → say:
IMPACT: NONE
WHY_IT_MATTERS: Not relevant to this business.

2. If relevant:
- Explain using cause → effect
- Focus on costs, supply, demand, or operations
- Use materials when possible

Output:

WHAT: [1 sentence]

WHY_IT_MATTERS: [2 sentences max]

IMPACT: [HIGH / MEDIUM / LOW / NONE]

ACTION: [1 clear step]

Keep it simple and practical.
"""

    def _parse_analysis_response(self, response_text: str) -> Dict[str, str]:
        """
        Parse LLM response into structured analysis.

        Args:
            response_text: Raw response from LLM

        Returns:
            Parsed analysis dict
        """
        analysis = {
            "what": "",
            "why_it_matters": "",
            "impact": "MEDIUM",
            "action": "",
        }

        if not response_text:
            return analysis

        cleaned_text = response_text.replace("```", "").replace("**", "")
        lines = cleaned_text.split("\n")
        current_key = None
        current_value: List[str] = []

        for raw_line in lines:
            line = raw_line.strip()

            if re.match(r"^WHAT\s*:", line, flags=re.IGNORECASE):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                current_key = "what"
                current_value = [re.sub(r"^WHAT\s*:\s*", "", line, flags=re.IGNORECASE).strip()]

            elif re.match(r"^WHY_IT_MATTERS\s*:", line, flags=re.IGNORECASE):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                current_key = "why_it_matters"
                current_value = [
                    re.sub(r"^WHY_IT_MATTERS\s*:\s*", "", line, flags=re.IGNORECASE).strip()
                ]

            elif re.match(r"^IMPACT\s*:", line, flags=re.IGNORECASE):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                impact_value = re.sub(r"^IMPACT\s*:\s*", "", line, flags=re.IGNORECASE).strip().upper()
                if impact_value in ["HIGH", "MEDIUM", "LOW", "NONE"]:
                    analysis["impact"] = impact_value
                current_key = None
                current_value = []

            elif re.match(r"^ACTION\s*:", line, flags=re.IGNORECASE):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                current_key = "action"
                current_value = [re.sub(r"^ACTION\s*:\s*", "", line, flags=re.IGNORECASE).strip()]

            elif current_key and line:
                current_value.append(line)

        if current_key and current_value:
            analysis[current_key] = " ".join(current_value).strip()

        return analysis

    def _normalize_analysis(self, article: Dict[str, Any], analysis: Dict[str, str]) -> Dict[str, str]:
        """Post-process analysis for consistent, practical output quality."""
        what = (analysis.get("what") or "").strip()
        why = (analysis.get("why_it_matters") or "").strip()
        impact = (analysis.get("impact") or "MEDIUM").strip().upper()
        action = (analysis.get("action") or "").strip()

        if impact not in {"HIGH", "MEDIUM", "LOW", "NONE"}:
            impact = "MEDIUM"

        if not what:
            what = article.get("title") or article.get("snippet") or "News event summary unavailable."

        if not why:
            if impact == "NONE":
                why = "This update does not show a clear link to this business profile, inputs, or operating context."
            else:
                why = (
                    f"The update '{what[:80]}' can affect costs, supply, demand, or operations for this business. "
                    "Validate this signal against current procurement and pricing decisions."
                )

        if impact == "NONE":
            action = "No action needed."
        elif not action:
            action = "Track this signal and reassess procurement, pricing, and cashflow in 48 hours"

        return {
            "what": what,
            "why_it_matters": why,
            "impact": impact,
            "action": action,
        }

    def _rule_based_fallback(self, article: Dict[str, Any], business_profile: Dict[str, Any]) -> Dict[str, str]:
        """Deterministic backup analysis when LLM call fails."""
        title = (article.get("title") or "").strip()
        snippet = (article.get("snippet") or "").strip()
        text = f"{title} {snippet}".lower()

        materials = [str(item).lower() for item in business_profile.get("materials", [])]
        business_type = str(business_profile.get("business_type", "")).lower()

        drivers = materials + [business_type, "inflation", "supply", "energy", "electricity", "gas", "lpg"]
        relevant = any(driver and driver in text for driver in drivers)

        if not relevant:
            return {
                "what": title or "News summary unavailable.",
                "why_it_matters": "Not relevant to this business.",
                "impact": "NONE",
                "action": "No action needed.",
            }

        return {
            "what": title or (snippet[:120] if snippet else "Business-related market update."),
            "why_it_matters": "Likely to affect input costs, operations, demand, or supply for this business.",
            "impact": "MEDIUM",
            "action": "Review procurement, pricing, and inventory plans this week.",
        }


def analyze_news(
    articles: List[Dict[str, Any]],
    business_profile: Dict[str, Any],
    api_key: Optional[str] = None,
) -> Dict[str, Dict[str, str]]:
    """
    Analyze news articles for a business.

    Args:
        articles: List of news articles
        business_profile: Business profile dict
        api_key: Google Gemini API key (optional)

    Returns:
        Dict mapping article titles to analysis results
    """
    analyzer = NewsAnalyzer(api_key)
    return analyzer.analyze_articles_batch(articles, business_profile)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    try:
        analyzer = NewsAnalyzer()

        test_article = {
            "title": "Cotton prices surge 15% amid supply disruptions",
            "snippet": "Cotton prices in India have surged 15% this week due to supply chain disruptions in key producing regions...",
            "source": "Reuters",
            "link": "https://reuters.com/example",
        }

        test_business = {
            "business_type": "Textile Manufacturing",
            "materials": ["cotton", "dyes"],
            "location": "Maharashtra, India",
            "goals": ["reduce costs", "avoid supply disruptions"],
        }

        analysis = analyzer.analyze_article(test_article, test_business)
        print("Analysis Result:")
        print(json.dumps(analysis, indent=2))

    except ValueError as error:
        print(f"Error: {error}")
