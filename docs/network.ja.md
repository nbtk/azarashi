[azarashi](../README.ja.md) / Network

[English](network.md) | 日本語

# Network

アンテナは屋外や窓際に設置する必要があるため、データを処理するマシンの近くに置けるとは限りません。azarashi には、受信したメッセージを UDP で転送するトランスミッターとレシーバーが付属しています。IPv4 と IPv6 の両方に対応しています。

## Transmitter

受信機を接続したマシンで実行します。
```shell
$ python3 -m azarashi.network.transmitter -t ublox -f /dev/ttyS0 -b 9600
```
宛先は `-d` オプションで指定します。デフォルトでは IPv6 のリンクローカルマルチキャストアドレスに送信します。

デフォルトでは DCR と DCX を送信します。送信するメッセージは `--messages` オプションで選択できます。`--messages`、`-f`、`-b`、`--record` の使い方は [azarashi コマンド](cli.ja.md)と同じです。
```
usage: transmitter.py [-h] [-d DST_HOST] [-p DST_PORT] [-t {hex,nmea,ublox}]
                      [-f INPUT] [-b BAUDRATE] [--record RECORD] [-u]
                      [-m MESSAGES]

azarashi network transmitter

options:
  -h, --help            show this help message and exit
  -d DST_HOST, --dst-host DST_HOST
                        destination host (default: ff02::1)
  -p DST_PORT, --dst-port DST_PORT
                        destination port (default: 2112)
  -t {hex,nmea,ublox}, --msg-format {hex,nmea,ublox}
                        message format (default: nmea)
  -f INPUT, --input INPUT
                        input serial device or file (default: stdin)
  -b BAUDRATE, --baudrate BAUDRATE
                        baud rate of the serial device (default: 9600)
  --record RECORD       append the raw input to this file (default: None)
  -u, --unique          suppress duplicate messages (default: False)
  -m MESSAGES, --messages MESSAGES
                        messages to send, separated by commas: dcr, dcx, ewss
                        (ewss is experimental) (default: dcr,dcx)
```

## Receiver

メッセージを処理するマシンで実行します。
```shell
$ python3 -m azarashi.network.receiver
```
デフォルトでは DCR と DCX を表示します。表示するメッセージは、[azarashi コマンド](cli.ja.md)と同様に `--messages` オプションで選択できます。`-r` と `-x` は非推奨です。v2.0.0 で削除される予定です。

`-i` オプションで、受信するネットワークインタフェースを指定できます。Linux でのみ使用できます。
```
usage: receiver.py [-h] [-b BIND_ADDR] [-p BIND_PORT] [-i BIND_IFACE]
                   [-m MESSAGES] [-r] [-x] [-v]

azarashi network receiver

options:
  -h, --help            show this help message and exit
  -b BIND_ADDR, --bind-addr BIND_ADDR
                        address to bind (default: ::)
  -p BIND_PORT, --bind-port BIND_PORT
                        port to bind (default: 2112)
  -i BIND_IFACE, --bind-iface BIND_IFACE
                        iface to bind (default: any)
  -m MESSAGES, --messages MESSAGES
                        messages to output, separated by commas: dcr, dcx,
                        ewss (ewss is experimental) (default: dcr,dcx)
  -r, --ignore-dcr      deprecated, use --messages (default: False)
  -x, --ignore-dcx      deprecated, use --messages (default: False)
  -v, --verbose         verbose mode (default: False)
```
デコードできないパケットを受信した場合は、警告をログに出力して受信を続けます。

## Using from a Program

`Receiver.start()` にコールバック関数を渡します。
```python
from azarashi.network.receiver import Receiver

Receiver().start(callback=print, messages=('DCR', 'DCX'))
```
[`decode_stream()`](api.ja.md#decode_stream) と同様に、デフォルトでは DCR のみを受信します。受信するメッセージは `messages` で選択できます。

レシーバーを使わずに UDP パケットを直接受信する場合は、ペイロードを `azarashi.decode(data, 'net')` に渡してください。
