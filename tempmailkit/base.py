"""
複数の使い捨てメールサービスを共通インターフェースで扱うための基底クラス群。
"""

from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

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

    # -- 保存と復元 ---------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """JSON に書ける形へ変換する。provider と raw を含む。"""
        return {
            "email": self.email,
            "provider": self.provider,
            "raw": dict(self.raw),
        }

    @classmethod
    def from_dict(
        cls, data: Union[Dict[str, Any], str, bytes], client: Optional["TempMailProvider"] = None
    ) -> "Inbox":
        """`to_dict()` の結果（またはその JSON 文字列）から Inbox を作る。"""
        if isinstance(data, (str, bytes)):
            data = json.loads(data)
        email = str(data.get("email") or "")
        if not email:
            raise TempMailError("Inbox の復元に失敗しました: email がありません")
        return cls(
            email=email,
            provider=str(data.get("provider") or ""),
            raw=dict(data.get("raw") or {}),
            _client=client,
        )

    def save(self, path: Union[str, Path]) -> Path:
        """provider と raw を JSON ファイルに保存する。復元は `open_inbox()` に渡す。"""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return target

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
        # requests の既定 UA は一部サイトで 403 になるため、ブラウザ相当に差し替える
        self.session.headers["User-Agent"] = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
        )
        self.timeout = timeout

    # -- 各プロバイダーが実装する部分 ---------------------------------------

    @abstractmethod
    def create_email(self, **kwargs: Any) -> Inbox:
        """新しい使い捨てメールアドレスを発行する。"""

    @abstractmethod
    def get_messages(self, inbox: Inbox) -> List[Message]:
        """受信メッセージ一覧を取得する。"""

    # -- 再ログイン ---------------------------------------------------------

    #: `resume()` で保存済みの受信箱を開き直せるか
    supports_resume: bool = False

    def resume(self, email: str = "", **state: Any) -> Inbox:
        """保存しておいた情報から同じ受信箱を開き直す。

        必要な `state` はプロバイダーごとに違う（トークン、パスワード、
        セッションID など）。`Inbox.to_dict()` の `raw` をそのまま渡せる。
        """
        raise TempMailError(
            f"[{self.name}] このプロバイダーは再ログインに対応していません"
        )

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
