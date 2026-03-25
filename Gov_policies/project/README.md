# GovScheme AI Advisor

FastAPI backend that analyzes a free-text business description, discovers Indian government schemes using Serper, and generates eligibility guidance using Gemini.

## Features

- Free-text business analysis to structured profile
- Dynamic Serper query generation and multi-query merge
- Trusted-domain filtering for Indian government scheme sources
- Gemini-powered scheme filtering and eligibility guidance
- Markdown output storage
- 24-hour periodic refresh using APScheduler

## Project Structure

```text
project/
├── main.py
├── config.py
├── requirements.txt
├── .env.example
├── services/
│   ├── gemini_service.py
│   ├── serper_service.py
│   ├── markdown_service.py
│   ├── scheduler_service.py
├── models/
│   └── schemas.py
├── utils/
│   └── query_builder.py
├── outputs/
│   ├── raw_schemes.md
│   └── final_report.md
└── README.md
```

## Setup

1. Create and activate a Python 3.10+ environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Create `.env` from `.env.example`:

```bash
cp .env.example .env
```

4. Add keys:

```env
GEMINI_API_KEY=your_gemini_api_key
SERPER_API_KEY=your_serper_api_key
```

## Run Server

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## API Usage

### Endpoint

`POST /analyze`

### Input

```json
{
  "description": "We run a textile MSME in Tamil Nadu and need machinery modernization subsidy and working capital support."
}
```

### Response

```json
{
  "business_profile": {
    "industry": "textile",
    "business_type": "MSME",
    "scale": "small",
    "location": "India",
    "needs": ["machinery modernization", "working capital"],
    "keywords": ["textile", "subsidy", "loan"]
  },
  "report": "## Scheme: ..."
}
```

## Outputs

- `outputs/raw_schemes.md`: Raw merged Serper results and queries
- `outputs/final_report.md`: Final Gemini-generated eligibility report

## Scheduler

- Runs every 24 hours
- Re-runs analysis for stored descriptions
- Overwrites markdown outputs with fresh scheme data

## Notes

- Service handles Serper retry logic and API failures
- Business profile extraction uses strict JSON parsing with fallback
- Scheme results are deduplicated by link
