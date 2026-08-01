# Part 6 公開用サンプル

このフォルダには、記事 Part 6 で使用した最小構成のコードと実行例を収録しています。

構成と実行手順を図で確認する場合は、[`guide.html`](guide.html) をブラウザで開いてください。

試験対象への接続、固定した show コマンドの実行、出力の解析、合否判定は Python が担当します。Robot Framework は、Python で公開した Keyword を Test Case から呼び出し、実行結果を HTML と XML に記録します。

## 収録ファイル

- `network_checks.py`
  - Netmiko でテスト環境の機器へ接続します。
  - 実行できる show コマンドをコード内で固定し、出力の解析と合否判定を行います。
- `test_network_checks.py`
  - show 出力の解析、期待値との比較、異常時の処理を、機器へ接続せずに確認する単体テストです。
- `ospf_normalcy_python.robot`
  - 4つの Python Keyword を、それぞれ対応する Test Case から呼び出す Robot Framework のテストスイートです。
- `requirements.txt`
  - 実行に必要な `robotframework==7.4.2` と `netmiko==4.7.0` を指定しています。
- `devices.toml.example`
  - 接続先を記述するインベントリのひな形です。ユーザー名とパスワードはプレースホルダーであり、実際の認証情報は含みません。
- `part06-python-robot-repro.cml.yaml`
  - CMLへインポートできるR1〜R4の再現トポロジです。System Bridge、管理スイッチ、OSPFダイヤモンド、固定showの判定に必要な内部設定を含みます。
- `part06-topology.drawio`
  - CMLトポロジの接続関係と判定条件を示す、編集可能な構成イメージです。
- `guide.html`
  - 構成イメージ、IP割り当て、セットアップ、実行、結果の読み方をブラウザで確認できるガイドです。
- `sample/`
  - 成功した Robot Framework 実行で生成された `log.html`、`output.xml`、`report.html` の3ファイルだけを収録しています。

`sample/` の3ファイルには、成功時のTest Case、Keyword、固定show、判定結果が記録されています。サンプル実行時のR1管理IP `192.168.10.41` も残っています。付属YAMLのR1管理IPは `192.168.10.141` なので、サンプルは表示形式と結果の読み方の確認に使い、自分の実行結果では `devices.toml` に設定した管理IPを確認します。

## CMLトポロジをインポートする

トポロジは [`part06-python-robot-repro.cml.yaml`](part06-python-robot-repro.cml.yaml) です。CML側には、YAMLが参照するIOL XEイメージ定義 `iol-xe-17-16-01a` が必要です。

公開YAMLのルータ設定では、ログイン情報を次の置換用トークンにしています。

- `__NW_USER__`: テスト環境専用のSSHユーザー名
- `__NW_PASS__`: テスト環境専用のSSHパスワードとenable password

公開YAMLを直接編集せず、Git管理外の作業用コピーを作ります。

```bash
cp part06-python-robot-repro.cml.yaml part06-python-robot-repro.local.cml.yaml
```

作業用コピー内の `__NW_USER__` と `__NW_PASS__` を、使い捨てのテスト環境用認証情報へすべて置き換えます。作業用コピーはGitへ追加しません。

次にCMLのImport Labから作業用YAMLを選び、ラボをインポートします。インポート後に次を確認してから起動します。

- `ext-conn-0` が、Robot Frameworkを実行する端末から到達できるSystem Bridgeへ接続されている
- 管理ネットワークで `192.168.10.141`〜`192.168.10.144` が使用できる
- R1〜R4が `iol-xe-17-16-01a` を使用できる

ラボを起動し、R1〜R4がBOOTEDになるまで待ちます。YAML内の管理IPは次のとおりです。

| 機器 | Ethernet0/0 管理IP | Loopback0 / OSPF Router ID |
|---|---:|---:|
| R1 | `192.168.10.141/24` | `10.255.0.1/32` |
| R2 | `192.168.10.142/24` | `10.255.0.2/32` |
| R3 | `192.168.10.143/24` | `10.255.0.3/32` |
| R4 | `192.168.10.144/24` | `10.255.0.4/32` |

System Bridgeの管理ネットワークが異なる場合は、作業用YAML内の4台のEthernet0/0と、後で作る `devices.toml` の `host` を同じ値へ変更します。OSPF内部アドレス、cost、R1のインターフェイス名はPythonコードの判定対象なので変更しません。

## 必要な環境

- Python 3.13
- `uv`
- Cisco CMLとIOL XEイメージ定義 `iol-xe-17-16-01a`
- Robot Frameworkを実行する端末から、R1とR2の管理IPへSSH接続できる経路
- `requirements.txt` からインストールする次のパッケージ
  - Robot Framework 7.4.2
  - Netmiko 4.7.0

## セットアップ

このREADMEがあるフォルダへ移動し、仮想環境を作成して依存パッケージをインストールします。

```bash
uv venv .venv --python 3.13
uv pip install --python .venv/bin/python -r requirements.txt
```

次に、インベントリのひな形を `devices.toml` としてコピーします。

```bash
cp devices.toml.example devices.toml
```

作成した `devices.toml` を開き、テスト環境に合わせて次の値を設定します。

- `device_type`: Netmiko が使用する機器種別
- `username`: テスト環境のログインユーザー名
- `password`: テスト環境のログインパスワード
- 各 `[[devices]]` の `name`: テストコードで使用する機器名
- 各 `[[devices]]` の `host`: テスト環境内の接続先アドレス

`devices.toml` には認証情報が入るため、Gitへ追加しないでください。ユーザー名とパスワードは、ファイルへ書かずに環境変数 `NW_USER` と `NW_PASS` で上書きすることもできます。

公開YAMLの管理IPをそのまま使う場合、`devices.toml.example` の `host` は変更不要です。YAMLの置換に使ったユーザー名とパスワードを `devices.toml` に設定するか、通常実行時に `NW_USER` と `NW_PASS` で渡します。

## 単体テスト

機器へ接続する前に、Pythonの解析処理と合否判定を確認します。

```bash
.venv/bin/python -m unittest -v test_network_checks.py
```

## Robot Framework の dry-run

`ospf_normalcy_python.robot` の `INVENTORY` 既定値は、この公開フォルダ外のパスを指します。このフォルダ内の `devices.toml` を使うため、実行時に `INVENTORY` を上書きします。

```bash
.venv/bin/robot --dryrun \
  --variable INVENTORY:${PWD}/devices.toml \
  --outputdir results \
  ospf_normalcy_python.robot
```

dry-runでは、Python Libraryの読み込み、Keyword名、引数、Robot Frameworkの構文を確認します。SSH接続、show コマンド、Pythonの合否判定は実行しません。

公開Keywordを確認する場合はLibdocを実行します。

```bash
.venv/bin/libdoc \
  "network_checks.py::${PWD}/devices.toml" \
  NetworkChecks.html
```

このLibraryでは4つの公開Keywordが表示されます。

## テスト環境での通常実行

`devices.toml` に認証情報を設定した場合は、次のコマンドで実行します。

```bash
.venv/bin/robot \
  --variable INVENTORY:${PWD}/devices.toml \
  --outputdir results \
  ospf_normalcy_python.robot
```

認証情報を環境変数で渡す場合は、次のように実行します。

```bash
NW_USER="<テスト環境のユーザー名>" \
NW_PASS="<テスト環境のパスワード>" \
  .venv/bin/robot \
  --variable INVENTORY:${PWD}/devices.toml \
  --outputdir results \
  ospf_normalcy_python.robot
```

通常実行では、Netmiko がテスト環境の機器へ接続し、固定した show コマンドを実行します。Python Keyword が期待値と比較して例外を送出しなければTest CaseはPASS、条件に一致しなければFAILになります。実行結果は `results/log.html`、`results/output.xml`、`results/report.html` に保存されます。

## 確認できる基準

このYAMLと公開コードの組み合わせでは、次の結果を確認済みです。

- Python単体テスト: 8件すべてPASS
- Libdoc: 公開Keyword 4件
- Robot Framework dry-run: 4 tests / 4 passed
- CML通常実行: 4 tests / 4 passed
