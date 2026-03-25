import asyncio
import logging
import time
from typing import Dict, List

import requests

from config import (
    SERPER_MAX_RETRIES,
    SERPER_RETRY_DELAY_SECONDS,
    SERPER_TIMEOUT,
    SERPER_TOP_RESULTS,
    SERPER_URL,
)


logger = logging.getLogger(__name__)


class SerperService:
    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("SERPER_API_KEY is required")
        self.api_key = api_key

    async def search_multi(self, queries: List[str]) -> List[Dict[str, str]]:
        tasks = [self.search(query) for query in queries]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        merged: List[Dict[str, str]] = []
        for item in results:
            if isinstance(item, Exception):
                logger.error("Serper query failed: %s", item)
                continue
            merged.extend(item)

        deduped = self._dedupe_results(merged)
        return deduped

    async def search(self, query: str) -> List[Dict[str, str]]:
        return await asyncio.to_thread(self._search_sync, query)

    def _search_sync(self, query: str) -> List[Dict[str, str]]:
        headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "q": query,
            "gl": "in",
            "hl": "en",
            "num": SERPER_TOP_RESULTS,
        }

        for attempt in range(1, SERPER_MAX_RETRIES + 1):
            try:
                response = requests.post(
                    SERPER_URL,
                    headers=headers,
                    json=payload,
                    timeout=SERPER_TIMEOUT,
                )
                response.raise_for_status()

                data = response.json()
                organic = data.get("organic", [])

                parsed = []
                for row in organic:
                    parsed.append(
                        {
                            "title": (row.get("title") or "").strip(),
                            "link": (row.get("link") or "").strip(),
                            "snippet": (row.get("snippet") or "").strip(),
                        }
                    )
                return [p for p in parsed if p["title"] and p["link"]]

            except requests.RequestException as error:
                logger.warning(
                    "Serper request failed (attempt %s/%s) for query '%s': %s",
                    attempt,
                    SERPER_MAX_RETRIES,
                    query,
                    error,
                )
                if attempt < SERPER_MAX_RETRIES:
                    time.sleep(SERPER_RETRY_DELAY_SECONDS * attempt)
                else:
                    raise

        return []

    @staticmethod
    def _dedupe_results(results: List[Dict[str, str]]) -> List[Dict[str, str]]:
        seen = set()
        deduped = []
        for row in results:
            key = row.get("link", "")
            if key and key not in seen:
                seen.add(key)
                deduped.append(row)
        return deduped
