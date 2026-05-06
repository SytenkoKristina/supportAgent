from typing import List

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=3000)


class SourceChunk(BaseModel):
    source: str
    score: float
    text: str


class AskResponse(BaseModel):
    answer: str
    confidence: float
    used_context: bool
    escalation_required: bool
    sources: List[SourceChunk]


class ChatSendRequest(BaseModel):
    question: str = Field(min_length=3, max_length=3000)
    conversation_id: int | None = None
    require_operator_approval: bool = False


class ChatMessage(BaseModel):
    id: int
    role: str
    content: str
    confidence: float | None = None


class ChatSendResponse(BaseModel):
    conversation_id: int
    status: str
    answer: str
    confidence: float
    draft_message_id: int | None = None
