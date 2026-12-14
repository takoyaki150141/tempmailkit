"""
CatchMail.io 向けプロバイダー。

登録不要の REST API（grabmail と同じ形）。
"""

from __future__ import annotations

from ._restmail import RestMailboxProvider


class CatchMailProvider(RestMailboxProvider):
    name = "catchmail"
    base_url = "https://api.catchmail.io/api/v1"
    domains = ["catchmail.io"]
