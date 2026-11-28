"""
mail.tm (https://mail.tm) 向けプロバイダー。公開APIドキュメント: https://docs.mail.tm/
"""

from __future__ import annotations

import secrets
import string
from typing import Any, List, Optional

from ..base import Inbox, Message, TempMailProvider


def _random_string(length: int = 10) -> str:
    alphabet = string.ascii_lowercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


class MailTmProvider(TempMailProvider):
    name = "mail_tm"
    base_url = "https://api.mail.tm"

    def create_email(
        self,
        username: Optional[str] = None,
        password: Optional[str] = None,
        domain: Optional[str] = None,
        **_: Any,
    ) -> Inbox:
        if domain is None:
            domains = self._request("GET", f"{self.base_url}/domains")
            items = domains.get("hydra:member") or domains.get("member") or []
            if not items:
                from ..base import TempMailError

                raise TempMailError("[mail_tm] 利用可能なドメインが取得できませんでした")
            domain = items[0]["domain"]

        username = username or _random_string()
        password = password or _random_string(16)
        address = f"{username}@{domain}"

        self._request(
            "POST",
            f"{self.base_url}/accounts",
            json={"address": address, "password": password},
        )
        token_data = self._request(
            "POST",
            f"{self.base_url}/token",
            json={"address": address, "password": password},
        )
        token = token_data["token"]

        return Inbox(
            email=address,
            provider=self.name,
            raw={"password": password, "token": token},
            _client=self,
        )

    def get_messages(self, inbox: Inbox) -> List[Message]:
        token = inbox.raw.get("token")
        headers = {"Authorization": f"Bearer {token}"}
        data = self._request("GET", f"{self.base_url}/messages", headers=headers)
        items = data.get("hydra:member") or data.get("member") or []

        messages = []
        for m in items:
            detail = self._request(
                "GET", f"{self.base_url}/messages/{m['id']}", headers=headers
            )
            sender = (detail.get("from") or {}).get("address", "")
            messages.append(
                Message(
                    id=detail.get("id", ""),
                    sender=sender,
                    subject=detail.get("subject", ""),
                    body_text=detail.get("text", "") or "",
                    body_html="".join(detail.get("html", []) or []),
                    created_at=detail.get("createdAt", ""),
                    raw=detail,
                )
            )
        return messages
