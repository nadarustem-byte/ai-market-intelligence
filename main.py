
import os
import logging
import hmac
import hashlib

from typing import List

from dotenv import load_dotenv

from fastapi import (
    FastAPI,
    HTTPException,
    Depends,
    Header,
    Request,
)

from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent import run_competitor_analysis

from db import (
    list_competitor_reports,
    save_competitor_report,
    get_latest_report_for_competitor,
    list_public_competitor_reports,
    get_public_competitor_report,
    consume_visitor_analysis,
    get_visitor_analysis_status,
)


# ==========================================
# 1. Environment Configuration
# ==========================================

load_dotenv()

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)

API_KEY = os.getenv("MARKET_INTELLIGENCE_API_KEY")
VISITOR_HASH_SECRET = os.getenv("VISITOR_HASH_SECRET")


# ==========================================
# 2. FastAPI Application
# ==========================================

app = FastAPI(
    title="AI Market Intelligence API",
    description=(
        "AI-powered competitor monitoring "
        "and market intelligence platform."
    ),
    version="0.5.0",
)


# ==========================================
# 3. CORS Configuration
# ==========================================

allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "DASHBOARD_ORIGINS",
        "",
    ).split(",")
    if origin.strip()
]

if allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-API-Key"],
    )


# ==========================================
# 4. Visitor Identification
# ==========================================

def get_visitor_hash(request: Request) -> str:
    """Create a privacy-preserving visitor identifier."""

    if not VISITOR_HASH_SECRET:
        logger.error("Visitor hash secret is not configured.")

        raise HTTPException(
            status_code=503,
            detail="Visitor tracking is not configured.",
        )

    client_ip = (
        request.client.host
        if request.client
        else None
    )

    if not client_ip:
        raise HTTPException(
            status_code=400,
            detail="Unable to identify visitor.",
        )

    return hmac.new(
        VISITOR_HASH_SECRET.encode(),
        client_ip.encode(),
        hashlib.sha256,
    ).hexdigest()


# ==========================================
# 5. API Authentication
# ==========================================

def verify_api_key(
    api_key: str = Header(
        default=None,
        alias="X-API-Key",
    ),
):
    """Verify API key for protected endpoints."""

    if not API_KEY:
        logger.error("API key is not configured.")

        raise HTTPException(
            status_code=503,
            detail="API authentication is not configured.",
        )

    if not api_key or not hmac.compare_digest(
        api_key,
        API_KEY,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key.",
        )


# ==========================================
# 6. Request Models
# ==========================================

class MonitorRequest(BaseModel):
    competitors: List[str] = Field(
        min_length=1,
        max_length=2,
    )

    focus_area: str = Field(
        default="pricing, product updates, news",
        min_length=3,
        max_length=300,
    )


# ==========================================
# 7. Health Check
# ==========================================

@app.get("/health")
def health_check():
    """Check API availability."""

    return {
        "status": "ok",
        "service": "ai-market-intelligence",
    }


# ==========================================
# 8. Public Analysis Status
# ==========================================

@app.get("/public/analysis-status")
def public_analysis_status(request: Request):
    """Read visitor's remaining analysis allowance."""

    try:
        visitor_hash = get_visitor_hash(request)

        usage = get_visitor_analysis_status(
            visitor_hash
        )

        if usage is None:
            raise HTTPException(
                status_code=503,
                detail="Usage service is temporarily unavailable.",
            )

        return {
            "remaining_analyses": usage["remaining"],
            "retry_after_seconds": usage["retry_after_seconds"],
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Failed to read public analysis status."
        )

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve analysis status.",
        )


# ==========================================
# 9. Protected Analysis Endpoint
# ==========================================

@app.post(
    "/analyze",
    dependencies=[Depends(verify_api_key)],
)
def trigger_analysis(payload: MonitorRequest):
    """Run competitor analysis for authorized requests."""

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

    if len(competitors) > 2:
        raise HTTPException(
            status_code=400,
            detail="Maximum 2 competitors per request.",
        )

    try:
        # Step 1: Retrieve historical reports

        previous_context_parts = []

        for comp in competitors:
            prev = get_latest_report_for_competitor(comp)

            if prev:
                previous_context_parts.append(
                    f"- Competitor: {comp} | "
                    f"Date: {prev.get('created_at')}\n"
                    f"  Summary: "
                    f"{prev.get('executive_summary', '')}\n"
                    f"  Findings: "
                    f"{prev.get('findings', '')}"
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

        # Step 4: Extract report ID

        report_id = (
            saved_report.get("id")
            if saved_report
            else None
        )

        if report_id:
            persistence_status = "saved"

            logger.info(
                "Analysis completed and saved. ID: %s",
                report_id,
            )
        else:
            persistence_status = "save_failed"

            logger.error(
                "Analysis completed, but saving failed."
            )

        # Step 5: Return result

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
            detail=(
                "Analysis failed. "
                "Please check the server logs."
            ),
        )


# ==========================================
# 10. Public Analysis Endpoint
# ==========================================

@app.post("/public/analyze")
def public_analyze(
    payload: MonitorRequest,
    request: Request,
):
    """Run limited public competitor analysis."""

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

    if len(competitors) > 2:
        raise HTTPException(
            status_code=400,
            detail="Maximum 2 competitors per request.",
        )

    try:
        # Step 1: Identify visitor

        visitor_hash = get_visitor_hash(request)

        # Step 2: Check and consume allowance

        usage = consume_visitor_analysis(visitor_hash)

        if usage is None:
            raise HTTPException(
                status_code=503,
                detail="Usage service is temporarily unavailable.",
            )

        if not usage.get("allowed"):
            raise HTTPException(
                status_code=429,
                detail={
                    "message": "Daily analysis limit reached.",
                    "retry_after_seconds": usage.get(
                        "retry_after_seconds",
                        0,
                    ),
                },
            )

        # Step 3: Retrieve historical reports

        previous_context_parts = []

        for comp in competitors:
            prev = get_latest_report_for_competitor(comp)

            if prev:
                previous_context_parts.append(
                    f"- Competitor: {comp} | "
                    f"Date: {prev.get('created_at')}\n"
                    f"  Summary: "
                    f"{prev.get('executive_summary', '')}\n"
                    f"  Findings: "
                    f"{prev.get('findings', '')}"
                )

        previous_reports_context = "\n".join(
            previous_context_parts
        )

        # Step 4: Run AI analysis

        result = run_competitor_analysis(
            competitors=competitors,
            focus_area=payload.focus_area,
            previous_reports_context=previous_reports_context,
        )

        # Step 5: Save report

        saved_report = save_competitor_report(
            competitors=competitors,
            focus_area=payload.focus_area,
            report_data=result,
        )

        report_id = (
            saved_report.get("id")
            if saved_report
            else None
        )

        # Step 6: Return result

        return {
            **result,
            "status": "completed",
            "report_id": report_id,
            "persistence_status": (
                "saved" if report_id else "save_failed"
            ),
            "remaining_analyses": usage.get("remaining"),
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Public competitor analysis failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Analysis failed. Please try again later.",
        )


# ==========================================
# 11. Protected Reports Endpoint
# ==========================================

@app.get(
    "/reports",
    dependencies=[Depends(verify_api_key)],
)
def get_reports(limit: int = 20):
    """Retrieve private reports for authorized requests."""

    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 100.",
        )

    try:
        reports = list_competitor_reports(
            limit=limit
        )

        return {
            "count": len(reports),
            "reports": reports,
        }

    except Exception:
        logger.exception(
            "Failed to retrieve private reports."
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve reports.",
        )


# ==========================================
# 12. Public Reports List
# ==========================================

@app.get("/public/reports")
def get_public_reports(limit: int = 20):
    """
    Retrieve only reports explicitly approved
    for public portfolio display.
    """

    if limit < 1 or limit > 50:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 50.",
        )

    try:
        reports = list_public_competitor_reports(
            limit=limit
        )

        return {
            "count": len(reports),
            "reports": reports,
        }

    except Exception:
        logger.exception(
            "Failed to retrieve public reports."
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve public reports.",
        )


# ==========================================
# 13. Public Single Report
# ==========================================

@app.get("/public/reports/{report_id}")
def get_public_report(report_id: str):
    """
    Retrieve one report only if it is approved
    for public display.
    """

    try:
        report = get_public_competitor_report(
            report_id
        )

        if not report:
            raise HTTPException(
                status_code=404,
                detail="Public report not found.",
            )

        return {
            "report": report,
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Failed to retrieve public report."
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve public report.",
        )
