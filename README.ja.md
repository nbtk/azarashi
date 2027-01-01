[![Downloads](https://static.pepy.tech/personalized-badge/azarashi?period=total&units=none&left_color=grey&right_color=blue&left_text=Downloads)](https://pepy.tech/project/azarashi)

<img src="https://raw.githubusercontent.com/nbtk/azarashi/refs/heads/main/logo.png" width="256">

[English](https://github.com/nbtk/azarashi/blob/main/README.md) | 日本語

# Azarashi

衛星から放送される災害・緊急警報のデコーダーです。みちびきの災危通報（DCR、DCX）と Galileo の EWSS に対応しています。

## Description

azarashi は、測位衛星が放送する災害・緊急警報をデコードし、テキスト、Python オブジェクト、JSON に変換します。衛星の信号を直接受信するため、インターネットに接続できない環境でも利用できます。対応しているメッセージは以下の3種類です。

- **DCR**: 気象庁が発表する防災気象情報です。緊急地震速報、津波警報、噴火警報などが含まれます。
- **DCX**: DCR を拡張したメッセージです。ミサイル発射情報などの J-Alert や、避難指示などの L-Alert が含まれます。日本国外の機関からの情報にも対応したフォーマットです。
- **EWSS**: 欧州の Emergency Warning Satellite Service の警報です。実験的なサポートのため、インタフェースは安定していません。

DCR と DCX は、準天頂衛星みちびきの「災害・危機管理通報サービス」（災危通報）で放送されています。EWSS は、欧州の測位衛星 Galileo で放送されています。

u-blox の受信機の出力、NMEA センテンス、16進数文字列、L1S アーカイブを入力できます。

対応している仕様書のバージョンは以下のとおりです。

| | 仕様書 |
|---|---|
| DCR | IS-QZSS-DCR-017 |
| DCX | IS-QZSS-DCX-004 |
| EWSS | Galileo OS SIS ICD Issue 2.3 |
| CAMF（DCX と EWSS の共通フォーマット） | EWSS CAMF Issue 1.2 |

## Installation

```shell
$ pip install azarashi
```
Raspberry Pi OS や Debian のように OS が Python を管理している環境では、先に `python3 -m venv ~/azarashi` で仮想環境を作成し、`~/azarashi/bin/pip install azarashi` でインストールしてください。コマンドは `~/azarashi/bin/azarashi` で実行できます。

シリアル通信に使用する [pySerial](https://pyserial.readthedocs.io/en/latest/) も同時にインストールされます。

Python 3.11 以降が必要です。

## Usage

### Command

azarashi コマンドを使うと、メッセージをデコードしてテキストで表示できます。以下は DCR（緊急地震速報の訓練）の例です。1行目は受信時刻（UTC）です。この例のように受信時刻の情報がない入力では、実行した時刻になります。
```shell
$ echo '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05' | azarashi nmea
```
```
2026-09-17T14:22:41.482105Z --------------------------------
防災気象情報(緊急地震速報)(発表)(訓練/試験)
*** これは訓練です ***
緊急地震速報
強い揺れに警戒してください。

発表時刻: 3月10日10時0分

震央地名: 日向灘
地震発生時刻: 10日10時0分
深さ: 10km
マグニチュード: 7.2
震度(下限): 震度6弱
震度(上限): 〜程度以上
島根、岡山、広島、山口、香川、愛媛、高知、福岡、佐賀、長崎、熊本、大分、宮崎、鹿児島、中国、四国、九州
```
以下は DCX（J-Alert のテスト）の例です。
```shell
$ echo '$QZQSM,57,C6B0840DE3E21171208800000000000000000FE00000000000000000B8C7F50*72' | azarashi nmea
```
```
2026-09-17T02:24:05.482105Z --------------------------------
### DCX Message - J-Alert ###
*** This is a test message ***
A1 - Message type: Test
A2 - Country/region name: Japan
A3 - Provider identifier: Related Ministries
A4 - Hazard category and type: OTHER - Test alert
A4 - Hazard definition: Test alert message for end-to-end testing.
A5 - Severity: Unknown
A6A7 - Hazard onset: 2026-09-17T02:24:00Z
A8 - Hazard duration: Unknown
A11 - Instruction: This is a test message for J-Alert.
A11 - Instruction (ja): これは、Jアラートのテストです。
EX8 - Target area list type: Prefecture code
EX9 - Target area list: ['Fukuoka Prefecture', 'Saga Prefecture', 'Nagasaki Prefecture', 'Kumamoto Prefecture', 'Oita Prefecture', 'Miyazaki Prefecture', 'Kagoshima Prefecture']
EX9 - Target area list (ja): ['福岡県', '佐賀県', '長崎県', '熊本県', '大分県', '宮崎県', '鹿児島県']
```
以下は EWSS（熱波警報のテスト）の例です。
```shell
$ echo '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07' | azarashi nmea
```
```
2026-12-01T11:10:15.482105Z --------------------------------
### EWSS Message ###
*** This is a test message ***
A1 - Message type: Test
A2 - Country/region name: Italy
A3 - Provider identifier: Undefined Provider Identifier (Code: 4)
A4 - Hazard category and type: MET - Heat wave
A4 - Hazard definition: A general term for temperature variations above (extreme heat).
A5 - Severity: Moderate - Possible threat to life or property
A6A7 - Hazard onset: 2026-12-01T11:00:00Z
A8 - Hazard duration: 6H <= Duration < 12H
A11 - Instruction code: IC-A-05; IC-B-13
A11 - Instruction: Seek out a cellar or interior rooms on lower floors. Moderate intensity weather phenomena expected. BE AWARE, keep up to date with the latest weather forecast. Moderate damages to people and properties may occur, especially to those vulnerable or in exposed areas
A12 - Ellipse centre latitude: 44.406043
A13 - Ellipse centre longitude: 8.944313
A14 - Ellipse semi - major axis: 1.788
A15 - Ellipse semi - minor axis: 1.322
A16 - Ellipse azimuth: -5.625
A17 - Type of specific settings: B1 - Improved Resolution of Main Ellipse
C1 - Refined latitude of centre of main ellipse: 44.406043
C2 - Refined longitude of centre of main ellipse: 8.945686
C3 - Refined length of semi major axis: 1.439
C4 - Refined length of semi minor axis: 1.322
```

### Receiver

受信機から入力する場合は、デバイスのパスとボーレートを指定します。ボーレートは受信機の設定に合わせてください。u-blox の受信機は事前に設定が必要です。設定方法は [Preparation](https://github.com/nbtk/azarashi/blob/main/docs/preparation.ja.md) を参照してください。同じメッセージは繰り返し放送されますが、`-u` オプションを指定すると1回だけ表示されます。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 38400 -u
```

### Python

メッセージを `decode()` に渡すと、レポートオブジェクトが返ります。`print()` に渡せば、コマンドと同じテキストが出力されます。フィールドはメッセージの種類によって異なります。属性としてアクセスするほか、`get_params()` でまとめて取得することもできます。
```python
>>> import azarashi
>>> report = azarashi.decode('$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05')
>>> report.message_type, report.disaster_category, report.magnitude
('DCR', '緊急地震速報', '7.2')
>>> report = azarashi.decode('$QZQSM,57,C6B0840DE3E21171208800000000000000000FE00000000000000000B8C7F50*72')
>>> report.message_type, report.dcx_message_type, report.a11_japanese_library_ja
('DCX', 'J-Alert', 'これは、Jアラートのテストです。')
>>> report = azarashi.decode('$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07')
>>> report.message_type, report.a2_country_region_name, report.a4_hazard_type
('EWSS', 'Italy', 'Heat wave')
```
連続して受信する場合は `decode_stream()` を使います。シリアルポートは pySerial で開いて渡してください。メッセージをデコードするたびに `callback` が呼び出されます。`unique=True` を指定すると、同じメッセージは1回だけ渡されます。一部の種類だけを受信する場合は、`message_types='DCR'` や `message_types=('DCR', 'DCX')` のように指定してください。

DCX の警報が出ていない間は、警報を含まない空メッセージ（`dcx.NullMsg`）も渡されます。警報だけを処理する場合は、`isinstance(report, azarashi.reports.dcx.NullMsg)` で見分けて無視してください。
```python
import azarashi
import serial

with serial.Serial('/dev/ttyS0', 38400) as ser:
    while True:
        try:
            azarashi.decode_stream(ser, msg_format='ublox', callback=print, unique=True)
        except azarashi.AzarashiReadOn as e:
            print(f'# [{type(e).__name__}] {e}')
        except azarashi.AzarashiReopenStream as e:
            print(f'# [{type(e).__name__}] {e}')
            break
        except azarashi.AzarashiStopReading:
            break
```

### Exceptions

上の例で捕捉している3つの例外は、それぞれ取るべき対応を示しています。

- `AzarashiReadOn`: 破損したメッセージや未対応のメッセージを受信したときなどに送出されます。`decode_stream()` を再度呼び出せば、次のメッセージから処理を続けられます。
- `AzarashiReopenStream`: USB デバイスが取り外されたときなど、ストリームが使えなくなったときに送出されます。ストリームを開き直してください。
- `AzarashiStopReading`: ファイルの終端に達したときなど、入力が終了したときに送出されます。

実際に送出されるのは、`AzarashiDisconnectedError` など、これらのサブクラスです。引数の誤りなど、プログラムの修正が必要なエラーはこの3つには含まれません。詳細は [API](https://github.com/nbtk/azarashi/blob/main/docs/api.ja.md) を参照してください。

### Languages

テキストの言語は、メッセージの種類によって異なります。

| メッセージ | デフォルト | ほかに選択できる言語 |
|---|---|---|
| DCR | 日本語 | 英語 |
| DCR（南海トラフ地震に関連する情報） | 日本語 | なし |
| DCR（北西太平洋津波情報） | 英語 | なし |
| DCX、EWSS | 英語 | なし |

DCR を英語で表示するには、コマンドでは `--english` オプションを、プログラムでは `get_text('en')` を使います。英訳には気象庁の公式訳を使用し、公式訳がないものは azarashi が独自に翻訳しています。独自訳の一覧は [English Translation Policy](https://github.com/nbtk/azarashi/blob/main/docs/english-translation-policy.md) にあります。原文は日本語です。

- 南海トラフ地震に関連する情報には英訳がありません。`--english` を指定しても日本語で表示され、`get_text('en')` は `None` を返します。
- DCX のテキストでは、指示文と対象地域に日本語がある場合、`(ja)` の行に日本語も表示されます。
- DCR レポートの文字列は、名前が `_en` で終わる属性を除き、ほとんどが日本語です。地名やコードの英語名は、[JSON](https://github.com/nbtk/azarashi/blob/main/docs/json.ja.md) の `en` で取得できます。

## Documentation

- [Preparation](https://github.com/nbtk/azarashi/blob/main/docs/preparation.ja.md): u-blox の受信機の設定方法
- [CLI](https://github.com/nbtk/azarashi/blob/main/docs/cli.ja.md): コマンドのオプション、受信データの記録と再生
- [API](https://github.com/nbtk/azarashi/blob/main/docs/api.ja.md): `decode()`、`decode_stream()`、例外、型ヒント、サンプルコード
- [JSON](https://github.com/nbtk/azarashi/blob/main/docs/json.ja.md): JSON 出力のフォーマット、JSON Schema、コード表
- [English Translation Policy](https://github.com/nbtk/azarashi/blob/main/docs/english-translation-policy.md): DCR の英訳の方針と独自訳の一覧（英語）
- [Reports](https://github.com/nbtk/azarashi/blob/main/docs/reports.ja.md): レポートの使い方と共通フィールド
  - [DCR](https://github.com/nbtk/azarashi/blob/main/docs/dcr.ja.md): DCR のクラスとフィールド、デコード例
  - [DCX](https://github.com/nbtk/azarashi/blob/main/docs/dcx.ja.md): DCX のクラスとフィールド、デコード例
  - [EWSS](https://github.com/nbtk/azarashi/blob/main/docs/ewss.ja.md): EWSS のクラスとフィールド、デコード例
  - [CAMF](https://github.com/nbtk/azarashi/blob/main/docs/camf.ja.md): DCX と EWSS に共通のフィールド
- [Network](https://github.com/nbtk/azarashi/blob/main/docs/network.ja.md): UDP によるメッセージの転送
- [Tips](https://github.com/nbtk/azarashi/blob/main/docs/tips.ja.md): トラブルシューティング
- [Development](https://github.com/nbtk/azarashi/blob/main/docs/development.md): テスト、静的解析、リリースの手順（英語）
- [Releases](https://github.com/nbtk/azarashi/releases): リリースノート

## Feedback

イシュー報告、プルリクエスト、コメント等、なんでもよいのでフィードバックお待ちしています。星をもらうと開発が活発になります。

## Credits

DCR の文言は、みちびきの仕様書と[気象庁](https://www.jma.go.jp/)の公表資料に基づいています。出典の一覧は [English Translation Policy](https://github.com/nbtk/azarashi/blob/main/docs/english-translation-policy.md#sources) にあります。

This project was originally developed during my time at BitMeister Inc., with support and resources generously provided by the company. I am really thankful for the people and the environment that helped make it happen. It is now maintained independently.
