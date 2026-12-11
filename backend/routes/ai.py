from typing import List

from fastapi import APIRouter, Depends

from models.schemas import AIQueryRequest
from routes.auth import bearer_token
from services.ai_service import query_emails
from services.graph_service import GraphService, flatten_email

router = APIRouter()

CITATION_FIELDS = ("id", "subject", "from_name", "from_address", "received_datetime", "body_preview")


async def answer_query(emails: List[dict], query: str) -> dict:
    """Ask the AI about these emails and attach a lookup map for rendering citations."""
    response = await query_emails(emails, query)

    email_map = {}
    for email in emails:
        flat = flatten_email(email)
        email_map[flat["id"]] = {k: flat[k] for k in CITATION_FIELDS}

    return {
        "response": response,
        "email_map": email_map,
        "emails_analyzed": len(emails),
    }


@router.post("/query")
async def ai_query(body: AIQueryRequest, token: str = Depends(bearer_token)):
    # Fetch fresh emails — never persisted
    emails = await GraphService(token).get_emails(top=body.top)
    return await answer_query(emails, body.query)
