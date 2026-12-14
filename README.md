# tempmailkit

複数の使い捨てメール(temp mail)サービスを、共通インターフェースで扱うPythonライブラリです。

## 対応プロバイダー

| 名前 | サービス | 認証 | 後から開き直すのに必要なもの |
|---|---|---|---|
| `temp_mail_io` | api.internal.temp-mail.io | 不要 | アドレス |
| `mail_tm` | mail.tm | アカウント発行・トークン取得 | アドレス + password（または token） |
| `dropmail` | dropmail.me | 公式GraphQL API（トークン自動生成） | アドレス + session_id |
| `guerrilla` | guerrillamail.com | 不要（約1時間で失効） | アドレス + sid_token |
| `maildrop` | maildrop.cc | 不要（公開・誰でも読める） | アドレス |
| `grabmail` | grabmail.io / mixozia.com / linqmail.com | 不要（毎秒1リクエスト制限） | アドレス |
| `catchmail` | catchmail.io | 不要 | アドレス |
| `mailforspam` | mailforspam.com | 不要（公開メールボックス） | アドレス |
| `ta_easy` | ta-easy.com | 不要（Origin / Referer 必須） | アドレス + token |
| `mail_cx` | mail.cx | 不要（X-Client-ID に UUID） | アドレス |
| `inboxes` | inboxes.com（getnada.com など） | 不要（公開メールボックス） | アドレス |
| `harakirimail` | harakirimail.com | 不要（公開メールボックス） | アドレス |
| `temp_mail_org` | temp-mail.org | 不要（発行時にトークン取得） | アドレス + token |
| `mailshelf` | mikiya-webdesign.com/mailshelf | 不要（WordPress REST + nonce） | アドレス + inbox_id |
| `onetime_mail` | onetime-mail.com | 不要（Cookie でアカウント管理） | アドレス + cookies |
| `suteado` | suteado.jp | 発行時のみ Cloudflare Turnstile | アドレス + token |

`mailshelf` / `onetime_mail` / `suteado` は日本語の使い捨てメールサービスです。
`mailshelf` は有効期間が約1時間、`suteado` は約10分（延長可）です。
`onetime_mail` は1日100件のIP上限があり、サイト側が不安定な時間帯があります。
`suteado` の発行は Turnstile のトークンが必要なので、ブラウザで発行済みの受信箱を
`resume()` で開く使い方が現実的です。

`maildrop` / `inboxes` / `harakirimail` などは、メールボックス名を知っていれば誰でも読めます。機密性のある用途には使わないでください。

## インストール

```bash
pip install git+https://github.com/takoyaki150141/tempmailkit.git
```

リポジトリを clone した場合は `pip install .` でも入ります。
zip を展開して `tempmailkit` ディレクトリをそのままプロジェクトに置いても動きます。

## 使い方

サイトごとにクラスを直接インポートするだけで使えます。

```python
from tempmailkit import TempMailOrg, TempMailError
# 他には MailTm / TempMailIO / Inboxes / HarakiriMail なども同じように使える

client = TempMailOrg()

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

文字列でプロバイダーを選びたい場合は `get_provider()` を使います。

```python
from tempmailkit import get_provider, list_providers

print(list_providers())
client = get_provider("inboxes")
```

### アドレスの名前を指定する

公開メールボックスのプロバイダーは、ローカル部を自分で決められます。

```python
inbox = get_provider("inboxes").create_email(
    user="my-sample", domain="getnada.com"
)
print(inbox.email)   # my-sample@getnada.com
```

## 再ログイン（保存したアドレスを開き直す）

`Inbox` を保存しておけば、別のプロセスや翌日でも同じ受信箱を開けます。
保存先には `provider` と `raw`（トークン、パスワード、セッションID など）が入ります。

```python
from tempmailkit import open_inbox

inbox = client.create_email()
inbox.save("inbox.json")        # パスは自動作成

# 別プロセス・後日
inbox = open_inbox("inbox.json")
print(inbox.email)
print(inbox.get_messages())
```

`open_inbox()` は `Inbox`、`to_dict()` の結果、JSON 文字列、JSON ファイルのパスを受け取ります。
`raw` の中身がそのまま `resume()` に渡るので、プロバイダーごとの違いを意識せずに済みます。

個別に開き直すこともできます。

```python
from tempmailkit import MailTm, get_provider

# mail.tm は保存したパスワードでトークンを取り直す
inbox = MailTm().login("sample@mail.tm", "保存したパスワード")

# トークンを持っているならそれを使う
inbox = get_provider("temp_mail_org").resume("sample@...", token="...")

# アドレスだけで読めるプロバイダー
inbox = get_provider("maildrop").resume("sample@maildrop.cc")

# mailshelf は inbox_id で開き直す（Cookie 不要）
inbox = get_provider("mailshelf").resume("sample@rover.info", inbox_id="ms_...")

# onetime_mail は発行時の Cookie を渡す（save() した raw をそのまま使える）
inbox = get_provider("onetime_mail").resume("sample@1t-mail.com", cookies={...})

# suteado はブラウザの localStorage にある token を渡す
inbox = get_provider("suteado").resume("sample@pocomail.tokyo", token="...")
```

再ログインに対応しているかは `provider.supports_resume` で分かります。
トークンの期限切れなどで読めなくなった場合は、`resume()` をもう一度呼んでください。

### ワンショットで使う

「発行して新着を待つ」だけならトップレベル関数が楽です。

```python
from tempmailkit import new_inbox, receive

inbox = new_inbox("temp_mail_io")       # クライアント付き Inbox を発行
print(inbox.email)

msg = receive("temp_mail_io", timeout=120)   # 発行 → 新着1件を待って返す
print(msg.subject, msg.body_text)
```

## 共通データ型

- `Inbox(email, provider, raw)` — 発行されたメールアドレスとプロバイダー固有情報
- `Message(id, sender, subject, body_text, body_html, created_at, raw)` — 正規化されたメッセージ

`raw` には各プロバイダーの元レスポンスがそのまま入っているので、独自フィールドが必要な場合はそこから参照できます。
`Inbox.to_dict()` / `Inbox.from_dict()` / `Inbox.save()` で JSON に保存できます。

## 共通メソッド（全プロバイダー共通）

| メソッド | 説明 |
|---|---|
| `create_email(**kwargs)` | 新しいメールアドレスを発行し `Inbox` を返す |
| `get_messages(inbox)` | 受信メッセージ一覧を `List[Message]` で取得（`inbox.get_messages()` でも可） |
| `wait_for_message(inbox, timeout=60, interval=2, predicate=None)` | 新着メッセージが届くまでポーリング待機（`inbox.wait_for_message(...)` でも可） |
| `resume(email, **state)` | 保存済みの受信箱を開き直す（対応プロバイダーのみ） |
| `new_inbox(provider, **kwargs)` | プロバイダー名から受信箱を発行してクライアント付き `Inbox` を返す |
| `receive(provider, timeout=60, interval=2, predicate=None, **kwargs)` | 発行してから新着1件が届くまで待ち `Message` を返す |
| `open_inbox(data)` | 保存した `Inbox` / dict / JSON から受信箱を復元する |

`predicate` に `Callable[[Message], bool]` を渡すと、条件（例: 件名に特定の文字列を含む）を満たす最初のメッセージまで待てます。

```python
msg = client.wait_for_message(
    inbox, timeout=120, predicate=lambda m: "認証コード" in m.subject
)
```

## 新しいプロバイダーの追加方法

`tempmailkit/providers/` に `TempMailProvider` を継承したクラスを作り、
`create_email()` と `get_messages()` を実装して `providers/__init__.py` の
`PROVIDERS` に登録するだけで、他のサービスも同じインターフェースで使えるようになります。

```python
from tempmailkit.base import Inbox, Message, TempMailProvider

class MyServiceProvider(TempMailProvider):
    name = "my_service"
    supports_resume = True

    def create_email(self, **kwargs):
        ...
        return Inbox(email=..., provider=self.name, raw=..., _client=self)

    def get_messages(self, inbox):
        ...
        return [Message(...), ...]

    def resume(self, email="", **state):
        ...
        return Inbox(email=email, provider=self.name, raw=state, _client=self)
```

`resume()` を実装すると、保存した受信箱を `open_inbox()` から開けるようになります。
認証不要でアドレスだけで読めるプロバイダーなら、`providers/_mailbox.py` の
`split_address()` を使って数行で書けます。

## テスト

```bash
python -m unittest discover -s tests -p "test_offline.py"
```

ネットワークを使う確認は次のとおりです。外部サービスの都合で落ちることがあります。

```bash
set TEMPMAIL_ONLINE=1
python -m unittest discover -s tests -p "test_online.py" -v
```

## 注意事項

- 各サービスのAPI仕様は予告なく変更される場合があります。
- 公開メールボックスは誰でも読めます。認証コードなど、他人に読まれて困る用途には使わないでください。
- 利用規約・レート制限は各サービスの規定に従ってください。
- このライブラリは各サービスとは無関係の非公式なものです。仕様変更や停止で動かなくなることがあります。

## ライセンス

MIT License。全文は [LICENSE](LICENSE) にあります。
