"""
MailForSpam (https://mailforspam.com) 向けプロバイダー。

登録不要。任意のローカル部 @mailforspam.com がそのまま使える公開メールボックス。
一覧と本文で API が分かれている。
"""

from __future__ import annotations

import secrets
from typing import Any, List, Optional

from ..base import Inbox, Message, TempMailError, TempMailProvider
from ._mailbox import split_address
from ._norm import to_message


class MailForSpamProvider(TempMailProvider):
    name = "mailforspam"
    base_url = "https://api.mailforspam.com/api"
    domains = ["mailforspam.com"]
    supports_resume = True

    def __init__(self, session=None, timeout: float = 15.0):
        super().__init__(session, timeout)
        self.session.headers.setdefault("User-Agent", "Mozilla/5.0")
        self.session.headers.setdefault("Referer", "https://mailforspam.com/")
        self.session.headers.setdefault("Origin", "https://mailforspam.com")

    def _get(self, path: str, params: Optional[dict] = None) -> Any:
        return self._request("GET", f"{self.base_url}{path}", params=params)

    def create_email(self, user: Optional[str] = None, domain: Optional[str] = None, **_: Any) -> Inbox:
        local = user or secrets.token_hex(5)
        host = domain or self.domains[0]
        return Inbox(
            email=f"{local}@{host}",
            provider=self.name,
            raw={"mailbox": local, "domain": host},
            _client=self,
        )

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
        listing = self._get(
            f"/mailboxes/{inbox.email}/emails",
            {"page": 1, "page_size": 30, "sort_by": "date", "sort_order": "desc"},
        )
        if not isinstance(listing, dict):
            raise TempMailError(f"[{self.name}] 想定外のレスポンス形式です")
        rows = listing.get("emails") or []

        messages: List[Message] = []
        for row in rows[:30]:
            msg_id = str(row.get("id", ""))
            detail = None
            if msg_id:
                try:
                    fetched = self._get(f"/mailboxes/{inbox.email}/emails/{msg_id}")
                    if isinstance(fetched, dict):
                        detail = fetched
                except TempMailError:
                    detail = None
            messages.append(to_message(row, detail))
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        raise TempMailError(
            f"[{self.name}] 公開メールボックスのため削除できません（一定期間で自然に消えます）"
        )
