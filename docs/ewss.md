[azarashi](../README.md) / [Reports](reports.md) / EWSS

English | [日本語](ewss.ja.md)

# Galileo EWSS

EWSS, the Emergency Warning Satellite Service, broadcasts warnings from Galileo, the European navigation satellite system. The messages are on the E1 signal, and the Galileo OS SIS ICD is their specification. The warnings are written in [CAMF](camf.md), the format that EWSS shares with DCX. There is one report class, `ewss.EmergencyWarning`.

A stream of a u-blox receiver needs the date and time of the receiver too, as [Preparation](preparation.md) shows.

azarashi reads the layout of the message that the Galileo OS SIS ICD gives. The test broadcasts received on 1 December 2026 had another layout. Such a message raises AzarashiInvalidMessageError with `LRC Mismatch`.

**The support for EWSS is experimental, and its interface is not stable.** The arguments and options, the names and values of the fields, and the form of the JSON can change in any version.

## Fields

Of [the fields that every report has](reports.md#common-fields), these differ from DCR and DCX.

| Field | Value in EWSS |
|---|---|
| `sentence` | the UBX-RXM-SFRBX frames of the eight pages, joined, or the `$GARLM` sentence or the hexadecimal digits that were given |
| `message` | 20 bytes that hold the 160 bits of the message |
| `raw` | 16 bytes that hold the 122 bits of the CAMF |
| `satellite_prn`, `satellite_svid` | the number of the Galileo satellite, from 1 to 36, or `None` when the message came as a `$GARLM` sentence, as hexadecimal digits, or from the [transmitter](network.md#transmitter) |
| `nmea` | the `$GARLM` sentence that azarashi made |
| `satellite_id`, `preamble` | `None`. Only QZSS has them. |
| `message_type` | `'EWSS'` |

The fields of the warning are in [CAMF](camf.md). Those from A12 to A17 always have a value too.

## Handling Warnings

A message whose `a1_message_type` is `Test` is not a real warning, even when its other values are the same as those of one. Nor is one whose `a11_international_library_a_code` is `IC-A-30`, or, when `camf.a10` is 0, whose `a4_hazard_type` is `Test alert`. In JSON, the `is_test` of these is `true`.

A warning is for the people who are both in the main ellipse and in the country or region of A2. The ellipse can cross a border. The warning is not for the people on the other side.

- The main ellipse is given by A12 to A16. When C1 to C4 have values, use them for its centre and axes, and A16 for its azimuth.
- When the [second ellipse](camf.md#c-fields) has an instruction other than `IC-C-01`, the warning is also for the people in the second ellipse who are in the country or region of A2. Those who are only in the second ellipse follow C10, not A11.
- `EU Organisations`, `UN Organisations` and `International` in A2 are not places. For a code that azarashi does not know, `a2_country_region_name` is a text such as `Undefined Country/Region (Code: 300)`, and `issuer.country.state` in JSON is `unrecognized`. For these, go by the ellipses alone.

An update or an all clear has the same `a2`, `a3`, `a4`, `a6` and `a7` in `report.camf` as the warning it is about. In JSON, [`series`](json.md#series) joins them. When the onset changes, a new warning is sent with other values. The instructions `IC-A-31` and `IC-B-32` say that a warning replaces the earlier one for the area.

A warning can end without an all clear. When `a8_hazard_duration` is not `Unknown`, take the warning as ended when the longest time it gives has passed since the onset. When it is `Unknown`, an all clear is sent at the end. When the same message comes again just after that, do not take it for a new warning. Then forget its values and its onset. A warning in a later week can have the same five values.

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
