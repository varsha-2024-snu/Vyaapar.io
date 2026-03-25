"""
Markdown Store Module: Store news results in human-readable Markdown format.

Appends news articles to news_log.md with timestamps and structured formatting.
Format makes it easy to review results manually or export to documents.
"""

import os
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


class MarkdownStore:
    """Store and retrieve news articles in Markdown format."""
    
    def __init__(self, file_path: str = "news_log.md"):
        """
        Initialize Markdown store.
        
        Args:
            file_path: Path to news log Markdown file
        """
        self.file_path = file_path
        self._ensure_file_exists()
    
    def _ensure_file_exists(self):
        """Create file with header if it doesn't exist."""
        if not os.path.exists(self.file_path):
            header = "# Business Intelligence News Log\n\n"
            header += "Automatically generated news intelligence for business analysis.\n\n"
            header += "---\n\n"
            
            with open(self.file_path, "w") as f:
                f.write(header)
            
            logger.info(f"Created new Markdown store: {self.file_path}")
    
    def add_article(self, article: Dict[str, Any], business_type: str = "", 
                   impact: str = "", action: str = "", result_id: str = "") -> bool:
        """
        Add a single news article to the log.
        
        Args:
            article: Article data with keys: title, source, link, snippet, date
            business_type: Type of business (context)
            impact: Impact analysis (HIGH/MEDIUM/LOW)
            action: Recommended action
            result_id: Associated result ID
            
        Returns:
            True if successful, False otherwise
        """
        try:
            entry = self._format_article(article, business_type, impact, action, result_id)
            
            with open(self.file_path, "a") as f:
                f.write(entry)
                f.write("\n")
            
            logger.info(f"Added article: {article.get('title', 'Unknown')[:50]}")
            return True
        
        except Exception as e:
            logger.error(f"Error adding article to Markdown store: {str(e)}")
            return False
    
    def add_articles_batch(self, articles: List[Dict[str, Any]], 
                          business_type: str = "", impact_analysis: Optional[Dict] = None,
                          result_id: str = "") -> int:
        """
        Add multiple articles from a result batch.
        
        Args:
            articles: List of article dictionaries
            business_type: Type of business
            impact_analysis: Optional dict mapping article titles to {impact, action}
            result_id: Associated result ID
            
        Returns:
            Number of articles successfully added
        """
        count = 0
        
        try:
            with open(self.file_path, "a") as f:
                for article in articles:
                    title = article.get("title", "Unknown")
                    
                    impact = ""
                    action = ""
                    
                    if impact_analysis and title in impact_analysis:
                        impact = impact_analysis[title].get("impact", "")
                        action = impact_analysis[title].get("action", "")
                    
                    entry = self._format_article(article, business_type, impact, action, result_id)
                    f.write(entry)
                    f.write("\n")
                    count += 1
            
            logger.info(f"Added {count} articles to Markdown store")
            return count
        
        except Exception as e:
            logger.error(f"Error adding batch to Markdown store: {str(e)}")
            return count
    
    def _format_article(self, article: Dict[str, Any], business_type: str = "", 
                       impact: str = "", action: str = "", result_id: str = "") -> str:
        """
        Format article as Markdown section.
        
        Args:
            article: Article data
            business_type: Type of business
            impact: Impact level
            action: Recommended action
            result_id: Result ID
            
        Returns:
            Formatted Markdown string
        """
        lines = []
        
        # Timestamp and metadata
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines.append(f"## {article.get('title', 'Unknown News')}")
        lines.append("")
        
        # Metadata line
        metadata = f"**Source:** {article.get('source', 'Unknown')} | **Date:** {article.get('date', timestamp)}"
        if result_id:
            metadata += f" | **ID:** {result_id}"
        lines.append(metadata)
        
        # Link
        link = article.get('link', '#')
        lines.append(f"[Read Full Article]({link})")
        lines.append("")
        
        # Summary/snippet
        snippet = article.get('snippet', '')
        if snippet:
            lines.append("**Summary:**")
            lines.append(f"> {snippet}")
            lines.append("")
        
        # Analysis
        if business_type:
            lines.append(f"**Business Impact:** {business_type}")
        
        if impact:
            lines.append(f"**Impact Level:** {impact}")
        
        if action:
            lines.append(f"**Action:** {action}")
        
        # Separator
        lines.append("")
        lines.append("---")
        lines.append("")
        
        return "\n".join(lines)
    
    def get_articles(self, limit: int = 10) -> List[Dict[str, str]]:
        """
        Read recent articles from log.
        
        Args:
            limit: Maximum articles to retrieve
            
        Returns:
            List of article entries (simplified format)
        """
        articles = []
        
        try:
            with open(self.file_path, "r") as f:
                content = f.read()
            
            # Parse articles by section headers
            sections = content.split("## ")[1:]  # Skip file header
            
            for section in sections[:limit]:
                lines = section.split("\n")
                title = lines[0]
                
                # Extract metadata
                article = {"title": title}
                
                for line in lines[1:]:
                    if line.startswith("**Source:**"):
                        # Parse source from metadata line
                        parts = line.split(" | ")
                        if parts:
                            source = parts[0].replace("**Source:** ", "").strip()
                            article["source"] = source
                    elif line.startswith("[Read Full Article]"):
                        # Extract link
                        import re
                        match = re.search(r'\((.*?)\)', line)
                        if match:
                            article["link"] = match.group(1)
                    elif line.startswith("> "):
                        article["snippet"] = line[2:]
                
                articles.append(article)
        
        except Exception as e:
            logger.error(f"Error reading articles from Markdown store: {str(e)}")
        
        return articles
    
    def clear(self) -> bool:
        """
        Clear all articles and reinitialize file.
        
        Returns:
            True if successful
        """
        try:
            self._ensure_file_exists()
            logger.info("Cleared Markdown store")
            return True
        except Exception as e:
            logger.error(f"Error clearing Markdown store: {str(e)}")
            return False


# Convenience functions
def store_news_articles(articles: List[Dict[str, Any]], 
                       business_type: str = "", 
                       impact_analysis: Optional[Dict] = None,
                       file_path: str = "news_log.md") -> int:
    """
    Store news articles to file.
    
    Args:
        articles: List of article dictionaries
        business_type: Business type for context
        impact_analysis: Optional impact analysis mapping
        file_path: Output file path
        
    Returns:
        Number of articles stored
    """
    store = MarkdownStore(file_path)
    return store.add_articles_batch(articles, business_type, impact_analysis)


def get_recent_news(limit: int = 10, file_path: str = "news_log.md") -> List[Dict]:
    """
    Get recent news articles from log.
    
    Args:
        limit: Number of articles to retrieve
        file_path: Log file path
        
    Returns:
        List of articles
    """
    store = MarkdownStore(file_path)
    return store.get_articles(limit)


# Example usage
if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(level=logging.INFO)
    
    store = MarkdownStore("test_news_log.md")
    
    # Test article
    test_article = {
        "title": "Cotton prices surge in India amid supply concerns",
        "source": "Reuters",
        "link": "https://reuters.com/example",
        "date": "2026-03-25",
        "snippet": "Cotton prices in India have surged 15% this week due to supply chain disruptions..."
    }
    
    # Add article
    store.add_article(
        test_article,
        business_type="Textile Manufacturing",
        impact="HIGH",
        action="Review inventory and consider alternative suppliers",
        result_id="result-123"
    )
    
    print(f"Articles: {store.get_articles(1)}")
