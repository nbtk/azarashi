[azarashi](../README.md) / Tips

English | [日本語](tips.ja.md)

# Tips

This document collects common problems and what to do about them.

## Nothing Is Printed

When no message has come in the first 60 seconds, the azarashi command and the transmitter print one line that says what is missing and what the data has instead, and go on receiving. With a file, they print it at the end.

| Line | What to do |
|---|---|
| `no data` | Check the wiring, the power of the receiver and the name of the port. |
| `neither NMEA nor UBX` | Give the baud rate of the receiver with `-b`. 9600, 19200, 38400, 57600 and 115200 are in common use. For a file, check the format. |
| `give ublox as the format`, `give nmea as the format` | Give the format that the line names. |
| `no UBX-RXM-SFRBX` | Turn on the output of UBX-RXM-SFRBX as in [Preparation](preparation.md). |
| `no QZQSM or GARLM sentence` | Put the antenna where it has a clear view of the sky. Check in the manual of the receiver that the output of QZQSM is turned on. |
| `no signal for` | Put the antenna where it has a clear view of the sky. After power-on, wait a few minutes. If the line comes again when you run the command again, turn on the signal as in [Preparation](preparation.md). |
| `no time for EWSS` | After power-on, wait a few minutes. If the line comes again when you run the command again, turn on the output of the NMEA sentence RMC or of UBX-NAV-PVT as in [Preparation](preparation.md). |

While there is no warning, no EWSS message comes. The signal of EWSS and the time are checked only when you name `ewss` in `--message-types`.

## UnicodeDecodeError

When your program has read from a stream in text mode and then gives it to azarashi, broken data can raise the following exception. Open files in binary mode, as in `open(path, 'rb')`.
```
[UnicodeDecodeError] 'utf-8' codec can't decode byte 0xNN in position XX: ~
```

## Encountered EOF

This is not an error. The azarashi command prints it and ends when it reaches the end of a file, or when the program connected to its standard input ends.

## DCX Satellite Designation Field

To watch the satellite designation mask of [DCX](dcx.md) for changes, do not give `unique` (`-u` in the command). It takes messages that differ only in the mask for duplicates.
