# Quick Start Guide

Complete setup and first run of Business Intelligence & Opportunity Analyzer.

## Prerequisites

- Python 3.9+
- API Keys:
  - Serper API (Google News search): https://serper.dev
  - OpenAI API (GPT reasoning): https://platform.openai.com

## Step 1: Setup

### 1a. Create Virtual Environment

```bash
cd /Users/varsha/Documents/Vyaapar

# Create virtual environment
python3 -m venv venv

# Activate it
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 1b. Install Dependencies

```bash
pip install -r requirements.txt
```

### 1c. Configure API Keys

```bash
# Copy template
cp .env.example .env

# Edit .env and add your API keys
# SERPER_API_KEY=your_serper_key_here
# OPENAI_API_KEY=your_openai_key_here
nano .env
```

## Step 2: Verify Installation

### Test Parser Module
```bash
python -c "
from parser import parse_business_description

desc = 'I run a textile manufacturing business in India. Raw materials: cotton and dyes.'
profile = parse_business_description(desc)
print(f'Business: {profile.business_type}')
print(f'Materials: {profile.materials}')
print(f'Location: {profile.location}')
"
```

### Test Query Generator
```bash
python -c "
from parser import parse_business_description
from query_generator import QueryGenerator

desc = 'I run a textile business in India with cotton as raw material.'
profile = parse_business_description(desc)
gen = QueryGenerator()
queries = gen.generate_all_queries(profile)
print(f'News queries: {len(queries[\"news\"])}')
print(f'Scheme queries: {len(queries[\"schemes\"])}')
"
```

## Step 3: Run the API Server

```bash
# Start Flask server
python app.py

# Output should show:
# * Running on http://0.0.0.0:5000
```

Leave this running in one terminal.

## Step 4: Make Your First Request

### In another terminal:

```bash
curl -X POST http://localhost:5000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "business_description": "I run a textile manufacturing business in India. My raw materials are cotton and dyes. I want to reduce costs and avoid supply disruptions."
  }'
```

**Expected Response:**
```json
{
  "result_id": "uuid-string-here",
  "status": "completed",
  "created_at": "2026-03-25T10:30:00",
  "message": "Analysis completed successfully",
  "data": {
    "business_profile": {...},
    "news_insights": [...],
    "scheme_opportunities": [...],
    "summary": {...}
  }
}
```

### Check Results
```bash
curl http://localhost:5000/results/{result_id}
```

### Check Status
```bash
curl http://localhost:5000/status/{result_id}
```

### List Recent Results
```bash
curl http://localhost:5000/results?limit=5
```

## Step 5: Run Tests

```bash
# Run unit tests
python -m unittest tests.py -v

# Run specific test
python -m unittest tests.TestParser.test_valid_business_description -v
```

## Step 6: Setup Background Scheduler (Optional)

To enable periodic updates for monitored businesses:

```bash
# First, configure jobs in config.yaml (review section "scheduler")
# Then run the scheduler in another terminal:

python scheduler.py

# Or run a specific job directly:
python -c "
from scheduler import AnalysisScheduler

scheduler = AnalysisScheduler()
scheduler.add_monitored_business('textile_biz', 'I run a textile business in India...')
scheduler.start()

import time
while True:
    time.sleep(1)
"
```

## Troubleshooting

### "API key not configured" error

Check that `.env` file exists and has:
```
SERPER_API_KEY=your_actual_key
OPENAI_API_KEY=your_actual_key
```

Then restart the server.

### "No such module" error

Reinstall dependencies:
```bash
pip install -r requirements.txt --upgrade
```

### "Connection error" from Serper API

- Verify API key is correct at https://serper.dev
- Check network connectivity
- Verify request count hasn't exceeded plan limit

### "Invalid request format" error

Check that POST /analyze request has:
- `Content-Type: application/json` header
- `business_description` field in JSON body
- Description is 20-5000 characters

## File Structure After Setup

```
Vyaapar/
├── venv/                          # Virtual environment
├── .env                           # API keys (keep secret!)
├── config.yaml                    # Configuration
├── requirements.txt               # Dependencies
├── README.md                      # Full documentation
├── QUICKSTART.md                  # This file
├── API.md                         # API endpoint docs
│
├── app.py                         # Flask REST API
├── coordinator.py                 # Main orchestration
├── scheduler.py                   # Background jobs
├── tests.py                       # Unit tests
│
├── parser.py                      # Parse descriptions
├── query_generator.py             # Generate queries
├── serper_client.py               # Serper API wrapper
├── news_analyzer.py               # News analysis
├── scheme_analyzer.py             # Scheme analysis
│
├── markdown_store.py              # News storage
├── json_store.py                  # Scheme storage
│
├── logs/
│   └── analyzer.log               # Application logs
│
├── news_log.md                    # News articles (generated)
├── scheme_log.json                # Schemes (generated)
├── results_metadata.json          # Result info (generated)
├── jobs_history.json              # Background job history (generated)
└── monitored_businesses.json      # Businesses to monitor (generated)
```

## Next Steps

1. **Review Configuration:** Edit `config.yaml` to:
   - Add more trusted news sources if needed
   - Adjust scheduler timing
   - Change LLM model if preferred

2. **Monitor Results:** Check `news_log.md` for stored news articles

3. **Setup Monitoring:** Add businesses to `monitored_businesses.json`:
   ```json
   {
     "textile_001": "I run a textile manufacturing business in India...",
     "food_001": "I run a food processing business..."
   }
   ```

4. **Integrate with Dashboards:** Use `/results` API to build custom dashboards

5. **Production Deployment:**
   - Use a production WSGI server (Gunicorn, uWSGI)
   - Set `FLASK_DEBUG=False`
   - Configure logging to persistent storage
   - Setup database for scalability

## Getting Help

- Check module docstrings: `python -c "import parser; help(parser)"`
- Review example usage in each module's `if __name__ == "__main__":` section
- Check logs: `tail -f logs/analyzer.log`
- See full API docs in `API.md`
