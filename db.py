
import os
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from supabase import Client, create_client


# Configure logging
logger = logging.getLogger(__name__)

# Load environment variables from the project .env file
load_dotenv(
    dotenv_path=Path(__file__).resolve().parent / ".env",
    override=True
)


def get_supabase_client() -> Optional[Client]:
    """Return a Supabase client if credentials are configured."""

    url = os.getenv("SUPABASE_URL")

    # Prefer the backend service role key.
    # Keep this key private and never expose it in frontend code.
    key = (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or os.getenv("SUPABASE_KEY")
    )

    if not url or not key:
        logger.error("Supabase URL or API key is missing.")
        return None

    try:
        return create_client(url, key)
    except Exception:
        logger.exception("Failed to initialize Supabase client.")
        return None


def save_competitor_report(
    competitors: List[str],
    focus_area: str,
    report_data: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Save a competitor analysis report into Supabase."""

    client = get_supabase_client()

    if client is None:
        logger.error("Cannot save report: Supabase client is unavailable.")
        return None

    analysis_report = report_data.get("analysis_report", "")

    payload = {
        "competitors": competitors,
        "focus_area": focus_area,
        "executive_summary": analysis_report[:1000],
        "findings": analysis_report,
        "raw_result": report_data,
    }

    try:
        response = (
            client.table("competitor_reports")
            .insert(payload)
            .execute()
        )

        rows = response.data or []

        if not rows:
            logger.error("Supabase insert returned no records.")
            return None

        logger.info(
            "Competitor report saved successfully. Report ID: %s",
            rows[0].get("id")
        )

        return rows[0]

    except Exception:
        logger.exception("Failed to save competitor report.")
        return None


def list_competitor_reports(
    limit: int = 20
) -> List[Dict[str, Any]]:
    """Fetch recent saved competitor reports from Supabase."""

    client = get_supabase_client()

    if client is None:
        logger.error("Cannot list reports: Supabase client is unavailable.")
        return []

    try:
        response = (
            client.table("competitor_reports")
            .select("*")
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )

        return response.data or []

    except Exception:
        logger.exception("Failed to retrieve competitor reports.")
        return []


def get_latest_report_for_competitor(
    competitor: str
) -> Optional[Dict[str, Any]]:
    """Fetch the most recent saved report matching a competitor name."""

    client = get_supabase_client()

    if client is None:
        logger.error(
            "Cannot retrieve previous report: Supabase client is unavailable."
        )
        return None

    try:
        response = (
            client.table("competitor_reports")
            .select(
                "id, competitors, focus_area, executive_summary, findings, created_at"
            )
            .order("created_at", desc=True)
            .limit(20)
            .execute()
        )

        rows = response.data or []
        target = competitor.strip().lower()

        for row in rows:
            competitors = row.get("competitors") or []

            if isinstance(competitors, list):
                competitors_text = " ".join(
                    str(name).strip().lower()
                    for name in competitors
                )
            else:
                competitors_text = str(competitors).strip().lower()

            if target == competitors_text or target in competitors_text:
                logger.info(
                    "Previous report found for %s. Report ID: %s",
                    competitor,
                    row.get("id")
                )
                return row

        logger.info("No previous report found for %s.", competitor)
        return None

    except Exception:
        logger.exception(
            "Failed to retrieve previous report for %s.",
            competitor
        )
        return None
