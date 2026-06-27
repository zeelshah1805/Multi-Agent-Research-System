"""Lead / orchestrator agent: planning, synthesis, and citation passes."""
import json
import re
from langchain_core.messages import SystemMessage, HumanMessage
from config import get_orchestrator_llm, invoke_with_retry, WORKER_COUNT_MAX

# ── Prompts ───────────────────────────────────────────────────────────────────

_PLAN_SYSTEM = """\
You are a master research orchestrator. Analyze a query and produce an optimal research plan.

Complexity levels:
  simple   → 1 subtask  (single fact, current status of one thing, narrow definition)
  moderate → 2–3 subtasks  (multi-faceted or 2-way comparison)
  complex  → 3–5 subtasks  (3+ entity comparison, multi-domain, deep analysis)

Rules:
- Scale subtask count to complexity. Do NOT spawn 5 agents for a one-fact lookup.
- Each subtask MUST be independent and non-overlapping. Workers run in parallel and share no state.
- Be specific — vague objectives cause duplication or gaps.
- Maximum {max_workers} subtasks.
"""

_PLAN_HUMAN = """\
Research query: {query}

Respond with ONLY a JSON object — no markdown fences, no explanation:
{{
  "complexity": "simple" | "moderate" | "complex",
  "reasoning": "one sentence",
  "subtasks": [
    {{
      "id": "1",
      "objective": "specific, bounded objective for this worker",
      "expected_output": "what format and content to return",
      "boundaries": "what NOT to research here (prevents overlap with other subtasks)",
      "suggested_queries": ["web search query 1", "web search query 2"]
    }}
  ]
}}
"""

_SYNTH_SYSTEM = """\
You are a senior research analyst. Your job is to synthesize parallel worker findings into \
a thorough, publication-quality research report.

Requirements:
- Write a LONG, DETAILED report — this is a research document, not a summary. Aim for \
  800-1500 words of substantive content.
- Directly and fully answer the original research query.
- Integrate ALL findings from all workers — leave nothing out.
- Organize with clear ## section headers and sub-sections where appropriate.
- Use bullet points, numbered lists, and markdown tables to present comparisons and data clearly.
- Include specific numbers, dates, statistics, and named entities from the findings — \
  do not generalize or dilute specific evidence.
- Where workers found conflicting data, present both views explicitly and explain the discrepancy.
- End with a ## Key Takeaways section summarizing the 4-6 most important insights.
- Do NOT add [N] citation markers yet — a separate pass handles citations.
- Do NOT pad with filler phrases. Every sentence must add specific information.
"""

_SYNTH_HUMAN = """\
Original research query: {query}

== Worker findings (synthesize ALL of these) ==
{findings_text}

Write a comprehensive, detailed, well-structured research report. Use ## headers, bullet \
points, and tables. Include every specific fact, figure, and named detail from the findings. \
Do not add citation markers. Aim for depth and completeness over brevity.
"""

_CITE_SYSTEM = """\
You are a citation specialist. Add precise inline citations to a research report.

Critical rules:
- ONLY cite URLs from the provided sources list — never invent or modify a URL.
- Add citations as [1], [2], etc. immediately after the claim they support.
- The same source may be cited multiple times with the same number.
- At the end add a "## Sources" section listing every cited source as a numbered list.
- If a sentence has no matching source, leave it uncited — do not fabricate citations.
"""

_CITE_HUMAN = """\
Research report (add inline citations to this):
{synthesis}

Available sources — only cite these exact URLs:
{sources_text}

Add [N] citations after claims, then append a numbered ## Sources section.
"""

# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_json(text: str) -> dict:
    """Extract the first JSON object from an LLM response."""
    text = text.strip()
    # Strip markdown code fences
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group())
    return json.loads(text)


# ── Public API ────────────────────────────────────────────────────────────────

def plan_research(query: str) -> dict:
    """Ask the orchestrator LLM to classify the query and produce a research plan."""
    llm = get_orchestrator_llm()
    messages = [
        SystemMessage(content=_PLAN_SYSTEM.format(max_workers=WORKER_COUNT_MAX)),
        HumanMessage(content=_PLAN_HUMAN.format(query=query)),
    ]
    response = invoke_with_retry(llm, messages)
    try:
        plan = _parse_json(response.content)
        plan["subtasks"] = plan.get("subtasks", [])[:WORKER_COUNT_MAX]
        return plan
    except (json.JSONDecodeError, KeyError):
        # Graceful fallback: single subtask wrapping the full query
        return {
            "complexity": "moderate",
            "reasoning": "Could not parse plan; falling back to single subtask.",
            "subtasks": [{
                "id": "1",
                "objective": f"Research the following question thoroughly: {query}",
                "expected_output": "Detailed findings with source URLs",
                "boundaries": "None",
                "suggested_queries": [query],
            }],
        }


def synthesize_findings(query: str, worker_results: list[dict]) -> str:
    """Merge worker results into a single coherent draft (no citations yet)."""
    llm = get_orchestrator_llm()

    parts: list[str] = []
    for wr in worker_results:
        parts.append(f"### Subtask: {wr.get('objective', wr.get('task_id', ''))}")
        for f in wr.get("findings", []):
            parts.append(
                f"- **Claim:** {f.get('claim', '')}\n"
                f"  **Evidence:** {f.get('evidence', '')}\n"
                f"  **Source:** {f.get('source_url', '')}"
            )
        if not wr.get("findings"):
            parts.append("*(No findings returned by this worker.)*")

    findings_text = "\n".join(parts) if parts else "No findings available."

    messages = [
        SystemMessage(content=_SYNTH_SYSTEM),
        HumanMessage(content=_SYNTH_HUMAN.format(query=query, findings_text=findings_text)),
    ]
    return invoke_with_retry(llm, messages).content


def cite_report(synthesis: str, worker_results: list[dict]) -> str:
    """Attach inline citations to the synthesized report using only verified source URLs."""
    llm = get_orchestrator_llm()

    # Collect unique sources in order of first appearance
    seen: set[str] = set()
    all_sources: list[str] = []
    for wr in worker_results:
        for src in wr.get("sources", []):
            if src and src not in seen:
                seen.add(src)
                all_sources.append(src)

    if not all_sources:
        return synthesis + "\n\n*No sources were retrieved during research.*"

    sources_text = "\n".join(f"{i + 1}. {url}" for i, url in enumerate(all_sources))

    messages = [
        SystemMessage(content=_CITE_SYSTEM),
        HumanMessage(content=_CITE_HUMAN.format(synthesis=synthesis, sources_text=sources_text)),
    ]
    return invoke_with_retry(llm, messages).content
