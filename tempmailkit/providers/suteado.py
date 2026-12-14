"""
suteado.jp (https://suteado.jp/) 向けプロバイダー。

Cloudflare Workers の JSON API を使う。
発行 `POST /api/inboxes`、一覧 `GET /api/inboxes/{address}/messages`。
発行時は Cloudflare Turnstile のトークンが必要なため、`create_email()` には
ブラウザで取得した `turnstile_token` を渡す。ブラウザで発行済みの受信箱は
`resume(address, token=...)` で開き直せる（token は localStorage の
`suteado-session-v1` に入っている）。有効期間は約10分で、延長できる。
"""

from __future__ import annotations

from typing import Any, List, Optional

from ..base import Inbox, Message, TempMailError, TempMailProvider

_BASE = "https://suteado.jp"


class SuteadoProvider(TempMailProvider):
    name = "suteado"
    base_url = _BASE
    domains = [
        "pocomail.tokyo",
        "pocomail.shop",
        "soramail.org",
        "soramail.xyz",
        "tetomail.click",
        "tetomail.online",
    ]
    supports_resume = True

    def __init__(self, session=None, timeout: float = 20.0):
        super().__init__(session, timeout)
        self.session.headers.setdefault("Accept", "application/json")
        self.session.headers.setdefault("Origin", _BASE)
        self.session.headers.setdefault("Referer", _BASE + "/")

    # -- 内部ヘルパー -----------------------------------------------------

    def _api(self, method: str, path: str, token: str = "", body: Optional[dict] = None) -> Any:
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        resp = self.session.request(
            method, f"{self.base_url}/api{path}", headers=headers, json=body, timeout=self.timeout
        )
        if not resp.ok:
            detail = resp.text[:300]
            if resp.status_code == 401:
                detail = "トークンが無効か期限切れです"
            elif resp.status_code == 403 and "turnstile" in resp.text.lower():
                detail = "Cloudflare Turnstile の確認が必要です"
            raise TempMailError(
                f"[{self.name}] APIエラー ({resp.status_code}): {detail}"
            )
        try:
            return resp.json()
        except ValueError:
            return None

    # -- 実装 -------------------------------------------------------------

    def create_email(
        self,
        domain: Optional[str] = None,
        local_part: Optional[str] = None,
        turnstile_token: str = "",
        **_: Any,
    ) -> Inbox:
        """Turnstile のトークンが必須。ブラウザで取得したものを渡す。"""
        if not turnstile_token:
            raise TempMailError(
                f"[{self.name}] 発行には Cloudflare Turnstile のトークンが必要です。"
                "create_email(turnstile_token='...') にブラウザで取得した値を渡してください"
                "（ブラウザで発行済みなら resume(address, token=...) で開けます）"
            )

        payload = {
            "domain": domain or self.domains[0],
            "turnstileToken": turnstile_token,
        }
        if local_part:
            payload["localPart"] = local_part

        data = self._api("POST", "/inboxes", body=payload) or {}
        address = data.get("address")
        token = data.get("token")
        if not address or not token:
            raise TempMailError(f"[{self.name}] アドレスを取得できませんでした: {data}")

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

        data = self._api(
            "GET",
            f"/inboxes/{inbox.email}/messages",
            token=token,
        ) or {}
        rows = data.get("messages") or []

        messages: List[Message] = []
        for row in rows:
            sender = str(row.get("fromAddr") or "")
            name = str(row.get("fromName") or "")
            if name:
                sender = f"{name} <{sender}>" if sender else name
            messages.append(
                Message(
                    id=str(row.get("id") or ""),
                    sender=sender,
                    subject=str(row.get("subject") or ""),
                    body_text=str(row.get("textBody") or ""),
                    body_html="",
                    created_at=str(row.get("receivedAt") or ""),
                    raw=row,
                )
            )
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        raise TempMailError(
            f"[{self.name}] このプロバイダーは受信箱の削除に対応していません"
            "（有効期限が切れると自動で消えます）"
        )
