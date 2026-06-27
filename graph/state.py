"""LangGraph state types for the research system."""
from __future__ import annotations
import operator
from typing import Annotated, TypedDict


class SubTask(TypedDict):
    id: str
    objective: str
    expected_output: str
    boundaries: str
    suggested_queries: list[str]


class Finding(TypedDict):
    claim: str
    evidence: str
    source_url: str


class WorkerResult(TypedDict):
    task_id: str
    objective: str
    findings: list[Finding]
    sources: list[str]


class ResearchState(TypedDict, total=False):
    # Set at entry point
    query: str
    # Populated by analyze node
    complexity: str
    reasoning: str
    plan: list[SubTask]
    # Accumulated from parallel worker nodes via operator.add reducer
    worker_results: Annotated[list[WorkerResult], operator.add]
    # Populated by synthesize + cite nodes
    synthesis: str
    cited_report: str
    # Status string for streaming UI
    status: str


class WorkerInput(TypedDict):
    """Minimal state passed to each parallel worker via Send."""
    query: str
    task: SubTask
