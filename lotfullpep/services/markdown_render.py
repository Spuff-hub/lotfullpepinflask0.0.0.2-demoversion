"""
Безопасный рендер Markdown → HTML с последующей очисткой bleach.

Разрешены только ограниченные теги/атрибуты (защита от XSS при |safe).
"""
from __future__ import annotations

import bleach
import markdown

_ALLOWED_TAGS = bleach.sanitizer.ALLOWED_TAGS.union(
    {
        "p",
        "pre",
        "code",
        "h1",
        "h2",
        "h3",
        "h4",
        "blockquote",
        "hr",
        "br",
        "span",
        "div",
        "table",
        "thead",
        "tbody",
        "tr",
        "th",
        "td",
    }
)
_ALLOWED_ATTR = {
    "a": ["href", "title", "rel"],
    "img": ["alt", "title"],
    "code": ["class"],
    "span": ["class"],
    "th": ["align"],
    "td": ["align"],
}
_ALLOWED_PROTOCOLS = ["http", "https", "mailto"]


def render_markdown_safe(text: str) -> str:
    raw = markdown.markdown(
        text or "",
        extensions=["fenced_code", "tables", "nl2br"],
        output_format="html",
    )
    return bleach.clean(
        raw,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTR,
        protocols=_ALLOWED_PROTOCOLS,
        strip=True,
    )
