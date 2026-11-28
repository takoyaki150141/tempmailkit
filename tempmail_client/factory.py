"""
プロバイダー名から TempMailProvider インスタンスを取得するfactory。
"""

from __future__ import annotations

from typing import Any

from .base import TempMailError, TempMailProvider
from .providers import PROVIDERS


def get_provider(name: str, **kwargs: Any) -> TempMailProvider:
    """
    登録済みプロバイダー名からインスタンスを生成する。

    例:
        client = get_provider("mail_tm")
        client = get_provider("1secmail")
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
