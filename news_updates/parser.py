"""
Parser Module: Extract structured information from raw business descriptions.

Converts unstructured business description text into a structured JSON format.
Example:
    Input: "I run a textile manufacturing business in India. Raw materials: cotton 
            and dyes. I want to reduce costs and avoid supply disruptions."
    
    Output: {
        "business_type": "textile manufacturing",
        "materials": ["cotton", "dyes"],
        "location": "India",
        "goals": ["reduce costs", "avoid supply disruptions"],
        "raw_input": "..."
    }
"""

import re
import json
from typing import Dict, List, Any
from pydantic import BaseModel, Field


class BusinessProfile(BaseModel):
    """Structured business profile extracted from raw text."""
    business_type: str = Field(..., description="Type of business (e.g., 'textile manufacturing')")
    materials: List[str] = Field(default_factory=list, description="Raw materials used")
    location: str = Field(..., description="Geographic location of business")
    goals: List[str] = Field(default_factory=list, description="Business objectives")
    raw_input: str = Field(..., description="Original business description")


def parse_business_description(description: str) -> BusinessProfile:
    """
    Parse a business description into structured data.
    
    Uses keyword matching and simple heuristics to extract:
    - Business type (from context)
    - Materials (keywords like 'raw materials', 'uses', 'processes')
    - Location (country/city mentions)
    - Goals (keywords like 'want', 'goal', 'reduce', 'avoid', 'increase')
    
    Args:
        description: Raw business description text
        
    Returns:
        BusinessProfile: Structured business data
        
    Raises:
        ValueError: If critical fields (business_type, location) cannot be extracted
    """
    if not description or not description.strip():
        raise ValueError("Business description cannot be empty")
    
    desc_lower = description.lower()
    
    # Extract business type (look for 'run a X business' or 'I am in X')
    business_type = _extract_business_type(desc_lower, description)
    if not business_type:
        raise ValueError("Could not identify business type from description")
    
    # Extract location
    location = _extract_location(desc_lower)
    if not location:
        raise ValueError("Could not identify business location from description")
    
    # Extract materials (merge heuristic + rule-based extraction)
    materials = _extract_materials(desc_lower)
    materials.extend(extract_materials(description))
    materials = sorted(list(set(m.strip().lower() for m in materials if m and m.strip())))
    
    # Extract goals
    goals = _extract_goals(desc_lower, description)
    
    return BusinessProfile(
        business_type=business_type,
        materials=materials,
        location=location,
        goals=goals,
        raw_input=description
    )


def _extract_business_type(desc_lower: str, original: str) -> str:
    """
    Extract business type from description.
    
    Looks for patterns like:
    - "run a X business"
    - "I am in X industry"
    - "manufacturing of X"
    - "service provider in X"
    """
    # Pattern: "run a/an [adjective] X business/company"
    match = re.search(r'run\s+a(?:n)?\s+(?:(\w+\s+)*)(\w+)\s+(?:business|company|operation)', desc_lower)
    if match:
        adjective = match.group(1) if match.group(1) else ""
        business_word = match.group(2)
        return f"{adjective}{business_word}".strip()
    
    # Pattern: "I am in X industry"
    match = re.search(r'(?:i am|we are|our)\s+in\s+(?:the\s+)?(\w+(?:\s+\w+)?)\s+(?:industry|business|sector)', desc_lower)
    if match:
        return match.group(1)
    
    # Pattern: "manufacturing/trading of X"
    match = re.search(r'(manufacturing|trading|buying|selling|production)\s+of\s+(\w+(?:\s+\w+)*)', desc_lower)
    if match:
        return f"{match.group(1)} of {match.group(2)}"
    
    # Fallback: look for "textile", "food", "tech", "retail", etc.
    common_businesses = ['textile', 'food', 'agriculture', 'manufacturing', 'retail', 'service', 
                         'export', 'import', 'trading', 'software', 'construction', 'logistics']
    for business in common_businesses:
        if business in desc_lower:
            return business
    
    return ""


def _extract_location(desc_lower: str) -> str:
    """
    Extract geographic location from description.
    
    Looks for country/city names in known lists.
    """
    # Common Indian states and cities
    locations = {
        # Countries
        'india': 'India',
        'usa': 'USA',
        'uk': 'UK',
        'china': 'China',
        'thailand': 'Thailand',
        'vietnam': 'Vietnam',
        
        # Indian States
        'maharashtra': 'Maharashtra',
        'tamil nadu': 'Tamil Nadu',
        'karnataka': 'Karnataka',
        'telangana': 'Telangana',
        'delhi': 'Delhi',
        'gupta': 'Gujarat',
        'punjab': 'Punjab',
        'uttar pradesh': 'Uttar Pradesh',
        'west bengal': 'West Bengal',
        
        # Indian Cities
        'mumbai': 'Mumbai',
        'bangalore': 'Bangalore',
        'delhi': 'Delhi',
        'bangalore': 'Bangalore',
        'hyderabad': 'Hyderabad',
        'pune': 'Pune',
        'gurgaon': 'Gurgaon',
        'kolkata': 'Kolkata',
        'chennai': 'Chennai',
    }
    
    # Look for multi-word locations first (e.g., "Tamil Nadu", "Uttar Pradesh")
    for loc_key, loc_value in sorted(locations.items(), key=lambda x: len(x[0]), reverse=True):
        if loc_key in desc_lower:
            return loc_value
    
    return ""


def _extract_materials(desc_lower: str) -> List[str]:
    """
    Extract raw materials from description.
    
    Looks for:
    - "raw materials: X, Y, Z"
    - "materials: X and Y"
    - "uses X and Y"
    - Explicit material mentions (cotton, chemicals, iron, etc.)
    """
    materials = []
    
    # Pattern: "raw materials: X, Y, Z" or "materials: X, Y, Z"
    match = re.search(r'(?:raw\s+)?materials?:\s*([^.]+?)(?:\.|$)', desc_lower)
    if match:
        material_str = match.group(1)
        # Split by comma or 'and'
        parts = re.split(r',\s+|and\s+', material_str)
        materials.extend([m.strip() for m in parts if m.strip()])
    
    # Pattern: "uses X and Y" or "use X, Y"
    match = re.search(r'uses?\s+([^.]+?)(?:\.|$)', desc_lower)
    if match:
        use_str = match.group(1)
        parts = re.split(r',\s+|and\s+', use_str)
        for part in parts:
            part = part.strip()
            if part and not any(skip in part for skip in ['business', 'company', 'industry', 'process']):
                materials.append(part)
    
    # Common material keywords
    material_keywords = ['cotton', 'silk', 'chemical', 'plastic', 'metal', 'iron', 'steel', 
                        'aluminum', 'copper', 'dye', 'paint', 'rubber', 'leather', 'wood',
                        'stone', 'cement', 'glass', 'paper', 'polyester', 'nylon']
    
    for keyword in material_keywords:
        if keyword in desc_lower and keyword not in materials:
            materials.append(keyword)
    
    return list(set(m.lower() for m in materials if m))  # Deduplicate


def extract_materials(text: str) -> List[str]:
    """
    Rule-based material extraction from free text.

    Detects core operational inputs for SME businesses and returns a unique list.
    """
    if not text:
        return []

    lowered = text.lower()
    keyword_patterns = {
        "vegetables": [r"\bvegetables?\b", r"\bveggies\b"],
        "dairy": [r"\bdairy\b"],
        "milk": [r"\bmilk\b"],
        "oil": [r"\boil\b"],
        "cooking oil": [r"\bcooking\s+oil\b", r"\bedible\s+oil\b"],
        "lpg": [r"\blpg\b"],
        "gas": [r"\bgas\b"],
        "electricity": [r"\belectricity\b", r"\bpower\b"],
        "rice": [r"\brice\b"],
        "flour": [r"\bflour\b", r"\bmaida\b", r"\batta\b"],
    }

    detected: List[str] = []
    for material, patterns in keyword_patterns.items():
        if any(re.search(pattern, lowered) for pattern in patterns):
            detected.append(material)

    return sorted(list(set(detected)))


def _extract_goals(desc_lower: str, original: str) -> List[str]:
    """
    Extract business goals from description.
    
    Looks for goal keywords like:
    - "want to", "goal is", "reduce", "increase", "improve", "avoid", "expand"
    """
    goals = []
    
    # Pattern: "want to X", "goal is to X", "aim to X"
    goal_verbs = r'(?:want|goal|aim|objective|target|try)[\s\w]*(?:to|is)\s+([^.]+?)(?:\.|$)'
    matches = re.finditer(goal_verbs, desc_lower)
    for match in matches:
        goal_text = match.group(1).strip()
        # Clean up
        goal_text = re.sub(r'\s+', ' ', goal_text)
        if goal_text and len(goal_text) > 3:
            goals.append(goal_text)
    
    # Pattern: "reduce X", "increase Y", "improve Z", "avoid W"
    action_words = ['reduce', 'increase', 'expand', 'improve', 'optimize', 'avoid', 'eliminate', 'grow']
    for action in action_words:
        match = re.search(rf'{action}\s+([^.]+?)(?:\.|,|and)', desc_lower)
        if match:
            goal_text = match.group(1).strip()
            # Limit to reasonable length
            if len(goal_text) < 50:
                goals.append(f"{action} {goal_text}")
    
    # Deduplicate and clean
    unique_goals = []
    for goal in goals:
        # Remove duplicates
        goal_clean = ' '.join(goal.split())
        if goal_clean not in unique_goals:
            unique_goals.append(goal_clean)
    
    return unique_goals[:5]  # Limit to 5 goals


def parse_to_json(description: str) -> str:
    """
    Parse business description and return as JSON string.
    
    Args:
        description: Raw business description
        
    Returns:
        JSON string of BusinessProfile
    """
    profile = parse_business_description(description)
    return profile.model_dump_json(indent=2)


# Example usage
if __name__ == "__main__":
    test_description = """
    I run a textile manufacturing business in India. My raw materials are cotton and dyes. 
    I want to reduce costs and avoid supply disruptions. Our location is in Maharashtra, 
    and we aim to expand to new markets.
    """
    
    profile = parse_business_description(test_description)
    print("Parsed Business Profile:")
    print(json.dumps(profile.model_dump(), indent=2))
