[azarashi](../README.md) / CLI

English | [日本語](cli.ja.md)

# CLI

The azarashi command decodes messages without a program of your own.
```shell
$ echo '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05' | azarashi nmea
```
These are its options.
```shell
usage: azarashi [-h] [--version] [-f INPUT] [-b BAUDRATE] [--record RECORD]
                [--time TIME] [-s] [-u] [-m MESSAGE_TYPES] [-r] [-x] [-v]
                [--json] [--english]
                {hex,nmea,ublox,l1s}

azarashi CLI

positional arguments:
  {hex,nmea,ublox,l1s}  message format

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
  -f INPUT, --input INPUT
                        input serial device, file or pySerial URL (default:
                        stdin)
  -b BAUDRATE, --baudrate BAUDRATE
                        baud rate of the serial device (default: 9600)
  --record RECORD       append the raw input to this file (default: None)
  --time TIME           time the input was received, e.g. 2026-09-01T12:00:00Z
                        (default: None)
  -s, --source          output the source messages (default: False)
  -u, --unique          suppress duplicate messages (default: False)
  -m MESSAGE_TYPES, --message-types MESSAGE_TYPES
                        types of messages to output, separated by commas: dcr,
                        dcx, ewss (default: all)
  -r, --ignore-dcr      deprecated, use --message-types (default: False)
  -x, --ignore-dcx      deprecated, use --message-types (default: False)
  -v, --verbose         output all fields as JSON (default: False)
  --json                output one JSON record per line (NDJSON) (default:
                        False)
  --english             output the text in English where the report has it
                        (default: False)
```
`-f` takes a serial device or a file. For a serial device, such as `/dev/ttyS0` or `COM3`, also give the baud rate with `-b`.

`-f` also takes a [pySerial URL](https://pyserial.readthedocs.io/en/latest/url_handlers.html). For example, `socket://192.168.1.10:2000` receives from a serial device on another machine through a server such as ser2net. Set the server to pass on the data unchanged (raw), and set the baud rate on the server. With a server that supports RFC 2217, use `rfc2217://`, and set the baud rate with `-b`. `rfc2217://` needs ser2net 4.6.1 or later. When the network is cut or the other machine loses power, the command keeps waiting without an error. To receive for a long time over a network, write a program that [opens the stream again](api.md#azarashidisconnectederror).

By default the command shows DCR, DCX and [EWSS](ewss.md). To show only some of them, give `--message-types` one or more of `dcr`, `dcx` and `ewss`, separated by commas, such as `--message-types ewss` or `--message-types dcr,dcx`. `-r` and `-x` are deprecated, and will be removed in v2.0.0.

Satellites send the same message many times. While there is no DCX alert, they also keep sending null messages of DCX. Give `-u` to show the same message only once. It is shown again when it comes after a gap of more than 24 hours. An update of a warning that says the same as an earlier update is not shown either when it comes within 24 hours of it.

`-v` shows all fields of each message as JSON in place of the text. They are [those of the report](reports.md#common-fields), with bytes in hexadecimal and times in UTC. For a program that reads the output, use [`--json`](#json-output). `-s` adds what the message was decoded from after `# src:`, and the message itself after `# hex:`. The source is in hexadecimal for `ublox` and `l1s`.

The format of the input is one of `ublox`, `nmea`, `hex` and `l1s`.

## u-blox

For a u-blox receiver, give `ublox` as the format. Set up the receiver first, as [Preparation](preparation.md) shows.
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600
```
If you do not have permission to open the device file, add the user to the `dialout` group instead of using sudo.

## NMEA

For a receiver that outputs NMEA QZQSM sentences, or a text file of QZQSM sentences or of the GARLM sentences of EWSS, give `nmea` as the format.
```shell
$ azarashi nmea -f /dev/ttyUSB0 -b 115200
```

## Hexadecimal

For messages in hexadecimal, give `hex` as the format. A message of DCR or DCX has 63 digits, and one of EWSS 40. The option `-s` shows them after `# hex:`.
```shell
$ echo C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC | azarashi hex
```

## L1S Archive

For an L1S archive (a file with the extension `.l1s`), which is a record of the L1S signal of QZSS, give `l1s` as the format.
```shell
$ azarashi l1s -f Q002_20260917.l1s
```
An archive has the PRN of the satellite, and a GPS time and a message for each second. Give one archive at a time, because the PRN is only at its beginning. The GPS time gives the reception time, so `--time` cannot be given.

Records that are not DCR or DCX are passed over. A record that is damaged gives an error, and the command goes on with the next one. When bytes are missing in the middle of the file, the command prints an error there and ends.

## English

`--english` shows DCR in English.
```shell
$ azarashi nmea -f messages.log --english
```
The English is the wording that JMA publishes. Where JMA has none, azarashi has translated it. The [English Translation Policy](english-translation-policy.md) lists what it translated.

- The Nankai Trough earthquake information has no English, so it is shown in Japanese.
- DCX, EWSS and the Northwest Pacific Tsunami information are in English even without `--english`. With it, the Japanese lines marked "(ja)" are left out.
- It cannot be used with `--json` or `--verbose`. JSON has the names in both Japanese and English.

## Record and Replay

`--record` appends the received data to a file as it is. Give the recorded file to `-f` to replay it.
```shell
$ azarashi ublox -f /dev/ttyS0 --record qzss.ubx
$ azarashi ublox -f qzss.ubx
```
The dates and times in messages are not complete. Those of DCR have no year, and those of DCX and EWSS have only a day of the week and a time. The rest comes from the reception time.

The reception time is [the date and time that the receiver outputs](api.md#reception-time). When the data has them, dates are right whenever you replay it. When it does not, the current time is used. To replay a file recorded in an earlier week or year, give the time of the recording with `--time`. A time without a time zone is taken as local time. EWSS cannot be received from data without the date and time, even with `--time`.
```shell
$ azarashi ublox -f qzss.ubx --time 2026-09-01T12:00:00Z
```

## Exit Status

| Status | Meaning |
|---|---|
| 0 | the input has ended |
| 1 | the input or the output failed: a file that does not exist, a device that was pulled out, or a program taking the output that ended first |
| 2 | an option is wrong |

Ctrl-C ends the command as the signal SIGINT does, which a shell gives as 130. A message that cannot be decoded does not change the status.

## JSON Output

`--json` writes each report to the standard output as one line of JSON (NDJSON), in UTF-8. Errors go to the standard error. [JSON Output](json.md) describes the format.

- The output is flushed after each report.
- When a report cannot be turned into JSON, the command prints an error and goes on to the next message.
- When the program that takes the output, such as `head`, ends first, the command ends with the exit status 1 and no error message.
- It cannot be used with `--verbose`, `--source` or `--english`.

```shell
$ azarashi nmea --input messages.log --json > reports.ndjson
```
