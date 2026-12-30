[azarashi](../README.ja.md) / Network

[English](network.md) | 日本語

# Network

azarashi には、受信したメッセージを UDP でほかの機器に送る transmitter と、それを受け取って表示する receiver があります。アンテナを置く場所と、メッセージを使う機器が離れているときに使います。どちらも、IPv4 と IPv6 に対応しています。

## Transmitter

受信機をつないだ機器で実行します。
```shell
$ python3 -m azarashi.network.transmitter -t ublox -f /dev/ttyS0 -b 9600
```
宛先は `-d` で指定します。デフォルトの宛先は、同じネットワークにあるすべての機器です（IPv6 のリンクローカルマルチキャスト）。

DCR と DCX を送信します。EWSS も送信するときは `--ewss` を指定してください。`-f`、`-b`、`--record` の使い方は [azarashi コマンド](cli.ja.md)と同じです。
```
usage: transmitter.py [-h] [-d DST_HOST] [-p DST_PORT] [-t {hex,nmea,ublox}]
                      [-f INPUT] [-b BAUDRATE] [--record RECORD] [-u] [--ewss]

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
  --ewss                send Galileo EWSS messages too (nmea and ublox,
                        experimental) (default: False)
```

## Receiver

メッセージを使う機器で実行します。
```shell
$ python3 -m azarashi.network.receiver
```
DCR と DCX を表示します。DCR を表示したくないときは `-r` を、DCX を表示したくないときは `-x` を指定してください。EWSS も表示するときは `--ewss` を指定してください。

受信するネットワークインタフェースは `-i` で指定できます。`-i` は Linux でしか使えません。
```
usage: receiver.py [-h] [-b BIND_ADDR] [-p BIND_PORT] [-i BIND_IFACE] [-r]
                   [-x] [--ewss] [-v]

azarashi network receiver

options:
  -h, --help            show this help message and exit
  -b BIND_ADDR, --bind-addr BIND_ADDR
                        address to bind (default: ::)
  -p BIND_PORT, --bind-port BIND_PORT
                        port to bind (default: 2112)
  -i BIND_IFACE, --bind-iface BIND_IFACE
                        iface to bind (default: any)
  -r, --ignore-dcr      ignore dcr messages (default: False)
  -x, --ignore-dcx      ignore dcx messages (default: False)
  --ewss                output Galileo EWSS messages too (experimental)
                        (default: False)
  -v, --verbose         verbose mode (default: False)
```
デコードできないパケットを受け取ると、警告をログに出力して、受信を続けます。

## Using from a Program

プログラムでは、`Receiver.start()` に、レポートを受け取る関数を渡します。
```python
from azarashi.network.receiver import Receiver

Receiver().start(callback=print, ignore_dcx=False)
```
[`decode_stream()`](api.ja.md#decode_stream) と同じく、デフォルトで受け取るのは DCR だけです。DCX も受け取るときは `ignore_dcx=False` を、EWSS も受け取るときは `ignore_ewss=False` を指定してください。

receiver を使わずに、UDP パケットを自分で受け取るときは、パケットの中身を `azarashi.decode(data, 'net')` に渡してください。
