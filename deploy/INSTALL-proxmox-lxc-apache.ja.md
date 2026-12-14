# PaperTree 導入手順：Proxmox LXC（Helper Scripts 版 paperless-ngx）＋ Apache2

Docker を使わない paperless-ngx（Proxmox VE Helper Scripts で導入したもの）に、
PaperTree を追加する手順です。付属の `deploy/install.sh` は Docker 前提のため使いません。

## 1. 前提と構成

| 項目 | 内容 |
| --- | --- |
| paperless-ngx | 同じ LXC 内の `/opt/paperless` にあり、ポート8000で稼働（Helper Scripts の標準） |
| 公開アドレス | `https://ppnx.tslab.local`（Apache2 が HTTPS で受け、ポート8000へ転送） |
| PaperTree | `/opt/papertree` に入れ、`127.0.0.1:8080` で稼働（外部には直接公開しない） |
| PaperTree のデータ | `/opt/papertree_data`（フォルダツリーの定義とロゴ） |
| 公開 URL | `https://ppnx.tslab.local/papertree/` |

```
ブラウザ ──HTTPS──> Apache2 (:443)
                     ├─ /papertree/ ──> PaperTree (127.0.0.1:8080) ──> paperless (127.0.0.1:8000)
                     ├─ /ws/        ──> paperless (127.0.0.1:8000, WebSocket)
                     └─ /           ──> paperless (127.0.0.1:8000)
```

PaperTree は paperless のログイン情報（セッション Cookie）をそのまま使います。
そのため、paperless と **同じアドレスの `/papertree/`** で公開する必要があります。
PaperTree が paperless に送るのはデータを読むリクエストだけで、paperless のデータは変更しません。

以降の操作は、LXC コンテナに root でログインして行います。

## 2. PaperTree の導入

日本語訳を含むフォーク（`lockdlock/papertree`）のブランチ `claude/ja-translation` を使います。

```bash
apt install -y git python3-venv
```

```bash
git clone -b claude/ja-translation https://github.com/lockdlock/papertree.git /opt/papertree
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
| `PAPERTREE_PAPERLESS_PUBLIC_URL` | 画面の「Paperless で開く」ボタンの行き先 |
| `PAPERTREE_DB` | フォルダツリーを保存するデータベースのファイル |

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

1. `https://ppnx.tslab.local/` で paperless にログインする。
2. `https://ppnx.tslab.local/papertree/` を開き、PaperTree が表示されることを確認する。
3. paperless の利用者設定で表示言語が日本語になっていれば、PaperTree も日本語で表示される。

## 6. paperless-ngx を更新したときの影響

| 項目 | 影響 | 理由 |
| --- | --- | --- |
| PaperTree 本体・データ | なし | Helper Scripts の更新が入れ替えるのは `/opt/paperless`（`paperless.conf` は退避・復元）。`/opt/papertree` と `/opt/papertree_data` には触れない |
| Python 環境 | なし | paperless は uv が管理する専用の Python を使う。PaperTree は OS 標準の python3 で作った専用の仮想環境を使うため、互いに干渉しない |
| Apache2 の設定 | なし | Helper Scripts は Apache2 を管理していないため、更新で書き換わらない |
| 更新中の動作 | 一時停止 | 更新中は paperless が止まるため、PaperTree もエラー表示になる。paperless が起動すれば自動で復帰する |
| paperless の API の変更 | **要確認** | 下記参照 |

**API の変更が最大のリスクです。**

- PaperTree は paperless の API（文書の検索条件、並び順、カスタムフィールドの検索など）を
  細かく使っており、作者は paperless 3.1.3 を基準に作っています（README の
  「Assumptions made about Paperless 3.1.3」参照）。
- PaperTree は API のバージョンを指定していないため、paperless の既定バージョン
  （paperless 3.6.0 時点では 10）が使われます。paperless の大きな更新で既定バージョンが
  上がったり検索条件の仕様が変わったりすると、一部のフォルダが空になる、
  並べ替えが効かないなどの不具合が出る可能性があります。
- paperless のデータが壊れることはありません（PaperTree はデータを読むだけのため）。

**運用ルール（推奨）**

1. paperless を更新する前に、Proxmox で LXC のスナップショットを取る。
2. 更新後に、PaperTree の主なフォルダをいくつか開いて表示を確認する。
3. 不具合があれば、PaperTree の更新を確認する（次節）。PaperTree 側で直らなければ、
   スナップショットに戻すか、PaperTree だけ停止して paperless は使い続ける。

```bash
systemctl stop papertree
```

## 7. PaperTree の更新

```bash
cd /opt/papertree && git pull && .venv/bin/pip install -r requirements.txt && systemctl restart papertree
```

元の作者の更新を取り込むには、フォーク（`lockdlock/papertree`）を GitHub 上で
元のリポジトリ（`sommer79/papertree`）と同期してから実行します。

## 8. バックアップ

- フォルダツリーの定義とロゴは `/opt/papertree_data` にあります。
  LXC 全体のバックアップ（vzdump）に含まれます。
- 画面の書き出し機能（ツリーを JSON に保存）でも退避できます。

## 9. うまく動かないとき

| 症状 | 確認すること |
| --- | --- |
| `/papertree/` を開くと paperless の「見つかりません」になる | Apache の追記が `ProxyPass /` より後ろにある |
| 502 / 503 エラー | PaperTree が止まっている。下記のログを確認する |
| ログイン画面に戻される・何も表示されない | `https://ppnx.tslab.local/` で先に paperless にログインしているか |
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

## 10. 元に戻す（アンインストール）

1. `paperless-ssl.conf` から PaperTree の行を削除する（またはバックアップに戻す）。
2. Apache を再読み込みし、PaperTree を停止・削除する。

```bash
apachectl configtest && systemctl reload apache2
```

```bash
systemctl disable --now papertree && rm /etc/systemd/system/papertree.service && systemctl daemon-reload
```

```bash
rm -rf /opt/papertree
```

フォルダツリーの定義も消す場合のみ、次を実行します。

```bash
rm -rf /opt/papertree_data
```
