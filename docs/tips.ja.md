[azarashi](../README.ja.md) / Tips

[English](tips.md) | 日本語

# Tips

よくあるトラブルと対処方法です。

## Nothing Is Printed

起動してから60秒以内にメッセージが届かない場合、azarashi コマンドとトランスミッターは、不足しているものと実際に届いているデータを1行で表示し、受信を続けます。ファイルの場合は、読み終えたときに表示します。

| 表示 | 対処方法 |
|---|---|
| `no data` | 配線、受信機の電源、ポートの名前を確認してください。 |
| `neither NMEA nor UBX` | 受信機のボーレートを `-b` オプションで指定してください。9600、19200、38400、57600、115200 がよく使われます。ファイルの場合は、フォーマットを確認してください。 |
| `give ublox as the format`、`give nmea as the format` | 表示されたフォーマットを指定してください。 |
| `no UBX-RXM-SFRBX` | [Preparation](preparation.ja.md) を参照して、UBX-RXM-SFRBX の出力を有効にしてください。 |
| `no QZQSM or GARLM sentence` | アンテナを空がよく見える場所に置いてください。QZQSM の出力が有効になっていることを、受信機のマニュアルで確認してください。 |
| `no signal for` | アンテナを空がよく見える場所に置いてください。電源投入後は、数分待ってください。コマンドをもう一度実行しても表示される場合は、[Preparation](preparation.ja.md) を参照して、信号の受信を有効にしてください。 |
| `no time for EWSS` | 電源投入後は、数分待ってください。コマンドをもう一度実行しても表示される場合は、[Preparation](preparation.ja.md) を参照して、NMEA の RMC センテンスまたは UBX-NAV-PVT の出力を有効にしてください。 |

EWSS のメッセージは、警報が出ていない間は届きません。EWSS の信号と時刻は、`--message-types` オプションで `ewss` を指定した場合にだけ確認します。

## UnicodeDecodeError

プログラムで途中まで読み込んだテキストモードのストリームを azarashi に渡すと、破損したデータがある場合に、以下の例外が発生することがあります。ファイルは `open(path, 'rb')` のようにバイナリモードで開いてください。
```
[UnicodeDecodeError] 'utf-8' codec can't decode byte 0xNN in position XX: ~
```

## Encountered EOF

ファイルの終端に達したときや、パイプの書き込み側が閉じられたときに表示されます。エラーではなく、正常な動作です。

## DCX Satellite Designation Field

[DCX](dcx.ja.md) の衛星指定マスクを監視する場合は、`unique`（コマンドでは `-u`）を指定しないでください。`unique` による重複判定では衛星指定マスクの違いが考慮されないため、変化を見逃すおそれがあります。
