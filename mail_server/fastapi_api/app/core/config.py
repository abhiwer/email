import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[3]
ENV_PATH = BASE_DIR / ".env"


@dataclass(frozen=True)
class AppConfig:
    database_url: str
    smtp_port: int
    web_api_port: int
    imap_port: int
    domain: str
    storage_root: str
    jwt_secret: str
    outbound_smtp_host: str
    outbound_smtp_port: int
    outbound_smtp_username: Optional[str]
    outbound_smtp_password: Optional[str]
    outbound_smtp_tls: bool
    outbound_mode: str
    outbound_helo_domain: str
    outbound_starttls: bool
    webauthn_rp_id: str
    webauthn_rp_name: str
    webauthn_origin: str


def load_config() -> AppConfig:
    load_dotenv(ENV_PATH)
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL must be set")

    smtp_port = int(os.getenv("SMTP_PORT", "2525"))
    web_api_port = int(os.getenv("WEB_API_PORT", "8000"))
    imap_port = int(os.getenv("IMAP_PORT", "8143"))
    domain = os.getenv("DOMAIN", "localhost")
    storage_root = os.getenv("STORAGE_ROOT", "./maildir")
    jwt_secret = os.getenv("JWT_SECRET")
    if not jwt_secret:
        raise RuntimeError("JWT_SECRET must be set")
    outbound_smtp_host = os.getenv("OUTBOUND_SMTP_HOST", "localhost")
    outbound_smtp_port = int(os.getenv("OUTBOUND_SMTP_PORT", "2525"))
    outbound_smtp_username = os.getenv("OUTBOUND_SMTP_USERNAME") or None
    outbound_smtp_password = os.getenv("OUTBOUND_SMTP_PASSWORD") or None
    outbound_smtp_tls = os.getenv("OUTBOUND_SMTP_TLS", "false").lower() == "true"
    outbound_mode = os.getenv("OUTBOUND_MODE", "relay").lower()
    outbound_helo_domain = os.getenv("OUTBOUND_HELO_DOMAIN", domain)
    outbound_starttls = os.getenv("OUTBOUND_STARTTLS", "true").lower() == "true"
    webauthn_rp_id = os.getenv("WEBAUTHN_RP_ID", domain)
    webauthn_rp_name = os.getenv("WEBAUTHN_RP_NAME", "MailServer")
    webauthn_origin = os.getenv("WEBAUTHN_ORIGIN", "http://localhost:5173")

    return AppConfig(
        database_url=database_url,
        smtp_port=smtp_port,
        web_api_port=web_api_port,
        imap_port=imap_port,
        domain=domain,
        storage_root=storage_root,
        jwt_secret=jwt_secret,
        outbound_smtp_host=outbound_smtp_host,
        outbound_smtp_port=outbound_smtp_port,
        outbound_smtp_username=outbound_smtp_username,
        outbound_smtp_password=outbound_smtp_password,
        outbound_smtp_tls=outbound_smtp_tls,
        outbound_mode=outbound_mode,
        outbound_helo_domain=outbound_helo_domain,
        outbound_starttls=outbound_starttls,
        webauthn_rp_id=webauthn_rp_id,
        webauthn_rp_name=webauthn_rp_name,
        webauthn_origin=webauthn_origin,
    )
