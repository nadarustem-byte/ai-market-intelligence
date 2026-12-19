from typing import List
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent import run_competitor_analysis
from db import (
    list_competitor_reports,
    save_competitor_report,
    get_latest_report_for_competitor,
)

app = FastAPI(
    title="AI Market Intelligence API",
    description="Backend service for multi-agent competitor monitoring",
    version="0.2.0",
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
    return {"status": "ok", "service": "ai-market-intelligence"}


@app.post("/analyze")
def trigger_analysis(payload: MonitorRequest):
    if not payload.competitors:
        raise HTTPException(status_code=400, detail="competitors list cannot be empty")
    try:
        previous_context_parts = []
        for comp in payload.competitors:
            prev = get_latest_report_for_competitor(comp)
            if prev:
                previous_context_parts.append(
                    f"- Competitor: {comp} | Date: {prev.get('created_at')}\n"
                    f"  Summary: {prev.get('executive_summary', '')}\n"
                    f"  Findings: {prev.get('findings', '')}"
                )

        previous_reports_context = "\n".join(previous_context_parts)

        result = run_competitor_analysis(
            competitors=payload.competitors,
            focus_area=payload.focus_area,
            previous_reports_context=previous_reports_context,
        )
        saved_report = save_competitor_report(
            competitors=payload.competitors,
            focus_area=payload.focus_area,
            report_data=result,
        )
        return {
            "status": "completed",
            "report_id": saved_report["id"] if saved_report else None,
            **result,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/reports")
def get_reports(limit: int = 20):
    try:
        reports = list_competitor_reports(limit=limit)
        return {"count": len(reports), "reports": reports}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))