"""
temp-mail.org 向けプロバイダー。

`POST https://web2.temp-mail.org/mailbox` でアドレスとトークンを発行し、
`GET /messages` に `Authorization: Bearer <token>` を付けて受信箱を読む。
トークンは再ログイン用にそのまま使える。
"""

from __future__ import annotations

from typing import Any, List

from ..base import Inbox, Message, TempMailError, TempMailProvider
from ._norm import strip_html

_BASE = "https://web2.temp-mail.org"


class TempMailOrgProvider(TempMailProvider):
    name = "temp_mail_org"
    base_url = _BASE
    supports_resume = True

    def create_email(self, **_: Any) -> Inbox:
        data = self._request("POST", f"{self.base_url}/mailbox") or {}
        token = data.get("token")
        address = data.get("mailbox")
        if not token or not address:
            raise TempMailError(f"[{self.name}] アドレスを取得できませんでした")
        return Inbox(
            email=address,
            provider=self.name,
            raw={"token": token},
            _client=self,
        )

    def resume(self, email: str = "", token: str = "", **_: Any) -> Inbox:
        """発行時のトークン(JWT)から開き直す。"""
        if not email:
            raise TempMailError(f"[{self.name}] email が必要です")
        if not token:
            raise TempMailError(f"[{self.name}] token が必要です")
        return Inbox(
            email=email,
            provider=self.name,
            raw={"token": token},
            _client=self,
        )

    def get_messages(self, inbox: Inbox) -> List[Message]:
        token = inbox.raw.get("token")
        if not token:
            raise TempMailError(f"[{self.name}] トークンがありません")
        data = self._request(
            "GET",
            f"{self.base_url}/messages",
            headers={"Authorization": f"Bearer {token}"},
        ) or {}
        rows = data.get("messages") or []

        messages: List[Message] = []
        for row in rows[:30]:
            html = row.get("html") or ""
            text = row.get("body") or row.get("text") or row.get("bodyText") or ""
            if not html and "<" in text and ">" in text:
                html, text = text, strip_html(text)
            messages.append(
                Message(
                    id=str(row.get("_id") or row.get("id") or ""),
                    sender=row.get("from") or row.get("fromAddress") or "",
                    subject=row.get("subject") or "",
                    body_text=text,
                    body_html=html,
                    created_at=row.get("createdAt") or row.get("created_at") or "",
                    raw=row,
                )
            )
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        raise TempMailError(
            f"[{self.name}] このプロバイダーは削除に対応していません"
        )
