"""LocalAI endpoints: Gemini-first chat with automatic local NLP fallback."""

import logging

from fastapi import APIRouter, HTTPException, status
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.db.repository import complaint_repo
from app.modules.ai.gemini_service import (
    GeminiConfigError,
    GeminiUpstreamError,
    generate_civic_reply,
)
from app.modules.ai.local_nlp import (
    classify,
    detect_language,
    find_duplicates,
    generate_reply,
    sentence_transformers_available,
)
from app.modules.ai.schemas import (
    AIStatusResponse,
    ChatRequest,
    ChatResponse,
    ClassifyRequest,
    ClassifyResponse,
    DuplicatesRequest,
    DuplicatesResponse,
)

logger = logging.getLogger(__name__)
LOCAL_MODEL = "local-nlp-v1"

router = APIRouter(prefix="/api", tags=["LocalAI"])


@router.post("/ai/chat", response_model=ChatResponse)
@router.post("/chat", response_model=ChatResponse, include_in_schema=False)
async def chat_with_localai(payload: ChatRequest) -> ChatResponse:
    """Answer via Gemini when available, otherwise use the deterministic engine."""
    cleaned_message = payload.message.strip()
    if not cleaned_message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message cannot be empty.",
        )

    try:
        reply_text, model_name = await run_in_threadpool(
            generate_civic_reply,
            cleaned_message,
            payload.lang,
            payload.history,
        )
        return ChatResponse(
            reply=reply_text,
            model=model_name,
            lang=payload.lang,
            source="gemini",
        )
    except (GeminiConfigError, GeminiUpstreamError) as exc:
        # Fallback is the normal offline path, not an error response.
        logger.info("Gemini unavailable (%s); using local NLP fallback.", type(exc).__name__)
        local = generate_reply(cleaned_message, payload.lang, payload.history)
        effective_lang = detect_language(cleaned_message, payload.lang)
        return ChatResponse(
            reply=str(local["reply"]),
            model=LOCAL_MODEL,
            lang=effective_lang,
            source="local",
            category=local.get("category"),
            confidence=local.get("confidence"),
            actions=list(local.get("actions") or []),
        )


@router.post("/ai/classify", response_model=ClassifyResponse)
async def classify_text(payload: ClassifyRequest) -> ClassifyResponse:
    """Classify free text into a civic category without any network call."""
    return ClassifyResponse(**classify(payload.text))


@router.post("/ai/duplicates", response_model=DuplicatesResponse)
async def check_duplicates(payload: DuplicatesRequest) -> DuplicatesResponse:
    """Find likely duplicate reports near the supplied coordinates."""
    candidates = await complaint_repo.near(
        payload.lat, payload.lng, radius_m=payload.radius_m, limit=50
    )
    matches = find_duplicates(
        payload.title,
        payload.description,
        payload.lat,
        payload.lng,
        candidates,
        radius_m=payload.radius_m,
    )
    return DuplicatesResponse(matches=matches)


@router.get("/ai/status", response_model=AIStatusResponse)
async def ai_status() -> AIStatusResponse:
    """Report which AI backends are available (never exposes any key)."""
    return AIStatusResponse(
        gemini=settings.has_valid_gemini_key,
        local_nlp=True,
        sentence_transformers=sentence_transformers_available(),
        model=settings.gemini_model,
    )
