"""
REST API Module: FastAPI application exposing the analyzer as HTTP endpoints.

Endpoints:
- POST /analyze: Submit business description for analysis
- GET /results/{id}: Retrieve completed analysis
- GET /status/{id}: Check analysis status
- GET /results: List recent results
- GET /health: Health check
- GET /: Root endpoint
"""

import logging
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Dict, Any, Optional

from coordinator import Coordinator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Business Intelligence & Opportunity Analyzer",
    description="AI-powered system for analyzing business opportunities through news and government schemes",
    version="1.0.0"
)

# Initialize coordinator (persistent across requests)
try:
    coordinator = Coordinator()
except ValueError as e:
    logger.error(f"Failed to initialize coordinator: {e}")
    coordinator = None


# ============================================================================
# Pydantic Models
# ============================================================================

class AnalyzeRequest(BaseModel):
    """Request body for analyze endpoint."""
    business_description: str
    
    class Config:
        example = {
            "business_description": "I run a textile manufacturing business in India specializing in cotton fabrics..."
        }


class StatusResponse(BaseModel):
    """Response for status endpoint."""
    result_id: str
    status: str
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    news_count: int = 0
    schemes_count: int = 0


class ErrorResponse(BaseModel):
    """Standard error response."""
    error: str
    message: str
    status: int


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    coordinator: Optional[str] = None
    error: Optional[str] = None


class RootResponse(BaseModel):
    """Root endpoint response."""
    service: str
    version: str
    status: str
    endpoints: Dict[str, str]


class ListResultsResponse(BaseModel):
    """Response for listing results."""
    count: int
    results: list


# ============================================================================
# Utility Functions
# ============================================================================

def validate_coordinator() -> tuple[bool, Optional[str]]:
    """Check if coordinator is initialized."""
    if not coordinator:
        return False, "API keys not configured. Check SERPER_API_KEY and GEMINI_API_KEY environment variables."
    return True, None


def validate_business_description(description: str) -> tuple[bool, Optional[str]]:
    """Validate business description."""
    description = description.strip()
    
    if not description:
        return False, "Field 'business_description' is required and cannot be empty"
    
    if len(description) < 20:
        return False, "Business description must be at least 20 characters"
    
    if len(description) > 5000:
        return False, "Business description must not exceed 5000 characters"
    
    return True, None


# ============================================================================
# Endpoints
# ============================================================================

@app.get("/", response_model=RootResponse)
async def root():
    """Root endpoint - API health check."""
    return {
        "service": "Business Intelligence & Opportunity Analyzer",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "POST /analyze": "Submit business description for analysis",
            "GET /results/{id}": "Retrieve analysis results",
            "GET /status/{id}": "Check analysis status",
            "GET /results": "List recent results",
            "GET /health": "Health check",
            "GET /": "Root endpoint"
        }
    }


@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint."""
    is_ready, error_msg = validate_coordinator()
    
    if not is_ready:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "error": error_msg
            }
        )
    
    return {
        "status": "healthy",
        "coordinator": "ready"
    }


@app.post("/analyze")
async def analyze(request: AnalyzeRequest):
    """
    Submit a business description for analysis.
    
    Request Body:
    - business_description (str): Description of the business
    
    Returns:
    - result_id: Unique ID for this analysis
    - status: Current status of the analysis
    - data: Analysis results including business profile, news insights, and scheme opportunities
    """
    try:
        # Validate coordinator
        is_ready, error_msg = validate_coordinator()
        if not is_ready:
            raise HTTPException(status_code=503, detail=error_msg)
        
        # Validate request
        is_valid, error_msg = validate_business_description(request.business_description)
        if not is_valid:
            raise HTTPException(status_code=400, detail=error_msg)
        
        business_description = request.business_description.strip()
        
        logger.info(f"Starting analysis for business description (first 50 chars): {business_description[:50]}...")
        
        # Run analysis
        try:
            analysis_result = coordinator.analyze_business(business_description)
            
            return {
                "result_id": analysis_result["result_id"],
                "status": analysis_result["status"],
                "created_at": analysis_result["created_at"],
                "message": "Analysis completed successfully",
                "data": {
                    "business_profile": analysis_result["business_profile"],
                    "news_insights": analysis_result["news_insights"],
                    "scheme_opportunities": analysis_result["scheme_opportunities"],
                    "summary": analysis_result["summary"]
                }
            }
        
        except ValueError as e:
            logger.warning(f"Validation error during analysis: {e}")
            raise HTTPException(status_code=400, detail=str(e))
        
        except Exception as e:
            logger.error(f"Error during analysis: {e}")
            raise HTTPException(
                status_code=500,
                detail="An error occurred while analyzing the business description"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in /analyze: {e}")
        raise HTTPException(status_code=500, detail="An unexpected error occurred")


@app.get("/results/{result_id}")
async def get_results(result_id: str):
    """
    Retrieve analysis results for a completed analysis.
    
    Parameters:
    - result_id (str): The unique ID of the analysis
    
    Returns:
    - Complete analysis results including business profile, news insights, and scheme opportunities
    """
    try:
        is_ready, error_msg = validate_coordinator()
        if not is_ready:
            raise HTTPException(status_code=503, detail=error_msg)
        
        if not result_id or not result_id.strip():
            raise HTTPException(status_code=400, detail="Result ID is required")
        
        logger.info(f"Retrieving results for: {result_id}")
        
        result = coordinator.get_result(result_id)
        
        if not result:
            raise HTTPException(
                status_code=404,
                detail=f"No analysis found with ID: {result_id}"
            )
        
        return result
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving results: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while retrieving results")


@app.get("/status/{result_id}", response_model=StatusResponse)
async def get_status(result_id: str):
    """
    Check the status of an analysis.
    
    Parameters:
    - result_id (str): The unique ID of the analysis
    
    Returns:
    - Status information: result_id, status (processing/completed/failed), timestamps, news/schemes count
    """
    try:
        is_ready, error_msg = validate_coordinator()
        if not is_ready:
            raise HTTPException(status_code=503, detail=error_msg)
        
        if not result_id or not result_id.strip():
            raise HTTPException(status_code=400, detail="Result ID is required")
        
        logger.info(f"Checking status for: {result_id}")
        
        metadata = coordinator.metadata_store.get_result(result_id)
        
        if not metadata:
            raise HTTPException(
                status_code=404,
                detail=f"No analysis found with ID: {result_id}"
            )
        
        return {
            "result_id": result_id,
            "status": metadata.get("status", "unknown"),
            "created_at": metadata.get("created_at"),
            "completed_at": metadata.get("completed_at"),
            "news_count": metadata.get("news_count", 0),
            "schemes_count": metadata.get("schemes_count", 0),
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error checking status: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while checking status")


@app.get("/results", response_model=ListResultsResponse)
async def list_results(limit: int = Query(20, ge=1, le=100)):
    """
    List recent analysis results.
    
    Query Parameters:
    - limit (int): Maximum results to return (default: 20, max: 100)
    
    Returns:
    - count: Number of results
    - results: List of recent analysis results
    """
    try:
        is_ready, error_msg = validate_coordinator()
        if not is_ready:
            raise HTTPException(status_code=503, detail=error_msg)
        
        logger.info(f"Listing results (limit: {limit})")
        
        results = coordinator.metadata_store.get_all_results(limit)
        
        return {
            "count": len(results),
            "results": results
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing results: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while listing results")


# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    # Get config from environment
    port = int(os.getenv("FASTAPI_PORT", 8000))
    host = os.getenv("FASTAPI_HOST", "0.0.0.0")
    reload = os.getenv("FASTAPI_RELOAD", "False").lower() == "true"
    
    logger.info(f"Starting Business Intelligence API on {host}:{port}")
    logger.info(f"Reload mode: {reload}")
    
    uvicorn.run(
        "app:app",
        host=host,
        port=port,
        reload=reload
    )
