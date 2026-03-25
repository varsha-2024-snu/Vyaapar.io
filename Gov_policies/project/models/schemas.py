from typing import Any, Dict, List

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    description: str = Field(..., min_length=10, max_length=5000)


class BusinessProfile(BaseModel):
    industry: str = ""
    business_type: str = ""
    scale: str = ""
    location: str = "India"
    needs: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)


class SerperResult(BaseModel):
    title: str
    link: str
    snippet: str = ""


class AnalyzeResponse(BaseModel):
    business_profile: Dict[str, Any]
    report: str
