import asyncio
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from fastapi import APIRouter, Depends, Query

from routes.auth import bearer_token
from services.ai_service import AIServiceError, default_enrichment, enrich_emails
from services.graph_service import GraphService, flatten_email

router = APIRouter()


def _hours_since(iso_timestamp: str, now: datetime) -> float:
    try:
        received = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return 0.0
    return max((now - received).total_seconds() / 3600, 0.0)


async def enrich_safely(inbox_emails: List[dict]) -> Tuple[List[dict], Optional[str]]:
    """Run AI enrichment; on provider failure fall back to neutral defaults plus a warning."""
    try:
        return await enrich_emails(inbox_emails), None
    except AIServiceError as exc:
        fallback = [default_enrichment(e.get("id"), reason="AI analysis unavailable") for e in inbox_emails]
        return fallback, exc.message


def build_enriched_response(
    inbox_emails: List[dict],
    sent_emails: List[dict],
    enrichments: List[dict],
    ai_warning: Optional[str],
) -> dict:
    """Merge Graph messages, AI enrichments, and reply status into the API response."""
    replied_conversation_ids = {
        e.get("conversationId") for e in sent_emails if e.get("conversationId")
    }
    enrichment_map = {e["id"]: e for e in enrichments}

    now = datetime.now(timezone.utc)
    combined = []
    for email in inbox_emails:
        enrichment = enrichment_map.get(email.get("id")) or default_enrichment(email.get("id"))
        already_replied = email.get("conversationId") in replied_conversation_ids

        combined.append({
            **flatten_email(email),
            **{k: v for k, v in enrichment.items() if k != "id"},
            "needs_reply": enrichment["needs_reply"] and not already_replied,
            "already_replied": already_replied,
            "hours_since_received": round(_hours_since(email.get("receivedDateTime", ""), now), 1),
        })

    return {
        "emails": combined,
        "count": len(combined),
        "enriched_at": now.isoformat(),
        "ai_warning": ai_warning,
    }


@router.get("/")
async def get_emails(
    top: int = Query(default=20, ge=1, le=50),
    folder: str = "inbox",
    search: Optional[str] = None,
    token: str = Depends(bearer_token),
):
    graph = GraphService(token)
    raw_emails = await graph.get_emails(top=top, folder=folder, search=search)
    return {
        "emails": [flatten_email(e) for e in raw_emails],
        "count": len(raw_emails),
    }


@router.get("/enriched")
async def get_enriched_emails(
    top: int = Query(default=20, ge=1, le=50),
    token: str = Depends(bearer_token),
):
    """
    Fetch emails from inbox AND enrich them with:
    - Priority score (1-10)
    - Reference tags (invoices, tickets, orders) and project tags
    - Reply-needed flag + urgency
    - Sender role detection
    - Deadline detection
    Also cross-references sent items to mark emails already replied to.

    If the AI provider fails, emails are still returned (with neutral defaults)
    and `ai_warning` explains why.
    """
    graph = GraphService(token)
    inbox_emails, sent_emails = await asyncio.gather(
        graph.get_emails(top=top, folder="inbox"),
        graph.get_sent_items(top=50),
    )
    enrichments, ai_warning = await enrich_safely(inbox_emails)
    return build_enriched_response(inbox_emails, sent_emails, enrichments, ai_warning)
