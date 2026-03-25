import json
import logging
import re
import asyncio
from typing import Any, Dict, List

import google.generativeai as genai


logger = logging.getLogger(__name__)


class GeminiService:
    def __init__(self, api_key: str, model_name: str = "gemini-pro"):
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required")
        genai.configure(api_key=api_key)
        self.model_name = self._resolve_model_name(model_name)
        self.model = genai.GenerativeModel(self.model_name)
        logger.info("Using Gemini model: %s", self.model_name)

    @staticmethod
    def _resolve_model_name(preferred: str) -> str:
        preferred_candidates = [
            preferred,
            "gemini-1.5-flash",
            "gemini-1.5-pro",
            "gemini-1.0-pro",
            "gemini-pro",
        ]

        try:
            available = []
            for model in genai.list_models():
                methods = getattr(model, "supported_generation_methods", []) or []
                if "generateContent" in methods:
                    name = getattr(model, "name", "")
                    if name.startswith("models/"):
                        name = name.split("models/", 1)[1]
                    if name:
                        available.append(name)

            for candidate in preferred_candidates:
                if candidate in available:
                    return candidate

            if available:
                return available[0]
        except Exception as error:
            logger.warning("Could not auto-detect Gemini models: %s", error)

        return preferred

    async def extract_business_profile(self, description: str) -> Dict[str, Any]:
        prompt = f"""
Extract structured business details from the user description.
Return STRICT JSON only with keys:
industry, business_type, scale, location, needs, keywords

Rules:
- location must default to "India" if missing
- needs and keywords must be arrays of strings

User description:
{description}
"""
        text = await self._generate_text(prompt)
        parsed = self._safe_json_parse(text)
        if not parsed:
            return self._fallback_profile(description)

        parsed.setdefault("industry", "")
        parsed.setdefault("business_type", "")
        parsed.setdefault("scale", "")
        parsed["location"] = parsed.get("location") or "India"
        parsed["needs"] = self._ensure_str_list(parsed.get("needs"))
        parsed["keywords"] = self._ensure_str_list(parsed.get("keywords"))
        return parsed

    async def filter_schemes_markdown(self, business_profile: Dict[str, Any], serper_results: List[Dict[str, str]]) -> str:
        raw_json = json.dumps(serper_results, ensure_ascii=False)
        profile_json = json.dumps(business_profile, ensure_ascii=False)

        prompt = f"""
You are filtering Serper search results for Indian government schemes.
Keep only relevant Indian government schemes.
Drop irrelevant/non-government entries.

Input business profile:
{profile_json}

Raw search results:
{raw_json}

Return markdown bullet list with for each scheme:
- name
- description
- benefits
- eligibility
- official link
"""
        return await self._generate_text(prompt)

    async def eligibility_report_markdown(self, business_profile: Dict[str, Any], filtered_schemes_markdown: str) -> str:
        profile_json = json.dumps(business_profile, ensure_ascii=False)
        prompt = f"""
Based on business profile and scheme list, generate detailed markdown.

Business profile:
{profile_json}

Schemes markdown:
{filtered_schemes_markdown}

For each scheme, produce this exact format:

## Scheme: <Name>

### Match Score: XX

### ✅ Eligible Aspects
- 

### ❌ Missing Requirements
- 

### 🛠 What You Should Do
1.
2.

### 📄 How to Apply
1.
2.

---

Keep practical and concise. Use only Indian government schemes.
"""
        return await self._generate_text(prompt)

    async def _generate_text(self, prompt: str) -> str:
        try:
            response = await asyncio.to_thread(self.model.generate_content, prompt)
        except Exception as error:
            logger.warning("Primary model '%s' failed: %s", self.model_name, error)
            fallback_name = self._resolve_model_name("gemini-pro")
            fallback_model = genai.GenerativeModel(fallback_name)
            response = await asyncio.to_thread(fallback_model.generate_content, prompt)
        return (response.text or "").strip()

    @staticmethod
    def _safe_json_parse(text: str) -> Dict[str, Any]:
        if not text:
            return {}

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return {}
        return {}

    @staticmethod
    def _ensure_str_list(value: Any) -> List[str]:
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str) and value.strip():
            return [value.strip()]
        return []

    @staticmethod
    def _fallback_profile(description: str) -> Dict[str, Any]:
        words = [w.strip(",. ") for w in description.lower().split() if len(w) > 3]
        keywords = list(dict.fromkeys(words))[:8]

        needs = []
        need_map = {
            "loan": "loan",
            "subsidy": "subsidy",
            "grant": "grant",
            "export": "export support",
            "machinery": "machinery modernization",
            "capital": "working capital",
            "credit": "credit guarantee",
        }
        for token, mapped in need_map.items():
            if token in description.lower() and mapped not in needs:
                needs.append(mapped)

        return {
            "industry": "",
            "business_type": "",
            "scale": "",
            "location": "India",
            "needs": needs,
            "keywords": keywords,
        }
