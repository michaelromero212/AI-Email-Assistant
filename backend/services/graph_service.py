import os
from typing import List, Optional

import httpx

# Standard M365 Commercial by default.
# GCC High tenants: set GRAPH_BASE_URL=https://graph.microsoft.us/v1.0 in backend/.env
GRAPH_BASE = os.getenv("GRAPH_BASE_URL", "https://graph.microsoft.com/v1.0").rstrip("/")

EMAIL_SELECT_FIELDS = (
    "id,subject,bodyPreview,body,from,receivedDateTime,"
    "isRead,importance,conversationId,hasAttachments"
)

REQUEST_TIMEOUT = 15.0


def flatten_email(email: dict) -> dict:
    """Flatten a Graph API message object into the shape the frontend uses."""
    sender = (email.get("from") or {}).get("emailAddress") or {}
    return {
        "id": email.get("id"),
        "subject": email.get("subject") or "(No Subject)",
        "from_name": sender.get("name") or "Unknown",
        "from_address": sender.get("address") or "",
        "received_datetime": email.get("receivedDateTime") or "",
        "body_preview": email.get("bodyPreview") or "",
        "body_content": (email.get("body") or {}).get("content") or "",
        "is_read": email.get("isRead", False),
        "importance": email.get("importance") or "normal",
        "conversation_id": email.get("conversationId") or "",
        "has_attachments": email.get("hasAttachments", False),
    }


class GraphService:
    def __init__(self, access_token: str):
        self.headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

    async def _get(self, url: str, params: dict) -> List[dict]:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            res = await client.get(url, headers=self.headers, params=params)
            res.raise_for_status()
            return res.json().get("value", [])

    async def get_emails(
        self,
        top: int = 20,
        folder: str = "inbox",
        search: Optional[str] = None,
        filter_query: Optional[str] = None,
    ) -> List[dict]:
        params = {
            "$select": EMAIL_SELECT_FIELDS,
            "$top": top,
        }
        # Graph does not allow $orderby together with $search
        if search:
            params["$search"] = f'"{search}"'
        else:
            params["$orderby"] = "receivedDateTime desc"
        if filter_query:
            params["$filter"] = filter_query

        return await self._get(f"{GRAPH_BASE}/me/mailFolders/{folder}/messages", params)

    async def get_sent_items(self, top: int = 50) -> List[dict]:
        """Used to detect which received emails have been replied to."""
        params = {
            "$select": "id,subject,conversationId,sentDateTime",
            "$top": top,
            "$orderby": "sentDateTime desc",
        }
        return await self._get(f"{GRAPH_BASE}/me/mailFolders/sentitems/messages", params)
