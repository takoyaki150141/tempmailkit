import json
import tempfile
import unittest
from pathlib import Path

from tempmailkit import (
    Inbox,
    TempMailError,
    get_provider,
    list_providers,
    open_inbox,
)

STATELESS = [
    "maildrop",
    "grabmail",
    "catchmail",
    "mail_cx",
    "mailforspam",
    "temp_mail_io",
    "inboxes",
    "harakirimail",
]


class SerializationTests(unittest.TestCase):
    def test_to_dict_roundtrip(self):
        inbox = Inbox(
            email="sample@maildrop.cc",
            provider="maildrop",
            raw={"mailbox": "sample", "domain": "maildrop.cc"},
        )
        data = inbox.to_dict()
        self.assertEqual(
            data,
            {
                "email": "sample@maildrop.cc",
                "provider": "maildrop",
                "raw": {"mailbox": "sample", "domain": "maildrop.cc"},
            },
        )

        clone = Inbox.from_dict(data)
        self.assertEqual(clone.email, inbox.email)
        self.assertEqual(clone.provider, inbox.provider)
        self.assertEqual(clone.raw, inbox.raw)
        self.assertIsNone(clone._client)

    def test_from_json_string(self):
        raw = json.dumps(
            {"email": "sample@maildrop.cc", "provider": "maildrop", "raw": {}}
        )
        inbox = Inbox.from_dict(raw)
        self.assertEqual(inbox.email, "sample@maildrop.cc")

    def test_from_dict_requires_email(self):
        with self.assertRaises(TempMailError):
            Inbox.from_dict({"provider": "maildrop"})

    def test_inbox_without_client_cannot_read(self):
        inbox = Inbox.from_dict(
            {"email": "sample@maildrop.cc", "provider": "maildrop", "raw": {}}
        )
        with self.assertRaises(TempMailError):
            inbox.get_messages()


class OpenInboxTests(unittest.TestCase):
    def test_save_and_open(self):
        inbox = get_provider("maildrop").create_email(user="saved-sample")
        with tempfile.TemporaryDirectory() as tmp:
            path = inbox.save(Path(tmp) / "nested" / "inbox.json")
            self.assertTrue(path.exists())

            reopened = open_inbox(path)
            self.assertIsInstance(reopened, Inbox)
            self.assertEqual(reopened.email, inbox.email)
            self.assertEqual(reopened.provider, "maildrop")
            self.assertIsNotNone(reopened._client)

    def test_open_from_dict_and_json(self):
        payload = {
            "email": "sample@grabmail.io",
            "provider": "grabmail",
            "raw": {"mailbox": "sample", "domain": "grabmail.io"},
        }
        for source in (payload, json.dumps(payload)):
            reopened = open_inbox(source)
            self.assertEqual(reopened.email, "sample@grabmail.io")
            self.assertEqual(reopened.raw["domain"], "grabmail.io")

    def test_stateless_providers_resume(self):
        for name in STATELESS:
            with self.subTest(provider=name):
                provider = get_provider(name)
                self.assertTrue(provider.supports_resume)
                inbox = provider.resume(email=f"sample@{_domain_for(name)}")
                self.assertEqual(inbox.email, f"sample@{_domain_for(name)}")
                self.assertIsNotNone(inbox._client)

    def test_mail_tm_needs_password_or_token(self):
        with self.assertRaises(TempMailError):
            open_inbox({"email": "sample@mail.tm", "provider": "mail_tm", "raw": {}})

    def test_provider_state_required(self):
        with self.assertRaises(TempMailError):
            open_inbox({"email": "sample@example.com", "provider": "ta_easy", "raw": {}})
        with self.assertRaises(TempMailError):
            open_inbox({"email": "sample@example.com", "provider": "guerrilla", "raw": {}})
        with self.assertRaises(TempMailError):
            open_inbox(
                {"email": "sample@example.com", "provider": "temp_mail_org", "raw": {}}
            )

    def test_unknown_provider(self):
        with self.assertRaises(TempMailError):
            open_inbox({"email": "a@b.c", "provider": "nope", "raw": {}})

    def test_missing_fields(self):
        with self.assertRaises(TempMailError):
            open_inbox({"provider": "maildrop", "raw": {}})
        with self.assertRaises(TempMailError):
            open_inbox({"email": "a@b.c", "raw": {}})

    def test_registry_contains_new_providers(self):
        names = set(list_providers())
        self.assertTrue(
            {"inboxes", "harakirimail", "temp_mail_org", "mailshelf", "onetime_mail", "suteado"}
            <= names
        )

    def test_mailshelf_resume_needs_inbox_id(self):
        provider = get_provider("mailshelf")
        self.assertTrue(provider.supports_resume)
        with self.assertRaises(TempMailError):
            open_inbox({"email": "a@b.c", "provider": "mailshelf", "raw": {}})
        inbox = open_inbox(
            {"email": "a@b.c", "provider": "mailshelf", "raw": {"inbox_id": "ms_x"}}
        )
        self.assertEqual(inbox.raw["inbox_id"], "ms_x")
        self.assertIsNotNone(inbox._client)

    def test_onetime_mail_resume_needs_cookies(self):
        with self.assertRaises(TempMailError):
            open_inbox({"email": "a@1t-mail.com", "provider": "onetime_mail", "raw": {}})
        inbox = open_inbox(
            {
                "email": "a@1t-mail.com",
                "provider": "onetime_mail",
                "raw": {"cookies": {"account": "x", "account_sig": "y"}},
            }
        )
        self.assertEqual(inbox.raw["cookies"]["account"], "x")
        self.assertIsNotNone(inbox._client)

    def test_suteado_requires_token(self):
        provider = get_provider("suteado")
        self.assertTrue(provider.supports_resume)
        with self.assertRaises(TempMailError):
            provider.create_email()
        with self.assertRaises(TempMailError):
            open_inbox({"email": "a@pocomail.tokyo", "provider": "suteado", "raw": {}})
        inbox = open_inbox(
            {"email": "a@pocomail.tokyo", "provider": "suteado", "raw": {"token": "t"}}
        )
        self.assertEqual(inbox.raw["token"], "t")
        self.assertIsNotNone(inbox._client)


def _domain_for(name: str) -> str:
    return {
        "maildrop": "maildrop.cc",
        "grabmail": "grabmail.io",
        "catchmail": "catchmail.io",
        "mail_cx": "mail.cx",
        "mailforspam": "mailforspam.com",
        "temp_mail_io": "temp-mail.io",
        "inboxes": "inboxes.com",
        "harakirimail": "harakirimail.com",
    }[name]


if __name__ == "__main__":
    unittest.main()
