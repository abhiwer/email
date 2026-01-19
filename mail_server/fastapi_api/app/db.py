from pathlib import Path

import asyncpg
from fastapi import HTTPException, Request

from app.core.config import BASE_DIR


async def run_migrations(conn: asyncpg.Connection) -> None:
    migrations_dir = BASE_DIR / "migrations"
    if not migrations_dir.exists():
        return
    await conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            name TEXT PRIMARY KEY,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    rows = await conn.fetch("SELECT name FROM schema_migrations")
    applied = {row["name"] for row in rows}
    if not applied:
        existing_tables = await conn.fetchval(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name <> 'schema_migrations'
            """
        )
        if existing_tables:
            for migration in sorted(migrations_dir.glob("*.sql")):
                await conn.execute(
                    "INSERT INTO schema_migrations (name) VALUES ($1)",
                    migration.name,
                )
            return

    for migration in sorted(migrations_dir.glob("*.sql")):
        name = migration.name
        if name in applied:
            continue
        sql = migration.read_text(encoding="utf-8")
        if not sql.strip():
            await conn.execute(
                "INSERT INTO schema_migrations (name) VALUES ($1)", name
            )
            continue
        async with conn.transaction():
            await conn.execute(sql)
            await conn.execute(
                "INSERT INTO schema_migrations (name) VALUES ($1)", name
            )


async def get_pool(request: Request) -> asyncpg.Pool:
    pool = getattr(request.app.state, "db_pool", None)
    if pool is None:
        raise HTTPException(status_code=500, detail="Database pool not available")
    return pool
