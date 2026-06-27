"""LangGraph node functions for the research graph."""
from langgraph.types import Send
from graph.state import ResearchState, WorkerInput
from agents.orchestrator import plan_research, synthesize_findings, cite_report
from agents.worker import run_worker


def analyze_node(state: ResearchState) -> dict:
    """Orchestrator: classify query complexity and emit a research plan."""
    result = plan_research(state["query"])
    subtasks = result.get("subtasks", [])
    return {
        "complexity": result.get("complexity", "moderate"),
        "reasoning": result.get("reasoning", ""),
        "plan": subtasks,
        "worker_results": [],  # initialize accumulator
        "status": (
            f"Plan ready: {result.get('complexity', 'moderate')} query, "
            f"{len(subtasks)} subtask(s)"
        ),
    }


def route_to_workers(state: ResearchState) -> list[Send]:
    """Conditional edge: fan out to N parallel worker instances via Send."""
    return [
        Send("worker_node", {"query": state["query"], "task": task})
        for task in state.get("plan", [])
    ]


def worker_node(state: WorkerInput) -> dict:
    """Worker: search, fetch, and extract findings for one subtask.

    Each instance receives only its own (query, task) via Send — workers are
    stateless and independent, which is what enables true parallelism.
    """
    task = state["task"]
    result = run_worker(task, state["query"])
    # Do not write "status" here — parallel workers would conflict on that field.
    # The streaming event already surfaces progress before the fan-in merge.
    return {"worker_results": [result]}


def synthesize_node(state: ResearchState) -> dict:
    """Orchestrator: merge all worker findings into a single draft report."""
    synthesis = synthesize_findings(state["query"], state.get("worker_results", []))
    return {
        "synthesis": synthesis,
        "status": "Synthesis complete - running citation pass...",
    }


def cite_node(state: ResearchState) -> dict:
    """Separate citation pass: attach source URLs to claims in the draft."""
    cited = cite_report(state.get("synthesis", ""), state.get("worker_results", []))
    return {
        "cited_report": cited,
        "status": "Research complete",
    }
