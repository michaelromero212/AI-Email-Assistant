"""
Demo mode: the full app experience on a fictional sample inbox.

No Microsoft sign-in is needed. Emails come from demo/sample_inbox.json and are
analyzed by the same Gemini enrichment and chat code as real mail. Disable with
ENABLE_DEMO=false (recommended for any internet-facing deployment, since these
routes are unauthenticated and call the AI provider).
"""
import json
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Query

from models.schemas import AIQueryRequest
from routes.ai import answer_query
from routes.emails import build_enriched_response, enrich_safely

router = APIRouter()

SAMPLE_FILE = Path(__file__).resolve().parent.parent / "demo" / "sample_inbox.json"

# Enrichment of the sample inbox is deterministic, so cache it per process to
# keep the demo fast and avoid re-billing the AI provider on every refresh.
_enrichment_cache: Dict[int, List[dict]] = {}


@lru_cache(maxsize=1)
def _sample() -> dict:
    return json.loads(SAMPLE_FILE.read_text())


def _to_text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def demo_mailbox(now: Optional[datetime] = None) -> Tuple[List[dict], List[dict]]:
    """Build Graph-shaped inbox and sent-items lists, with times relative to now."""
    now = now or datetime.now(timezone.utc)
    inbox = []
    for m in _sample()["inbox"]:
        received = now - timedelta(hours=m["hours_ago"])
        inbox.append({
            "id": m["id"],
            "subject": m["subject"],
            "bodyPreview": _to_text(m["body_html"])[:255],
            "body": {"contentType": "html", "content": m["body_html"]},
            "from": {"emailAddress": {"name": m["from_name"], "address": m["from_address"]}},
            "receivedDateTime": received.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "isRead": m["is_read"],
            "importance": m["importance"],
            "conversationId": m["conversation_id"],
            "hasAttachments": m["has_attachments"],
        })
    inbox.sort(key=lambda e: e["receivedDateTime"], reverse=True)
    sent = [
        {"id": f"demo-sent-{i}", "conversationId": conv}
        for i, conv in enumerate(_sample()["sent_conversation_ids"])
    ]
    return inbox, sent


@router.get("/profile")
async def demo_profile():
    return _sample()["user"]


@router.get("/emails/enriched")
async def demo_enriched(top: int = Query(default=20, ge=1, le=50)):
    inbox, sent = demo_mailbox()
    inbox = inbox[:top]

    enrichments = _enrichment_cache.get(top)
    ai_warning = None
    if enrichments is None:
        enrichments, ai_warning = await enrich_safely(inbox)
        if ai_warning is None:
            _enrichment_cache[top] = enrichments

    return build_enriched_response(inbox, sent, enrichments, ai_warning)


@router.post("/ai/query")
async def demo_query(body: AIQueryRequest):
    inbox, _ = demo_mailbox()
    return await answer_query(inbox[: body.top], body.query)
