from email.header import decode_header, make_header
from typing import Optional


def decode_header_value(value: Optional[str]) -> str:
    if not value:
        return ""
    try:
        decoded = make_header(decode_header(value))
        return str(decoded)
    except Exception:
        return value
