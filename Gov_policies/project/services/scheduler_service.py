import asyncio
import json
import logging
from pathlib import Path
from typing import Awaitable, Callable, Dict, List

from apscheduler.schedulers.asyncio import AsyncIOScheduler


logger = logging.getLogger(__name__)


class SchedulerService:
    def __init__(
        self,
        input_history_path: Path,
        interval_hours: int,
        analyze_callback: Callable[[str], Awaitable[Dict]],
    ):
        self.input_history_path = input_history_path
        self.interval_hours = max(1, interval_hours)
        self.analyze_callback = analyze_callback
        self.scheduler = AsyncIOScheduler()

    def start(self) -> None:
        self.scheduler.add_job(
            self._run_periodic_refresh,
            trigger="interval",
            hours=self.interval_hours,
            id="periodic_scheme_refresh",
            replace_existing=True,
        )
        self.scheduler.start()
        logger.info("Scheduler started with %s-hour interval", self.interval_hours)

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Scheduler stopped")

    def save_input(self, description: str) -> None:
        history = self._load_history()
        if description not in history:
            history.append(description)
            self.input_history_path.parent.mkdir(parents=True, exist_ok=True)
            self.input_history_path.write_text(json.dumps(history, indent=2), encoding="utf-8")

    async def _run_periodic_refresh(self) -> None:
        history = self._load_history()
        if not history:
            logger.info("Scheduler run skipped: no stored inputs")
            return

        logger.info("Scheduler run started for %s stored input(s)", len(history))
        for description in history:
            try:
                await self.analyze_callback(description)
                logger.info("Refreshed analysis for stored input")
            except Exception as error:
                logger.error("Scheduled refresh failed: %s", error)

    def _load_history(self) -> List[str]:
        if not self.input_history_path.exists():
            return []
        try:
            content = self.input_history_path.read_text(encoding="utf-8")
            parsed = json.loads(content)
            if isinstance(parsed, list):
                return [str(item) for item in parsed if str(item).strip()]
        except Exception as error:
            logger.error("Failed to read input history: %s", error)
        return []
