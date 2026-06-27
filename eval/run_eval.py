"""Evaluation runner — compares multi-agent vs. single-agent on the question set.

Usage:
  python -m eval.run_eval                         # both agents, all 20 questions
  python -m eval.run_eval --agent multi --max 5   # multi-agent only, first 5 Qs
  python -m eval.run_eval --agent single           # single-agent baseline only
"""
import argparse
import csv
import json
import time
from pathlib import Path

QUESTIONS_PATH = Path(__file__).parent / "questions.json"
RESULTS_JSON = Path(__file__).parent / "results.json"
RESULTS_CSV = Path(__file__).parent / "results.csv"


def _run_multi(question: str) -> tuple[str, float]:
    from graph.builder import research_graph
    t0 = time.time()
    state = research_graph.invoke({"query": question, "worker_results": []})
    report = state.get("cited_report") or state.get("synthesis") or ""
    return report, round(time.time() - t0, 2)


def _run_single(question: str) -> tuple[str, float]:
    from baseline.single_agent import run_single_agent
    result = run_single_agent(question)
    return result["report"], result["latency"]


def run_eval(
    questions_path: Path = QUESTIONS_PATH,
    max_questions: int | None = None,
    agent_types: list[str] | None = None,
    start: int = 1,
    resume: bool = True,
) -> list[dict]:
    if agent_types is None:
        agent_types = ["multi", "single"]

    with open(questions_path) as f:
        questions: list[dict] = json.load(f)

    # Resume support: load prior results keyed by id so multi-day batches
    # accumulate into one results.json instead of overwriting each run. This is
    # what makes the daily-token-budget batching workable on a free tier.
    prior: dict[int, dict] = {}
    if resume and RESULTS_JSON.exists():
        try:
            for r in json.loads(RESULTS_JSON.read_text()):
                prior[r["id"]] = r
            print(f"Resuming: {len(prior)} question(s) already in results.json")
        except Exception:
            pass

    # Select this batch: questions with id >= start, capped at max_questions
    batch = [q for q in questions if q["id"] >= start]
    if max_questions:
        batch = batch[:max_questions]

    from eval.judge import judge_report
    results: dict[int, dict] = dict(prior)  # merge into prior

    def _already_done(qid: int) -> bool:
        r = prior.get(qid)
        if not r:
            return False
        return all(r.get(f"{a}_overall", 0) > 0 for a in agent_types)

    for q in batch:
        qid = q["id"]
        question = q["question"]
        key_topics = q.get("rubric", {}).get("key_topics", [])

        if resume and _already_done(qid):
            print(f"\n[{qid}] already scored — skipping")
            continue

        print(f"\n[{qid}] {question[:80]}...")

        row: dict = results.get(qid, {"id": qid, "question": question})
        row.setdefault("question", question)

        if "multi" in agent_types:
            print("  > multi-agent...")
            try:
                report, latency = _run_multi(question)
                scores = judge_report(question, key_topics, report)
                row.update({
                    "multi_latency": latency,
                    "multi_overall": scores.get("overall", 0),
                    "multi_relevance": scores.get("relevance", 0),
                    "multi_completeness": scores.get("completeness", 0),
                    "multi_accuracy": scores.get("accuracy", 0),
                    "multi_citation_quality": scores.get("citation_quality", 0),
                    "multi_depth": scores.get("depth", 0),
                    "multi_reasoning": scores.get("reasoning", ""),
                })
                print(f"    score={scores.get('overall', '?')}/5  latency={latency}s")
            except Exception as exc:
                print(f"    ERROR: {exc}")
                row.update({"multi_overall": 0, "multi_error": str(exc)})

        if "single" in agent_types:
            print("  > single-agent...")
            try:
                report, latency = _run_single(question)
                scores = judge_report(question, key_topics, report)
                row.update({
                    "single_latency": latency,
                    "single_overall": scores.get("overall", 0),
                    "single_relevance": scores.get("relevance", 0),
                    "single_completeness": scores.get("completeness", 0),
                    "single_accuracy": scores.get("accuracy", 0),
                    "single_citation_quality": scores.get("citation_quality", 0),
                    "single_depth": scores.get("depth", 0),
                    "single_reasoning": scores.get("reasoning", ""),
                })
                print(f"    score={scores.get('overall', '?')}/5  latency={latency}s")
            except Exception as exc:
                print(f"    ERROR: {exc}")
                row.update({"single_overall": 0, "single_error": str(exc)})

        results[qid] = row

        # Persist after every question — safe to interrupt and resume.
        # Sorted by id so the file stays stable across batched runs.
        with open(RESULTS_JSON, "w") as f:
            json.dump([results[k] for k in sorted(results)], f, indent=2)

    # ── Summary (over ALL accumulated results, not just this batch) ───────────
    rows = [results[k] for k in sorted(results)]
    print("\n" + "=" * 60)
    print(f"EVAL SUMMARY  (total questions scored: {len(rows)})")
    print("=" * 60)
    for agent in ("multi", "single"):
        scores = [r[f"{agent}_overall"] for r in rows
                  if r.get(f"{agent}_overall", 0) > 0]
        lats = [r[f"{agent}_latency"] for r in rows if f"{agent}_latency" in r]
        label = "Multi-agent " if agent == "multi" else "Single-agent"
        if scores:
            print(f"{label} avg score : {sum(scores)/len(scores):.2f}/5  (n={len(scores)})")
        if lats:
            print(f"{label} avg latency: {sum(lats)/len(lats):.1f}s")

    # Write CSV for easy import into a spreadsheet / notebook
    if rows:
        fieldnames: list[str] = []
        for r in rows:
            for k in r:
                if k not in fieldnames:
                    fieldnames.append(k)
        with open(RESULTS_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nResults -> {RESULTS_JSON.name}  and  {RESULTS_CSV.name}")

    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run research system evaluation")
    parser.add_argument("--questions", default=str(QUESTIONS_PATH), help="Path to questions.json")
    parser.add_argument("--max", type=int, default=None, help="Max questions to evaluate")
    parser.add_argument(
        "--agent", choices=["multi", "single", "both"], default="both",
        help="Which agent(s) to evaluate"
    )
    parser.add_argument("--start", type=int, default=1,
                        help="First question id to run (for daily-budget batching)")
    parser.add_argument("--no-resume", action="store_true",
                        help="Ignore existing results.json and start fresh")
    args = parser.parse_args()
    agent_types = ["multi", "single"] if args.agent == "both" else [args.agent]
    run_eval(Path(args.questions), args.max, agent_types,
             start=args.start, resume=not args.no_resume)
