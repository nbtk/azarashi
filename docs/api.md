[azarashi](../README.md) / API

English | [日本語](api.ja.md)

# API

This document describes the functions and exceptions for using azarashi from a program. Use [`decode()`](#decode) to decode one message, and [`iter_stream()`](#iter_stream) to keep decoding the data of a receiver or a file.

## decode()

```python
azarashi.decode(msg, msg_format='nmea', timestamp=None)
```
- `msg`: the message to decode.
- `msg_format`: the format of the message, one of those in the table below. The default is `nmea`.
- `timestamp`: the time the message was received. The default is the time in the packet with `net`, and the current time with the other formats. The years and days that the dates in messages lack are completed from it. To decode a message received earlier, give the time it was received. A `datetime` without a time zone is taken as local time.

| `msg_format` | `msg` | Type |
|---|---|---|
| `nmea` | an NMEA QZQSM sentence, or a GARLM sentence of EWSS | `str` or `bytes` |
| `hex` | the message alone in hexadecimal: 63 digits for DCR and DCX, 40 for EWSS | `str` or `bytes` |
| `ublox` | a UBX-RXM-SFRBX frame. For EWSS, the frames of the eight pages, joined. | `bytes` |
| `net` | a UDP packet that the [transmitter](network.md#transmitter) sends | `bytes` |

A message that is not DCR, DCX or EWSS raises [AzarashiInvalidMessageError](#azarashiinvalidmessageerror).

### Example

`decode()` returns a report. [Reports](reports.md) shows how to use it.
```python
>>> import azarashi
>>> report = azarashi.decode('$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05')
>>> report.disaster_category, report.magnitude
('緊急地震速報', '7.2')
```

## decode_stream()

```python
azarashi.decode_stream(stream, msg_format='nmea', callback=None, callback_args=(), callback_kwargs=None, unique=False, ignore_dcr=None, ignore_dcx=None, timestamp=None, *, message_types=None)
```
- `stream`: the stream to decode. Open a serial device with pySerial, and a file with `open(path, 'rb')`. Give the pySerial port itself, not one wrapped in `io.BufferedReader` or `io.TextIOWrapper`. Through a wrapper, a timeout looks like the end of the data.
- `msg_format`: the format of the stream, one of those in the table below. The default is `nmea`.
- `callback`: a function that takes a report. With it, `decode_stream()` calls `callback(report, *callback_args, **callback_kwargs)` for each report, until an exception is raised. Without it, `decode_stream()` returns the first report and ends.
- `callback_args`, `callback_kwargs`: the arguments to give to `callback`.
- `unique`: give `True` or a number of seconds to ignore [duplicate messages](#duplicates). The default is `False`.
- `message_types`: the kinds of messages to receive. Give `'DCR'`, `'DCX'` or `'EWSS'`, or a tuple or a list of them, such as `('DCR', 'DCX')`. By default every kind is received. The kinds that you leave out are lost, so do not call `decode_stream()` for each kind: ask for all the kinds you need in one call, and tell them apart by `message_type`. The format `l1s` has no [EWSS](ewss.md).
- `timestamp`: the [reception time](#reception-time). By default it is the date and time that the receiver outputs.
- `ignore_dcr`, `ignore_dcx`: deprecated, and will be removed in v2.0.0. Use `message_types`.

| `msg_format` | Content of the stream | What is passed over |
|---|---|---|
| `nmea` | NMEA sentences, one on a line | sentences other than QZQSM and the GARLM of EWSS |
| `hex` | messages in hexadecimal, one on a line | nothing |
| `ublox` | the output of a u-blox receiver | data other than DCR, DCX and EWSS |
| `l1s` | an L1S archive (a file with the extension `.l1s`) | records other than DCR and DCX |

With `nmea` and `hex`, an L1S message that is not DCR or DCX raises [AzarashiInvalidMessageError](#azarashiinvalidmessageerror).

The fields of a report depend on its kind, and every kind is passed on by default. A later version can add a kind. To receive only the kinds that your program knows, give them in `message_types`. Check the class with `isinstance()` before you use the fields. DCX also has null messages (`dcx.NullMsg`), which carry no alert. [Type Hints](#type-hints) has an example.

`net` cannot be used with a stream. Call `decode(data, 'net')` for each UDP packet received.

A wrong argument raises an exception that inherits from [AzarashiFixTheCall](#azarashifixthecall).

### Duplicates

Satellites send the same message many times. With `unique`, reports that are equal by `==` are taken for duplicates and ignored.

- `True`: the same message is received only the first time. It is received again when it comes after a gap of more than 24 hours.
- a number of seconds: the same, with that gap. With `unique=60`, for example, a message that comes every 30 seconds is received only the first time, and once more when it comes again after a gap of more than 60 seconds.

Duplicates are judged by these rules.

- Received messages are remembered for each stream object. When the same message comes on two streams, it is received once on each.
- Only the latest 4096 messages are remembered.
- An update of a DCX or EWSS warning can say the same as an earlier one, for example when the severity is raised, lowered and raised again. With `True`, the later one is ignored when it comes within 24 hours of the earlier one. To receive it, give a number of seconds that is longer than the interval at which the message is repeated.
- A report for which `callback` raised an exception is not remembered. The next time the same message comes, `callback` is called again.
- The time is measured by the `timestamp` of the reports. If you give `timestamp` to `decode_stream()`, that time stands still, so the same message is not received again however long the gap is.
- When a page on another stream completes the [Nankai Trough earthquake information](dcr.md#dcrnankaitroughearthquake), a page that has come before is received once more.

### Reception Time

The reception time is in `timestamp` of a report. The years and days that the dates in messages lack are completed from it too. It is the first of these that there is.

1. The time given as `timestamp`.
2. The date and time in the stream. They come from the RMC sentence with `nmea`, from the RMC sentence or the UBX-NAV-PVT frame with `ublox`, and from the GPS time of each record with `l1s`.
3. The current time. It is also used until the first date and time have come.

Give `timestamp` when you replay a [recording](cli.md#record-and-replay) that has no date and time in it. Every report then has the same time, so do not give it for live reception. It cannot be given with `l1s`. EWSS cannot be received with `ublox` from a recording without the date and time, even with `timestamp`.

### Example

This example opens a serial device with pySerial and gives each decoded report to `print()`.
```python
>>> import azarashi
>>> import serial
>>> ser = serial.Serial('/dev/ttyS0', 9600)
>>> azarashi.decode_stream(ser, msg_format='ublox', callback=print)
```

This example calls `decode_stream()` again and again, and handles the exceptions itself.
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
A message that could not be decoded is caught in the `except azarashi.AzarashiReadOn` clause, and the next message follows. If you do not need the output, the clause can be just `pass`. The three clauses work the same in any order.

## iter_stream()

```python
azarashi.iter_stream(stream, msg_format='nmea', *, unique=False, timestamp=None, message_types=None, on_error=None)
```
`iter_stream()` gives the reports of a stream one after another in a `for` loop. The loop ends at the end of the data. [Minimal Loop](#minimal-loop) has an example.

- `on_error`: a function that takes an exception. It is called with the exception of each message that could not be decoded, and the next message follows. By default the exception is written to the logger `azarashi` of `logging` as a warning. A program that does not set up `logging` shows it on the standard error.
- The other arguments are those of [`decode_stream()`](#decode_stream).

| What happened | What the loop does |
|---|---|
| A message could not be decoded ([AzarashiReadOn](#azarashireadon)) | calls `on_error` and goes on |
| A read timed out ([AzarashiTimeoutError](#azarashitimeouterror)) | goes on waiting |
| The data ended ([AzarashiStopReading](#azarashistopreading)) | ends |
| The stream can no longer be used ([AzarashiReopenStream](#azarashireopenstream)) | raises the exception |
| The call is wrong ([AzarashiFixTheCall](#azarashifixthecall)) | raises the exception |

- To open the stream again, catch `AzarashiReopenStream` around the loop, as in [Reconnect](#reconnect). Do not catch `OSError` there. The program's own failures inside the loop, such as a full disk, are an `OSError` too.
- To stop at the first message that cannot be decoded, give an `on_error` that raises the exception.
- With a stream made by `socket.makefile()`, the loop also ends when the other end closes the connection. To keep receiving, connect again after the loop.
- With `unique`, a report counts as received when the loop gets it. If handling it fails, the same message is not given again when it is sent again. To have it given again, use the `callback` of `decode_stream()`.
- To do something else while no message comes, use `decode_stream()` as in [Timeout](#timeout).

## reset_reading_state()

```python
azarashi.reset_reading_state(stream, msg_format='nmea')
```

`reset_reading_state()` throws away data that has been received only in part, and messages that have been read from the stream and not yet returned. It keeps what `unique` remembers of duplicates.

Use it when you stop receiving in the middle and open the same stream object again. Without it, data from before and after can be joined into a broken message.

Call it in this order.

1. Wait until every `decode_stream()` that uses the stream, and every `callback`, has ended.
2. Call `reset_reading_state()` with the stream and the format.
3. Open the stream again with `close()` and `open()`, and go on receiving.

Note these points.

- After [AzarashiReopenStream](#azarashireopenstream) you need not call it. The data has been thrown away already.
- After AzarashiTimeoutError, do not call it. The next `decode_stream()` receives the rest.
- With `l1s`, begin again at the beginning of the archive, because the PRN of the satellite is there.
- With `ublox` and `l1s`, when the stream has a `.buffer`, as `sys.stdin` does, the data of other streams that use the same `.buffer` is thrown away too.
- While `decode_stream()` uses the same stream in another thread, `reset_reading_state()` waits until the message being received has been read and decoded. It does not wait for `decode_stream()` to end, so do step 1 first. The wait can be longer than the `timeout` of the stream.

When the format or the stream is wrong, it throws nothing away and raises the same exceptions as `decode_stream()`.

## JSON Output

`to_json_dict()` turns a report into a dictionary for JSON, and `to_ndjson()` into a string of one line of JSON. [JSON Output](json.md) describes the format, `json_schema()` and `json_code_tables()`.

## AzarashiException

Every exception that azarashi raises inherits from this class. Catch it, for example, to log all failures in one place.

The exceptions fall into four groups by what to do next. In a loop that calls `decode_stream()`, catch the first three. The fourth means that the program has a mistake. Do not go on after it, but correct the program.

| Class to catch | What to do |
| --- | --- |
| [AzarashiReadOn](#azarashireadon) | go on to the next message |
| [AzarashiReopenStream](#azarashireopenstream) | open the stream again |
| [AzarashiStopReading](#azarashistopreading) | end the loop |
| [AzarashiFixTheCall](#azarashifixthecall) | correct the program |

What is actually raised are the classes that inherit from these four, which tell what happened.

```
AzarashiException
├── AzarashiReadOn                  go on to the next message
│   ├── AzarashiDecodeError
│   │   ├── AzarashiInvalidMessageError
│   │   └── AzarashiNotImplementedError
│   └── AzarashiTimeoutError
├── AzarashiReopenStream            open the stream again
│   ├── AzarashiDisconnectedError
│   └── AzarashiStreamClosedError
├── AzarashiStopReading             end the loop
│   └── AzarashiNoMoreData
└── AzarashiFixTheCall              correct the program
    ├── AzarashiUnsupportedFormatError
    └── AzarashiArgumentTypeError
```

More classes that tell what happened may be added. If you catch the four, you need not change your program then.

`.message` of an exception is the reason for the failure. `str()` adds the message that was received.

## AzarashiReadOn

AzarashiReadOn says that there is no report this time. The stream can still be used, so call `decode_stream()` again. A message that could not be decoded is lost, and the next one follows. After a timeout, the rest of the message is received.

[`decode_stream()`](#decode_stream) has an example.

## AzarashiDecodeError

AzarashiDecodeError says that a message could not be decoded. It is the parent of the next two classes, and also inherits from `ValueError`.

## AzarashiInvalidMessageError

AzarashiInvalidMessageError is raised for a message that is not valid.

- The checksum, the CRC, the LRC or the length is wrong
- The message is empty
- The message is not DCR, DCX or EWSS
- The version or the kind of disaster of DCR is one that azarashi does not support
- The report time of DCR is not a valid time
- The eight frames of an EWSS message are not pages in a row, or the receiver gave no time for them
- A part of an L1S archive is damaged, or the time of a record does not follow that of the records before it

A value that is not in a code table does not raise it by itself. Such a value is in the report under a name such as `火山(コード番号：999)`, volcano (code number: 999).

## AzarashiNotImplementedError

AzarashiNotImplementedError is for messages that have no decoder yet. The present version does not raise it. A message that azarashi does not support raises [AzarashiInvalidMessageError](#azarashiinvalidmessageerror). It does not inherit from `NotImplementedError` of Python.

## AzarashiTimeoutError

AzarashiTimeoutError is raised when the time runs out before a message has come, on a stream opened with a `timeout`. The data that has come so far is kept. Call `decode_stream()` again to receive the rest. [Timeout](#timeout) has an example.

**To receive over a TCP socket, do not combine `socket.makefile()` with `settimeout()`.** After one timeout, that file object can no longer be used, and [AzarashiReopenStream](#azarashireopenstream) is raised. Use `socket://` of pySerial instead.
```python
port = serial.serial_for_url('socket://192.168.1.10:2000', timeout=1)
for report in azarashi.iter_stream(port, 'ublox'):
    print(report)
```

It does not inherit from `TimeoutError` or `OSError` of Python. A program that reconnects in `except OSError` does not reconnect for a timeout.

## AzarashiReopenStream

AzarashiReopenStream says that the stream can no longer be used. It is raised when a USB serial device is pulled out, or a TCP connection is cut. It also inherits from `OSError`.

Close the stream and open it again. If you go on calling `decode_stream()` without that, the same error comes back at once, and the loop uses up the CPU.

For a pySerial device, **open the same object again** with `close()` and `open()`. What `unique` [remembers of duplicates](#duplicates) is then kept, so you do not receive the same warnings again. A new object made with `serial.Serial()` remembers nothing. [Reconnect](#reconnect) has an example.

azarashi raises AzarashiReopenStream in place of `serial.SerialException` of pySerial. `except serial.SerialException` does not catch it.

If a stream class of your own uses `__slots__`, include `__weakref__` in it. Otherwise what is remembered of duplicates can be lost when the stream is closed.

The next two classes tell what happened. After either, opening the stream again lets you go on receiving.

### AzarashiDisconnectedError

AzarashiDisconnectedError is raised when the device or the other end of a connection is gone: for example, when a USB serial device is pulled out or a TCP connection is reset.

It is not raised when the other machine loses power or the network is cut, because no notice of that arrives. `decode_stream()` then keeps waiting. Open `socket://` with a `timeout`, and open the stream again when AzarashiTimeoutError has been raised for a while, such as a minute, without a message in between.

### AzarashiStreamClosedError

AzarashiStreamClosedError is raised when the stream was closed. Check that no part of your program closes the stream while it is in use.

## AzarashiStopReading

AzarashiStopReading says that the data has ended. It also inherits from `EOFError`.

### AzarashiNoMoreData

AzarashiNoMoreData is raised at the end of a file. With a stream made by `socket.makefile()`, it is also raised when the other end closes the TCP connection. When a connection opened with `socket://` or `rfc2217://` of pySerial is closed, or a device is pulled out, it is not AzarashiNoMoreData but [AzarashiDisconnectedError](#azarashidisconnectederror).

## AzarashiFixTheCall

AzarashiFixTheCall says that a function was called in a wrong way. Neither calling it again nor opening the stream again helps. Correct the program.

### AzarashiUnsupportedFormatError

AzarashiUnsupportedFormatError is raised when `msg_format` is a format that the function does not support. It is also raised when `message_types` has a name other than the three or is empty, when EWSS is asked for in a format that does not carry it, and when `timestamp` is given with `l1s`. It also inherits from `ValueError`.

### AzarashiArgumentTypeError

AzarashiArgumentTypeError is raised when an argument has the wrong type. It also inherits from `TypeError`.

- `msg` of `decode()` is neither a string nor bytes
- `timestamp` is not a `datetime`
- `stream` lacks a method that is needed: `readline()` for `nmea` and `hex`, and `read1()` or `read()` for `ublox` and `l1s`
- `stream` gives strings and not bytes with `ublox` or `l1s`. Open files in binary mode.
- `callback` is not a function, `callback_args` is not a sequence such as a tuple or a list, or `callback_kwargs` is not a dictionary
- `unique` is neither a truth value nor a number
- `message_types` is neither a string nor a collection of strings, such as a tuple or a list
- both `msg_format` and its earlier name `msg_type` are given, or `message_types` together with `ignore_dcr` or `ignore_dcx`

## Earlier Names

The names of earlier versions are deprecated, and will be removed in v2.0.0. Until then they work with a `DeprecationWarning`. For type checkers such as mypy and Pyright, they are errors.

These are the functions and the exceptions.

| Earlier name | Present name |
| --- | --- |
| `azarashi.to_json_dict(report)` | `report.to_json_dict()` |
| `azarashi.to_ndjson(report)` | `report.to_ndjson()` |
| `azarashi.code_tables()` | `azarashi.json_code_tables()` |
| `QzssDcrDecoderException` | `AzarashiInvalidMessageError` |
| `QzssDcrDecoderNotImplementedError` | `AzarashiNotImplementedError` |

The names of the report classes have changed like this, for example.

| Earlier name | Present name |
| --- | --- |
| `QzssDcReportJmaTsunami` | `reports.dcr.Tsunami` |
| `QzssDcxJAlert` | `reports.dcx.JAlert` |
| `QzssDcReportBase` | `reports.base.Base` |

The earlier class names can be used both as `azarashi.QzssDcxJAlert` and as `azarashi.qzss_dc_report.QzssDcxJAlert`.

The earlier name of the argument `msg_format` is `msg_type`, and that of `--msg-format` of the transmitter is `--msg-type`.

A program written for an earlier version has to take five things into account.

- `decode_stream()` passes on EWSS too, and DCX without `ignore_dcx=False`. For a program that handles DCR only, give `message_types='DCR'`.
- The JSON has the form of `schema_version` 3, which [JSON Output](json.md) describes.
- The format `spresense` is gone. Give `nmea`.
- The class names in logs and error output are the present ones.
- `QzssDcrDecoderException` does not catch a function called in a wrong way. That is now [AzarashiFixTheCall](#azarashifixthecall).

## Type Hints

azarashi has type hints, so mypy and Pyright can check the types.

The type of a report is `azarashi.Report`, which is one of these three.

- DCR reports: `dcr.Base` and its subclasses
- DCX reports: `dcx.Base` and its subclasses
- EWSS reports: `ewss.EmergencyWarning`

Before you use the fields of a class, check the class with `isinstance()`.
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
Check for a warning of DCX with `dcx.AlertBase`, not with `dcx.Base`. `dcx.Base` includes `dcx.NullMsg`, which does not have the fields of a warning.

An EWSS report is not a `dcx.AlertBase`. To use the warnings of EWSS too, check for `ewss.EmergencyWarning` as well, as in the example above.

## Examples

### Minimal Loop

This is the shortest program that keeps receiving.
```python
import azarashi
import serial

with serial.Serial('/dev/ttyS0', 9600) as ser:
    for report in azarashi.iter_stream(ser, 'ublox'):
        print(report)
```

To keep receiving after a device is plugged in again, see the example in [Reconnect](#reconnect). To do something else at each timeout, see the one in [Timeout](#timeout).

### I/O Stream

This example replays a recorded file.
```python
import azarashi

with open('qzss.ubx', mode='rb') as f:
    for report in azarashi.iter_stream(f, 'ublox'):
        print(report)
```

### pySerial

This example opens a serial port with [pySerial](https://pyserial.readthedocs.io/en/latest/) and shows the fields of the reports it receives.
```python
import azarashi
import serial
import pprint

with serial.Serial('/dev/ttyS0', 9600) as ser:
    for report in azarashi.iter_stream(ser, 'ublox', unique=True):
        pprint.pprint(report.get_params())
```

### Reconnect

This example keeps receiving when a USB serial device is pulled out and plugged in again. When it catches `AzarashiReopenStream`, it closes the port and opens **the same object** again, for the reason given in [AzarashiReopenStream](#azarashireopenstream).
```python
import azarashi
import sys
import time
import serial

ser = serial.Serial('/dev/ttyS0', 9600)
while True:
    try:
        for report in azarashi.iter_stream(ser, 'ublox', unique=True):
            print(report)
        break  # the data has ended
    except azarashi.AzarashiReopenStream as e:
        print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
        ser.close()
        time.sleep(1)  # wait for the device to come back
        try:
            ser.open()  # the same object, so it still remembers the duplicates
        except Exception as not_back_yet:  # pySerial also raises termios.error, which is not an OSError
            print(f'# [{type(not_back_yet).__name__}] {not_back_yet}', file=sys.stderr)
```

### Timeout

On a serial port opened with a `timeout`, `AzarashiTimeoutError` is raised when no data comes, so you can do something else. This example checks for a signal to end.

There is no timeout while data keeps coming. With a receiver that never pauses, this example may not get to check for the signal. End the program as [Field Receiver](#field-receiver) does then.

`AzarashiTimeoutError` inherits from [AzarashiReadOn](#azarashireadon). When you catch both, write `AzarashiTimeoutError` first.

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

This example receives with two receivers at once. A message that one of them could not receive is shown if the other received it.

- Make a thread for each receiver, and call `decode_stream()` in it.
- Give the same function as `callback`, because each `callback` gets only the messages that came on its own stream.
- `callback` is called from the threads at the same time. This example uses a lock to handle one report after another.
- When both receive the same message, `callback` is called twice, because `unique` ignores duplicates only within a stream. This example leaves out the second one with `shown`.

The Nankai Trough earthquake information comes in several pages. The receivers [make up for each other's missing pages](dcr.md#dcrnankaitroughearthquake).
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
                azarashi.decode_stream(ser, 'ublox', handler)
            except azarashi.AzarashiReadOn as e:
                print(f'# {path} [{type(e).__name__}] {e}', file=sys.stderr)
            except (azarashi.AzarashiReopenStream, azarashi.AzarashiStopReading) as e:
                print(f'# {path} [{type(e).__name__}] {e}', file=sys.stderr)
                return  # the Reconnect example shows how to open it again

for path in ('/dev/ttyUSB0', '/dev/ttyUSB1'):
    threading.Thread(target=receive, args=(path,)).start()
```

### Field Receiver

This is a receiving program that is left running in the field.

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
    """Receive until the data ends; return the exit status, or None to have the port opened again."""
    while True:
        try:
            azarashi.decode_stream(port, 'ublox', deliver, unique=True)
        except azarashi.AzarashiReadOn as e:
            logger.warning('[%s] %s', type(e).__name__, e)  # only one message is lost, so go on
        except azarashi.AzarashiStopReading as e:
            logger.info('%s', e)
            return 0  # the data has ended
        except azarashi.AzarashiStreamClosedError as e:
            logger.error('[%s] %s: this program closed the port', type(e).__name__, e)
            return 1  # a bug of our own, so the port is not opened again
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
        except Exception as e:  # pySerial also raises termios.error, which is not an OSError
            port.close()  # socket:// can be left open when opening fails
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
        time.sleep(BACKOFF[0])  # a port can open and fail at once again and again

if __name__ == '__main__':
    sys.exit(main())
```

These are the main points of the example.

- **In `except`, write the child class first.** `AzarashiStreamClosedError` inherits from `AzarashiReopenStream`, so unless it comes first, the clause of `AzarashiReopenStream` catches it.
- **Go on receiving when a delivery fails.** An exception in `callback` reaches the place that called `decode_stream()`. This example catches it in `deliver()` and logs it. For `unique`, a warning whose delivery failed has been received.
- **Open the same object again.** `serial.Serial` made without a port is an object that is not open yet.
- **End at once when a signal to stop comes.** `stop()` raises `SystemExit`, so the program ends even in the middle of receiving or waiting.
- **Tell systemd by the exit status whether to restart.** It is 0 for a signal to stop and at the end of the data, and 1 for a fault in the program itself. With `Restart=on-failure`, only a fault leads to a restart.
- **Log the class names.** They tell what happened.
