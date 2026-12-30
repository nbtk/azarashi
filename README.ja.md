[![Downloads](https://static.pepy.tech/personalized-badge/azarashi?period=total&units=none&left_color=grey&right_color=blue&left_text=Downloads)](https://pepy.tech/project/azarashi)

<img src="https://raw.githubusercontent.com/nbtk/azarashi/refs/heads/main/logo.png" width="256">

[English](https://github.com/nbtk/azarashi/blob/main/README.md) | 日本語

# Azarashi

衛星が送信する災害・緊急警報のデコーダーです。みちびきの災危通報（DCR・DCX）と、Galileo の EWSS に対応しています。

## Description

災害などの緊急時に衛星が送信する警報を、読みやすい文章、Python のオブジェクト、JSON に変換します。衛星から直接受信するので、インターネットにつながっていなくても使えます。次の3種類のメッセージに対応しています。

- **DCR**: 気象庁が発表する防災気象情報です。緊急地震速報、津波警報、噴火警報などがあります。
- **DCX**: DCR と同じサービスの拡張メッセージです。ミサイル発射情報などの J-Alert や、避難指示などの L-Alert を伝えます。日本国外の機関の情報も伝えられる形式です。
- **EWSS**: 欧州の Emergency Warning Satellite Service の警報です。対応は実験的なもので、インタフェースは安定していません。デフォルトでは無視するので、受け取るときはオプションで指定します。

DCR と DCX は、準天頂衛星みちびきが送信します。このサービスを「災害・危機管理通報サービス」、略して災危通報といいます。信号は、日本のほか、東南アジアとオセアニアでも受信できます。EWSS は、欧州の測位衛星 Galileo が送信します。信号は世界中で受信できます。

入力には、u-blox の受信機と Sony Spresense の出力、16進数の文字列、L1S アーカイブを使えます。

azarashi が対応している仕様の版は、次のとおりです。

| | 仕様 |
|---|---|
| DCR | IS-QZSS-DCR-017 |
| DCX | IS-QZSS-DCX-004 |
| EWSS | Galileo OS SIS ICD Issue 2.3 |
| CAMF（DCX と EWSS の共通の形式） | EWSS CAMF Issue 1.2 |

## Installation

```shell
$ pip install azarashi
```
シリアルデバイスからの読み込みに使う [pySerial](https://pyserial.readthedocs.io/en/latest/) も一緒にインストールされます。

azarashi は Python 3.11 以降で動きます。

## Usage

### Command

azarashi コマンドは、渡されたメッセージを、読みやすい文章にして表示します。次の例は DCR のメッセージで、訓練の緊急地震速報です。
```shell
$ echo '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05' | azarashi nmea
```
```
2026-09-17T14:22:41Z --------------------------------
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
次の例は DCX のメッセージで、J-Alert の試験です。
```shell
$ echo '$QZQSM,57,C6B0840DE3E21171208800000000000000000FE00000000000000000B8C7F50*72' | azarashi nmea
```
```
2026-09-17T02:24:05Z --------------------------------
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
次の例は EWSS のメッセージで、熱波の警報の試験です。EWSS を表示するときは `--ewss` を指定します。
```shell
$ echo '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07' | azarashi nmea --ewss
```
```
2026-12-01T11:10:15Z --------------------------------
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

受信機をつないで使うときは、デバイスのパスとボーレートを指定します。u-blox の受信機は、先に設定が必要です。設定の方法は [Preparation](https://github.com/nbtk/azarashi/blob/main/docs/preparation.ja.md) を見てください。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 38400 --ewss
```

### Python

プログラムから使うときは `decode()` にメッセージを渡します。`decode()` はレポートを返します。レポートを `print()` に渡すと、コマンドと同じ文章が表示されます。フィールドはメッセージの種類によって違います。属性として参照するか、`get_params()` でまとめて取り出せます。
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
受信し続けるときは `decode_stream()` を使います。シリアルデバイスは pySerial で開いて渡してください。レポートができるたびに `callback` が呼ばれます。`decode_stream()` は、`ignore_dcx=False` を指定しないと DCX を、`ignore_ewss=False` を指定しないと EWSS を読み飛ばします。
```python
import azarashi
import serial

with serial.Serial('/dev/ttyS0', 38400) as ser:
    while True:
        try:
            azarashi.decode_stream(ser, msg_format='ublox', callback=print, ignore_dcx=False, ignore_ewss=False)
        except azarashi.AzarashiReadOn as e:
            print(f'# [{type(e).__name__}] {e}')
        except azarashi.AzarashiReopenStream as e:
            print(f'# [{type(e).__name__}] {e}')
            break
        except azarashi.AzarashiStopReading:
            break
```

### Exceptions

上の例が捕捉している3つの例外クラスは、次に何をすべきかを表します。

- `AzarashiReadOn`: レポートが得られませんでした。メッセージが壊れていたときや、azarashi が対応していない種類のメッセージだったときに送出されます。`decode_stream()` をもう一度呼ぶと、次のメッセージに進みます。
- `AzarashiReopenStream`: ストリームが使えなくなりました。USB のデバイスが抜けたときなどに送出されます。ストリームを閉じて開き直してください。
- `AzarashiStopReading`: データが終わりました。ファイルの末尾に達したときなどに送出されます。

実際に送出されるのは、この3つを継承した、`AzarashiDisconnectedError` のような具体的なクラスです。引数の間違いなど、プログラムを直す必要があるときの例外は、この3つに含まれません。詳しくは [API](https://github.com/nbtk/azarashi/blob/main/docs/api.ja.md) を見てください。

### Languages

文章の言語は、メッセージの種類によって違います。

| メッセージ | デフォルトの言語 | ほかに選べる言語 |
|---|---|---|
| DCR | 日本語 | 英語 |
| DCR の南海トラフ地震に関連する情報 | 日本語 | なし |
| DCR の北西太平洋津波情報 | 英語 | なし |
| DCX、EWSS | 英語 | なし |

DCR を英語で表示するときは、コマンドに `--english` を指定するか、`get_text('en')` を使ってください。英語には、気象庁が公表している表現を使います。気象庁の英語がないものは、azarashi が訳しています。訳したものの一覧は [English Translation Policy](https://github.com/nbtk/azarashi/blob/main/docs/english-translation-policy.md) にあります。日本語と英語の内容が違うときは、日本語が正しい内容です。

- 南海トラフ地震に関連する情報は、`--english` を指定しても日本語で表示します。`get_text('en')` は `None` を返します。
- 英語の文章の中の指示と地名に日本語があれば、`(ja)` の付いた行に日本語も表示します。
- DCR のレポートの属性は、名前に `_en` の付かないものは、ほとんどが日本語です。地名やコードの英語の名前は、[JSON](https://github.com/nbtk/azarashi/blob/main/docs/json.ja.md) の `labels.en` にあります。

## Documentation

- [Preparation](https://github.com/nbtk/azarashi/blob/main/docs/preparation.ja.md): u-blox や Sony Spresense の受信機の設定
- [CLI](https://github.com/nbtk/azarashi/blob/main/docs/cli.ja.md): azarashi コマンドのオプション、受信データの記録と再生
- [API](https://github.com/nbtk/azarashi/blob/main/docs/api.ja.md): `decode()`、`decode_stream()`、例外、型ヒント、プログラムの例
- [JSON](https://github.com/nbtk/azarashi/blob/main/docs/json.ja.md): JSON API、NDJSON 出力、JSON Schema、コード表
- [English Translation Policy](https://github.com/nbtk/azarashi/blob/main/docs/english-translation-policy.md): DCR の英語の方針と出典、azarashi が訳した英語の一覧（英語）
- [Reports](https://github.com/nbtk/azarashi/blob/main/docs/reports.ja.md): レポートの共通フィールドと、メッセージの種類ごとの一覧
  - [DCR](https://github.com/nbtk/azarashi/blob/main/docs/dcr.ja.md): DCR のクラスとフィールド、デコード例
  - [DCX](https://github.com/nbtk/azarashi/blob/main/docs/dcx.ja.md): DCX のクラスとフィールド、デコード例
  - [EWSS](https://github.com/nbtk/azarashi/blob/main/docs/ewss.ja.md): EWSS の受信に必要な設定、クラスとフィールド、デコード例
  - [CAMF](https://github.com/nbtk/azarashi/blob/main/docs/camf.ja.md): DCX と EWSS に共通の警報のフィールド
- [Network](https://github.com/nbtk/azarashi/blob/main/docs/network.ja.md): 受信したデータの UDP での転送
- [Tips](https://github.com/nbtk/azarashi/blob/main/docs/tips.ja.md): 何も表示されないとき、Encountered EOF、衛星指定マスクの監視
- [Development](https://github.com/nbtk/azarashi/blob/main/docs/development.md): テストと静的解析の実行方法、リリースの手順（英語）
- [Releases](https://github.com/nbtk/azarashi/releases): 版ごとの変更

## Feedback

イシュー報告、プルリクエスト、コメント等、なんでもよいのでフィードバックお待ちしています。星をもらうと開発が活発になります。

## Credits

This project was originally developed during my time at BitMeister Inc., with support and resources generously provided by the company. I am really thankful for the people and the environment that helped make it happen. It is now maintained independently.
