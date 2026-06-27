import httpx
import trafilatura
from bs4 import BeautifulSoup
from config import FETCH_MAX_CHARS

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    )
}


def fetch_page(url: str, timeout: int = 12) -> dict:
    """Fetch a URL and return cleaned plain text.

    Tries trafilatura first (best for articles), falls back to BeautifulSoup.
    Returns {"url", "text", "success", "error"}.
    """
    try:
        resp = httpx.get(url, timeout=timeout, headers=_HEADERS, follow_redirects=True)
        resp.raise_for_status()

        text = trafilatura.extract(
            resp.text,
            include_links=False,
            include_tables=True,
            no_fallback=False,
        )

        if not text:
            soup = BeautifulSoup(resp.text, "lxml")
            for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()
            text = soup.get_text(separator="\n", strip=True)

        text = text or ""
        return {
            "url": url,
            "text": text[:FETCH_MAX_CHARS],
            "success": True,
            "error": None,
        }
    except Exception as exc:
        return {"url": url, "text": "", "success": False, "error": str(exc)}
