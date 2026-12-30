[azarashi](../README.ja.md) / Network

[English](network.md) | 日本語

# Network
azarashi には、受信したデータを UDP パケットで別の装置に送るための、送信側と受信側の2つのスクリプトがあります。この2つのスクリプトは、アンテナを置く場所と、データを処理する装置が離れているときに使います。どちらのスクリプトも、IPv4 と IPv6 の両方に対応しています。
## Transmitter
送信側のスクリプトは `azarashi.network.transmitter` です。transmitter は、DCR と DCX の両方のメッセージを送信します。`--ewss` を指定すると、Galileo EWSS のメッセージも送信します。デフォルトの宛先は IPv6 のリンクローカルマルチキャストアドレスです。宛先を変えるときは `-d` で指定してください。`--msg-format` は、以前の名前の `--msg-type` でも指定できます。`-f`、`-b`、`--record` の使い方は [azarashi コマンド](cli.ja.md) と同じです。
```shell
$ python3 -m azarashi.network.transmitter -t ublox -f /dev/ttyS0 -b 9600
```
transmitter のオプションは、次のとおりです。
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
受信側のスクリプトは `azarashi.network.receiver` です。receiver は、DCR と DCX の両方を表示します。DCR を表示したくないときは `-r` を、DCX を表示したくないときは `-x` を指定してください。EWSS も表示するときは `--ewss` を指定してください。受信するインタフェースは `-i` で指定できます。ただし `-i` は Linux の `SO_BINDTODEVICE` を使うので、Linux でしか使えません。
```shell
$ python3 -m azarashi.network.receiver
```
receiver のオプションは、次のとおりです。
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
プログラムから呼ぶ `Receiver.start()` は、[`decode_stream()`](api.ja.md#decode_stream) と同じく、デフォルトで DCX を無視します。DCX も受け取るときは `ignore_dcx=False` を指定してください。EWSS も受け取るときは `ignore_ewss=False` を指定してください。

受信したパケットをデコードできないとき、receiver と `Receiver.start()` は警告をログに出力し、そのパケットを読み飛ばして受信を続けます。
