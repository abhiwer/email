import re
import uuid
from typing import Optional

import asyncpg


_PREFIX_RE = re.compile(r"^((re|fw|fwd):\s*)+", re.IGNORECASE)


def normalize_subject(subject: Optional[str]) -> str:
    if not subject:
        return ""
    return _PREFIX_RE.sub("", subject).strip().lower()


async def resolve_thread_id(
    conn: asyncpg.Connection, user_id: uuid.UUID, subject_normalized: str
) -> uuid.UUID:
    if not subject_normalized:
        return uuid.uuid4()

    thread_id = await conn.fetchval(
        """
        SELECT e.thread_id
        FROM emails e
        JOIN mailboxes m ON m.id = e.mailbox_id
        WHERE m.user_id = $1 AND e.subject_normalized = $2
        ORDER BY e.created_at DESC
        LIMIT 1
        """,
        user_id,
        subject_normalized,
    )
    return thread_id or uuid.uuid4()
