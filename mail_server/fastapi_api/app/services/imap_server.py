import asyncio
import re
import shlex
import uuid
from dataclasses import dataclass
from datetime import datetime
from email import message_from_bytes
from email.utils import getaddresses
from pathlib import Path
from typing import List, Optional, Tuple, Union

import asyncpg

from app.core.config import AppConfig, load_config
from app.core.security import verify_password
from app.db import run_migrations
from app.utils.storage import storage_root_path


LITERAL_RE = re.compile(r"\{(\d+)\}$")


@dataclass(frozen=True)
class LiteralBytes:
    data: bytes


class ImapSession:
    def __init__(self, config: AppConfig, pool: asyncpg.Pool) -> None:
        self.config = config
        self.pool = pool
        self.user_id: Optional[uuid.UUID] = None
        self.selected_mailbox_id: Optional[uuid.UUID] = None

    async def handle_line(self, line: str) -> List[Union[str, LiteralBytes]]:
        line = line.rstrip("\r\n")
        if not line:
            return []

        parts = line.split(" ", 2)
        if len(parts) < 2:
            return ["* BAD Invalid command"]

        tag, command = parts[0], parts[1].upper()
        args = parts[2] if len(parts) > 2 else ""

        if command == "CAPABILITY":
            return [
                "* CAPABILITY IMAP4rev1 UIDPLUS",
                f"{tag} OK CAPABILITY completed",
            ]
        if command == "NOOP":
            return [f"{tag} OK NOOP completed"]
        if command == "LOGOUT":
            return ["* BYE Logging out", f"{tag} OK LOGOUT completed"]
        if command == "LOGIN":
            return await self._handle_login(tag, args)
        if command == "LIST":
            return await self._handle_list(tag)
        if command == "SELECT":
            return await self._handle_select(tag, args)
        if command == "FETCH":
            return await self._handle_fetch(tag, args, uid_mode=False)
        if command == "UID":
            return await self._handle_uid(tag, args)
        if command == "SEARCH":
            return await self._handle_search(tag, args, uid_mode=False)
        if command == "SORT":
            return await self._handle_sort(tag, args)
        if command == "STORE":
            return await self._handle_store(tag, args, uid_mode=False)
        if command == "EXPUNGE":
            return await self._handle_expunge(tag)

        return [f"{tag} BAD Unsupported command"]

    async def handle_append(self, tag: str, args: str, literal: bytes) -> List[str]:
        if not self.user_id:
            return [f"{tag} NO Not authenticated"]

        tokens = shlex.split(args)
        if not tokens:
            return [f"{tag} BAD APPEND requires mailbox name"]

        mailbox_name = tokens[0]
        if mailbox_name.upper() == "INBOX":
            mailbox_name = "Inbox"

        async with self.pool.acquire() as conn:
            mailbox = await conn.fetchrow(
                "SELECT * FROM mailboxes WHERE user_id = $1 AND name = $2",
                self.user_id,
                mailbox_name,
            )
            if not mailbox:
                return [f"{tag} NO Mailbox not found"]

            message = message_from_bytes(literal)
            sender = message.get("From", "")
            subject = message.get("Subject")
            recipients = []
            to_header = message.get("To")
            if to_header:
                recipients = [addr.strip() for addr in to_header.split(",") if addr.strip()]

            storage_path = await store_email(literal, self.config, mailbox_name.lower())

            await conn.execute(
                """
                INSERT INTO emails (mailbox_id, sender, recipients, subject, storage_path, is_read, is_deleted)
                VALUES ($1, $2, $3, $4, $5, FALSE, FALSE)
                """,
                mailbox["id"],
                sender,
                recipients,
                subject,
                str(storage_path),
            )

        return [f"{tag} OK APPEND completed"]

    async def _handle_login(self, tag: str, args: str) -> List[str]:
        parts = shlex.split(args)
        if len(parts) < 2:
            return [f"{tag} BAD LOGIN requires username and password"]

        username = parts[0]
        password = parts[1]

        async with self.pool.acquire() as conn:
            user = await conn.fetchrow("SELECT * FROM users WHERE email = $1", username)

        if not user or not verify_password(password, user["password_hash"]):
            return [f"{tag} NO LOGIN failed"]

        self.user_id = user["id"]
        return [f"{tag} OK LOGIN completed"]

    async def _handle_list(self, tag: str) -> List[str]:
        if not self.user_id:
            return [f"{tag} NO Not authenticated"]

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT name FROM mailboxes WHERE user_id = $1 ORDER BY name",
                self.user_id,
            )

        responses = [f"* LIST (\\HasNoChildren) \"/\" \"{row['name']}\"" for row in rows]
        responses.append(f"{tag} OK LIST completed")
        return responses

    async def _handle_select(self, tag: str, args: str) -> List[str]:
        if not self.user_id:
            return [f"{tag} NO Not authenticated"]

        mailbox_name = args.strip().strip('"') or "Inbox"
        if mailbox_name.upper() == "INBOX":
            mailbox_name = "Inbox"
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM mailboxes WHERE user_id = $1 AND name = $2",
                self.user_id,
                mailbox_name,
            )
            if not row:
                return [f"{tag} NO Mailbox not found"]

            count = await conn.fetchval(
                "SELECT COUNT(*) FROM emails WHERE mailbox_id = $1", row["id"]
            )
            unseen_seq = await conn.fetchval(
                """
                SELECT COALESCE(MIN(seq), 0) FROM (
                    SELECT id, ROW_NUMBER() OVER (ORDER BY created_at ASC) AS seq, is_read
                    FROM emails WHERE mailbox_id = $1
                ) AS ordered WHERE is_read = FALSE
                """,
                row["id"],
            )
            max_uid = await conn.fetchval(
                """
                SELECT id FROM emails
                WHERE mailbox_id = $1
                ORDER BY created_at DESC
                LIMIT 1
                """,
                row["id"],
            )

        self.selected_mailbox_id = row["id"]
        uid_next = (uid_from_uuid(max_uid) + 1) if max_uid else 1
        return [
            f"* {count} EXISTS",
            "* FLAGS (\\Seen \\Deleted)",
            "* OK [PERMANENTFLAGS (\\Seen \\Deleted)]",
            f"* OK [UIDVALIDITY 1]",
            f"* OK [UIDNEXT {uid_next}]",
            f"* OK [UNSEEN {unseen_seq}]" if unseen_seq else "* OK [UNSEEN 0]",
            f"{tag} OK [READ-WRITE] SELECT completed",
        ]

    async def _handle_uid(self, tag: str, args: str) -> List[Union[str, LiteralBytes]]:
        parts = args.split(" ", 1)
        if len(parts) < 2:
            return [f"{tag} BAD UID requires a subcommand"]

        subcommand = parts[0].upper()
        rest = parts[1]
        if subcommand == "FETCH":
            return await self._handle_fetch(tag, rest, uid_mode=True)
        if subcommand == "SEARCH":
            return await self._handle_search(tag, rest, uid_mode=True)
        if subcommand == "STORE":
            return await self._handle_store(tag, rest, uid_mode=True)

        return [f"{tag} BAD Unsupported UID subcommand"]

    async def _handle_fetch(self, tag: str, args: str, uid_mode: bool) -> List[Union[str, LiteralBytes]]:
        if not self.user_id:
            return [f"{tag} NO Not authenticated"]
        if not self.selected_mailbox_id:
            return [f"{tag} NO No mailbox selected"]

        seq_set, item_spec = self._split_fetch_args(args)
        if not seq_set:
            return [f"{tag} BAD FETCH requires a sequence set"]

        items = self._parse_fetch_items(item_spec)
        include_uid = uid_mode or "UID" in items

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM emails
                WHERE mailbox_id = $1
                ORDER BY created_at ASC
                """,
                self.selected_mailbox_id,
            )

        messages = self._build_message_index(rows)
        if uid_mode:
            target_uids = self._expand_uid_set(seq_set, messages)
            target = [msg for msg in messages if msg["uid"] in target_uids]
        else:
            indices = self._expand_sequence_set(seq_set, len(messages))
            target = [messages[i - 1] for i in indices if 1 <= i <= len(messages)]

        responses: List[Union[str, LiteralBytes]] = []
        seen_updates: List[uuid.UUID] = []
        for msg in target:
            payloads = []
            flags = self._format_flags(msg["row"])
            if include_uid:
                payloads.append(f"UID {msg['uid']}")
            if "FLAGS" in items:
                payloads.append(f"FLAGS ({flags})")
            if "RFC822.SIZE" in items:
                payloads.append(f"RFC822.SIZE {len(msg['raw'])}")
            if "ENVELOPE" in items:
                payloads.append(f"ENVELOPE {self._format_envelope(msg['raw'])}")
            if "BODYSTRUCTURE" in items:
                payloads.append(f"BODYSTRUCTURE {self._format_bodystructure(msg['raw'])}")

            body = None
            body_label = None
            peek = False
            if "BODY[HEADER]" in items or "BODY.PEEK[HEADER]" in items:
                body_label = "BODY[HEADER]"
                body = self._extract_headers(msg["raw"])
                peek = "BODY.PEEK[HEADER]" in items
            elif "BODY[]" in items or "BODY.PEEK[]" in items:
                body_label = "BODY[]"
                body = msg["raw"]
                peek = "BODY.PEEK[]" in items

            if body is not None and body_label is not None:
                payloads.append(f"{body_label} {{{len(body)}}}")

            responses.append(f"* {msg['seq']} FETCH ({' '.join(payloads)}")
            if body is not None:
                responses.append(LiteralBytes(body))
            responses.append(")")

            if body is not None and not peek and not msg["row"]["is_read"]:
                seen_updates.append(msg["row"]["id"])

        if seen_updates:
            await self._mark_seen(seen_updates)

        responses.append(f"{tag} OK FETCH completed")
        return responses

    async def _handle_search(self, tag: str, args: str, uid_mode: bool) -> List[str]:
        if not self.user_id:
            return [f"{tag} NO Not authenticated"]
        if not self.selected_mailbox_id:
            return [f"{tag} NO No mailbox selected"]

        criteria = shlex.split(args)
        if not criteria:
            criteria = ["ALL"]

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM emails
                WHERE mailbox_id = $1
                ORDER BY created_at ASC
                """,
                self.selected_mailbox_id,
            )

        messages = self._build_message_index(rows)
        matched = [msg for msg in messages if self._match_search(msg["row"], criteria)]
        results = [str(msg["uid"] if uid_mode else msg["seq"]) for msg in matched]
        return [f"* SEARCH {' '.join(results)}", f"{tag} OK SEARCH completed"]

    async def _handle_sort(self, tag: str, args: str) -> List[str]:
        if not self.user_id:
            return [f"{tag} NO Not authenticated"]
        if not self.selected_mailbox_id:
            return [f"{tag} NO No mailbox selected"]

        match = re.match(r"^\(([^)]*)\)\s+[^\s]+\s*(.*)$", args)
        if not match:
            return [f"{tag} BAD SORT requires sort keys and charset"]

        sort_keys = [key.upper() for key in match.group(1).split() if key]
        criteria = shlex.split(match.group(2)) if match.group(2) else ["ALL"]

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM emails
                WHERE mailbox_id = $1
                ORDER BY created_at ASC
                """,
                self.selected_mailbox_id,
            )

        messages = self._build_message_index(rows)
        matched = [msg for msg in messages if self._match_search(msg["row"], criteria)]

        reverse = "REVERSE" in sort_keys
        matched.sort(key=lambda msg: msg["row"]["created_at"], reverse=reverse)
        results = [str(msg["seq"]) for msg in matched]
        return [f"* SORT {' '.join(results)}", f"{tag} OK SORT completed"]

    async def _handle_store(self, tag: str, args: str, uid_mode: bool) -> List[str]:
        if not self.user_id:
            return [f"{tag} NO Not authenticated"]
        if not self.selected_mailbox_id:
            return [f"{tag} NO No mailbox selected"]

        parts = args.split(" ", 2)
        if len(parts) < 3:
            return [f"{tag} BAD STORE requires sequence, action, flags"]

        seq_set, action, flag_spec = parts
        silent = action.upper().endswith(".SILENT")
        action = action.upper().replace(".SILENT", "")
        flags = self._parse_flag_list(flag_spec)

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM emails
                WHERE mailbox_id = $1
                ORDER BY created_at ASC
                """,
                self.selected_mailbox_id,
            )

        messages = self._build_message_index(rows)
        if uid_mode:
            target_uids = self._expand_uid_set(seq_set, messages)
            target = [msg for msg in messages if msg["uid"] in target_uids]
        else:
            indices = self._expand_sequence_set(seq_set, len(messages))
            target = [messages[i - 1] for i in indices if 1 <= i <= len(messages)]

        updates = []
        responses = []
        for msg in target:
            is_read = msg["row"]["is_read"]
            is_deleted = msg["row"].get("is_deleted", False)
            if action == "FLAGS":
                is_read = "\\Seen" in flags
                is_deleted = "\\Deleted" in flags
            elif action == "+FLAGS":
                is_read = is_read or "\\Seen" in flags
                is_deleted = is_deleted or "\\Deleted" in flags
            elif action == "-FLAGS":
                if "\\Seen" in flags:
                    is_read = False
                if "\\Deleted" in flags:
                    is_deleted = False

            updates.append((msg["row"]["id"], is_read, is_deleted))

            if not silent:
                flag_str = self._format_flags_values(is_read, is_deleted)
                if uid_mode:
                    responses.append(
                        f"* {msg['seq']} FETCH (UID {msg['uid']} FLAGS ({flag_str}))"
                    )
                else:
                    responses.append(f"* {msg['seq']} FETCH (FLAGS ({flag_str}))")

        if updates:
            await self._update_flags(updates)

        responses.append(f"{tag} OK STORE completed")
        return responses

    async def _handle_expunge(self, tag: str) -> List[str]:
        if not self.user_id:
            return [f"{tag} NO Not authenticated"]
        if not self.selected_mailbox_id:
            return [f"{tag} NO No mailbox selected"]

        async with self.pool.acquire() as conn:
            all_rows = await conn.fetch(
                """
                SELECT * FROM emails
                WHERE mailbox_id = $1
                ORDER BY created_at ASC
                """,
                self.selected_mailbox_id,
            )
            rows = [row for row in all_rows if row.get("is_deleted", False)]
            seq_map = {
                row["id"]: index for index, row in enumerate(all_rows, start=1)
            }

            for row in rows:
                self._delete_file(row["storage_path"])
            await conn.execute(
                "DELETE FROM emails WHERE mailbox_id = $1 AND is_deleted = TRUE",
                self.selected_mailbox_id,
            )

        responses = [f"* {seq_map[row['id']]} EXPUNGE" for row in rows]
        responses.append(f"{tag} OK EXPUNGE completed")
        return responses

    async def _mark_seen(self, ids: List[uuid.UUID]) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE emails SET is_read = TRUE WHERE id = ANY($1)",
                ids,
            )

    async def _update_flags(self, updates: List[Tuple[uuid.UUID, bool, bool]]) -> None:
        async with self.pool.acquire() as conn:
            for email_id, is_read, is_deleted in updates:
                await conn.execute(
                    "UPDATE emails SET is_read = $1, is_deleted = $2 WHERE id = $3",
                    is_read,
                    is_deleted,
                    email_id,
                )

    def _delete_file(self, storage_path: str) -> None:
        path = Path(storage_path)
        if not path.is_absolute():
            path = (storage_root_path(self.config) / path).resolve()
        try:
            path.unlink()
        except FileNotFoundError:
            pass

    def _build_message_index(self, rows: List[asyncpg.Record]) -> List[dict]:
        messages = []
        for idx, row in enumerate(rows, start=1):
            raw = self._load_raw(row["storage_path"])
            messages.append(
                {
                    "seq": idx,
                    "uid": uid_from_uuid(row["id"]),
                    "row": row,
                    "raw": raw,
                }
            )
        return messages

    def _parse_fetch_items(self, item_spec: str) -> List[str]:
        if not item_spec:
            return ["FLAGS"]
        cleaned = item_spec.strip()
        if cleaned.startswith("(") and cleaned.endswith(")"):
            cleaned = cleaned[1:-1]
        items = [item.upper() for item in cleaned.split() if item]
        normalized = []
        for item in items:
            if item in ("BODY[HEADER]", "BODY.PEEK[HEADER]"):
                normalized.append(item)
            elif item in ("BODY[]", "BODY.PEEK[]"):
                normalized.append(item)
            elif item == "RFC822.HEADER":
                normalized.append("BODY[HEADER]")
            elif item == "RFC822":
                normalized.append("BODY[]")
            elif item == "FLAGS":
                normalized.append("FLAGS")
            elif item == "UID":
                normalized.append("UID")
            elif item == "ENVELOPE":
                normalized.append("ENVELOPE")
            elif item == "BODYSTRUCTURE":
                normalized.append("BODYSTRUCTURE")
            elif item == "RFC822.SIZE":
                normalized.append("RFC822.SIZE")
            elif item.startswith("BODY.PEEK") and "HEADER" in item:
                normalized.append("BODY.PEEK[HEADER]")
            elif item.startswith("BODY"):
                normalized.append("BODY[]")
        return normalized

    def _format_flags(self, row: asyncpg.Record) -> str:
        return self._format_flags_values(row["is_read"], row.get("is_deleted", False))

    def _format_flags_values(self, is_read: bool, is_deleted: bool) -> str:
        flags = []
        if is_read:
            flags.append("\\Seen")
        if is_deleted:
            flags.append("\\Deleted")
        return " ".join(flags)

    def _format_envelope(self, raw_bytes: bytes) -> str:
        message = message_from_bytes(raw_bytes)
        date = self._quote(message.get("Date"))
        subject = self._quote(message.get("Subject"))
        from_list = self._format_addresses(message.get("From"))
        to_list = self._format_addresses(message.get("To"))
        cc_list = self._format_addresses(message.get("Cc"))
        bcc_list = self._format_addresses(message.get("Bcc"))
        in_reply_to = self._quote(message.get("In-Reply-To"))
        message_id = self._quote(message.get("Message-Id"))
        return f"({date} {subject} {from_list} {to_list} {cc_list} {bcc_list} {in_reply_to} {message_id})"

    def _format_bodystructure(self, raw_bytes: bytes) -> str:
        message = message_from_bytes(raw_bytes)
        content_type = message.get_content_type().upper()
        main, _, sub = content_type.partition("/")
        charset = message.get_content_charset() or "UTF-8"
        size = len(raw_bytes)
        lines = raw_bytes.count(b"\n")
        return f"(\"{main}\" \"{sub}\" (\"CHARSET\" \"{charset}\") NIL NIL \"7BIT\" {size} {lines})"

    def _format_addresses(self, header_value: Optional[str]) -> str:
        if not header_value:
            return "NIL"
        addresses = []
        for name, addr in getaddresses([header_value]):
            mailbox, host = self._split_address(addr)
            display = self._quote(name) if name else "NIL"
            mailbox_value = self._quote(mailbox)
            host_value = self._quote(host)
            addresses.append(f"({display} NIL {mailbox_value} {host_value})")
        return f"({' '.join(addresses)})" if addresses else "NIL"

    def _split_address(self, addr: str) -> Tuple[str, str]:
        if "@" not in addr:
            return addr, ""
        mailbox, host = addr.split("@", 1)
        return mailbox, host

    def _quote(self, value: Optional[str]) -> str:
        if not value:
            return "NIL"
        sanitized = value.replace("\\\\", "\\\\\\\\").replace('"', '\\"')
        return f"\"{sanitized}\""

    def _extract_headers(self, raw_bytes: bytes) -> bytes:
        marker = raw_bytes.find(b"\r\n\r\n")
        if marker == -1:
            return raw_bytes
        return raw_bytes[: marker + 4]

    def _split_fetch_args(self, args: str) -> Tuple[str, str]:
        parts = args.split(" ", 1)
        if len(parts) == 1:
            return parts[0], ""
        return parts[0], parts[1]

    def _expand_sequence_set(self, seq_set: str, total: int) -> List[int]:
        seq_set = seq_set.strip()
        if not seq_set:
            return []
        result = []
        for part in seq_set.split(","):
            part = part.strip()
            if not part:
                continue
            if part == "*":
                result.append(total)
                continue
            if ":" in part:
                start_str, end_str = part.split(":", 1)
                start = total if start_str == "*" else int(start_str)
                end = total if end_str == "*" else int(end_str)
                if start > end:
                    start, end = end, start
                result.extend(range(start, end + 1))
            else:
                result.append(int(part))
        return result

    def _expand_uid_set(self, uid_set: str, messages: List[dict]) -> List[int]:
        uid_set = uid_set.strip()
        if not uid_set:
            return []
        all_uids = [msg["uid"] for msg in messages]
        max_uid = max(all_uids) if all_uids else 0
        result = []
        for part in uid_set.split(","):
            part = part.strip()
            if not part:
                continue
            if part == "*":
                result.append(max_uid)
                continue
            if ":" in part:
                start_str, end_str = part.split(":", 1)
                start = max_uid if start_str == "*" else int(start_str)
                end = max_uid if end_str == "*" else int(end_str)
                if start > end:
                    start, end = end, start
                result.extend(range(start, end + 1))
            else:
                result.append(int(part))
        return result

    def _parse_flag_list(self, flag_spec: str) -> List[str]:
        cleaned = flag_spec.strip()
        if cleaned.startswith("(") and cleaned.endswith(")"):
            cleaned = cleaned[1:-1]
        return [flag for flag in cleaned.split() if flag]

    def _match_search(self, row: asyncpg.Record, criteria: List[str]) -> bool:
        idx = 0
        while idx < len(criteria):
            token = criteria[idx].upper()
            if token == "ALL":
                idx += 1
                continue
            if token == "SEEN":
                if not row["is_read"]:
                    return False
                idx += 1
                continue
            if token == "UNSEEN":
                if row["is_read"]:
                    return False
                idx += 1
                continue
            if token == "DELETED":
                if not row.get("is_deleted", False):
                    return False
                idx += 1
                continue
            if token == "UNDELETED":
                if row.get("is_deleted", False):
                    return False
                idx += 1
                continue
            if token in ("SUBJECT", "FROM", "TO"):
                if idx + 1 >= len(criteria):
                    return False
                needle = criteria[idx + 1].lower()
                if token == "SUBJECT":
                    if not row["subject"] or needle not in row["subject"].lower():
                        return False
                elif token == "FROM":
                    if needle not in row["sender"].lower():
                        return False
                elif token == "TO":
                    recipients = ",".join(row["recipients"] or []).lower()
                    if needle not in recipients:
                        return False
                idx += 2
                continue
            if token in ("SINCE", "BEFORE"):
                if idx + 1 >= len(criteria):
                    return False
                date_value = parse_imap_date(criteria[idx + 1])
                if not date_value:
                    return False
                created = row["created_at"].date()
                if token == "SINCE" and created < date_value:
                    return False
                if token == "BEFORE" and created >= date_value:
                    return False
                idx += 2
                continue

            idx += 1

        return True

    def _load_raw(self, storage_path: str) -> bytes:
        path = Path(storage_path)
        if not path.is_absolute():
            path = (storage_root_path(self.config) / path).resolve()
        return path.read_bytes()


async def store_email(raw_bytes: bytes, config: AppConfig, folder: str) -> Path:
    storage_dir = storage_root_path(config) / folder
    storage_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4()}.eml"
    storage_path = storage_dir / filename
    storage_path.write_bytes(raw_bytes)
    return storage_path


def uid_from_uuid(value: uuid.UUID) -> int:
    uid = value.int % 4294967295
    return uid if uid > 0 else 1


def parse_imap_date(value: str) -> Optional[datetime.date]:
    for fmt in ("%d-%b-%Y", "%d-%B-%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


async def handle_client(
    reader: asyncio.StreamReader, writer: asyncio.StreamWriter, session: ImapSession
) -> None:
    writer.write(b"* OK IMAP4rev1 Service Ready\r\n")
    await writer.drain()

    while True:
        data = await reader.readline()
        if not data:
            break

        line = data.decode("utf-8", errors="replace").rstrip("\r\n")
        parts = line.split(" ", 2)
        if len(parts) < 2:
            writer.write(b"* BAD Invalid command\r\n")
            await writer.drain()
            continue

        tag, command = parts[0], parts[1].upper()
        args = parts[2] if len(parts) > 2 else ""

        if command == "APPEND":
            match = LITERAL_RE.search(args)
            if not match:
                writer.write(f"{tag} BAD APPEND requires literal size".encode("utf-8") + b"\r\n")
                await writer.drain()
                continue
            literal_size = int(match.group(1))
            writer.write(b"+ OK Ready for literal\r\n")
            await writer.drain()
            literal = await reader.readexactly(literal_size)
            await reader.readline()
            responses = await session.handle_append(tag, args, literal)
        else:
            responses = await session.handle_line(line)

        for response in responses:
            if isinstance(response, LiteralBytes):
                writer.write(response.data)
            else:
                writer.write(response.encode("utf-8") + b"\r\n")
        await writer.drain()

        if command == "LOGOUT":
            break

    writer.close()
    await writer.wait_closed()


async def main() -> None:
    config = load_config()
    pool = await asyncpg.create_pool(dsn=config.database_url, min_size=1, max_size=10)
    async with pool.acquire() as conn:
        await run_migrations(conn)

    async def client_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        session = ImapSession(config, pool)
        await handle_client(reader, writer, session)

    server = await asyncio.start_server(client_handler, "0.0.0.0", config.imap_port)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
