"""
News Analyzer Module: Analyze news articles using LLM reasoning (Google Gemini).

For each news article, generates:
- WHAT: What actually happened
- WHY: Why it matters to the business
- IMPACT: Severity level (HIGH/MEDIUM/LOW)
- ACTION: Recommended action to take
"""

import os
import json
import logging
from typing import Dict, Any, List, Optional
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
    
    def analyze_article(self, article: Dict[str, Any], 
                       business_profile: Dict[str, Any]) -> Dict[str, str]:
        """
        Analyze a single news article for business impact.
        
        Args:
            article: Article with keys: title, snippet, source, link
            business_profile: Business info with keys: business_type, materials, location, goals
            
        Returns:
            Analysis dict with keys: what, why_it_matters, impact (HIGH/MEDIUM/LOW), action
            
        Example:
            analysis = analyzer.analyze_article(
                {"title": "Cotton prices surge...", "snippet": "..."},
                {"business_type": "textile", "materials": ["cotton"], "location": "India"}
            )
            # Returns: {"what": "...", "why_it_matters": "...", "impact": "HIGH", "action": "..."}
        """
        prompt = self._build_analysis_prompt(article, business_profile)
        
        try:
            logger.info(f"Analyzing article: {article.get('title', 'Unknown')[:50]}")
            
            response = self.model.generate_content(prompt)
            analysis_text = response.text.strip()
            
            # Parse the response
            analysis = self._parse_analysis_response(analysis_text)
            
            logger.debug(f"Analysis result: {analysis}")
            return analysis
        
        except Exception as e:
            logger.error(f"Error analyzing article: {str(e)}")
            return {
                "what": article.get("snippet", "")[:200],
                "why_it_matters": "Unable to analyze - please review manually",
                "impact": "MEDIUM",
                "action": "Monitor this development"
            }
    
    def analyze_articles_batch(self, articles: List[Dict[str, Any]], 
                              business_profile: Dict[str, Any]) -> Dict[str, Dict[str, str]]:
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
        
        logger.info(f"Analyzed {len(analyses)} articles")
        return analyses
    
    def _build_analysis_prompt(self, article: Dict[str, Any], 
                              business_profile: Dict[str, Any]) -> str:
        """Build LLM prompt for analysis."""
        business_type = business_profile.get("business_type", "")
        materials = business_profile.get("materials", [])
        location = business_profile.get("location", "")
        goals = business_profile.get("goals", [])
        
        materials_str = ", ".join(materials) if materials else "various materials"
        goals_str = ", ".join(goals) if goals else "business optimization"
        
        prompt = f"""
Analyze this news article for its impact on the following business:

BUSINESS PROFILE:
- Type: {business_type}
- Raw Materials: {materials_str}
- Location: {location}
- Goals: {goals_str}

NEWS ARTICLE:
- Title: {article.get('title', '')}
- Source: {article.get('source', '')}
- Summary: {article.get('snippet', '')}

Please provide analysis in the following format:

WHAT: [In 1-2 sentences, what actually happened in this news]

WHY_IT_MATTERS: [In 2-3 sentences, explain why this matters specifically to this {business_type} business in {location}]

IMPACT: [One word only: HIGH, MEDIUM, or LOW]

ACTION: [Specific, actionable step the business should take - max 20 words]

Be concise and specific to their business context. Avoid generic responses.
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
            "why_it_matters": "",
            "impact": "MEDIUM",
            "action": ""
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
            
            elif line.startswith("WHY_IT_MATTERS:"):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                current_key = "why_it_matters"
                current_value = [line.replace("WHY_IT_MATTERS:", "").strip()]
            
            elif line.startswith("IMPACT:"):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                current_key = "impact"
                impact_value = line.replace("IMPACT:", "").strip().upper()
                # Validate impact level
                if impact_value in ["HIGH", "MEDIUM", "LOW"]:
                    analysis["impact"] = impact_value
                current_key = None
            
            elif line.startswith("ACTION:"):
                if current_key and current_value:
                    analysis[current_key] = " ".join(current_value).strip()
                current_key = "action"
                current_value = [line.replace("ACTION:", "").strip()]
            
            elif current_key and line:
                current_value.append(line)
        
        # Add last value
        if current_key and current_value:
            analysis[current_key] = " ".join(current_value).strip()
        
        return analysis


def analyze_news(articles: List[Dict[str, Any]], 
                business_profile: Dict[str, Any],
                api_key: Optional[str] = None) -> Dict[str, Dict[str, str]]:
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


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    try:
        analyzer = NewsAnalyzer()
        
        test_article = {
            "title": "Cotton prices surge 15% amid supply disruptions",
            "snippet": "Cotton prices in India have surged 15% this week due to supply chain disruptions in key producing regions...",
            "source": "Reuters",
            "link": "https://reuters.com/example"
        }
        
        test_business = {
            "business_type": "Textile Manufacturing",
            "materials": ["cotton", "dyes"],
            "location": "Maharashtra, India",
            "goals": ["reduce costs", "avoid supply disruptions"]
        }
        
        analysis = analyzer.analyze_article(test_article, test_business)
        print("Analysis Result:")
        print(json.dumps(analysis, indent=2))
    
    except ValueError as e:
        print(f"Error: {e}")
