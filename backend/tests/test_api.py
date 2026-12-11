import httpx

from routes import ai as ai_routes
from routes import emails as email_routes
from services.ai_service import AIServiceError, default_enrichment
from services.graph_service import GraphService
from tests.conftest import AUTH


def test_health_get_and_head(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["service"] == "AI-Email-Assistant"
    assert client.head("/health").status_code == 200


def test_endpoints_require_bearer_token(client):
    assert client.get("/api/emails/enriched").status_code == 401
    assert client.get("/api/emails/enriched", headers={"Authorization": "Basic abc"}).status_code == 401
    assert client.post("/api/ai/query", json={"query": "hi"}).status_code == 401


def test_enriched_merges_ai_output_and_reply_status(client, fake_graph, monkeypatch):
    async def fake_enrich(emails):
        return [
            {**default_enrichment("a"), "priority_score": 9, "needs_reply": True, "reference_tags": ["INV-100"]},
            {**default_enrichment("b"), "needs_reply": True},
        ]

    monkeypatch.setattr(email_routes, "enrich_emails", fake_enrich)
    res = client.get("/api/emails/enriched", headers=AUTH)

    assert res.status_code == 200
    body = res.json()
    assert body["count"] == 2
    assert body["ai_warning"] is None
    a, b = body["emails"]
    assert a["priority_score"] == 9 and a["reference_tags"] == ["INV-100"]
    assert a["needs_reply"] is True and a["already_replied"] is False
    # "b" is in a conversation the user already replied to
    assert b["already_replied"] is True and b["needs_reply"] is False
    assert a["from_name"] == "Jane Client" and a["hours_since_received"] > 0


def test_enriched_still_returns_emails_when_ai_is_down(client, fake_graph, monkeypatch):
    async def broken_enrich(emails):
        raise AIServiceError("GEMINI_API_KEY is not set.", status_code=503)

    monkeypatch.setattr(email_routes, "enrich_emails", broken_enrich)
    res = client.get("/api/emails/enriched", headers=AUTH)

    assert res.status_code == 200
    body = res.json()
    assert body["count"] == 2
    assert "GEMINI_API_KEY" in body["ai_warning"]
    assert body["emails"][0]["priority_reason"] == "AI analysis unavailable"


def test_expired_graph_token_returns_401_with_message(client, monkeypatch):
    async def expired(self, **kwargs):
        request = httpx.Request("GET", "https://graph.microsoft.com/v1.0/me/messages")
        raise httpx.HTTPStatusError("401", request=request, response=httpx.Response(401, request=request))

    monkeypatch.setattr(GraphService, "get_emails", expired)
    res = client.get("/api/emails/", headers=AUTH)
    assert res.status_code == 401
    assert "sign in again" in res.json()["detail"]


def test_ai_query_validates_input(client):
    assert client.post("/api/ai/query", json={"query": ""}, headers=AUTH).status_code == 422
    assert client.post("/api/ai/query", json={"query": "hi", "top": 500}, headers=AUTH).status_code == 422


def test_ai_query_returns_citation_map(client, fake_graph, monkeypatch):
    async def fake_query(emails, query):
        return {"summary": "ok", "insights": [], "unverified": ""}

    monkeypatch.setattr(ai_routes, "query_emails", fake_query)
    res = client.post("/api/ai/query", json={"query": "summarize"}, headers=AUTH)

    assert res.status_code == 200
    body = res.json()
    assert body["emails_analyzed"] == 2
    assert set(body["email_map"]["a"]) == {
        "id", "subject", "from_name", "from_address", "received_datetime", "body_preview",
    }


def test_ai_errors_map_to_clean_responses(client, fake_graph, monkeypatch):
    async def broken_query(emails, query):
        raise AIServiceError("AI request to gemini-x failed: 404 model not found")

    monkeypatch.setattr(ai_routes, "query_emails", broken_query)
    res = client.post("/api/ai/query", json={"query": "summarize"}, headers=AUTH)
    assert res.status_code == 502
    assert "gemini-x" in res.json()["detail"]
