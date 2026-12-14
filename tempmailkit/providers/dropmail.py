"""
dropmail.me 向けプロバイダー。公式GraphQL API (https://dropmail.me/api/) を使用する。

HTTPエンドポイント: https://dropmail.me/api/graphql/${AUTH_TOKEN}
トークン: `website_<YYYYMMDD><random16>_<fnv1a(randomPart + secret)>`
secret はトップページの <meta name="app-config" data-k="..."> から導出する。
"""

from __future__ import annotations

import base64
import datetime
import re
import secrets
from typing import Any, List, Optional

import requests

from ..base import Inbox, Message, TempMailError, TempMailProvider

_API_HOST = "https://dropmail.me"


class DropMailProvider(TempMailProvider):
    name = "dropmail"
    base_url = _API_HOST
    supports_resume = True

    def __init__(self, session: Optional[requests.Session] = None, timeout: float = 15.0):
        super().__init__(session, timeout)
        self._token: Optional[str] = None

    # -- 内部ヘルパー -----------------------------------------------------

    @staticmethod
    def _derive_secret(html: str) -> str:
        match = re.search(r'<meta\s+name="app-config"\s+data-k="([^"]*)"', html)
        if not match:
            raise TempMailError("[dropmail] app-config メタタグが見つかりません")
        data_k = match.group(1)
        return base64.b64decode(data_k[::-1]).decode()

    @staticmethod
    def _fnv1a(text: str) -> int:
        value = 2166136261
        for ch in text:
            value ^= ord(ch)
            value += (value << 1) + (value << 4) + (value << 7) + (value << 8) + (value << 24)
            value &= 0xFFFFFFFF
        return value

    def _make_token(self) -> str:
        html = self._fetch("GET", f"{self.base_url}/en/")
        secret = self._derive_secret(html)
        date_str = datetime.date.today().strftime("%Y%m%d")
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        random_str = "".join(secrets.choice(alphabet) for _ in range(16))
        random_part = date_str + random_str
        token = f"website_{random_part}_{format(self._fnv1a(random_part + secret), '08x')}"
        return token

    def _gql(self, query: str, variables: Optional[dict] = None) -> Any:
        if self._token is None:
            self._token = self._make_token()
        return self._gql_with(self._token, query, variables)

    def _gql_with(self, token: str, query: str, variables: Optional[dict] = None) -> Any:
        url = f"{self.base_url}/api/graphql/{token}"
        payload: dict = {"query": query}
        if variables is not None:
            payload["variables"] = variables
        try:
            resp = self.session.post(url, json=payload, timeout=self.timeout)
        except requests.RequestException as exc:
            raise TempMailError(f"[{self.name}] リクエストに失敗しました: {exc}") from exc
        if not resp.ok:
            raise TempMailError(
                f"[{self.name}] APIエラー ({resp.status_code}): {resp.text[:500]}"
            )
        try:
            data = resp.json()
        except ValueError as exc:
            raise TempMailError(f"[{self.name}] JSONの解析に失敗しました: {exc}") from exc
        if data.get("errors"):
            raise TempMailError(
                f"[{self.name}] GraphQLエラー: {data['errors']}"
            )
        return data.get("data", {})

    def _fetch(self, method: str, url: str, **kwargs: Any) -> str:
        try:
            resp = self.session.request(method, url, timeout=self.timeout, **kwargs)
        except requests.RequestException as exc:
            raise TempMailError(f"[{self.name}] リクエストに失敗しました: {exc}") from exc
        if not resp.ok:
            raise TempMailError(
                f"[{self.name}] APIエラー ({resp.status_code}): {resp.text[:500]}"
            )
        return resp.text

    # -- 抽象メソッドの実装 -------------------------------------------------

    def create_email(self, **_: Any) -> Inbox:
        if self._token is None:
            self._token = self._make_token()
        query = """
            mutation {
              introduceSession(input: {withAddress: true}) {
                id
                expiresAt
                addresses { id address restoreKey }
              }
            }
        """
        data = self._gql_with(self._token, query)
        session = (data.get("introduceSession") or {})
        addresses = session.get("addresses") or []
        if not addresses:
            raise TempMailError("[dropmail] メールアドレスが生成されませんでした")
        address = addresses[0]
        return Inbox(
            email=address["address"],
            provider=self.name,
            raw={"session_id": session.get("id", ""), "address_id": address.get("id", ""),
                 "restore_key": address.get("restoreKey", ""), "token": self._token},
            _client=self,
        )

    def resume(
        self,
        email: str = "",
        session_id: str = "",
        token: Optional[str] = None,
        address_id: str = "",
        restore_key: str = "",
        **_: Any,
    ) -> Inbox:
        """セッションID から開き直す。トークンは無ければ作り直す。"""
        if not email:
            raise TempMailError(f"[{self.name}] email が必要です")
        if not session_id:
            raise TempMailError(f"[{self.name}] session_id が必要です")
        self._token = token or self._make_token()
        return Inbox(
            email=email,
            provider=self.name,
            raw={"session_id": session_id, "address_id": address_id,
                 "restore_key": restore_key, "token": self._token},
            _client=self,
        )

    def get_messages(self, inbox: Inbox) -> List[Message]:
        session_id = inbox.raw.get("session_id", "")
        token = inbox.raw.get("token") or self._token
        if not session_id:
            raise TempMailError("[dropmail] セッションIDがありません")
        query = """
            query($id: ID!) {
              session(id: $id) {
                mails {
                  id
                  fromAddr
                  headerFrom
                  headerSubject
                  receivedAt
                  text
                  html
                  rawSize
                }
              }
            }
        """
        data = self._gql_with(token, query, {"id": session_id})
        session = data.get("session") or {}
        mails = session.get("mails") or []

        messages = []
        for m in mails:
            sender = m.get("headerFrom") or m.get("fromAddr") or ""
            sender = re.sub(r"<[^>]+>", "", sender).strip()
            messages.append(
                Message(
                    id=m.get("id", ""),
                    sender=sender,
                    subject=m.get("headerSubject") or "",
                    body_text=m.get("text") or "",
                    body_html=m.get("html") or "",
                    created_at=m.get("receivedAt", ""),
                    raw={"from_addr": m.get("fromAddr", ""), "raw_size": m.get("rawSize")},
                )
            )
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        address_id = inbox.raw.get("address_id", "")
        token = inbox.raw.get("token") or self._token
        if not address_id:
            raise TempMailError("[dropmail] アドレスIDがありません")
        query = 'mutation { deleteAddress(input: {addressId: "%s"}) }' % address_id
        self._gql_with(token, query)
