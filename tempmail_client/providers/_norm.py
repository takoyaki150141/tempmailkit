"""
プロバイダー間で共通のメッセージ正規化ヘルパー。

サービスごとに項目名がばらばらなので、よくある名前を順に拾う。
"""

from __future__ import annotations

import re
from typing import Any, Optional

from ..base import Message

_HTML_TAG = re.compile(r"<[^>]+>")

_SENDER_KEYS = ("from", "from_addr", "from_address", "sender_email", "mail_sender",
                "sender", "from_email", "address_from")
_SUBJECT_KEYS = ("subject", "e_subject", "mail_title", "title")
_TEXT_KEYS = ("text", "text_body", "preview_text", "mail_body_text", "body",
              "content", "body_text", "text_content", "description", "bodyText")
_HTML_KEYS = ("html", "html_body", "html_content", "body_html", "mail_body_html", "bodyHtml")
_DATE_KEYS = ("received_at", "created_at", "date", "timestamp", "e_date", "createdAt")
_ID_KEYS = ("id", "_id", "mail_id", "message_id", "eid")


def pick(row: Optional[dict], *keys: str) -> str:
    if not row:
        return ""
    for key in keys:
        value = row.get(key)
        if value:
            return str(value)
    return ""


def strip_html(html: str) -> str:
    if not html:
        return ""
    return re.sub(r"\s+", " ", _HTML_TAG.sub(" ", html)).strip()


def to_message(row: dict, detail: Optional[dict] = None) -> Message:
    """一覧の行と、あれば詳細をまとめて 1 つの Message にする。"""
    merged: dict = {}
    merged.update(row or {})
    if detail:
        merged.update({k: v for k, v in detail.items() if v})

    html = pick(merged, *_HTML_KEYS)
    text = pick(merged, *_TEXT_KEYS)
    return Message(
        id=pick(merged, *_ID_KEYS),
        sender=pick(merged, *_SENDER_KEYS),
        subject=pick(merged, *_SUBJECT_KEYS),
        body_text=text or strip_html(html),
        body_html=html,
        created_at=pick(merged, *_DATE_KEYS),
        raw=merged,
    )
