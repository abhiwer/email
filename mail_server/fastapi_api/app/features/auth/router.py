import base64
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import pyotp
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers.structs import (
    AttestationConveyancePreference,
    AuthenticationCredential,
    PublicKeyCredentialDescriptor,
    PublicKeyCredentialType,
    RegistrationCredential,
    UserVerificationRequirement,
)

from app.core.security import (
    create_token,
    hash_password,
    normalize_email,
    validate_password_strength,
    verify_password,
)
from app.db import get_pool
from app.features.auth.deps import get_current_user_id
from app.features.auth.schemas import (
    LoginPayload,
    LoginResponse,
    EmailVerificationConfirmPayload,
    EmailVerificationRequestPayload,
    EmailVerificationRequestResponse,
    MfaSetupResponse,
    MfaVerifyPayload,
    PasswordResetConfirmPayload,
    PasswordResetRequestPayload,
    PasswordResetRequestResponse,
    RegisterPayload,
    WebAuthnLoginOptionsPayload,
    WebAuthnLoginVerifyPayload,
    WebAuthnOptionsResponse,
    WebAuthnRegisterVerifyPayload,
)
from app.utils.records import serialize_row

router = APIRouter()


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterPayload,
    pool=Depends(get_pool),
) -> Dict[str, Any]:
    try:
        validate_password_strength(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    password_hash = hash_password(payload.password)
    email = normalize_email(payload.email)

    async with pool.acquire() as conn:
        async with conn.transaction():
            user = await conn.fetchrow(
                "INSERT INTO users (email, password_hash) VALUES ($1, $2) RETURNING *",
                email,
                password_hash,
            )
            await ensure_default_mailboxes(conn, user["id"])

    return serialize_row(user)


@router.post("/login", response_model=LoginResponse)
async def login(
    payload: LoginPayload, request: Request, pool=Depends(get_pool)
) -> LoginResponse:
    client_ip = request.client.host if request.client else "unknown"
    now = datetime.now(timezone.utc)
    email = normalize_email(payload.email)
    async with pool.acquire() as conn:
        if await is_login_rate_limited(conn, email, client_ip, now):
            raise HTTPException(status_code=429, detail="Too many login attempts")

        user = await conn.fetchrow(
            "SELECT * FROM users WHERE email = $1", email
        )

    if not user:
        await record_login_attempt(pool, email, client_ip, now)
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not verify_password(payload.password, user["password_hash"]):
        await record_login_attempt(pool, email, client_ip, now)
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if user["email_verified_at"] is None:
        raise HTTPException(status_code=403, detail="Email not verified")

    if user["mfa_enabled"] and user["mfa_method"] == "webauthn":
        raise HTTPException(status_code=401, detail="WebAuthn required")

    if user["mfa_enabled"] and user["mfa_method"] == "totp":
        if not payload.mfa_code:
            raise HTTPException(status_code=401, detail="MFA required")
        if not verify_totp_code(user["mfa_secret"], payload.mfa_code):
            await record_login_attempt(pool, email, client_ip, now)
            raise HTTPException(status_code=401, detail="Invalid MFA code")

    await clear_login_attempts(pool, email, client_ip)

    token = create_token(str(user["id"]), request.app.state.config.jwt_secret)
    return LoginResponse(token=token)


@router.post("/password-reset/request", response_model=PasswordResetRequestResponse)
async def request_password_reset(
    payload: PasswordResetRequestPayload, pool=Depends(get_pool)
) -> PasswordResetRequestResponse:
    async with pool.acquire() as conn:
        email = normalize_email(payload.email)
        user = await conn.fetchrow("SELECT id FROM users WHERE email = $1", email)
        if not user:
            return PasswordResetRequestResponse(reset_token=None)

        reset_token = secrets.token_urlsafe(32)
        expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        async with conn.transaction():
            await conn.execute(
                """
                DELETE FROM password_reset_tokens
                WHERE user_id = $1 AND used_at IS NULL
                """,
                user["id"],
            )
            await conn.execute(
                """
                INSERT INTO password_reset_tokens (user_id, token, expires_at)
                VALUES ($1, $2, $3)
                """,
                user["id"],
                reset_token,
                expires_at,
            )

    return PasswordResetRequestResponse(reset_token=reset_token)


@router.post("/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
async def confirm_password_reset(
    payload: PasswordResetConfirmPayload, pool=Depends(get_pool)
) -> Response:
    now = datetime.now(timezone.utc)
    try:
        validate_password_strength(payload.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    async with pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                """
                SELECT id, user_id, expires_at, used_at
                FROM password_reset_tokens
                WHERE token = $1
                FOR UPDATE
                """,
                payload.token,
            )
            if not row or row["used_at"] is not None or row["expires_at"] < now:
                raise HTTPException(status_code=400, detail="Invalid or expired token")

            password_hash = hash_password(payload.new_password)
            await conn.execute(
                "UPDATE users SET password_hash = $1 WHERE id = $2",
                password_hash,
                row["user_id"],
            )
            await conn.execute(
                "UPDATE password_reset_tokens SET used_at = $1 WHERE id = $2",
                now,
                row["id"],
            )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/email-verification/request", response_model=EmailVerificationRequestResponse
)
async def request_email_verification(
    payload: EmailVerificationRequestPayload, pool=Depends(get_pool)
) -> EmailVerificationRequestResponse:
    async with pool.acquire() as conn:
        email = normalize_email(payload.email)
        user = await conn.fetchrow(
            "SELECT id, email_verified_at FROM users WHERE email = $1",
            email,
        )
        if not user or user["email_verified_at"] is not None:
            return EmailVerificationRequestResponse(verification_token=None)

        verification_token = secrets.token_urlsafe(32)
        expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
        async with conn.transaction():
            await conn.execute(
                """
                DELETE FROM email_verification_tokens
                WHERE user_id = $1 AND used_at IS NULL
                """,
                user["id"],
            )
            await conn.execute(
                """
                INSERT INTO email_verification_tokens (user_id, token, expires_at)
                VALUES ($1, $2, $3)
                """,
                user["id"],
                verification_token,
                expires_at,
            )

    return EmailVerificationRequestResponse(verification_token=verification_token)


@router.post("/email-verification/confirm", status_code=status.HTTP_204_NO_CONTENT)
async def confirm_email_verification(
    payload: EmailVerificationConfirmPayload, pool=Depends(get_pool)
) -> Response:
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                """
                SELECT id, user_id, expires_at, used_at
                FROM email_verification_tokens
                WHERE token = $1
                FOR UPDATE
                """,
                payload.token,
            )
            if not row or row["used_at"] is not None or row["expires_at"] < now:
                raise HTTPException(status_code=400, detail="Invalid or expired token")

            await conn.execute(
                "UPDATE users SET email_verified_at = $1 WHERE id = $2",
                now,
                row["user_id"],
            )
            await conn.execute(
                "UPDATE email_verification_tokens SET used_at = $1 WHERE id = $2",
                now,
                row["id"],
            )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/mfa/setup", response_model=MfaSetupResponse)
async def mfa_setup(
    user_id=Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> MfaSetupResponse:
    secret = pyotp.random_base32()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE users
            SET mfa_secret = $1, mfa_enabled = FALSE, mfa_method = 'totp'
            WHERE id = $2
            """,
            secret,
            user_id,
        )
        email = await conn.fetchval("SELECT email FROM users WHERE id = $1", user_id)

    issuer = "MailServer"
    otpauth_uri = pyotp.totp.TOTP(secret).provisioning_uri(
        name=email or str(user_id), issuer_name=issuer
    )
    return MfaSetupResponse(secret=secret, otpauth_uri=otpauth_uri)


@router.post("/mfa/enable", status_code=status.HTTP_204_NO_CONTENT)
async def mfa_enable(
    payload: MfaVerifyPayload,
    user_id=Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        secret = await conn.fetchval(
            "SELECT mfa_secret FROM users WHERE id = $1", user_id
        )
        if not verify_totp_code(secret, payload.code):
            raise HTTPException(status_code=400, detail="Invalid MFA code")

        await conn.execute(
            "UPDATE users SET mfa_enabled = TRUE, mfa_method = 'totp' WHERE id = $1",
            user_id,
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/mfa/disable", status_code=status.HTTP_204_NO_CONTENT)
async def mfa_disable(
    payload: MfaVerifyPayload,
    user_id=Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        secret = await conn.fetchval(
            "SELECT mfa_secret FROM users WHERE id = $1", user_id
        )
        if not verify_totp_code(secret, payload.code):
            raise HTTPException(status_code=400, detail="Invalid MFA code")

        await conn.execute(
            "UPDATE users SET mfa_enabled = FALSE WHERE id = $1",
            user_id,
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/webauthn/register/options", response_model=WebAuthnOptionsResponse)
async def webauthn_register_options(
    request: Request,
    user_id=Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> WebAuthnOptionsResponse:
    async with pool.acquire() as conn:
        email = await conn.fetchval("SELECT email FROM users WHERE id = $1", user_id)
        existing = await conn.fetch(
            """
            SELECT credential_id
            FROM webauthn_credentials
            WHERE user_id = $1
            """,
            user_id,
        )

    rp_id = request.app.state.config.webauthn_rp_id
    options = generate_registration_options(
        rp_id=rp_id,
        rp_name=request.app.state.config.webauthn_rp_name,
        user_id=str(user_id).encode("utf-8"),
        user_name=email or str(user_id),
        attestation=AttestationConveyancePreference.NONE,
        exclude_credentials=[
            PublicKeyCredentialDescriptor(
                id=_b64url_decode(row["credential_id"]),
                type=PublicKeyCredentialType.PUBLIC_KEY,
            )
            for row in existing
        ],
    )

    await store_webauthn_challenge(
        pool,
        user_id,
        _b64url_encode(options.challenge),
        "register",
        datetime.now(timezone.utc) + timedelta(minutes=10),
    )

    return WebAuthnOptionsResponse(options=_normalize_options(options))


@router.post("/webauthn/register/verify", status_code=status.HTTP_204_NO_CONTENT)
async def webauthn_register_verify(
    request: Request,
    payload: WebAuthnRegisterVerifyPayload,
    user_id=Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        challenge = await consume_webauthn_challenge(conn, user_id, "register")

    if not challenge:
        raise HTTPException(status_code=400, detail="Missing WebAuthn challenge")

    verification = verify_registration_response(
        credential=RegistrationCredential.model_validate(payload.credential),
        expected_challenge=_b64url_decode(challenge),
        expected_rp_id=request.app.state.config.webauthn_rp_id,
        expected_origin=request.app.state.config.webauthn_origin,
        require_user_verification=True,
    )

    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                """
                INSERT INTO webauthn_credentials
                    (user_id, credential_id, public_key, sign_count, transports)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (credential_id) DO NOTHING
                """,
                user_id,
                _b64url_encode(verification.credential_id),
                _b64url_encode(verification.credential_public_key),
                verification.sign_count,
                payload.credential.get("transports"),
            )
            await conn.execute(
                """
                UPDATE users
                SET mfa_enabled = TRUE, mfa_method = 'webauthn'
                WHERE id = $1
                """,
                user_id,
            )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/webauthn/login/options", response_model=WebAuthnOptionsResponse)
async def webauthn_login_options(
    request: Request,
    payload: WebAuthnLoginOptionsPayload,
    pool=Depends(get_pool),
) -> WebAuthnOptionsResponse:
    client_ip = request.client.host if request.client else "unknown"
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        email = normalize_email(payload.email)
        if await is_login_rate_limited(conn, email, client_ip, now):
            raise HTTPException(status_code=429, detail="Too many login attempts")

        user = await conn.fetchrow("SELECT * FROM users WHERE email = $1", email)

    if not user or not verify_password(payload.password, user["password_hash"]):
        await record_login_attempt(pool, email, client_ip, now)
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if user["email_verified_at"] is None:
        raise HTTPException(status_code=403, detail="Email not verified")

    if not user["mfa_enabled"] or user["mfa_method"] != "webauthn":
        raise HTTPException(status_code=400, detail="WebAuthn not enabled")

    async with pool.acquire() as conn:
        credentials = await conn.fetch(
            """
            SELECT credential_id
            FROM webauthn_credentials
            WHERE user_id = $1
            """,
            user["id"],
        )

    options = generate_authentication_options(
        rp_id=request.app.state.config.webauthn_rp_id,
        allow_credentials=[
            PublicKeyCredentialDescriptor(
                id=_b64url_decode(row["credential_id"]),
                type=PublicKeyCredentialType.PUBLIC_KEY,
            )
            for row in credentials
        ],
        user_verification=UserVerificationRequirement.REQUIRED,
    )

    await store_webauthn_challenge(
        pool,
        user["id"],
        _b64url_encode(options.challenge),
        "login",
        datetime.now(timezone.utc) + timedelta(minutes=5),
    )

    return WebAuthnOptionsResponse(options=_normalize_options(options))


@router.post("/webauthn/login/verify", response_model=LoginResponse)
async def webauthn_login_verify(
    request: Request,
    payload: WebAuthnLoginVerifyPayload,
    pool=Depends(get_pool),
) -> LoginResponse:
    client_ip = request.client.host if request.client else "unknown"
    email = normalize_email(payload.email)
    async with pool.acquire() as conn:
        user = await conn.fetchrow("SELECT * FROM users WHERE email = $1", email)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        if user["email_verified_at"] is None:
            raise HTTPException(status_code=403, detail="Email not verified")

        challenge = await consume_webauthn_challenge(conn, user["id"], "login")
        if not challenge:
            raise HTTPException(status_code=400, detail="Missing WebAuthn challenge")

        credential_id = payload.credential.get("id")
        if not credential_id:
            raise HTTPException(status_code=400, detail="Missing credential id")

        credential_row = await conn.fetchrow(
            """
            SELECT credential_id, public_key, sign_count
            FROM webauthn_credentials
            WHERE user_id = $1 AND credential_id = $2
            """,
            user["id"],
            credential_id,
        )

    if not credential_row:
        raise HTTPException(status_code=400, detail="Unknown credential")

    verification = verify_authentication_response(
        credential=AuthenticationCredential.model_validate(payload.credential),
        expected_challenge=_b64url_decode(challenge),
        expected_rp_id=request.app.state.config.webauthn_rp_id,
        expected_origin=request.app.state.config.webauthn_origin,
        credential_public_key=_b64url_decode(credential_row["public_key"]),
        credential_current_sign_count=credential_row["sign_count"],
        require_user_verification=True,
    )

    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE webauthn_credentials
            SET sign_count = $1
            WHERE user_id = $2 AND credential_id = $3
            """,
            verification.new_sign_count,
            user["id"],
            credential_id,
        )

    await clear_login_attempts(pool, email, client_ip)

    token = create_token(str(user["id"]), request.app.state.config.jwt_secret)
    return LoginResponse(token=token)


@router.post("/webauthn/disable", status_code=status.HTTP_204_NO_CONTENT)
async def webauthn_disable(
    user_id=Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "DELETE FROM webauthn_credentials WHERE user_id = $1", user_id
            )
            await conn.execute(
                "UPDATE users SET mfa_enabled = FALSE WHERE id = $1", user_id
            )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def ensure_default_mailboxes(conn, user_id) -> None:
    for name in ["Inbox", "Sent", "Trash"]:
        await conn.execute(
            """
            INSERT INTO mailboxes (user_id, name)
            VALUES ($1, $2)
            ON CONFLICT (user_id, name) DO NOTHING
            """,
            user_id,
            name,
        )


async def is_login_rate_limited(conn, email: str, ip_address: str, now: datetime) -> bool:
    cutoff = now - timedelta(minutes=15)
    count = await conn.fetchval(
        """
        SELECT COUNT(*)
        FROM login_attempts
        WHERE email = $1 AND ip_address = $2 AND created_at > $3
        """,
        email,
        ip_address,
        cutoff,
    )
    return count >= 5


async def record_login_attempt(pool, email: str, ip_address: str, now: datetime) -> None:
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO login_attempts (email, ip_address, created_at)
            VALUES ($1, $2, $3)
            """,
            email,
            ip_address,
            now,
        )


async def clear_login_attempts(pool, email: str, ip_address: str) -> None:
    async with pool.acquire() as conn:
        await conn.execute(
            "DELETE FROM login_attempts WHERE email = $1 AND ip_address = $2",
            email,
            ip_address,
        )


def verify_totp_code(secret: str | None, code: str) -> bool:
    if not secret:
        return False
    totp = pyotp.TOTP(secret)
    return totp.verify(code, valid_window=1)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def _options_to_dict(options) -> Dict[str, Any]:
    if hasattr(options, "model_dump"):
        return options.model_dump()
    if hasattr(options, "dict"):
        return options.dict()
    return dict(options)


def _normalize_options(options) -> Dict[str, Any]:
    raw = _options_to_dict(options)
    return _convert_bytes(raw)


def _convert_bytes(value: Any) -> Any:
    if isinstance(value, bytes):
        return _b64url_encode(value)
    if isinstance(value, list):
        return [_convert_bytes(item) for item in value]
    if isinstance(value, dict):
        return {key: _convert_bytes(item) for key, item in value.items()}
    return value


async def store_webauthn_challenge(
    pool, user_id, challenge: str, challenge_type: str, expires_at: datetime
) -> None:
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO webauthn_challenges (user_id, challenge, type, expires_at)
            VALUES ($1, $2, $3, $4)
            """,
            user_id,
            challenge,
            challenge_type,
            expires_at,
        )


async def consume_webauthn_challenge(conn, user_id, challenge_type: str) -> str | None:
    now = datetime.now(timezone.utc)
    async with conn.transaction():
        row = await conn.fetchrow(
            """
            SELECT id, challenge, expires_at, used_at
            FROM webauthn_challenges
            WHERE user_id = $1 AND type = $2
            ORDER BY created_at DESC
            LIMIT 1
            FOR UPDATE
            """,
            user_id,
            challenge_type,
        )
        if not row or row["used_at"] is not None or row["expires_at"] < now:
            return None

        await conn.execute(
            "UPDATE webauthn_challenges SET used_at = $1 WHERE id = $2",
            now,
            row["id"],
        )
        return row["challenge"]
