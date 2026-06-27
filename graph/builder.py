"""Build and compile the LangGraph research graph."""
from langgraph.graph import StateGraph, END
from graph.state import ResearchState
from graph.nodes import analyze_node, route_to_workers, worker_node, synthesize_node, cite_node


def build_graph():
    """
    Graph topology:
        analyze → [fan-out via Send] → N×worker_node → synthesize → cite → END

    The key design:
    - route_to_workers returns [Send("worker_node", {...}), ...] — one per subtask.
    - LangGraph executes all Send targets concurrently.
    - worker_results uses operator.add as its reducer, so each worker's output
      is appended to the list as results arrive.
    - synthesize runs only after ALL workers have completed (implicit fan-in).
    """
    builder = StateGraph(ResearchState)

    builder.add_node("analyze", analyze_node)
    builder.add_node("worker_node", worker_node)
    builder.add_node("synthesize", synthesize_node)
    builder.add_node("cite", cite_node)

    builder.set_entry_point("analyze")

    # Conditional edge: fan-out to parallel workers via Send
    builder.add_conditional_edges("analyze", route_to_workers, ["worker_node"])

    # After all workers complete, proceed to synthesis (implicit fan-in)
    builder.add_edge("worker_node", "synthesize")
    builder.add_edge("synthesize", "cite")
    builder.add_edge("cite", END)

    return builder.compile()


# Module-level compiled graph — import this in app.py and eval
research_graph = build_graph()
