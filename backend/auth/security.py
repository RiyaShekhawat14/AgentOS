import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt

from backend.auth.store import store

ALGORITHM = "HS256"
EXPIRE_HOURS = float(os.getenv("JWT_EXPIRE_HOURS", "24"))

# Values that come from examples or old defaults. Using them would let anyone make a valid token.
_PLACEHOLDERS = {"", "dev-secret-change-me", "change-this-to-a-long-random-string"}


def _load_secret() -> str:
    secret = os.getenv("JWT_SECRET", "").strip()
    if secret in _PLACEHOLDERS or len(secret) < 32:
        print("WARNING: JWT_SECRET is missing, a placeholder or shorter than 32 characters. "
              "Using a random secret for this run, so everyone is logged out when the backend restarts. "
              "Set JWT_SECRET in .env (for example: python -c \"import secrets; print(secrets.token_urlsafe(48))\").")
        return secrets.token_urlsafe(48)
    return secret


SECRET = _load_secret()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode()[:72], hashed.encode())


def create_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=EXPIRE_HOURS),
               "jti": uuid.uuid4().hex}
    return jwt.encode(payload, SECRET, algorithm=ALGORITHM)


def _claims(token: str) -> dict | None:
    try:
        return jwt.decode(token, SECRET, algorithms=[ALGORITHM], leeway=10,
                          options={"require": ["sub", "exp", "iat", "jti"]})
    except jwt.PyJWTError:
        return None


def decode_token(token: str) -> int | None:
    """The user id in a valid, unexpired, not logged-out token, else None."""
    claims = _claims(token)
    if claims is None or store.get(f"revoked:{claims['jti']}"):
        return None
    try:
        return int(claims["sub"])
    except (TypeError, ValueError):
        return None


def revoke_token(token: str) -> None:
    """Log out: the token stops working now instead of when it expires."""
    claims = _claims(token)
    if claims is None:
        return
    seconds_left = int(claims["exp"] - datetime.now(timezone.utc).timestamp())
    if seconds_left > 0:
        store.set(f"revoked:{claims['jti']}", 1, seconds_left + 10)
