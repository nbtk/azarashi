[azarashi](../README.ja.md) / CLI

[English](cli.md) | 日本語

# CLI

azarashi コマンドを使うと、プログラミングすることなくメッセージをデコードできます。
```shell
$ echo '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05' | azarashi nmea
```
オプションは以下のとおりです。
```shell
usage: azarashi [-h] [--version] [-f INPUT] [-b BAUDRATE] [--record RECORD]
                [--time TIME] [-s] [-u] [-m MESSAGE_TYPES] [-r] [-x] [-v]
                [--json] [--english]
                {hex,nmea,ublox,l1s}

azarashi CLI

positional arguments:
  {hex,nmea,ublox,l1s}  message format

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
  -f INPUT, --input INPUT
                        input serial device, file or pySerial URL (default:
                        stdin)
  -b BAUDRATE, --baudrate BAUDRATE
                        baud rate of the serial device (default: 9600)
  --record RECORD       append the raw input to this file (default: None)
  --time TIME           time the input was received, e.g. 2026-09-01T12:00:00Z
                        (default: None)
  -s, --source          output the source messages (default: False)
  -u, --unique          suppress duplicate messages (default: False)
  -m MESSAGE_TYPES, --message-types MESSAGE_TYPES
                        types of messages to output, separated by commas: dcr,
                        dcx, ewss (default: all)
  -r, --ignore-dcr      deprecated, use --message-types (default: False)
  -x, --ignore-dcx      deprecated, use --message-types (default: False)
  -v, --verbose         output all fields as JSON (default: False)
  --json                output one JSON record per line (NDJSON) (default:
                        False)
  --english             output the text in English where the report has it
                        (default: False)
```
`-f` オプションには、シリアルデバイスまたはファイルを指定します。`/dev/ttyS0` や `COM3` などのシリアルデバイスを指定する場合は、`-b` オプションでボーレートも指定してください。

[pySerial の URL](https://pyserial.readthedocs.io/en/latest/url_handlers.html)も指定できます。例えば `socket://192.168.1.10:2000` を指定すると、ser2net などのサーバーを経由して、別のマシンのシリアルデバイスから受信できます。サーバーは、データをそのまま送信する raw モードに設定してください。ボーレートもサーバー側で設定します。RFC 2217 に対応したサーバーでは、`rfc2217://` を使うと `-b` オプションでボーレートを指定できます。ser2net で `rfc2217://` を使うには、バージョン 4.6.1 以降が必要です。ネットワークの断線や接続先の電源断が起きると、コマンドはエラーを出さずに待ち続けます。ネットワーク経由で長時間受信する場合は、[ストリームを開き直す](api.ja.md#azarashidisconnectederror)プログラムを作成してください。

デフォルトでは DCR、DCX、[EWSS](ewss.ja.md) をすべて表示します。一部だけを表示する場合は、`--message-types dcr,dcx` のように、表示するメッセージをカンマ区切りで指定してください。指定できるのは `dcr`、`dcx`、`ewss` です。`-r` と `-x` は非推奨です。v2.0.0 で削除される予定です。

同じメッセージは繰り返し放送されます。DCX の警報が出ていない間は、空メッセージも繰り返し放送されます。`-u` オプションを指定すると、同じメッセージは1回だけ表示されます。24時間を超えて途切れたあとに再び受信した場合は、もう一度表示されます。警報の更新が24時間以内の以前の更新と同じ内容の場合も、表示されません。

`-v` オプションを指定すると、テキストの代わりに、各メッセージのすべてのフィールドを JSON で表示します。内容は[レポートのフィールド](reports.ja.md#common-fields)と同じで、バイト列は16進数、時刻は UTC です。出力をプログラムで処理する場合は [`--json`](#json-output) を使ってください。`-s` オプションを指定すると、`# src:` の行にデコード元のデータ、`# hex:` の行にメッセージを追加で表示します。`ublox` と `l1s` では、デコード元のデータも16進数です。

入力フォーマットは `ublox`、`nmea`、`hex`、`l1s` のいずれかを指定します。

## u-blox

フォーマットに `ublox` を指定します。事前に [Preparation](preparation.ja.md) を参照して受信機を設定してください。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600
```
デバイスファイルのアクセス権限が不足している場合は、sudo を使わずに、ユーザーを `dialout` グループに追加してください。

## NMEA

NMEA の QZQSM センテンスを出力する受信機や、QZQSM センテンスまたは EWSS の GARLM センテンスを保存したテキストファイルでは、フォーマットに `nmea` を指定します。
```shell
$ azarashi nmea -f /dev/ttyUSB0 -b 115200
```

## Hexadecimal

フォーマットに `hex` を指定します。DCR と DCX は63桁、EWSS は40桁の16進数文字列です。`-s` オプションを指定すると、`# hex:` の行にこの文字列が表示されます。
```shell
$ echo C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC | azarashi hex
```

## L1S Archive

L1S アーカイブ（拡張子 `.l1s`）は、みちびきの L1S 信号を記録したファイルです。フォーマットに `l1s` を指定します。
```shell
$ azarashi l1s -f Q002_20260917.l1s
```
アーカイブには、衛星の PRN と、1秒ごとの GPS 時刻とメッセージが記録されています。PRN は先頭にのみ記録されているため、アーカイブは1つずつ指定してください。受信時刻はこの GPS 時刻から求めるため、`--time` は指定できません。

DCR と DCX 以外のメッセージはスキップされます。破損したレコードがある場合は、エラーを出力し、次のレコードから処理を続けます。ファイルの途中でデータが欠落している場合は、その位置でエラーを出力して終了します。

## English

`--english` オプションを指定すると、DCR を英語で表示します。
```shell
$ azarashi nmea -f messages.log --english
```
英訳には気象庁の公式訳を使用し、公式訳がないものは azarashi が独自に翻訳しています。独自訳の一覧は [English Translation Policy](english-translation-policy.md) にあります。

- 南海トラフ地震に関連する情報は英訳がないため、日本語で表示されます。
- DCX、EWSS、北西太平洋津波情報は、`--english` を指定しなくても英語で表示されます。指定した場合は、日本語を併記した `(ja)` の行が省略されます。
- `--json`、`--verbose` とは併用できません。JSON には、日本語と英語の両方の名称が含まれます。

## Record and Replay

`--record` オプションを指定すると、受信データをそのままファイルに追記します。記録したファイルは `-f` オプションで再生できます。
```shell
$ azarashi ublox -f /dev/ttyS0 --record qzss.ubx
$ azarashi ublox -f qzss.ubx
```
DCR の日時には年が、DCX と EWSS の日時には日付が含まれません。これらは受信時刻をもとに補完されます。

受信時刻には、[受信機が出力した日付と時刻](api.ja.md#reception-time)が使われます。記録したデータに日付と時刻が含まれていれば、いつ再生しても正しい日時になります。含まれていない場合は現在時刻が使われるため、過去に記録したファイルを再生するときは `--time` オプションで記録した日時を指定してください。タイムゾーンのない日時はローカル時刻とみなされます。EWSS は、日付と時刻を含まないデータからは `--time` オプションを指定しても受信できません。
```shell
$ azarashi ublox -f qzss.ubx --time 2026-09-01T12:00:00Z
```

## Exit Status

| 終了ステータス | 意味 |
|---|---|
| 0 | 入力が終了した |
| 1 | 入力または出力に失敗した。ファイルが存在しない場合、デバイスが取り外された場合、出力を受け取るプログラムが先に終了した場合など |
| 2 | オプションに誤りがある |

Ctrl-C で終了した場合は、シグナル SIGINT による終了になります。シェルの終了ステータスは 130 です。デコードできないメッセージがあっても、終了ステータスは変わりません。

## JSON Output

`--json` オプションを指定すると、1行に1レポートの JSON（NDJSON）を標準出力に出力します。文字コードは UTF-8 です。エラーは標準エラー出力に出力されます。フォーマットの詳細は [JSON Output](json.ja.md) を参照してください。

- 1レポートごとに出力をフラッシュします。
- JSON に変換できないレポートがあった場合は、エラーを出力して次のメッセージに進みます。
- `head` などでパイプが先に閉じられた場合は、エラーメッセージを出さずに終了コード 1 で終了します。
- `--verbose`、`--source`、`--english` とは併用できません。

```shell
$ azarashi nmea --input messages.log --json > reports.ndjson
```
