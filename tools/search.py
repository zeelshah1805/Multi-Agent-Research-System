import time
try:
    from ddgs import DDGS
except ImportError:
    from duckduckgo_search import DDGS
from config import SEARCH_RESULTS_PER_QUERY

# Simple in-process cache — avoids hammering DDG with duplicate queries
_cache: dict[str, list[dict]] = {}


def search_web(query: str, max_results: int | None = None) -> list[dict]:
    """Search DuckDuckGo and return [{url, title, snippet}].

    Caches results per (query, max_results) pair and adds a small delay
    between requests to stay within DDG's informal rate limits.
    """
    if max_results is None:
        max_results = SEARCH_RESULTS_PER_QUERY

    cache_key = f"{query}::{max_results}"
    if cache_key in _cache:
        return _cache[cache_key]

    results: list[dict] = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append({
                    "url": r.get("href", ""),
                    "title": r.get("title", ""),
                    "snippet": r.get("body", ""),
                })
        time.sleep(0.5)  # polite delay between DDG calls
    except Exception as exc:
        print(f"[search] DDG error for {query!r}: {exc}")

    _cache[cache_key] = results
    return results
