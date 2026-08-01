# Part 6 CML・Robot Framework実行キット

このリポジトリでは、付属のCMLトポロジを起動し、Robot FrameworkからR1とR2へ接続してOSPFの状態を確認できます。図付きの手順は [`guide.html`](guide.html) で確認できます。

## 1. CML YAMLを安全に編集する

公開用の [`part06-python-robot-repro.cml.yaml`](part06-python-robot-repro.cml.yaml) には、実際の認証情報ではなく `__NW_USER__` と `__NW_PASS__` が入っています。公開用YAMLへ認証情報を直接書かず、リポジトリのルートでGit管理外の作業用コピーを作ります。

```bash
cp part06-python-robot-repro.cml.yaml part06-python-robot-repro.local.cml.yaml
```

`part06-python-robot-repro.local.cml.yaml` は `.gitignore` の対象です。作業用コピー内の `__NW_USER__` と `__NW_PASS__` を、テスト環境専用のSSHユーザー名とパスワードへすべて置き換えます。作業用コピーと実際の認証情報はcommitしません。

付属YAMLはR1〜R4の管理IPとして `192.168.10.141`〜`192.168.10.144` を使います。CMLの管理ネットワークでこの範囲を使えない場合は、作業用コピー内の各ルータの `Ethernet0/0` 管理IPを変更します。後で作る `devices.toml` の `host` も同じ値へ合わせます。

OSPF内部アドレス、cost、インターフェイス名は既存Robotスイートの確認条件なので変更しません。

## 2. CMLへインポートして起動する

CML側には、YAMLが参照するIOL XEイメージ定義 `iol-xe-17-16-01a` が必要です。

1. CMLのImport Labから `part06-python-robot-repro.local.cml.yaml` を選びます。
2. `ext-conn-0` がRobot Framework実行端末から到達できるSystem Bridgeへ接続されていることを確認します。
3. R1〜R4の管理IPとIOL XEイメージを確認します。
4. ラボを起動し、R1〜R4がBOOTEDになるまで待ちます。
5. Robot Framework実行端末から、少なくともR1とR2の管理IPへSSH接続できることを確認します。

付属YAMLのIP割り当ては次のとおりです。

| 機器 | Ethernet0/0 管理IP | Loopback0 / OSPF Router ID |
|---|---:|---:|
| R1 | `192.168.10.141/24` | `10.255.0.1/32` |
| R2 | `192.168.10.142/24` | `10.255.0.2/32` |
| R3 | `192.168.10.143/24` | `10.255.0.3/32` |
| R4 | `192.168.10.144/24` | `10.255.0.4/32` |

## 3. ローカルinventoryを作る

必要なものはPython 3.13、`uv`、起動済みのCMLラボです。リポジトリのルートでPython環境と依存パッケージを準備します。

```bash
uv venv .venv --python 3.13
uv pip install --python .venv/bin/python -r requirements.txt
cp devices.toml.example devices.toml
```

`devices.toml` は `.gitignore` の対象です。次の値を自分のテスト環境へ合わせます。

- `[defaults]` の `username` と `password`
- R1〜R4の `host`
- 必要な場合だけ `device_type`

付属YAMLの管理IPをそのまま使う場合、`devices.toml.example` の `host` は変更不要です。YAMLへ設定したものと同じSSHユーザー名とパスワードを `devices.toml` に設定します。

認証情報をファイルへ書かない場合は、実行時に環境変数 `NW_USER` と `NW_PASS` で上書きできます。`devices.toml`、作業用YAML、`.venv/`、`results/` はcommitしません。

## 4. Robotスイートを実行する

`devices.toml` を使用する最短の実行コマンドは次のとおりです。

```bash
.venv/bin/robot \
  --outputdir results \
  ospf_normalcy_python.robot
```

認証情報を環境変数で渡す場合は次のように実行します。

```bash
NW_USER="<テスト環境のユーザー名>" \
NW_PASS="<テスト環境のパスワード>" \
  .venv/bin/robot \
  --outputdir results \
  ospf_normalcy_python.robot
```

Robot FrameworkはR1とR2へSSH接続し、固定したshowコマンドの結果を確認します。実行後は次のファイルを開きます。

- `results/report.html`: 全体のPASS／FAIL一覧
- `results/log.html`: 各項目の詳細、show出力、判定理由
- `results/output.xml`: 外部処理でも利用できるXML結果

`results/` は `.gitignore` の対象です。

## 5. 付属サンプルで結果画面を見る

実行前に表示形式を確認したい場合は、次のサンプルをブラウザで開きます。

- [`sample/report.html`](sample/report.html)
- [`sample/log.html`](sample/log.html)
- [`sample/output.xml`](sample/output.xml)

サンプル内のR1管理IPは `192.168.10.41`、付属YAMLのR1管理IPは `192.168.10.141` です。自分の実行結果には、`devices.toml` で指定した管理IPが記録されます。

## 実行時に使う主なファイル

- `part06-python-robot-repro.cml.yaml`: CMLインポート用トポロジ
- `devices.toml.example`: ローカルinventoryのひな形
- `ospf_normalcy_python.robot`: 実行するRobotスイート
- `network_checks.py`: 機器接続、show実行、結果判定を行うRobot Library
- `requirements.txt`: 必要なPythonパッケージとバージョン
- `.gitignore`: 認証情報を含むローカルファイルと実行結果の除外設定
- `part06-topology.drawio`: 編集可能な構成図
- `guide.html`: 図付き利用ガイド
