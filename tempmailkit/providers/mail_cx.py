"""
mail.cx (https://mail.cx) 向けプロバイダー。

`GET /v1/config` で使えるドメインを取り、任意の `local@domain` を受信箱として使う。
リクエストには `X-Client-ID`（UUID）が必要。空の受信箱は 204 で返る。
"""

from __future__ import annotations

import secrets
import uuid
from typing import Any, List, Optional

from ..base import Inbox, Message, TempMailError, TempMailProvider
from ._mailbox import split_address
from ._norm import to_message

_BASE = "https://mail.cx"


class MailCxProvider(TempMailProvider):
    name = "mail_cx"
    base_url = _BASE
    domains: List[str] = []
    supports_resume = True

    def __init__(self, session=None, timeout: float = 30.0):
        super().__init__(session, timeout)
        self.session.headers.setdefault("User-Agent", "Mozilla/5.0")
        self.session.headers.setdefault("Accept", "application/json")
        self.session.headers.setdefault("Origin", _BASE)
        self.session.headers.setdefault("Referer", _BASE + "/")
        self.session.headers["X-Client-ID"] = str(uuid.uuid4())
        self._config: Optional[dict] = None

    def _load_config(self) -> dict:
        if self._config is None:
            data = self._request("GET", f"{self.base_url}/v1/config")
            if not isinstance(data, dict):
                raise TempMailError(f"[{self.name}] 設定を取得できませんでした")
            self._config = data
            pools = data.get("system_domains") or []
            self.domains = [d.get("domain") for d in pools if d.get("domain")]
        return self._config

    def create_email(self, user: Optional[str] = None, domain: Optional[str] = None, **_: Any) -> Inbox:
        self._load_config()
        local = user or secrets.token_hex(4)
        host = domain or (self.domains[0] if self.domains else "")
        if not host:
            raise TempMailError(f"[{self.name}] 利用できるドメインがありません")
        return Inbox(
            email=f"{local}@{host}",
            provider=self.name,
            raw={"mailbox": local, "domain": host},
            _client=self,
        )

    def resume(self, email: str = "", **state: Any) -> Inbox:
        """アドレスだけで開き直せる（受信箱はアドレスで引く）。"""
        local, host = split_address(email)
        return Inbox(
            email=email,
            provider=self.name,
            raw={"mailbox": state.get("mailbox") or local,
                 "domain": state.get("domain") or host},
            _client=self,
        )

    def get_messages(self, inbox: Inbox) -> List[Message]:
        # 空の受信箱は 204（本文なし）で返る。_request は {} を返す設定なので直接扱う
        resp = self.session.get(f"{self.base_url}/v1/inbox/{inbox.email}", timeout=self.timeout)
        if resp.status_code == 204 or not resp.content:
            return []
        if not resp.ok:
            raise TempMailError(f"[{self.name}] APIエラー ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()

        rows = []
        if isinstance(data, dict):
            rows = data.get("emails") or data.get("messages") or data.get("data") or []
        elif isinstance(data, list):
            rows = data

        messages: List[Message] = []
        for row in rows[:30]:
            detail = None
            msg_id = row.get("id") if isinstance(row, dict) else None
            if msg_id:
                try:
                    fetched = self.session.get(
                        f"{self.base_url}/v1/email/{msg_id}", timeout=self.timeout
                    )
                    if fetched.ok and fetched.content:
                        detail = fetched.json()
                        if isinstance(detail, dict) and isinstance(detail.get("email"), dict):
                            detail = detail["email"]
                except Exception:
                    detail = None
            messages.append(to_message(row if isinstance(row, dict) else {}, detail))
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        raise TempMailError(f"[{self.name}] このプロバイダーは削除に対応していません")
