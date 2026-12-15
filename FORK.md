# このフォークについて（lockdlock/papertree）

このリポジトリは、[sommer79/papertree](https://github.com/sommer79/papertree) のフォークです。
原作の PaperTree（paperless-ngx の文書をフォルダツリーで閲覧するための、読み取り専用の画面）に、
日本語訳と、組織で使うための機能（共有ツリーとフォルダごとの権限）を追加しています。

*English summary: this fork adds a Japanese translation, a shared folder tree with
per-folder permissions (read / edit / manage, inherited from the parent folder,
granted to Paperless groups or users), an admin-defined theme color, and an
installation guide for Paperless-ngx installed natively in a Proxmox LXC behind
Apache2. PaperTree stays read-only towards Paperless.*

## ブランチ

| ブランチ | 内容 |
| --- | --- |
| `main` | 原作者の版と同じ |
| `claude/ja-translation` | 原作者の版＋日本語訳＋日本語の導入手順書 |
| `claude/shared-tree` | 上記すべて＋共有ツリーと権限＋テーマカラー（**推奨**） |

導入手順は [deploy/INSTALL-proxmox-lxc-apache.ja.md](deploy/INSTALL-proxmox-lxc-apache.ja.md) を参照してください。

## 追加した機能

### 1. 日本語訳

- 画面のすべての文言を日本語に翻訳しました（`web/sprachen/ja.json`）。
- 用語は paperless-ngx の日本語画面に合わせています（例：correspondent＝発信元、document type＝ドキュメントタイプ）。
  ただし storage path は、PaperTree の「フォルダー」と区別するため「ストレージパス」としています。
- アイコン検索用のキーワードは、直訳ではなく日本語で実際に入力しそうな言葉にしています（例：確定申告、車検）。
- 表示言語は、原作と同じく paperless の利用者設定に従います。

### 2. 共有ツリーとフォルダごとの権限

原作では、フォルダツリーは利用者ごとに分かれていて、他の人と共有できません。
このフォークでは、全員で使う「共有ツリー」を、従来の「個人ツリー」と並べて使えるようにしました。

- サイドバーに「共有」と「個人」の2つの区画を表示します。各区画の見出しの横の「＋」でフォルダを作ります。
- 共有ツリーの最上位にフォルダを作れるのは管理者（paperless のスーパーユーザー）だけです。
- 権限は3段階です：**閲覧**（見る）／**編集**（変更・サブフォルダーの作成・並べ替え）／**管理**（削除・移動・権限の設定）。
- 権限は paperless の**グループ**（必要に応じて個別の**ユーザー**）に割り当てます。
- 初期値は「親フォルダーから引き継ぐ」で、必要なフォルダだけ個別に設定します。個別の設定は、引き継いだ権限を置き換えます。
- 閲覧権限のない親フォルダは表示されませんが、その下に権限のあるサブフォルダーがある場合は、
  親フォルダを「通り道」として名前だけ表示します（中身と絞り込み条件は見えません）。
- 権限の確認は、画面だけでなくサーバー側でも行います。

### 3. テーマカラー

- 設定画面（管理者のみ）で、PaperTree の強調色を全員共通で設定できます（色の選択、`#rrggbb` の入力、リセット）。
- 未設定の場合は PaperTree の既定の色です。参考として、paperless-ngx 側のテーマカラーの色番号を欄の下に表示します。
- ダークモード（明るい／暗い表示）は、paperless の利用者設定に従います。

### 4. 導入手順とバックアップ（Docker を使わない環境向け）

- Proxmox VE Helper Scripts で導入した paperless-ngx（LXC、Docker なし、Apache2 で HTTPS 公開）向けの手順書を追加しました。
- Docker を使わない環境向けのバックアップスクリプト（SQLite のオンラインバックアップ）を追加しました。

## 変更した箇所

| 区分 | ファイル | 内容 |
| --- | --- | --- |
| 日本語訳 | `web/sprachen/ja.json` | 新規 |
| | `web/js/sprache.js`、`app/sprache.py`、`tests/test_sprachen.py` | 使える言語に `ja` を追加 |
| 共有ツリー・権限 | `app/rechte.py` | 新規：権限の判定（引き継ぎ・通り道） |
| | `app/db.py` | 共有フォルダ（持ち主ID 0）、権限の列、全員共通の設定の表を追加（起動時に自動で追加） |
| | `app/main.py` | ツリーの API を共有ツリーと権限に対応、グループ・ユーザー一覧の API、テーマカラーの API |
| | `app/tree.py` | フォルダに「共有」「権限」の情報を追加 |
| | `app/paperless.py` | グループ・ユーザー一覧の**読み取り**を許可、ログイン中のユーザーの所属グループとテーマ設定を取得 |
| | `web/js/baum.js`、`editor.js`、`app.js`、`api.js`、`web/index.html`、`web/stil.css` | 共有・個人の区画、権限の設定欄、権限に応じたボタン表示 |
| テーマカラー | `web/js/darstellung.js`、`einstellungen.js`、`app/sprache.py` | テーマカラーの設定欄と反映、ダークモードの連動 |
| 翻訳（6言語） | `web/sprachen/*.json` | 新機能の文言を ドイツ語・英語・フランス語・イタリア語・スペイン語・日本語 に追加 |
| 不具合の修正 | `web/stil.css` | 非表示にした要素が表示されてしまう問題（管理者以外に「設定」ボタンが見えていた）を修正 |
| テスト | `tests/test_rechte.py`、`tests/test_thema.py` | 新規 |
| 導入・運用 | `deploy/INSTALL-proxmox-lxc-apache.ja.md`、`deploy/papertree-sichern-nativ.sh` | 新規 |
| 試作（既定では無効） | `web/sidebar-link.js`、`deploy/nginx-paperless-sidebar.conf` | paperless のサイドバーに PaperTree へのリンクを差し込む試作。設定しない限り動作しません |

### 原作から変えていない点

- **paperless のデータは変更しません。** paperless への通信は、これまでどおり読み取り（GET）だけで、許可した宛先に限られます。
- ログインは、原作どおり paperless のログイン情報（セッション Cookie）をそのまま使います。
- データベースは、原作どおり SQLite です。
- 個人ツリーの動作、フォルダの絞り込み条件・引き継ぎ・自動サブフォルダー・タブなどの機能は変えていません。

## 注意

- このフォークの追加機能は、原作者が作ったものではありません。不具合の報告は、原作者ではなくこのフォークにお願いします。
- 共有ツリーの改修は広い範囲に及ぶため、原作者の更新を取り込むときに競合の解消が必要になることがあります。
- 原作者は paperless-ngx 3.1.3 を基準に作っています。paperless の大きな更新のあとは、動作を確認してください。

## 謝辞

PaperTree を作り、公開してくださった原作者の Sascha Sommer 氏（[@sommer79](https://github.com/sommer79)）に感謝します。
「paperless のデータを一切変更しない」「paperless の権限とログインをそのまま使う」という明快な設計と、
丁寧に書かれたコード・テスト・ドキュメントのおかげで、このフォークの機能を安全に追加できました。

## ライセンス

原作と同じく [Apache License 2.0](LICENSE) です。このフォークで変更・追加したファイルは、上の「変更した箇所」のとおりです。
