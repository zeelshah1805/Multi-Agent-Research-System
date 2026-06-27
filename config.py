import os
import re
import time
from dotenv import load_dotenv
from langchain_core.language_models import BaseChatModel

load_dotenv()

PROVIDER = os.getenv("LLM_PROVIDER", "groq")
WORKER_COUNT_MAX = int(os.getenv("WORKER_COUNT_MAX", "5"))
SEARCH_RESULTS_PER_QUERY = int(os.getenv("SEARCH_RESULTS_PER_QUERY", "4"))
FETCH_MAX_CHARS = int(os.getenv("FETCH_MAX_CHARS", "2500"))


def get_orchestrator_llm() -> BaseChatModel:
    """Return the lead/orchestrator LLM based on configured provider."""
    if PROVIDER == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model="llama-3.3-70b-versatile", temperature=0, max_retries=3)
    elif PROVIDER == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model="gemini-1.5-flash", temperature=0)
    elif PROVIDER == "ollama":
        from langchain_community.chat_models import ChatOllama
        return ChatOllama(
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            model=os.getenv("OLLAMA_MODEL", "llama3"),
            temperature=0,
        )
    raise ValueError(f"Unknown LLM_PROVIDER: {PROVIDER!r}. Choose groq | gemini | ollama.")


def get_worker_llm() -> BaseChatModel:
    """Return the worker LLM — smaller/faster than the orchestrator."""
    if PROVIDER == "groq":
        from langchain_groq import ChatGroq
        # llama-4-scout is in a separate rate-limit pool from llama-3.3-70b (orchestrator),
        # so parallel workers don't contend with the orchestrator's TPM budget.
        return ChatGroq(model="meta-llama/llama-4-scout-17b-16e-instruct", temperature=0, max_retries=3)
    elif PROVIDER == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model="gemini-1.5-flash-8b", temperature=0)
    elif PROVIDER == "ollama":
        from langchain_community.chat_models import ChatOllama
        return ChatOllama(
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            model=os.getenv("OLLAMA_WORKER_MODEL", os.getenv("OLLAMA_MODEL", "llama3")),
            temperature=0,
        )
    raise ValueError(f"Unknown LLM_PROVIDER: {PROVIDER!r}.")


# Judge provider is independent of the generator's provider so evals can use a
# DIFFERENT model than the one being graded. This does two things at once:
#   1. Removes self-preference bias (a model rating its own family's output).
#   2. Keeps judging OFF the orchestrator's daily token budget (the 70b model on
#      Groq's free tier is capped at 100K tokens/day — judging would eat into the
#      budget the system needs for actual report generation).
JUDGE_PROVIDER = os.getenv("JUDGE_PROVIDER", "groq")


def get_judge_llm() -> BaseChatModel:
    """Return the LLM-as-judge model — deliberately separate from the generator."""
    if JUDGE_PROVIDER == "gemini":
        # Best methodology: judge Groq-generated answers with a different vendor.
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model="gemini-1.5-flash", temperature=0)
    elif JUDGE_PROVIDER == "groq":
        from langchain_groq import ChatGroq
        # llama-3.1-8b-instant has a much higher daily token limit than the 70b
        # orchestrator, so the judge never competes for the generator's budget.
        return ChatGroq(model="llama-3.1-8b-instant", temperature=0, max_retries=3)
    elif JUDGE_PROVIDER == "ollama":
        from langchain_community.chat_models import ChatOllama
        return ChatOllama(
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            model=os.getenv("OLLAMA_JUDGE_MODEL", os.getenv("OLLAMA_MODEL", "llama3")),
            temperature=0,
        )
    raise ValueError(f"Unknown JUDGE_PROVIDER: {JUDGE_PROVIDER!r}.")


def invoke_with_retry(llm: BaseChatModel, messages: list, max_attempts: int = 5):
    """Invoke an LLM with exponential backoff on rate-limit (429) errors.

    Parses Groq's 'try again in Xs' hint when present so we wait the minimum
    necessary time rather than an arbitrary fixed delay.
    """
    for attempt in range(max_attempts):
        try:
            return llm.invoke(messages)
        except Exception as exc:
            err = str(exc)
            if "429" in err or "rate_limit" in err.lower():
                # Try to extract the exact wait time Groq suggests
                match = re.search(r"try again in (\d+\.?\d*)s", err, re.IGNORECASE)
                suggested = float(match.group(1)) + 1.0 if match else 0.0
                backoff = min(5 * (2 ** attempt), 60)
                wait = max(suggested, backoff)
                print(f"[retry] Rate limit — waiting {wait:.1f}s (attempt {attempt + 1}/{max_attempts})")
                time.sleep(wait)
            else:
                raise
    return llm.invoke(messages)  # final attempt, let it raise naturally
