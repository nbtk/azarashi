[azarashi](../README.md) / Network

English | [日本語](network.ja.md)

# Network

azarashi has a transmitter, which sends received messages to another machine over UDP, and a receiver, which shows them there. Use them when the antenna and the machine that uses the messages are apart. Both work with IPv4 and IPv6.

## Transmitter

Run it on the machine that the GNSS receiver is connected to.
```shell
$ python3 -m azarashi.network.transmitter -t ublox -f /dev/ttyS0 -b 9600
```
`-d` gives the destination. By default it is every machine on the same network (IPv6 link-local multicast).

DCR and DCX are sent. Give `--ewss` to send EWSS too. `-f`, `-b` and `--record` work as in the [azarashi command](cli.md).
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

Run it on the machine that uses the messages.
```shell
$ python3 -m azarashi.network.receiver
```
DCR and DCX are shown. Give `-r` to leave out DCR, or `-x` to leave out DCX. Give `--ewss` to show EWSS too.

`-i` gives the network interface to receive on. It works on Linux only.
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
When a packet comes that cannot be decoded, the receiver logs a warning and goes on receiving.

## Using from a Program

In a program, give `Receiver.start()` a function that takes the reports.
```python
from azarashi.network.receiver import Receiver

Receiver().start(callback=print, ignore_dcx=False)
```
As with [`decode_stream()`](api.md#decode_stream), only DCR is received by default. Give `ignore_dcx=False` to receive DCX too, and `ignore_ewss=False` to receive EWSS.

To receive the UDP packets yourself, without the receiver, give the content of each packet to `azarashi.decode(data, 'net')`.
