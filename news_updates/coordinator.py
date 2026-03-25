"""
Coordinator Module: Main orchestration logic for the analysis pipeline.

Manages the flow:
1. Parse business description
2. Generate queries
3. Fetch news and schemes
4. Analyze results
5. Store everything

This is the core business logic that ties all modules together.
"""

import logging
import os
from typing import Dict, Any, Optional
from uuid import uuid4
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from parser import parse_business_description, BusinessProfile
from query_generator import QueryGenerator
from serper_client import SerperClient
from news_analyzer import NewsAnalyzer
from scheme_analyzer import SchemeAnalyzer
from markdown_store import MarkdownStore
from json_store import JSONStore, ResultMetadataStore

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


RELEVANT_KEYWORDS = [
    "restaurant", "food", "vegetable", "dairy",
    "lpg", "gas", "electricity", "inflation", "supply"
]


def is_relevant(news: Dict[str, Any], materials: list[str]) -> bool:
    """Return True when a news item appears materially relevant to the business."""
    text = f"{news.get('title', '')} {news.get('snippet', '')}".lower()
    for word in RELEVANT_KEYWORDS + list(materials or []):
        if word and word.lower() in text:
            return True
    return False


class Coordinator:
    """Orchestrate the complete analysis workflow."""
    
    def __init__(self, 
                 serper_api_key: Optional[str] = None,
                 gemini_api_key: Optional[str] = None):
        """
        Initialize coordinator with API clients.
        
        Args:
            serper_api_key: Serper API key (optional, uses env var if not provided)
            gemini_api_key: Google Gemini API key (optional, uses env var if not provided)
        """
        self.serper_client = SerperClient(serper_api_key)
        self.news_analyzer = NewsAnalyzer(gemini_api_key)
        self.scheme_analyzer = SchemeAnalyzer(gemini_api_key)
        self.query_generator = QueryGenerator()
        
        self.markdown_store = MarkdownStore()
        self.json_store = JSONStore()
        self.metadata_store = ResultMetadataStore()
    
    def analyze_business(self, business_description: str) -> Dict[str, Any]:
        """
        End-to-end analysis of a business.
        
        Flow:
        1. Parse business description
        2. Generate queries
        3. Fetch news and schemes
        4. Analyze results with LLM
        5. Store everything
        
        Args:
            business_description: Raw business description from user
            
        Returns:
            Analysis result dict with result_id, status, business_profile, 
            news_insights, scheme_opportunities
            
        Raises:
            ValueError: If input is invalid or parsing fails
        """
        result_id = str(uuid4())
        
        try:
            logger.info(f"Starting analysis for result: {result_id}")
            
            # Step 1: Parse business description
            logger.info("Step 1: Parsing business description...")
            business_profile = parse_business_description(business_description)
            profile_dict = business_profile.model_dump()
            
            # Save result metadata (status: processing)
            self.metadata_store.save_result(result_id, {
                "status": "processing",
                "business_profile": profile_dict,
                "news_count": 0,
                "schemes_count": 0,
            })
            
            # Step 2: Generate queries
            logger.info("Step 2: Generating search queries...")
            queries = self.query_generator.generate_all_queries(business_profile)
            
            # Step 3: Fetch news and schemes
            logger.info("Step 3: Fetching news and schemes from Serper...")
            news_results = self.serper_client.search_multiple_news(queries.get("news", []))
            scheme_results = self.serper_client.search_multiple_schemes(queries.get("schemes", []))
            
            # Flatten results
            all_news_articles = self._flatten_results(news_results)
            all_scheme_results = self._flatten_results(scheme_results)

            # Filter news relevance before LLM analysis
            materials = profile_dict.get("materials", [])
            all_news_articles = [
                article for article in all_news_articles
                if is_relevant(article, materials)
            ]
            
            logger.info(
                "Fetched %d relevant news articles, %d schemes",
                len(all_news_articles),
                len(all_scheme_results),
            )
            
            # Step 4: Analyze with LLM
            logger.info("Step 4: Analyzing news articles...")
            news_analyses = self.news_analyzer.analyze_articles_batch(
                all_news_articles, 
                profile_dict
            )
            
            logger.info("Step 5: Analyzing government schemes...")
            scheme_analyses = self.scheme_analyzer.analyze_schemes_batch(
                all_scheme_results,
                profile_dict
            )
            
            # Step 5: Store results
            logger.info("Step 6: Storing results...")
            self._store_news_articles(result_id, all_news_articles, news_analyses, profile_dict)
            self._store_schemes(result_id, all_scheme_results, scheme_analyses)
            
            # Update metadata (completed)
            self.metadata_store.update_result_status(
                result_id,
                "completed",
                news_count=len(all_news_articles),
                schemes_count=len(all_scheme_results)
            )
            
            # Step 6: Format output
            logger.info("Step 7: Formatting output...")
            result = self._format_output(
                result_id,
                profile_dict,
                all_news_articles,
                news_analyses,
                all_scheme_results,
                scheme_analyses
            )
            
            logger.info(f"Analysis complete for result: {result_id}")
            return result
        
        except ValueError as e:
            logger.error(f"Validation error: {str(e)}")
            self.metadata_store.update_result_status(result_id, "failed")
            raise
        
        except Exception as e:
            logger.error(f"Unexpected error during analysis: {str(e)}")
            self.metadata_store.update_result_status(result_id, "failed")
            raise
    
    def get_result(self, result_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve stored analysis result.
        
        Args:
            result_id: Result ID to retrieve
            
        Returns:
            Complete result dict or None if not found
        """
        try:
            metadata = self.metadata_store.get_result(result_id)
            
            if not metadata:
                logger.warning(f"Result not found: {result_id}")
                return None
            
            # Get news articles
            news_articles = self.markdown_store.get_articles(limit=100)
            
            # Get schemes for this result
            schemes = self.json_store.get_schemes_by_result(result_id)
            
            return {
                "result_id": result_id,
                "status": metadata.get("status", "unknown"),
                "business_profile": metadata.get("business_profile", {}),
                "created_at": metadata.get("created_at"),
                "completed_at": metadata.get("completed_at"),
                "news_count": metadata.get("news_count", 0),
                "schemes_count": metadata.get("schemes_count", 0),
                "news_articles": news_articles[:metadata.get("news_count", 0)],
                "schemes": schemes,
            }
        
        except Exception as e:
            logger.error(f"Error retrieving result: {str(e)}")
            return None
    
    def _flatten_results(self, results: Dict[str, list]) -> list:
        """
        Flatten dict of lists into single list, avoiding duplicates.
        
        Args:
            results: Dict mapping queries to result lists
            
        Returns:
            Flattened list of unique results
        """
        seen_links = set()
        flattened = []
        
        for query, items in results.items():
            for item in items:
                link = item.get("link")
                if link and link not in seen_links:
                    flattened.append(item)
                    seen_links.add(link)
        
        return flattened
    
    def _store_news_articles(self, result_id: str, articles: list, 
                           analyses: Dict[str, Dict], profile: Dict):
        """Store news articles with analysis."""
        try:
            for article in articles:
                title = article.get("title", "")
                analysis = analyses.get(title, {})
                
                self.markdown_store.add_article(
                    article,
                    business_type=profile.get("business_type", ""),
                    impact=analysis.get("impact", ""),
                    action=analysis.get("action", ""),
                    result_id=result_id
                )
            
            logger.info(f"Stored {len(articles)} news articles")
        
        except Exception as e:
            logger.error(f"Error storing news articles: {str(e)}")
    
    def _store_schemes(self, result_id: str, schemes: list, analyses: Dict[str, Dict]):
        """Store government schemes with analysis."""
        try:
            for scheme in schemes:
                title = scheme.get("title", "")
                analysis = analyses.get(title, {})
                
                scheme_data = {
                    "title": title,
                    "link": scheme.get("link", ""),
                    "snippet": scheme.get("snippet", ""),
                    "source": scheme.get("source", ""),
                    "why_suits_business": analysis.get("why_suits_business", ""),
                    "eligibility": analysis.get("eligibility", ""),
                    "gaps": analysis.get("what_they_lack", ""),
                    "next_steps": analysis.get("next_steps", ""),
                }
                
                self.json_store.add_scheme(scheme_data, result_id)
            
            logger.info(f"Stored {len(schemes)} schemes")
        
        except Exception as e:
            logger.error(f"Error storing schemes: {str(e)}")
    
    def _format_output(self, result_id: str, profile: Dict, 
                      news_articles: list, news_analyses: Dict,
                      schemes: list, scheme_analyses: Dict) -> Dict[str, Any]:
        """Format complete analysis output."""
        # Format news insights
        news_insights = []
        for article in news_articles[:5]:  # Top 5 news
            title = article.get("title", "")
            analysis = news_analyses.get(title, {})
            
            insight = {
                "title": title,
                "source": article.get("source", ""),
                "link": article.get("link", ""),
                "what_happened": analysis.get("what", ""),
                "why_it_matters": analysis.get("why_it_matters", ""),
                "impact": analysis.get("impact", "MEDIUM"),
                "action": analysis.get("action", ""),
            }
            news_insights.append(insight)
        
        # Format scheme opportunities
        scheme_opportunities = []
        for scheme in schemes[:5]:  # Top 5 schemes
            title = scheme.get("title", "")
            analysis = scheme_analyses.get(title, {})
            
            opportunity = {
                "scheme_name": title,
                "description": analysis.get("what", ""),
                "why_suits_business": analysis.get("why_suits_business", ""),
                "eligibility": analysis.get("eligibility", ""),
                "what_to_do_next": analysis.get("next_steps", ""),
                "link": scheme.get("link", ""),
            }
            scheme_opportunities.append(opportunity)
        
        return {
            "result_id": result_id,
            "status": "completed",
            "created_at": datetime.now().isoformat(),
            "business_profile": profile,
            "news_insights": news_insights,
            "scheme_opportunities": scheme_opportunities,
            "summary": {
                "total_news": len(news_articles),
                "total_schemes": len(schemes),
                "high_priority_news": len([n for n in news_insights if n["impact"] == "HIGH"]),
                "eligible_schemes": len([s for s in scheme_opportunities if s["eligibility"] == "YES"]),
            }
        }


def analyze(business_description: str, 
           serper_key: Optional[str] = None,
           gemini_key: Optional[str] = None) -> Dict[str, Any]:
    """
    Convenience function: Analyze a business description end-to-end.
    
    Args:
        business_description: Raw business description
        serper_key: Serper API key (optional)
        gemini_key: Google Gemini API key (optional)
        
    Returns:
        Complete analysis result
    """
    coordinator = Coordinator(serper_key, gemini_key)
    return coordinator.analyze_business(business_description)


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    test_description = """
    I run a textile manufacturing business in India. My raw materials are cotton and dyes. 
    I want to reduce costs and avoid supply disruptions. We're located in Maharashtra.
    """
    
    try:
        coordinator = Coordinator()
        result = coordinator.analyze_business(test_description)
        
        import json
        print("Analysis Result:")
        print(json.dumps(result, indent=2))
    
    except Exception as e:
        print(f"Error: {e}")
