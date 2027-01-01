[![Downloads](https://static.pepy.tech/personalized-badge/azarashi?period=total&units=none&left_color=grey&right_color=blue&left_text=Downloads)](https://pepy.tech/project/azarashi)

<img src="https://raw.githubusercontent.com/nbtk/azarashi/refs/heads/main/logo.png" width="256">

English | [日本語](https://github.com/nbtk/azarashi/blob/main/README.ja.md)

# Azarashi

A decoder for emergency alerts from satellites: QZSS DCR, DCX, and Galileo EWSS.

## Description

azarashi turns the alerts that satellites broadcast in disasters and other emergencies into readable text, Python objects and JSON. The alerts come straight from the satellites, so receiving them takes no internet connection. azarashi supports three kinds of message.

- **DCR**: weather and disaster information from the Japan Meteorological Agency (JMA), such as Earthquake Early Warnings, tsunami warnings and volcanic warnings.
- **DCX**: the extended messages of the same service. In Japan they carry J-Alert, such as missile warnings, and L-Alert, such as evacuation instructions. The format also has room for organizations outside Japan.
- **EWSS**: warnings from Europe's Emergency Warning Satellite Service. The support is experimental, and its interface is not stable.

Japan's QZSS (Michibiki) satellites broadcast DCR and DCX. QZSS calls the service the Satellite Report for Disaster and Crisis Management, or DC Report for short. Europe's Galileo satellites broadcast EWSS.

The input can be the output of a u-blox receiver, NMEA sentences, hexadecimal strings, or an L1S archive.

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
On an OS that manages its own Python, such as Raspberry Pi OS or Debian, make a virtual environment first: `python3 -m venv ~/azarashi`, then `~/azarashi/bin/pip install azarashi`. The command is then `~/azarashi/bin/azarashi`.

This also installs [pySerial](https://pyserial.readthedocs.io/en/latest/), which azarashi uses to read serial devices.

azarashi runs on Python 3.11 and later.

## Usage

### Command

The azarashi command turns a message into readable text. This is a DCR message, an Earthquake Early Warning sent for training. The first line is the reception time in UTC. If the input has no reception time, as in this example, it is the time at which the command was run. DCR is shown in Japanese unless you give `--english`.
```shell
$ echo '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05' | azarashi nmea --english
```
```
2026-09-17T14:22:41.482105Z --------------------------------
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
This is a DCX message, a test of J-Alert.
```shell
$ echo '$QZQSM,57,C6B0840DE3E21171208800000000000000000FE00000000000000000B8C7F50*72' | azarashi nmea
```
```
2026-09-17T02:24:05.482105Z --------------------------------
### DCX Message - J-Alert ###
*** This is a test message ***
A1 - Message type: Test
A2 - Country/region name: Japan
A3 - Provider identifier: Related Ministries
A4 - Hazard category and type: OTHER - Test alert
A4 - Hazard definition: Test alert message for end-to-end testing.
A5 - Severity: Unknown
A6A7 - Hazard onset: 2026-09-17T02:24:00Z
A8 - Hazard duration: Unknown
A11 - Instruction: This is a test message for J-Alert.
A11 - Instruction (ja): これは、Jアラートのテストです。
EX8 - Target area list type: Prefecture code
EX9 - Target area list: ['Fukuoka Prefecture', 'Saga Prefecture', 'Nagasaki Prefecture', 'Kumamoto Prefecture', 'Oita Prefecture', 'Miyazaki Prefecture', 'Kagoshima Prefecture']
EX9 - Target area list (ja): ['福岡県', '佐賀県', '長崎県', '熊本県', '大分県', '宮崎県', '鹿児島県']
```
This is an EWSS message, a test of a heat wave warning.
```shell
$ echo '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07' | azarashi nmea
```
```
2026-12-01T11:10:15.482105Z --------------------------------
### EWSS Message ###
*** This is a test message ***
A1 - Message type: Test
A2 - Country/region name: Italy
A3 - Provider identifier: Undefined Provider Identifier (Code: 4)
A4 - Hazard category and type: MET - Heat wave
A4 - Hazard definition: A general term for temperature variations above (extreme heat).
A5 - Severity: Moderate - Possible threat to life or property
A6A7 - Hazard onset: 2026-12-01T11:00:00Z
A8 - Hazard duration: 6H <= Duration < 12H
A11 - Instruction code: IC-A-05; IC-B-13
A11 - Instruction: Seek out a cellar or interior rooms on lower floors. Moderate intensity weather phenomena expected. BE AWARE, keep up to date with the latest weather forecast. Moderate damages to people and properties may occur, especially to those vulnerable or in exposed areas
A12 - Ellipse centre latitude: 44.406043
A13 - Ellipse centre longitude: 8.944313
A14 - Ellipse semi - major axis: 1.788
A15 - Ellipse semi - minor axis: 1.322
A16 - Ellipse azimuth: -5.625
A17 - Type of specific settings: B1 - Improved Resolution of Main Ellipse
C1 - Refined latitude of centre of main ellipse: 44.406043
C2 - Refined longitude of centre of main ellipse: 8.945686
C3 - Refined length of semi major axis: 1.439
C4 - Refined length of semi minor axis: 1.322
```

### Receiver

To use a receiver, give the path of the device and the baud rate that the receiver is set to. A u-blox receiver must be set up first. [Preparation](https://github.com/nbtk/azarashi/blob/main/docs/preparation.md) shows how. Satellites send the same message many times. With `-u` it is shown only once.
```shell
$ azarashi ublox -f /dev/ttyS0 -b 38400 -u
```

### Python

In a program, pass a message to `decode()`, which returns a report. `print()` shows it as the command does. The fields differ by the kind of message. Use them as attributes, or get them all with `get_params()`.
```python
>>> import azarashi
>>> report = azarashi.decode('$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05')
>>> report.message_type, report.disaster_category_en, report.magnitude
('DCR', 'Earthquake Early Warning', '7.2')
>>> report = azarashi.decode('$QZQSM,57,C6B0840DE3E21171208800000000000000000FE00000000000000000B8C7F50*72')
>>> report.message_type, report.dcx_message_type, report.a11_japanese_library
('DCX', 'J-Alert', 'This is a test message for J-Alert.')
>>> report = azarashi.decode('$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07')
>>> report.message_type, report.a2_country_region_name, report.a4_hazard_type
('EWSS', 'Italy', 'Heat wave')
```
To keep receiving, use `decode_stream()`. Open a serial device with pySerial and pass it in. `callback` is called with each report. With `unique=True`, the same message is passed on only once. To receive only some kinds of messages, name them, such as `message_types='DCR'` or `message_types=('DCR', 'DCX')`.

While there is no DCX alert, null messages (`dcx.NullMsg`), which carry no alert, are passed on too. To handle alerts only, tell them by `isinstance(report, azarashi.reports.dcx.NullMsg)` and pass over them.
```python
import azarashi
import serial

def show(report):
    print(report.get_text('en', 'ja'))  # in Japanese when the report has no English

with serial.Serial('/dev/ttyS0', 38400) as ser:
    while True:
        try:
            azarashi.decode_stream(ser, msg_format='ublox', callback=show, unique=True)
        except azarashi.AzarashiReadOn as e:
            print(f'# [{type(e).__name__}] {e}')
        except azarashi.AzarashiReopenStream as e:
            print(f'# [{type(e).__name__}] {e}')
            break
        except azarashi.AzarashiStopReading:
            break
```

### Exceptions

The three exception classes in the example above say what to do next.

- `AzarashiReadOn`: there is no report this time. The message was damaged, for example, or is of a kind azarashi does not support. Call `decode_stream()` again to go on to the next message.
- `AzarashiReopenStream`: the stream can no longer be used, for example because a USB device was unplugged. Close the stream and open it again.
- `AzarashiStopReading`: the data has ended, for example at the end of a file.

What is actually raised is a specific class that inherits from one of the three, such as `AzarashiDisconnectedError`. Exceptions that call for a change in the program, for example for a wrong argument, are not among the three. See [API](https://github.com/nbtk/azarashi/blob/main/docs/api.md) for the details.

### Languages

The language of the text depends on the kind of message.

| Message | Default language | Other language |
|---|---|---|
| DCR | Japanese | English |
| Nankai Trough earthquake information of DCR | Japanese | none |
| Northwest Pacific Tsunami information of DCR | English | none |
| DCX, EWSS | English | none |

To show DCR in English, give `--english` to the command, or use `get_text('en')`. azarashi gives the English with JMA's own wording wherever JMA publishes one, and translates the rest itself. The [English Translation Policy](https://github.com/nbtk/azarashi/blob/main/docs/english-translation-policy.md) lists every translation that is azarashi's. The Japanese is the original.

- The Nankai Trough earthquake information is shown in Japanese even with `--english`. `get_text('en')` returns `None` for it.
- When the instructions and target areas of a DCX text also have Japanese, lines marked `(ja)` show it.
- In a DCR report, string attributes without `_en` in their names are mostly in Japanese. For English names of places and codes, use `en` in the [JSON](https://github.com/nbtk/azarashi/blob/main/docs/json.md).

## Documentation

- [Preparation](https://github.com/nbtk/azarashi/blob/main/docs/preparation.md): how to set up a u-blox receiver
- [CLI](https://github.com/nbtk/azarashi/blob/main/docs/cli.md): the options of the azarashi command, and how to record and replay received data
- [API](https://github.com/nbtk/azarashi/blob/main/docs/api.md): `decode()`, `decode_stream()`, exceptions, type hints and example programs
- [JSON](https://github.com/nbtk/azarashi/blob/main/docs/json.md): the JSON API, NDJSON output, the JSON Schema and the code tables
- [English Translation Policy](https://github.com/nbtk/azarashi/blob/main/docs/english-translation-policy.md): where the English of DCR comes from, and what azarashi translated
- [Reports](https://github.com/nbtk/azarashi/blob/main/docs/reports.md): the fields every report has, and the kinds of report
  - [DCR](https://github.com/nbtk/azarashi/blob/main/docs/dcr.md): the classes and fields of DCR, with examples
  - [DCX](https://github.com/nbtk/azarashi/blob/main/docs/dcx.md): the classes and fields of DCX, with examples
  - [EWSS](https://github.com/nbtk/azarashi/blob/main/docs/ewss.md): the class and fields of EWSS, with an example
  - [CAMF](https://github.com/nbtk/azarashi/blob/main/docs/camf.md): the fields of a warning that DCX and EWSS share
- [Network](https://github.com/nbtk/azarashi/blob/main/docs/network.md): sending received data to another machine over UDP
- [Tips](https://github.com/nbtk/azarashi/blob/main/docs/tips.md): when nothing is printed, Encountered EOF, and watching the satellite designation mask
- [Development](https://github.com/nbtk/azarashi/blob/main/docs/development.md): running the tests and static checks, and making a release
- [Releases](https://github.com/nbtk/azarashi/releases): what changed in each version

## Feedback

Issues, pull requests, questions and comments are all welcome, in English or Japanese. Stars keep the development going.

## Credits

The wording of DCR comes from the specification of QZSS and from what the [Japan Meteorological Agency](https://www.jma.go.jp/) publishes. The [English Translation Policy](https://github.com/nbtk/azarashi/blob/main/docs/english-translation-policy.md#sources) lists the sources.

This project was originally developed during my time at BitMeister Inc., with support and resources generously provided by the company. I am really thankful for the people and the environment that helped make it happen. It is now maintained independently.
