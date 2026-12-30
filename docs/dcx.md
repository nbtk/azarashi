[azarashi](../README.md) / [Reports](reports.md) / DCX

English | [日本語](dcx.ja.md)

# DCX (MT44)
DCX messages come from organizations other than JMA. They are Message Type 44 of L1S, and IS-QZSS-DCX is their specification. The warnings are written in a common format, CAMF. There is a report class for each kind of sender.

| Sender | Class | Description |
|---|---|---|
| L-Alert | `dcx.LAlert` | issued by the Foundation for MultiMedia Communications |
| J-Alert | `dcx.JAlert` | issued by the Fire and Disaster Management Agency and the ministries concerned |
| Information from local governments | `dcx.MTInfo` | issued by local governments |
| Information from organizations outside Japan | `dcx.OutsideJapan` | issued by organizations outside Japan |
| Null message | `dcx.NullMsg` | has no warning, only the satellite designation mask |
| None of the above | `dcx.Unknown` | a message of Japan from an unknown kind of sender. It is likely not to be decoded correctly, so ignore it. |

Every class inherits from `dcx.Base` and has [the fields that every report has](reports.md#common-fields). The classes other than `dcx.NullMsg` also inherit from `dcx.AlertBase`, and have the fields of the warning in the sections below.

`a1` or `c1` at the beginning of a name is the number of the item in the CAMF and DCX specifications. Every warning has the items from A1 to A10. The others are `None` when the message does not use them.

## Message Type and Satellite Designation
| Field | Type | Content |
|---|---|---|
| `dcx_message_type` | `str` | the kind of sender, such as `L-Alert` and `J-Alert` |
| `dcx_version` | `int` | the version of the message format (Vn) |
| `satellite_designation_mask_type` | `str` | the type of the satellite designation mask (SDMT) |
| `satellite_designation_mask` | `list[str]` | the satellite designation mask (SDM), which says of each satellite whether it is for Japan or for use outside Japan |

## A Fields
| Field | Type | Content |
|---|---|---|
| `a1_message_type` | `str` | `Test`, `Alert`, `Update` or `All Clear` |
| `a2_country_region_name` | `str` | the country or region that issued the warning |
| `a3_provider_identifier` | `str` | the organization that issued the warning |
| `a4_hazard_category` | `str` | the category of the hazard, such as `MET` for meteorological and `GEO` for geophysical ones |
| `a4_hazard_type` | `str` | the type of the hazard |
| `a4_hazard_definition` | `str` | a description of the hazard |
| `a5_severity` | `str` | the severity |
| `a6_hazard_onset_week` | `str` | the week in which the hazard begins: that of the reception or the next one |
| `a7_hazard_onset_time_of_week` | `str` | the day of the week and the time at which the hazard begins |
| `a6a7_hazard_onset_datetime` | `datetime \| None` | the date and time at which the hazard begins, worked out from A6 and A7 |
| `a8_hazard_duration` | `str` | how long the hazard lasts |
| `a9_type_of_library` | `str` | the kind of library that the instruction is from: the international one or that of a country |
| `a10_library_version` | `str` | the version of the library |
| `a11_international_library_code` | `str \| None` | the identifiers of the instructions of the international library, those of List A and List B joined with `; ` |
| `a11_international_library` | `str \| None` | the instructions of the international library, those of List A and List B joined with a space |
| `a11_international_library_a_code` | `str \| None` | the identifier in List A |
| `a11_international_library_a` | `str \| None` | the instruction in List A |
| `a11_international_library_b_code` | `str \| None` | the identifier in List B |
| `a11_international_library_b` | `str \| None` | the instruction in List B |
| `a11_japanese_library` | `str \| None` | the instruction of the Japanese library in English |
| `a11_japanese_library_ja` | `str \| None` | the instruction of the Japanese library in Japanese |
| `a12_ellipse_centre_latitude` | `float \| None` | the latitude of the centre of the main ellipse, in degrees |
| `a13_ellipse_centre_longitude` | `float \| None` | the longitude of the centre of the main ellipse, in degrees |
| `a14_ellipse_semi_major_axis` | `float \| None` | the semi-major axis of the main ellipse, in km |
| `a15_ellipse_semi_minor_axis` | `float \| None` | the semi-minor axis of the main ellipse, in km |
| `a16_ellipse_azimuth` | `float \| None` | the azimuth of the main ellipse, in degrees from east to north |
| `a17_type_of_specific_settings` | `str \| None` | the kind of details that follow. It decides which of the C or D fields are used. |

A11 is an instruction that says what to do in the disaster. In the international library, one instruction comes from List A and one from List B. In the Japanese library there is one instruction.

azarashi supports #1 of the international library and #1 of the Japanese library. For A11 of another library, every field that begins with `a11_` is `None`. `str(report)` then shows the numbers as received, as in `A11 - Instruction: Unsupported library (A9: 0, A10: 1, A11: 97)`.

## C Fields
| Field | Type | Content |
|---|---|---|
| `c1_refined_latitude_of_centre_of_main_ellipse` | `float \| None` | a finer latitude of the centre of the main ellipse, in degrees |
| `c2_refined_longitude_of_centre_of_main_ellipse` | `float \| None` | a finer longitude of the centre of the main ellipse, in degrees |
| `c3_refined_length_of_semi_major_axis` | `float \| None` | a finer semi-major axis of the main ellipse, in km |
| `c4_refined_length_of_semi_minor_axis` | `float \| None` | a finer semi-minor axis of the main ellipse, in km |
| `c5_latitude_of_centre_of_hazard` | `float \| None` | the latitude of the centre of the hazard, in degrees |
| `c6_longitude_of_centre_of_hazard` | `float \| None` | the longitude of the centre of the hazard, in degrees |
| `c7_shift_of_second_ellipse_centre` | `int \| None` | the distance from the centre of the main ellipse to that of the second one, in lengths of the semi-major axis of the main ellipse |
| `c8_homothetic_factor_of_second_ellipse` | `float \| None` | the size of the second ellipse: how many times as long its axes are as those of the main ellipse |
| `c9_bearing_angle_of_second_ellipse` | `float \| None` | the direction of the second ellipse, in degrees from the azimuth of the main ellipse |
| `c10_instruction_library_for_second_ellipse_code` | `str \| None` | the identifier of the instruction for people in the second ellipse |
| `c10_instruction_library_for_second_ellipse` | `str \| None` | the instruction for people in the second ellipse |

The second ellipse is the main ellipse shifted, scaled and turned. `a16_ellipse_azimuth` plus `c9_bearing_angle_of_second_ellipse` is the azimuth of the second ellipse. It is also the direction in which the centre of the second ellipse lies from that of the main one.

The instruction in C10 is `None` too for a version that is not supported. `str(report)` then shows the numbers as received, as in `C10 - Instruction library for second ellipse: Unsupported library (A10: 1, C10: 7)`.

## D Fields
| Field | Type | Content |
|---|---|---|
| `d1_magnitude_on_richter_scale` | `str \| None` | the magnitude of the earthquake |
| `d2_seismic_coefficient` | `str \| None` | the seismic intensity scale |
| `d3_azimuth_from_centre_of_main_ellipse_to_epicentre` | `float \| None` | the azimuth of the epicentre from the centre of the main ellipse, in degrees |
| `d4_vector_length_between_centre_of_main_ellipse_and_epicentre` | `float \| None` | the distance from the centre of the main ellipse to the epicentre, in lengths of the semi-major axis of the main ellipse |
| `d5_wave_height` | `str \| None` | the wave height |
| `d6_temperature_range` | `str \| None` | the temperature |
| `d7_hurricane_category` | `str \| None` | the hurricane category |
| `d8_wind_speed` | `str \| None` | the wind speed |
| `d9_rainfall_amounts` | `str \| None` | the amount of rainfall |
| `d10_damage_category` | `str \| None` | the damage category |
| `d11_tornado_probability` | `str \| None` | the probability of a tornado |
| `d12_hail_scale` | `str \| None` | the hail scale |
| `d13_visibility` | `str \| None` | the visibility |
| `d14_snow_depth` | `str \| None` | the snow depth |
| `d15_flood_severity` | `str \| None` | the severity of the flood |
| `d16_lightning_intensity` | `str \| None` | the intensity of lightning |
| `d17_fog_level` | `str \| None` | the fog level |
| `d18_drought_level` | `str \| None` | the drought level |
| `d19_avalanche_warning_level` | `str \| None` | the avalanche warning level |
| `d20_ash_fall_amount_and_impact` | `str \| None` | the amount and the impact of ash fall |
| `d21_geomagnetic_scale` | `str \| None` | the scale of the geomagnetic storm |
| `d22_terrorism_threat_level` | `str \| None` | the terrorism threat level |
| `d23_fire_risk_level` | `str \| None` | the fire risk level |
| `d24_water_quality` | `str \| None` | the water quality |
| `d25_uv_index` | `str \| None` | the UV index |
| `d26_number_of_cases_per_100000_inhabitants` | `str \| None` | the number of cases per 100,000 inhabitants |
| `d27_noise_range` | `str \| None` | the noise |
| `d28_air_quality_index` | `str \| None` | the air quality index |
| `d29_outage_estimated_duration` | `str \| None` | how long the outage is expected to last |
| `d30_nuclear_event_scale` | `str \| None` | the nuclear event scale |
| `d31_chemical_hazard_type` | `str \| None` | the type of chemical hazard |
| `d32_biohazard_level` | `str \| None` | the biohazard level |
| `d33_biohazard_type` | `str \| None` | the type of biohazard |
| `d34_explosive_hazard_type` | `str \| None` | the type of explosive hazard |
| `d35_infection_type` | `str \| None` | the type of infection |
| `d36_typhoon_category` | `str \| None` | the typhoon category |

Which of the D items are used depends on the kind of hazard.

## EX Fields
| Field | Type | Content |
|---|---|---|
| `ex1_target_area` | `str \| None` | the area that the warning is for, in English |
| `ex1_target_area_ja` | `str \| None` | the area that the warning is for, in Japanese |
| `ex2_evacuate_direction_type` | `str \| None` | whether to leave the additional ellipse or to head for it |
| `ex3_additional_ellipse_centre_latitude` | `float \| None` | the latitude of the centre of the additional ellipse, in degrees |
| `ex4_additional_ellipse_centre_longitude` | `float \| None` | the longitude of the centre of the additional ellipse, in degrees |
| `ex5_additional_ellipse_semi_major_axis` | `float \| None` | the semi-major axis of the additional ellipse, in km |
| `ex6_additional_ellipse_semi_minor_axis` | `float \| None` | the semi-minor axis of the additional ellipse, in km |
| `ex7_additional_ellipse_azimuth` | `float \| None` | the azimuth of the additional ellipse, in degrees from east to north |
| `ex8_target_area_list_type` | `str \| None` | the kind of areas in the list: prefectures or municipalities |
| `ex9_target_area_list` | `list[str] \| None` | the areas that the warning is for, in English |
| `ex9_target_area_list_ja` | `list[str] \| None` | the areas that the warning is for, in Japanese |

## Undecoded Values
`camf` has the value of each item before it is decoded.

`ignore_a12_to_a16`, `ignore_a17_to_a18`, `ignore_ex1`, `ignore_ex2_to_ex7` and `ignore_ex8_to_ex9` are `True` when the message does not use the items in their names.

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
 'ignore_a12_to_a16': False,
 'ignore_a17_to_a18': False,
 'ignore_ex1': True,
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
 'dcx_version': 1}
```
The values of the bit fields before they are decoded are in `report.camf`.
```python
>>> print(report.camf.get_params())
```
```python
{'sdmt': 0, 'sdm': 96, 'a1': 1, 'a2': 111, 'a3': 1, 'a4': 74, 'a5': 2, 'a6': 0, 'a7': 9421, 'a8': 2, 'a9': 1, 'a10': 0, 'a11': 773, 'a12': 45761, 'a13': 116395, 'a14': 13, 'a15': 11, 'a16': 48, 'a17': 0, 'a18': 0, 'ex1': 13104, 'ex2': 0, 'ex3': 0, 'ex4': 0, 'ex5': 0, 'ex6': 0, 'ex7': 0, 'ex8': 0, 'ex9': 7376896189632872448, 'ex10': 0, 'vn': 1, 'c1': 0, 'c2': 0, 'c3': 0, 'c4': 0}
```
