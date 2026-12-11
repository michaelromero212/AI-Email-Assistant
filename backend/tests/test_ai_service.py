import asyncio

import pytest

from services import ai_service
from services.ai_service import AIServiceError, normalize_enrichment, parse_json_response
from tests.conftest import make_graph_email


@pytest.mark.parametrize(
    "raw",
    [
        '{"a": 1}',
        '```json\n{"a": 1}\n```',
        '```\n{"a": 1}\n```',
        'Sure! Here is the JSON:\n{"a": 1}\nHope that helps.',
    ],
)
def test_parse_json_response_handles_common_wrappers(raw):
    assert parse_json_response(raw) == {"a": 1}


@pytest.mark.parametrize("raw", ["", "not json at all", "{broken"])
def test_parse_json_response_returns_none_on_garbage(raw):
    assert parse_json_response(raw) is None


def test_normalize_enrichment_clamps_and_cleans():
    result = normalize_enrichment({
        "id": "x",
        "priority_score": "14",
        "reply_urgency": "URGENT!!",
        "contract_tags": ["TO-12", "", None, 7],
        "project_tags": "not-a-list",
        "needs_reply": "yes",
        "sender_role": "",
        "detected_deadline": "next Friday",
    })
    assert result["priority_score"] == 10
    assert result["reply_urgency"] == "low"
    assert result["contract_tags"] == ["TO-12", "None", "7"]
    assert result["project_tags"] == []
    assert result["needs_reply"] is False
    assert result["sender_role"] == "Unknown"
    assert result["detected_deadline"] is None


def test_normalize_enrichment_keeps_valid_values():
    result = normalize_enrichment({
        "id": "x",
        "priority_score": 8,
        "priority_reason": "From CO",
        "reply_urgency": "High",
        "needs_reply": True,
        "sender_role": "Contracting Officer",
        "detected_deadline": "2026-03-15",
    })
    assert result["priority_score"] == 8
    assert result["reply_urgency"] == "high"
    assert result["needs_reply"] is True
    assert result["detected_deadline"] == "2026-03-15"


def test_enrich_emails_fills_in_emails_the_model_skipped(monkeypatch):
    async def fake_generate(model, system_instruction, contents):
        return '{"enrichments": [{"id": "a", "priority_score": 9, "reply_urgency": "critical"}]}'

    monkeypatch.setattr(ai_service, "_generate_json", fake_generate)
    emails = [make_graph_email("a"), make_graph_email("b")]

    result = asyncio.run(ai_service.enrich_emails(emails))

    assert [r["id"] for r in result] == ["a", "b"]
    assert result[0]["priority_score"] == 9
    assert result[1] == ai_service.default_enrichment("b")


def test_enrich_emails_survives_unparseable_output(monkeypatch):
    async def fake_generate(model, system_instruction, contents):
        return "I'm sorry, I can't do that."

    monkeypatch.setattr(ai_service, "_generate_json", fake_generate)
    result = asyncio.run(ai_service.enrich_emails([make_graph_email("a")]))
    assert result == [ai_service.default_enrichment("a")]


def test_query_emails_drops_invented_citations(monkeypatch):
    async def fake_generate(model, system_instruction, contents):
        return """{
            "summary": "One thing needs attention.",
            "insights": [
                {"point": "Reply to Jane", "source_email_ids": ["a", "made-up"], "confidence": "HIGH"},
                {"source_email_ids": ["a"]}
            ],
            "unverified": ""
        }"""

    monkeypatch.setattr(ai_service, "_generate_json", fake_generate)
    result = asyncio.run(ai_service.query_emails([make_graph_email("a")], "What needs a reply?"))

    assert result["summary"] == "One thing needs attention."
    assert result["insights"] == [
        {"point": "Reply to Jane", "source_email_ids": ["a"], "confidence": "high"}
    ]


def test_missing_api_key_raises_clear_error(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    ai_service._get_client.cache_clear()
    try:
        with pytest.raises(AIServiceError) as exc_info:
            ai_service._get_client()
        assert exc_info.value.status_code == 503
        assert "GEMINI_API_KEY" in exc_info.value.message
    finally:
        ai_service._get_client.cache_clear()


def test_provider_errors_become_readable_messages(monkeypatch):
    from google.genai import errors as genai_errors

    class FakeModels:
        async def generate_content(self, **kwargs):
            raise genai_errors.ClientError(
                402, {"error": {"code": 402, "message": "Your prepayment credits are depleted.", "status": "RESOURCE_EXHAUSTED"}}
            )

    class FakeClient:
        class aio:
            models = FakeModels()

    monkeypatch.setattr(ai_service, "_get_client", lambda: FakeClient())
    with pytest.raises(AIServiceError) as exc_info:
        asyncio.run(ai_service._generate_json("gemini-test", "sys", "hi"))
    assert exc_info.value.message == "Gemini (gemini-test) returned 402: Your prepayment credits are depleted."
    assert exc_info.value.status_code == 502
