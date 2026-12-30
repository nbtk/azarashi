[azarashi](../README.md) / API

English | [日本語](api.ja.md)

# API
This document describes the functions and exceptions for using azarashi from a program. For the command, see [CLI](cli.md).
## decode()
```python
azarashi.decode(msg, msg_format='nmea', timestamp=None)
```
- `msg`: the message to decode.
- `msg_format`: the format of the input: `nmea`, `hex` or `ublox`. The default is `nmea`. `nmea` and `hex` messages can be str or bytes; give the bytes that `readline()` of pySerial returns as they are. A `ublox` frame is bytes.
  - `spresense` is another name for `nmea`.
  - `net` is for decoding, in a program of your own, the UDP packets that the [transmitter](network.md#transmitter) sends. A packet is 33 bytes: the satellite ID in the first byte, then the message.
  - `l1s` cannot be used with `decode()`. An L1S archive gives the PRN of the satellite only at its beginning, so read it with `decode_stream()`.
- `timestamp`: the time the message was received. The default is now. azarashi completes the years and dates that messages lack from this time. When you decode [a message recorded earlier](cli.md#record-and-replay), give the time of the recording. A datetime without a time zone is taken as local time of the machine.

`decode()` returns a report only for DCR messages, Message Type 43 of L1S, and DCX messages, Message Type 44. For other L1S messages, such as those that augment positioning, it raises [AzarashiInvalidMessageError](#azarashiinvalidmessageerror). It also does so for a u-blox frame that is not of the QZSS L1S signal. With `ublox`, however, it also decodes a [Galileo EWSS](ewss.md#receiving) message, given as the frames of its eight pages joined. To read everything a receiver outputs, use `decode_stream()`, which passes over the frames that are not such messages.
### Example
`decode()` returns a report. See [Reports](reports.md) for the classes, their fields and decoded examples.
```python
>>> import azarashi
>>> report = azarashi.decode('$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05')
>>> report.disaster_category, report.magnitude
('緊急地震速報', '7.2')
```
## decode_stream()
```python
azarashi.decode_stream(stream, msg_format='nmea', callback=None, callback_args=(), callback_kwargs=None, unique=False, ignore_dcr=False, ignore_dcx=True, timestamp=None, ignore_ewss=True)
```
- `stream`: the stream to read messages from. Open a serial device with pySerial and give it. Open a file in binary mode, as in `open(path, 'rb')`.
- `msg_format`: the format of the input: `nmea`, `hex`, `ublox` or `l1s`. The default is `nmea`. `spresense` is another name for `nmea`.
  With `ublox`, `decode_stream()` reads only the DCR and DCX messages of the QZSS L1S signal, and passes over other frames. With `ignore_ewss=False` it also reads the EWSS of Galileo.
  `l1s` is an L1S archive, a file with the extension `.l1s`. The GPS time of each record gives its reception time, so `timestamp` cannot be given. `decode_stream()` passes over records that are not DCR or DCX.
  With `nmea` and `hex`, `decode_stream()` raises AzarashiInvalidMessageError for a message that is not DCR or DCX. With `nmea` and `ignore_ewss=False` it also reads EWSS from `$GARLM` sentences.
  `net` cannot be used with a stream. Call `decode(data, 'net')` for each datagram.
- `callback`: a function that takes a report. When `callback` is `None`, `decode_stream()` decodes one message and returns its report. When a function is given, `decode_stream()` goes on decoding until an exception occurs, and calls the function for each report, like this.
```python
callback(report, *callback_args, **callback_kwargs)
```
- `callback_args`: positional arguments for the function.
- `callback_kwargs`: keyword arguments for the function.
- `unique`: whether to take reports that are equal by `==` as duplicates and ignore them. To pass a report on means here to call the callback, or to return the report when there is no callback.
  - `False`: duplicates are not ignored. This is the default.
  - `True`: a report equal by `==` to one that is remembered is ignored from the second time on. It is not forgotten with time. The exception is the [Nankai Trough information](dcr.md#dcrnankaitroughearthquake): when the pages of another stream complete its text, a page that has come before is passed on once more.
  - a number of seconds: a report is passed on again only when no equal one has come for longer than that. For example, with `unique=60`, a message that comes every 30 seconds is passed on only the first time. When it comes after a gap of more than 60 seconds, it is passed on again.

  With `True` and with a number of seconds, the latest 256 reports are remembered. A report equal to one that is no longer remembered is passed on again.

  What is remembered belongs to the stream object. Reports from different stream objects are not taken as duplicates, even when `==` finds them equal. To open a device again, see [AzarashiReopenStream](#azarashireopenstream).

  A report is remembered as passed on after the callback has returned normally. When the callback fails, `decode_stream()` lets the exception through to the caller, and passes on the next equal report. Without a callback, `decode_stream()` remembers the report before it returns it.
- `ignore_dcr`: give `True` to ignore DCR messages. The default is `False`.
- `ignore_dcx`: whether to ignore DCX messages. The default is `True`, so they are ignored. Give `False` to receive them too.
- `timestamp`: the time the data of the stream was received. When it is not given, `decode_stream()` uses the date and time in the data that the receiver outputs: in the NMEA sentence RMC and in UBX-NAV-PVT. Until a date and time have come, it uses the current time.
  When you read [data recorded earlier](cli.md#record-and-replay) that has no date and time, give the time of the recording. The time given is used for every report, so do not give it for live reception.
- `ignore_ewss`: whether to ignore [Galileo EWSS](ewss.md) messages. The default is `True`, so they are ignored. Give `False` to receive them. EWSS can be read only with the format `ublox` or `nmea`.

When `unique` is a number of seconds, `decode_stream()` measures the time by the `timestamp` of the reports. If you give `timestamp` to `decode_stream()`, that time does not advance, so an equal report is not passed on again.

When an argument is wrong, `decode_stream()` raises an exception that inherits [AzarashiFixTheCall](#azarashifixthecall).
### Example
This example opens a serial device with pySerial, reads it, and gives each decoded report to `print()`.
```python
>>> import azarashi
>>> import serial
>>> ser = serial.Serial('/dev/ttyS0', 9600)
>>> azarashi.decode_stream(ser, msg_format='ublox', callback=print)
```
## reset_reading_state()

```python
azarashi.reset_reading_state(stream, msg_format='nmea')
```

`reset_reading_state()` throws away data that azarashi has read from `stream` and not finished with. It keeps what is remembered of duplicates. It returns `None`.
Use it when you decide to open the same stream again without having received [AzarashiReopenStream](#azarashireopenstream). When you receive AzarashiReopenStream, azarashi has already thrown away the unfinished data, at the moment the stream broke.

Call it in this order.

1. Wait until every `decode_stream()` that reads the stream, and every callback, has ended.
2. Call `reset_reading_state()` with the stream, before it is opened again, and the format it was read in.
3. Open the stream again with `close()` and `open()`, and go on reading.

When you receive AzarashiTimeoutError, do not reset. The next read goes on from where it was.

What is thrown away is: a line or a UBX frame not read to its end, the pages of an EWSS message being gathered, QZQSM sentences that follow another on the same line and are not decoded yet, and, of an L1S archive, an unfinished record and the PRN and GPS time of the archive. All of it goes, whichever format it was read in.
After a reset, azarashi reads an L1S archive from the PRN at its beginning.

With ublox and l1s, a stream without `read1()` is read through its `.buffer`. When you give `sys.stdin`, for example, azarashi reads `sys.stdin.buffer`.
`reset_reading_state()` then throws away the unfinished data read from `.buffer`, including that of other streams that read the same `.buffer`.
If you replace a read method of the stream, or its `.buffer`, call this before you do. If unfinished data from before remains in the replacement as well, call it after that too.

When the format does not fit, or the stream lacks the method, `reset_reading_state()` throws nothing away and raises the same exceptions as `decode_stream()`.

While `decode_stream()` reads the same stream in another thread, `decode_stream()` and `reset_reading_state()` wait until that call ends.
This wait is not part of the `timeout` of the stream, so it can be longer than `timeout`.

## JSON Output

`to_json_dict()` of a report returns a dictionary for JSON, and `to_ndjson()` a string of one record with a newline.
`json_schema()` returns the JSON Schema of the output as a dictionary, and `json_code_tables()` the code tables that the output refers to.
See [JSON Output](json.md) for the details.

## AzarashiException
Every exception that azarashi raises inherits this class. Catch it when you want all failures that azarashi reports in one place, for example to log them together.

This class itself does not say what to do next. The following four do. A reading loop catches the first three. The fourth cannot be cured by reading on, so let it out.

| Class to catch | What to do |
| --- | --- |
| [AzarashiReadOn](#azarashireadon) | read the next message |
| [AzarashiReopenStream](#azarashireopenstream) | open the stream again |
| [AzarashiStopReading](#azarashistopreading) | stop reading |
| [AzarashiFixTheCall](#azarashifixthecall) | correct the call; do not catch it in the loop |

These four are not raised themselves. The classes that inherit them are, and tell what happened. Those are the names you see in a log.

```
AzarashiException
├── AzarashiReadOn                  read the next message
│   ├── AzarashiDecodeError
│   │   ├── AzarashiInvalidMessageError
│   │   └── AzarashiNotImplementedError
│   └── AzarashiTimeoutError
├── AzarashiReopenStream            open the stream again
│   ├── AzarashiDisconnectedError
│   └── AzarashiStreamClosedError
├── AzarashiStopReading             stop reading
│   └── AzarashiNoMoreData
└── AzarashiFixTheCall              correct the call
    ├── AzarashiUnsupportedFormatError
    └── AzarashiArgumentTypeError
```

There can be more classes that tell what happened when a specification is revised or a format is added. If you catch the four, you need not change your code then.

`.message` of an exception is the reason of the failure. Its `str()` also has the message that was received, if there is one.
## AzarashiReadOn
AzarashiReadOn says that no report was obtained. Every exception for a message that cannot be read, that azarashi does not decode, or that is not complete yet inherits it.

The stream is sound when you receive AzarashiReadOn. Catch it and call `decode_stream()` again. A message that cannot be read is lost, but reading goes on with the next one. A message that is not complete is read on from where it was at the next call.

[Minimal Loop](#minimal-loop) has an example.
## AzarashiDecodeError
AzarashiDecodeError says that a message could not be made into a report. It is the parent of the next two classes. Catch it to catch every failure to decode.

It inherits `ValueError`, so `except ValueError` catches it too.
## AzarashiInvalidMessageError
AzarashiInvalidMessageError is raised when the message itself cannot be read: its checksum or CRC does not match, its length is wrong, it is empty, it is not a DCR or DCX message, or its DCR version or kind of disaster is one that azarashi does not support, so that it cannot tell which report to make. An empty message raises it too, because the stream has not ended. A code value that is not in the specification does not raise it by itself. azarashi puts such a value in the report under a name such as `火山(コード番号：999)`, volcano (code number: 999).
## AzarashiNotImplementedError
AzarashiNotImplementedError is raised for a message that azarashi does not support, such as one of an experimental broadcast. Once such a broadcast begins, it is raised often. Except for debugging you may catch and ignore it.

**It does not inherit `NotImplementedError`.** `except NotImplementedError` and `except RuntimeError` do not catch it.
## AzarashiTimeoutError
AzarashiTimeoutError is raised when a read of a stream opened with a `timeout`, as with pySerial, ends without data, or with only a part of a line. The unfinished data is kept, so call `decode_stream()` again to go on from there.

**To read a socket, do not combine `socket.makefile()` with `settimeout()`.** After one timeout, that file object can never be read again. azarashi reports this as [AzarashiReopenStream](#azarashireopenstream).

To read a socket with a timeout, use `socket://` of pySerial. A `socket://` port returns the data it could read before the timeout, so azarashi can go on from there.
```python
port = serial.serial_for_url('socket://192.168.1.10:2000', timeout=1)
azarashi.decode_stream(port, 'ublox', print)
```

**It does not inherit `TimeoutError`, `OSError` or `EOFError`.** Code that reconnects in `except OSError` does not open the stream again for a timeout.

`except AzarashiDecodeError` does not catch it either. [Timeout](#timeout) has an example.
## AzarashiReopenStream
AzarashiReopenStream says that reading the stream itself failed. It is raised when a USB serial device is pulled out, or a TCP connection is cut.

A stream that raised it can no longer be used. Every further read returns the same error at once, so a loop that goes on reading runs without a pause and uses up the CPU. Close the stream and open it again.

It inherits neither `AzarashiReadOn` nor `EOFError`.

To go on reading a pySerial device after it is plugged in again, **open the same object again** with `close()` and `open()`. What `unique` remembers belongs to the stream object, so the same object still remembers it, and `decode_stream()` does not pass on again the warnings it remembers. If you make another object with `serial.Serial()`, `decode_stream()` begins with nothing remembered, and passes on the same warnings once more. [Reconnect](#reconnect) has an example.

If a stream class of your own uses `__slots__` and its base class does not support weak references, include `__weakref__` in `__slots__`. Otherwise what is remembered of duplicates can be lost when the stream is closed.

`serial.SerialException` of pySerial is a kind of `OSError`. AzarashiReopenStream inherits `OSError` too, so code that catches `OSError` works as it is. Code that catches `serial.SerialException` by name has to be changed to this class.

Two classes that inherit AzarashiReopenStream tell what happened. Opening the stream again cures both, so a loop need not tell them apart. Use them to tell the two apart in logs and monitoring.
### AzarashiDisconnectedError
AzarashiDisconnectedError is raised when the device or the other end disappears during a read: a USB serial device is pulled out, a TCP connection is reset, or the stream reports any other failure as an `OSError`.
### AzarashiStreamClosedError
AzarashiStreamClosedError is raised when the stream is closed during a read.

If your reconnecting code closed the stream, opening it again is all there is to do. But the exception is also raised when **your program goes on reading a stream that it has closed itself**. A loop that always opens the stream again hides that bug.
## AzarashiStopReading
AzarashiStopReading says that the data has run out. There is nothing to read, and nowhere to open again. It inherits `EOFError`, so code that stops at `EOFError` works as it is.

The following class, which inherits it, tells what happened.
### AzarashiNoMoreData
AzarashiNoMoreData is raised at the end of a file, or when the other end closes a TCP connection.

When a device is pulled out, it is not AzarashiNoMoreData that is raised but [AzarashiDisconnectedError](#azarashidisconnectederror).

**azarashi cannot tell whether it matters that the data has run out.** When a recording was read to its end, that is a normal end, and the `azarashi` command returns the exit status 0. When the other end closed a TCP connection you were receiving from, that feed does not come back.
## AzarashiFixTheCall
AzarashiFixTheCall says that a call is wrong. Neither reading again nor opening the stream again cures it. Correct the code that makes the call.

azarashi checks a call before it reads anything, so messages waiting in the stream are not lost, and a corrected call reads them. The one exception is whether the stream gives strings or bytes, which is checked with the first read.

A fault in the content of a message is not an AzarashiFixTheCall. An empty or broken message is an [AzarashiInvalidMessageError](#azarashiinvalidmessageerror), and reading the next message is the way on.

AzarashiFixTheCall does not inherit `AzarashiReadOn`, `AzarashiReopenStream` or `AzarashiStopReading`. So it goes through a reading loop that catches those three, and stops the program with the reason.

The following classes, which inherit it, tell what happened.
### AzarashiUnsupportedFormatError
AzarashiUnsupportedFormatError is raised when `msg_format` is a format that azarashi does not read there. `decode()` reads nmea, spresense, hex, ublox and net. `decode_stream()` and `reset_reading_state()` read these but for net, and l1s.

It is also raised when `timestamp` is given to `decode_stream()` with l1s.

It inherits `ValueError`.
### AzarashiArgumentTypeError
AzarashiArgumentTypeError is raised when an argument is not of the kind that the call needs.

- `msg` of `decode()` is neither a string nor bytes
- `timestamp` is not a `datetime`
- `stream` has no method that reads the format. nmea, spresense and hex use `readline()`, and ublox and l1s use `read1()` or `read()`
- `stream` gives something that cannot be read in the format. ublox and l1s cannot read strings, so open files in binary mode
- `callback` cannot be called, `callback_args` is not a sequence, or `callback_kwargs` is not a mapping of names to values
- `unique` is neither a truth value nor a number
- both `msg_format` and its earlier name `msg_type` were given

It inherits `TypeError`.

## Earlier Names
These earlier names can be used too. Each is the same as the present name on its right.

| Earlier name | Present name |
| --- | --- |
| `QzssDcrDecoderException` | `AzarashiInvalidMessageError` |
| `QzssDcrDecoderNotImplementedError` | `AzarashiNotImplementedError` |

The names of the report classes have become shorter too. The present names are written with the module they are in.

| Earlier name | Present name |
| --- | --- |
| `QzssDcReportJmaTsunami` | `reports.dcr.Tsunami` |
| `QzssDcxJAlert` | `reports.dcx.JAlert` |
| `QzssDcReportBase` | `reports.base.Base` |

The earlier class names can be used as before, both as `azarashi.qzss_dc_report.QzssDcxJAlert` and as `azarashi.QzssDcxJAlert`.
`azarashi.qzss_dc_report` also has the present modules `base`, `dcr` and `dcx`.

`reports.dcr` is MT43, `reports.dcx` is MT44, and `reports.base` is what both share. [Reports](reports.md) lists every class.

The argument `msg_format` can also be given by its earlier name, `msg_type`, in `decode()`, `decode_stream()`, `reset_reading_state()` and `Transmitter.start()`. If both are given, these functions raise [AzarashiArgumentTypeError](#azarashiargumenttypeerror). Type checkers such as mypy and Pyright report `msg_type` as an error. `--msg-format` of the transmitter script can also be given as `--msg-type`.

The class names in logs and error output are the present ones. If you search output for the earlier names, change the search.

Only a wrong call can no longer be caught by an earlier name. It used to be reported as `QzssDcrDecoderException`, and is now [AzarashiFixTheCall](#azarashifixthecall).
## Type Hints
azarashi comes with type hints. mypy and pyright can check the arguments and return values of the functions and the types of the fields of reports.

The type of the reports that `decode()` and `decode_stream()` return is `azarashi.Report`, which is one of these three. [Reports](reports.md) lists the classes and fields.

- DCR reports: `dcr.Base` and its subclasses
- DCX reports: `dcx.Base` and its subclasses
- EWSS reports: `ewss.EmergencyWarning`

Before you use the fields of a kind of disaster, check the class of the report with `isinstance()`.
```python
import azarashi
from azarashi import reports

def handler(report: azarashi.Report) -> None:
    if isinstance(report, reports.dcr.Tsunami):
        for arrival in report.expected_tsunami_arrival_times:  # datetime | None
            print(arrival)
    elif isinstance(report, (reports.dcx.AlertBase, reports.ewss.EmergencyWarning)):
        print(report.a6a7_hazard_onset_datetime)  # datetime | None
```
Some fields of a DCX report are not set, depending on the kind and the content of the message. `a12_ellipse_centre_latitude`, for example, is `None` for a message without an ellipse, so its type is `float | None`. Every `dcx.AlertBase` report has the fields from A1 to A10 and `dcx_version`. Of these, only `a6a7_hazard_onset_datetime` can be `None`.

`dcx.NullMsg`, which has no warning, has none of these fields. So before you read the fields of a warning, check with `isinstance()` that the report is a `dcx.AlertBase`. A check for `dcx.Base` lets `dcx.NullMsg` through as well.

An EWSS report is not a `dcx.AlertBase`. To read the warnings of EWSS too, check for `ewss.EmergencyWarning` as well, as in the example above.
## Examples
### Minimal Loop
This is the shortest way to go on reading a stream. The three classes it catches say what to do.
```python
import azarashi
import sys
import serial

with serial.Serial('/dev/ttyS0', 9600) as ser:
    while True:
        try:
            azarashi.decode_stream(ser, 'ublox', print)
        except azarashi.AzarashiReadOn as e:
            print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
        except azarashi.AzarashiReopenStream as e:
            print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
            break
        except azarashi.AzarashiStopReading:
            break
```
Messages that cannot be read, or that azarashi does not decode, are passed over in the `except azarashi.AzarashiReadOn` clause. If you do not care what was passed over, the clause can be just `pass`.

None of the three classes inherits another, so **the clauses work the same in any order**. To go on reading after a device is plugged in again, open the port again instead of the `break`. [Reconnect](#reconnect) has an example.

The loop works as it is with a stream opened with a `timeout` too, because AzarashiTimeoutError also inherits `AzarashiReadOn`. Only when you want to do other work between timeouts, give it a clause of its own, as in [Timeout](#timeout).
### I/O Stream
This is a simple program with exception handling. It reads a recorded file.
```python
import azarashi
import sys

def example():
    with open('qzss.ubx', mode='rb') as f:
        while True:
            try:
                azarashi.decode_stream(f, msg_format='ublox', callback=print)
            except azarashi.AzarashiDecodeError as e:
                print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
            except azarashi.AzarashiStopReading as e:
                print(f'{e}', file=sys.stderr)
                return 0
            except Exception as e:
                print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
                return 1

exit(example())
```
### pySerial
This example opens a serial port with [pySerial](https://pyserial.readthedocs.io/en/latest/) and gives it to `decode_stream()`.
```python
import azarashi
import sys
import serial
import pprint

def handler(report):
    pprint.pprint(report.get_params())

def example():
    with serial.Serial('/dev/ttyS0', 9600) as ser:
        while True:
            try:
                azarashi.decode_stream(ser, 'ublox', handler, unique=True)
            except azarashi.AzarashiDecodeError as e:
                print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
            except azarashi.AzarashiStopReading as e:
                print(f'{e}', file=sys.stderr)
                return 0
            except Exception as e:
                print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
                return 1

exit(example())
```
### Reconnect
This example goes on reading when a USB serial device is pulled out and plugged in again. When it catches `AzarashiReopenStream`, it closes the port and opens it again.

It opens **the same object** again, for the reason given in [AzarashiReopenStream](#azarashireopenstream).

azarashi throws away unfinished data at the moment the stream breaks. No bytes of the device that disappeared get into the first message after it is plugged in again.
```python
import azarashi
import sys
import time
import serial

def example():
    ser = serial.Serial('/dev/ttyS0', 9600)
    while True:
        try:
            azarashi.decode_stream(ser, 'ublox', print, unique=True)
        except azarashi.AzarashiReopenStream as e:
            print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
            ser.close()
            time.sleep(1)  # wait for the device to come back
            try:
                ser.open()  # the same object, so it still remembers the duplicates
            except OSError as not_back_yet:
                print(f'# [{type(not_back_yet).__name__}] {not_back_yet}', file=sys.stderr)
        except azarashi.AzarashiReadOn as e:
            print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
        except azarashi.AzarashiStopReading as e:
            print(f'{e}', file=sys.stderr)
            return 0

exit(example())
```
### Timeout
With a serial port opened with a `timeout`, you can catch `AzarashiTimeoutError` when a read times out, and do other work. This example looks for a signal to end at each timeout.

`timeout` of pySerial applies to each read of the stream, and does not limit how long `decode_stream()` runs. While data keeps coming, `decode_stream()` also reads on through duplicates and messages it does not pass on. Then no read times out, and the program may not get to look for the signal.

`AzarashiTimeoutError` inherits [AzarashiReadOn](#azarashireadon). If you do no other work between timeouts, you can drop the `except azarashi.AzarashiTimeoutError` clause and leave it to the `AzarashiReadOn` clause. If you write both, write `AzarashiTimeoutError` first.

```python
import azarashi
import signal
import sys
import serial

stopping = False

def stop(signum, frame):
    global stopping
    stopping = True

signal.signal(signal.SIGTERM, stop)

def example():
    with serial.Serial('/dev/ttyS0', 9600, timeout=1) as ser:
        while True:
            try:
                azarashi.decode_stream(ser, 'ublox', print, unique=True)
            except azarashi.AzarashiTimeoutError:
                if stopping:
                    return 0
                continue  # a read timed out; wait for the rest
            except azarashi.AzarashiDecodeError as e:
                print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
            except azarashi.AzarashiStopReading as e:
                print(f'{e}', file=sys.stderr)
                return 0
            except Exception as e:
                print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
                return 1

exit(example())
```
### Several Receivers
This example reads two receivers at once. A message that one of them could not receive is shown if the other received it.

- Make a thread for each receiver, and call `decode_stream()` in it with the stream of that receiver.
- Give every stream the same function as the callback. `decode_stream()` passes on only the messages received on its own stream. If you give each receiver another function, a message that a receiver could not receive does not reach the function of that receiver.
- The callback is called from the threads at the same time. This example uses a lock to handle one report after another.
- When both receive the same message, the callback is called twice, because `unique` drops duplicates only within a stream. This example drops the duplicates between receivers with `shown`. Reports with the same content are equal by `==`, whichever receiver they came from.

For the Nankai Trough earthquake information, which comes in several pages, the receivers [make up for each other's missing pages](dcr.md#dcrnankaitroughearthquake). For EWSS messages they do not: one receiver has to receive the eight pages one after another.
```python
import azarashi
import sys
import threading
import serial

lock = threading.Lock()
shown = {}  # report -> the time it came last

def handler(report):
    with lock:
        for old in [r for r, at in shown.items() if (report.timestamp - at).total_seconds() > 3600]:
            del shown[old]  # one that has not come for an hour is shown again when it comes
        if report not in shown:
            print(report, flush=True)
        shown[report] = report.timestamp

def receive(path):
    with serial.Serial(path, 9600) as ser:
        while True:
            try:
                azarashi.decode_stream(ser, 'ublox', handler, ignore_dcx=False)
            except azarashi.AzarashiReadOn as e:
                print(f'# {path} [{type(e).__name__}] {e}', file=sys.stderr)
            except (azarashi.AzarashiReopenStream, azarashi.AzarashiStopReading) as e:
                print(f'# {path} [{type(e).__name__}] {e}', file=sys.stderr)
                return  # the Reconnect example shows how to open it again

for path in ('/dev/ttyUSB0', '/dev/ttyUSB1'):
    threading.Thread(target=receive, args=(path,)).start()
```
### Field Receiver
This is a receiving program that is left running in the field. It shows the three things to do that the exception classes tell, how to recover when the device is pulled out and plugged in, how to report the end, and **how to keep your own failures out of the reading loop**.

```python
import logging
import signal
import sys
import time

import azarashi
import serial

#: a path that stays the same when the device is plugged in again, while /dev/ttyUSB0 can become ttyUSB1
PORT = '/dev/serial/by-id/usb-u-blox_AG_u-blox_GNSS_receiver-if00'
#: seconds to wait before opening the port again
BACKOFF = (1, 2, 5, 10, 30)

logger = logging.getLogger('receiver')

def stop(signum, frame):
    """Leave even in the middle of a read or a wait; the finally in main() closes the port."""
    sys.exit(0)

def deliver(report):
    """Hand the warning over. A failure here is this program's own, so it is dealt with here."""
    try:
        print(report, flush=True)
    except Exception:
        # log the failed delivery, and go on receiving
        logger.exception('could not hand on the %s alert', report.message_type)

def read(port):
    """Read until there is nothing to read; return the exit status, or None to have the port opened again."""
    while True:
        try:
            azarashi.decode_stream(port, 'ublox', deliver, unique=3600 * 24, ignore_dcx=False)
        except azarashi.AzarashiReadOn as e:
            logger.warning('[%s] %s', type(e).__name__, e)  # only one message is lost; the stream is sound
        except azarashi.AzarashiStopReading as e:
            logger.info('%s', e)
            return 0  # the data has run out; there is nothing to open again
        except azarashi.AzarashiStreamClosedError as e:
            logger.error('[%s] %s: this program closed the port', type(e).__name__, e)
            return 1  # a bug of our own, which a loop that opens the port again would hide
        except azarashi.AzarashiReopenStream as e:
            logger.warning('[%s] %s', type(e).__name__, e)
            return None  # the device is gone; the caller opens it again

def main():
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

    # made without a port, to open, close and open again one object
    port = serial.Serial(baudrate=9600)
    port.port = PORT

    attempt = 0
    while True:
        try:
            port.open()
        except OSError as e:
            seconds = BACKOFF[min(attempt, len(BACKOFF) - 1)]
            logger.warning('[%s] %s: opening again in %d seconds', type(e).__name__, e, seconds)
            attempt += 1
            time.sleep(seconds)
            continue
        logger.info('reading %s', port.port)
        attempt = 0
        try:
            code = read(port)
        finally:
            port.close()
        if code is not None:
            return code

if __name__ == '__main__':
    sys.exit(main())
```

This is what the code takes care of, from the top.

**The order of the clauses has a rule.** Of a parent and a child class, write the child first. `AzarashiStreamClosedError` inherits `AzarashiReopenStream`, so unless it comes first, the clause of `AzarashiReopenStream` catches it. The three classes that do not inherit each other can be in any order, as [Minimal Loop](#minimal-loop) says.

**This example goes on receiving when a delivery fails.** An exception in the callback comes through `decode_stream()` as it is. Even an `OSError` that the callback raises does not become an `AzarashiReopenStream`, and this reading loop does not catch it. `deliver()` logs the failure and returns normally, so `unique` remembers a warning whose delivery failed as passed on.

**It opens the same object again.** The example makes the object without a port, and then opens it, closes it and opens it again.

**A signal to stop takes effect at once.** `stop()` raises `SystemExit`, so the program ends even in the middle of a read or of the wait before the port is opened again. `finally` in `main()` closes the port. `deliver()` catches `Exception`, which `SystemExit` goes through.

**The exit status is for process managers such as systemd.** The program returns 0 when the data has run out or when it gets a signal to stop, and 1 when it has closed the port itself. With `Restart=on-failure` in systemd, only the latter leads to a restart and a notice. The program recovers within the process when the device is pulled out and plugged in, and does not end.

**The log has the class names.** The classes that are raised tell what happened, so the log records **what happened**, as `[AzarashiDisconnectedError]`. Monitoring can count disconnections apart from ports closed by the program itself.
