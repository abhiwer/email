from datetime import datetime, timedelta, timezone
import re
from typing import Any, Dict

import jwt
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_BYTES = 72


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_password_strength(password: str) -> None:
    errors = []
    if len(password) < PASSWORD_MIN_LENGTH:
        errors.append(f"Password must be at least {PASSWORD_MIN_LENGTH} characters")
    if len(password.encode("utf-8")) > PASSWORD_MAX_BYTES:
        errors.append("Password is too long")
    if not re.search(r"[a-z]", password):
        errors.append("Password must include a lowercase letter")
    if not re.search(r"[A-Z]", password):
        errors.append("Password must include an uppercase letter")
    if not re.search(r"\d", password):
        errors.append("Password must include a number")
    if not re.search(r"[^\w\s]", password):
        errors.append("Password must include a symbol")
    if errors:
        raise ValueError("; ".join(errors))


def create_token(user_id: str, secret: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=24)
    payload = {"sub": user_id, "exp": exp}
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_token(token: str, secret: str) -> Dict[str, Any]:
    return jwt.decode(token, secret, algorithms=["HS256"])
