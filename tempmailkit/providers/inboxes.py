"""
Inboxes.com 向けプロバイダー。

`GET /api/v2/domain` で使えるドメイン（getnada.com / inboxbear.com など）を取得し、
`GET /api/v2/inbox/{address}` で一覧、`GET /api/v2/message/{uid}` で本文を読む。
登録も認証も不要で、任意のローカル部がそのまま使える公開メールボックス。
"""

from __future__ import annotations

import secrets
from typing import Any, List, Optional

from ..base import Inbox, Message, TempMailError, TempMailProvider
from ._mailbox import split_address
from ._norm import strip_html

_BASE = "https://inboxes.com/api/v2"


class InboxesProvider(TempMailProvider):
    name = "inboxes"
    base_url = _BASE
    domains: List[str] = []
    supports_resume = True

    def __init__(self, session=None, timeout: float = 20.0):
        super().__init__(session, timeout)
        self.session.headers.setdefault("Accept", "application/json")
        self.session.headers.setdefault("Origin", "https://inboxes.com")
        self.session.headers.setdefault("Referer", "https://inboxes.com/")

    # -- 内部ヘルパー -----------------------------------------------------

    def _load_domains(self) -> List[str]:
        if not self.domains:
            data = self._request("GET", f"{self.base_url}/domain") or {}
            self.domains = [
                d.get("qdn") for d in (data.get("domains") or []) if d.get("qdn")
            ]
        if not self.domains:
            raise TempMailError(f"[{self.name}] 利用できるドメインを取得できませんでした")
        return self.domains

    # -- 実装 -------------------------------------------------------------

    def create_email(
        self, user: Optional[str] = None, domain: Optional[str] = None, **_: Any
    ) -> Inbox:
        local = user or ("tm" + secrets.token_hex(4))
        host = domain or self._load_domains()[0]
        return self.resume(f"{local}@{host}")

    def resume(self, email: str = "", **state: Any) -> Inbox:
        """公開メールボックスなので、アドレスだけで開き直せる。"""
        local, host = split_address(email)
        return Inbox(
            email=email,
            provider=self.name,
            raw={"mailbox": state.get("mailbox") or local,
                 "domain": state.get("domain") or host},
            _client=self,
        )

    def get_messages(self, inbox: Inbox) -> List[Message]:
        data = self._request("GET", f"{self.base_url}/inbox/{inbox.email}") or {}
        rows = data.get("msgs") or []

        messages: List[Message] = []
        for row in rows[:30]:
            uid = str(row.get("uid") or "")
            detail: dict = {}
            if uid:
                try:
                    detail = self._request(
                        "GET", f"{self.base_url}/message/{uid}"
                    ) or {}
                except TempMailError:
                    detail = {}

            html = detail.get("html") or row.get("short_html") or ""
            text = detail.get("text") or row.get("ph") or ""
            messages.append(
                Message(
                    id=uid,
                    sender=detail.get("f") or row.get("f") or "",
                    subject=detail.get("s") or row.get("s") or "",
                    body_text=text or strip_html(html),
                    body_html=html,
                    created_at=detail.get("cr") or row.get("cr") or "",
                    raw={**row, **detail},
                )
            )
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        raise TempMailError(
            f"[{self.name}] 公開メールボックスのため削除できません（一定期間で自然に消えます）"
        )
