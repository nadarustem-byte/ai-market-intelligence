
import os
import logging
import hmac
from typing import List

from dotenv import load_dotenv
from fastapi import (
    FastAPI,
    HTTPException,
    Depends,
    Header,
)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent import run_competitor_analysis
from db import (
    list_competitor_reports,
    save_competitor_report,
    get_latest_report_for_competitor,
)


# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# API Key configuration
API_KEY = os.getenv("MARKET_INTELLIGENCE_API_KEY")


def verify_api_key(
    api_key: str = Header(default=None, alias="X-API-Key"),
):
    """Verify API key before allowing protected requests."""

    if not API_KEY:
        logger.error("API key is not configured.")

        raise HTTPException(
            status_code=503,
            detail="API authentication is not configured.",
        )

    if not api_key or not hmac.compare_digest(api_key, API_KEY):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key.",
        )


app = FastAPI(
    title="AI Market Intelligence API",
    description="Backend service for competitor monitoring",
    version="0.4.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class MonitorRequest(BaseModel):
    competitors: List[str]
    focus_area: str = "pricing, product updates, news"


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "ai-market-intelligence",
    }


@app.post(
    "/analyze",
    dependencies=[Depends(verify_api_key)],
)
def trigger_analysis(payload: MonitorRequest):

    competitors = [
        comp.strip()
        for comp in payload.competitors
        if comp and comp.strip()
    ]

    if not competitors:
        raise HTTPException(
            status_code=400,
            detail="Competitors list cannot be empty.",
        )

    try:
        # Step 1: Retrieve previous reports
        previous_context_parts = []

        for comp in competitors:
            prev = get_latest_report_for_competitor(comp)

            if prev:
                previous_context_parts.append(
                    f"- Competitor: {comp} | "
                    f"Date: {prev.get('created_at')}\n"
                    f"  Summary: {prev.get('executive_summary', '')}\n"
                    f"  Findings: {prev.get('findings', '')}"
                )

        previous_reports_context = "\n".join(
            previous_context_parts
        )

        # Step 2: Run AI analysis
        result = run_competitor_analysis(
            competitors=competitors,
            focus_area=payload.focus_area,
            previous_reports_context=previous_reports_context,
        )

        # Step 3: Save report in Supabase
        saved_report = save_competitor_report(
            competitors=competitors,
            focus_area=payload.focus_area,
            report_data=result,
        )

        # Step 4: Extract saved report ID
        report_id = (
            saved_report.get("id")
            if saved_report
            else None
        )

        if report_id:
            persistence_status = "saved"
            logger.info(
                "Analysis completed and report saved. ID: %s",
                report_id,
            )
        else:
            persistence_status = "save_failed"
            logger.error(
                "Analysis completed, but report was not saved."
            )

        # Step 5: Return API response
        return {
            **result,
            "status": "completed",
            "report_id": report_id,
            "persistence_status": persistence_status,
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Competitor analysis failed.")

        raise HTTPException(
            status_code=500,
            detail="Analysis failed. Please check the server logs.",
        )


@app.get(
    "/reports",
    dependencies=[Depends(verify_api_key)],
)
def get_reports(limit: int = 20):

    try:
        if limit < 1 or limit > 100:
            raise HTTPException(
                status_code=400,
                detail="Limit must be between 1 and 100.",
            )

        reports = list_competitor_reports(limit=limit)

        return {
            "count": len(reports),
            "reports": reports,
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Failed to retrieve reports.")

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve reports.",
        )
