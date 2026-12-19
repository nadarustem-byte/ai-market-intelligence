import os
from pathlib import Path
from typing import TypedDict, List, Dict, Any
from dotenv import load_dotenv
from tavily import TavilyClient
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, START, END

# تحميل متغيرات البيئة من ملف .env
load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env", override=True)


class MarketState(TypedDict):
    competitors: List[str]
    focus_area: str
    search_results: Dict[str, Any]
    previous_reports_context: str
    analysis_report: str


def research_node(state: MarketState) -> Dict[str, Any]:
    """Agent 1: Searches the web for each competitor using Tavily."""
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        raise ValueError("TAVILY_API_KEY is missing in .env")

    tavily = TavilyClient(api_key=api_key)
    results: Dict[str, Any] = {}

    for competitor in state["competitors"]:
        query = f"{competitor} {state['focus_area']} latest updates news"
        response = tavily.search(
            query=query,
            max_results=3,
            search_depth="basic",
        )
        results[competitor] = response.get("results", [])

    return {"search_results": results}


def analyst_node(state: MarketState) -> Dict[str, Any]:
    """Agent 2: Analyzes search results and produces a structured English report."""
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing in .env")

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        temperature=0.3,
        google_api_key=api_key,
    )

    competitors_list = ", ".join(state["competitors"])
    previous_context = state.get("previous_reports_context", "").strip()

    memory_section = ""
    if previous_context:
        memory_section = f"""
Previous Reports Context (historical memory for comparison):
{previous_context}

"""

    prompt = f"""
You are a senior Market Intelligence & Competitor Analyst.
Analyze the following web search results for these competitors: {competitors_list}.
Primary focus area: {state['focus_area']}.
{memory_section}Search Data:
{state['search_results']}

Rules:
- Write the entire response strictly in English.
- Do NOT use markdown formatting symbols such as **, *, ###, or ---.
- Use clean plain text, short paragraphs, and simple hyphen bullets (- ) where needed.
- Clearly note any brand-name ambiguity or unrelated companies that appeared in search results.
- When Previous Reports Context is provided, highlight key changes, trends, or shifts compared to prior reports without treating outdated facts as current.

Organize the report into these exact sections:
1. Executive Summary
2. Competitor Findings (Pricing, Products, and News)
3. Opportunities and Threats
4. Actionable Recommendations
"""

    ai_response = llm.invoke(prompt)
    content = ai_response.content
    if isinstance(content, list):
        report_text = "\n".join(
            part.get("text", "") if isinstance(part, dict) else str(part)
            for part in content
        )
    else:
        report_text = str(content)

    # تنظيف إضافي لأي رموز تنسيق متبقية
    cleaned_text = (
        report_text.replace("**", "")
        .replace("###", "")
        .replace("##", "")
        .replace("---", "")
        .strip()
    )

    return {"analysis_report": cleaned_text}


def build_market_graph():
    """Build and compile the LangGraph StateGraph."""
    graph = StateGraph(MarketState)

    graph.add_node("research_agent", research_node)
    graph.add_node("analyst_agent", analyst_node)

    graph.add_edge(START, "research_agent")
    graph.add_edge("research_agent", "analyst_agent")
    graph.add_edge("analyst_agent", END)

    return graph.compile()


market_agent_app = build_market_graph()


def run_competitor_analysis(
    competitors: List[str],
    focus_area: str,
    previous_reports_context: str = "",
) -> dict:
    """Run the graph and return structured results."""
    initial_state: MarketState = {
        "competitors": competitors,
        "focus_area": focus_area,
        "search_results": {},
        "previous_reports_context": previous_reports_context,
        "analysis_report": "",
    }
    final_state = market_agent_app.invoke(initial_state)
    return {
        "competitors_count": len(competitors),
        "competitors": competitors,
        "focus_area": focus_area,
        "analysis_report": final_state.get("analysis_report", ""),
    }