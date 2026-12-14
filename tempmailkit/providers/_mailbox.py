"""
メールアドレス文字列から受信箱を作り直すための共通ヘルパー。

ローカル部さえ決まれば同じ受信箱が開けるタイプのプロバイダー
（maildrop / grabmail / inboxes など）で使う。
"""

from __future__ import annotations

from typing import Tuple

from ..base import TempMailError


def split_address(email: str) -> Tuple[str, str]:
    """`local@domain` を分解する。"""
    local, sep, host = (email or "").strip().partition("@")
    if not sep or not local or not host:
        raise TempMailError(f"メールアドレスの形式が不正です: {email!r}")
    return local, host
