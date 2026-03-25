"""
Scheduler Module: Background job scheduler using APScheduler.

Manages periodic tasks:
- Daily news updates for monitored businesses
- Weekly government scheme searches
- Result cleanup and maintenance

Configuration is read from config.yaml
"""

import logging
import os
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
import yaml

from coordinator import Coordinator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AnalysisScheduler:
    """Background scheduler for periodic analysis tasks."""
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        Initialize scheduler.
        
        Args:
            config_path: Path to configuration YAML file
        """
        self.config_path = config_path
        self.config = self._load_config()
        self.scheduler = BackgroundScheduler()
        self.coordinator = None
        self.job_history_file = "job_history.json"
        
        # Monitored businesses file (stores list of businesses to re-analyze)
        self.monitored_businesses_file = "monitored_businesses.json"
        
        self._ensure_job_history_file()
        self._ensure_monitored_businesses_file()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file."""
        try:
            with open(self.config_path, "r") as f:
                config = yaml.safe_load(f)
            logger.info(f"Loaded configuration from {self.config_path}")
            return config or {}
        except FileNotFoundError:
            logger.warning(f"Config file not found: {self.config_path}, using defaults")
            return {}
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            return {}
    
    def _ensure_job_history_file(self):
        """Create job history file if it doesn't exist."""
        if not os.path.exists(self.job_history_file):
            with open(self.job_history_file, "w") as f:
                json.dump([], f)
    
    def _ensure_monitored_businesses_file(self):
        """Create monitored businesses file if it doesn't exist."""
        if not os.path.exists(self.monitored_businesses_file):
            with open(self.monitored_businesses_file, "w") as f:
                json.dump([], f)
    
    def start(self):
        """Start the background scheduler."""
        try:
            # Initialize coordinator
            try:
                self.coordinator = Coordinator()
            except ValueError as e:
                logger.error(f"Failed to initialize coordinator: {e}")
                logger.error("API keys may not be configured. Scheduler will not start.")
                return False
            
            # Check if scheduler is enabled
            scheduler_config = self.config.get("scheduler", {})
            if not scheduler_config.get("enabled", True):
                logger.info("Scheduler is disabled in configuration")
                return False
            
            # Add jobs from config
            jobs = scheduler_config.get("jobs", [])
            
            for job_config in jobs:
                self._add_job_from_config(job_config)
            
            # Start scheduler
            self.scheduler.start()
            logger.info("Scheduler started successfully")
            
            return True
        
        except Exception as e:
            logger.error(f"Error starting scheduler: {e}")
            return False
    
    def stop(self):
        """Stop the background scheduler."""
        try:
            if self.scheduler.running:
                self.scheduler.shutdown()
                logger.info("Scheduler stopped")
        except Exception as e:
            logger.error(f"Error stopping scheduler: {e}")
    
    def _add_job_from_config(self, job_config: Dict[str, Any]):
        """Add a scheduled job from config."""
        job_name = job_config.get("name", "unknown_job")
        trigger_type = job_config.get("trigger", "cron")
        
        try:
            if trigger_type == "cron":
                # Extract cron parameters
                cron_kwargs = {
                    "hour": job_config.get("hour"),
                    "minute": job_config.get("minute", 0),
                    "day_of_week": job_config.get("day_of_week"),
                    "timezone": job_config.get("timezone", "UTC"),
                }
                # Remove None values
                cron_kwargs = {k: v for k, v in cron_kwargs.items() if v is not None}
                
                trigger = CronTrigger(**cron_kwargs)
                
                # Map job name to function
                if job_name == "daily_news_update":
                    job_func = self.daily_news_update
                elif job_name == "weekly_scheme_search":
                    job_func = self.weekly_scheme_search
                elif job_name == "cleanup_old_results":
                    job_func = self.cleanup_old_results
                else:
                    logger.warning(f"Unknown job: {job_name}")
                    return
                
                self.scheduler.add_job(
                    job_func,
                    trigger=trigger,
                    name=job_name,
                    misfire_grace_time=60
                )
                
                logger.info(f"Added job '{job_name}' with trigger: {trigger}")
            
            else:
                logger.warning(f"Unsupported trigger type: {trigger_type}")
        
        except Exception as e:
            logger.error(f"Error adding job '{job_name}': {e}")
    
    # ====================================================================
    # Scheduled Job Functions
    # ====================================================================
    
    def daily_news_update(self):
        """
        Daily job: Re-analyze monitored businesses for new developments.
        
        This job:
        1. Reads list of monitored businesses from file
        2. Re-runs analysis for each
        3. Stores new insights
        4. Logs job execution
        """
        logger.info("Starting daily news update job...")
        
        try:
            if not self.coordinator:
                logger.error("Coordinator not initialized")
                return
            
            # Read monitored businesses
            monitored = self._read_monitored_businesses()
            
            if not monitored:
                logger.info("No monitored businesses configured")
                return
            
            job_history = {
                "job_name": "daily_news_update",
                "timestamp": datetime.now().isoformat(),
                "status": "started",
                "businesses_processed": 0,
                "errors": []
            }
            
            for business_id, business_desc in monitored.items():
                try:
                    logger.info(f"Analyzing monitored business: {business_id}")
                    result = self.coordinator.analyze_business(business_desc)
                    job_history["businesses_processed"] += 1
                    logger.info(f"Successfully analyzed: {business_id}")
                
                except Exception as e:
                    logger.error(f"Error analyzing business {business_id}: {e}")
                    job_history["errors"].append({
                        "business_id": business_id,
                        "error": str(e)
                    })
            
            job_history["status"] = "completed"
            self._save_job_history(job_history)
            
            logger.info(f"Daily news update completed. Processed: {job_history['businesses_processed']}")
        
        except Exception as e:
            logger.error(f"Daily news update job failed: {e}")
            self._save_job_history({
                "job_name": "daily_news_update",
                "timestamp": datetime.now().isoformat(),
                "status": "failed",
                "error": str(e)
            })
    
    def weekly_scheme_search(self):
        """
        Weekly job: Search for new government schemes.
        
        This job:
        1. Reads monitored businesses
        2. Focuses on scheme-specific queries
        3. Updates scheme opportunities
        4. Logs execution
        """
        logger.info("Starting weekly scheme search job...")
        
        try:
            if not self.coordinator:
                logger.error("Coordinator not initialized")
                return
            
            monitored = self._read_monitored_businesses()
            
            if not monitored:
                logger.info("No monitored businesses configured")
                return
            
            job_history = {
                "job_name": "weekly_scheme_search",
                "timestamp": datetime.now().isoformat(),
                "status": "started",
                "businesses_processed": 0,
                "schemes_found": 0
            }
            
            for business_id, business_desc in monitored.items():
                try:
                    logger.info(f"Searching schemes for: {business_id}")
                    result = self.coordinator.analyze_business(business_desc)
                    schemes_count = result.get("summary", {}).get("total_schemes", 0)
                    job_history["businesses_processed"] += 1
                    job_history["schemes_found"] += schemes_count
                    logger.info(f"Found {schemes_count} schemes for {business_id}")
                
                except Exception as e:
                    logger.error(f"Error searching schemes for {business_id}: {e}")
            
            job_history["status"] = "completed"
            self._save_job_history(job_history)
            
            logger.info(f"Weekly scheme search completed. Total schemes found: {job_history['schemes_found']}")
        
        except Exception as e:
            logger.error(f"Weekly scheme search job failed: {e}")
            self._save_job_history({
                "job_name": "weekly_scheme_search",
                "timestamp": datetime.now().isoformat(),
                "status": "failed",
                "error": str(e)
            })
    
    def cleanup_old_results(self):
        """
        Cleanup job: Remove old analysis results.
        
        Removes results older than configured retention period.
        """
        logger.info("Starting cleanup job...")
        
        try:
            output_config = self.config.get("output", {})
            retention_days = output_config.get("retention_days", 90)
            
            cutoff_date = datetime.now() - timedelta(days=retention_days)
            
            logger.info(f"Removing results older than {retention_days} days ({cutoff_date.date()})")
            
            # This is a placeholder - implement actual cleanup based on your storage
            logger.info("Cleanup completed (no-op in current implementation)")
        
        except Exception as e:
            logger.error(f"Cleanup job failed: {e}")
    
    # ====================================================================
    # Helper Methods
    # ====================================================================
    
    def _read_monitored_businesses(self) -> Dict[str, str]:
        """
        Read monitored businesses from file.
        
        Returns:
            Dict mapping business_id to business_description
        """
        try:
            with open(self.monitored_businesses_file, "r") as f:
                data = json.load(f)
            
            # Convert list to dict if needed (for backward compatibility)
            if isinstance(data, list):
                return {str(i): desc for i, desc in enumerate(data)}
            
            return data or {}
        
        except Exception as e:
            logger.error(f"Error reading monitored businesses: {e}")
            return {}
    
    def _save_job_history(self, job_entry: Dict[str, Any]):
        """Save job execution to history file."""
        try:
            with open(self.job_history_file, "r") as f:
                history = json.load(f)
            
            history.append(job_entry)
            
            # Keep only last 100 entries
            history = history[-100:]
            
            with open(self.job_history_file, "w") as f:
                json.dump(history, f, indent=2)
        
        except Exception as e:
            logger.error(f"Error saving job history: {e}")
    
    def add_monitored_business(self, business_id: str, business_description: str) -> bool:
        """
        Add a business to the monitored list.
        
        Args:
            business_id: Unique identifier for the business
            business_description: Business description text
            
        Returns:
            True if successful
        """
        try:
            monitored = self._read_monitored_businesses()
            monitored[business_id] = business_description
            
            with open(self.monitored_businesses_file, "w") as f:
                json.dump(monitored, f, indent=2)
            
            logger.info(f"Added monitored business: {business_id}")
            return True
        
        except Exception as e:
            logger.error(f"Error adding monitored business: {e}")
            return False
    
    def remove_monitored_business(self, business_id: str) -> bool:
        """Remove a business from monitored list."""
        try:
            monitored = self._read_monitored_businesses()
            
            if business_id in monitored:
                del monitored[business_id]
                
                with open(self.monitored_businesses_file, "w") as f:
                    json.dump(monitored, f, indent=2)
                
                logger.info(f"Removed monitored business: {business_id}")
                return True
            
            return False
        
        except Exception as e:
            logger.error(f"Error removing monitored business: {e}")
            return False
    
    def get_job_status(self) -> Dict[str, Any]:
        """Get current scheduler and job status."""
        try:
            jobs = self.scheduler.get_jobs()
            
            return {
                "scheduler_running": self.scheduler.running,
                "active_jobs": len(jobs),
                "jobs": [
                    {
                        "name": job.name,
                        "trigger": str(job.trigger),
                        "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None
                    }
                    for job in jobs
                ]
            }
        
        except Exception as e:
            logger.error(f"Error getting job status: {e}")
            return {"error": str(e)}


# ============================================================================
# CLI Convenience Functions
# ============================================================================

def run_scheduler(config_path: str = "config.yaml"):
    """
    Run scheduler in the foreground (blocking).
    
    Useful for deployment where scheduler runs as a separate process.
    """
    logger.info("Starting Business Intelligence Scheduler")
    
    scheduler = AnalysisScheduler(config_path)
    
    if not scheduler.start():
        logger.error("Failed to start scheduler")
        return
    
    try:
        logger.info("Scheduler running (press Ctrl+C to stop)")
        # Keep running
        import time
        while True:
            time.sleep(1)
    
    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
        scheduler.stop()


# Example usage
if __name__ == "__main__":
    import sys
    
    # Example: Add monitored businesses
    scheduler = AnalysisScheduler()
    
    # Add some example businesses
    scheduler.add_monitored_business(
        "textile_001",
        "I run a textile manufacturing business in India. Raw materials: cotton, dyes. Goals: reduce costs, avoid supply disruptions."
    )
    
    # Start scheduler
    logger.info("Scheduler initialized. Starting...")
    if scheduler.start():
        print("Scheduler is running. Monitored businesses:")
        monitored = scheduler._read_monitored_businesses()
        for bid, desc in monitored.items():
            print(f"  - {bid}: {desc[:50]}...")
        
        # Run until interrupted
        try:
            import time
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down...")
            scheduler.stop()
    else:
        print("Failed to start scheduler")
