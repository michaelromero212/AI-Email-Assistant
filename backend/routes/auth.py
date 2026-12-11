from typing import Optional

from fastapi import Header, HTTPException


def bearer_token(authorization: Optional[str] = Header(None)) -> str:
    """FastAPI dependency: extract the Microsoft access token from the request."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    return token
