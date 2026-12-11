import json
from datetime import datetime, timezone

from routes import demo as demo_routes
from routes import emails as email_routes
from routes import ai as ai_routes
from services.ai_service import AIServiceError, default_enrichment


def test_sample_inbox_is_fictional():
    """Every sample address uses the reserved .example TLD, so no real person is emailed or named."""
    data = json.loads(demo_routes.SAMPLE_FILE.read_text())
    addresses = [m["from_address"] for m in data["inbox"]] + [data["user"]["email"]]
    assert addresses and all(a.endswith(".example") for a in addresses)


def test_demo_mailbox_is_graph_shaped_and_relative_to_now():
    now = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)
    inbox, sent = demo_routes.demo_mailbox(now)

    assert len(inbox) >= 10
    newest = inbox[0]
    assert set(newest) >= {"id", "subject", "body", "from", "receivedDateTime", "conversationId", "bodyPreview"}
    assert newest["receivedDateTime"].startswith("2026-01-15")
    # Sorted newest first
    assert [e["receivedDateTime"] for e in inbox] == sorted((e["receivedDateTime"] for e in inbox), reverse=True)
    assert sent and all(s["conversationId"] for s in sent)


def test_demo_routes_need_no_auth_and_cache_enrichment(client, monkeypatch):
    calls = []

    async def fake_enrich(emails):
        calls.append(len(emails))
        return [{**default_enrichment(e["id"]), "priority_score": 7, "needs_reply": True} for e in emails]

    monkeypatch.setattr(email_routes, "enrich_emails", fake_enrich)
    monkeypatch.setattr(demo_routes, "_enrichment_cache", {})

    first = client.get("/api/demo/emails/enriched")
    second = client.get("/api/demo/emails/enriched")

    assert first.status_code == second.status_code == 200
    body = first.json()
    assert body["count"] >= 10 and body["ai_warning"] is None
    assert any(e["already_replied"] for e in body["emails"])
    assert calls == [body["count"]]  # second request served from cache


def test_demo_does_not_cache_ai_failures(client, monkeypatch):
    async def broken(emails):
        raise AIServiceError("quota exceeded")

    monkeypatch.setattr(email_routes, "enrich_emails", broken)
    monkeypatch.setattr(demo_routes, "_enrichment_cache", {})

    body = client.get("/api/demo/emails/enriched").json()
    assert body["ai_warning"] == "quota exceeded"
    assert demo_routes._enrichment_cache == {}


def test_demo_chat_uses_sample_inbox(client, monkeypatch):
    seen = {}

    async def fake_query(emails, query):
        seen["ids"] = [e["id"] for e in emails]
        return {"summary": "ok", "insights": [], "unverified": ""}

    monkeypatch.setattr(ai_routes, "query_emails", fake_query)
    res = client.post("/api/demo/ai/query", json={"query": "What's urgent?", "top": 5})

    assert res.status_code == 200
    assert len(seen["ids"]) == 5 and all(i.startswith("demo-") for i in seen["ids"])
    assert set(res.json()["email_map"]) == set(seen["ids"])
