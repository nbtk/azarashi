[azarashi](../README.md) / [Reports](reports.md) / DCX

English | [日本語](dcx.ja.md)

# DCX (MT44)

DCX messages come from organizations other than JMA. They are Message Type 44 of L1S, and IS-QZSS-DCX is their specification. The warnings are written in [CAMF](camf.md), the format that DCX shares with EWSS. There is a report class for each kind of sender.

| Sender | Class | Description |
|---|---|---|
| L-Alert | `dcx.LAlert` | issued by the Foundation for MultiMedia Communications |
| J-Alert | `dcx.JAlert` | issued by the Fire and Disaster Management Agency and the ministries concerned |
| Information from local governments | `dcx.MTInfo` | issued by local governments |
| Information from organizations outside Japan | `dcx.OutsideJapan` | issued by organizations outside Japan |
| Null message | `dcx.NullMsg` | has no warning, only the satellite designation mask |
| None of the above | `dcx.Unknown` | a message of Japan from a sender that is none of the above |

Every class inherits from `dcx.Base` and has [the fields that every report has](reports.md#common-fields). The classes other than `dcx.NullMsg` also inherit from `dcx.AlertBase`, and have the fields of a warning. These are the fields of the [CAMF](camf.md), and the [EX Fields](#ex-fields), which only DCX has.

## Message Type and Satellite Designation

| Field | Type | Content |
|---|---|---|
| `dcx_message_type` | `str` | the kind of sender, such as `L-Alert` and `J-Alert` |
| `dcx_version` | `int` | the version of the message format (Vn). `dcx.NullMsg` does not have it. |
| `satellite_designation_mask_type` | `str` | the type of the satellite designation mask (SDMT) |
| `satellite_designation_mask` | `list[str]` | the satellite designation mask (SDM). It says of each satellite whether it is for Japan or for use outside Japan when SDMT is 0, and whether it is transmitting when SDMT is 1. |

## EX Fields

Only DCX has these items, and not the CAMF. They are `None` when the message does not use them.

| Field | Type | Content |
|---|---|---|
| `ex1_target_area` | `str \| None` | the target area, in English |
| `ex1_target_area_ja` | `str \| None` | the target area, in Japanese |
| `ex2_evacuate_direction_type` | `str \| None` | whether to leave the additional ellipse or to head for it |
| `ex3_additional_ellipse_centre_latitude` | `float \| None` | the latitude of the centre of the additional ellipse, in degrees |
| `ex4_additional_ellipse_centre_longitude` | `float \| None` | the longitude of the centre of the additional ellipse, in degrees |
| `ex5_additional_ellipse_semi_major_axis` | `float \| None` | the semi-major axis of the additional ellipse, in km |
| `ex6_additional_ellipse_semi_minor_axis` | `float \| None` | the semi-minor axis of the additional ellipse, in km |
| `ex7_additional_ellipse_azimuth` | `float \| None` | the azimuth of the additional ellipse, in degrees from east to north |
| `ex8_target_area_list_type` | `str \| None` | the kind of areas in the list: prefectures or municipalities |
| `ex9_target_area_list` | `list[str] \| None` | the list of target areas, in English |
| `ex9_target_area_list_ja` | `list[str] \| None` | the list of target areas, in Japanese |

## Unused Items

`ignore_a12_to_a16`, `ignore_a17_to_a18`, `ignore_ex1`, `ignore_ex2_to_ex7` and `ignore_ex8_to_ex9` are `True` when the message does not use the items in their names. Two of them can be `False` without the items too: `ignore_a17_to_a18`, when `a17_type_of_specific_settings` is `None`, and `ignore_ex1`, when `ex1_target_area` is `None`.

## Handling Warnings

- A message whose `is_test` is `True` is not a real warning. `a1_message_type` alone does not tell it: a message of the type `Alert` can have an instruction or a hazard that says it is a test.
- When an L-Alert or information from a local government has the main ellipse (A12 to A16), the warning is for the people in the ellipse. `ex1_target_area` is the target area only when there is no ellipse.
- A warning from outside Japan is for the people who are both in the main ellipse and in the country or region of A2. It has no field that tells which earlier warning an update or an all clear is about.
- A J-Alert ends with an alert whose instruction (`camf.a11`) is 129, 130, 131 or 135, which cancel the call for evacuation. A false alert ends with an all clear. `action` is `all_clear` for both.
- A warning is over when the longest time in `a8_hazard_duration` has passed since the onset, even when no all clear comes. When it is `Unknown`, wait for the all clear. When none has come, an L-Alert or a warning from a local government is over a week after it was last received. The specification sets no such time for a J-Alert and for a warning from outside Japan. Set one yourself.
- An additional ellipse (EX2 to EX7) is an instruction too. It goes together with A11, and can come without it.
- To find the warning that an update or an all clear of an L-Alert or of information from a local government is about, compare `a2`, `a3`, `a4` and `ex1` in `report.camf`. For a J-Alert, compare the first three, and take it as ended only in the areas of the message that ends it. In JSON, [`series`](json.md#series) joins these values.

## Example

This example decodes an L-Alert and prints it as text.
```python
>>> import azarashi
>>> msg = '$QZQSM,55,53B0604DE19524CDA305B2C1E355B57800000CCC000000000000001022A8188*7E' # l-alert
>>> report = azarashi.decode(msg, 'nmea')
>>> print(report)
```
```
### DCX Message - L-Alert ###
A1 - Message type: Alert
A2 - Country/region name: Japan
A3 - Provider identifier: Foundation for MultiMedia Communications
A4 - Hazard category and type: MET - Rainfall
A4 - Hazard definition: Rainfall greater than or equal to 50 mm in past 24 hours. Note: Precise threshold is according to each local standard.
A5 - Severity: Severe - Significant threat to life or property
A6A7 - Hazard onset: 2024-06-23T13:00:00Z
A8 - Hazard duration: 6H <= Duration < 12H
A11 - Instruction: Keep away from Water area.
A11 - Instruction (ja): 離れろ。水場。
A12 - Ellipse centre latitude: 35.688258
A13 - Ellipse centre longitude: 139.690855
A14 - Ellipse semi - major axis: 10.933
A15 - Ellipse semi - minor axis: 5.979
A16 - Ellipse azimuth: 45.0
A17 - Type of specific settings: B1 - Improved Resolution of Main Ellipse
C1 - Refined latitude of centre of main ellipse: 35.688258
C2 - Refined longitude of centre of main ellipse: 139.690855
C3 - Refined length of semi major axis: 10.933
C4 - Refined length of semi minor axis: 5.979
EX1 - Target area: Shinjuku City, Tokyo Metropolis
EX1 - Target area (ja): 東京都新宿区
```
`get_params()` returns all fields as a dictionary.
```python
>>> from pprint import pprint
>>> pprint(report.get_params(), sort_dicts=False)
```
```python
{'sentence': '$QZQSM,55,53B0604DE19524CDA305B2C1E355B57800000CCC000000000000001022A8188*7E',
 'raw': b'M\xe1\x95$\xcd\xa3\x05\xb2\xc1\xe3U\xb5x\x00\x00\x0c\xcc\x00\x00\x00'
        b'\x00\x00\x00\x00\x10',
 'timestamp': datetime.datetime(2024, 6, 21, 6, 9, 5, 433111, tzinfo=datetime.timezone.utc),
 'message': b'S\xb0`M\xe1\x95$\xcd\xa3\x05\xb2\xc1\xe3U\xb5x\x00\x00\x0c\xcc'
            b'\x00\x00\x00\x00\x00\x00\x00\x10"\xa8\x18\x80',
 'nmea': '$QZQSM,55,53B0604DE19524CDA305B2C1E355B57800000CCC000000000000001022A8188*7E',
 'message_header': '$QZQSM',
 'satellite_id': 55,
 'satellite_prn': 183,
 'satellite_svid': None,
 'preamble': 'A',
 'message_type': 'DCX',
 'camf': CAMF(sdmt=0, sdm=96, a1=1, a2=111, a3=1, a4=74, a5=2, a6=0, a7=9421, a8=2, a9=1, a10=0, a11=773, a12=45761, a13=116395, a14=13, a15=11, a16=48, a17=0, a18=0, ex1=13104, ex2=0, ex3=0, ex4=0, ex5=0, ex6=0, ex7=0, ex8=0, ex9=7376896189632872448, ex10=0, vn=1, c1=0, c2=0, c3=0, c4=0),
 'action': 'issue',
 'is_test': False,
 'ignore_a12_to_a16': False,
 'ignore_a17_to_a18': False,
 'ignore_ex1': False,
 'ignore_ex2_to_ex7': True,
 'ignore_ex8_to_ex9': True,
 'satellite_designation_mask_type': 'MT44 is for Japan or for use outside '
                                    'Japan',
 'satellite_designation_mask': ['For Japan',
                                'For Japan',
                                'For use outside Japan',
                                'For use outside Japan',
                                'For Japan',
                                'For Japan',
                                'For Japan',
                                'For Japan',
                                'For Japan'],
 'dcx_message_type': 'L-Alert',
 'a1_message_type': 'Alert',
 'a2_country_region_name': 'Japan',
 'a3_provider_identifier': 'Foundation for MultiMedia Communications',
 'a4_hazard_category': 'MET',
 'a4_hazard_type': 'Rainfall',
 'a4_hazard_definition': 'Rainfall greater than or equal to 50 mm in past 24 '
                         'hours. Note: Precise threshold is according to each '
                         'local standard.',
 'a5_severity': 'Severe - Significant threat to life or property',
 'a6_hazard_onset_week': 'Current',
 'a7_hazard_onset_time_of_week': 'SUNDAY - 01:00 PM',
 'a6a7_hazard_onset_datetime': datetime.datetime(2024, 6, 23, 13, 0, tzinfo=datetime.timezone.utc),
 'a8_hazard_duration': '6H <= Duration < 12H',
 'a9_type_of_library': 'Country/region library',
 'a10_library_version': '#1',
 'a11_japanese_library': 'Keep away from Water area.',
 'a11_japanese_library_ja': '離れろ。水場。',
 'a12_ellipse_centre_latitude': 35.688258,
 'a13_ellipse_centre_longitude': 139.690855,
 'a14_ellipse_semi_major_axis': 10.933,
 'a15_ellipse_semi_minor_axis': 5.979,
 'a16_ellipse_azimuth': 45.0,
 'a17_type_of_specific_settings': 'B1 - Improved Resolution of Main Ellipse',
 'c1_refined_latitude_of_centre_of_main_ellipse': 35.688258,
 'c2_refined_longitude_of_centre_of_main_ellipse': 139.690855,
 'c3_refined_length_of_semi_major_axis': 10.933,
 'c4_refined_length_of_semi_minor_axis': 5.979,
 'ex1_target_area': 'Shinjuku City, Tokyo Metropolis',
 'ex1_target_area_ja': '東京都新宿区',
 'dcx_version': 1}
```
The values of the bit fields before they are decoded are in `report.camf`.
```python
>>> print(report.camf.get_params())
```
```python
{'sdmt': 0, 'sdm': 96, 'a1': 1, 'a2': 111, 'a3': 1, 'a4': 74, 'a5': 2, 'a6': 0, 'a7': 9421, 'a8': 2, 'a9': 1, 'a10': 0, 'a11': 773, 'a12': 45761, 'a13': 116395, 'a14': 13, 'a15': 11, 'a16': 48, 'a17': 0, 'a18': 0, 'ex1': 13104, 'ex2': 0, 'ex3': 0, 'ex4': 0, 'ex5': 0, 'ex6': 0, 'ex7': 0, 'ex8': 0, 'ex9': 7376896189632872448, 'ex10': 0, 'vn': 1, 'c1': 0, 'c2': 0, 'c3': 0, 'c4': 0}
```

To tell the target areas by their codes, use `areas` of [`to_json_dict()`](json.md#areas). The code of a prefecture has two digits. That of a municipality has five, and the first two are the code of its prefecture. This example tells whether the target areas of a J-Alert include Tokyo (13). It is also `True` when they are only municipalities in Tokyo.
```python
>>> report = azarashi.decode('$QZQSM,57,9AB0840DE2E21163208800000000000000002089A665A0000000000304C5408*78')
>>> areas = report.to_json_dict().get('areas', [])
>>> [(area['type'], area['code']) for area in areas]
```
```python
[('municipality', '01101'), ('municipality', '13101')]
```
```python
>>> any(area['code'][:2] == '13' for area in areas)
```
```python
True
```
