"""
Serper Client Module: Wrapper for Serper API (Google News & Search).

Handles:
- News search via /news endpoint
- General search via / endpoint
- Source filtering (trusted domains only)
- Rate limiting and retries
- Response parsing and standardization
"""

import os
import time
import logging
from typing import List, Dict, Any, Optional
import requests
from urllib.parse import urljoin

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SerperClient:
    """Client for Serper API with built-in filtering and retry logic."""
    
    BASE_URL = "https://google.serper.dev"
    
    # Trusted news sources (configurable)
    TRUSTED_SOURCES = {
        "reuters.com",
        "bloomberg.com",
        "cnbc.com",
        "financialtimes.com",
        "thehindu.com",
        "livemint.com",
        "business-standard.com",
        "bseindia.com",
        "moneycontrol.com",
        "tradingeconomics.com",
        "indiabusinesswire.com",
        "economic-times.indiatimes.com",
    }
    
    # Trusted government scheme sources
    SCHEME_SOURCES = {
        "india.gov.in",
        "msme.gov.in",
        "sidbi.in",
        "sbi.co.in",
        "sme.msme.gov.in",
    }
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Serper client.
        
        Args:
            api_key: Serper API key (defaults to SERPER_API_KEY env var)
            
        Raises:
            ValueError: If API key not provided and env var not set
        """
        self.api_key = api_key or os.getenv("SERPER_API_KEY")
        
        if not self.api_key:
            raise ValueError(
                "Serper API key not provided. Set SERPER_API_KEY environment variable "
                "or pass api_key parameter."
            )
        
        self.session = requests.Session()
        self.session.headers.update({
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json"
        })
        
        self.max_retries = 3
        self.retry_backoff = 2  # seconds
    
    def search_news(self, query: str, num_results: int = 5, 
                   filter_trusted: bool = True) -> List[Dict[str, Any]]:
        """
        Search news via Serper news endpoint.
        
        Args:
            query: Search query string
            num_results: Number of results to return (1-100)
            filter_trusted: Filter results to trusted sources only
            
        Returns:
            List of news articles with: title, link, source, snippet
            
        Example:
            results = client.search_news("cotton prices India", num_results=5)
        """
        endpoint = f"{self.BASE_URL}/news"
        payload = {
            "q": query,
            "num": min(num_results, 100),
            "gl": "in",  # Geo-target to India
            "hl": "en"
        }
        
        response = self._make_request(endpoint, payload)
        
        if not response:
            return []
        
        news_items = response.get("news", [])
        
        # Extract relevant fields
        articles = []
        for item in news_items:
            article = {
                "title": item.get("title", ""),
                "link": item.get("link", ""),
                "source": item.get("source", ""),
                "date": item.get("date", ""),
                "snippet": item.get("snippet", ""),
            }
            
            # Filter by trusted sources if enabled
            if filter_trusted:
                source = article.get("source", "").lower()
                if self._is_trusted_source(source):
                    articles.append(article)
            else:
                articles.append(article)
        
        return articles[:num_results]
    
    def search_schemes(self, query: str, num_results: int = 5) -> List[Dict[str, Any]]:
        """
        Search for government schemes via general search endpoint.
        
        Args:
            query: Search query (e.g., "MSME credit guarantee scheme")
            num_results: Number of results to return
            
        Returns:
            List of search results with: title, link, snippet, source
        """
        endpoint = f"{self.BASE_URL}/"
        payload = {
            "q": query + " site:india.gov.in OR site:msme.gov.in OR site:sidbi.in",
            "num": min(num_results, 100),
            "gl": "in",
            "hl": "en"
        }
        
        response = self._make_request(endpoint, payload)
        
        if not response:
            return []
        
        search_results = response.get("organic", [])
        
        # Extract relevant fields
        results = []
        for item in search_results:
            result = {
                "title": item.get("title", ""),
                "link": item.get("link", ""),
                "snippet": item.get("snippet", ""),
                "source": self._extract_domain(item.get("link", "")),
            }
            results.append(result)
        
        return results[:num_results]
    
    def search_multiple_news(self, queries: List[str], num_results: int = 5) -> Dict[str, List[Dict]]:
        """
        Execute multiple news searches and aggregate results.
        
        Args:
            queries: List of search queries
            num_results: Results per query
            
        Returns:
            Dictionary mapping queries to their results
        """
        all_results = {}
        
        for query in queries:
            logger.info(f"Fetching news for: {query}")
            try:
                articles = self.search_news(query, num_results=num_results)
                all_results[query] = articles
            except Exception as e:
                logger.error(f"Error fetching news for '{query}': {str(e)}")
                all_results[query] = []
            
            # Rate limiting: wait between requests
            time.sleep(1)
        
        return all_results
    
    def search_multiple_schemes(self, queries: List[str], num_results: int = 5) -> Dict[str, List[Dict]]:
        """
        Execute multiple scheme searches and aggregate results.
        
        Args:
            queries: List of search queries
            num_results: Results per query
            
        Returns:
            Dictionary mapping queries to their results
        """
        all_results = {}
        
        for query in queries:
            logger.info(f"Fetching schemes for: {query}")
            try:
                results = self.search_schemes(query, num_results=num_results)
                all_results[query] = results
            except Exception as e:
                logger.error(f"Error fetching schemes for '{query}': {str(e)}")
                all_results[query] = []
            
            # Rate limiting: wait between requests
            time.sleep(1)
        
        return all_results
    
    def _make_request(self, endpoint: str, payload: Dict) -> Optional[Dict]:
        """
        Make HTTP request to Serper API with retry logic.
        
        Args:
            endpoint: Full API endpoint URL
            payload: Request payload (JSON)
            
        Returns:
            Parsed JSON response or None if failed
        """
        for attempt in range(self.max_retries):
            try:
                logger.debug(f"Request attempt {attempt + 1}/{self.max_retries}: {endpoint}")
                logger.debug(f"Payload: {payload}")
                
                response = self.session.post(
                    endpoint,
                    json=payload,
                    timeout=10
                )
                
                response.raise_for_status()
                
                logger.debug(f"Status: {response.status_code}")
                return response.json()
            
            except requests.exceptions.Timeout:
                logger.warning(f"Timeout on attempt {attempt + 1}/{self.max_retries}")
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_backoff ** attempt
                    logger.info(f"Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
            
            except requests.exceptions.ConnectionError as e:
                logger.warning(f"Connection error on attempt {attempt + 1}/{self.max_retries}: {str(e)}")
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_backoff ** attempt
                    logger.info(f"Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
            
            except requests.exceptions.HTTPError as e:
                logger.error(f"HTTP error: {e.response.status_code} - {e.response.text}")
                
                # Don't retry on 401/403 (auth issues)
                if e.response.status_code in [401, 403]:
                    raise ValueError(f"Authentication error: {e.response.status_code}")
                
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_backoff ** attempt
                    logger.info(f"Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
            
            except Exception as e:
                logger.error(f"Unexpected error: {str(e)}")
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_backoff ** attempt
                    logger.info(f"Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
        
        logger.error(f"Failed after {self.max_retries} attempts")
        return None
    
    def _is_trusted_source(self, source: str) -> bool:
        """
        Check if source is in trusted sources list.
        
        Args:
            source: Source name/domain
            
        Returns:
            True if source is trusted
        """
        source_lower = source.lower()
        
        # Check exact matches and domain matches
        for trusted in self.TRUSTED_SOURCES:
            if trusted in source_lower or source_lower.endswith(trusted):
                return True
        
        return False
    
    @staticmethod
    def _extract_domain(url: str) -> str:
        """
        Extract domain from URL.
        
        Args:
            url: Full URL
            
        Returns:
            Domain name (e.g., 'example.com')
        """
        if not url:
            return ""
        
        # Remove protocol
        domain = url.replace("https://", "").replace("http://", "")
        
        # Get domain part (before first /)
        domain = domain.split("/")[0]
        
        return domain


# Convenience functions
def fetch_news(queries: List[str], api_key: Optional[str] = None) -> Dict[str, List[Dict]]:
    """
    Fetch news for multiple queries.
    
    Args:
        queries: List of search queries
        api_key: Serper API key (optional, uses env var if not provided)
        
    Returns:
        Dictionary mapping queries to news results
    """
    client = SerperClient(api_key)
    return client.search_multiple_news(queries)


def fetch_schemes(queries: List[str], api_key: Optional[str] = None) -> Dict[str, List[Dict]]:
    """
    Fetch government schemes for multiple queries.
    
    Args:
        queries: List of search queries
        api_key: Serper API key (optional, uses env var if not provided)
        
    Returns:
        Dictionary mapping queries to scheme results
    """
    client = SerperClient(api_key)
    return client.search_multiple_schemes(queries)


# Example usage
if __name__ == "__main__":
    # This requires SERPER_API_KEY environment variable to be set
    try:
        client = SerperClient()
        
        # Test news search
        print("=== Testing News Search ===")
        news_results = client.search_news("cotton prices India", num_results=3)
        for article in news_results:
            print(f"Title: {article['title']}")
            print(f"Source: {article['source']}")
            print(f"Link: {article['link']}\n")
        
        # Test scheme search
        print("\n=== Testing Scheme Search ===")
        scheme_results = client.search_schemes("MSME credit guarantee scheme", num_results=3)
        for result in scheme_results:
            print(f"Title: {result['title']}")
            print(f"Link: {result['link']}\n")
    
    except ValueError as e:
        print(f"Error: {e}")
