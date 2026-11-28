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
    "PROVIDERS",
]
