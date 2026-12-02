"""Pydantic schemas for LocalAI chat, classification and duplicate checks."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ChatHistoryItem(BaseModel):
    role: Literal["user", "ai", "model"]
    text: str = Field(..., min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    lang: Literal["en", "hi"] = "en"
    history: List[ChatHistoryItem] = Field(default_factory=list, max_length=30)


class ChatResponse(BaseModel):
    reply: str
    model: str
    lang: Literal["en", "hi"]
    source: str = "local"
    category: Optional[str] = None
    confidence: Optional[float] = None
    actions: List[str] = Field(default_factory=list)


class ClassifyRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)


class ClassifyResponse(BaseModel):
    category: str
    confidence: float
    source: str


class DuplicatesRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1, max_length=5000)
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    radius_m: float = Field(default=200.0, gt=0, le=5000)


class DuplicatesResponse(BaseModel):
    matches: List[Dict[str, Any]] = Field(default_factory=list)


class AIStatusResponse(BaseModel):
    gemini: bool
    local_nlp: bool
    sentence_transformers: bool
    model: str
