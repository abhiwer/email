import uuid
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from app.core.config import BASE_DIR, AppConfig
from app.db import get_pool
from app.features.auth.deps import get_current_user_id
from app.features.mail.schemas import (
    AttachmentMetadata,
    EmailModel,
    FlagPayload,
    MailboxSummary,
    MailboxUpdatePayload,
    MarkReadPayload,
    OutboundPayload,
    ThreadSummary,
)
from app.utils.records import rows_affected, serialize_row
from app.utils.mime import extract_attachments, extract_preview, get_attachment
from app.utils.storage import storage_root_path
from app.utils.threads import normalize_subject, resolve_thread_id

router = APIRouter(prefix="/api")


@router.get("/mailboxes", response_model=List[MailboxSummary])
async def get_mailboxes(
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    name: Optional[str] = None,
    sort_by: str = "name",
    sort_dir: str = "asc",
) -> List[MailboxSummary]:
    mailbox_sort_map = {
        "name": "m.name",
        "total_count": "total_count",
        "unread_count": "unread_count",
    }
    if sort_by not in mailbox_sort_map:
        raise HTTPException(status_code=400, detail="Invalid sort field")
    if sort_dir not in {"asc", "desc"}:
        raise HTTPException(status_code=400, detail="Invalid sort direction")

    params = [user_id]
    filters = ["m.user_id = $1"]
    if name:
        params.append(f"%{name}%")
        filters.append(f"m.name ILIKE ${len(params)}")

    query = """
        SELECT
            m.id,
            m.user_id,
            m.name,
            COUNT(e.id) AS total_count,
            COUNT(e.id) FILTER (WHERE NOT e.is_read) AS unread_count
        FROM mailboxes m
        LEFT JOIN emails e ON e.mailbox_id = m.id
        WHERE {filters}
        GROUP BY m.id
        ORDER BY {order_by} {order_dir}
        LIMIT ${limit_param} OFFSET ${offset_param}
    """

    params.append(limit)
    limit_param = len(params)
    params.append(offset)
    offset_param = len(params)

    rendered_query = query.format(
        filters=" AND ".join(filters),
        order_by=mailbox_sort_map[sort_by],
        order_dir=sort_dir,
        limit_param=limit_param,
        offset_param=offset_param,
    )

    async with pool.acquire() as conn:
        rows = await conn.fetch(rendered_query, *params)

    return [MailboxSummary(**serialize_row(row)) for row in rows]


@router.patch("/mailboxes/{mailbox_id}", response_model=MailboxSummary)
async def rename_mailbox(
    mailbox_id: uuid.UUID,
    payload: MailboxUpdatePayload,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> MailboxSummary:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            UPDATE mailboxes
            SET name = $1
            WHERE id = $2 AND user_id = $3
            RETURNING id, user_id, name,
                (SELECT COUNT(*) FROM emails WHERE mailbox_id = mailboxes.id) AS total_count,
                (SELECT COUNT(*) FROM emails WHERE mailbox_id = mailboxes.id AND NOT is_read) AS unread_count
            """,
            payload.name,
            mailbox_id,
            user_id,
        )

    if not row:
        raise HTTPException(status_code=404, detail="Mailbox not found")

    return MailboxSummary(**serialize_row(row))


@router.delete("/mailboxes/{mailbox_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_mailbox(
    mailbox_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        result = await conn.execute(
            "DELETE FROM mailboxes WHERE id = $1 AND user_id = $2",
            mailbox_id,
            user_id,
        )

    if rows_affected(result) == 0:
        raise HTTPException(status_code=404, detail="Mailbox not found")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/mailboxes/{mailbox_id}/emails", response_model=List[EmailModel])
async def get_emails(
    mailbox_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    is_read: Optional[bool] = None,
    is_flagged: Optional[bool] = None,
    label: Optional[str] = None,
    sender: Optional[str] = None,
    subject: Optional[str] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
) -> List[EmailModel]:
    email_sort_map = {
        "created_at": "created_at",
        "subject": "subject",
        "sender": "sender",
        "is_read": "is_read",
    }
    if sort_by not in email_sort_map:
        raise HTTPException(status_code=400, detail="Invalid sort field")
    if sort_dir not in {"asc", "desc"}:
        raise HTTPException(status_code=400, detail="Invalid sort direction")

    async with pool.acquire() as conn:
        mailbox = await conn.fetchrow(
            "SELECT * FROM mailboxes WHERE id = $1 AND user_id = $2",
            mailbox_id,
            user_id,
        )
        if not mailbox:
            raise HTTPException(status_code=404, detail="Mailbox not found")

        params = [mailbox_id]
        mailbox_param = 1
        filters = [f"mailbox_id = ${mailbox_param}"]
        if is_read is not None:
            params.append(is_read)
            filters.append(f"is_read = ${len(params)}")
        if is_flagged is not None:
            params.append(is_flagged)
            filters.append(f"is_flagged = ${len(params)}")
        if sender:
            params.append(f"%{sender}%")
            filters.append(f"sender ILIKE ${len(params)}")
        if subject:
            params.append(f"%{subject}%")
            filters.append(f"subject ILIKE ${len(params)}")

        label_join = ""
        if label:
            params.append(user_id)
            user_param = len(params)
            params.append(label)
            label_param = len(params)
            label_join = f"""
                AND id IN (
                    SELECT el.email_id
                    FROM email_labels el
                    JOIN labels l ON l.id = el.label_id
                    WHERE l.user_id = ${user_param} AND l.name = ${label_param}
                )
            """

        params.append(limit)
        limit_param = len(params)
        params.append(offset)
        offset_param = len(params)

        query = f"""
            SELECT * FROM emails
            WHERE {" AND ".join(filters)} {label_join}
            ORDER BY {email_sort_map[sort_by]} {sort_dir}
            LIMIT ${limit_param} OFFSET ${offset_param}
        """
        rows = await conn.fetch(query, *params)

        email_ids = [row["id"] for row in rows]
        label_rows = []
        if email_ids:
            label_rows = await conn.fetch(
                """
                SELECT el.email_id, l.name
                FROM email_labels el
                JOIN labels l ON l.id = el.label_id
                WHERE el.email_id = ANY($1::uuid[])
                """,
                email_ids,
            )

    label_map = {}
    for row in label_rows:
        label_map.setdefault(row["email_id"], []).append(row["name"])

    results = []
    for row in rows:
        data = serialize_row(row)
        storage_path = resolve_storage_path(data["storage_path"])
        try:
            contents = storage_path.read_bytes()
            data["preview"] = extract_preview(contents)
        except OSError:
            data["preview"] = None
        data["labels"] = label_map.get(row["id"], [])
        results.append(EmailModel(**data))

    return results


@router.get("/mailboxes/{mailbox_id}/threads", response_model=List[ThreadSummary])
async def list_threads(
    mailbox_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> List[ThreadSummary]:
    async with pool.acquire() as conn:
        mailbox = await conn.fetchrow(
            "SELECT * FROM mailboxes WHERE id = $1 AND user_id = $2",
            mailbox_id,
            user_id,
        )
        if not mailbox:
            raise HTTPException(status_code=404, detail="Mailbox not found")

        rows = await conn.fetch(
            """
            SELECT
                e.thread_id,
                e.mailbox_id,
                MAX(e.created_at) AS latest_at,
                COUNT(*) AS message_count,
                COUNT(*) FILTER (WHERE NOT e.is_read) AS unread_count,
                (SELECT e2.id FROM emails e2 WHERE e2.thread_id = e.thread_id
                    ORDER BY e2.created_at DESC LIMIT 1) AS latest_email_id,
                (SELECT e2.subject FROM emails e2 WHERE e2.thread_id = e.thread_id
                    ORDER BY e2.created_at DESC LIMIT 1) AS subject
            FROM emails e
            WHERE e.mailbox_id = $1
            GROUP BY e.thread_id, e.mailbox_id
            ORDER BY latest_at DESC
            LIMIT $2 OFFSET $3
            """,
            mailbox_id,
            limit,
            offset,
        )

    return [ThreadSummary(**serialize_row(row)) for row in rows]


@router.get("/threads/{thread_id}/emails", response_model=List[EmailModel])
async def list_thread_emails(
    thread_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> List[EmailModel]:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT e.*
            FROM emails e
            JOIN mailboxes m ON m.id = e.mailbox_id
            WHERE e.thread_id = $1 AND m.user_id = $2
            ORDER BY e.created_at ASC
            """,
            thread_id,
            user_id,
        )

    results = []
    for row in rows:
        data = serialize_row(row)
        storage_path = resolve_storage_path(data["storage_path"])
        try:
            contents = storage_path.read_bytes()
            data["preview"] = extract_preview(contents)
        except OSError:
            data["preview"] = None
        results.append(EmailModel(**data))

    return results


@router.get("/emails/{email_id}", response_model=EmailModel)
async def get_email(
    email_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> EmailModel:
    async with pool.acquire() as conn:
        row = await fetch_email_row(conn, email_id, user_id)

    if not row:
        raise HTTPException(status_code=404, detail="Email not found")

    return EmailModel(**serialize_row(row))


@router.get("/emails/{email_id}/raw")
async def get_email_raw(
    email_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        row = await fetch_email_row(conn, email_id, user_id)

    if not row:
        raise HTTPException(status_code=404, detail="Email not found")

    storage_path = resolve_storage_path(row["storage_path"])

    try:
        contents = storage_path.read_bytes()
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read email: {exc}") from exc

    return Response(content=contents, media_type="message/rfc822")


@router.get("/emails/{email_id}/attachments", response_model=List[AttachmentMetadata])
async def list_attachments(
    email_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> List[AttachmentMetadata]:
    async with pool.acquire() as conn:
        row = await fetch_email_row(conn, email_id, user_id)

    if not row:
        raise HTTPException(status_code=404, detail="Email not found")

    storage_path = resolve_storage_path(row["storage_path"])
    try:
        contents = storage_path.read_bytes()
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read email: {exc}") from exc

    attachments = extract_attachments(contents)
    return [AttachmentMetadata(**meta) for meta in attachments]


@router.get("/emails/{email_id}/attachments/{attachment_id}")
async def download_attachment(
    email_id: uuid.UUID,
    attachment_id: int,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        row = await fetch_email_row(conn, email_id, user_id)

    if not row:
        raise HTTPException(status_code=404, detail="Email not found")

    storage_path = resolve_storage_path(row["storage_path"])
    try:
        contents = storage_path.read_bytes()
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read email: {exc}") from exc

    try:
        meta, payload = get_attachment(contents, attachment_id)
    except IndexError as exc:
        raise HTTPException(status_code=404, detail="Attachment not found") from exc

    filename = meta["filename"]
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return Response(content=payload, media_type=meta["content_type"], headers=headers)


@router.post("/emails/{email_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_email_read(
    email_id: uuid.UUID,
    payload: MarkReadPayload,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        result = await conn.execute(
            """
            UPDATE emails
            SET is_read = $1
            WHERE id = $2
            AND mailbox_id IN (SELECT id FROM mailboxes WHERE user_id = $3)
            """,
            payload.is_read,
            email_id,
            user_id,
        )

    if rows_affected(result) == 0:
        raise HTTPException(status_code=404, detail="Email not found")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/emails/{email_id}/flag", status_code=status.HTTP_204_NO_CONTENT)
async def flag_email(
    email_id: uuid.UUID,
    payload: FlagPayload,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        result = await conn.execute(
            """
            UPDATE emails
            SET is_flagged = $1
            WHERE id = $2
            AND mailbox_id IN (SELECT id FROM mailboxes WHERE user_id = $3)
            """,
            payload.is_flagged,
            email_id,
            user_id,
        )

    if rows_affected(result) == 0:
        raise HTTPException(status_code=404, detail="Email not found")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/emails/{email_id}/trash", status_code=status.HTTP_204_NO_CONTENT)
async def move_email_to_trash(
    email_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        trash_id = await get_mailbox_id_by_name(conn, user_id, "Trash")
        result = await conn.execute(
            """
            UPDATE emails
            SET mailbox_id = $1
            WHERE id = $2
            AND mailbox_id IN (SELECT id FROM mailboxes WHERE user_id = $3)
            """,
            trash_id,
            email_id,
            user_id,
        )

    if rows_affected(result) == 0:
        raise HTTPException(status_code=404, detail="Email not found")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/outbound", status_code=status.HTTP_202_ACCEPTED)
async def submit_outbound(
    payload: OutboundPayload,
    request: Request,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    if not payload.to:
        raise HTTPException(status_code=400, detail="Recipients cannot be empty")

    config: AppConfig = request.app.state.config

    async with pool.acquire() as conn:
        user_email = await conn.fetchval("SELECT email FROM users WHERE id = $1", user_id)
        sender = payload.from_ or user_email or f"no-reply@{config.domain}"
        subject = payload.subject or ""
        subject_normalized = normalize_subject(subject)
        date_header = format_datetime(datetime.now(timezone.utc))
        raw_email = (
            f"From: {sender}\r\n"
            f"To: {', '.join(payload.to)}\r\n"
            f"Subject: {subject}\r\n"
            f"Date: {date_header}\r\n\r\n"
            f"{payload.body}"
        ).encode("utf-8")

        filename = f"{uuid.uuid4()}.eml"
        storage_dir = storage_root_path(config) / "sent"
        storage_dir.mkdir(parents=True, exist_ok=True)
        storage_path = storage_dir / filename
        try:
            storage_path.write_bytes(raw_email)
        except OSError as exc:
            raise HTTPException(status_code=500, detail=f"Failed to write email: {exc}") from exc

        sent_mailbox_id = await get_mailbox_id_by_name(conn, user_id, "Sent")
        thread_id = await resolve_thread_id(conn, user_id, subject_normalized)

        async with conn.transaction():
            await conn.execute(
                """
                INSERT INTO emails (
                    mailbox_id, sender, recipients, subject, subject_normalized,
                    thread_id, storage_path, is_read
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, TRUE)
                """,
                sent_mailbox_id,
                sender,
                payload.to,
                subject,
                subject_normalized,
                thread_id,
                str(storage_path),
            )
            await conn.execute(
                """
                INSERT INTO outbound_queue (user_id, sender, recipients, raw_email, status)
                VALUES ($1, $2, $3, $4, 'queued')
                """,
                user_id,
                sender,
                payload.to,
                raw_email,
            )

    return Response(status_code=status.HTTP_202_ACCEPTED)


async def fetch_email_row(conn, email_id: uuid.UUID, user_id: uuid.UUID):
    return await conn.fetchrow(
        """
        SELECT e.*
        FROM emails e
        JOIN mailboxes m ON e.mailbox_id = m.id
        WHERE e.id = $1 AND m.user_id = $2
        """,
        email_id,
        user_id,
    )


def resolve_storage_path(storage_path: str) -> Path:
    path = Path(storage_path)
    if not path.is_absolute():
        path = (BASE_DIR / path).resolve()
    return path


async def get_mailbox_id_by_name(conn, user_id: uuid.UUID, name: str) -> uuid.UUID:
    row = await conn.fetchrow(
        "SELECT * FROM mailboxes WHERE user_id = $1 AND name = $2", user_id, name
    )
    if not row:
        raise HTTPException(status_code=404, detail=f"Mailbox {name} not found")

    return row["id"]
