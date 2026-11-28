"""
GrabMail.io 向けプロバイダー。

登録不要の REST API。grabmail.io / mixozia.com / linqmail.com の3ドメインが使える。
"""

from __future__ import annotations

from ._restmail import RestMailboxProvider


class GrabMailProvider(RestMailboxProvider):
    name = "grabmail"
    base_url = "https://grabmail.io/api/v1"
    domains = ["grabmail.io", "mixozia.com", "linqmail.com"]
