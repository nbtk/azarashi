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

DCR と DCX を送信します。EWSS も送信する場合は `--ewss` オプションを指定してください。`-f`、`-b`、`--record` の使い方は [azarashi コマンド](cli.ja.md)と同じです。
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

メッセージを処理するマシンで実行します。
```shell
$ python3 -m azarashi.network.receiver
```
DCR と DCX を表示します。`-r` オプションで DCR を、`-x` オプションで DCX を非表示にできます。EWSS も表示する場合は `--ewss` オプションを指定してください。

`-i` オプションで、受信するネットワークインタフェースを指定できます。Linux でのみ使用できます。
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
デコードできないパケットを受信した場合は、警告をログに出力して受信を続けます。

## Using from a Program

`Receiver.start()` にコールバック関数を渡します。
```python
from azarashi.network.receiver import Receiver

Receiver().start(callback=print, ignore_dcx=False)
```
[`decode_stream()`](api.ja.md#decode_stream) と同様に、デフォルトでは DCR のみを受信します。DCX を受信する場合は `ignore_dcx=False` を、EWSS を受信する場合は `ignore_ewss=False` を指定してください。

レシーバーを使わずに UDP パケットを直接受信する場合は、ペイロードを `azarashi.decode(data, 'net')` に渡してください。
