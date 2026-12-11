from typing import List, Optional

from pydantic import BaseModel, Field


class AIQueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top: int = Field(default=20, ge=1, le=50)


class EnrichedEmail(BaseModel):
    id: str
    subject: str
    from_name: str
    from_address: str
    received_datetime: str
    body_preview: str
    body_content: str
    is_read: bool
    importance: str
    # Enrichment fields
    priority_score: Optional[int] = None         # 1–10
    priority_reason: Optional[str] = None
    contract_tags: List[str] = []
    project_tags: List[str] = []
    needs_reply: bool = False
    reply_urgency: str = "low"                   # low | medium | high | critical
    sender_role: Optional[str] = None            # e.g. "Contracting Officer"
    detected_deadline: Optional[str] = None      # ISO date string if found


class EnrichmentResult(BaseModel):
    id: str
    priority_score: int
    priority_reason: str
    contract_tags: List[str]
    project_tags: List[str]
    needs_reply: bool
    reply_urgency: str
    sender_role: str
    detected_deadline: Optional[str] = None
