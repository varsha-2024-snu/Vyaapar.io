"""
Scheme Analyzer Module: Analyze government schemes using LLM reasoning.

For each scheme found, generates:
- WHAT: What the scheme is
- WHY: Why it suits the business
- ELIGIBILITY: YES / PARTIAL / NO
- WHAT_THEY_LACK: If not fully eligible, what's missing
- NEXT_STEPS: Clear steps to apply or understand more
"""

import os
import json
import logging
from typing import Dict, Any, List, Optional
import google.generativeai as genai

logger = logging.getLogger(__name__)


class SchemeAnalyzer:
    """Analyze government schemes using Google Gemini LLM."""
    
    def __init__(self, api_key: Optional[str] = None, model: str = "gemini-pro"):
        """
        Initialize Scheme Analyzer.
        
        Args:
            api_key: Google Gemini API key (defaults to GEMINI_API_KEY env var)
            model: Model to use
            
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
    
    def analyze_scheme(self, scheme: Dict[str, Any], 
                      business_profile: Dict[str, Any]) -> Dict[str, str]:
        """
        Analyze scheme eligibility for a business.
        
        Args:
            scheme: Scheme info with keys: title, snippet, link, source
            business_profile: Business profile with keys: business_type, materials, location
            
        Returns:
            Analysis dict with keys: what, why_suits_business, eligibility (YES/PARTIAL/NO),
                                      what_they_lack, next_steps
        """
        prompt = self._build_analysis_prompt(scheme, business_profile)
        
        try:
            logger.info(f"Analyzing scheme: {scheme.get('title', 'Unknown')[:50]}")
            
            response = self.model.generate_content(prompt)
            analysis_text = response.text.strip()
            
            # Parse the response
            analysis = self._parse_analysis_response(analysis_text)
            
            logger.debug(f"Scheme analysis result: {analysis}")
            return analysis
        
        except Exception as e:
            logger.error(f"Error analyzing scheme: {str(e)}")
            return {
                "what": scheme.get("snippet", "")[:200],
                "why_suits_business": "Review scheme details",
                "eligibility": "PARTIAL",
                "what_they_lack": "Unable to determine - verify manually",
                "next_steps": "Visit scheme website for complete eligibility details"
            }
    
    def analyze_schemes_batch(self, schemes: List[Dict[str, Any]], 
                             business_profile: Dict[str, Any]) -> Dict[str, Dict[str, str]]:
        """
        Analyze multiple schemes.
        
        Args:
            schemes: List of schemes
            business_profile: Business profile
            
        Returns:
            Dict mapping scheme titles to analysis dicts
        """
        analyses = {}
        
        for scheme in schemes:
            title = scheme.get("title", "Unknown")
            analysis = self.analyze_scheme(scheme, business_profile)
            analyses[title] = analysis
        
        logger.info(f"Analyzed {len(analyses)} schemes")
        return analyses
    
    def _build_analysis_prompt(self, scheme: Dict[str, Any], 
                              business_profile: Dict[str, Any]) -> str:
        """Build LLM prompt for scheme analysis."""
        business_type = business_profile.get("business_type", "")
        materials = business_profile.get("materials", [])
        location = business_profile.get("location", "")
        
        materials_str = ", ".join(materials) if materials else "various materials"
        
        prompt = f"""
Analyze this government scheme for eligibility of the following business:

BUSINESS PROFILE:
- Type: {business_type}
- Raw Materials: {materials_str}
- Location: {location}

GOVERNMENT SCHEME:
- Name: {scheme.get('title', '')}
- Summary: {scheme.get('snippet', '')}
- Source: {scheme.get('source', '')}
- Link: {scheme.get('link', '')}

Please provide analysis in the following format:

WHAT: [Brief explanation of what this scheme does - max 50 words]

WHY_SUITS_BUSINESS: [Why this business should be interested in this scheme - max 50 words]

ELIGIBILITY: [One word only: YES, PARTIAL, or NO]

WHAT_THEY_LACK: [If PARTIAL or NO, what are they missing to be eligible? If YES, write "FULLY ELIGIBLE"]

NEXT_STEPS: [3-4 specific action items to learn more or apply - be practical]

Focus on government schemes for MSME, subsidies, tax incentives, and industry-specific support.
"""
        return prompt
    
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
            "why_suits_business": "",
            "eligibility": "PARTIAL",
            "what_they_lack": "",
            "next_steps": ""
        }
        
        lines = response_text.split("\n")
        current_key = None
        current_value = []
        
        for line in lines:
            line = line.strip()
            
            if line.startswith("WHAT:"):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                current_key = "what"
                current_value = [line.replace("WHAT:", "").strip()]
            
            elif line.startswith("WHY_SUITS_BUSINESS:"):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                current_key = "why_suits_business"
                current_value = [line.replace("WHY_SUITS_BUSINESS:", "").strip()]
            
            elif line.startswith("ELIGIBILITY:"):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                current_key = "eligibility"
                eligibility_value = line.replace("ELIGIBILITY:", "").strip().upper()
                # Validate eligibility
                if eligibility_value in ["YES", "PARTIAL", "NO"]:
                    analysis["eligibility"] = eligibility_value
                current_key = None
            
            elif line.startswith("WHAT_THEY_LACK:"):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                current_key = "what_they_lack"
                current_value = [line.replace("WHAT_THEY_LACK:", "").strip()]
            
            elif line.startswith("NEXT_STEPS:"):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                current_key = "next_steps"
                current_value = [line.replace("NEXT_STEPS:", "").strip()]
            
            elif current_key and line:
                current_value.append(line)
        
        # Add last value
        if current_key and current_value:
            analysis[current_key] = " ".join(current_value).strip()
        
        return analysis


def analyze_schemes(schemes: List[Dict[str, Any]], 
                   business_profile: Dict[str, Any],
                   api_key: Optional[str] = None) -> Dict[str, Dict[str, str]]:
    """
    Analyze government schemes for a business.
    
    Args:
        schemes: List of schemes
        business_profile: Business profile dict
        api_key: Google Gemini API key (optional)
        
    Returns:
        Dict mapping scheme titles to analysis results
    """
    analyzer = SchemeAnalyzer(api_key)
    return analyzer.analyze_schemes_batch(schemes, business_profile)


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    try:
        analyzer = SchemeAnalyzer()
        
        test_scheme = {
            "title": "MSME Credit Guarantee Scheme",
            "snippet": "Government-backed credit guarantee for MSMEs to access working capital at lower rates...",
            "source": "msme.gov.in",
            "link": "https://msme.gov.in/credit-guarantee-scheme"
        }
        
        test_business = {
            "business_type": "Textile Manufacturing",
            "materials": ["cotton", "dyes"],
            "location": "Maharashtra, India"
        }
        
        analysis = analyzer.analyze_scheme(test_scheme, test_business)
        print("Scheme Analysis Result:")
        print(json.dumps(analysis, indent=2))
    
    except ValueError as e:
        print(f"Error: {e}")
