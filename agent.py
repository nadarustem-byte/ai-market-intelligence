import os
from typing import TypedDict, List, Dict, Any
from dotenv import load_dotenv
from tavily import TavilyClient
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, START, END
from pathlib import Path
# تحميل متغيرات البيئة من ملف .env
load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env", override=True)

class MarketState(TypedDict):
    competitors: List[str]
    focus_area: str
    search_results: Dict[str, Any]
    analysis_report: str


def research_node(state: MarketState) -> Dict[str, Any]:
    """الـ Agent الأول: يبحث في الويب عن كل منافس باستخدام Tavily"""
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
    """الـ Agent الثاني: يحلل نتائج البحث ويستخرج ملخصاً وتوصيات باستخدام Gemini"""
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing in .env")

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        temperature=0.3,
        google_api_key=api_key,
    )

    prompt = f"""
You are a senior Market Intelligence & Competitor Analyst.
Analyze the following web search results for these competitors: {', '.join(state['competitors'])}.
Primary focus area: {state['focus_area']}.

Search Data:
{state['search_results']}

Provide a clear, structured analysis in Arabic (with English product/company terms where helpful):
1. **ملخص تنفيذي سريع**
2. **أبرز التحركات والمعلومات لكل منافس** (حسب محور التركيز)
3. **الفرص والتهديدات**
4. **توصيات عملية**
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

    return {"analysis_report": report_text}


def build_market_graph():
    """بناء وتجميع الـ StateGraph الخاص بالنظام"""
    graph = StateGraph(MarketState)

    graph.add_node("research_agent", research_node)
    graph.add_node("analyst_agent", analyst_node)

    graph.add_edge(START, "research_agent")
    graph.add_edge("research_agent", "analyst_agent")
    graph.add_edge("analyst_agent", END)

    return graph.compile()


market_agent_app = build_market_graph()


def run_competitor_analysis(competitors: List[str], focus_area: str) -> Dict[str, Any]:
    """تشغيل الـ Graph وإرجاع النتائج"""
    initial_state: MarketState = {
        "competitors": competitors,
        "focus_area": focus_area,
        "search_results": {},
        "analysis_report": "",
    }
    final_state = market_agent_app.invoke(initial_state)
    return {
        "competitors_count": len(competitors),
        "competitors": competitors,
        "focus_area": focus_area,
        "analysis_report": final_state.get("analysis_report", ""),
    }