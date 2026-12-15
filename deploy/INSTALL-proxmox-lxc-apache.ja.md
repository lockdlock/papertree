# PaperTree 導入手順：Proxmox LXC（Helper Scripts 版 paperless-ngx）＋ Apache2

Docker を使わない paperless-ngx（Proxmox VE Helper Scripts で導入したもの）に、
このフォーク版の PaperTree（共有ツリー・権限・日本語対応）を追加する手順です。
付属の `deploy/install.sh` は Docker 前提のため使いません。

## 1. 前提と構成

| 項目 | 内容 |
| --- | --- |
| paperless-ngx | 同じ LXC 内の `/opt/paperless` にあり、ポート8000で稼働（Helper Scripts の標準） |
| 公開アドレス | `https://ppnx.tslab.local`（Apache2 が HTTPS で受け、ポート8000へ転送） |
| PaperTree | `/opt/papertree` に入れ、`127.0.0.1:8080` で稼働（外部には直接公開しない） |
| ブランチ | `claude/shared-tree`（日本語訳・共有ツリー・権限・テーマカラーを含む） |
| データベース | SQLite 1ファイル：`/opt/papertree_data/papertree.sqlite3`（個人ツリー・共有ツリー・権限・設定） |
| ロゴ | `/opt/papertree_data/logos` |
| 公開 URL | `https://ppnx.tslab.local/papertree/` |

```
ブラウザ ──HTTPS──> Apache2 (:443)
                     ├─ /papertree/ ──> PaperTree (127.0.0.1:8080) ──> paperless (127.0.0.1:8000)
                     ├─ /ws/        ──> paperless (127.0.0.1:8000, WebSocket)
                     └─ /           ──> paperless (127.0.0.1:8000)
```

- PaperTree は paperless のログイン情報（セッション Cookie）をそのまま使います。
  そのため、paperless と **同じアドレスの `/papertree/`** で公開する必要があります。
- PaperTree が paperless に送るのは読み取りのリクエストだけで、paperless のデータは変更しません。
- データベースは SQLite のまま運用します（PostgreSQL は使いません）。
  保存するのはフォルダの定義と設定だけで、書き込みも少なく、1つの LXC・1プロセスで動くためです。

以降の操作は、LXC コンテナに root でログインして行います。

## 2. PaperTree の導入

```bash
apt install -y git python3-venv
```

```bash
git clone -b claude/shared-tree https://github.com/lockdlock/papertree.git /opt/papertree
```

```bash
cd /opt/papertree && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && mkdir -p /opt/papertree_data
```

## 3. 自動起動の設定（systemd）

```bash
cat >/etc/systemd/system/papertree.service <<'EOF'
[Unit]
Description=PaperTree
After=network.target paperless-webserver.service

[Service]
WorkingDirectory=/opt/papertree
Environment=PAPERTREE_PAPERLESS_URL=http://127.0.0.1:8000
Environment=PAPERTREE_PAPERLESS_PUBLIC_URL=https://ppnx.tslab.local
Environment=PAPERTREE_DB=/opt/papertree_data/papertree.sqlite3
ExecStart=/opt/papertree/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8080 --proxy-headers --forwarded-allow-ips 127.0.0.1
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload && systemctl enable --now papertree
```

起動を確認します。`{"stand":"gut",...}` と表示されれば、PaperTree 本体は起動しています。

```bash
curl -s http://127.0.0.1:8080/gesund
```

| 設定 | 意味 |
| --- | --- |
| `PAPERTREE_PAPERLESS_URL` | PaperTree が paperless に接続する内部のアドレス |
| `PAPERTREE_PAPERLESS_PUBLIC_URL` | 画面の「Paperless」ボタンの行き先 |
| `PAPERTREE_DB` | データベース（SQLite）のファイル |

初回起動時に、データベースの表と列（共有ツリーの権限、全員共通の設定）が自動で作られます。

## 4. Apache2 の設定

先にバックアップを取ります。

```bash
cp /etc/apache2/sites-available/paperless-ssl.conf /etc/apache2/sites-available/paperless-ssl.conf.bak
```

`/etc/apache2/sites-available/paperless-ssl.conf` を編集し、`ProxyRequests Off` の直後
（**`ProxyPass /ws/` と `ProxyPass /` より前**）に次を追加します。

```apache
    # PaperTree（ProxyPass / より前に置くこと）
    RedirectMatch 301 ^/papertree$ /papertree/
    ProxyPass        /papertree/  http://127.0.0.1:8080/ flushpackets=on timeout=120
    ProxyPassReverse /papertree/  http://127.0.0.1:8080/
    <Location /papertree/>
        RequestHeader set X-Forwarded-Prefix "/papertree"
    </Location>
```

追加後の全体は次のようになります。

```apache
<VirtualHost *:443>
    ServerName ppnx.tslab.local

    SSLEngine on
    SSLCertificateFile /etc/ssl/certs/ppnx.tslab.local-Int-chain.crt
    SSLCertificateKeyFile /etc/ssl/private/ppnx.tslab.local.key.pem

    ProxyPreserveHost On
    ProxyRequests Off

    # PaperTree（ProxyPass / より前に置くこと）
    RedirectMatch 301 ^/papertree$ /papertree/
    ProxyPass        /papertree/  http://127.0.0.1:8080/ flushpackets=on timeout=120
    ProxyPassReverse /papertree/  http://127.0.0.1:8080/
    <Location /papertree/>
        RequestHeader set X-Forwarded-Prefix "/papertree"
    </Location>

    # WebSocket
    ProxyPass        /ws/  http://127.0.0.1:8000/ws/ upgrade=websocket
    ProxyPassReverse /ws/  http://127.0.0.1:8000/ws/

    # 通常のHTTP
    ProxyPass / http://127.0.0.1:8000/
    ProxyPassReverse / http://127.0.0.1:8000/

    RequestHeader set X-Forwarded-Proto "https"
    RequestHeader set X-Forwarded-Port "443"
</VirtualHost>
```

設定を検査し、問題がなければ再読み込みします。

```bash
apachectl configtest && systemctl reload apache2
```

`configtest` でエラーが出た場合は、再読み込みせずにバックアップから戻してください
（再読み込みしなければ、今の paperless の表示には影響しません）。

```bash
cp /etc/apache2/sites-available/paperless-ssl.conf.bak /etc/apache2/sites-available/paperless-ssl.conf
```

## 5. 動作確認

1. `https://ppnx.tslab.local/` で paperless に**管理者**でログインする。
2. `https://ppnx.tslab.local/papertree/` を開く（更新後は Ctrl＋F5 で再読み込み）。
3. サイドバーに「共有」と「個人」の見出しがあり、それぞれの横に「＋」があることを確認する。
4. 「共有」の「＋」でフォルダを作り、編集画面の「権限」でグループを設定して保存する。
5. 別のブラウザ（またはシークレットウィンドウ）で一般ユーザーとしてログインし、権限どおりに見えることを確認する。
   - 「共有」の横に「＋」が表示されない。
   - 権限のないフォルダは表示されない（権限のあるサブフォルダがあれば、通り道として名前だけ表示）。
6. 「設定」（管理者のみ）でテーマカラーを入力し、その下に paperless-ngx の色番号が表示されることを確認する。

表示言語は、paperless の利用者設定に従います（日本語を選んでいれば日本語）。
ダークモード（明るい／暗い表示）も paperless の利用者設定に従います。

## 6. 共有ツリーと権限の使い方

### 個人ツリーと共有ツリー

| 区画 | 見える人 | 作れる人 |
| --- | --- | --- |
| 共有 | 権限のある全員 | 最上位：管理者のみ／サブフォルダー：「編集」以上の権限がある人 |
| 個人 | 本人のみ | 本人 |

### 権限（3段階）

| 権限 | できること |
| --- | --- |
| 閲覧 | フォルダを見る、ドキュメントを開く |
| 編集 | 閲覧に加えて、フォルダの変更、サブフォルダーの作成、並べ替え |
| 管理 | 編集に加えて、削除、別の場所への移動、権限の設定 |

- 権限は paperless の**グループ**（必要に応じて個別の**ユーザー**）に割り当てます。
- 初期値は「親フォルダーから引き継ぐ」です。必要なフォルダだけ「このフォルダーで個別に設定する」に切り替えます。
  個別の設定は、引き継いだ権限に追加されるのではなく、**置き換わります**。
- どこにも権限の設定がない場合は、全員が閲覧でき、管理者はすべての操作ができます。
- paperless の管理者（スーパーユーザー）は、権限の設定に関係なくすべての操作ができます。
- 閲覧権限のない親フォルダは表示されません。ただし、その下に権限のあるサブフォルダーがあれば、
  親フォルダは**通り道として名前だけ**表示されます（中身と絞り込み条件は見えません）。
- 削除には、そのフォルダと配下すべてのフォルダの「管理」権限が必要です。

### 注意

- **フォルダの権限は、ドキュメントの権限ではありません。** フォルダの権限で制御できるのは「フォルダが見えるか」だけで、
  ドキュメントそのものを見られるかどうかは、引き続き paperless の権限で決まります。
  部署ごとの paperless のグループ権限と、PaperTree のフォルダ権限は、同じグループでそろえて運用してください。
- **共有フォルダの名前は、閲覧権限のある人と、通り道として見える人に表示されます。**
  機密性のある言葉をフォルダ名に使わないでください。
- 共有フォルダの「ダッシュボードに表示」や並び順は、全員共通の設定です。
- 画面の「エクスポート」「インポート」は個人ツリーが対象です。

## 7. paperless-ngx を更新したときの影響

| 項目 | 影響 | 理由 |
| --- | --- | --- |
| PaperTree 本体・データ | なし | Helper Scripts の更新が入れ替えるのは `/opt/paperless`（`paperless.conf` は退避・復元）。`/opt/papertree` と `/opt/papertree_data` には触れない |
| Python 環境 | なし | paperless は uv が管理する専用の Python を使う。PaperTree は OS 標準の python3 で作った専用の仮想環境を使うため、互いに干渉しない |
| Apache2 の設定 | なし | Helper Scripts は Apache2 を管理していないため、更新で書き換わらない |
| 更新中の動作 | 一時停止 | 更新中は paperless が止まるため、PaperTree もエラー表示になる。paperless が起動すれば自動で復帰する |
| paperless の API の変更 | **要確認** | 下記参照 |

**API の変更が最大のリスクです。**

- PaperTree は paperless の API（文書の検索条件、並び順、カスタムフィールドの検索、ユーザー設定、グループ・ユーザー一覧）を
  使っており、原作者は paperless 3.1.3 を基準に作っています（README の「Assumptions made about Paperless 3.1.3」参照）。
- PaperTree は API のバージョンを指定していないため、paperless の既定バージョン（paperless 3.6.0 時点では 10）が使われます。
  paperless の大きな更新で仕様が変わると、一部のフォルダが空になる、並べ替えが効かない、権限設定でグループ名が出ないなどの
  不具合が出る可能性があります。
- paperless のデータが壊れることはありません（PaperTree は読むだけのため）。

**運用ルール（推奨）**

1. paperless を更新する前に、Proxmox で LXC のスナップショットを取る。
2. 更新後に、PaperTree の主なフォルダ（共有・個人）をいくつか開いて表示を確認する。
3. 不具合があれば、スナップショットに戻すか、PaperTree だけ停止して paperless は使い続ける。

```bash
systemctl stop papertree
```

## 8. PaperTree の更新

```bash
cd /opt/papertree && git pull --ff-only && .venv/bin/pip install -r requirements.txt && systemctl restart papertree
```

```bash
git -C /opt/papertree log --oneline -1
```

- 更新前に、LXC のスナップショットを取ってください。データベースの構造は起動時に自動で更新されます。
- 原作者の更新を取り込むには、フォーク（`lockdlock/papertree`）を元のリポジトリ（`sommer79/papertree`）と同期し、
  `claude/shared-tree` に反映してから実行します。共有ツリーの改修で変更箇所が多いため、競合の解消が必要になることがあります。

## 9. バックアップ

PaperTree のデータは `/opt/papertree_data`（SQLite のファイル1つとロゴ）だけで、LXC の中にあります。
**Proxmox の LXC バックアップ（vzdump）に含まれるので、PaperTree のための追加のバックアップは不要です。**

- スナップショット方式（ZFS・LVM-thin など）や停止・一時停止方式のバックアップでは、SQLite のファイルは
  「電源が切れた瞬間」と同じ状態で保存されます。SQLite はこの状態から正しく復旧できる設計なので、データは壊れません。
- PaperTree を更新する前や、共有ツリーを大きく整理する前は、LXC のスナップショットを取ってください。

### PaperTree のデータだけを戻す（共有フォルダを誤って消したときなど）

LXC ごと復元すると、その後に登録した paperless のドキュメントまで巻き戻ります。
PaperTree のデータだけを戻したい場合は、vzdump のバックアップファイル（`vzdump-lxc-<ID>-<日時>.tar.zst`）から取り出します。

1. Proxmox ホストで取り出す（バックアップの保存場所は環境に合わせてください）。

```bash
mkdir -p /tmp/pt-restore && tar -xf /var/lib/vz/dump/vzdump-lxc-<ID>-<日時>.tar.zst -C /tmp/pt-restore ./opt/papertree_data
```

2. 取り出した `/tmp/pt-restore/opt/papertree_data` の中身（`papertree.sqlite3`、`-wal` ファイルがあればそれも、`logos`）を、
   LXC の中の作業用フォルダ（例：`/root/pt-restore`）にコピーする（`pct push` や scp など）。
3. LXC の中で PaperTree を止めて入れ替え、起動する。

```bash
systemctl stop papertree
```

```bash
cp -a /root/pt-restore/. /opt/papertree_data/
```

```bash
systemctl start papertree
```

## 10. うまく動かないとき

| 症状 | 確認すること |
| --- | --- |
| `/papertree/` を開くと paperless の「見つかりません」になる | Apache の追記が `ProxyPass /` より後ろにある |
| 502 / 503 エラー | PaperTree が止まっている。下記のログを確認する |
| ログイン画面に戻される・何も表示されない | `https://ppnx.tslab.local/` で先に paperless にログインしているか |
| 画面が古いまま | Ctrl＋F5 で再読み込みする |
| 権限設定でグループ名が「#10」のように番号で出る | 操作しているユーザーに paperless のグループ閲覧権限がない（管理者で設定すれば名前で出る） |
| 共有フォルダが見えない | そのユーザーの所属グループに「閲覧」以上の権限があるか、親フォルダの設定を引き継いでいないか |
| PDF のプレビューが遅い | `flushpackets=on` が付いているか |

```bash
systemctl status papertree --no-pager
```

```bash
journalctl -u papertree -n 30 --no-pager
```

```bash
tail -n 20 /var/log/apache2/error.log
```

## 11. 元に戻す（アンインストール）

1. `paperless-ssl.conf` から PaperTree の行を削除する（またはバックアップに戻す）。
2. Apache を再読み込みし、PaperTree を停止・削除する。

```bash
apachectl configtest && systemctl reload apache2
```

```bash
systemctl disable --now papertree && rm -f /etc/systemd/system/papertree.service && systemctl daemon-reload
```

```bash
rm -rf /opt/papertree
```

フォルダツリー（共有・個人）と設定も消す場合のみ、次を実行します。

```bash
rm -rf /opt/papertree_data
```
