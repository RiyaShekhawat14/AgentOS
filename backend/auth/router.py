import ipaddress
import os

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.db.session import get_db
from backend.db.models import User
from backend.auth.security import hash_password, verify_password, create_token, revoke_token
from backend.auth.deps import bearer, get_current_user
from backend.auth.store import store

router = APIRouter(prefix="/auth", tags=["auth"])

# Brute-force protection: too many wrong passwords block further tries for a while.
FAIL_WINDOW = int(os.getenv("LOGIN_FAIL_WINDOW_SECONDS", "900"))
MAX_FAILS_PER_EMAIL = int(os.getenv("LOGIN_MAX_FAILS_PER_EMAIL", "5"))
MAX_FAILS_PER_IP = int(os.getenv("LOGIN_MAX_FAILS_PER_IP", "20"))


def _client_ip(request: Request) -> str | None:
    """The caller's address for the per-address limit, or None when it is not known.

    Calls that come through the frontend's /api forward arrive from the frontend container,
    so that address is shared by every user. Counting it would let one person's mistakes
    block everybody, so private addresses only count when a proxy names the real caller.
    """
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    host = request.client.host if request.client else ""
    try:
        return host if not ipaddress.ip_address(host).is_private else None
    except ValueError:
        return None


def _too_many(key: str, limit: int) -> None:
    if store.get(key) >= limit:
        wait = store.ttl(key)
        raise HTTPException(429, f"Too many failed attempts. Try again in {wait} seconds.",
                            headers={"Retry-After": str(wait)})

class RegisterIn(BaseModel):
    email: EmailStr
    name: str
    password: str

class LoginIn(BaseModel):
    email: EmailStr
    password: str

@router.post("/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if len(body.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")
    if db.scalar(select(User).where(User.email == body.email)):
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(email=body.email, name=body.name,
                password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return {"token": create_token(user.id),
            "user": {"id": user.id, "email": user.email, "name": user.name}}

@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    email_key = f"login-fail:email:{body.email.lower()}"
    ip = _client_ip(request)
    ip_key = f"login-fail:ip:{ip}" if ip else None
    _too_many(email_key, MAX_FAILS_PER_EMAIL)
    if ip_key:
        _too_many(ip_key, MAX_FAILS_PER_IP)
    user = db.scalar(select(User).where(User.email == body.email))
    if not user or not user.password_hash or not verify_password(body.password, user.password_hash):
        store.incr(email_key, FAIL_WINDOW)
        if ip_key:
            store.incr(ip_key, FAIL_WINDOW)
        raise HTTPException(status_code=401, detail="Wrong email or password")
    store.delete(email_key)
    return {"token": create_token(user.id),
            "user": {"id": user.id, "email": user.email, "name": user.name}}

@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "name": user.name}


@router.post("/logout")
def logout(creds: HTTPAuthorizationCredentials | None = Depends(bearer)):
    """Ends this login on the server too, so a copied token stops working."""
    if creds is not None:
        revoke_token(creds.credentials)
    return {"ok": True}