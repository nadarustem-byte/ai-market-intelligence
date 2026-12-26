# AI Market Intelligence & Competitor Monitoring System
![Dashboard Preview](assets/dashboard.png)
An AI-powered market research and competitor monitoring platform that automates competitor research, analyzes market developments, and generates structured business intelligence reports.

**Live Demo:** https://ai-market-intelligence-gamma.vercel.app  
**GitHub Repository:** https://github.com/nadarustem-byte/ai-market-intelligence

## Overview

This project helps businesses monitor competitors and understand market developments through an AI-powered research and analysis workflow.

Users can submit competitor names and focus areas to generate structured reports containing executive summaries, competitor findings, market opportunities and threats, actionable recommendations, and supporting research sources.

## Key Features

- AI-powered competitor research using web search.
- Multi-step AI workflow orchestration with LangGraph.
- Structured analysis reports generated with Google Gemini.
- Web research and source collection using Tavily.
- Historical report context for comparing new findings with previous reports.
- FastAPI backend with public and protected API endpoints.
- Supabase database integration for report storage and visitor usage tracking.
- Interactive dashboard for browsing published reports and viewing research details.
- Public analysis quota with a limit of 3 analyses per visitor within a rolling 24-hour period.

## Technology Stack

| Component | Technology |
|---|---|
| Backend API | FastAPI |
| AI Orchestration | LangGraph |
| AI Model | Google Gemini |
| Web Research | Tavily |
| Database | Supabase |
| Frontend | HTML, CSS, JavaScript |
| Deployment | Vercel |
| Testing | Pytest |

## System Workflow

1. The user submits competitor names and a research focus area through the dashboard.
2. FastAPI validates the request and checks the visitor's usage allowance.
3. LangGraph orchestrates the research and analysis workflow.
4. Tavily retrieves relevant web research and source references.
5. Google Gemini analyzes the collected information and generates a structured report.
6. Supabase stores reports and tracks public analysis usage.
7. The dashboard displays reports, findings, recommendations, and sources.

## Report Structure

- Executive Summary
- Competitor Findings
- Market Opportunities and Threats
- Actionable Recommendations
- Research Sources

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/nadarustem-byte/ai-market-intelligence.git
cd ai-market-intelligence
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file based on `.env.example` and add your own API keys and configuration values.

Required configuration names include:

- `GOOGLE_API_KEY`
- `TAVILY_API_KEY`
- `SUPABASE_URL`
- `SUPABASE_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `MARKET_INTELLIGENCE_API_KEY`
- `DASHBOARD_ORIGINS`
- `VISITOR_HASH_SECRET`

**Never commit your `.env` file or expose secret keys in the frontend or repository.**

### 5. Run the backend

```bash
uvicorn main:app --reload
```

The local API will be available at:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

## Testing

Run the automated test suite:

```bash
python -m pytest -v
```

## Deployment

The application is deployed on Vercel.

Live Dashboard: https://ai-market-intelligence-gamma.vercel.app

## Future Improvements

- Scheduled competitor monitoring.
- Advanced historical comparison and trend visualization.
- Exportable PDF research reports.
- Enhanced monitoring and automated alerting.

## Author

**Nada Mostafa**

GitHub: https://github.com/nadarustem-byte

