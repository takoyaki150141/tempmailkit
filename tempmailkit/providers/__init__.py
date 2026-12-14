from .temp_mail_io import TempMailIOProvider
from .mail_tm import MailTmProvider
from .dropmail import DropMailProvider
from .guerrilla import GuerrillaMailProvider
from .maildrop import MaildropProvider
from .grabmail import GrabMailProvider
from .catchmail import CatchMailProvider
from .mailforspam import MailForSpamProvider
from .ta_easy import TaEasyProvider
from .mail_cx import MailCxProvider
from .inboxes import InboxesProvider
from .harakirimail import HarakiriMailProvider
from .temp_mail_org import TempMailOrgProvider
from .mailshelf import MailShelfProvider
from .onetime_mail import OneTimeMailProvider
from .suteado import SuteadoProvider

PROVIDERS = {
    TempMailIOProvider.name: TempMailIOProvider,
    MailTmProvider.name: MailTmProvider,
    DropMailProvider.name: DropMailProvider,
    GuerrillaMailProvider.name: GuerrillaMailProvider,
    MaildropProvider.name: MaildropProvider,
    GrabMailProvider.name: GrabMailProvider,
    CatchMailProvider.name: CatchMailProvider,
    MailForSpamProvider.name: MailForSpamProvider,
    TaEasyProvider.name: TaEasyProvider,
    MailCxProvider.name: MailCxProvider,
    InboxesProvider.name: InboxesProvider,
    HarakiriMailProvider.name: HarakiriMailProvider,
    TempMailOrgProvider.name: TempMailOrgProvider,
    MailShelfProvider.name: MailShelfProvider,
    OneTimeMailProvider.name: OneTimeMailProvider,
    SuteadoProvider.name: SuteadoProvider,
}

__all__ = [
    "TempMailIOProvider",
    "MailTmProvider",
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
    "PROVIDERS",
]
