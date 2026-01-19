from typing import Optional


CHARSET_ALIASES = {
    "utf8": "utf-8",
    "utf_8": "utf-8",
    "latin1": "iso-8859-1",
    "latin-1": "iso-8859-1",
    "usascii": "us-ascii",
    "us_ascii": "us-ascii",
}


def normalize_charset(charset: Optional[str]) -> str:
    if not charset:
        return "utf-8"
    cleaned = charset.strip().lower().replace(" ", "")
    return CHARSET_ALIASES.get(cleaned, cleaned)


def decode_bytes(data: bytes, charset: Optional[str]) -> str:
    normalized = normalize_charset(charset)
    try:
        return data.decode(normalized, errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")
