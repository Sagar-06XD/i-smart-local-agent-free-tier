"""
Deterministic bilingual (English + Hindi) local NLP fallback.

No network calls are made here. The module classifies civic reports, generates
polite follow-up replies, and scores near-duplicate complaints. Sentence
Transformers are used only when the optional package is importable; otherwise
token overlap with English/Hindi/romanized keyword sets is used.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings
from app.utils.geo import haversine_meters

logger = logging.getLogger(__name__)

try:  # Optional: never make the app depend on the heavy embedding package.
    from sentence_transformers import SentenceTransformer  # type: ignore
except Exception:  # pragma: no cover - environment dependent
    SentenceTransformer = None  # type: ignore

_ST_MODEL = None


def sentence_transformers_available() -> bool:
    return SentenceTransformer is not None


def _st_model():
    global _ST_MODEL
    if SentenceTransformer is None:
        return None
    if _ST_MODEL is None:
        try:
            _ST_MODEL = SentenceTransformer(settings.embedding_model_name)
        except Exception as exc:
            logger.warning("Embedding model unavailable (%s); using token overlap.", type(exc).__name__)
            return None
    return _ST_MODEL


# Weighted keyword phrases. Devanagari, romanized Hindi and English all count.
CATEGORY_KEYWORDS: Dict[str, List[Tuple[str, float]]] = {
    "potholes": [
        ("pothole", 3.0),
        ("potholes", 3.0),
        ("road hole", 3.0),
        ("crater", 2.5),
        ("damaged road", 2.5),
        ("broken road", 2.5),
        ("speed breaker", 1.8),
        ("gadghe", 2.5),
        ("gadgha", 2.5),
        ("गड्ढा", 3.0),
        ("गड्ढे", 3.0),
        ("गड्ढों", 3.0),
        ("सड़क टूटी", 2.5),
    ],
    "garbage": [
        ("garbage", 3.0),
        ("trash", 2.5),
        ("waste", 2.5),
        ("dumping", 2.5),
        ("overflowing bin", 3.0),
        ("uncollected", 2.5),
        ("kacra", 2.5),
        ("कचरा", 3.0),
        ("कचरे", 3.0),
        ("कचरा डिब्बा", 3.0),
        ("कूड़ा", 3.0),
        ("गंदगी", 2.5),
    ],
    "water_leakage": [
        ("water leakage", 3.5),
        ("leaking pipe", 3.5),
        ("burst pipe", 3.5),
        ("pipeline seepage", 3.0),
        ("valve leakage", 3.0),
        ("water supply leak", 3.0),
        ("paani", 1.2),
        ("रिसाव", 3.5),
        ("पानी रिसाव", 3.5),
        ("पाइप", 2.2),
        ("पाइपलाइन", 2.5),
        ("वॉल्व", 2.5),
        ("नल", 1.5),
    ],
    "drainage": [
        ("drainage", 3.0),
        ("blocked drain", 3.5),
        ("drain blocked", 3.5),
        ("waterlogging", 3.5),
        ("water logging", 3.5),
        ("stormwater", 3.0),
        ("sewer", 2.5),
        ("culvert", 2.5),
        ("desilting", 2.5),
        ("nalli", 2.5),
        ("जल निकासी", 3.0),
        ("जलभराव", 3.5),
        ("नाली", 3.0),
        ("नाला", 3.0),
        ("गटर", 2.5),
    ],
    "broken_streetlights": [
        ("streetlight", 3.5),
        ("street light", 3.5),
        ("flickering light", 3.0),
        ("broken lamp", 3.0),
        ("dark stretch", 2.5),
        ("light pole", 2.5),
        ("batti", 2.0),
        ("स्ट्रीटलाइट", 3.5),
        ("स्ट्रीट लाइट", 3.5),
        ("बत्ती", 3.0),
        ("लैंप", 2.5),
        ("खंभा", 2.0),
    ],
    "other_civic": [
        ("other civic", 3.0),
        ("miscellaneous civic", 3.0),
        ("general civic issue", 2.5),
        ("अन्य नागरिक", 3.0),
        ("अन्य समस्या", 2.5),
    ],
}

DEVANAGARI_RANGE = re.compile(r"[\u0900-\u097f]")
_TOKEN_RE = re.compile(r"[\u0900-\u097fa-z0-9]+", re.IGNORECASE)

_STOPWORDS = {
    "the", "a", "an", "is", "are", "in", "at", "of", "for", "to", "my", "this", "there",
    "with", "and", "near", "please", "issue", "problem", "report", "complaint", "hey",
    "है", "हैं", "में", "के", "की", "का", "एक", "यह", "शिकायत", "समस्या", "कृपया",
}

_LOCALITIES = [
    "mp nagar", "मप नगर", "arera colony", "अरेरा", "kolar road", "कोलार",
    "new market", "न्यू मार्केट", "tt nagar", "टीटी नगर", "shahpura", "शाहपुरा",
    "hamidia road", "हमीदिया", "govindpura", "गोविंदपुरा", "ashoka garden",
    "अशोका गार्डन", "vip road", "वीआईपी रोड", "bagsewania", "बागसेवनिया",
    "zone-i", "zone-1", "labour nagar", "लेबर नगर",
]

_SEVERITY_WORDS = [
    "severe", "urgent", "deep", "large", "critical", "bad", "emergency", "visibly",
    "बहुत", "गहरा", "गहरी", "बड़ा", "बड़ी", "तत्काल", "जरूरी", "गंभीर",
]

_PHOTO_WORDS = [
    "photo", "photos", "image", "picture", "snapshot", "attached", "camera",
    "फोटो", "तस्वीर", "चित्र",
]

_GREETINGS = ["hello", "hi ", "hi!", "namaste", "नमस्ते", "नमस्कार", "heelo", "hey "]
_HELP_WORDS = ["help", "what can you do", "how do i", "kaise", "मदद", "क्या कर सकते", "सहायता"]
_TRACK_WORDS = [
    "track", "tracking", "ticket", "complaint id", "tracking id", "status of",
    "my complaint", "bpl-", "ट्रैक", "स्थिति", "शिकायत आईडी", "मेरी शिकायत",
]


def detect_language(text: str, preferred: str = "en") -> str:
    """Honour an explicit Hindi preference and auto-detect Devanagari input."""
    if preferred == "hi" or DEVANAGARI_RANGE.search(text):
        return "hi"
    return "en"


def classify(text: str) -> Dict[str, Any]:
    """Return the best-matching civic category with a deterministic confidence."""
    cleaned = (text or "").strip().lower()
    scores: Dict[str, float] = {}
    for category, keywords in CATEGORY_KEYWORDS.items():
        score = 0.0
        for phrase, weight in keywords:
            if phrase in cleaned:
                score += weight
        scores[category] = round(score, 3)

    ranked = sorted(scores.items(), key=lambda pair: pair[1], reverse=True)
    best_category, best_score = ranked[0]
    if best_score <= 0:
        return {
            "category": "general",
            "confidence": 0.0,
            "source": "local_nlp",
        }

    runner_up = ranked[1][1]
    confidence = 0.62 + 0.1 * best_score - 0.06 * runner_up
    confidence = round(max(0.4, min(0.96, confidence)), 3)
    return {
        "category": best_category,
        "confidence": confidence,
        "source": "local_nlp",
    }


def _missing_details(text: str) -> List[str]:
    """Identify locality, severity and photo details missing from a report."""
    lowered = text.lower()
    missing = []
    if not any(place in lowered for place in _LOCALITIES) and " near " not in lowered and " के पास" not in text:
        missing.append("locality")
    if not any(word in lowered for word in _SEVERITY_WORDS):
        missing.append("severity")
    if not any(word in lowered for word in _PHOTO_WORDS):
        missing.append("photo")
    return missing


def _tokens(text: str) -> set:
    return {
        token
        for token in _TOKEN_RE.findall((text or "").lower())
        if token not in _STOPWORDS and len(token) > 2
    }


def _token_similarity(first: str, second: str) -> float:
    left, right = _tokens(first), _tokens(second)
    if not left or not right:
        return 0.0
    intersection = len(left & right)
    union = len(left | right)
    jaccard = intersection / union if union else 0.0
    containment = intersection / min(len(left), len(right))
    return round(0.5 * jaccard + 0.5 * containment, 4)


def _semantic_similarity(first: str, second: str) -> Optional[float]:
    model = _st_model()
    if model is None:
        return None
    try:
        vectors = model.encode([first, second], convert_to_numpy=True, normalize_embeddings=True)
        score = float(vectors[0].dot(vectors[1]))
    except Exception as exc:
        logger.warning("Embedding comparison failed (%s); using token overlap.", type(exc).__name__)
        return None
    return max(0.0, min(1.0, score))


def text_similarity(first: str, second: str) -> float:
    """Token-overlap similarity, blended with embeddings when available."""
    lexical = _token_similarity(first, second)
    semantic = _semantic_similarity(first, second)
    if semantic is None:
        return lexical
    return round(0.4 * lexical + 0.6 * semantic, 4)


_EN_ACK = {
    "potholes": "Thanks for flagging the pothole/road damage.",
    "garbage": "Thanks for reporting the garbage or waste issue.",
    "water_leakage": "Thanks for reporting the water leakage.",
    "drainage": "Thanks for flagging the drainage or waterlogging problem.",
    "broken_streetlights": "Thanks for reporting the streetlight problem.",
    "other_civic": "Thanks for reporting this civic issue.",
}

_HI_ACK = {
    "potholes": "गड्ढे/सड़क खराबी की सूचना के लिए धन्यवाद।",
    "garbage": "कचरा/गंदगी की शिकायत के लिए धन्यवाद।",
    "water_leakage": "पानी रिसाव की सूचना के लिए धन्यवाद।",
    "drainage": "जल निकासी/जलभराव की शिकायत के लिए धन्यवाद।",
    "broken_streetlights": "स्ट्रीटलाइट खराबी की सूचना के लिए धन्यवाद।",
    "other_civic": "इस नागरिक समस्या की सूचना के लिए धन्यवाद।",
}

_EN_QUESTIONS = {
    "locality": "Which exact locality or landmark is it near (for example MP Nagar or Arera Colony)?",
    "severity": "How severe is it (minor, moderate or urgent)?",
    "photo": "Can you attach a photo or pin the exact spot on the map?",
}

_HI_QUESTIONS = {
    "locality": "यह किस इलाके/लैंडमार्क के पास है (जैसे एमपी नगर या अरेरा कॉलोनी)?",
    "severity": "समस्या कितनी गंभीर है (सामान्य, मध्यम या तत्काल)?",
    "photo": "क्या आप फोटो जोड़ सकते हैं या नक्शे पर सही स्थान चिन्हित कर सकते हैं?",
}


def generate_reply(
    message: str,
    lang: str = "en",
    history: Optional[List[Any]] = None,
) -> Dict[str, Any]:
    """Generate a concise, deterministic, bilingual civic-assistant reply."""
    cleaned = (message or "").strip()
    effective_lang = detect_language(cleaned, lang)
    result = classify(cleaned)
    category = str(result["category"])
    confidence = float(result["confidence"])
    lowered = cleaned.lower()

    if any(word in lowered for word in _GREETINGS) and len(cleaned) < 40:
        reply = (
            "नमस्ते! मैं LocalAI हूँ। मैं Bhopal की नागरिक समस्याएँ दर्ज करने में आपकी मदद कर सकता हूँ।"
            if effective_lang == "hi"
            else "Hello! I'm LocalAI. I can help you report civic issues in Bhopal. What would you like to report?"
        )
        return {"reply": reply, "category": "general", "confidence": 0.0, "actions": []}

    if any(word in lowered for word in _TRACK_WORDS):
        reply = (
            "Dashboard में अपनी BPL ट्रैकिंग ID से स्थानीय स्थिति देख सकते हैं। नगरपालिका लिंक 'Connected' दिखने पर ही बाहरी स्थिति मिलेगी; मैं कोई स्थिति नहीं बना सकता। "
            "कृपया Dashboard में अपनी BPL ट्रैकिंग ID दर्ज करें; वहाँ ही समय-समय पर अपडेट दिखेंगे।"
            if effective_lang == "hi"
            else "You can check local tracking with your BPL tracking ID on the Dashboard. External municipal status appears only when the municipal link indicator says 'Connected'; I won't invent a status. "
            "Please check your BPL tracking ID on the Dashboard, where updates will appear once linked."
        )
        return {"reply": reply, "category": "general", "confidence": 0.0, "actions": ["open_dashboard"]}

    if any(word in lowered for word in _HELP_WORDS) and category == "general":
        reply = (
            "मैं इन श्रेणियों में शिकायत दर्ज करने में मदद करता हूँ: गड्ढे, कचरा, पानी रिसाव, जल निकासी, स्ट्रीटलाइट और अन्य नागरिक समस्याएँ। "
            "कृपया समस्या और नज़दीकी स्थान बताइए।"
            if effective_lang == "hi"
            else "I can help you report: potholes, garbage, water leakage, drainage, broken streetlights and other civic issues. "
            "Tell me the issue and the nearby locality to get started."
        )
        return {"reply": reply, "category": "general", "confidence": 0.0, "actions": []}

    if category != "general":
        questions = _missing_details(cleaned)
        if effective_lang == "hi":
            lines = [_HI_ACK[category]]
            if questions:
                lines.append("कृपया बताएं:")
                lines.extend("- " + _HI_QUESTIONS[key] for key in questions)
            lines.append("आप GIS नक्शे पर स्थान चिन्हित कर सकते हैं या Report Issue फ़ॉर्म भर सकते हैं।")
        else:
            lines = [_EN_ACK[category]]
            if questions:
                lines.append("A few quick details will help:")
                lines.extend("- " + _EN_QUESTIONS[key] for key in questions)
            lines.append("You can pin the exact spot on the GIS map or use the Report Issue form.")
        return {
            "reply": "\n".join(lines),
            "category": category,
            "confidence": confidence,
            "actions": ["open_report_form", "open_gis_map"],
        }

    reply = (
        "मुझे अभी कोई विशेष नागरिक समस्या समझ नहीं आई। कृपया गड्ढे, कचरा, पानी रिसाव, जल निकासी या स्ट्रीटलाइट "
        "से संबंधित समस्या बताइए।"
        if effective_lang == "hi"
        else "I'm not sure which civic issue you mean. Please describe a pothole, garbage, water leakage, "
        "drainage or streetlight problem, or type 'help'."
    )
    return {"reply": reply, "category": "general", "confidence": 0.0, "actions": []}


def find_duplicates(
    title: str,
    description: str,
    lat: float,
    lng: float,
    candidates: List[Dict[str, Any]],
    radius_m: float = 200.0,
    top_k: int = 5,
    threshold: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """Score nearby complaints against a new report and return likely duplicates."""
    cutoff = settings.similarity_threshold if threshold is None else threshold
    report_text = "{} {}".format(title or "", description or "").strip()
    reported_category = str(classify(report_text)["category"])
    matches: List[Dict[str, Any]] = []

    for candidate in candidates or []:
        try:
            candidate_lat = float(candidate.get("lat"))
            candidate_lng = float(candidate.get("lng"))
        except (TypeError, ValueError):
            continue

        distance = haversine_meters(lat, lng, candidate_lat, candidate_lng)
        if distance > radius_m:
            continue

        candidate_text = "{} {}".format(candidate.get("title") or "", candidate.get("description") or "")
        similarity = text_similarity(report_text, candidate_text)
        same_category = reported_category != "general" and candidate.get("category") == reported_category
        distance_factor = 1.0 - (distance / radius_m if radius_m > 0 else 0.0)
        score = round(
            min(1.0, 0.6 * similarity + (0.25 if same_category else 0.0) + 0.15 * max(0.0, distance_factor)),
            3,
        )
        if score < cutoff:
            continue

        matches.append(
            {
                "id": candidate.get("id"),
                "title": candidate.get("title"),
                "category": candidate.get("category"),
                "status": candidate.get("status"),
                "score": score,
                "similarity": similarity,
                "distance_m": round(distance, 1),
                "is_demo": bool(candidate.get("is_demo", False)),
            }
        )

    matches.sort(key=lambda item: item["score"], reverse=True)
    return matches[:top_k]


# Friendly alias matching the plan's ``duplicates()`` wording.
duplicates = find_duplicates
