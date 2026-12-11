import logging
import os

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv()

from routes import ai, demo, emails  # noqa: E402  (routes read env at import time)
from services.ai_service import AIServiceError  # noqa: E402

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))

APP_NAME = "AI-Email-Assistant"
APP_VERSION = "1.2.0"

app = FastAPI(
    title=f"{APP_NAME} API",
    description="AI-powered email triage for Microsoft 365 / Outlook",
    version=APP_VERSION,
)

# Comma-separated list of allowed frontend origins
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(emails.router, prefix="/api/emails", tags=["emails"])
app.include_router(ai.router, prefix="/api/ai", tags=["ai"])

# Demo mode: sample inbox, no sign-in. Turn off for internet-facing deployments.
DEMO_ENABLED = os.getenv("ENABLE_DEMO", "true").strip().lower() in ("1", "true", "yes")
if DEMO_ENABLED:
    app.include_router(demo.router, prefix="/api/demo", tags=["demo"])


@app.exception_handler(httpx.HTTPStatusError)
async def graph_error_handler(request: Request, exc: httpx.HTTPStatusError):
    status = exc.response.status_code
    if status in (401, 403):
        detail = "Your Microsoft session expired or is missing mail permissions. Please sign in again."
        return JSONResponse(status_code=status, content={"detail": detail})
    if status == 429:
        return JSONResponse(
            status_code=429,
            content={"detail": "Microsoft Graph is rate limiting requests. Try again in a minute."},
        )
    return JSONResponse(
        status_code=502,
        content={"detail": f"Microsoft Graph returned an error ({status})."},
    )


@app.exception_handler(httpx.RequestError)
async def graph_unreachable_handler(request: Request, exc: httpx.RequestError):
    return JSONResponse(status_code=504, content={"detail": "Could not reach Microsoft Graph."})


@app.exception_handler(AIServiceError)
async def ai_error_handler(request: Request, exc: AIServiceError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    return {
        "status": "ok",
        "service": APP_NAME,
        "version": APP_VERSION,
        "ai_configured": bool(os.getenv("GEMINI_API_KEY")),
        "demo_enabled": DEMO_ENABLED,
    }
