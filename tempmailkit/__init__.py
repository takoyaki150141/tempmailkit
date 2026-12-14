from typing import Any, Callable, Optional

from .base import Inbox, Message, TempMailError, TempMailProvider
from .factory import get_provider, list_providers, open_inbox
from .providers import (
    CatchMailProvider,
    DropMailProvider,
    GrabMailProvider,
    GuerrillaMailProvider,
    HarakiriMailProvider,
    InboxesProvider,
    MailCxProvider,
    MailForSpamProvider,
    MailShelfProvider,
    MaildropProvider,
    MailTmProvider,
    OneTimeMailProvider,
    SuteadoProvider,
    TaEasyProvider,
    TempMailIOProvider,
    TempMailOrgProvider,
)

# サイトごとに直接インポートして使うための短いエイリアス
# 例: from tempmailkit import Guerrilla
TempMailIO = TempMailIOProvider
MailTm = MailTmProvider
DropMail = DropMailProvider
Guerrilla = GuerrillaMailProvider
Maildrop = MaildropProvider
GrabMail = GrabMailProvider
CatchMail = CatchMailProvider
MailForSpam = MailForSpamProvider
TaEasy = TaEasyProvider
MailCx = MailCxProvider
Inboxes = InboxesProvider
HarakiriMail = HarakiriMailProvider
TempMailOrg = TempMailOrgProvider
MailShelf = MailShelfProvider
OneTimeMail = OneTimeMailProvider
Suteado = SuteadoProvider

DEFAULT_PROVIDER = "temp_mail_io"


def new_inbox(provider: str = DEFAULT_PROVIDER, **kwargs: Any) -> Inbox:
    """プロバイダー名から受信箱を発行して、クライアント付きの Inbox を返す。

    例:
        inbox = new_inbox("guerrilla")
        msg = inbox.wait_for_message(timeout=120)
    """
    return get_provider(provider).create_email(**kwargs)


def receive(
    provider: str = DEFAULT_PROVIDER,
    timeout: float = 60.0,
    interval: float = 2.0,
    predicate: Optional[Callable[[Message], bool]] = None,
    **kwargs: Any,
) -> Message:
    """受信箱を発行して新着メッセージが届くまで待ち、最初の1件を返す。

    例:
        msg = receive("grabmail", timeout=120)
        print(msg.subject, msg.body_text)
    """
    inbox = new_inbox(provider, **kwargs)
    return inbox.wait_for_message(timeout=timeout, interval=interval, predicate=predicate)


__all__ = [
    "Inbox",
    "Message",
    "TempMailError",
    "TempMailProvider",
    "get_provider",
    "list_providers",
    "open_inbox",
    "DEFAULT_PROVIDER",
    # フルネーム
    "MailTmProvider",
    "TempMailIOProvider",
    "DropMailProvider",
    "GuerrillaMailProvider",
    "MaildropProvider",
    "GrabMailProvider",
    "CatchMailProvider",
    "MailForSpamProvider",
    "TaEasyProvider",
    "MailCxProvider",
    "InboxesProvider",
    "HarakiriMailProvider",
    "TempMailOrgProvider",
    "MailShelfProvider",
    "OneTimeMailProvider",
    "SuteadoProvider",
    # 短いエイリアス
    "MailTm",
    "TempMailIO",
    "DropMail",
    "Guerrilla",
    "Maildrop",
    "GrabMail",
    "CatchMail",
    "MailForSpam",
    "TaEasy",
    "MailCx",
    "Inboxes",
    "HarakiriMail",
    "TempMailOrg",
    "MailShelf",
    "OneTimeMail",
    "Suteado",
    # ワンショットヘルパー
    "new_inbox",
    "receive",
]

__version__ = "0.10.0"
