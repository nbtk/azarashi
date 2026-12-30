[azarashi](../README.md) / Tips

English | [日本語](tips.ja.md)

# Tips

This document collects common problems and what to do about them.

## Nothing Is Printed

Check the baud rate. When the baud rate of the receiver differs from the one given with `-b`, no message can be found in the data. That is not an error, so nothing is printed. These are the baud rates in common use.
```
9600, 19200, 38400, 57600, 115200
```
If the baud rate is right, compare the settings of the receiver with [Preparation](preparation.md).

## UnicodeDecodeError

When a stream is open in text mode, broken data can raise the following exception. Open files in binary mode, as in `open(path, 'rb')`.
```
[UnicodeDecodeError] 'utf-8' codec can't decode byte 0xNN in position XX: ~
```

## Encountered EOF

This is not an error. The azarashi command prints it and ends when it reaches the end of a file, or when the program connected to its standard input ends.

## DCX Satellite Designation Field

To watch the satellite designation mask of [DCX](dcx.md) for changes, do not give `unique` (`-u` in the command). It takes messages that differ only in the mask for duplicates.
