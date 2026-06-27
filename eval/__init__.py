from eval.judge import judge_report

# Note: run_eval is intentionally NOT imported here. It's the `python -m eval.run_eval`
# entry point, and importing it in __init__ triggers a runpy double-load warning.
__all__ = ["judge_report"]
