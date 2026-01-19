from typing import Iterable

from bleach.sanitizer import Cleaner


DEFAULT_ALLOWED_TAGS = [
    "a",
    "b",
    "blockquote",
    "br",
    "code",
    "em",
    "i",
    "li",
    "ol",
    "p",
    "pre",
    "strong",
    "ul",
]
DEFAULT_ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "rel", "target"],
}


def sanitize_html(
    html: str,
    allowed_tags: Iterable[str] | None = None,
    allowed_attributes: dict | None = None,
) -> str:
    cleaner = Cleaner(
        tags=list(allowed_tags or DEFAULT_ALLOWED_TAGS),
        attributes=allowed_attributes or DEFAULT_ALLOWED_ATTRIBUTES,
        strip=True,
    )
    return cleaner.clean(html or "")
