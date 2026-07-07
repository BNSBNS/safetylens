"""User-account auth: register / login / logout / me.

Login issues a JWT and stores it in an HttpOnly cookie. The first user to register
becomes the admin (who can edit central config)."""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from ..db import get_session
from ..models import User
from ..ratelimit import limiter
from ..security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from ..settings import get_settings

_settings = get_settings()
router = APIRouter(prefix="/api/auth", tags=["auth"])


class Credentials(BaseModel):
    # Validate the username format (length + safe charset). Password policy is kept
    # lenient for the POC — enforce length/complexity in a real deployment.
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.\-]+$")
    password: str


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=_settings.cookie_name,
        value=token,
        httponly=True,
        secure=_settings.cookie_secure,
        samesite="lax",
        max_age=_settings.access_token_expire_minutes * 60,
        path="/",
    )


def _public(user: User) -> dict:
    return {"id": user.id, "username": user.username, "is_admin": user.is_admin}


@router.post("/register")
@limiter.limit("5/minute")
def register(request: Request, creds: Credentials, response: Response, session: Session = Depends(get_session)):
    if not _settings.allow_registration:
        raise HTTPException(status_code=403, detail="Registration is disabled")
    if session.exec(select(User).where(User.username == creds.username)).first():
        raise HTTPException(status_code=409, detail="Username already taken")
    is_first = session.exec(select(User)).first() is None
    user = User(
        username=creds.username,
        hashed_password=hash_password(creds.password),
        is_admin=is_first,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    _set_session_cookie(response, create_access_token(user))
    return _public(user)


@router.post("/login")
@limiter.limit("10/minute")  # brute-force mitigation
def login(request: Request, creds: Credentials, response: Response, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.username == creds.username)).first()
    if not user or not verify_password(creds.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    _set_session_cookie(response, create_access_token(user))
    return _public(user)


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(_settings.cookie_name, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return _public(user)
