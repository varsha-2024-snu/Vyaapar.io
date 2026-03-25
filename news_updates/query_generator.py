"""
Query Generator Module: Create optimized search queries for Serper API.

Converts business profile data into multiple targeted queries for:
1. News searches (supply chain, price trends, regulations, competitors)
2. Government scheme searches (MSME, subsidies, industry-specific programs)

This module ensures we fetch the most relevant data for each business.
"""

import re
from typing import List, Dict, Any
from parser import BusinessProfile


class QueryGenerator:
    """Generate targeted Serper queries from business profile."""
    
    def __init__(self):
        """Initialize query generator with templates."""
        self.news_templates = [
            "{material} price trends India",
            "{material} supply chain disruptions",
            "{material} supplier shortage",
            "{business} industry news India",
            "{business} regulations India",
            "{location} {business} market",
            "{location} trade policy {material}",
            "export duty {material} India",
            "import restrictions {material}",
            "{business} cost reduction strategies",
            "MSME {business} government support",
            "sustainable {business} India",
            "{business} automation trends",
            "raw material shortage {material}",
            "{business} supply chain resilience",
        ]
        
        self.scheme_templates = [
            "MSME schemes {location} {business}",
            "government subsidy {business} India",
            "{material} industry subsidy scheme",
            "export promotion scheme {business}",
            "technology upgrade scheme {business}",
            "MSME credit guarantee scheme",
            "Pradhan Mantri MSME Scheme",
            "production linked incentive scheme {business}",
            "government grant {business} India",
            "raw material subsidy {business}",
            "working capital loan MSME {location}",
            "payroll subsidy MSME India",
            "innovation subsidy {business}",
            "sustainability scheme {business}",
            "skill development scheme {business}",
        ]
    
    def generate_news_queries(self, profile: BusinessProfile, max_queries: int = 8) -> List[str]:
        """
        Generate news search queries tailored to the business.
        
        Args:
            profile: BusinessProfile object
            max_queries: Maximum number of queries to generate
            
        Returns:
            List of search query strings
        """
        queries = []
        used_templates = set()
        
        # Material-specific queries
        for material in profile.materials[:2]:  # Top 2 materials
            for template in self.news_templates[:5]:
                if "{material}" in template:
                    query = template.replace("{material}", material)
                    query = query.replace("{business}", profile.business_type)
                    query = query.replace("{location}", profile.location)
                    
                    if query not in used_templates:
                        queries.append(query)
                        used_templates.add(query)
                    
                    if len(queries) >= max_queries:
                        return queries[:max_queries]
        
        # Business-specific queries
        for template in self.news_templates[5:]:
            query = template.replace("{material}", profile.materials[0] if profile.materials else "materials")
            query = query.replace("{business}", profile.business_type)
            query = query.replace("{location}", profile.location)
            
            if query not in used_templates:
                queries.append(query)
                used_templates.add(query)
            
            if len(queries) >= max_queries:
                return queries[:max_queries]
        
        return queries[:max_queries]
    
    def generate_scheme_queries(self, profile: BusinessProfile, max_queries: int = 6) -> List[str]:
        """
        Generate government scheme search queries.
        
        Args:
            profile: BusinessProfile object
            max_queries: Maximum number of queries to generate
            
        Returns:
            List of search query strings
        """
        queries = []
        used_templates = set()
        
        # Industry-specific scheme queries
        for template in self.scheme_templates[:5]:
            query = template.replace("{material}", profile.materials[0] if profile.materials else "materials")
            query = query.replace("{business}", profile.business_type)
            query = query.replace("{location}", profile.location)
            
            if query not in used_templates:
                queries.append(query)
                used_templates.add(query)
            
            if len(queries) >= max_queries:
                return queries[:max_queries]
        
        # Generic MSME scheme queries
        for template in self.scheme_templates[5:]:
            query = template.replace("{material}", profile.materials[0] if profile.materials else "raw materials")
            query = query.replace("{business}", profile.business_type)
            query = query.replace("{location}", profile.location)
            
            if query not in used_templates:
                queries.append(query)
                used_templates.add(query)
            
            if len(queries) >= max_queries:
                return queries[:max_queries]
        
        return queries[:max_queries]
    
    def generate_all_queries(self, profile: BusinessProfile, 
                           max_news: int = 8, 
                           max_schemes: int = 6) -> Dict[str, List[str]]:
        """
        Generate both news and scheme queries.
        
        Args:
            profile: BusinessProfile object
            max_news: Maximum news queries
            max_schemes: Maximum scheme queries
            
        Returns:
            Dictionary with 'news' and 'schemes' query lists
        """
        return {
            "news": self.generate_news_queries(profile, max_news),
            "schemes": self.generate_scheme_queries(profile, max_schemes)
        }


def generate_queries(business_description: str) -> Dict[str, List[str]]:
    """
    End-to-end: Parse business description and generate queries.
    
    Args:
        business_description: Raw business description text
        
    Returns:
        Dictionary with 'news' and 'schemes' query lists
        
    Raises:
        ValueError: If business description cannot be parsed
    """
    from parser import parse_business_description
    
    profile = parse_business_description(business_description)
    generator = QueryGenerator()
    return generator.generate_all_queries(profile)


def format_queries_for_display(queries: Dict[str, List[str]]) -> str:
    """
    Format queries as readable text.
    
    Args:
        queries: Dictionary from generate_queries()
        
    Returns:
        Formatted string for display/logging
    """
    output = []
    output.append("=== NEWS QUERIES ===")
    for i, query in enumerate(queries.get("news", []), 1):
        output.append(f"{i}. {query}")
    
    output.append("\n=== SCHEME QUERIES ===")
    for i, query in enumerate(queries.get("schemes", []), 1):
        output.append(f"{i}. {query}")
    
    return "\n".join(output)


# Example usage
if __name__ == "__main__":
    from parser import parse_business_description
    
    test_description = """
    I run a textile manufacturing business in India. My raw materials are cotton and dyes. 
    I want to reduce costs and avoid supply disruptions. Our location is in Maharashtra.
    """
    
    profile = parse_business_description(test_description)
    generator = QueryGenerator()
    queries = generator.generate_all_queries(profile)
    
    print("Generated Queries:")
    print(format_queries_for_display(queries))
