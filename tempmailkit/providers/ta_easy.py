"""
TA-Easy (https://www.ta-easy.com) 向けプロバイダー。

`POST /temp-email/address/new` で発行し、`POST /temp-email/inbox/list` に
`{"token", "email"}` を送って受信箱を読む。Origin / Referer の付与が必要。
"""

from __future__ import annotations

from typing import Any, List

from ..base import Inbox, Message, TempMailError, TempMailProvider
from ._norm import to_message

_ORIGIN = "https://www.ta-easy.com"


class TaEasyProvider(TempMailProvider):
    name = "ta_easy"
    base_url = "https://api-endpoint.ta-easy.com"
    supports_resume = True

    def __init__(self, session=None, timeout: float = 15.0):
        super().__init__(session, timeout)
        self.session.headers.setdefault("User-Agent", "Mozilla/5.0")
        self.session.headers.setdefault("Accept", "application/json")
        self.session.headers.setdefault("Origin", _ORIGIN)
        self.session.headers.setdefault("Referer", _ORIGIN + "/")

    def create_email(self, **_: Any) -> Inbox:
        data = self._request("POST", f"{self.base_url}/temp-email/address/new",
                             headers={"Content-Length": "0"})
        if not isinstance(data, dict) or data.get("status") != "success":
            raise TempMailError(f"[{self.name}] アドレスが取得できませんでした")
        address = data.get("address")
        token = data.get("token")
        if not address or not token:
            raise TempMailError(f"[{self.name}] アドレスまたはトークンが空です")
        return Inbox(
            email=address,
            provider=self.name,
            raw={"token": token, "expires_at": data.get("expiresAt")},
            _client=self,
        )

    def resume(self, email: str = "", token: str = "", **state: Any) -> Inbox:
        """発行時のトークンから開き直す。"""
        if not email:
            raise TempMailError(f"[{self.name}] email が必要です")
        if not token:
            raise TempMailError(f"[{self.name}] token が必要です")
        return Inbox(
            email=email,
            provider=self.name,
            raw={"token": token, "expires_at": state.get("expires_at")},
            _client=self,
        )

    def get_messages(self, inbox: Inbox) -> List[Message]:
        token = inbox.raw.get("token")
        if not token:
            raise TempMailError(f"[{self.name}] トークンがありません")
        data = self._request(
            "POST",
            f"{self.base_url}/temp-email/inbox/list",
            json={"token": token, "email": inbox.email},
        )
        if not isinstance(data, dict) or data.get("status") != "success":
            raise TempMailError(f"[{self.name}] 受信箱を取得できませんでした")
        rows = data.get("data") or []
        return [to_message(row) for row in rows[:30]]

    def delete_email(self, inbox: Inbox) -> None:
        raise TempMailError(f"[{self.name}] このプロバイダーは削除に対応していません")
