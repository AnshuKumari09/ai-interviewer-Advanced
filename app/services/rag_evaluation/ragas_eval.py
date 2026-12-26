import asyncio
import importlib.util
from app.config import settings

GROQ_OPENAI_BASE_URL = "https://api.groq.com/openai/v1"


def is_ragas_installed() -> bool:
    """Return True only when the optional 'ragas' package is installed."""
    return importlib.util.find_spec("ragas") is not None


async def score_faithfulness_async(
    question: str,
    answer: str,
    contexts: list[str],
    *,
    judge_model: str | None = None,
) -> float:
    """Score answer faithfulness (0.0 to 1.0) using Ragas with Groq as an independent judge."""
    if not is_ragas_installed():
        raise ImportError(
            "Ragas is not installed. Run `uv sync --extra eval` (local dev only) "
            "before calling score_faithfulness_async()."
        )
    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not set in .env.")
    if not contexts:
        return 0.0

    # Lazy imports keep production/core RAG unaffected when ragas is absent.
    from openai import AsyncOpenAI
    from ragas.llms import llm_factory
    from ragas.metrics.collections import Faithfulness

    model_name = judge_model or settings.groq_model
    client = AsyncOpenAI(
        api_key=settings.groq_api_key,
        base_url=GROQ_OPENAI_BASE_URL,
    )
    judge_llm = llm_factory(model_name, client=client)
    metric = Faithfulness(llm=judge_llm)

    result = await metric.ascore(
        user_input=question,
        response=answer,
        retrieved_contexts=contexts,
    )
    raw_value = result.value if hasattr(result, "value") else result
    return float(raw_value)


def score_faithfulness_with_ragas(
    question: str,
    answer: str,
    contexts: list[str],
    *,
    judge_model: str | None = None,
) -> float:
    """Sync wrapper around score_faithfulness_async() for standalone test scripts."""
    return asyncio.run(
        score_faithfulness_async(
            question=question,
            answer=answer,
            contexts=contexts,
            judge_model=judge_model,
        )
    )
