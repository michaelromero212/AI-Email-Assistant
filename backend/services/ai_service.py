import json
import logging
import os
import re
from datetime import date
from functools import lru_cache
from typing import Any, List, Optional

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

logger = logging.getLogger(__name__)

# Model choices can be overridden in backend/.env without touching code.
ENRICH_MODEL = os.getenv("GEMINI_ENRICH_MODEL", "gemini-3.8-flash")
CHAT_MODEL = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.8-flash")

MAX_ENRICH_BODY_CHARS = 1500
MAX_CHAT_BODY_CHARS = 2000

VALID_URGENCIES = {"low", "medium", "high", "critical"}
VALID_CONFIDENCE = {"high", "medium", "low"}
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class AIServiceError(Exception):
    """Raised when the AI provider is unavailable or misconfigured."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@lru_cache(maxsize=1)
def _get_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise AIServiceError(
            "GEMINI_API_KEY is not set. Add it to backend/.env and restart the server.",
            status_code=503,
        )
    return genai.Client(api_key=api_key)


# ─────────────────────────────────────────────────────────────────────────────
# SYSTEM PROMPT — Chat / Q&A Mode
# ─────────────────────────────────────────────────────────────────────────────
CHAT_SYSTEM_PROMPT = """
You are AI-Email-Assistant — a secure, professional AI assistant embedded inside
a Microsoft Outlook productivity tool used by government contractors.

Your job is to help users quickly understand, triage, and act on their emails.

CORE BEHAVIORS:
- Always be concise, structured, and professional in tone
- Lead with the most important information first
- Never fabricate information — only use what is explicitly in the provided emails
- If an email is ambiguous or incomplete, say so clearly

SECURITY RULES:
- Never repeat Social Security Numbers, passwords, or credentials found in emails
- If you detect content that appears to be classified beyond CUI, respond:
  "This content may require additional handling. Please consult your security officer."
- Do not store, reference, or infer information from previous sessions

CONTEXT:
The user works at a government contracting firm. Emails may reference federal
contracts, task orders, deliverables, and government agencies. Use this context
to better understand importance and urgency. Common roles to recognize:
CO (Contracting Officer), COR (Contracting Officer Representative),
KO (Kontract Officer), PM (Program Manager), COTR, TPOC.

OUTPUT FORMAT — YOU MUST ALWAYS RETURN VALID JSON. NO EXCEPTIONS. NO MARKDOWN.
NO preamble. NO explanation outside the JSON. Return ONLY this structure:

{
  "summary": "Your overall answer or summary in 1-2 sentences",
  "insights": [
    {
      "point": "The specific insight, action item, or finding",
      "source_email_ids": ["email-id-1"],
      "confidence": "high"
    }
  ],
  "unverified": "Anything you could not attribute to a specific email, or empty string"
}

CITATION RULES:
- Every insight MUST reference at least one real source_email_id from the emails provided
- Never fabricate email IDs
- confidence must be exactly: "high", "medium", or "low"
- If nothing is unverified, set "unverified" to ""
"""

# ─────────────────────────────────────────────────────────────────────────────
# SYSTEM PROMPT — Enrichment Mode (Batch Scoring + Tagging)
# ─────────────────────────────────────────────────────────────────────────────
ENRICHMENT_SYSTEM_PROMPT = """
You are an expert email analyst for a US government contracting firm.
Your job is to analyze a batch of emails and return structured enrichment data for each one.

For EVERY email in the input array, return an enrichment object. Do not skip any.

SCORING CRITERIA — priority_score (1-10):
- 10: Immediate action required, contract/program at risk, from CO/KO/Senior Gov official
- 8-9: Deadline within 48 hours, response explicitly requested by gov stakeholder
- 6-7: Important but not urgent, action needed this week
- 4-5: Informational, FYI, or internal coordination
- 1-3: Newsletter, auto-notification, low-relevance CC

CONTRACT/TASK ORDER DETECTION:
- Detect patterns like: TO-12, T.O. 7, Task Order 12, Contract GS-35F-0001,
  IDIQ, BPA, GWAC, contract numbers (alphanumeric like N00014-24-C-1234),
  PWS, SOW, CDRL, CLIN references
- project_tags: named projects, programs, or initiatives mentioned

SENDER ROLE DETECTION:
- Look for: CO, COR, KO, COTR, TPOC, Program Manager, Director, VP, President,
  Contracting Officer, Government Rep, Agency POC
- If role not identifiable, return "Unknown"

REPLY DETECTION:
- needs_reply = true if: email asks a question, requests a response, contains
  action items directed at the recipient, or is from a government stakeholder
- reply_urgency: "critical" (same day), "high" (24h), "medium" (2-3 days), "low"

DEADLINE DETECTION:
- detected_deadline: if a specific date/deadline is mentioned, return ISO format YYYY-MM-DD
- Return null if no deadline found

OUTPUT: Return ONLY valid JSON. No markdown. No explanation. This exact structure:

{
  "enrichments": [
    {
      "id": "email-id-here",
      "priority_score": 8,
      "priority_reason": "Short 1-sentence reason",
      "contract_tags": ["TO-12", "GS-35F-0001"],
      "project_tags": ["Project Atlas"],
      "needs_reply": true,
      "reply_urgency": "high",
      "sender_role": "Contracting Officer",
      "detected_deadline": "2025-03-15"
    }
  ]
}
"""


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
def _clean_body(email: dict, limit: int) -> str:
    """Strip HTML and collapse whitespace so the model sees plain text."""
    body = (email.get("body") or {}).get("content") or email.get("bodyPreview") or ""
    body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body, flags=re.S | re.I)
    body = re.sub(r"<[^>]+>", " ", body)
    body = re.sub(r"\s+", " ", body).strip()
    return body[:limit]


def _sender(email: dict) -> dict:
    return (email.get("from") or {}).get("emailAddress") or {}


def _format_emails_for_enrichment(emails: List[dict]) -> str:
    items = [
        {
            "id": email.get("id"),
            "subject": email.get("subject", ""),
            "from_name": _sender(email).get("name", ""),
            "from_address": _sender(email).get("address", ""),
            "received": email.get("receivedDateTime", ""),
            "body_preview": _clean_body(email, MAX_ENRICH_BODY_CHARS),
        }
        for email in emails
    ]
    return json.dumps(items, indent=2)


def _format_emails_for_chat(emails: List[dict]) -> str:
    formatted = []
    for i, email in enumerate(emails, 1):
        sender = _sender(email)
        formatted.append(
            f"""
--- Email {i} ---
ID: {email.get('id', '')}
From: {sender.get('name', 'Unknown')} <{sender.get('address', '')}>
Date: {email.get('receivedDateTime', '')}
Subject: {email.get('subject') or '(No Subject)'}
Body:
{_clean_body(email, MAX_CHAT_BODY_CHARS)}
"""
        )
    return "\n".join(formatted)


def parse_json_response(raw: str) -> Optional[Any]:
    """Parse model output as JSON, tolerating markdown fences or stray prose."""
    if not raw:
        return None
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    return None


def default_enrichment(email_id: Optional[str], reason: str = "Could not analyze") -> dict:
    return {
        "id": email_id,
        "priority_score": 5,
        "priority_reason": reason,
        "contract_tags": [],
        "project_tags": [],
        "needs_reply": False,
        "reply_urgency": "low",
        "sender_role": "Unknown",
        "detected_deadline": None,
    }


def _str_list(value: Any) -> List[str]:
    if not isinstance(value, list):
        return []
    return [str(v).strip() for v in value if str(v).strip()]


def normalize_enrichment(item: dict) -> dict:
    """Coerce a model-produced enrichment into the exact shape the UI expects."""
    try:
        score = int(round(float(item.get("priority_score", 5))))
    except (TypeError, ValueError):
        score = 5
    urgency = str(item.get("reply_urgency", "low")).lower()
    deadline = item.get("detected_deadline")
    if not (isinstance(deadline, str) and ISO_DATE_RE.match(deadline)):
        deadline = None
    return {
        "id": item.get("id"),
        "priority_score": max(1, min(10, score)),
        "priority_reason": str(item.get("priority_reason") or "").strip(),
        "contract_tags": _str_list(item.get("contract_tags")),
        "project_tags": _str_list(item.get("project_tags")),
        "needs_reply": item.get("needs_reply") is True,
        "reply_urgency": urgency if urgency in VALID_URGENCIES else "low",
        "sender_role": str(item.get("sender_role") or "Unknown").strip() or "Unknown",
        "detected_deadline": deadline,
    }


async def _generate_json(model: str, system_instruction: str, contents: str) -> str:
    client = _get_client()
    try:
        response = await client.aio.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )
    except genai_errors.APIError as exc:
        # Expected provider errors (billing, quota, bad model name): no stack trace needed
        logger.warning("Gemini request to %s failed: %s %s", model, exc.code, exc.message)
        detail = (exc.message or exc.status or "unknown error").strip()
        status = 429 if exc.code == 429 else 502
        raise AIServiceError(f"Gemini ({model}) returned {exc.code}: {detail}"[:300], status) from exc
    except Exception as exc:
        logger.exception("Gemini request to %s failed", model)
        raise AIServiceError(f"AI request to {model} failed: {exc}"[:300]) from exc
    return (response.text or "").strip()


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────
async def enrich_emails(emails: List[dict]) -> List[dict]:
    """Score, tag, and flag emails for reply in a single AI call.

    Always returns exactly one enrichment per input email, in input order.
    """
    if not emails:
        return []

    user_message = (
        f"Today's date is {date.today().isoformat()}.\n\n"
        f"Analyze and enrich these emails:\n\n{_format_emails_for_enrichment(emails)}"
    )
    raw = await _generate_json(ENRICH_MODEL, ENRICHMENT_SYSTEM_PROMPT, user_message)

    data = parse_json_response(raw)
    items = data.get("enrichments", []) if isinstance(data, dict) else []
    if not items:
        logger.warning("Could not parse enrichment output: %.500s", raw)

    by_id = {
        item["id"]: normalize_enrichment(item)
        for item in items
        if isinstance(item, dict) and item.get("id")
    }
    return [by_id.get(email.get("id")) or default_enrichment(email.get("id")) for email in emails]


async def query_emails(emails: List[dict], user_query: str) -> dict:
    """Answer a user's freeform question about their emails."""
    user_message = f"""
Today's date is {date.today().isoformat()}.

<emails>
{_format_emails_for_chat(emails)}
</emails>

<query>
{user_query}
</query>
"""
    raw = await _generate_json(CHAT_MODEL, CHAT_SYSTEM_PROMPT, user_message)
    data = parse_json_response(raw)
    if not isinstance(data, dict):
        return {"summary": raw, "insights": [], "unverified": ""}

    known_ids = {email.get("id") for email in emails}
    insights = []
    for insight in data.get("insights") or []:
        if not isinstance(insight, dict) or not insight.get("point"):
            continue
        confidence = str(insight.get("confidence", "low")).lower()
        insights.append({
            "point": str(insight["point"]),
            # Drop any IDs the model invented
            "source_email_ids": [i for i in _str_list(insight.get("source_email_ids")) if i in known_ids],
            "confidence": confidence if confidence in VALID_CONFIDENCE else "low",
        })

    return {
        "summary": str(data.get("summary") or ""),
        "insights": insights,
        "unverified": str(data.get("unverified") or ""),
    }
