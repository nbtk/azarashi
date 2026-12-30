[azarashi](../README.md) / Network

English | [日本語](network.ja.md)

# Network
azarashi has two scripts, a transmitter and a receiver, that send received data to another machine in UDP packets. Use them when the antenna and the machine that processes the data are apart. Both work with IPv4 and IPv6.
## Transmitter
The transmitter is `azarashi.network.transmitter`. It sends both DCR and DCX messages. With `--ewss` it sends Galileo EWSS messages too. The default destination is an IPv6 link-local multicast address; give another with `-d`. `--msg-format` can also be written with its earlier name, `--msg-type`. `-f`, `-b` and `--record` work as in the [azarashi command](cli.md).
```shell
$ python3 -m azarashi.network.transmitter -t ublox -f /dev/ttyS0 -b 9600
```
These are its options.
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
The receiver is `azarashi.network.receiver`. It shows both DCR and DCX. Give `-r` to leave out DCR, or `-x` to leave out DCX. Give `--ewss` to show EWSS too. `-i` chooses the interface to receive on. It uses `SO_BINDTODEVICE` of Linux, so it works on Linux only.
```shell
$ python3 -m azarashi.network.receiver
```
These are its options.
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
`Receiver.start()`, for use from a program, ignores DCX by default, as [`decode_stream()`](api.md#decode_stream) does. Give `ignore_dcx=False` to receive DCX too, and `ignore_ewss=False` for EWSS.

When a received packet cannot be decoded, the receiver and `Receiver.start()` log a warning, pass over the packet and go on receiving.
