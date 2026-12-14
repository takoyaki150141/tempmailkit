"""
Guerrilla Mail (https://www.guerrillamail.com) 向けプロバイダー。

公開 JSON API（https://api.guerrillamail.com/ajax.php）をセッション方式で使う。
アドレスは約1時間で失効する。
"""

from __future__ import annotations

import re
from typing import Any, List, Optional

from ..base import Inbox, Message, TempMailError, TempMailProvider

_HTML_TAG = re.compile(r"<[^>]+>")


class GuerrillaMailProvider(TempMailProvider):
    name = "guerrilla"
    base_url = "https://api.guerrillamail.com/ajax.php"
    supports_resume = True

    def __init__(self, session=None, timeout: float = 15.0):
        super().__init__(session, timeout)
        self.session.headers.setdefault("User-Agent", "Mozilla/5.0")

    # -- 内部ヘルパー -----------------------------------------------------

    def _api(self, params: dict) -> dict:
        data = self._request("GET", self.base_url, params=params)
        if not isinstance(data, dict):
            raise TempMailError(f"[{self.name}] 想定外のレスポンス形式です")
        return data

    @staticmethod
    def _strip(html: str) -> str:
        if not html:
            return ""
        text = _HTML_TAG.sub(" ", html)
        return re.sub(r"\s+", " ", text).strip()

    def _body(self, sid: str, mail_id: str) -> tuple:
        """(text, html) を返す。取得に失敗しても空文字で返す。"""
        try:
            data = self._api({"f": "fetch_email", "email_id": mail_id, "sid_token": sid})
        except TempMailError:
            return ("", "")
        html = data.get("mail_body") or ""
        return (self._strip(html), html)

    # -- 実装 -------------------------------------------------------------

    def create_email(self, lang: str = "en", site: str = "guerrillamail.com", **_: Any) -> Inbox:
        data = self._api({"f": "get_email_address", "lang": lang, "site": site})
        email = data.get("email_addr")
        sid = data.get("sid_token")
        if not email or not sid:
            raise TempMailError(f"[{self.name}] アドレスが取得できませんでした")
        return Inbox(
            email=email,
            provider=self.name,
            raw={"sid_token": sid, "alias": data.get("alias", "")},
            _client=self,
        )

    def resume(self, email: str = "", sid_token: str = "", **_: Any) -> Inbox:
        """セッショントークンから開き直す（失効は約1時間）。"""
        if not email:
            raise TempMailError(f"[{self.name}] email が必要です")
        if not sid_token:
            raise TempMailError(f"[{self.name}] sid_token が必要です")
        return Inbox(
            email=email,
            provider=self.name,
            raw={"sid_token": sid_token},
            _client=self,
        )

    def get_messages(self, inbox: Inbox) -> List[Message]:
        sid = inbox.raw.get("sid_token")
        if not sid:
            raise TempMailError(f"[{self.name}] セッショントークンがありません")
        data = self._api({"f": "check_email", "seq": 0, "sid_token": sid})
        rows = data.get("list") or []

        messages: List[Message] = []
        for row in rows[:20]:
            mail_id = str(row.get("mail_id", ""))
            text, html = self._body(sid, mail_id) if mail_id else ("", "")
            messages.append(
                Message(
                    id=mail_id,
                    sender=row.get("mail_from", ""),
                    subject=row.get("mail_subject", ""),
                    body_text=text or row.get("mail_excerpt", ""),
                    body_html=html,
                    created_at=str(row.get("mail_timestamp", "")),
                    raw=row,
                )
            )
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        sid = inbox.raw.get("sid_token")
        if not sid:
            raise TempMailError(f"[{self.name}] セッショントークンがありません")
        self._api({"f": "forget_me", "sid_token": sid})
