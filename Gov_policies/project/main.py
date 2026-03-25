import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException

from config import (
    FINAL_OUTPUT_PATH,
    GEMINI_API_KEY,
    INPUT_HISTORY_PATH,
    RAW_OUTPUT_PATH,
    SCHEDULER_INTERVAL_HOURS,
    SERPER_API_KEY,
    TRUSTED_SITE_FILTERS,
    ensure_directories,
    validate_env,
)
from models.schemas import AnalyzeRequest, AnalyzeResponse
from services.gemini_service import GeminiService
from services.markdown_service import MarkdownService
from services.scheduler_service import SchedulerService
from services.serper_service import SerperService
from utils.query_builder import build_query_bundle


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("govscheme-ai-advisor")


ensure_directories()


gemini_service = GeminiService(GEMINI_API_KEY) if GEMINI_API_KEY else None
serper_service = SerperService(SERPER_API_KEY) if SERPER_API_KEY else None
markdown_service = MarkdownService()
scheduler_service: Optional[SchedulerService] = None


TRUSTED_DOMAINS = [
    site_filter.replace("site:", "").strip() for site_filter in TRUSTED_SITE_FILTERS
]


def _is_trusted_result(link: str) -> bool:
    host = (urlparse(link).netloc or "").lower().replace("www.", "")
    if not host:
        return False
    for domain in TRUSTED_DOMAINS:
        if host == domain or host.endswith("." + domain):
            return True
    return False


def _filter_indian_government_results(results: List[Dict[str, str]]) -> List[Dict[str, str]]:
    filtered = []
    for row in results:
        link = row.get("link", "")
        if _is_trusted_result(link):
            filtered.append(row)
    return filtered


async def run_pipeline(description: str) -> Dict[str, Any]:
    if not gemini_service or not serper_service:
        missing = validate_env()
        raise HTTPException(status_code=500, detail=f"Missing environment keys: {', '.join(missing)}")

    business_profile = await gemini_service.extract_business_profile(description)

    queries, best = build_query_bundle(business_profile)
    merged_queries = [best] + [query for query in queries if query != best]

    serper_results = await serper_service.search_multi(merged_queries)
    serper_results = _filter_indian_government_results(serper_results)

    markdown_service.write_raw_results(
        path=RAW_OUTPUT_PATH,
        business_profile=business_profile,
        queries=merged_queries,
        serper_results=serper_results,
    )

    filtered_markdown = await gemini_service.filter_schemes_markdown(business_profile, serper_results)
    final_report = await gemini_service.eligibility_report_markdown(business_profile, filtered_markdown)

    markdown_service.write_final_report(path=FINAL_OUTPUT_PATH, report_markdown=final_report)

    if scheduler_service:
        scheduler_service.save_input(description)

    return {
        "business_profile": business_profile,
        "report": final_report,
    }


@asynccontextmanager
async def lifespan(_: FastAPI):
    global scheduler_service

    missing = validate_env()
    if missing:
        logger.warning("Missing environment keys on startup: %s", ", ".join(missing))

    scheduler_service = SchedulerService(
        input_history_path=INPUT_HISTORY_PATH,
        interval_hours=SCHEDULER_INTERVAL_HOURS,
        analyze_callback=run_pipeline,
    )
    scheduler_service.start()
    try:
        yield
    finally:
        scheduler_service.shutdown()


app = FastAPI(title="GovScheme AI Advisor", version="1.0.0", lifespan=lifespan)


@app.get("/health")
async def health() -> Dict[str, str]:
    missing = validate_env()
    if missing:
        return {"status": "degraded", "missing": ", ".join(missing)}
    return {"status": "ok"}


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
    try:
        result = await run_pipeline(request.description)
        return AnalyzeResponse(**result)
    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Analyze pipeline failed")
        raise HTTPException(status_code=500, detail=f"Pipeline failed: {error}") from error
