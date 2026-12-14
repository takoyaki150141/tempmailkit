"""
プロバイダー名から TempMailProvider インスタンスを取得するfactory。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping, Union

from .base import Inbox, TempMailError, TempMailProvider
from .providers import PROVIDERS

InboxSource = Union[Inbox, Mapping[str, Any], str, bytes, Path]


def get_provider(name: str, **kwargs: Any) -> TempMailProvider:
    """
    登録済みプロバイダー名からインスタンスを生成する。

    例:
        client = get_provider("mail_tm")
        client = get_provider("temp_mail_io")
    """
    try:
        cls = PROVIDERS[name]
    except KeyError as exc:
        available = ", ".join(sorted(PROVIDERS))
        raise TempMailError(
            f"未対応のプロバイダーです: '{name}'（利用可能: {available}）"
        ) from exc
    return cls(**kwargs)


def list_providers() -> list:
    """利用可能なプロバイダー名の一覧を返す。"""
    return sorted(PROVIDERS)


def _load_state(data: InboxSource) -> tuple:
    if isinstance(data, Inbox):
        return data.email, data.provider, dict(data.raw)

    payload: Any = data
    if isinstance(data, (str, bytes, Path)):
        text = data.decode("utf-8") if isinstance(data, bytes) else str(data)
        if not isinstance(data, Path) and text.lstrip().startswith("{"):
            payload = json.loads(text)
        else:
            payload = json.loads(Path(text).read_text(encoding="utf-8"))

    if not isinstance(payload, Mapping):
        raise TempMailError("受信箱の復元データが不正です（dict か JSON を渡してください）")

    email = str(payload.get("email") or "")
    provider = str(payload.get("provider") or "")
    raw = payload.get("raw") or {}
    if not isinstance(raw, Mapping):
        raise TempMailError("受信箱の復元データが不正です（raw は dict で渡してください）")
    return email, provider, dict(raw)


def open_inbox(data: InboxSource, **kwargs: Any) -> Inbox:
    """
    保存しておいた受信箱を、クライアント付きの Inbox として開き直す。

    `data` には `Inbox` のほか、`Inbox.to_dict()` の結果、その JSON 文字列、
    保存した JSON ファイルのパスを渡せる。再ログインに必要な情報
    （トークン、パスワード、セッションID など）は `raw` から取り出す。

    例:
        inbox.save("inbox.json")
        inbox = open_inbox("inbox.json")
        print(inbox.get_messages())
    """
    email, provider, state = _load_state(data)
    if not email:
        raise TempMailError("受信箱の復元に失敗しました: email がありません")
    if not provider:
        raise TempMailError("受信箱の復元に失敗しました: provider がありません")

    state.pop("email", None)
    client = get_provider(provider, **kwargs)
    return client.resume(email=email, **state)
