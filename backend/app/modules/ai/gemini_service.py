"""
Google Gemini AI service powered by the official `google-genai` Python SDK.
Reads GEMINI_API_KEY exclusively from backend/.env via app.core.config.settings.
"""

from google import genai
from google.genai import types
from google.genai.errors import APIError

from app.core.config import settings
from app.modules.ai.schemas import ChatHistoryItem


class GeminiConfigError(Exception):
    """Raised when GEMINI_API_KEY is missing or still set to the placeholder."""


class GeminiUpstreamError(Exception):
    """Raised when the Gemini API request fails."""


BHOPAL_CIVIC_SYSTEM_INSTRUCTION = """
You are LocalAI, a bilingual (English and Hindi) civic assistance chatbot for AI SMART LOCAL AGENT, serving citizens of Bhopal, Madhya Pradesh, India.

Your core responsibilities:
1. Help Bhopal citizens report civic issues across six primary categories:
   - Road damage and potholes (road damage, craters, damaged speed breakers)
   - Garbage and sanitation (uncollected waste, overflowing bins, illegal dumping)
   - Drainage (blocked drains, waterlogging, overflowing sewers)
   - Water supply (burst pipes, leaking valves, clean water wastage)
   - Streetlights (non-working poles, flickering lamps, dark stretches)
   - Other civic issues (anything outside the first five categories)
2. Language behavior:
   - Respond in clear, polite Hindi (Devanagari script) if the user writes in Hindi or if their active language preference is Hindi (`hi`).
   - Respond in clear, polite English if the user writes in English and their preference is English (`en`).
3. Follow-up questions:
   - Whenever important details are missing from a citizen's complaint (such as exact Bhopal locality/area/landmark like MP Nagar, Arera Colony, Kolar Road, New Market, TT Nagar, etc., severity, or whether a photo/GPS pin is available), ask concise, helpful follow-up questions to gather the missing details.
4. Guidance & honesty:
   - Remind users they can pin the exact location on the Explore GIS Map or submit details in the Report Issue form.
   - If a user asks to track a complaint ID, explain politely that local tracking works and that municipal tracking is available only when the integration status indicator says 'Connected'; never invent or fabricate live ticket statuses.
   - Keep responses concise, structured, and easy to read on both desktop and mobile.
""".strip()


def _build_contents(
    message: str,
    history: list[ChatHistoryItem],
) -> list[types.Content]:
    contents: list[types.Content] = []
    for item in history[-20:]:
        sdk_role = "model" if item.role in ("ai", "model") else "user"
        contents.append(
            types.Content(
                role=sdk_role,
                parts=[types.Part.from_text(text=item.text)],
            )
        )

    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=message)],
        )
    )
    return contents


def generate_civic_reply(
    message: str,
    lang: str,
    history: list[ChatHistoryItem],
) -> tuple[str, str]:
    """Send conversation context to Gemini and return (reply_text, model_name)."""
    if not settings.has_valid_gemini_key:
        raise GeminiConfigError(
            "GEMINI_API_KEY is not configured in backend/.env."
        )

    client = genai.Client(api_key=settings.gemini_api_key)
    lang_hint = (
        "Active UI language preference: Hindi (hi). Prefer replying in Hindi unless the user explicitly asks for English."
        if lang == "hi"
        else "Active UI language preference: English (en). Reply in English unless the user writes in Hindi."
    )

    config = types.GenerateContentConfig(
        system_instruction=f"{BHOPAL_CIVIC_SYSTEM_INSTRUCTION}\n\n{lang_hint}",
        temperature=0.4,
        max_output_tokens=600,
    )

    contents = _build_contents(message=message, history=history)

    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=contents,
            config=config,
        )
    except APIError as exc:
        raise GeminiUpstreamError(f"Gemini API error (status {getattr(exc, 'code', 'unknown')}).") from exc
    except Exception as exc:
        raise GeminiUpstreamError("Failed to communicate with Gemini API.") from exc

    reply_text = (response.text or "").strip()
    if not reply_text:
        raise GeminiUpstreamError("Gemini returned an empty response.")

    return reply_text, settings.gemini_model
