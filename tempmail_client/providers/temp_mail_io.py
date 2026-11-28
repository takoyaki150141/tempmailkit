"""
api.internal.temp-mail.io 向けプロバイダー。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..base import Inbox, Message, TempMailProvider


class TempMailIOProvider(TempMailProvider):
    name = "temp_mail_io"
    base_url = "https://api.internal.temp-mail.io/api/v3"

    def create_email(
        self,
        min_name_length: Optional[int] = None,
        max_name_length: Optional[int] = None,
        domain: Optional[str] = None,
        **_: Any,
    ) -> Inbox:
        payload: Dict[str, Any] = {}
        if min_name_length is not None:
            payload["min_name_length"] = min_name_length
        if max_name_length is not None:
            payload["max_name_length"] = max_name_length
        if domain is not None:
            payload["domain"] = domain

        data = self._request("POST", f"{self.base_url}/email/new", json=payload)
        return Inbox(email=data["email"], provider=self.name, raw=data, _client=self)

    def get_messages(self, inbox: Inbox) -> List[Message]:
        data = self._request("GET", f"{self.base_url}/email/{inbox.email}/messages") or []
        return [
            Message(
                id=m.get("id", ""),
                sender=m.get("from", ""),
                subject=m.get("subject", ""),
                body_text=m.get("body_text", "") or "",
                body_html=m.get("body_html", "") or "",
                created_at=m.get("created_at", ""),
                raw=m,
            )
            for m in data
        ]

    def delete_email(self, inbox: Inbox) -> None:
        self._request("DELETE", f"{self.base_url}/email/{inbox.email}")
