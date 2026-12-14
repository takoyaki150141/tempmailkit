"""
ワンタイムメール (https://www.onetime-mail.com/) 向けプロバイダー。

`/?q=make2` で Cookie ベースのアカウントを作り、`/?` の `id=mymail` から
アドレスを読む。一覧は `list_ajax.php?q=list&...`、本文は
`/?q=detail&mid=...` から取る。再ログインは発行時の Cookie を保存して使う。

運営側の障害や1日あたりの発行上限（100件）で失敗することがある。
"""

from __future__ import annotations

import html as html_lib
import json
import re
from typing import Any, Dict, List, Optional

from ..base import Inbox, Message, TempMailError, TempMailProvider

_BASE = "https://www.onetime-mail.com"
_COOKIE_DOMAIN = "www.onetime-mail.com"

_COOKIE_KEYS = ("account", "maildomain", "timeout", "account_sig")

_ROW_RE = re.compile(r"<tr id='s\d+'[^>]*>(.*?)</tr>", re.S | re.I)
_MID_RE = re.compile(r"q=detail&mid=([^'\"&]+)")
_CELL_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.S | re.I)
_TAG_RE = re.compile(r"<[^>]+>")


def _text(fragment: str) -> str:
    """HTML 断片を素のテキストにする（<br> は改行として残す）。"""
    if not fragment:
        return ""
    value = re.sub(r"(?i)<br\s*/?>", "\n", fragment)
    value = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", value)
    value = _TAG_RE.sub("", value)
    value = html_lib.unescape(value)
    value = re.sub(r"[ \t\r\f\v]+", " ", value)
    value = re.sub(r"\n\s*\n\s*\n+", "\n\n", value)
    return value.strip()


class OneTimeMailProvider(TempMailProvider):
    name = "onetime_mail"
    base_url = _BASE
    supports_resume = True

    def __init__(self, session=None, timeout: float = 30.0):
        super().__init__(session, timeout)
        self.session.headers.setdefault("Accept-Language", "ja,en-US;q=0.8,en;q=0.6")

    # -- 内部ヘルパー -----------------------------------------------------

    def _new_account(self) -> Inbox:
        resp = self.session.get(f"{_BASE}/?q=make2", timeout=self.timeout)
        if not resp.ok:
            raise TempMailError(
                f"[{self.name}] アカウント作成に失敗しました ({resp.status_code})"
            )
        self._raise_if_limited(resp.text)

        page = ""
        for _ in range(3):
            page = self.session.get(f"{_BASE}/", timeout=self.timeout).text
            if re.search(r'id=mymail[^>]*value="[^"]+"', page):
                break

        address = re.search(r'id=mymail[^>]*value="([^"]+)"', page)
        if not address:
            self._raise_if_limited(page)
            raise TempMailError(
                f"[{self.name}] アドレスを取得できませんでした"
                "（サイトが不安定な可能性があります）"
            )

        cookies = {
            key: self.session.cookies.get(key, domain=_COOKIE_DOMAIN) or ""
            for key in _COOKIE_KEYS
        }
        return self.resume(address.group(1), cookies=cookies)

    def _raise_if_limited(self, page: str) -> None:
        if "上限" in page and "達しました" in page:
            raise TempMailError(
                f"[{self.name}] 本日の発行上限に達しています。"
                "時間をおいて再試行してください"
            )

    def _apply_cookies(self, cookies: Dict[str, str]) -> None:
        for key, value in (cookies or {}).items():
            if value:
                self.session.cookies.set(key, str(value), domain=_COOKIE_DOMAIN)

    def _cookie(self, name: str) -> str:
        return (
            self.session.cookies.get(name, domain=_COOKIE_DOMAIN)
            or self.session.cookies.get(name)
            or ""
        )

    def _list_items(self) -> str:
        account = self._cookie("account")
        maildomain = self._cookie("maildomain")
        timeout = self._cookie("timeout")
        sig = self._cookie("account_sig")
        if not (account and maildomain and timeout and sig):
            raise TempMailError(
                f"[{self.name}] セッション Cookie がありません。resume() で cookies を渡してください"
            )

        resp = self.session.get(
            f"{_BASE}/list_ajax.php",
            params={
                "q": "list",
                "disp_mdel": "0",
                "account": account,
                "maildomain": maildomain,
                "timeout": timeout,
                "sig": sig,
            },
            timeout=self.timeout,
        )
        if not resp.ok:
            raise TempMailError(
                f"[{self.name}] 一覧の取得に失敗しました ({resp.status_code})"
            )

        body = resp.text.strip()
        start, end = body.find("("), body.rfind(")")
        if start == -1 or end <= start:
            raise TempMailError(f"[{self.name}] 一覧の形式が想定と違います")
        try:
            data = json.loads(body[start + 1:end])
        except ValueError as exc:
            raise TempMailError(f"[{self.name}] 一覧の解析に失敗しました: {exc}") from exc
        return str((data or {}).get("items") or "")

    def _detail(self, mid: str) -> Dict[str, str]:
        # mid は一覧 HTML の時点で URL エンコード済み（例: ...%3D）
        resp = self.session.get(f"{_BASE}/?q=detail&mid={mid}", timeout=self.timeout)
        page = resp.text

        def field(label: str) -> str:
            match = re.search(
                rf">{label}</th>\s*<td[^>]*>(.*?)</td>", page, re.S | re.I
            )
            return _text(match.group(1)) if match else ""

        body = ""
        match = re.search(r'id="honbun"[^>]*>(.*?)</td>', page, re.S | re.I)
        if match:
            fragment = re.sub(r"(?is)<input\b[^>]*>", "", match.group(1))
            fragment = re.sub(
                r'(?is)<span id="clipbord".*?</span>', "", fragment
            )
            body = fragment.strip()

        return {
            "subject": field("件名"),
            "from": field("差出人"),
            "date": field("日時"),
            "body_html": body,
        }

    # -- 実装 -------------------------------------------------------------

    def create_email(self, **_: Any) -> Inbox:
        return self._new_account()

    def resume(self, email: str = "", cookies: Optional[dict] = None, **state: Any) -> Inbox:
        """発行時の Cookie（account / maildomain / timeout / account_sig）で開き直す。"""
        if not email:
            raise TempMailError(f"[{self.name}] email が必要です")

        merged: Dict[str, str] = {k: str(v) for k, v in (cookies or {}).items() if v}
        for key in _COOKIE_KEYS:
            value = state.get(key)
            if value and key not in merged:
                merged[key] = str(value)
        if not (merged.get("account") and merged.get("account_sig")):
            raise TempMailError(
                f"[{self.name}] 再ログインには cookies（account と account_sig）が必要です"
            )
        self._apply_cookies(merged)
        return Inbox(
            email=email,
            provider=self.name,
            raw={"cookies": merged},
            _client=self,
        )

    def get_messages(self, inbox: Inbox) -> List[Message]:
        cookies = inbox.raw.get("cookies") or {}
        if cookies:
            self._apply_cookies(cookies)

        items = self._list_items()
        messages: List[Message] = []
        for row in _ROW_RE.findall(items):
            mid_match = _MID_RE.search(row)
            if not mid_match:
                continue
            mid = mid_match.group(1)
            cells = [_text(cell) for cell in _CELL_RE.findall(row)]
            detail = self._detail(mid)
            body_html = detail.get("body_html") or ""
            messages.append(
                Message(
                    id=mid,
                    sender=detail.get("from") or (cells[2] if len(cells) > 2 else ""),
                    subject=detail.get("subject") or (cells[1] if len(cells) > 1 else ""),
                    body_text=_text(body_html),
                    body_html=body_html,
                    created_at=detail.get("date") or (cells[0] if cells else ""),
                    raw={"mid": mid, "cells": cells, **detail},
                )
            )
        return messages

    def delete_email(self, inbox: Inbox) -> None:
        raise TempMailError(
            f"[{self.name}] このプロバイダーは受信箱の削除に対応していません"
        )
