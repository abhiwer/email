import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import asyncpg
from aiosmtplib import SMTP
import dns.exception
import dns.resolver

from app.core.config import AppConfig, load_config
from app.db import run_migrations


def group_recipients_by_domain(recipients: List[str]) -> Dict[str, List[str]]:
    grouped: Dict[str, List[str]] = {}
    for recipient in recipients:
        if "@" not in recipient:
            continue
        _, domain = recipient.rsplit("@", 1)
        domain = domain.strip().lower()
        if not domain:
            continue
        grouped.setdefault(domain, []).append(recipient)
    return grouped


def resolve_mx_hosts(domain: str) -> List[str]:
    try:
        answers = dns.resolver.resolve(domain, "MX")
    except (dns.exception.DNSException, ValueError):
        return [domain]
    records: List[Tuple[int, str]] = []
    for answer in answers:
        try:
            records.append((int(answer.preference), str(answer.exchange).rstrip(".")))
        except Exception:
            continue
    if not records:
        return [domain]
    return [host for _, host in sorted(records, key=lambda item: item[0])]


async def send_via_relay(
    config: AppConfig, sender: str, recipients: List[str], raw_email: bytes
) -> None:
    smtp = SMTP(
        hostname=config.outbound_smtp_host,
        port=config.outbound_smtp_port,
        use_tls=config.outbound_smtp_tls,
    )
    await smtp.connect()
    try:
        await smtp.ehlo(config.outbound_helo_domain)
        if config.outbound_smtp_username:
            await smtp.login(
                config.outbound_smtp_username,
                config.outbound_smtp_password or "",
            )
        await smtp.sendmail(sender, recipients, raw_email)
    finally:
        await smtp.quit()


async def deliver_to_host(
    config: AppConfig, host: str, sender: str, recipients: List[str], raw_email: bytes
) -> None:
    smtp = SMTP(hostname=host, port=25, timeout=10)
    await smtp.connect()
    try:
        await smtp.ehlo(config.outbound_helo_domain)
        if config.outbound_starttls and smtp.supports_extension("starttls"):
            await smtp.starttls()
            await smtp.ehlo(config.outbound_helo_domain)
        await smtp.sendmail(sender, recipients, raw_email)
    finally:
        await smtp.quit()


async def send_direct(
    config: AppConfig, sender: str, recipients: List[str], raw_email: bytes
) -> None:
    grouped = group_recipients_by_domain(recipients)
    if not grouped:
        raise RuntimeError("No valid recipient domains found")

    for domain, domain_recipients in grouped.items():
        last_error: Optional[Exception] = None
        for host in resolve_mx_hosts(domain):
            try:
                await deliver_to_host(config, host, sender, domain_recipients, raw_email)
            except Exception as exc:
                last_error = exc
                continue
            else:
                last_error = None
                break
        if last_error is not None:
            raise last_error


async def send_message(
    config: AppConfig, sender: str, recipients: List[str], raw_email: bytes
) -> None:
    if config.outbound_mode == "direct":
        await send_direct(config, sender, recipients, raw_email)
    else:
        await send_via_relay(config, sender, recipients, raw_email)


async def fetch_batch(conn: asyncpg.Connection, limit: int) -> List[asyncpg.Record]:
    return await conn.fetch(
        """
        SELECT * FROM outbound_queue
        WHERE status = 'queued'
        ORDER BY created_at ASC
        LIMIT $1
        FOR UPDATE SKIP LOCKED
        """,
        limit,
    )


async def update_status(
    conn: asyncpg.Connection, queue_id, status: str
) -> None:
    await conn.execute(
        """
        UPDATE outbound_queue
        SET status = $1, updated_at = $2
        WHERE id = $3
        """,
        status,
        datetime.now(timezone.utc),
        queue_id,
    )


async def process_queue(config: AppConfig, pool: asyncpg.Pool) -> None:
    async with pool.acquire() as conn:
        async with conn.transaction():
            rows = await fetch_batch(conn, 10)
            if not rows:
                return

            for row in rows:
                try:
                    await send_message(
                        config,
                        row["sender"],
                        list(row["recipients"] or []),
                        bytes(row["raw_email"]),
                    )
                except Exception:
                    await update_status(conn, row["id"], "failed")
                else:
                    await update_status(conn, row["id"], "sent")


async def main() -> None:
    config = load_config()
    pool = await asyncpg.create_pool(dsn=config.database_url, min_size=1, max_size=10)
    async with pool.acquire() as conn:
        await run_migrations(conn)

    try:
        while True:
            await process_queue(config, pool)
            await asyncio.sleep(2)
    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(main())
