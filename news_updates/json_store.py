"""
JSON Store Module: Store schemes and analysis results in JSON format.

Manages:
- Government scheme information
- Result metadata and analysis records
- Job history for scheduled tasks
"""

import os
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from uuid import uuid4

logger = logging.getLogger(__name__)


class JSONStore:
    """Store and retrieve structured data in JSON format."""
    
    def __init__(self, file_path: str = "scheme_log.json"):
        """
        Initialize JSON store.
        
        Args:
            file_path: Path to JSON file
        """
        self.file_path = file_path
        self._ensure_file_exists()
    
    def _ensure_file_exists(self):
        """Create file with empty array if it doesn't exist."""
        if not os.path.exists(self.file_path):
            self._write_file([])
            logger.info(f"Created new JSON store: {self.file_path}")
    
    def _read_file(self) -> List[Dict]:
        """Read entire file and return as list."""
        try:
            with open(self.file_path, "r") as f:
                content = f.read().strip()
                if not content:
                    return []
                return json.loads(content)
        except json.JSONDecodeError:
            logger.warning(f"Invalid JSON in {self.file_path}, returning empty list")
            return []
    
    def _write_file(self, data: List[Dict]):
        """Write data to file as JSON."""
        try:
            with open(self.file_path, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Error writing to JSON store: {str(e)}")
    
    def add_scheme(self, scheme: Dict[str, Any], result_id: str = "") -> str:
        """
        Add a government scheme record.
        
        Args:
            scheme: Scheme data with keys: title, link, snippet, eligibility, etc.
            result_id: Associated result ID
            
        Returns:
            Scheme ID (UUID)
        """
        try:
            scheme_id = str(uuid4())
            
            record = {
                "id": scheme_id,
                "result_id": result_id,
                "created_at": datetime.now().isoformat(),
                "title": scheme.get("title", ""),
                "link": scheme.get("link", ""),
                "snippet": scheme.get("snippet", ""),
                "source": scheme.get("source", ""),
                "eligibility": scheme.get("eligibility", ""),
                "why_suits_business": scheme.get("why_suits_business", ""),
                "gaps": scheme.get("gaps", ""),
                "next_steps": scheme.get("next_steps", ""),
            }
            
            data = self._read_file()
            data.append(record)
            self._write_file(data)
            
            logger.info(f"Added scheme: {scheme.get('title', 'Unknown')[:50]}")
            return scheme_id
        
        except Exception as e:
            logger.error(f"Error adding scheme: {str(e)}")
            return ""
    
    def add_schemes_batch(self, schemes: List[Dict[str, Any]], result_id: str = "") -> List[str]:
        """
        Add multiple schemes.
        
        Args:
            schemes: List of scheme dictionaries
            result_id: Associated result ID
            
        Returns:
            List of scheme IDs created
        """
        scheme_ids = []
        
        try:
            data = self._read_file()
            
            for scheme in schemes:
                scheme_id = str(uuid4())
                
                record = {
                    "id": scheme_id,
                    "result_id": result_id,
                    "created_at": datetime.now().isoformat(),
                    "title": scheme.get("title", ""),
                    "link": scheme.get("link", ""),
                    "snippet": scheme.get("snippet", ""),
                    "source": scheme.get("source", ""),
                    "eligibility": scheme.get("eligibility", ""),
                    "why_suits_business": scheme.get("why_suits_business", ""),
                    "gaps": scheme.get("gaps", ""),
                    "next_steps": scheme.get("next_steps", ""),
                }
                
                data.append(record)
                scheme_ids.append(scheme_id)
            
            self._write_file(data)
            logger.info(f"Added {len(scheme_ids)} schemes")
        
        except Exception as e:
            logger.error(f"Error adding schemes batch: {str(e)}")
        
        return scheme_ids
    
    def get_schemes_by_result(self, result_id: str) -> List[Dict[str, Any]]:
        """
        Get all schemes for a specific result ID.
        
        Args:
            result_id: Result ID to filter by
            
        Returns:
            List of scheme records
        """
        try:
            data = self._read_file()
            return [s for s in data if s.get("result_id") == result_id]
        except Exception as e:
            logger.error(f"Error retrieving schemes: {str(e)}")
            return []
    
    def get_all_schemes(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get all schemes (most recent first).
        
        Args:
            limit: Maximum number to retrieve
            
        Returns:
            List of scheme records
        """
        try:
            data = self._read_file()
            # Sort by created_at descending
            data.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return data[:limit]
        except Exception as e:
            logger.error(f"Error retrieving all schemes: {str(e)}")
            return []
    
    def search_schemes(self, keyword: str) -> List[Dict[str, Any]]:
        """
        Search schemes by keyword (title/snippet).
        
        Args:
            keyword: Search keyword
            
        Returns:
            List of matching schemes
        """
        try:
            data = self._read_file()
            keyword_lower = keyword.lower()
            
            results = []
            for scheme in data:
                title = scheme.get("title", "").lower()
                snippet = scheme.get("snippet", "").lower()
                
                if keyword_lower in title or keyword_lower in snippet:
                    results.append(scheme)
            
            return results
        except Exception as e:
            logger.error(f"Error searching schemes: {str(e)}")
            return []
    
    def clear(self) -> bool:
        """Clear all records."""
        try:
            self._write_file([])
            logger.info("Cleared JSON store")
            return True
        except Exception as e:
            logger.error(f"Error clearing JSON store: {str(e)}")
            return False


class ResultMetadataStore:
    """Store result metadata and analysis summaries."""
    
    def __init__(self, file_path: str = "results_metadata.json"):
        """
        Initialize result metadata store.
        
        Args:
            file_path: Path to metadata file
        """
        self.file_path = file_path
        self._ensure_file_exists()
    
    def _ensure_file_exists(self):
        """Create empty metadata dict if file doesn't exist."""
        if not os.path.exists(self.file_path):
            self._write_file({})
    
    def _read_file(self) -> Dict:
        """Read and return metadata dict."""
        try:
            with open(self.file_path, "r") as f:
                content = f.read().strip()
                if not content:
                    return {}
                return json.loads(content)
        except json.JSONDecodeError:
            return {}
    
    def _write_file(self, data: Dict):
        """Write metadata dict to file."""
        try:
            with open(self.file_path, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Error writing metadata: {str(e)}")
    
    def save_result(self, result_id: str, metadata: Dict[str, Any]) -> bool:
        """
        Save result metadata.
        
        Args:
            result_id: Unique result ID
            metadata: Result metadata (business_profile, status, created_at, etc.)
            
        Returns:
            True if successful
        """
        try:
            data = self._read_file()
            
            data[result_id] = {
                "created_at": datetime.now().isoformat(),
                "status": metadata.get("status", "processing"),
                "business_profile": metadata.get("business_profile", {}),
                "news_count": metadata.get("news_count", 0),
                "schemes_count": metadata.get("schemes_count", 0),
                "completed_at": metadata.get("completed_at"),
            }
            
            self._write_file(data)
            logger.info(f"Saved result metadata: {result_id}")
            return True
        
        except Exception as e:
            logger.error(f"Error saving result metadata: {str(e)}")
            return False
    
    def get_result(self, result_id: str) -> Optional[Dict]:
        """
        Get result metadata.
        
        Args:
            result_id: Unique result ID
            
        Returns:
            Metadata dict or None if not found
        """
        try:
            data = self._read_file()
            return data.get(result_id)
        except Exception as e:
            logger.error(f"Error retrieving result: {str(e)}")
            return None
    
    def update_result_status(self, result_id: str, status: str, 
                            news_count: int = 0, schemes_count: int = 0) -> bool:
        """
        Update result status and counts.
        
        Args:
            result_id: Unique result ID
            status: New status (processing/completed/failed)
            news_count: Number of news articles
            schemes_count: Number of schemes
            
        Returns:
            True if successful
        """
        try:
            data = self._read_file()
            
            if result_id in data:
                data[result_id]["status"] = status
                data[result_id]["news_count"] = news_count
                data[result_id]["schemes_count"] = schemes_count
                
                if status == "completed":
                    data[result_id]["completed_at"] = datetime.now().isoformat()
                
                self._write_file(data)
                return True
            
            return False
        
        except Exception as e:
            logger.error(f"Error updating result status: {str(e)}")
            return False
    
    def get_all_results(self, limit: int = 50) -> List[Dict]:
        """
        Get all results (most recent first).
        
        Args:
            limit: Maximum to retrieve
            
        Returns:
            List of result metadata dicts
        """
        try:
            data = self._read_file()
            
            # Convert to list and sort by creation date
            results = []
            for result_id, metadata in data.items():
                entry = {"id": result_id}
                entry.update(metadata)
                results.append(entry)
            
            results.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return results[:limit]
        
        except Exception as e:
            logger.error(f"Error retrieving all results: {str(e)}")
            return []
    
    def clear(self) -> bool:
        """Clear all metadata."""
        try:
            self._write_file({})
            logger.info("Cleared result metadata store")
            return True
        except Exception as e:
            logger.error(f"Error clearing metadata store: {str(e)}")
            return False


# Convenience functions
def store_schemes(schemes: List[Dict], result_id: str = "", 
                 file_path: str = "scheme_log.json") -> List[str]:
    """Store schemes to file."""
    store = JSONStore(file_path)
    return store.add_schemes_batch(schemes, result_id)


def get_schemes(result_id: str, file_path: str = "scheme_log.json") -> List[Dict]:
    """Get schemes for a result."""
    store = JSONStore(file_path)
    return store.get_schemes_by_result(result_id)


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    # Test scheme store
    scheme_store = JSONStore("test_scheme_log.json")
    
    test_scheme = {
        "title": "MSME Credit Guarantee Scheme",
        "link": "https://msme.gov.in/...",
        "snippet": "Credit guarantee for MSMEs...",
        "eligibility": "YES",
        "why_suits_business": "Matches criteria for textile MSME",
    }
    
    scheme_id = scheme_store.add_scheme(test_scheme, "result-123")
    print(f"Created scheme: {scheme_id}")
    
    # Test result metadata
    metadata_store = ResultMetadataStore("test_results_metadata.json")
    
    result_meta = {
        "status": "processing",
        "business_profile": {"business_type": "textile"},
        "news_count": 5,
        "schemes_count": 3,
    }
    
    metadata_store.save_result("result-123", result_meta)
    print(f"Saved result metadata")
    
    retrieved = metadata_store.get_result("result-123")
    print(f"Retrieved: {retrieved}")
