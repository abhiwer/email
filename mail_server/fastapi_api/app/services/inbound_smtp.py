import asyncio
import uuid
from email import message_from_bytes
from pathlib import Path
from typing import List

import asyncpg
from aiosmtpd.controller import Controller

from app.core.config import AppConfig, load_config
from app.db import run_migrations
from app.utils.storage import storage_root_path
from app.utils.threads import normalize_subject, resolve_thread_id


class MailHandler:
    def __init__(self, config: AppConfig) -> None:
        self.pool: asyncpg.Pool | None = None
        self.config = config

    async def _ensure_pool(self) -> asyncpg.Pool:
        if self.pool is None:
            self.pool = await asyncpg.create_pool(
                dsn=self.config.database_url, min_size=1, max_size=10
            )
            async with self.pool.acquire() as conn:
                await run_migrations(conn)
        return self.pool

    async def handle_DATA(self, server, session, envelope):  # noqa: N802
        sender = envelope.mail_from or ""
        recipients: List[str] = list(envelope.rcpt_tos or [])
        raw_bytes: bytes = envelope.original_content or envelope.content or b""

        message = message_from_bytes(raw_bytes)
        subject = message.get("Subject")
        subject_normalized = normalize_subject(subject)
        normalized_recipients = [recipient.strip("<>") for recipient in recipients]

        if not recipients:
            return "550 No recipients"

        stored_any = False
        pool = await self._ensure_pool()
        async with pool.acquire() as conn:
            for normalized in normalized_recipients:
                user_id = await conn.fetchval(
                    "SELECT id FROM users WHERE email = $1", normalized
                )
                if not user_id:
                    continue

                mailbox_id = await get_mailbox_id_by_name(conn, user_id, "Inbox")
                storage_path = await store_email(raw_bytes, self.config, "inbox")
                thread_id = await resolve_thread_id(conn, user_id, subject_normalized)

                await conn.execute(
                    """
                    INSERT INTO emails (
                        mailbox_id, sender, recipients, subject, subject_normalized,
                        thread_id, storage_path, is_read
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, FALSE)
                    """,
                    mailbox_id,
                    sender,
                    normalized_recipients,
                    subject,
                    subject_normalized,
                    thread_id,
                    str(storage_path),
                )
                stored_any = True

        if not stored_any:
            return "550 No local recipients"
        return "250 Message accepted"


async def store_email(raw_bytes: bytes, config: AppConfig, folder: str) -> Path:
    storage_dir = storage_root_path(config) / folder
    storage_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4()}.eml"
    storage_path = storage_dir / filename
    storage_path.write_bytes(raw_bytes)
    return storage_path


async def get_mailbox_id_by_name(
    conn: asyncpg.Connection, user_id: uuid.UUID, name: str
) -> uuid.UUID:
    row = await conn.fetchrow(
        "SELECT * FROM mailboxes WHERE user_id = $1 AND name = $2", user_id, name
    )
    if row:
        return row["id"]

    row = await conn.fetchrow(
        "INSERT INTO mailboxes (user_id, name) VALUES ($1, $2) RETURNING *",
        user_id,
        name,
    )
    return row["id"]


async def main() -> None:
    config = load_config()
    handler = MailHandler(config)
    controller = Controller(handler, hostname="0.0.0.0", port=config.smtp_port)
    controller.start()

    try:
        await asyncio.Event().wait()
    finally:
        controller.stop()
        if handler.pool is not None:
            await handler.pool.close()


if __name__ == "__main__":
    asyncio.run(main())
