"""Single-agent sequential baseline — Phase 1 of the build plan.

Kept for two purposes:
  1. Eval comparison: multi-agent vs. single-agent quality/latency scores.
  2. Interview demo: toggle in the UI shows the difference live.
"""
import time
from langchain_core.messages import SystemMessage, HumanMessage
from config import get_orchestrator_llm
from tools.search import search_web
from tools.fetch import fetch_page

_SYSTEM = """\
You are a research assistant. Answer the query thoroughly and accurately.

Process:
1. Read the search results and page content provided.
2. Synthesize the information into a well-structured report.
3. Add inline citations [N] for every factual claim.
4. End with a numbered "## Sources" section.

Be specific, cite real information from the sources provided, and avoid generic statements.
"""

_HUMAN = """\
Research query: {query}

── Search results ──────────────────────────────────────
{search_results}

── Fetched page content ────────────────────────────────
{page_contents}

Write a comprehensive research report with inline [N] citations and a numbered ## Sources section.
"""


def run_single_agent(query: str) -> dict:
    """Sequential single-agent: one search pass → one LLM call → cited report."""
    start = time.time()

    # Search
    results = search_web(query, max_results=5)

    # Fetch top pages sequentially (single agent doesn't parallelize)
    seen_urls: set[str] = set()
    fetched: list[dict] = []
    for r in results[:4]:
        if r["url"] not in seen_urls:
            seen_urls.add(r["url"])
            page = fetch_page(r["url"])
            if page["success"] and page["text"]:
                fetched.append(page)

    search_text = "\n".join(
        f"- [{r['title']}]({r['url']})\n  {r['snippet']}"
        for r in results[:5]
    ) or "No results found."

    page_text = "\n".join(
        f"\n─── {p['url']} ───\n{p['text'][:2000]}"
        for p in fetched[:3]
    ) or "No pages fetched."

    llm = get_orchestrator_llm()
    messages = [
        SystemMessage(content=_SYSTEM),
        HumanMessage(content=_HUMAN.format(
            query=query,
            search_results=search_text,
            page_contents=page_text,
        )),
    ]
    response = llm.invoke(messages)
    elapsed = time.time() - start

    return {
        "query": query,
        "report": response.content,
        "sources": list(seen_urls),
        "latency": round(elapsed, 2),
        "agent_type": "single",
    }
