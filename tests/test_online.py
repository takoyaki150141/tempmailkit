"""
ネットワークを使う確認用テスト。

実行:
    $env:TEMPMAIL_ONLINE=1
    python -m unittest discover -s tests -p "test_online.py" -v

外部サービスの都合で落ちることがあるので、通常のテストからは切り離してある。
"""

import os
import unittest

from tempmailkit import Inbox, get_provider, open_inbox

ONLINE = os.environ.get("TEMPMAIL_ONLINE") not in (None, "", "0")


@unittest.skipUnless(ONLINE, "TEMPMAIL_ONLINE=1 のときだけ実行する")
class OnlineTests(unittest.TestCase):
    def test_stateless_providers_create_read_resume(self):
        for name in ("maildrop", "inboxes", "harakirimail"):
            with self.subTest(provider=name):
                inbox = get_provider(name).create_email()
                self.assertIn("@", inbox.email)

                messages = inbox.get_messages()
                self.assertIsInstance(messages, list)

                reopened = open_inbox(inbox.to_dict())
                self.assertEqual(reopened.email, inbox.email)
                self.assertIsInstance(reopened.get_messages(), list)

    def test_mail_tm_relogin_with_password(self):
        provider = get_provider("mail_tm")
        inbox = provider.create_email()
        password = inbox.raw["password"]

        relogged = get_provider("mail_tm").resume(inbox.email, password=password)
        self.assertTrue(relogged.raw["token"])
        self.assertIsInstance(relogged.get_messages(), list)

        via_token = get_provider("mail_tm").resume(inbox.email, token=inbox.raw["token"])
        self.assertIsInstance(via_token.get_messages(), list)

    def test_temp_mail_org_create_read_resume(self):
        inbox = get_provider("temp_mail_org").create_email()
        self.assertIsInstance(inbox.get_messages(), list)

        reopened = open_inbox(inbox.to_dict())
        self.assertIsInstance(reopened.get_messages(), list)

    def test_mailshelf_create_read_resume(self):
        inbox = get_provider("mailshelf").create_email()
        self.assertIn("@", inbox.email)
        self.assertIsInstance(inbox.get_messages(), list)

        reopened = open_inbox(inbox.to_dict())
        self.assertEqual(reopened.email, inbox.email)
        self.assertIsInstance(reopened.get_messages(), list)

    def test_dropmail_resume(self):
        inbox = get_provider("dropmail").create_email()
        reopened = open_inbox(inbox.to_dict())
        self.assertEqual(reopened.email, inbox.email)
        self.assertIsInstance(reopened.get_messages(), list)

    def test_save_and_reopen(self):
        import tempfile

        inbox = get_provider("inboxes").create_email()
        with tempfile.TemporaryDirectory() as tmp:
            path = inbox.save(os.path.join(tmp, "inbox.json"))
            reopened = open_inbox(path)
            self.assertEqual(reopened.email, inbox.email)
            self.assertIsInstance(reopened, Inbox)


if __name__ == "__main__":
    unittest.main()
