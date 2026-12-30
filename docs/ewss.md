[azarashi](../README.md) / [Reports](reports.md) / EWSS

English | [日本語](ewss.ja.md)

# Galileo EWSS

EWSS, the Emergency Warning Satellite Service, broadcasts warnings from Galileo, the European navigation satellite system. As of December 2026 the service has not officially started. The warnings are written in [CAMF](camf.md), the format that EWSS shares with DCX. There is one report class, `ewss.EmergencyWarning`.

**The support for EWSS is experimental, and its interface is not stable.** The arguments and options, the names and values of the fields, and the form of the JSON can change in any version.

azarashi supports Galileo OS SIS ICD Issue 2.3, published in December 2026. The messages of the test broadcasts until 1 December 2026 have another layout and cannot be decoded. They give the error `LRC Mismatch`.

## Receiving

Receive EWSS with a u-blox receiver. Set it up to do these three things. [Preparation](preparation.md) shows how.

- Receive the Galileo E1 signal. It can be received in Japan too.
- Output UBX-RXM-SFRBX frames.
- Output the date and time, with the NMEA sentence RMC or the UBX-NAV-PVT frame, on the same port.

The azarashi command shows EWSS together with DCR and DCX. To show only EWSS, give `--messages ewss`.
```shell
$ azarashi ublox -f /dev/ttyS0 -b 38400 --messages ewss
```
`decode_stream()` receives EWSS together with DCR and DCX too. To receive only EWSS, give `messages='EWSS'`.
```python
azarashi.decode_stream(stream, 'ublox', callback=print, messages='EWSS')
```

## Pages

A message comes in eight pages, which one satellite sends two seconds apart. Receiving all of them takes 16 seconds. azarashi gathers the pages of each satellite, and makes a report when there are eight. It drops a message that lacks even one page.

It makes sure that no page is missing by the navigation data in the pages and by the time that the receiver outputs. When one of these errors comes, look at the settings of the receiver again.

- `The Frames are not Eight Pages in a Row`: a page is missing. If this comes again and again, the baud rate may be too low for the amount of data that the receiver outputs.
- `No Time from the Receiver`: the receiver does not output the date and time.

## GARLM Sentences

`nmea` of a report has the message as an NMEA `$GARLM` sentence. If you save it, you can decode it later.
```shell
$ echo '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07' | azarashi nmea
```
`$GARLM` is originally the sentence for return link messages of search and rescue. The command and `decode_stream()` pass over those messages, and `decode()` raises AzarashiInvalidMessageError for them.

Neither a `$GARLM` sentence nor a hexadecimal string tells which satellite sent the message. In a report made from them, `satellite_prn` and `satellite_svid` are `None`.

## Fields

Of [the fields that every report has](reports.md#common-fields), these differ from DCR and DCX.

| Field | Value in EWSS |
|---|---|
| `sentence` | the UBX-RXM-SFRBX frames of the eight pages, joined, or the `$GARLM` sentence or the hexadecimal digits that were given |
| `message` | 20 bytes that hold the 160 bits of the message |
| `raw` | 16 bytes that hold the 122 bits of the CAMF. They are the same whichever satellite sent them. |
| `satellite_prn`, `satellite_svid` | the number of the Galileo satellite, from 1 to 36 |
| `nmea` | the `$GARLM` sentence that azarashi made |
| `satellite_id`, `preamble` | `None`. Only QZSS has them. |
| `message_type` | `'EWSS'` |

The eight frames in `sentence` can be decoded again with `azarashi.decode(report.sentence, 'ublox')`.

The fields of the warning are in [CAMF](camf.md). Those from A12 to A17 always have a value too.

## Example

This example decodes a warning sent as a test, and prints it as text.
```python
>>> import azarashi
>>> msg = '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07'
>>> report = azarashi.decode(msg, 'nmea')
>>> print(report)
```
```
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
`get_params()` returns all fields as a dictionary.
```python
>>> from pprint import pprint
>>> pprint(report.get_params(), sort_dicts=False)
```
```python
{'sentence': '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07',
 'raw': b"\r\x84\x8e\x885\x80\x8c\xbf'\x86\\\x1c\xcf\x02`\x00",
 'timestamp': datetime.datetime(2026, 12, 1, 11, 10, 15, tzinfo=datetime.timezone.utc),
 'message': b"\x00\xd8H\xe8\x83X\x08\xc5\xbf'\x86\\\x1c\xcf\x02\xa7"
            b'\x06\xf6\x00\x00',
 'nmea': '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07',
 'message_header': '$GARLM',
 'satellite_id': None,
 'satellite_prn': None,
 'satellite_svid': None,
 'preamble': None,
 'message_type': 'EWSS',
 'camf': CAMF(a1=0, a2=108, a3=4, a4=71, a5=1, a6=0, a7=2101, a8=2, a9=0, a10=0, a11=140, a12=48935, a13=68792, a14=7, a15=6, a16=30, a17=0, a18=2432, c1=0, c2=4, c3=6, c4=0),
 'a1_message_type': 'Test',
 'a2_country_region_name': 'Italy',
 'a3_provider_identifier': 'Undefined Provider Identifier (Code: 4)',
 'a4_hazard_category': 'MET',
 'a4_hazard_type': 'Heat wave',
 'a4_hazard_definition': 'A general term for temperature variations above '
                         '(extreme heat).',
 'a5_severity': 'Moderate - Possible threat to life or property',
 'a6_hazard_onset_week': 'Current',
 'a7_hazard_onset_time_of_week': 'TUESDAY - 11:00 AM',
 'a6a7_hazard_onset_datetime': datetime.datetime(2026, 12, 1, 11, 0, tzinfo=datetime.timezone.utc),
 'a8_hazard_duration': '6H <= Duration < 12H',
 'a9_type_of_library': 'International library',
 'a10_library_version': '#1',
 'a11_international_library_a_code': 'IC-A-05',
 'a11_international_library_a': 'Seek out a cellar or interior rooms on lower '
                                'floors.',
 'a11_international_library_b_code': 'IC-B-13',
 'a11_international_library_b': 'Moderate intensity weather phenomena '
                                'expected. BE AWARE, keep up to date with the '
                                'latest weather forecast. Moderate damages to '
                                'people and properties may occur, especially '
                                'to those vulnerable or in exposed areas',
 'a11_international_library_code': 'IC-A-05; IC-B-13',
 'a11_international_library': 'Seek out a cellar or interior rooms on lower '
                              'floors. Moderate intensity weather phenomena '
                              'expected. BE AWARE, keep up to date with the '
                              'latest weather forecast. Moderate damages to '
                              'people and properties may occur, especially to '
                              'those vulnerable or in exposed areas',
 'a12_ellipse_centre_latitude': 44.406043,
 'a13_ellipse_centre_longitude': 8.944313,
 'a14_ellipse_semi_major_axis': 1.788,
 'a15_ellipse_semi_minor_axis': 1.322,
 'a16_ellipse_azimuth': -5.625,
 'a17_type_of_specific_settings': 'B1 - Improved Resolution of Main Ellipse',
 'c1_refined_latitude_of_centre_of_main_ellipse': 44.406043,
 'c2_refined_longitude_of_centre_of_main_ellipse': 8.945686,
 'c3_refined_length_of_semi_major_axis': 1.439,
 'c4_refined_length_of_semi_minor_axis': 1.322}
```
The values of the bit fields before they are decoded are in `report.camf`.
```python
>>> print(report.camf.get_params())
```
```python
{'a1': 0, 'a2': 108, 'a3': 4, 'a4': 71, 'a5': 1, 'a6': 0, 'a7': 2101, 'a8': 2, 'a9': 0, 'a10': 0, 'a11': 140, 'a12': 48935, 'a13': 68792, 'a14': 7, 'a15': 6, 'a16': 30, 'a17': 0, 'a18': 2432, 'c1': 0, 'c2': 4, 'c3': 6, 'c4': 0}
```
