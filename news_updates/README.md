# Business Intelligence & Opportunity Analyzer

An AI-powered system that helps businesses make better decisions by:
1. **Monitoring news** that may negatively or positively impact their business
2. **Identifying government schemes** they can benefit from  
3. **Providing actionable insights** (risks + opportunities)

## Quick Start

### Prerequisites
- Python 3.9+
- Serper API key (from https://serper.dev)
- OpenAI API key (from https://platform.openai.com)

### Installation

1. **Clone/create project:**
   ```bash
   cd /Users/varsha/Documents/Vyaapar
   ```

2. **Create virtual environment:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env and add your API keys
   ```

### Running the System

#### As a REST API Server
```bash
python app.py
# Server runs on http://localhost:5000
```

#### Analyze a Single Business (CLI)
```bash
python -m coordinator --business "I run a textile manufacturing business in India..."
```

#### Run Scheduler (Background Jobs)
```bash
python scheduler.py
```

## API Endpoints

### POST /analyze
Submit a business description for analysis.

**Request:**
```json
{
  "business_description": "I run a textile manufacturing business in India. Raw materials: cotton and dyes. Goal: reduce costs and avoid supply disruptions."
}
```

**Response:**
```json
{
  "result_id": "uuid-here",
  "status": "processing",
  "created_at": "2026-03-25T10:30:00Z"
}
```

### GET /results/:id
Retrieve analysis results for a submitted business.

**Response:**
```json
{
  "result_id": "uuid-here",
  "status": "completed",
  "business_profile": {
    "business_type": "Textile Manufacturing",
    "materials": ["cotton", "dyes"],
    "location": "India",
    "goals": ["reduce costs", "avoid supply disruptions"]
  },
  "news_insights": [
    {
      "title": "Cotton prices surge...",
      "source": "reuters.com",
      "link": "https://...",
      "what_happened": "...",
      "why_it_matters": "...",
      "impact": "HIGH",
      "action": "..."
    }
  ],
  "scheme_opportunities": [
    {
      "scheme_name": "MSME Credit Guarantee Scheme",
      "description": "...",
      "why_suits_business": "...",
      "eligibility": "YES",
      "what_to_do_next": "..."
    }
  ]
}
```

### GET /status/:id
Check if analysis is complete.

**Response:**
```json
{
  "result_id": "uuid-here",
  "status": "completed",
  "progress": 100
}
```

## Configuration

Edit `config.yaml` to customize:
- **Serper settings:** Trusted sources, result counts, retry logic
- **News search:** Lookback period, impact levels
- **Schemes:** Focus areas, preferred sources
- **Scheduler:** Job timing (daily/weekly tasks)
- **LLM:** Model selection, temperature, token limits

## Project Structure

```
.
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment template
├── config.yaml                   # Configuration file
├── README.md                     # This file
├── app.py                        # Flask REST API
├── scheduler.py                  # Background job scheduler
├── coordinator.py                # Main orchestration logic
├── parser.py                     # Parse business descriptions
├── query_generator.py            # Generate Serper queries
├── serper_client.py              # Serper API wrapper
├── markdown_store.py             # Store news in Markdown
├── json_store.py                 # Store schemes in JSON
├── news_analyzer.py              # Analyze news impact
├── scheme_analyzer.py            # Analyze scheme eligibility
└── logs/
    └── analyzer.log              # Application logs
```

## Usage Examples

### Example 1: Textile Business
```bash
curl -X POST http://localhost:5000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "business_description": "I run a textile manufacturing business in India. Raw materials: cotton and dyes. Goal: reduce costs and avoid supply disruptions."
  }'
```

### Example 2: Check Results
```bash
curl http://localhost:5000/results/abc-123-def-456
```

## Key Features

✅ **News Intelligence**
- Fetches relevant news from trusted sources
- Analyzes impact on your specific business
- Generates actionable insights

✅ **Government Schemes**
- Searches for MSME schemes and subsidies
- Checks eligibility for your business
- Provides clear next steps

✅ **REST API**
- Simple, stateless endpoints
- Async-friendly result fetching
- Standard JSON responses

✅ **Background Scheduler**
- Periodic news updates
- Weekly scheme searches
- Configurable job timing

✅ **Flexible Storage**
- News stored in human-readable Markdown
- Schemes stored in structured JSON
- Easy to export and audit

## Troubleshooting

### API Key Issues
- Verify `.env` file exists and contains valid keys
- Check `SERPER_API_KEY` and `OPENAI_API_KEY` are correct
- Restart Flask server after updating `.env`

### No Results
- Check network connectivity
- Verify Serper API is responding at https://google.serper.dev
- Review logs in `analyzer.log`

### Scheduler Not Running
- Ensure `enabled: true` in `config.yaml`
- Check system timezone matches `config.yaml`
- Review job history in `job_history.json`

## Next Steps

1. Set up API keys (Serper + OpenAI)
2. Run `python app.py` to start the server
3. Submit a business description via `/analyze` endpoint
4. Retrieve results via `/results/{id}` endpoint
5. Configure scheduler in `config.yaml` for automated updates

## License

MIT

## Support

For issues or questions, refer to module docstrings or check `analyzer.log` for detailed errors.
