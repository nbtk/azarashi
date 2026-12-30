[azarashi](../README.md) / Tips

English | [日本語](tips.ja.md)

# Tips
This document collects common problems and how to recognize them.
## Nothing Is Printed / UnicodeDecodeError
When the baud rate of the receiver and that of the serial port reading it differ, azarashi gets broken bits and finds no message in them. The azarashi command passes over data that is not a message without an error, so time can go by with nothing printed. These are the baud rates in common use.
```
9600, 19200, 38400, 57600, 115200
```
The azarashi command takes the baud rate of the serial port with the [`-b` option](cli.md). See the manual of your receiver for how to set the receiver.

If you give [`decode_stream()`](api.md#decode_stream) a stream opened in text mode, the stream itself can raise the following exception when it reads broken bits. A stream opened in binary mode, `'rb'`, does not raise it. azarashi then passes over the broken line, or reports it with an exception that inherits `AzarashiReadOn`.
```
[UnicodeDecodeError] 'utf-8' codec can't decode byte 0xNN in position XX: ~
```
## Encountered EOF
When the writing side of the stream is closed, the azarashi command prints Encountered EOF to the standard error and ends. This is a normal end, not an error.
## DCX Satellite Designation Field
To watch the satellite designation mask of [DCX messages](dcx.md), do not give `unique` to `decode_stream()`. `unique` does not look at the mask, so it drops a message in which only the mask has changed as a duplicate.
