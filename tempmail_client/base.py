"""
複数の使い捨てメールサービスを共通インターフェースで扱うための基底クラス群。
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

import requests


class TempMailError(Exception):
    """プロバイダー共通のエラー。"""


@dataclass
class Inbox:
    """発行されたメールアドレスと、プロバイダー固有の付随情報。"""

    email: str
    provider: str
    raw: Dict[str, Any] = field(default_factory=dict)
    _client: Optional["TempMailProvider"] = field(default=None, repr=False, compare=False)

    def get_messages(self) -> List["Message"]:
        """この受信箱に届いたメッセージ一覧を取得する。"""
        return self._require_client().get_messages(self)

    def wait_for_message(
        self,
        timeout: float = 60.0,
        interval: float = 2.0,
        predicate: Optional[Callable[["Message"], bool]] = None,
    ) -> "Message":
        """この受信箱に新着メッセージが届くまで待機して返す。"""
        return self._require_client().wait_for_message(
            self, timeout=timeout, interval=interval, predicate=predicate
        )

    def delete(self) -> Any:
        """対応プロバイダーなら受信箱（アドレス）を削除する。"""
        client = self._require_client()
        delete = getattr(client, "delete_email", None)
        if delete is None:
            raise TempMailError(
                f"[{self.provider}] このプロバイダーはメール削除に対応していません"
            )
        return delete(self)

    def _require_client(self) -> "TempMailProvider":
        if self._client is None:
            raise TempMailError(
                "この Inbox にはクライアントが紐づいていません。"
                "provider.create_email() で発行した Inbox を使ってください"
            )
        return self._client

    def __str__(self) -> str:
        return self.email


@dataclass
class Message:
    """受信メッセージを正規化した形。"""

    id: str
    sender: str
    subject: str
    body_text: str = ""
    body_html: str = ""
    created_at: str = ""
    raw: Dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return f"{self.subject} <{self.sender}>"


class TempMailProvider(ABC):
    """各サービス共通の抽象クライアント。"""

    name: str = "base"

    def __init__(self, session: Optional[requests.Session] = None, timeout: float = 15.0):
        self.session = session or requests.Session()
        self.timeout = timeout

    # -- 各プロバイダーが実装する部分 ---------------------------------------

    @abstractmethod
    def create_email(self, **kwargs: Any) -> Inbox:
        """新しい使い捨てメールアドレスを発行する。"""

    @abstractmethod
    def get_messages(self, inbox: Inbox) -> List[Message]:
        """受信メッセージ一覧を取得する。"""

    # -- 共通実装 -----------------------------------------------------------

    def wait_for_message(
        self,
        inbox: Inbox,
        timeout: float = 60.0,
        interval: float = 2.0,
        predicate: Optional[Callable[[Message], bool]] = None,
    ) -> Message:
        """新しいメッセージが届くまでポーリングして待機する。"""
        deadline = time.monotonic() + timeout
        while True:
            for msg in self.get_messages(inbox):
                if predicate is None or predicate(msg):
                    return msg
            if time.monotonic() >= deadline:
                raise TempMailError(
                    f"[{self.name}] {timeout}秒以内に条件を満たすメッセージが届きませんでした"
                )
            time.sleep(interval)

    def _request(self, method: str, url: str, **kwargs: Any) -> Any:
        try:
            resp = self.session.request(method, url, timeout=self.timeout, **kwargs)
        except requests.RequestException as exc:
            raise TempMailError(f"[{self.name}] リクエストに失敗しました: {exc}") from exc

        if not resp.ok:
            raise TempMailError(
                f"[{self.name}] APIエラー ({resp.status_code}): {resp.text[:500]}"
            )

        if not resp.content:
            return None

        try:
            return resp.json()
        except ValueError as exc:
            raise TempMailError(f"[{self.name}] JSONの解析に失敗しました: {exc}") from exc
