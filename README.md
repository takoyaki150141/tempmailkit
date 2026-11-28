# tempmail-client

複数の使い捨てメール(temp mail)サービスを、共通インターフェースで扱うPythonライブラリです。

## 対応プロバイダー

| 名前 | サービス | 認証 |
|---|---|---|
| `temp_mail_io` | api.internal.temp-mail.io | 不要 |
| `mail_tm` | mail.tm | 自動でアカウント発行・トークン取得 |
| `dropmail` | dropmail.me | 公式GraphQL API（サイト内トークン自動生成） |
| `guerrilla` | guerrillamail.com | 不要（セッション方式、約1時間で失効） |
| `maildrop` | maildrop.cc | 不要（任意のメールボックス名。公開・誰でも読める） |
| `grabmail` | grabmail.io / mixozia.com / linqmail.com | 不要（1アドレス毎秒1リクエスト制限） |
| `catchmail` | catchmail.io | 不要 |
| `mailforspam` | mailforspam.com | 不要（公開メールボックス） |
| `ta_easy` | ta-easy.com | 不要（発行時にトークン取得、Origin/Referer 必須） |
| `mail_cx` | mail.cx | 不要（X-Client-ID に UUID、空受信箱は 204） |

### `maildrop` の注意点

maildrop.cc はメールボックス名を知っていれば誰でも読めます。機密性のある用途には使わないでください。

## インストール

```bash
pip install .
```

または zip を展開して `tempmail_client` ディレクトリをそのままプロジェクトに置いてください。

## 使い方

サイトごとにクラスを直接インポートするだけで使えます。

```python
from tempmail_client import Guerrilla, TempMailError
# 他には MailTm / TempMailIO / GrabMail なども同じように使えます

client = Guerrilla()

# 1. メールアドレスを発行
inbox = client.create_email()
print("発行したアドレス:", inbox.email)   # print(inbox) でも可

# 2. 受信メッセージ一覧を取得
messages = inbox.get_messages()          # client.get_messages(inbox) と同じ
for m in messages:
    print(m.id, m.sender, m.subject)

# 3. 新着が届くまで待つ（ポーリング）— Inbox から直接呼べる
try:
    msg = inbox.wait_for_message(timeout=60, interval=2)
    print("新着:", msg.subject, msg.body_text)
except TempMailError as e:
    print("タイムアウトまたはエラー:", e)
```

`Inbox` にクライアントが紐づいているため、`get_messages()` / `wait_for_message()` は
`inbox` から直接呼び出せます。`client.get_messages(inbox)` の形でも動作します。

サイトを切り替えたいときはインポートするクラスを変えるだけです。

```python
from tempmail_client import MailTm
client = MailTm()
```

文字列でプロバイダーを選びたい場合は `get_provider()` も使えます（動的に切り替えたい場合など）。

```python
from tempmail_client import get_provider, list_providers

print(list_providers())      # 現在の対応一覧
client = get_provider("grabmail")
```

### ワンショットで使う

「発行して新着を待つ」だけならトップレベル関数が楽です。

```python
from tempmail_client import new_inbox, receive

inbox = new_inbox("temp_mail_io")       # クライアント付き Inbox を発行
print(inbox.email)

msg = receive("temp_mail_io", timeout=120)   # 発行 → 新着1件を待って返す
print(msg.subject, msg.body_text)
```

## 共通データ型

- `Inbox(email, provider, raw)` — 発行されたメールアドレスとプロバイダー固有情報
- `Message(id, sender, subject, body_text, body_html, created_at, raw)` — 正規化されたメッセージ

`raw` には各プロバイダーの元レスポンスがそのまま入っているので、独自フィールドが必要な場合はそこから参照できます。

`Inbox` にはクライアントが紐づいており、`get_messages()` / `wait_for_message(timeout=..., predicate=...)` / `delete()` を直接呼べます。`str(inbox)` でメールアドレスが返ります。

## 共通メソッド（全プロバイダー共通）

| メソッド | 説明 |
|---|---|
| `create_email(**kwargs)` | 新しいメールアドレスを発行し `Inbox` を返す |
| `get_messages(inbox)` | 受信メッセージ一覧を `List[Message]` で取得（`inbox.get_messages()` でも可） |
| `wait_for_message(inbox, timeout=60, interval=2, predicate=None)` | 新着メッセージが届くまでポーリング待機（`inbox.wait_for_message(...)` でも可） |
| `new_inbox(provider, **kwargs)` | プロバイダー名から受信箱を発行してクライアント付き `Inbox` を返す |
| `receive(provider, timeout=60, interval=2, predicate=None, **kwargs)` | 発行してから新着1件が届くまで待ち `Message` を返す |

`predicate` に `Callable[[Message], bool]` を渡すと、条件（例: 件名に特定の文字列を含む）を満たす最初のメッセージまで待てます。

```python
msg = client.wait_for_message(
    inbox, timeout=120, predicate=lambda m: "認証コード" in m.subject
)
```

## 新しいプロバイダーの追加方法

`tempmail_client/providers/` に `TempMailProvider` を継承したクラスを作り、
`create_email()` と `get_messages()` を実装して `providers/__init__.py` の
`PROVIDERS` に登録するだけで、他のサービスも同じインターフェースで使えるようになります。

```python
from tempmail_client.base import TempMailProvider, Inbox, Message

class MyServiceProvider(TempMailProvider):
    name = "my_service"

    def create_email(self, **kwargs):
        ...
        return Inbox(email=..., provider=self.name, raw=...)

    def get_messages(self, inbox):
        ...
        return [Message(...), ...]
```

## 注意事項

- 各サービスのAPI仕様は予告なく変更される場合があります。
- 利用規約・レート制限は各サービス（temp-mail.io / mail.tm / tempmail.lol / dropmail.me）の規定に従ってください。
