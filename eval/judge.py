"""LLM-as-judge: scores a research report against a rubric."""
import json
import re
from langchain_core.messages import SystemMessage, HumanMessage
from config import get_judge_llm, invoke_with_retry

_JUDGE_SYSTEM = """\
You are an expert research evaluator. Score a research report against the rubric below.

Scoring criteria (each 1–5, where 1 = very poor, 5 = excellent):
  relevance      — Does the report directly answer the original question?
  completeness   — Does it cover the key topics listed in the rubric?
  accuracy       — Are the claims plausible, specific, and well-supported by evidence?
  citation_quality — Are citations present, non-hallucinated, and tied to specific claims?
  depth          — Does the report give specific insights rather than generic statements?

Respond with ONLY a JSON object:
{{
  "relevance": <1-5>,
  "completeness": <1-5>,
  "accuracy": <1-5>,
  "citation_quality": <1-5>,
  "depth": <1-5>,
  "reasoning": "two sentences explaining the scores"
}}
"""

_JUDGE_HUMAN = """\
Research question: {question}

Key topics that should be covered:
{key_topics}

Report to evaluate:
{report}

Score the report. JSON only — no extra text.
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


def judge_report(question: str, key_topics: list[str], report: str) -> dict:
    """Score a research report using an LLM judge. Returns dict with scores 1–5."""
    if not report or not report.strip():
        return {
            "relevance": 1, "completeness": 1, "accuracy": 1,
            "citation_quality": 1, "depth": 1, "overall": 1.0,
            "reasoning": "Empty report.",
        }

    llm = get_judge_llm()
    messages = [
        SystemMessage(content=_JUDGE_SYSTEM),
        HumanMessage(content=_JUDGE_HUMAN.format(
            question=question,
            key_topics="\n".join(f"- {t}" for t in key_topics),
            report=report[:4000],  # cap to avoid token overflow
        )),
    ]
    response = invoke_with_retry(llm, messages)
    try:
        scores = _parse_json(response.content)
        dims = ["relevance", "completeness", "accuracy", "citation_quality", "depth"]
        scores["overall"] = round(sum(scores.get(d, 3) for d in dims) / len(dims), 2)
        return scores
    except Exception as exc:
        return {
            "relevance": 0, "completeness": 0, "accuracy": 0,
            "citation_quality": 0, "depth": 0, "overall": 0.0,
            "reasoning": f"Judge parse error: {exc}",
            "raw": response.content,
        }
