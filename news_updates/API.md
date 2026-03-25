# REST API Documentation

Complete API reference for Business Intelligence & Opportunity Analyzer.

## Base URL

```
http://localhost:5000
```

## Authentication

No authentication required for MVP. Add authentication layer in production.

## Response Format

All responses are JSON with consistent structure:

```json
{
  "status": "completed",
  "result_id": "uuid-string",
  "data": {},
  "error": null
}
```

## Endpoints

### 1. Root Endpoint

**GET** `/`

Service info and available endpoints.

**Response:**
```json
{
  "service": "Business Intelligence & Opportunity Analyzer",
  "version": "1.0.0",
  "status": "running",
  "endpoints": {
    "POST /analyze": "Submit business description for analysis",
    "GET /results/<id>": "Retrieve analysis results",
    "GET /status/<id>": "Check analysis status",
    "GET /results": "List recent results"
  }
}
```

---

### 2. Health Check

**GET** `/health`

Check API health and coordinator readiness.

**Response (Healthy):**
```json
{
  "status": "healthy",
  "coordinator": "ready"
}
```

**Response (Unhealthy):**
```json
{
  "status": "unhealthy",
  "error": "API keys not configured"
}
```

**Status:** 
- 200 if healthy
- 503 if unhealthy

---

### 3. Submit Analysis

**POST** `/analyze`

Submit a business description for analysis. Processing is synchronous.

**Request Body:**
```json
{
  "business_description": "I run a textile manufacturing business in India. Raw materials: cotton and dyes. I want to reduce costs and avoid supply disruptions."
}
```

**Parameters:**
- `business_description` (string, required): 20-5000 characters
  - Should include: business type, raw materials, location, goals

**Example:**
```bash
curl -X POST http://localhost:5000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "business_description": "I run a textile manufacturing business in Maharashtra, India. We use cotton, silk, and synthetic fibers. Our goal is to reduce production costs and improve supply chain resilience."
  }'
```

**Response (Success):**
```json
{
  "result_id": "a1b2c3d4-e5f6-4g7h-8i9j-0k1l2m3n4o5p",
  "status": "completed",
  "created_at": "2026-03-25T10:30:45.123456",
  "message": "Analysis completed successfully",
  "data": {
    "business_profile": {
      "business_type": "textile manufacturing",
      "materials": ["cotton", "silk"],
      "location": "Maharashtra",
      "goals": ["reduce costs", "improve supply chain resilience"]
    },
    "news_insights": [
      {
        "title": "Cotton prices surge 15% amid supply disruptions",
        "source": "Reuters",
        "link": "https://reuters.com/article",
        "what_happened": "Cotton prices increased significantly this week",
        "why_it_matters": "Direct impact on your raw material costs",
        "impact": "HIGH",
        "action": "Review current inventory and consider locking in prices"
      }
    ],
    "scheme_opportunities": [
      {
        "scheme_name": "MSME Credit Guarantee Scheme",
        "description": "Government-backed credit guarantee for MSMEs",
        "why_suits_business": "Provides working capital for small textile manufacturers",
        "eligibility": "YES",
        "what_to_do_next": "Contact SIDBI to apply. Required: business registration and financial statements",
        "link": "https://msme.gov.in/..."
      }
    ],
    "summary": {
      "total_news": 12,
      "total_schemes": 5,
      "high_priority_news": 3,
      "eligible_schemes": 2
    }
  }
}
```

**Response (Error):**
```json
{
  "error": "Invalid Input",
  "message": "Business description must be at least 20 characters"
}
```

**Status Codes:**
- 200: Success
- 400: Invalid input
- 503: Service unavailable (API keys not configured)
- 500: Server error

---

### 4. Get Results

**GET** `/results/<result_id>`

Retrieve complete analysis results for a result ID.

**Parameters:**
- `result_id` (path, required): UUID from `/analyze` response

**Example:**
```bash
curl http://localhost:5000/results/a1b2c3d4-e5f6-4g7h-8i9j-0k1l2m3n4o5p
```

**Response:**
```json
{
  "result_id": "a1b2c3d4-e5f6-4g7h-8i9j-0k1l2m3n4o5p",
  "status": "completed",
  "created_at": "2026-03-25T10:30:45.123456",
  "completed_at": "2026-03-25T10:35:10.654321",
  "business_profile": {
    "business_type": "textile manufacturing",
    "materials": ["cotton", "silk"],
    "location": "Maharashtra",
    "goals": ["reduce costs"]
  },
  "news_count": 12,
  "schemes_count": 5,
  "news_articles": [
    {
      "title": "...",
      "source": "Reuters",
      "link": "...",
      "snippet": "..."
    }
  ],
  "schemes": [
    {
      "id": "uuid",
      "title": "MSME Credit Guarantee Scheme",
      "link": "...",
      "eligibility": "YES",
      "next_steps": "..."
    }
  ]
}
```

**Status Codes:**
- 200: Success
- 404: Result not found
- 503: Service unavailable
- 500: Server error

---

### 5. Check Status

**GET** `/status/<result_id>`

Quick status check without fetching full results.

**Parameters:**
- `result_id` (path, required): UUID from `/analyze` response

**Example:**
```bash
curl http://localhost:5000/status/a1b2c3d4-e5f6-4g7h-8i9j-0k1l2m3n4o5p
```

**Response:**
```json
{
  "result_id": "a1b2c3d4-e5f6-4g7h-8i9j-0k1l2m3n4o5p",
  "status": "completed",
  "created_at": "2026-03-25T10:30:45.123456",
  "completed_at": "2026-03-25T10:35:10.654321",
  "news_count": 12,
  "schemes_count": 5
}
```

**Status Values:**
- "processing": Analysis in progress
- "completed": Analysis finished successfully
- "failed": Analysis encountered an error

**Status Codes:**
- 200: Success
- 404: Result not found
- 503: Service unavailable
- 500: Server error

---

### 6. List Recent Results

**GET** `/results`

List recent analysis results (useful for dashboards).

**Query Parameters:**
- `limit` (optional, default: 20, max: 100): Number of results to return

**Example:**
```bash
curl http://localhost:5000/results?limit=10
```

**Response:**
```json
{
  "count": 3,
  "results": [
    {
      "id": "uuid-1",
      "status": "completed",
      "created_at": "2026-03-25T10:30:45",
      "completed_at": "2026-03-25T10:35:10",
      "business_type": "textile manufacturing",
      "news_count": 12,
      "schemes_count": 5
    },
    {
      "id": "uuid-2",
      "status": "completed",
      "created_at": "2026-03-24T15:20:30",
      "completed_at": "2026-03-24T15:25:15",
      "business_type": "food processing",
      "news_count": 8,
      "schemes_count": 3
    }
  ]
}
```

**Status Codes:**
- 200: Success
- 503: Service unavailable
- 500: Server error

---

## Data Structures

### BusinessProfile

```json
{
  "business_type": "textile manufacturing",
  "materials": ["cotton", "dyes"],
  "location": "Maharashtra",
  "goals": ["reduce costs", "avoid supply disruptions"]
}
```

### NewsInsight

```json
{
  "title": "Cotton prices surge 15%",
  "source": "Reuters",
  "link": "https://reuters.com/...",
  "what_happened": "Brief description of the event",
  "why_it_matters": "Why this matters to the business",
  "impact": "HIGH | MEDIUM | LOW",
  "action": "Specific actionable step"
}
```

### SchemeOpportunity

```json
{
  "scheme_name": "MSME Credit Guarantee Scheme",
  "description": "What the scheme provides",
  "why_suits_business": "Why it's relevant",
  "eligibility": "YES | PARTIAL | NO",
  "what_to_do_next": "Steps to apply or learn more",
  "link": "https://..."
}
```

### ResultSummary

```json
{
  "total_news": 12,
  "total_schemes": 5,
  "high_priority_news": 3,
  "eligible_schemes": 2
}
```

---

## Error Responses

### 400 Bad Request
```json
{
  "error": "Invalid Input",
  "message": "Business description must be at least 20 characters",
  "status": 400
}
```

### 404 Not Found
```json
{
  "error": "Not Found",
  "message": "No analysis found with ID: invalid-id",
  "status": 404
}
```

### 503 Service Unavailable
```json
{
  "error": "Service Unavailable",
  "message": "API keys not configured. Check SERPER_API_KEY and OPENAI_API_KEY environment variables.",
  "status": 503
}
```

### 500 Internal Server Error
```json
{
  "error": "Internal Server Error",
  "message": "An unexpected error occurred",
  "status": 500
}
```

---

## Rate Limiting

Current implementation has no rate limiting. Add for production:

```python
from flask_limiter import Limiter

limiter = Limiter(
    app,
    key_func=lambda: request.remote_addr,
    default_limits=["200 per day", "50 per hour"]
)

@app.route('/analyze', methods=['POST'])
@limiter.limit("5 per minute")
def analyze():
    ...
```

---

## Pagination

For `/results` endpoint with many items, implement pagination:

```bash
# Get page 2 (20 results per page)
curl "http://localhost:5000/results?limit=20&offset=20"
```

---

## Webhooks (Future Feature)

Optional: Add webhooks to notify when analysis completes:

```bash
curl -X POST http://localhost:5000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "business_description": "...",
    "webhook_url": "https://myapp.com/webhooks/analysis-complete"
  }'
```

---

## Integration Examples

### cURL
```bash
# Analyze
curl -X POST http://localhost:5000/analyze \
  -H "Content-Type: application/json" \
  -d '{"business_description": "I run a textile business in India..."}'

# Get results
curl http://localhost:5000/results/{result_id}

# Check status
curl http://localhost:5000/status/{result_id}
```

### Python
```python
import requests

# Analyze
response = requests.post(
    'http://localhost:5000/analyze',
    json={
        'business_description': 'I run a textile business in India...'
    }
)

result_id = response.json()['result_id']

# Get results
results = requests.get(f'http://localhost:5000/results/{result_id}')
print(results.json())
```

### JavaScript / Node.js
```javascript
// Analyze
fetch('http://localhost:5000/analyze', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    business_description: 'I run a textile business in India...'
  })
})
.then(r => r.json())
.then(data => {
  console.log('Result ID:', data.result_id);
  
  // Get results
  return fetch(`http://localhost:5000/results/${data.result_id}`);
})
.then(r => r.json())
.then(data => console.log(data));
```

---

## Changelog

### v1.0.0 (2026-03-25)
- Initial release
- Core endpoints: analyze, results, status
- Business parsing, news intelligence, scheme discovery
- File-based storage
- Background scheduler support
