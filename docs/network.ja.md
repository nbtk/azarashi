[azarashi](../README.ja.md) / Network

[English](network.md) | 日本語

# Network

アンテナは屋外や窓際に設置する必要があるため、メッセージを利用するマシンの近くに置けるとは限りません。azarashi には、受信したメッセージを UDP で別のマシンに転送するトランスミッターと、転送されたメッセージを表示するレシーバーが付属しています。IPv4 と IPv6 の両方に対応しています。

## Transmitter

受信機を接続したマシンで実行します。
```shell
$ python3 -m azarashi.network.transmitter -t ublox -f /dev/ttyS0 -b 9600
```
宛先は `-d` オプションに、アドレスまたはホスト名で指定します。デフォルトは IPv6 のリンクローカルマルチキャスト `ff02::1` で、同じネットワーク上のすべてのマシンに送信します。ネットワークインタフェースが複数あるマシンでは、`-d ff02::1%eth0` のように、送信に使用するインタフェースを付けてください。IPv6 を使用できないネットワークでは、宛先の IPv4 アドレスか、`-d 192.168.1.255` のようなブロードキャストアドレスを指定してください。

ホスト名からアドレスへの変換は、起動時に1回だけ行います。アドレスが変わった場合は、トランスミッターを再起動してください。

デフォルトではすべてのメッセージを送信します。送信するメッセージは `--message-types` オプションで選択できます。`--message-types`、`-f`、`-b`、`-u`、`--record` の使い方と[終了ステータス](cli.ja.md#exit-status)は、[azarashi コマンド](cli.ja.md)と同じです。

UDP パケットは、途中で失われることがあります。`-u` を指定すると同じメッセージを1回しか送信しないため、そのパケットが失われると、レシーバーには表示されません。重複を除くには、トランスミッターではなくレシーバーに `-u` を指定してください。

レシーバーでは、パケットが届いた時刻が受信時刻になり、メッセージの年や日付もこの時刻から補完されます。そのため、先週以前や前年以前に記録したファイルを送信すると、正しい日時になりません。記録したファイルの再生には [azarashi コマンド](cli.ja.md#record-and-replay)を使用してください。
```
usage: transmitter.py [-h] [-d DST_HOST] [-p DST_PORT] [-t {hex,nmea,ublox}]
                      [-f INPUT] [-b BAUDRATE] [--record RECORD] [-u]
                      [-m MESSAGE_TYPES]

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
                        input serial device, file or pySerial URL (default:
                        stdin)
  -b BAUDRATE, --baudrate BAUDRATE
                        baud rate of the serial device (default: 9600)
  --record RECORD       append the raw input to this file (default: None)
  -u, --unique          suppress duplicate messages (default: False)
  -m MESSAGE_TYPES, --message-types MESSAGE_TYPES
                        types of messages to send, separated by commas: dcr,
                        dcx, ewss (default: all)
```

## Receiver

メッセージを処理するマシンで実行します。
```shell
$ python3 -m azarashi.network.receiver
```
メッセージは、UTC の時刻が付いたログとして標準エラー出力に出力します。デフォルトではすべてのメッセージを表示します。[azarashi コマンド](cli.ja.md)と同様に、表示するメッセージは `--message-types` オプションで選択でき、`-u` オプションを指定すると同じメッセージを1回だけ表示します。`-r` と `-x` は非推奨です。v2.0.0 で削除される予定です。

デフォルトでは、IPv6 と IPv4 の両方のパケットを受信します。IPv6 が無効なマシンでは、`-b 0.0.0.0` を指定してください。

**レシーバーは、パケットの送信元を確認しません。** ポートにパケットを送信できる人は誰でも、偽の警報を送信できます。信頼できるネットワークで使用し、ポートをインターネットに公開しないでください。

`-i` オプションで、受信するネットワークインタフェースを指定できます。Linux でのみ使用できます。
```
usage: receiver.py [-h] [-b BIND_ADDR] [-p BIND_PORT] [-i BIND_IFACE] [-u]
                   [-m MESSAGE_TYPES] [-r] [-x] [-v]

azarashi network receiver

options:
  -h, --help            show this help message and exit
  -b BIND_ADDR, --bind-addr BIND_ADDR
                        address to bind (default: ::)
  -p BIND_PORT, --bind-port BIND_PORT
                        port to bind (default: 2112)
  -i BIND_IFACE, --bind-iface BIND_IFACE
                        iface to bind (default: any)
  -u, --unique          suppress duplicate messages (default: False)
  -m MESSAGE_TYPES, --message-types MESSAGE_TYPES
                        types of messages to output, separated by commas: dcr,
                        dcx, ewss (default: all)
  -r, --ignore-dcr      deprecated, use --message-types (default: False)
  -x, --ignore-dcx      deprecated, use --message-types (default: False)
  -v, --verbose         verbose mode (default: False)
```
デコードできないパケットを受信した場合は、警告をログに出力して受信を続けます。終了するには、Ctrl-C を押すか、シグナル SIGTERM を送信してください。受信に使用するアドレスまたはポートを使用できない場合は、終了ステータス 1 で終了します。

## Using from a Program

```python
Receiver(bind_addr='::', bind_port=2112, bind_iface='any', address_family=socket.AF_UNSPEC)
Receiver.start(callback=None, callback_args=(), callback_kwargs=None, ignore_dcr=None, ignore_dcx=None, *, unique=False, message_types=None)
```
`Receiver.start()` にコールバック関数を渡します。
```python
from azarashi.network.receiver import Receiver

Receiver().start(callback=print)
```
[`decode_stream()`](api.ja.md#decode_stream) と同様に、デフォルトではすべての種類のメッセージを受信します。受信するメッセージは `message_types` で選択でき、重複したメッセージは `unique` で無視できます。コールバック関数を渡さない場合は、各レポートのフィールドをログに出力します。引数に誤りがある場合は、`decode_stream()` と同じ例外が送出されます。アドレスを使用できない場合は `OSError` が送出されます。

コールバック関数が例外を送出すると `start()` は終了し、受信待ちのパケットは失われます。例外はコールバック関数の中で処理してください。

`Transmitter.start()` は、[ストリーム](api.ja.md#decode_stream)のメッセージを送信します。ストリームを指定しない場合は、標準入力のメッセージを送信します。
```python
Transmitter(dst_host='ff02::1', dst_port=2112, address_family=socket.AF_UNSPEC)
Transmitter.start(stream=None, msg_format='ublox', unique=False, *, message_types=None)
```
引数と例外は `decode_stream()` と同じです。プログラムですでに取得したレポートを送信するには、`Transmitter.handler()` に渡してください。

レシーバーを使わずに UDP パケットを直接受信する場合は、ペイロードを `azarashi.decode(data, 'net')` に渡してください。

## Packets

1つのパケットには、1つのメッセージが含まれます。

| メッセージ | 内容 |
|---|---|
| DCR、DCX | 1バイトの衛星 ID（PRN の下位6ビット）と、32バイトのメッセージ（250ビット。余ったビットは 0）。今後のバージョンで、末尾にバイトが追加されることがあります。 |
| EWSS | [GARLM センテンス](json.ja.md#reception) |
