
import os
import time
import logging
from pathlib import Path
from typing import TypedDict, List, Dict, Any
from urllib.parse import urlparse

from dotenv import load_dotenv
from tavily import TavilyClient
from pydantic import BaseModel, Field
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, START, END


# ==========================================
# 1. Configuration
# ==========================================

logger = logging.getLogger(__name__)

load_dotenv(
    dotenv_path=Path(__file__).resolve().parent / ".env",
    override=True
)


# ==========================================
# 2. Structured Report Schema
# ==========================================

class AnalysisReport(BaseModel):

    executive_summary: str = Field(
        description="A concise executive summary of the market analysis."
    )

    competitor_findings: str = Field(
        description="Detailed findings about competitor pricing, products, and news."
    )

    opportunities_and_threats: str = Field(
        description="Market opportunities and competitive threats."
    )

    actionable_recommendations: str = Field(
        description="Practical, evidence-based business recommendations."
    )


# ==========================================
# 3. LangGraph State
# ==========================================

class MarketState(TypedDict):
    competitors: List[str]
    focus_area: str
    search_results: Dict[str, Any]
    previous_reports_context: str
    executive_summary: str
    findings: str
    analysis_report: str


# ==========================================
# 4. Research Agent - Tavily
# ==========================================

def research_node(state: MarketState) -> Dict[str, Any]:
    """Search the web for each competitor."""

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise ValueError("TAVILY_API_KEY is missing in .env")

    tavily = TavilyClient(api_key=api_key)

    results: Dict[str, Any] = {}

    for competitor in state["competitors"]:

        query = (
            f"{competitor} "
            f"{state['focus_area']} latest updates news"
        )

        response = tavily.search(
            query=query,
            max_results=3,
            search_depth="basic",
        )

        results[competitor] = response.get("results", [])

        logger.info(
            "Retrieved %s search results for %s.",
            len(results[competitor]),
            competitor,
        )

    logger.info(
        "Research completed for %s competitors.",
        len(state["competitors"])
    )

    return {
        "search_results": results
    }


# ==========================================
# 5. Source Extraction
# ==========================================

def extract_sources(
    search_results: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """
    Extract unique, usable source references
    from Tavily search results.
    """

    sources = []
    seen_urls = set()

    for competitor, results in search_results.items():

        for item in results:

            url = str(item.get("url", "")).strip()
            title = str(item.get("title", "")).strip()

            if not url or not title:
                continue

            parsed_url = urlparse(url)

            if parsed_url.scheme not in ("http", "https"):
                continue

            if not parsed_url.netloc:
                continue

            normalized_url = url.split("#")[0].rstrip("/")

            if normalized_url in seen_urls:
                continue

            seen_urls.add(normalized_url)

            sources.append({
                "competitor": competitor,
                "title": title,
                "url": url,
                "published_date": item.get("published_date"),
                "score": item.get("score"),
            })

    logger.info(
        "Extracted %s unique research sources.",
        len(sources)
    )

    return sources


# ==========================================
# 6. Analyst Agent - Gemini
# ==========================================

def analyst_node(state: MarketState) -> Dict[str, Any]:
    """Generate a structured market intelligence report."""

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing in .env")

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        temperature=0.3,
        google_api_key=api_key,
    )

    structured_llm = llm.with_structured_output(
        AnalysisReport
    )

    competitors_list = ", ".join(
        state["competitors"]
    )

    previous_context = state.get(
        "previous_reports_context",
        ""
    ).strip()

    memory_section = ""

    if previous_context:
        memory_section = f"""
Previous Reports Context:
{previous_context}

Compare current findings with previous reports.
Clearly distinguish historical information from current findings.
"""

    prompt = f"""
You are a senior Market Intelligence and Competitor Analyst.

Analyze the web research results for:
{competitors_list}

Primary focus area:
{state['focus_area']}

{memory_section}

Search Data:
{state['search_results']}

Instructions:

- Write the entire report in professional English.
- Use only information supported by the search results.
- Do not invent prices, products, events, or business facts.
- Identify brand-name ambiguity and unrelated search results.
- Distinguish confirmed information from analysis and recommendations.
- Mention when information is unavailable.
- Avoid presenting outdated information as current.
- Do not treat search result snippets as independently verified facts.
- Do not invent source URLs or publication dates.

Return four clearly separated sections:

1. Executive Summary
A concise overview of the most important findings.

2. Competitor Findings
Cover pricing, products, and recent news for each competitor.

3. Opportunities and Threats
Explain relevant market opportunities and competitive risks.

4. Actionable Recommendations
Provide practical recommendations based on the research.
"""

    # Retry configuration

    max_attempts = 3
    delays = [2, 4]

    structured_result = None

    for attempt in range(max_attempts):

        try:

            logger.info(
                "Gemini analysis attempt %s/%s",
                attempt + 1,
                max_attempts
            )

            structured_result = structured_llm.invoke(
                prompt
            )

            logger.info(
                "Structured Gemini analysis completed successfully."
            )

            break

        except Exception as error:

            error_message = str(error).upper()

            temporary_error = any(
                marker in error_message
                for marker in [
                    "503",
                    "UNAVAILABLE",
                    "429",
                    "RESOURCE_EXHAUSTED",
                    "500",
                    "502",
                    "504",
                ]
            )

            if not temporary_error:

                logger.exception(
                    "Non-retryable Gemini error."
                )

                raise

            if attempt == max_attempts - 1:

                logger.exception(
                    "Gemini failed after all retry attempts."
                )

                raise

            wait_time = delays[attempt]

            logger.warning(
                "Temporary Gemini error. "
                "Retrying in %s seconds.",
                wait_time
            )

            time.sleep(wait_time)

    if structured_result is None:
        raise RuntimeError(
            "Gemini did not return a structured report."
        )

    # Convert structured output to dictionary

    if isinstance(structured_result, BaseModel):

        report = structured_result.model_dump()

    elif isinstance(structured_result, dict):

        report = structured_result

    else:

        raise TypeError(
            "Unexpected structured report format."
        )

    executive_summary = report[
        "executive_summary"
    ].strip()

    findings = f"""2. Competitor Findings

{report["competitor_findings"].strip()}

3. Opportunities and Threats

{report["opportunities_and_threats"].strip()}

4. Actionable Recommendations

{report["actionable_recommendations"].strip()}
"""

    analysis_report = f"""1. Executive Summary

{executive_summary}

{findings}
"""

    return {
        "executive_summary": executive_summary,
        "findings": findings.strip(),
        "analysis_report": analysis_report.strip(),
    }


# ==========================================
# 7. Build LangGraph
# ==========================================

def build_market_graph():
    """Build and compile the LangGraph StateGraph."""

    graph = StateGraph(MarketState)

    graph.add_node(
        "research_agent",
        research_node
    )

    graph.add_node(
        "analyst_agent",
        analyst_node
    )

    graph.add_edge(
        START,
        "research_agent"
    )

    graph.add_edge(
        "research_agent",
        "analyst_agent"
    )

    graph.add_edge(
        "analyst_agent",
        END
    )

    return graph.compile()


market_agent_app = build_market_graph()


# ==========================================
# 8. Run Competitor Analysis
# ==========================================

def run_competitor_analysis(
    competitors: List[str],
    focus_area: str,
    previous_reports_context: str = "",
) -> dict:
    """Run the complete market intelligence workflow."""

    initial_state: MarketState = {
        "competitors": competitors,
        "focus_area": focus_area,
        "search_results": {},
        "previous_reports_context": previous_reports_context,
        "executive_summary": "",
        "findings": "",
        "analysis_report": "",
    }

    logger.info(
        "Starting competitor analysis for: %s",
        competitors
    )

    final_state = market_agent_app.invoke(
        initial_state
    )

    logger.info(
        "Market intelligence workflow completed."
    )

    # Extract sources independently from AI-generated text

    sources = extract_sources(
        final_state.get("search_results", {})
    )

    return {
        "competitors_count": len(competitors),
        "competitors": competitors,
        "focus_area": focus_area,
        "executive_summary": final_state.get(
            "executive_summary",
            ""
        ),
        "findings": final_state.get(
            "findings",
            ""
        ),
        "analysis_report": final_state.get(
            "analysis_report",
            ""
        ),
        "sources": sources,
    }
