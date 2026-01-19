import uuid
from typing import Optional

from fastapi import Header, HTTPException, Request

from app.core.security import decode_token


def get_current_user_id(
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> uuid.UUID:
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(status_code=401, detail="Invalid Authorization header")

    token = parts[1]
    try:
        payload = decode_token(token, request.app.state.config.jwt_secret)
    except Exception as exc:  # pragma: no cover - PyJWT raises multiple exception types
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token")

    try:
        return uuid.UUID(str(user_id))
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid token subject") from exc
