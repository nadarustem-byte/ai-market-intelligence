from typing import List
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from agent import run_competitor_analysis
from fastapi.middleware.cors import CORSMiddleware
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
        result = run_competitor_analysis(
            competitors=payload.competitors,
            focus_area=payload.focus_area,
        )
        return {
            "status": "completed",
            **result,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))