"""Research worker agent: search -> fetch -> extract structured findings."""
import json
import re
from langchain_core.messages import SystemMessage, HumanMessage
from config import get_worker_llm, invoke_with_retry
from tools.search import search_web
from tools.fetch import fetch_page

_WORKER_SYSTEM = """\
You are a deep-research specialist. Your job is to thoroughly investigate one specific \
research objective and extract rich, detailed findings.

Standards:
- Extract as many distinct, substantive claims as the source material supports (aim for 8-15).
- Each finding must be SPECIFIC: include numbers, dates, names, percentages, and quotes \
  where the source provides them. Vague findings ("X is important") are not acceptable.
- Evidence must be a direct quote or very close paraphrase — not a summary.
- Every finding needs the exact URL where you found it.
- Cover multiple angles of the objective: history, mechanism, current state, key players, \
  challenges, future outlook — whatever the sources allow.
- If two sources say different things on the same point, include both as separate findings \
  and note the discrepancy.
"""

_WORKER_HUMAN = """\
Context query: {query}
Your objective: {objective}
Expected depth: {expected_output}
Do NOT cover (handled by other workers): {boundaries}
Suggested search queries used: {suggested_queries}

== SEARCH RESULTS ==
{search_results}

== FETCHED PAGE CONTENT ==
{page_contents}

Extract ALL significant, specific findings from the above. Respond with ONLY a JSON object:
{{
  "task_id": "{task_id}",
  "objective": "{objective_short}",
  "findings": [
    {{
      "claim": "specific, detailed factual claim (include numbers/dates/names where available)",
      "evidence": "direct quote or very close paraphrase from the source text",
      "source_url": "exact URL"
    }}
  ],
  "sources": ["url1", "url2", ...]
}}

Extract every substantive finding the sources support. Do not stop at 3-5 — be exhaustive.
"""


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group())
    return json.loads(text)


def run_worker(task: dict, query: str) -> dict:
    """Execute a single research subtask: search, fetch, extract, structure."""
    task_id = task.get("id", "1")
    objective = task["objective"]
    expected_output = task.get("expected_output", "Detailed findings with source URLs")
    boundaries = task.get("boundaries", "None")
    suggested_queries: list[str] = task.get("suggested_queries", [objective])

    # 1. Search — use up to 3 suggested queries
    seen_urls: set[str] = set()
    all_results: list[dict] = []
    for sq in suggested_queries[:3]:
        for r in search_web(sq):
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                all_results.append(r)

    # 2. Fetch — top 5 pages for richer content
    fetched_pages: list[dict] = []
    for r in all_results[:5]:
        page = fetch_page(r["url"])
        if page["success"] and page["text"]:
            fetched_pages.append(page)

    # 3. Build prompt context — generous char limits now that Scout has headroom
    search_text = "\n".join(
        f"- [{r['title']}]({r['url']})\n  {r['snippet']}"
        for r in all_results[:8]
    ) or "No search results found."

    page_text = "\n".join(
        f"\n=== {p['url']} ===\n{p['text'][:2500]}"
        for p in fetched_pages
    ) or "No pages were successfully fetched."

    # 4. LLM extraction
    llm = get_worker_llm()
    messages = [
        SystemMessage(content=_WORKER_SYSTEM),
        HumanMessage(content=_WORKER_HUMAN.format(
            query=query,
            objective=objective,
            expected_output=expected_output,
            boundaries=boundaries,
            suggested_queries=", ".join(suggested_queries),
            search_results=search_text,
            page_contents=page_text,
            task_id=task_id,
            objective_short=objective[:150],
        )),
    ]
    response = invoke_with_retry(llm, messages)

    try:
        result = _parse_json(response.content)
        result.setdefault("task_id", task_id)
        result.setdefault("objective", objective)
        result.setdefault("findings", [])
        result.setdefault("sources", [r["url"] for r in all_results[:8]])
        return result
    except (json.JSONDecodeError, Exception) as exc:
        return {
            "task_id": task_id,
            "objective": objective,
            "findings": [],
            "sources": [r["url"] for r in all_results[:8]],
            "error": str(exc),
        }
