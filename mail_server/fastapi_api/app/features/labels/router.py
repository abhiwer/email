import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.db import get_pool
from app.features.auth.deps import get_current_user_id
from app.utils.records import rows_affected, serialize_row

from .schemas import LabelCreatePayload, LabelModel, LabelUpdatePayload

router = APIRouter(prefix="/api/labels")


@router.get("", response_model=List[LabelModel])
async def list_labels(
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> List[LabelModel]:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM labels WHERE user_id = $1 ORDER BY name",
            user_id,
        )

    return [LabelModel(**serialize_row(row)) for row in rows]


@router.post("", response_model=LabelModel, status_code=status.HTTP_201_CREATED)
async def create_label(
    payload: LabelCreatePayload,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> LabelModel:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO labels (user_id, name, color)
            VALUES ($1, $2, $3)
            RETURNING *
            """,
            user_id,
            payload.name,
            payload.color,
        )

    return LabelModel(**serialize_row(row))


@router.patch("/{label_id}", response_model=LabelModel)
async def update_label(
    label_id: uuid.UUID,
    payload: LabelUpdatePayload,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> LabelModel:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            UPDATE labels
            SET name = COALESCE($1, name),
                color = COALESCE($2, color)
            WHERE id = $3 AND user_id = $4
            RETURNING *
            """,
            payload.name,
            payload.color,
            label_id,
            user_id,
        )

    if not row:
        raise HTTPException(status_code=404, detail="Label not found")

    return LabelModel(**serialize_row(row))


@router.delete("/{label_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_label(
    label_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        result = await conn.execute(
            "DELETE FROM labels WHERE id = $1 AND user_id = $2",
            label_id,
            user_id,
        )

    if rows_affected(result) == 0:
        raise HTTPException(status_code=404, detail="Label not found")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{label_id}/emails/{email_id}", status_code=status.HTTP_204_NO_CONTENT)
async def add_label_to_email(
    label_id: uuid.UUID,
    email_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        email = await conn.fetchrow(
            """
            SELECT e.id
            FROM emails e
            JOIN mailboxes m ON e.mailbox_id = m.id
            WHERE e.id = $1 AND m.user_id = $2
            """,
            email_id,
            user_id,
        )
        if not email:
            raise HTTPException(status_code=404, detail="Email not found")

        label = await conn.fetchrow(
            "SELECT id FROM labels WHERE id = $1 AND user_id = $2",
            label_id,
            user_id,
        )
        if not label:
            raise HTTPException(status_code=404, detail="Label not found")

        await conn.execute(
            """
            INSERT INTO email_labels (email_id, label_id)
            VALUES ($1, $2)
            ON CONFLICT DO NOTHING
            """,
            email_id,
            label_id,
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{label_id}/emails/{email_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_label_from_email(
    label_id: uuid.UUID,
    email_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> Response:
    async with pool.acquire() as conn:
        result = await conn.execute(
            """
            DELETE FROM email_labels
            WHERE email_id = $1
              AND label_id = $2
              AND label_id IN (SELECT id FROM labels WHERE user_id = $3)
            """,
            email_id,
            label_id,
            user_id,
        )

    if rows_affected(result) == 0:
        raise HTTPException(status_code=404, detail="Label not found")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/emails/{email_id}", response_model=List[LabelModel])
async def list_labels_for_email(
    email_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    pool=Depends(get_pool),
) -> List[LabelModel]:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT l.*
            FROM labels l
            JOIN email_labels el ON el.label_id = l.id
            JOIN emails e ON e.id = el.email_id
            JOIN mailboxes m ON m.id = e.mailbox_id
            WHERE e.id = $1 AND m.user_id = $2
            ORDER BY l.name
            """,
            email_id,
            user_id,
        )

    return [LabelModel(**serialize_row(row)) for row in rows]
