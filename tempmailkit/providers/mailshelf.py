"""
EMailShelf (https://mikiya-webdesign.com/mailshelf/) 向けプロバイダー。

WordPress の REST API `https://mikiya-webdesign.com/wp-json/mailshelf/v1` を使う。
ページに埋め込まれた `nonce` を `X-WP-Nonce` に付けて `POST /create` し、
`POST /messages` で一覧、`POST /message` で本文を読む。Cookie は不要で、
`inbox_id` さえ分かれば別プロセスからも開き直せる。有効期間は約1時間。
"""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional

from ..base import Inbox, Message, TempMailError, TempMailProvider

_PAGE_URL = "https://mikiya-webdesign.com/mailshelf/"
_ORIGIN = "https://mikiya-webdesign.com"

_HTML_TAG = re.compile(r"<[^>]+>")


def _strip(html: str) -> str:
    if not html:
        return ""
    text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", html)
    return re.sub(r"\s+", " ", _HTML_TAG.sub(" ", text)).strip()


class MailShelfProvider(TempMailProvider):
    name = "mailshelf"
    base_url = _PAGE_URL
    supports_resume = True

    def __init__(self, session=None, timeout: float = 30.0):
        super().__init__(session, timeout)
        self.session.headers.setdefault("Accept-Language", "ja,en-US;q=0.8,en;q=0.6")
        self._rest_url: Optional[str] = None
        self._ajax_url: Optional[str] = None
        self._nonce: Optional[str] = None

    # -- 内部ヘルパー -----------------------------------------------------

    def _bootstrap(self) -> None:
        """ページから REST URL と nonce を取り出す。"""
        if self._rest_url and self._nonce:
            return
        try:
            resp = self.session.get(_PAGE_URL, timeout=self.timeout)
        except Exception as exc:  # requests.RequestException
            raise TempMailError(f"[{self.name}] ページ取得に失敗しました: {exc}") from exc
        if not resp.ok:
            raise TempMailError(
                f"[{self.name}] ページ取得に失敗しました ({resp.status_code})"
            )
        html = resp.text

        rest = re.search(r'"restUrl"\s*:\s*"([^"]+)"', html)
        nonce = re.search(r'"nonce"\s*:\s*"([^"]+)"', html)
        ajax = re.search(r'"ajaxUrl"\s*:\s*"([^"]+)"', html)
        if not rest or not nonce:
            raise TempMailError(
                f"[{self.name}] 設定（restUrl / nonce）を取得できませんでした。"
                "時間をおいて再試行してください"
            )
        self._rest_url = rest.group(1).replace("\\/", "/").rstrip("/")
        self._nonce = nonce.group(1)
        self._ajax_url = (
            ajax.group(1).replace("\\/", "/") if ajax else _ORIGIN + "/wp-admin/admin-ajax.php"
        )

    def _refresh_nonce(self) -> None:
        """nonce が切れたときに取り直す。"""
        if not self._ajax_url:
            self._bootstrap()
        url = f"{self._ajax_url}?action=mailshelf_nonce&_={int(time.time() * 1000)}"
        data = self._request(
            "GET", url, headers={"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"}
        )
        if isinstance(data, dict) and data.get("nonce"):
            self._nonce = data["nonce"]
        else:
            # 取り直せなかった場合はページからやり直す
            self._rest_url = None
            self._nonce = None
            self._bootstrap()

    def _headers(self) -> Dict[str, str]:
        return {
            "X-WP-Nonce": self._nonce or "",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Origin": _ORIGIN,
            "Referer": _PAGE_URL,
        }

    def _post(self, path: str, body: Optional[dict] = None, retry: bool = True) -> dict:
        self._bootstrap()
        resp = self.session.post(
            self._rest_url + path, headers=self._headers(), json=body or {}, timeout=self.timeout
        )
        if resp.status_code in (401, 403) and retry:
            self._refresh_nonce()
            return self._post(path, body, retry=False)
        if not resp.ok:
            raise TempMailError(
                f"[{self.name}] APIエラー ({resp.status_code}): {resp.text[:300]}"
            )
        try:
            data = resp.json()
        except ValueError as exc:
            raise TempMailError(f"[{self.name}] JSONの解析に失敗しました: {exc}") from exc
        if not isinstance(data, dict):
            raise TempMailError(f"[{self.name}] 想定外のレスポンス形式です")
        return data

    # -- 実装 -------------------------------------------------------------

    def create_email(self, route: str = "auto", avoid_inbox: str = "", **_: Any) -> Inbox:
        body: Dict[str, Any] = {"route": route or "auto"}
        if avoid_inbox:
            body["avoid_inbox"] = avoid_inbox
        data = self._post("/create", body)
        address = data.get("address")
        inbox_id = data.get("inbox_id")
        if not address or not inbox_id:
            raise TempMailError(f"[{self.name}] アドレスを取得できませんでした: {data}")

        return Inbox(
            email=address,
            provider=self.name,
            raw={
                "inbox_id": inbox_id,
                "password": data.get("password") or "",
                "created_at": data.get("created_at"),
                "expires_at": data.get("expires_at"),
                "route": data.get("route") or "",
                "route_label": data.get("route_label") or "",
            },
            _client=self,
        )

    def resume(self, email: str = "", inbox_id: str = "", **state: Any) -> Inbox:
        """`inbox_id` から開き直す（Cookie 不要）。"""
        if not email:
            raise TempMailError(f"[{self.name}] email が必要です")
        if not inbox_id:
            raise TempMailError(f"[{self.name}] inbox_id が必要です")
        return Inbox(
            email=email,
            provider=self.name,
            raw={
                "inbox_id": inbox_id,
                "password": state.get("password") or "",
                "created_at": state.get("created_at"),
                "expires_at": state.get("expires_at"),
                "route": state.get("route") or "",
                "route_label": state.get("route_label") or "",
            },
            _client=self,
        )

    def get_messages(self, inbox: Inbox) -> List[Message]:
        inbox_id = inbox.raw.get("inbox_id")
        if not inbox_id:
            raise TempMailError(f"[{self.name}] inbox_id がありません")

        data = self._post("/messages", {"inbox_id": inbox_id})
        rows = data.get("messages") or []

        messages: List[Message] = []
        for row in rows[:20]:
            msg_id = str(row.get("id") or "")
            detail: dict = {}
            if msg_id:
                try:
                    detail = (self._post(
                        "/message", {"inbox_id": inbox_id, "message_id": msg_id}
                    ).get("message") or {})
                except TempMailError:
                    detail = {}

            html = detail.get("html") or ""
            text = detail.get("text") or ""
            if not text and html:
                text = _strip(html)
            if not text:
                text = str(row.get("preview") or "")
            messages.append(
                Message(
                    id=msg_id,
                    sender=str(detail.get("from") or row.get("from") or ""),
                    subject=str(detail.get("subject") or row.get("subject") or ""),
                    body_text=text,
                    body_html=html,
                    created_at=str(detail.get("created_at") or row.get("created_at") or ""),
                    raw={**row, **detail},
                )
            )
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        inbox_id = inbox.raw.get("inbox_id")
        if not inbox_id:
            raise TempMailError(f"[{self.name}] inbox_id がありません")
        self._post("/delete", {"inbox_id": inbox_id})
