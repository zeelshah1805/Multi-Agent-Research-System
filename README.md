# Multi-Agent Research System

A domain-agnostic, orchestrator–worker research assistant. Give it an open-ended
question and it returns a synthesized, cited report — by planning the question,
running several search agents **in parallel**, and merging their findings.

Built entirely on free and open-source tooling. No paid APIs required.

## How it works

```
analyze ──► [fan-out] ──► N × worker ──► synthesize ──► cite ──► report
```

- **Analyze (lead agent)** — decomposes the question into independent sub-tasks.
- **Workers (parallel)** — each worker searches the web, fetches and extracts the
  most relevant pages, and reports findings for its sub-task. They run
  concurrently via LangGraph's `Send` fan-out.
- **Synthesize** — merges all worker findings into a single coherent answer
  once every worker has finished (implicit fan-in).
- **Cite** — attaches a validated source list to the answer.

The design rationale: multi-agent orchestration only pays off when a task
decomposes into independent parallel threads — research does, since several
sub-questions can be investigated at once.

## Stack

| Layer | Tech |
|---|---|
| Orchestration | LangGraph (graph state, fan-out/fan-in, streaming) |
| Models | Groq, Google Gemini, or local Ollama — swappable via one env var |
| Search / fetch | DuckDuckGo + Trafilatura extraction |
| UI | Streamlit (streams progress live) |
| Evaluation | LLM-as-judge harness comparing multi-agent vs. single-agent |

The model layer is provider-agnostic: orchestrator and worker LLMs are resolved
in [`config.py`](config.py), so the same graph runs on a free hosted API today
or a fully-offline local model tomorrow with no code changes.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env        # then add your free Groq / Gemini key
streamlit run app.py
```

Get a free key from [groq.com](https://groq.com) or
[aistudio.google.com](https://aistudio.google.com), or run fully offline with
[Ollama](https://ollama.com).

## Evaluation

A held-out question set is scored by an LLM judge kept on a **separate** model
from the generator (to avoid self-preference bias), run as an ablation of the
multi-agent system against a single-agent baseline.

```bash
python eval/run_eval.py
```

See [`eval/EVAL_NOTES.md`](eval/EVAL_NOTES.md) for how the harness stays within
free-tier token budgets.

## Project layout

```
agents/      orchestrator + worker agent logic
graph/        LangGraph topology, nodes, and shared state
tools/        web search + page fetch/extract
baseline/     single-agent baseline for comparison
eval/         judge, question set, and eval runner
utils/        report export helpers
app.py        Streamlit frontend
config.py     provider/model resolution
```
