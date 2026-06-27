# Eval harness — how to run it on a free tier

## The constraint: Groq's daily token budget

Groq's free tier caps `llama-3.3-70b-versatile` (the orchestrator/generator) at
**100,000 tokens per day**. A full multi- vs. single-agent eval can't run in one
sitting because of this — not because of any per-minute rate limit (those are
handled by retry/backoff in `config.invoke_with_retry`).

**Per-question cost on the 70b generator** (judge is offloaded — see below):

| Step | ~70b tokens |
|---|---|
| Multi-agent: plan + synthesis + citation | ~9.5K |
| Single-agent: one-shot answer | ~6K |
| **Total per question (both agents)** | **~15.5K** |

So `100K / 15.5K ≈ 6 questions/day` when running both agents.

## The judge runs on a SEPARATE model

`get_judge_llm()` (config.py) deliberately uses a different model from the
generator — `llama-3.1-8b-instant` by default (much higher daily limit), or
Gemini via `JUDGE_PROVIDER=gemini`. Two reasons:

1. **Removes self-preference bias** — a model shouldn't grade its own family's output.
2. **Keeps judging off the 70b daily budget** — judging would otherwise halve
   how many questions fit per day.

## Recommended: run in daily batches (resumable)

The runner is resumable — it merges into `results.json` keyed by question id, so
batches across days accumulate into one result set.

```bash
# Day 1 — questions 1-6 (fits the 100K/day budget for both agents)
python -m eval.run_eval --start 1 --max 6

# Day 2 — questions 7-12 (merges into the same results.json)
python -m eval.run_eval --start 7 --max 6

# Day 3 — questions 13-20
python -m eval.run_eval --start 13 --max 8
```

Already-scored questions are skipped automatically on re-run. The final summary
and `results.csv` always reflect ALL accumulated results.

## Faster path: add a free Gemini key

With `JUDGE_PROVIDER=gemini` (free key from aistudio.google.com) the judge leaves
Groq entirely. To run the *whole* eval in one day, also point the generator at
Gemini (`LLM_PROVIDER=gemini`) — Gemini's free tier has far more daily headroom.

## Other flags

- `--agent multi` / `--agent single` — run only one side (halves token use).
- `--no-resume` — ignore existing results.json and start fresh.
