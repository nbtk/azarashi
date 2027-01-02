[azarashi](../README.md) / Tips

English | [日本語](tips.ja.md)

# Tips

This document collects common problems and what to do about them.

## Nothing Is Printed

Check the following in this order.

1. The wiring, the power of the receiver and the name of the port.
2. The baud rate. When the baud rate of the receiver differs from the one given with `-b`, no message can be found in the data. That is not an error, so nothing is printed. 9600, 19200, 38400, 57600 and 115200 are in common use.
3. The format. Give `ublox` for the UBX frames of a u-blox receiver, and `nmea` for QZQSM sentences.
4. The settings of the receiver. Compare them with [Preparation](preparation.md). For a receiver that outputs QZQSM sentences, check in its manual that their output is turned on.
5. The antenna. Put it where it has a clear view of the sky. After power-on, wait a few minutes.

While there is no warning, no EWSS message comes.

## UnicodeDecodeError

When a stream is open in text mode, broken data can raise the following exception. Open files in binary mode, as in `open(path, 'rb')`.
```
[UnicodeDecodeError] 'utf-8' codec can't decode byte 0xNN in position XX: ~
```

## Encountered EOF

This is not an error. The azarashi command prints it and ends when it reaches the end of a file, or when the program connected to its standard input ends.

## DCX Satellite Designation Field

To watch the satellite designation mask of [DCX](dcx.md) for changes, do not give `unique` (`-u` in the command). It takes messages that differ only in the mask for duplicates.
