"""
Harakiri Mail (https://harakirimail.com) 向けプロバイダー。

`GET /api/v1/inbox/{name}` で一覧、`GET /api/v1/email/{id}` で本文を読む。
登録も認証も不要で、任意のローカル部 @harakirimail.com がそのまま使える。
"""

from __future__ import annotations

import re
import secrets
from typing import Any, List, Optional
from urllib.parse import quote

from ..base import Inbox, Message, TempMailError, TempMailProvider
from ._mailbox import split_address

_HTML_TAG = re.compile(r"<[^>]+>")
_STYLE_BLOCK = re.compile(r"<(style|script)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)


def _strip(html: str) -> str:
    if not html:
        return ""
    text = _STYLE_BLOCK.sub(" ", html)
    return re.sub(r"\s+", " ", _HTML_TAG.sub(" ", text)).strip()


class HarakiriMailProvider(TempMailProvider):
    name = "harakirimail"
    base_url = "https://harakirimail.com/api/v1"
    domains = ["harakirimail.com"]
    supports_resume = True

    def create_email(
        self, user: Optional[str] = None, domain: Optional[str] = None, **_: Any
    ) -> Inbox:
        local = user or secrets.token_hex(5)
        host = domain or self.domains[0]
        return Inbox(
            email=f"{local}@{host}",
            provider=self.name,
            raw={"inbox": local, "domain": host},
            _client=self,
        )

    def resume(self, email: str = "", **state: Any) -> Inbox:
        """公開メールボックスなので、アドレスだけで開き直せる。"""
        local, host = split_address(email)
        return Inbox(
            email=email,
            provider=self.name,
            raw={"inbox": state.get("inbox") or local,
                 "domain": state.get("domain") or host},
            _client=self,
        )

    def get_messages(self, inbox: Inbox) -> List[Message]:
        name = inbox.raw.get("inbox") or inbox.email.partition("@")[0]
        listing = self._request(
            "GET", f"{self.base_url}/inbox/{quote(str(name))}",
            params={"skip": 0, "limit": 20},
        ) or {}
        rows = listing.get("emails") or []

        messages: List[Message] = []
        for row in rows[:20]:
            msg_id = str(row.get("_id") or "")
            detail: dict = {}
            if msg_id:
                try:
                    detail = self._request(
                        "GET", f"{self.base_url}/email/{msg_id}"
                    ) or {}
                except TempMailError:
                    detail = {}

            # この API の bodytext は HTML が入っている
            html = detail.get("bodytext") or ""
            messages.append(
                Message(
                    id=msg_id,
                    sender=detail.get("from") or row.get("from") or "",
                    subject=detail.get("subject") or row.get("subject") or "",
                    body_text=_strip(html),
                    body_html=html,
                    created_at=detail.get("received") or row.get("received") or "",
                    raw={**row, **detail},
                )
            )
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        raise TempMailError(
            f"[{self.name}] このプロバイダーは削除に対応していません"
        )
