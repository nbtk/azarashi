[![Downloads](https://static.pepy.tech/personalized-badge/azarashi?period=total&units=none&left_color=grey&right_color=blue&left_text=Downloads)](https://pepy.tech/project/azarashi)

<img src="https://raw.githubusercontent.com/nbtk/azarashi/refs/heads/main/logo.png" width="256">

English | [日本語](https://github.com/nbtk/azarashi/blob/main/README.ja.md)

# Azarashi
A decoder for emergency alerts from satellites: QZSS DC Report (DCR, DCX) and Galileo EWSS.
## Description
azarashi decodes the disaster and crisis alerts that Japan's QZSS (Michibiki) satellites broadcast. The alerts come straight from the satellites, so receiving them takes no internet connection. The QZSS signal can be received in Japan, Southeast Asia and Oceania. azarashi reads UBX frames from u-blox receivers, NMEA sentences from Sony Spresense, hexadecimal strings, and L1S archives. It gives each message as readable text, as a Python object, and as JSON.

QZSS calls the service the Satellite Report for Disaster and Crisis Management, or DC Report for short. It has two kinds of message, and azarashi supports both.

- **DCR**: weather and disaster information from the Japan Meteorological Agency (JMA), such as Earthquake Early Warnings, tsunami warnings and volcanic warnings.
- **DCX**: the extended messages. In Japan they carry J-Alert, such as missile warnings, and L-Alert, such as evacuation instructions. The format also has room for organizations outside Japan. DCX is built on the Common Alert Message Format (CAMF).

azarashi can also read the warnings of the Emergency Warning Satellite Service (EWSS), which Europe's Galileo satellites broadcast. The Galileo signal can be received all over the world. This support is experimental, and azarashi reads EWSS only when you ask for it. [EWSS](https://github.com/nbtk/azarashi/blob/main/docs/ewss.md) explains how to receive it and what to be careful about.

azarashi supports these editions of the specifications.

| | Specification |
|---|---|
| DCR | IS-QZSS-DCR-017 |
| DCX | IS-QZSS-DCX-004 |
| EWSS | Galileo OS SIS ICD Issue 2.3 |
| CAMF, the format of DCX and EWSS | EWSS CAMF Issue 1.2 |
## Installation
```shell
$ pip install azarashi
```
This also installs [pySerial](https://pyserial.readthedocs.io/en/latest/), which azarashi uses to read serial devices.

azarashi runs on Python 3.11 and later.
## Usage
The azarashi command turns a message into readable text. DCR messages are shown in Japanese unless you give `--english`.
```shell
$ echo '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05' | azarashi nmea --english
```
```
2026-09-17T14:22:41.075694Z --------------------------------
JMA-DC Report (Earthquake Early Warning) (Issue) (Training/Test)
*** TRAINING/TEST ***
Earthquake Early Warning (EEW)
Watch out for strong tremors.

Report time: 10:00 JST, 10 Mar.

Place name of epicenter: Hyuganada Sea
Occurrence time of earthquake: 10:00 JST, 10 Mar.
Depth: 10 km
Magnitude: 7.2
Seismic intensity lower limit: Seismic intensity of 6-lower
Seismic intensity upper limit: or greater
Shimane, Okayama, Hiroshima, Yamaguchi, Kagawa, Ehime, Kochi, Fukuoka, Saga, Nagasaki, Kumamoto, Oita, Miyazaki, Kagoshima, Chugoku, Shikoku, Kyushu
```
To read from a receiver, give the path of the device and its baud rate. A u-blox receiver must first be set to track the L1S signal of QZSS and to output `UBX-RXM-SFRBX` frames. [Preparation](https://github.com/nbtk/azarashi/blob/main/docs/preparation.md) shows example settings for an M10S and an F9P.
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600 --english
```
In a program, pass a message to `decode()`, which returns a report. `get_text('en')` gives the English text above. The fields differ by the kind of disaster; read them as attributes, or get them all with `get_params()`.
```python
>>> import azarashi
>>> report = azarashi.decode('$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05')
>>> report.disaster_category_en, report.magnitude, report.depth_of_hypocenter
('Earthquake Early Warning', '7.2', '10km')
>>> print(report.get_text('en').splitlines()[3])
Watch out for strong tremors.
```
To keep reading from a stream, use `decode_stream()`. Open a serial device with pySerial and pass it in. `callback` is called with each report. `decode_stream()` skips DCX messages unless you pass `ignore_dcx=False`.
```python
import azarashi
import serial

def show(report):
    print(report.get_text('en', 'ja'))  # in Japanese when the report has no English

with serial.Serial('/dev/ttyS0', 9600) as ser:
    while True:
        try:
            azarashi.decode_stream(ser, msg_format='ublox', callback=show, ignore_dcx=False)
        except azarashi.AzarashiReadOn as e:
            print(f'# [{type(e).__name__}] {e}')
        except azarashi.AzarashiReopenStream as e:
            print(f'# [{type(e).__name__}] {e}')
            break
        except azarashi.AzarashiStopReading:
            break
```
The three exception classes in this example say what to do next.

- `AzarashiReadOn`: this read gave no report. The message was damaged, for example, or is of a kind azarashi does not decode. The stream is fine, so call `decode_stream()` again to go on to the next message.
- `AzarashiReopenStream`: reading the stream itself failed, for example because a USB device was unplugged. That stream cannot be read any more, so close it and open it again.
- `AzarashiStopReading`: there is nothing left to read, for example at the end of a recorded file. No more data will come.

None of the three inherits from another, so you can catch them in any order. What is raised is a more specific class under one of them. Its name says what happened, so a log shows a name such as `AzarashiDisconnectedError`.

A mistake in the call, such as a format azarashi does not support, raises an exception under a fourth class, `AzarashiFixTheCall`. The loop above does not catch it, so the program stops and shows the reason. Fix the code.

A code value that is not in the specification does not raise an exception by itself. azarashi puts it in the report under a name that gives its number, such as `Undefined Volcano (Code: 999)`. The [API](https://github.com/nbtk/azarashi/blob/main/docs/api.md) document lists every exception.
### English Text
A DCR report is in Japanese unless you ask for English. azarashi gives the English with JMA's own wording wherever JMA publishes one, and translates the rest itself. The [English Translation Policy](https://github.com/nbtk/azarashi/blob/main/docs/english-translation-policy.md) lists every translation that is azarashi's. If the two languages differ, the Japanese is authoritative.

- The Nankai Trough earthquake information has no English. `get_text('en')` returns `None` for it, and `--english` shows it in Japanese.
- Attributes without `_en` in their names are mostly in Japanese in a DCR report. For English names of places and codes, use `labels.en` in the [JSON](https://github.com/nbtk/azarashi/blob/main/docs/json.md).
- DCX messages and the Northwest Pacific Tsunami information are in English from the start.
## Documentation
- [Preparation](https://github.com/nbtk/azarashi/blob/main/docs/preparation.md): how to make u-blox receivers and Sony Spresense output the messages
- [CLI](https://github.com/nbtk/azarashi/blob/main/docs/cli.md): the options of the azarashi command, and how to record and replay received data
- [API](https://github.com/nbtk/azarashi/blob/main/docs/api.md): `decode()`, `decode_stream()`, exceptions, type hints and example programs
- [JSON](https://github.com/nbtk/azarashi/blob/main/docs/json.md): the JSON API, NDJSON output, the JSON Schema and the code tables
- [English Translation Policy](https://github.com/nbtk/azarashi/blob/main/docs/english-translation-policy.md): where the English of DCR comes from, and what azarashi translated
- [Reports](https://github.com/nbtk/azarashi/blob/main/docs/reports.md): the fields every report has, and the kinds of report
  - [DCR](https://github.com/nbtk/azarashi/blob/main/docs/dcr.md): the classes and fields of MT43, with examples
  - [DCX](https://github.com/nbtk/azarashi/blob/main/docs/dcx.md): the classes and fields of MT44, with examples
  - [EWSS](https://github.com/nbtk/azarashi/blob/main/docs/ewss.md): the class and fields of Galileo EWSS, how to receive it, and what to be careful about
- [Network](https://github.com/nbtk/azarashi/blob/main/docs/network.md): sending received data to another machine over UDP
- [Tips](https://github.com/nbtk/azarashi/blob/main/docs/tips.md): when nothing is printed, Encountered EOF, and watching the satellite designation mask
- [Development](https://github.com/nbtk/azarashi/blob/main/docs/development.md): running the tests and static checks, and making a release
- [Releases](https://github.com/nbtk/azarashi/releases): what changed in each version
## Feedback
Issues, pull requests, questions and comments are all welcome, in English or Japanese. Stars keep the development going.

## Credits
This project was originally developed during my time at BitMeister Inc., with support and resources generously provided by the company. I am really thankful for the people and the environment that helped make it happen. It is now maintained independently.
