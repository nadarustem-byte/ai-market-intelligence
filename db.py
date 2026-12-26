
import os
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from supabase import Client, create_client


logger = logging.getLogger(__name__)

load_dotenv(
    dotenv_path=Path(__file__).resolve().parent / ".env",
    override=True
)


def get_supabase_client() -> Optional[Client]:
    """Return a Supabase client if credentials are configured."""

    url = os.getenv("SUPABASE_URL")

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
    """Save a structured competitor report into Supabase."""

    client = get_supabase_client()

    if client is None:
        logger.error("Cannot save report: Supabase client is unavailable.")
        return None

    executive_summary = report_data.get("executive_summary", "")
    findings = report_data.get("findings", "")
    analysis_report = report_data.get("analysis_report", "")
    sources = report_data.get("sources", [])

    # Backward compatibility with older report formats
    if not findings and analysis_report:
        findings = analysis_report

    if not executive_summary and analysis_report:
        executive_summary = analysis_report[:1000]

    payload = {
        "competitors": competitors,
        "focus_area": focus_area,
        "executive_summary": executive_summary,
        "findings": findings,
        "sources": sources,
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


def list_public_competitor_reports(
    limit: int = 20
) -> List[Dict[str, Any]]:
    """Fetch only reports explicitly approved for public display."""

    client = get_supabase_client()

    if client is None:
        logger.error("Cannot list public reports: Supabase unavailable.")
        return []

    try:
        response = (
            client.table("competitor_reports")
            .select(
                "id, competitors, focus_area, executive_summary, findings, sources, created_at"
            )
            .eq("is_public", True)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )

        return response.data or []

    except Exception:
        logger.exception("Failed to retrieve public reports.")
        return []


def get_public_competitor_report(
    report_id: str
) -> Optional[Dict[str, Any]]:
    """Fetch one report only if it has been approved for public display."""

    client = get_supabase_client()

    if client is None:
        logger.error("Cannot fetch public report: Supabase unavailable.")
        return None

    try:
        response = (
            client.table("competitor_reports")
            .select(
                "id, competitors, focus_area, executive_summary, findings, sources, created_at"
            )
            .eq("id", report_id)
            .eq("is_public", True)
            .limit(1)
            .execute()
        )

        rows = response.data or []

        return rows[0] if rows else None

    except Exception:
        logger.exception("Failed to retrieve public report.")
        return None

def consume_visitor_analysis(
    visitor_hash: str,
) -> Optional[Dict[str, Any]]:
    """Atomically check and consume a visitor analysis allowance."""

    client = get_supabase_client()

    if client is None:
        logger.error("Cannot check visitor usage: Supabase unavailable.")
        return None

    try:
        response = client.rpc(
            "consume_visitor_analysis",
            {"p_visitor_hash": visitor_hash},
        ).execute()

        rows = response.data or []

        if not rows:
            logger.error("Visitor usage function returned no data.")
            return None

        row = rows[0]

        return {
            "allowed": bool(row.get("allowed")),
            "remaining": int(row.get("remaining", 0)),
            "retry_after_seconds": int(
                row.get("retry_after_seconds", 0)
            ),
        }

    except Exception:
        logger.exception(
            "Failed to consume visitor analysis allowance."
        )
        return None


def get_visitor_analysis_status(
    visitor_hash: str,
) -> Optional[Dict[str, Any]]:
    """Read visitor analysis usage without consuming an allowance."""

    client = get_supabase_client()

    if client is None:
        logger.error("Cannot read visitor usage: Supabase unavailable.")
        return None

    try:
        response = client.rpc(
            "get_visitor_analysis_status",
            {"p_visitor_hash": visitor_hash},
        ).execute()

        rows = response.data or []

        if not rows:
            logger.error("Visitor status function returned no data.")
            return None

        row = rows[0]

        return {
            "remaining": int(row.get("remaining", 0)),
            "retry_after_seconds": int(
                row.get("retry_after_seconds", 0)
            ),
        }

    except Exception:
        logger.exception("Failed to read visitor analysis status.")
        return None
