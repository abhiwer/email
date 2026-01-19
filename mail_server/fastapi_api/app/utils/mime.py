from email import policy
from email.message import Message
from email.parser import BytesParser
import re
from typing import Any, Dict, List, Tuple


def parse_message(raw_bytes: bytes) -> Message:
    return BytesParser(policy=policy.default).parsebytes(raw_bytes)


def extract_attachments(raw_bytes: bytes) -> List[Dict[str, Any]]:
    message = parse_message(raw_bytes)
    attachments: List[Dict[str, Any]] = []
    index = 0

    for part in message.walk():
        if part.is_multipart():
            continue

        filename = part.get_filename()
        disposition = part.get_content_disposition()
        if not filename and disposition not in {"attachment", "inline"}:
            continue

        payload = part.get_payload(decode=True) or b""
        attachments.append(
            {
                "id": index,
                "filename": filename or f"attachment-{index}",
                "content_type": part.get_content_type(),
                "size": len(payload),
                "disposition": disposition or "attachment",
                "content_id": part.get("Content-ID"),
            }
        )
        index += 1

    return attachments


def get_attachment(raw_bytes: bytes, attachment_id: int) -> Tuple[Dict[str, Any], bytes]:
    message = parse_message(raw_bytes)
    index = 0

    for part in message.walk():
        if part.is_multipart():
            continue

        filename = part.get_filename()
        disposition = part.get_content_disposition()
        if not filename and disposition not in {"attachment", "inline"}:
            continue

        if index == attachment_id:
            payload = part.get_payload(decode=True) or b""
            meta = {
                "id": index,
                "filename": filename or f"attachment-{index}",
                "content_type": part.get_content_type(),
                "size": len(payload),
                "disposition": disposition or "attachment",
                "content_id": part.get("Content-ID"),
            }
            return meta, payload

        index += 1

    raise IndexError("Attachment not found")


def extract_preview(raw_bytes: bytes, max_length: int = 160) -> str:
    message = parse_message(raw_bytes)
    text = _extract_text(message)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_length:
        return text[: max_length - 3].rstrip() + "..."
    return text


def _extract_text(message: Message) -> str:
    text_parts: List[str] = []
    html_parts: List[str] = []

    if message.is_multipart():
        for part in message.walk():
            if part.is_multipart():
                continue
            content_type = part.get_content_type()
            payload = part.get_payload(decode=True) or b""
            charset = part.get_content_charset() or "utf-8"
            try:
                decoded = payload.decode(charset, errors="replace")
            except LookupError:
                decoded = payload.decode("utf-8", errors="replace")
            if content_type == "text/plain":
                text_parts.append(decoded)
            elif content_type == "text/html":
                html_parts.append(decoded)
    else:
        content_type = message.get_content_type()
        payload = message.get_payload(decode=True) or b""
        charset = message.get_content_charset() or "utf-8"
        try:
            decoded = payload.decode(charset, errors="replace")
        except LookupError:
            decoded = payload.decode("utf-8", errors="replace")
        if content_type == "text/plain":
            text_parts.append(decoded)
        elif content_type == "text/html":
            html_parts.append(decoded)

    if text_parts:
        return "\n".join(text_parts)
    if html_parts:
        return _strip_html("\n".join(html_parts))
    return ""


def _strip_html(html: str) -> str:
    html = re.sub(r"(?is)<(script|style).*?>.*?</\\1>", " ", html)
    html = re.sub(r"(?s)<[^>]+>", " ", html)
    return html
