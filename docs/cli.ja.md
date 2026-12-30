[azarashi](../README.ja.md) / CLI

[English](cli.md) | 日本語

# CLI

azarashi コマンドを使うと、プログラムを書かずにメッセージをデコードできます。
```shell
$ echo '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05' | azarashi nmea
```
azarashi コマンドのオプションは、次のとおりです。
```shell
usage: azarashi [-h] [-f INPUT] [-b BAUDRATE] [--record RECORD] [--time TIME]
                [-s] [-u] [-r] [-x] [--ewss] [-v] [--json] [--english]
                {hex,nmea,ublox,l1s}

azarashi CLI

positional arguments:
  {hex,nmea,ublox,l1s}  message format

options:
  -h, --help            show this help message and exit
  -f INPUT, --input INPUT
                        input serial device or file (default: stdin)
  -b BAUDRATE, --baudrate BAUDRATE
                        baud rate of the serial device (default: 9600)
  --record RECORD       append the raw input to this file (default: None)
  --time TIME           time the input was received, e.g. 2026-09-01T12:00:00Z
                        (default: None)
  -s, --source          output the source messages (default: False)
  -u, --unique          suppress duplicate messages (default: False)
  -r, --ignore-dcr      ignore dcr messages (default: False)
  -x, --ignore-dcx      ignore dcx messages (default: False)
  --ewss                output Galileo EWSS messages too (nmea and ublox,
                        experimental) (default: False)
  -v, --verbose         verbose mode (default: False)
  --json                output one JSON record per line (NDJSON) (default:
                        False)
  --english             output the text in English where the report has it
                        (default: False)
```
`-f` には、シリアルデバイスかファイルを指定します。`/dev/ttyS0` や `COM3` のようなシリアルデバイスを指定するときは、ボーレートも `-b` で指定してください。

デフォルトでは、DCR と DCX を表示します。DCR を表示したくないときは `-r` を、DCX を表示したくないときは `-x` を指定してください。[EWSS](ewss.ja.md) を表示するときは `--ewss` を指定してください。

衛星は、同じメッセージを何度も送信します。1回だけ表示するときは `-u` を指定してください。

入力の形式は、`ublox`、`nmea`、`hex`、`l1s` から選びます。

## u-blox

u-blox の受信機では、形式に `ublox` を指定します。先に [Preparation](preparation.ja.md) のとおりに受信機を設定してください。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600
```
デバイスファイルを開く権限がないときは、sudo を使わずに、ユーザーを `dialout` グループに追加してください。

## Sony Spresense

Sony Spresense では、形式に `nmea` を指定します。ボーレートは、スケッチで設定した値に合わせてください。QZQSM センテンスを保存したテキストファイルも、`nmea` です。
```shell
$ azarashi nmea -f /dev/ttyUSB0 -b 115200
```

## Hexadecimal

メッセージだけの16進数の文字列では、形式に `hex` を指定します。QZQSM センテンスからヘッダとチェックサムを除いた、63桁の文字列です。
```shell
$ echo C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC | azarashi hex
```

## L1S Archive

みちびきの L1S 信号の記録を保存した L1S アーカイブ（拡張子は `.l1s`）では、形式に `l1s` を指定します。
```shell
$ azarashi l1s -f Q002_20260917.l1s
```
アーカイブには、衛星の PRN と、1秒ごとの GPS 時刻とメッセージが入っています。受信時刻はこの GPS 時刻から決まるので、`--time` は指定できません。

DCR、DCX でない記録は読み飛ばします。ファイルが途中で壊れているときは、エラーを1つ出力し、次の正しい記録から続けます。

## English

`--english` を指定すると、DCR を英語で表示します。
```shell
$ azarashi nmea -f messages.log --english
```
英語には、気象庁が公表している表現を使います。気象庁の英語がない部分は、azarashi が訳しています。訳したものの一覧は [English Translation Policy](english-translation-policy.md) にあります。

- 南海トラフ地震に関連する情報には英語がないので、日本語で表示します。
- DCX、EWSS、北西太平洋津波情報は、`--english` を指定しなくても英語です。`--english` を指定すると、「(ja)」の付いた日本語の行を表示しません。
- `--json` と `--verbose` とは併用できません。JSON の `texts` には、いつもすべての言語の文章が入ります。

## Record and Replay

`--record` を指定すると、受信したデータを、そのままファイルに追記します。記録したファイルは、`-f` に指定して再生できます。
```shell
$ azarashi ublox -f /dev/ttyS0 --record qzss.ubx
$ azarashi ublox -f qzss.ubx
```
メッセージの日時には、欠けている部分があります。DCR には年がなく、DCX と EWSS には曜日と時刻しかありません。欠けている部分は、受信時刻から補います。

受信時刻には、[受信機が出力した日付と時刻](api.ja.md#reception-time)を使います。データに日付と時刻が入っていれば、いつ再生しても、日時は正しく表示されます。入っていなければ、現在時刻を使います。前の週や前の年に記録したファイルを再生するときは、記録した時刻を `--time` で指定してください。
```shell
$ azarashi ublox -f qzss.ubx --time 2026-09-01T12:00:00Z
```

## JSON Output

`--json` を指定すると、レポートを1行に1件の JSON（NDJSON）で標準出力に出力します。文字コードは UTF-8 です。エラーは標準エラー出力に出力します。形式の説明は [JSON Output](json.ja.md) にあります。

- 出力は1件ごとにフラッシュします。
- JSON にできないレポートがあると、エラーを出力して、次のメッセージに進みます。
- `head` などの出力先が先に終了したときは、何も出力せずに、終了コード 1 で終了します。
- `--verbose` と `--source` とは併用できません。

```shell
$ azarashi nmea --input messages.log --json > reports.ndjson
```
