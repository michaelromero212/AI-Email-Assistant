import pytest
from fastapi.testclient import TestClient

from services.graph_service import GraphService

AUTH = {"Authorization": "Bearer test-token"}


def make_graph_email(email_id: str, subject: str = "Hello", conversation_id: str = "conv-1", **extra) -> dict:
    """A message shaped like a Microsoft Graph API response."""
    return {
        "id": email_id,
        "subject": subject,
        "bodyPreview": "Preview text",
        "body": {"contentType": "html", "content": "<p>Body text</p>"},
        "from": {"emailAddress": {"name": "Jane Client", "address": "jane@client.example"}},
        "receivedDateTime": "2026-01-01T12:00:00Z",
        "isRead": False,
        "importance": "normal",
        "conversationId": conversation_id,
        "hasAttachments": False,
        **extra,
    }


@pytest.fixture
def client():
    from main import app

    return TestClient(app)


@pytest.fixture
def fake_graph(monkeypatch):
    """Replace Graph calls with canned inbox / sent items."""
    state = {
        "inbox": [make_graph_email("a", "Invoice INV-100 overdue", "conv-a"), make_graph_email("b", "Lunch?", "conv-b")],
        "sent": [{"id": "s1", "conversationId": "conv-b"}],
    }

    async def get_emails(self, top=20, folder="inbox", search=None, filter_query=None):
        return state["inbox"][:top]

    async def get_sent_items(self, top=50):
        return state["sent"]

    monkeypatch.setattr(GraphService, "get_emails", get_emails)
    monkeypatch.setattr(GraphService, "get_sent_items", get_sent_items)
    return state
