import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env", override=True)


def get_supabase_client() -> Optional[Client]:
    """Return a Supabase client if credentials are configured."""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        return None
    return create_client(url, key)


def save_competitor_report(
    competitors: List[str],
    focus_area: str,
    report_data: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Save a competitor analysis report into Supabase."""
    client = get_supabase_client()
    if client is None:
        return None

    payload = {
        "competitors": competitors,
        "focus_area": focus_area,
        "executive_summary": report_data.get("analysis_report", "")[:1000],
        "findings": report_data.get("analysis_report", ""),
        "raw_result": report_data,
    }

    try:
        response = client.table("competitor_reports").insert(payload).execute()
        rows = response.data or []
        return rows[0] if rows else None
    except Exception:
        return None


def list_competitor_reports(limit: int = 20) -> List[Dict[str, Any]]:
    """Fetch recent saved competitor reports from Supabase."""
    client = get_supabase_client()
    if client is None:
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
        return []


def get_latest_report_for_competitor(competitor: str) -> Optional[Dict[str, Any]]:
    """Fetch the most recent saved report matching a competitor name."""
    client = get_supabase_client()
    if client is None:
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
            comps = row.get("competitors") or []
            comps_text = (
                " ".join(str(c).lower() for c in comps)
                if isinstance(comps, list)
                else str(comps).lower()
            )
            if target in comps_text:
                return row
        return None
    except Exception:
        return None