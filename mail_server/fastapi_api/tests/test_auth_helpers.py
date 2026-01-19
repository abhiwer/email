from datetime import datetime, timezone

import pyotp
import pytest

from app.features.auth.router import is_login_rate_limited, verify_totp_code


def test_verify_totp_code_accepts_valid_code():
    secret = pyotp.random_base32()
    code = pyotp.TOTP(secret).now()
    assert verify_totp_code(secret, code) is True


def test_verify_totp_code_rejects_invalid_code():
    secret = pyotp.random_base32()
    assert verify_totp_code(secret, "000000") is False


@pytest.mark.asyncio
async def test_login_rate_limit_trips_after_threshold():
    class DummyConn:
        async def fetchval(self, *_args, **_kwargs):
            return 5

    conn = DummyConn()
    now = datetime.now(timezone.utc)
    assert await is_login_rate_limited(conn, "user@example.com", "127.0.0.1", now) is True


@pytest.mark.asyncio
async def test_login_rate_limit_allows_under_threshold():
    class DummyConn:
        async def fetchval(self, *_args, **_kwargs):
            return 2

    conn = DummyConn()
    now = datetime.now(timezone.utc)
    assert await is_login_rate_limited(conn, "user@example.com", "127.0.0.1", now) is False
