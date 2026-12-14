"""
Maildrop (https://maildrop.cc) 向けプロバイダー。

登録は無く、任意のメールボックス名がそのまま使える。GraphQL で受信箱を読む。
宛先は誰でも読める公開メールボックスなので、機密用途には使わないこと。
"""

from __future__ import annotations

import re
import secrets
from typing import Any, List, Optional

from ..base import Inbox, Message, TempMailError, TempMailProvider
from ._mailbox import split_address

_HTML_TAG = re.compile(r"<[^>]+>")


class MaildropProvider(TempMailProvider):
    name = "maildrop"
    base_url = "https://api.maildrop.cc/graphql"
    domains = ["maildrop.cc"]
    supports_resume = True

    # -- 内部ヘルパー -----------------------------------------------------

    def _gql(self, query: str) -> dict:
        data = self._request("POST", self.base_url, json={"query": query})
        if not isinstance(data, dict):
            raise TempMailError(f"[{self.name}] 想定外のレスポンス形式です")
        if data.get("errors"):
            raise TempMailError(f"[{self.name}] GraphQLエラー: {data['errors']}")
        return data.get("data") or {}

    @staticmethod
    def _strip(html: str) -> str:
        if not html:
            return ""
        text = _HTML_TAG.sub(" ", html)
        return re.sub(r"\s+", " ", text).strip()

    # -- 実装 -------------------------------------------------------------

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
        mailbox = inbox.raw.get("mailbox")
        if not mailbox:
            raise TempMailError(f"[{self.name}] メールボックス名がありません")

        listing = self._gql('{ inbox(mailbox: "%s") { id headerfrom subject date } }' % mailbox)
        rows = listing.get("inbox") or []

        messages: List[Message] = []
        for row in rows[:20]:
            msg_id = str(row.get("id", ""))
            html = ""
            if msg_id:
                detail = self._gql(
                    '{ message(mailbox: "%s", id: "%s") { id headerfrom subject date html data } }'
                    % (mailbox, msg_id)
                )
                msg = detail.get("message") or {}
                html = msg.get("html") or ""
            messages.append(
                Message(
                    id=msg_id,
                    sender=row.get("headerfrom", ""),
                    subject=row.get("subject", ""),
                    body_text=self._strip(html),
                    body_html=html,
                    created_at=row.get("date", ""),
                    raw=row,
                )
            )
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        raise TempMailError(
            f"[{self.name}] 公開メールボックスのため削除できません（一定期間で自然に消えます）"
        )
