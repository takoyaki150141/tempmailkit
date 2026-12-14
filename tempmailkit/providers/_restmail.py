"""
grabmail / catchmail 系の共通実装。

どちらも登録不要で、`GET /mailbox?address=...` で一覧、
`GET /message/{id}?mailbox=...` で本文を返す REST API を持つ。
形が同じなので共通化してある。
"""

from __future__ import annotations

import re
import secrets
import time
from typing import Any, List, Optional

from ..base import Inbox, Message, TempMailError, TempMailProvider
from ._mailbox import split_address

_HTML_TAG = re.compile(r"<[^>]+>")


def _pick(row: dict, *keys: str) -> str:
    for key in keys:
        value = row.get(key)
        if value:
            return str(value)
    return ""


class RestMailboxProvider(TempMailProvider):
    """`/mailbox` と `/message/{id}` を持つ REST サービスの共通部分。"""

    name = "restmailbox"
    base_url = ""
    domains: List[str] = []
    supports_resume = True

    @staticmethod
    def _strip(html: str) -> str:
        if not html:
            return ""
        text = _HTML_TAG.sub(" ", html)
        return re.sub(r"\s+", " ", text).strip()

    def _get_json(self, path: str, params: dict) -> dict:
        # 429 は「1アドレスあたり毎秒1回」の制限。1回だけ待って再試行する
        for attempt in (1, 2):
            try:
                data = self._request("GET", f"{self.base_url}{path}", params=params)
                break
            except TempMailError as exc:
                if attempt == 1 and "429" in str(exc):
                    time.sleep(1.5)
                    continue
                raise
        if not isinstance(data, dict):
            raise TempMailError(f"[{self.name}] 想定外のレスポンス形式です")
        return data

    def create_email(self, user: Optional[str] = None, domain: Optional[str] = None, **_: Any) -> Inbox:
        local = user or secrets.token_hex(5)
        host = domain or (self.domains[0] if self.domains else "")
        if not host:
            raise TempMailError(f"[{self.name}] ドメインが未設定です")
        # 登録は無く、任意のローカル部がそのまま使える
        return Inbox(
            email=f"{local}@{host}",
            provider=self.name,
            raw={"mailbox": local, "domain": host},
            _client=self,
        )

    def resume(self, email: str = "", **state: Any) -> Inbox:
        """アドレスを渡すだけで同じ受信箱を開き直す（認証不要）。"""
        local, host = split_address(email)
        return Inbox(
            email=email,
            provider=self.name,
            raw={"mailbox": state.get("mailbox") or local,
                 "domain": state.get("domain") or host},
            _client=self,
        )

    def get_messages(self, inbox: Inbox) -> List[Message]:
        data = self._get_json("/mailbox", {"address": inbox.email})
        rows = data.get("messages") or []

        messages: List[Message] = []
        for row in rows[:20]:
            msg_id = _pick(row, "id", "_id", "messageId")
            sender = _pick(row, "from", "sender", "headerfrom", "mail_from", "from_address")
            subject = _pick(row, "subject", "headerSubject")
            html = _pick(row, "html", "body_html", "bodyHtml")
            text = _pick(row, "text", "body", "body_text", "bodyText", "content")
            created = _pick(row, "date", "created_at", "createdAt", "timestamp")

            # 一覧に本文が無い場合は 1 件ずつ取得する
            if msg_id and not (html or text):
                try:
                    detail = self._get_json(f"/message/{msg_id}", {"mailbox": inbox.email})
                    body = detail.get("message") if isinstance(detail.get("message"), dict) else detail
                    html = html or _pick(body, "html", "body_html", "bodyHtml")
                    text = text or _pick(body, "text", "body", "body_text", "content")
                    sender = sender or _pick(body, "from", "sender", "headerfrom")
                    subject = subject or _pick(body, "subject")
                except TempMailError:
                    pass

            messages.append(
                Message(
                    id=msg_id,
                    sender=sender,
                    subject=subject,
                    body_text=text or self._strip(html),
                    body_html=html,
                    created_at=created,
                    raw=row,
                )
            )
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        raise TempMailError(
            f"[{self.name}] このプロバイダーはメール削除に対応していません"
        )
