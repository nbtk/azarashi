[azarashi](../README.md) / Network

English | [日本語](network.ja.md)

# Network

An antenna has to be outdoors or by a window, which is not always near the machine that uses the messages. azarashi has a transmitter, which sends received messages to another machine over UDP, and a receiver, which shows them there. Both work with IPv4 and IPv6.

## Transmitter

Run it on the machine that the GNSS receiver is connected to.
```shell
$ python3 -m azarashi.network.transmitter -t ublox -f /dev/ttyS0 -b 9600
```
`-d` gives the destination, as an address or a host name. By default it is every machine on the same network (IPv6 link-local multicast, `ff02::1`). On a machine with several network interfaces, add the one to send from, such as `-d ff02::1%eth0`. On a network without IPv6, give the IPv4 address of the destination or a broadcast address, such as `-d 192.168.1.255`.

A host name is turned into an address only once, at the start. When the address changes, start the transmitter again.

All messages are sent by default. Choose the messages to send with `--message-types`. `--message-types`, `-f`, `-b`, `-u` and `--record` work as in the [azarashi command](cli.md). The [exit statuses](cli.md#exit-status) are the same too.

UDP packets can be lost on the way. With `-u` a message is sent only once, and the receiver never shows one whose packet is lost. To leave out duplicates, give `-u` to the receiver instead.

The receiver takes the time at which a packet arrives as the reception time, and completes the years and dates of messages from it. They are wrong when you send a file recorded in an earlier week or year. Replay such a file with the [azarashi command](cli.md#record-and-replay).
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

Run it on the machine that uses the messages.
```shell
$ python3 -m azarashi.network.receiver
```
Messages are written to the standard error as a log, each with the time in UTC. All messages are shown by default. Choose the messages to show with `--message-types`, and give `-u` to show the same message only once, as in the [azarashi command](cli.md). `-r` and `-x` are deprecated, and will be removed in v2.0.0.

By default the receiver takes packets of both IPv6 and IPv4. On a machine where IPv6 is turned off, give `-b 0.0.0.0`.

**The receiver does not check who sent a packet.** Anyone who can send packets to the port can send a false warning. Use it on a trusted network, and do not open the port to the Internet.

`-i` gives the network interface to receive on. It works on Linux only.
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
When a packet comes that cannot be decoded, the receiver logs a warning and goes on receiving. Ctrl-C or the signal SIGTERM ends it. When it cannot use the address or the port to receive on, it ends with the exit status 1.

## Using from a Program

```python
Receiver(bind_addr='::', bind_port=2112, bind_iface='any', address_family=socket.AF_UNSPEC)
Receiver.start(callback=None, callback_args=(), callback_kwargs=None, ignore_dcr=None, ignore_dcx=None, *, unique=False, message_types=None)
```
Give `Receiver.start()` a function that takes the reports.
```python
from azarashi.network.receiver import Receiver

Receiver().start(callback=print)
```
As with [`decode_stream()`](api.md#decode_stream), every kind of message is received by default. Choose the messages to receive with `message_types`, and leave out duplicates with `unique`. Without a function, the receiver writes the fields of each report to the log. Wrong arguments raise the same exceptions as with `decode_stream()`. An address that cannot be used raises `OSError`.

When the function raises an exception, `start()` ends, and the packets that wait to be received are lost. Catch exceptions inside the function.

`Transmitter.start()` sends the messages of a [stream](api.md#decode_stream), or of the standard input when none is given.
```python
Transmitter(dst_host='ff02::1', dst_port=2112, address_family=socket.AF_UNSPEC)
Transmitter.start(stream=None, msg_format='ublox', unique=False, *, message_types=None)
```
Its arguments and exceptions are those of `decode_stream()`. To send a report that your program already has, give it to `Transmitter.handler()`.

To receive the UDP packets yourself, without the receiver, give the content of each packet to `azarashi.decode(data, 'net')`.

## Packets

One packet has one message.

| Message | Content |
|---|---|
| DCR, DCX | 1 byte of the satellite ID, which is the lower 6 bits of the PRN, and the 250 bits of the message in 32 bytes. The unused bits are 0. Later versions may add bytes at the end. |
| EWSS | a [GARLM sentence](json.md#reception) |
