from pathlib import Path

import asyncpg
from fastapi import HTTPException, Request

from app.core.config import BASE_DIR


async def run_migrations(conn: asyncpg.Connection) -> None:
    migrations_dir = BASE_DIR / "migrations"
    if not migrations_dir.exists():
        return

    for migration in sorted(migrations_dir.glob("*.sql")):
        sql = migration.read_text(encoding="utf-8")
        if sql.strip():
            await conn.execute(sql)


async def get_pool(request: Request) -> asyncpg.Pool:
    pool = getattr(request.app.state, "db_pool", None)
    if pool is None:
        raise HTTPException(status_code=500, detail="Database pool not available")
    return pool
