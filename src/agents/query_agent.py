"""
LLM-based Query Agent for natural language content discovery.
Replaces Weaviate QueryAgent with a custom implementation that:
1. Uses an LLM to extract search terms and filters from natural language
2. Builds and executes hybrid search queries
3. Generates a natural language answer grounded in results
"""

import json
from typing import Dict, Any, List, Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from src import config
from src import search

FILTER_EXTRACTION_PROMPT = """You are a search query analyzer for a marketing content library.

Given a user's natural language query, extract:
1. search_terms: The core topic/keywords to search for (remove filter words)
2. filters: Any specific filters mentioned

Available filter fields and valid values:
- content_type: blog, case_study, email, social_post, landing_page, whitepaper
- persona: cto, cfo, developer, marketing_leader, engineer
- funnel_stage: awareness, consideration, decision, retention
- performance_score_gte: number 0-100 (use when they say "best", "top", "high-performing")

Return ONLY valid JSON (no markdown fences):
{"search_terms": "...", "filters": {"field": "value"}}

Examples:
- "Find blog posts about kubernetes for CTOs"
  {"search_terms": "kubernetes", "filters": {"content_type": "blog", "persona": "cto"}}
- "Show me our best awareness content"
  {"search_terms": "", "filters": {"funnel_stage": "awareness", "performance_score_gte": 70}}
- "What content do we have about cloud migration?"
  {"search_terms": "cloud migration", "filters": {}}
"""

ANSWER_PROMPT = """You are a helpful content strategist. Given search results from a marketing content library, provide a concise natural language answer to the user's query.

Reference specific content by title. Be helpful and suggest how the content could be used. Keep your answer to 2-4 sentences."""


def create_query_agent(conn) -> dict:
    """
    Initialize the query agent.

    Args:
        conn: Database connection

    Returns:
        Dict with conn and llm references
    """
    llm = ChatOpenAI(
        model=config.LLM_MODEL,
        temperature=0.0,
        api_key=config.OPENAI_API_KEY,
    )
    print(f"✓ Query Agent initialized (LLM: {config.LLM_MODEL})")
    return {"conn": conn, "llm": llm}


def _extract_filters(llm, query: str) -> Dict[str, Any]:
    """Use LLM to extract search terms and filters from natural language."""
    messages = [
        SystemMessage(content=FILTER_EXTRACTION_PROMPT),
        HumanMessage(content=query),
    ]
    response = llm.invoke(messages)

    try:
        return json.loads(response.content)
    except json.JSONDecodeError:
        return {"search_terms": query, "filters": {}}


def _generate_answer(llm, query: str, results: List[Dict]) -> str:
    """Generate a natural language answer from search results."""
    if not results:
        return "I couldn't find any content matching your query. Try broadening your search terms."

    results_text = "\n".join(
        f"- {r['title']} (type: {r.get('content_type', '?')}, "
        f"persona: {r.get('persona', '?')}, score: {r.get('performance_score', '?')})"
        for r in results[:5]
    )

    messages = [
        SystemMessage(content=ANSWER_PROMPT),
        HumanMessage(content=f"Query: {query}\n\nResults:\n{results_text}"),
    ]
    response = llm.invoke(messages)
    return response.content


def discover_content(
    agent: dict,
    query: str,
    conversation_history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """
    Run a discovery query with natural language understanding.

    Args:
        agent: Agent dict from create_query_agent
        query: Natural language query
        conversation_history: Unused (kept for API compatibility)

    Returns:
        Dict with answer, results, sources, metadata
    """
    conn = agent["conn"]
    llm = agent["llm"]

    # Step 1: Extract search terms and filters
    parsed = _extract_filters(llm, query)
    search_terms = parsed.get("search_terms", query) or query
    filters = parsed.get("filters", {})

    # Step 2: Run hybrid search
    results = search.hybrid_search(conn, search_terms, filters=filters or None)

    # Step 3: Generate answer
    answer = _generate_answer(llm, query, results)

    # Step 4: Build response (same shape as before)
    formatted_results = []
    for r in results:
        formatted_results.append({
            "uuid": r["uuid"],
            "title": r.get("title", ""),
            "summary": r.get("summary", ""),
            "content_type": r.get("content_type", ""),
            "persona": r.get("persona", ""),
            "funnel_stage": r.get("funnel_stage", ""),
            "performance_score": r.get("performance_score", 0),
            "url": r.get("url", ""),
            "topics": r.get("topics", []),
            "properties": r,
        })

    return {
        "query": query,
        "answer": answer,
        "results": formatted_results,
        "sources": [{"object_id": r["uuid"]} for r in results],
        "metadata": {"filters_applied": filters, "search_terms": search_terms},
    }


def ask_about_content(agent: dict, question: str) -> str:
    """Simple Q&A wrapper."""
    result = discover_content(agent, question)
    return result["answer"]


def extract_filters_from_query(query: str) -> Dict[str, Any]:
    """Heuristic filter extraction (no LLM call). Kept for compatibility."""
    query_lower = query.lower()
    filters = {}

    personas = ["cto", "cfo", "developer", "marketing leader", "engineer"]
    for persona in personas:
        if persona in query_lower:
            filters["persona"] = persona
            break

    content_types = ["blog", "case study", "email", "social post", "landing page", "whitepaper"]
    for ct in content_types:
        if ct in query_lower:
            filters["content_type"] = ct.replace(" ", "_")
            break

    funnel_stages = ["awareness", "consideration", "decision", "retention"]
    for stage in funnel_stages:
        if stage in query_lower:
            filters["funnel_stage"] = stage
            break

    if any(w in query_lower for w in ["high-performing", "best", "top"]):
        filters["performance_threshold"] = "high"

    return filters
