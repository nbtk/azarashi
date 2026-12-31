[azarashi](../README.md) / Network

English | [日本語](network.ja.md)

# Network

An antenna has to be outdoors or by a window, which is not always near the machine that uses the messages. azarashi has a transmitter, which sends received messages to another machine over UDP, and a receiver, which shows them there. Both work with IPv4 and IPv6.

## Transmitter

Run it on the machine that the GNSS receiver is connected to.
```shell
$ python3 -m azarashi.network.transmitter -t ublox -f /dev/ttyS0 -b 9600
```
`-d` gives the destination. By default it is every machine on the same network (IPv6 link-local multicast).

All messages are sent by default. Choose the messages to send with `--messages`. `--messages`, `-f`, `-b`, `-u` and `--record` work as in the [azarashi command](cli.md).

The receiver takes the time at which a packet arrives as the reception time, and completes the years and dates of messages from it. They are wrong when you send a file recorded in an earlier week or year. Replay such a file with the [azarashi command](cli.md#record-and-replay).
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
                        input serial device, file or pySerial URL (default:
                        stdin)
  -b BAUDRATE, --baudrate BAUDRATE
                        baud rate of the serial device (default: 9600)
  --record RECORD       append the raw input to this file (default: None)
  -u, --unique          suppress duplicate messages (default: False)
  -m MESSAGES, --messages MESSAGES
                        messages to send, separated by commas: dcr, dcx, ewss
                        (default: all)
```

## Receiver

Run it on the machine that uses the messages.
```shell
$ python3 -m azarashi.network.receiver
```
All messages are shown by default. Choose the messages to show with `--messages`, as in the [azarashi command](cli.md). `-r` and `-x` are deprecated, and will be removed in v2.0.0.

`-i` gives the network interface to receive on. It works on Linux only.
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
                        ewss (default: all)
  -r, --ignore-dcr      deprecated, use --messages (default: False)
  -x, --ignore-dcx      deprecated, use --messages (default: False)
  -v, --verbose         verbose mode (default: False)
```
When a packet comes that cannot be decoded, the receiver logs a warning and goes on receiving.

## Using from a Program

In a program, give `Receiver.start()` a function that takes the reports.
```python
from azarashi.network.receiver import Receiver

Receiver().start(callback=print)
```
As with [`decode_stream()`](api.md#decode_stream), every kind of message is received by default. Choose the messages to receive with `messages`.

When the function raises an exception, `start()` ends, and the packets that wait to be received are lost. Catch exceptions inside the function.

To receive the UDP packets yourself, without the receiver, give the content of each packet to `azarashi.decode(data, 'net')`.
