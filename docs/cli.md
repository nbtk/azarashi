[azarashi](../README.md) / CLI

English | [日本語](cli.ja.md)

# CLI
The azarashi command decodes messages without a program of your own.
```shell
$ echo '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05' | azarashi nmea
```
These are its options.
```shell
usage: azarashi [-h] [-f INPUT] [-b BAUDRATE] [--record RECORD] [--time TIME]
                [-s] [-u] [-r] [-x] [--ewss] [-v] [--json] [--english]
                {hex,nmea,ublox,l1s}

azarashi CLI

positional arguments:
  {hex,nmea,ublox,l1s}  message format

options:
  -h, --help            show this help message and exit
  -f INPUT, --input INPUT
                        input serial device or file (default: stdin)
  -b BAUDRATE, --baudrate BAUDRATE
                        baud rate of the serial device (default: 9600)
  --record RECORD       append the raw input to this file (default: None)
  --time TIME           time the input was received, e.g. 2026-09-01T12:00:00Z
                        (default: None)
  -s, --source          output the source messages (default: False)
  -u, --unique          suppress duplicate messages (default: False)
  -r, --ignore-dcr      ignore dcr messages (default: False)
  -x, --ignore-dcx      ignore dcx messages (default: False)
  --ewss                output Galileo EWSS messages too (nmea and ublox,
                        experimental) (default: False)
  -v, --verbose         verbose mode (default: False)
  --json                output one JSON record per line (NDJSON) (default:
                        False)
  --english             output the text in English where the report has it
                        (default: False)
```
`-f` takes a serial device or a file. For a serial device, such as `/dev/ttyS0` or `COM3`, give the baud rate with `-b`.

The azarashi command shows both DCR and DCX. Give `-r` to leave out DCR, or `-x` to leave out DCX.
## u-blox
To read a u-blox receiver, give `ublox` as the format.
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600
```
Of the frames the receiver outputs, the azarashi command reads only the DCR and DCX messages of the QZSS L1S signal, and passes over the others.
With `--ewss` it also shows the [EWSS](ewss.md) messages that Galileo satellites broadcast.

If you may not read the device file, do not use sudo. Add the user to the `dialout` group, as [Preparation](preparation.md) shows.
## Sony Spresense
To read a Sony Spresense, give `nmea` as the format. The baud rate is the one set in your sketch.
```shell
$ azarashi nmea -f /dev/ttyUSB0 -b 115200
```
## Hexadecimal
To read hexadecimal strings, give `hex` as the format. The input of `hex` is the 63 hexadecimal digits of the message: a QZQSM sentence without its header and checksum.
```shell
$ echo C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC | azarashi hex
```
## L1S Archive
To read an L1S archive, a file with the extension `.l1s`, give `l1s` as the format.
```shell
$ azarashi l1s -f Q002_20260917.l1s
```
The first byte of an archive is the PRN of the satellite. A record for each second follows: a GPS time of 4 bytes and an L1S message of 32 bytes.

`satellite_prn` of a report is the PRN of the archive. The reception time of a report is the GPS time of its record, turned into UTC. As the record gives that time, `--time` cannot be used.

An archive also holds messages that augment positioning. The azarashi command passes over the records that are not DCR or DCX.

Bytes can be missing from a file, or be there twice, so that the records are out of step. The azarashi command then reports one error, looks for the place where the records are in step again, and reads on from there.
## English
With `--english` the azarashi command shows DCR reports in English. The text is the English that JMA publishes. Where JMA has none, azarashi has translated it. The [English Translation Policy](english-translation-policy.md) gives the sources and the rules.
```shell
$ azarashi nmea -f messages.log --english
```
DCX, EWSS and the Northwest Pacific Tsunami information are shown in English without `--english`. With it, the azarashi command leaves out the Japanese lines, marked "(ja)", of DCX and EWSS reports. The Nankai Trough earthquake information has no English text, so it is shown in Japanese even with `--english`.
`--english` cannot be used with `--json` or `--verbose`. In JSON, `texts` holds the text in every language the report has.

## Record and Replay
With `--record` the azarashi command appends the received data to a file as it comes, while it decodes it. Give the recorded file with `-f`, or send it to the standard input, to go through the same reception again.
```shell
$ azarashi ublox -f /dev/ttyS0 --record qzss.ubx
$ azarashi ublox -f qzss.ubx
```
The dates and times in messages are not complete. Those of DCR have no year, and those of DCX and EWSS have only a day of the week and a time. The azarashi command completes them from the reception time. That is [the date and time in the data that the receiver outputs](api.md#decode_stream), or the current time when the data has none. For a file without a date and time that was recorded in an earlier week or year, give the time of the recording with `--time`. The reception time in the output is then that time too.
```shell
$ azarashi ublox -f qzss.ubx --time 2026-09-01T12:00:00Z
```

## JSON Output

With `--json` the standard output has one JSON record per line (NDJSON). The azarashi command flushes the output after each record. Errors and Encountered EOF go to the standard error.
If a report cannot be turned into JSON, the azarashi command writes the error to the standard error, passes over the report and reads on.
When a reader such as `head` stops reading and the pipe is closed, the azarashi command ends without writing anything. The exit status is 1.
The JSON is always UTF-8.

`--json` cannot be used with `--verbose` or `--source`. [JSON Output](json.md) defines the output.

```shell
azarashi nmea --input messages.log --json > reports.ndjson
```
