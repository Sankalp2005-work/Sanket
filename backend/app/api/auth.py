"""Officer sign-in with an email address and a password (see app/core/officer_auth.py).

- ``GET  /auth/options``  what the sign-in screen offers (and the demo officer, on demo servers)
- ``POST /auth/login``    email + password -> session token, sent afterwards as ``X-Officer-Key``
"""

import logging

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.core.access import named_officer_keys, officer_key_configured
from app.core.config import get_settings
from app.core.officer_auth import accounts, authenticate, demo_account, issue_token

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=256)


@router.get("/options")
def sign_in_options() -> dict:
    s = get_settings()
    demo = demo_account()
    return {
        "password_login": bool(accounts()),
        "key_login": bool(s.officer_access_key.strip() or named_officer_keys()),
        "sign_in_required": officer_key_configured(),
        "demo_account": (
            {"email": demo.email, "password": demo.secret, "name": demo.name}
            if demo and s.demo_officer_hint else None
        ),
    }


@router.post("/login")
def login(body: LoginRequest) -> dict:
    account = authenticate(body.email, body.password)
    if account is None:
        logger.info("Officer sign-in refused (wrong email or password)")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is not correct.")
    token, expires = issue_token(account)
    logger.info("Officer signed in: %s", account.name)
    return {"token": token, "expires_at": expires, "officer": account.name, "email": account.email,
            "demo": account.demo}
