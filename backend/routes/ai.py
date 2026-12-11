from fastapi import APIRouter, Depends

from models.schemas import AIQueryRequest
from routes.auth import bearer_token
from services.ai_service import query_emails
from services.graph_service import GraphService, flatten_email

router = APIRouter()

CITATION_FIELDS = ("id", "subject", "from_name", "from_address", "received_datetime", "body_preview")


@router.post("/query")
async def ai_query(body: AIQueryRequest, token: str = Depends(bearer_token)):
    graph = GraphService(token)

    # Fetch fresh emails — never persisted
    emails = await graph.get_emails(top=body.top)
    response = await query_emails(emails, body.query)

    # Lookup map so the UI can render citations
    email_map = {}
    for email in emails:
        flat = flatten_email(email)
        email_map[flat["id"]] = {k: flat[k] for k in CITATION_FIELDS}

    return {
        "response": response,
        "email_map": email_map,
        "emails_analyzed": len(emails),
    }
