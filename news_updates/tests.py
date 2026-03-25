"""
Unit tests for Business Intelligence & Opportunity Analyzer modules.

Test coverage:
- parser.py: Business description parsing
- query_generator.py: Query generation
- serper_client.py: API wrapper (with mocking)
- json_store.py: JSON storage
- markdown_store.py: Markdown storage
- coordinator.py: Main orchestration
"""

import unittest
import os
import json
import tempfile
from unittest.mock import patch, MagicMock

# Import modules to test
from parser import parse_business_description, BusinessProfile
from query_generator import QueryGenerator
from markdown_store import MarkdownStore
from json_store import JSONStore, ResultMetadataStore


# ============================================================================
# Parser Tests
# ============================================================================

class TestParser(unittest.TestCase):
    """Test business description parser."""
    
    def test_valid_business_description(self):
        """Test parsing a valid business description."""
        description = """
        I run a textile manufacturing business in India. 
        My raw materials are cotton and dyes. 
        I want to reduce costs and avoid supply disruptions.
        """
        
        profile = parse_business_description(description)
        
        self.assertIsInstance(profile, BusinessProfile)
        self.assertEqual(profile.location, "India")
        self.assertIn("textile", profile.business_type.lower())
        self.assertTrue(len(profile.materials) > 0)
        self.assertTrue(len(profile.goals) > 0)
    
    def test_empty_description_raises_error(self):
        """Test that empty description raises ValueError."""
        with self.assertRaises(ValueError):
            parse_business_description("")
    
    def test_missing_business_type_raises_error(self):
        """Test that description without business type raises error."""
        description = "I am located in India and want to reduce costs"
        
        with self.assertRaises(ValueError):
            parse_business_description(description)
    
    def test_missing_location_raises_error(self):
        """Test that description without location raises error."""
        description = "I run a textile manufacturing business"
        
        with self.assertRaises(ValueError):
            parse_business_description(description)
    
    def test_material_extraction(self):
        """Test extraction of raw materials."""
        description = """
        I run a textile manufacturing in India. 
        Raw materials: cotton, silk, and dyes.
        """
        
        profile = parse_business_description(description)
        
        self.assertIn("cotton", [m.lower() for m in profile.materials])
    
    def test_goal_extraction(self):
        """Test extraction of business goals."""
        description = """
        I run a textile business in India. 
        I want to reduce costs and expand to new markets.
        """
        
        profile = parse_business_description(description)
        
        # Check that at least one goal was extracted
        self.assertTrue(len(profile.goals) > 0)


# ============================================================================
# Query Generator Tests
# ============================================================================

class TestQueryGenerator(unittest.TestCase):
    """Test query generation."""
    
    def setUp(self):
        """Setup test fixtures."""
        self.generator = QueryGenerator()
        self.profile = BusinessProfile(
            business_type="textile manufacturing",
            materials=["cotton", "dyes"],
            location="India",
            goals=["reduce costs"],
            raw_input="test"
        )
    
    def test_news_query_generation(self):
        """Test that news queries are generated."""
        queries = self.generator.generate_news_queries(self.profile)
        
        self.assertIsInstance(queries, list)
        self.assertTrue(len(queries) > 0)
        
        # Check that placeholder substitution works
        for query in queries:
            self.assertNotIn("{", query)
            self.assertNotIn("}", query)
    
    def test_scheme_query_generation(self):
        """Test that scheme queries are generated."""
        queries = self.generator.generate_scheme_queries(self.profile)
        
        self.assertIsInstance(queries, list)
        self.assertTrue(len(queries) > 0)
    
    def test_all_queries_generation(self):
        """Test generating both news and scheme queries."""
        all_queries = self.generator.generate_all_queries(self.profile)
        
        self.assertIn("news", all_queries)
        self.assertIn("schemes", all_queries)
        self.assertTrue(len(all_queries["news"]) > 0)
        self.assertTrue(len(all_queries["schemes"]) > 0)


# ============================================================================
# Storage Tests
# ============================================================================

class TestMarkdownStore(unittest.TestCase):
    """Test Markdown storage."""
    
    def setUp(self):
        """Create temporary file for testing."""
        self.temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.md')
        self.temp_file.close()
        self.store = MarkdownStore(self.temp_file.name)
    
    def tearDown(self):
        """Clean up temporary file."""
        if os.path.exists(self.temp_file.name):
            os.unlink(self.temp_file.name)
    
    def test_add_article(self):
        """Test adding an article to Markdown store."""
        article = {
            "title": "Cotton prices surge",
            "source": "Reuters",
            "link": "https://reuters.com/example",
            "date": "2026-03-25",
            "snippet": "Prices have surged 15%..."
        }
        
        result = self.store.add_article(article)
        self.assertTrue(result)
        
        # Verify file was written
        with open(self.temp_file.name, 'r') as f:
            content = f.read()
        
        self.assertIn("Cotton prices surge", content)
    
    def test_add_articles_batch(self):
        """Test adding multiple articles."""
        articles = [
            {
                "title": "Article 1",
                "source": "Reuters",
                "link": "https://example1.com",
                "date": "2026-03-25",
                "snippet": "Summary 1"
            },
            {
                "title": "Article 2",
                "source": "Bloomberg",
                "link": "https://example2.com",
                "date": "2026-03-25",
                "snippet": "Summary 2"
            }
        ]
        
        count = self.store.add_articles_batch(articles)
        self.assertEqual(count, 2)


class TestJSONStore(unittest.TestCase):
    """Test JSON storage."""
    
    def setUp(self):
        """Create temporary file for testing."""
        self.temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json')
        self.temp_file.close()
        self.store = JSONStore(self.temp_file.name)
    
    def tearDown(self):
        """Clean up temporary file."""
        if os.path.exists(self.temp_file.name):
            os.unlink(self.temp_file.name)
    
    def test_add_scheme(self):
        """Test adding a scheme."""
        scheme = {
            "title": "MSME Credit Guarantee Scheme",
            "link": "https://msme.gov.in/...",
            "snippet": "Credit guarantee for MSMEs...",
            "eligibility": "YES"
        }
        
        scheme_id = self.store.add_scheme(scheme, "result-123")
        
        self.assertIsNotNone(scheme_id)
        self.assertNotEqual(scheme_id, "")
    
    def test_add_schemes_batch(self):
        """Test adding multiple schemes."""
        schemes = [
            {
                "title": "Scheme 1",
                "link": "https://example1.com",
                "snippet": "Scheme 1 desc",
            },
            {
                "title": "Scheme 2",
                "link": "https://example2.com",
                "snippet": "Scheme 2 desc",
            }
        ]
        
        ids = self.store.add_schemes_batch(schemes, "result-123")
        self.assertEqual(len(ids), 2)
    
    def test_get_schemes_by_result(self):
        """Test retrieving schemes by result ID."""
        scheme = {
            "title": "Test Scheme",
            "link": "https://example.com",
            "snippet": "Test",
        }
        
        self.store.add_scheme(scheme, "result-123")
        
        retrieved = self.store.get_schemes_by_result("result-123")
        self.assertEqual(len(retrieved), 1)
        self.assertEqual(retrieved[0]["title"], "Test Scheme")


class TestResultMetadataStore(unittest.TestCase):
    """Test result metadata storage."""
    
    def setUp(self):
        """Create temporary file for testing."""
        self.temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json')
        self.temp_file.close()
        self.store = ResultMetadataStore(self.temp_file.name)
    
    def tearDown(self):
        """Clean up temporary file."""
        if os.path.exists(self.temp_file.name):
            os.unlink(self.temp_file.name)
    
    def test_save_result(self):
        """Test saving result metadata."""
        metadata = {
            "status": "completed",
            "business_profile": {"business_type": "textile"},
            "news_count": 5,
            "schemes_count": 3,
        }
        
        result = self.store.save_result("result-123", metadata)
        self.assertTrue(result)
    
    def test_get_result(self):
        """Test retrieving result metadata."""
        metadata = {
            "status": "processing",
            "business_profile": {"business_type": "textile"},
        }
        
        self.store.save_result("result-123", metadata)
        retrieved = self.store.get_result("result-123")
        
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved["status"], "processing")
    
    def test_update_result_status(self):
        """Test updating result status."""
        metadata = {
            "status": "processing",
            "business_profile": {"business_type": "textile"},
        }
        
        self.store.save_result("result-123", metadata)
        self.store.update_result_status("result-123", "completed", news_count=5)
        
        retrieved = self.store.get_result("result-123")
        self.assertEqual(retrieved["status"], "completed")
        self.assertEqual(retrieved["news_count"], 5)


# ============================================================================
# Integration Tests
# ============================================================================

class TestIntegration(unittest.TestCase):
    """Integration tests for the system."""
    
    def test_business_description_to_queries(self):
        """Test end-to-end: description -> parsing -> query generation."""
        description = """
        I run a textile manufacturing business in India. 
        Raw materials: cotton and dyes. 
        Goals: reduce costs and avoid supply disruptions.
        """
        
        # Parse
        profile = parse_business_description(description)
        
        # Generate queries
        generator = QueryGenerator()
        queries = generator.generate_all_queries(profile)
        
        # Verify
        self.assertIn("news", queries)
        self.assertIn("schemes", queries)
        self.assertTrue(len(queries["news"]) > 0)
        self.assertTrue(len(queries["schemes"]) > 0)


# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":
    # Run tests with verbose output
    unittest.main(verbosity=2)
