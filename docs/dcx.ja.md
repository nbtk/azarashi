[azarashi](../README.ja.md) / [Reports](reports.ja.md) / DCX

[English](dcx.md) | 日本語

# DCX (MT44)
この文書は、DCX のレポートを説明します。DCX は、気象庁以外の機関が発表するメッセージで、L1S の Message Type 44 です。DCX の仕様は IS-QZSS-DCX で、DCX のメッセージは CAMF という共通の形式で書かれています。DCX のレポートは `dcx.Base` を継承します。

DCX のレポートのクラスは、発信元ごとに分かれます。

| 発信元 | クラス | 説明 |
|---|---|---|
| L-Alert | `dcx.LAlert` | 一般財団法人マルチメディア振興センターが発表します。 |
| J-Alert | `dcx.JAlert` | 消防庁と関係省庁が発表します。 |
| 地方公共団体からの情報 | `dcx.MTInfo` | 地方公共団体が発表します。 |
| 国外の機関からの情報 | `dcx.OutsideJapan` | 日本国外の機関が発表します。 |
| 空メッセージ | `dcx.NullMsg` | 警報を持たず、衛星指定マスクだけを運びます。 |
| 上記以外 | `dcx.Unknown` | 日本から発表されたもので、発信元が上のどれでもないものです。正確にデコードできない可能性が高いので、デバッグのとき以外は無視してください。 |

上の表の `dcx.NullMsg` 以外の5クラスは、`dcx.AlertBase` のサブクラスです。この5クラスのレポートは、A Fields 以降の節にある警報のフィールドを持ちます。

メッセージの種類や内容によって設定されないフィールドは `None` になります。A1 から A10 までのフィールドと `dcx_version` は、どの `dcx.AlertBase` のレポートにも設定されます。このうち、値が `None` になることがあるのは `a6a7_hazard_onset_datetime` だけです。

`dcx.NullMsg` は、これらのフィールドを一つも持ちません。

## Message Type and Satellite Designation
| フィールド | 型 |
|---|---|
| `dcx_message_type` | `str` |
| `dcx_version` | `int` |
| `satellite_designation_mask_type` | `str` |
| `satellite_designation_mask` | `list[str]` |

## A Fields
| フィールド | 型 | 単位 |
|---|---|---|
| `a1_message_type` | `str` | |
| `a2_country_region_name` | `str` | |
| `a3_provider_identifier` | `str` | |
| `a4_hazard_category` | `str` | |
| `a4_hazard_type` | `str` | |
| `a4_hazard_definition` | `str` | |
| `a5_severity` | `str` | |
| `a6_hazard_onset_week` | `str` | |
| `a7_hazard_onset_time_of_week` | `str` | |
| `a6a7_hazard_onset_datetime` | `datetime \| None` | |
| `a8_hazard_duration` | `str` | |
| `a9_type_of_library` | `str` | |
| `a10_library_version` | `str` | |
| `a11_international_library_code` | `str \| None` | |
| `a11_international_library` | `str \| None` | |
| `a11_international_library_a_code` | `str \| None` | |
| `a11_international_library_a` | `str \| None` | |
| `a11_international_library_b_code` | `str \| None` | |
| `a11_international_library_b` | `str \| None` | |
| `a11_japanese_library` | `str \| None` | |
| `a11_japanese_library_ja` | `str \| None` | |
| `a12_ellipse_centre_latitude` | `float \| None` | 度 |
| `a13_ellipse_centre_longitude` | `float \| None` | 度 |
| `a14_ellipse_semi_major_axis` | `float \| None` | km |
| `a15_ellipse_semi_minor_axis` | `float \| None` | km |
| `a16_ellipse_azimuth` | `float \| None` | 度 |
| `a17_type_of_specific_settings` | `str \| None` | |

azarashi は、国際ライブラリの A11 を、先頭5ビットの List A と後半5ビットの List B に分けて読みます。
`a11_international_library_a_code` と `a11_international_library_b_code` は各リストの識別子、
`a11_international_library_a` と `a11_international_library_b` は各リストの指示です。
`a11_international_library_code` は両識別子を `; ` でつなぎ、
`a11_international_library` は両指示を空白でつないだ文字列です。片方の指示が空の文字列のときは、もう片方の指示だけになります。
azarashi は、日本のライブラリの A11 を、10ビット全体で1つのコードとして読みます。

azarashi が持つライブラリは、国際ライブラリの #1 と、日本のライブラリの #1 だけです。
ほかのライブラリや版の A11 では、`a11_` で始まるフィールドはすべて `None` です。
そのとき `str(report)` は、指示の代わりに `A11 - Instruction: Unsupported library (A9: 0, A10: 1, A11: 97)` のような行を表示します。数値は、受信した A9、A10、A11 です。

## C Fields
| フィールド | 型 | 単位 |
|---|---|---|
| `c1_refined_latitude_of_centre_of_main_ellipse` | `float \| None` | 度 |
| `c2_refined_longitude_of_centre_of_main_ellipse` | `float \| None` | 度 |
| `c3_refined_length_of_semi_major_axis` | `float \| None` | km |
| `c4_refined_length_of_semi_minor_axis` | `float \| None` | km |
| `c5_latitude_of_centre_of_hazard` | `float \| None` | 度 |
| `c6_longitude_of_centre_of_hazard` | `float \| None` | 度 |
| `c7_shift_of_second_ellipse_centre` | `int \| None` | 倍 |
| `c8_homothetic_factor_of_second_ellipse` | `float \| None` | 倍 |
| `c9_bearing_angle_of_second_ellipse` | `float \| None` | 度 |
| `c10_instruction_library_for_second_ellipse_code` | `str \| None` | |
| `c10_instruction_library_for_second_ellipse` | `str \| None` | |

`c7_shift_of_second_ellipse_centre` は、第二楕円の中心をずらす距離が、主楕円の半長軸の何倍かを表します。
`c8_homothetic_factor_of_second_ellipse` は、第二楕円の軸の長さが、主楕円の軸の長さの何倍かを表します。
`c9_bearing_angle_of_second_ellipse` は、主楕円の方位からの角度です。`a16_ellipse_azimuth` に足した角度（東から北へ）が、第二楕円の方位と、主楕円の中心から見た第二楕円の中心の向きになります。

C10 の指示も、A11 と同じく A10 の版で変わります。azarashi が持つ #1 以外の版では、C10 の2つのフィールドは `None` です。
そのとき `str(report)` は、`C10 - Instruction library for second ellipse: Unsupported library (A10: 1, C10: 7)` のような行を表示します。

## D Fields
| フィールド | 型 | 単位 |
|---|---|---|
| `d1_magnitude_on_richter_scale` | `str \| None` | |
| `d2_seismic_coefficient` | `str \| None` | |
| `d3_azimuth_from_centre_of_main_ellipse_to_epicentre` | `float \| None` | 度 |
| `d4_vector_length_between_centre_of_main_ellipse_and_epicentre` | `float \| None` | 倍 |
| `d5_wave_height` | `str \| None` | |
| `d6_temperature_range` | `str \| None` | |
| `d7_hurricane_category` | `str \| None` | |
| `d8_wind_speed` | `str \| None` | |
| `d9_rainfall_amounts` | `str \| None` | |
| `d10_damage_category` | `str \| None` | |
| `d11_tornado_probability` | `str \| None` | |
| `d12_hail_scale` | `str \| None` | |
| `d13_visibility` | `str \| None` | |
| `d14_snow_depth` | `str \| None` | |
| `d15_flood_severity` | `str \| None` | |
| `d16_lightning_intensity` | `str \| None` | |
| `d17_fog_level` | `str \| None` | |
| `d18_drought_level` | `str \| None` | |
| `d19_avalanche_warning_level` | `str \| None` | |
| `d20_ash_fall_amount_and_impact` | `str \| None` | |
| `d21_geomagnetic_scale` | `str \| None` | |
| `d22_terrorism_threat_level` | `str \| None` | |
| `d23_fire_risk_level` | `str \| None` | |
| `d24_water_quality` | `str \| None` | |
| `d25_uv_index` | `str \| None` | |
| `d26_number_of_cases_per_100000_inhabitants` | `str \| None` | |
| `d27_noise_range` | `str \| None` | |
| `d28_air_quality_index` | `str \| None` | |
| `d29_outage_estimated_duration` | `str \| None` | |
| `d30_nuclear_event_scale` | `str \| None` | |
| `d31_chemical_hazard_type` | `str \| None` | |
| `d32_biohazard_level` | `str \| None` | |
| `d33_biohazard_type` | `str \| None` | |
| `d34_explosive_hazard_type` | `str \| None` | |
| `d35_infection_type` | `str \| None` | |
| `d36_typhoon_category` | `str \| None` | |

`d4_vector_length_between_centre_of_main_ellipse_and_epicentre` は、主楕円の中心から震央までの距離が、主楕円の半長軸の何倍かを表します。

## EX Fields
| フィールド | 型 | 単位 |
|---|---|---|
| `ex1_target_area` | `str \| None` | |
| `ex1_target_area_ja` | `str \| None` | |
| `ex2_evacuate_direction_type` | `str \| None` | |
| `ex3_additional_ellipse_centre_latitude` | `float \| None` | 度 |
| `ex4_additional_ellipse_centre_longitude` | `float \| None` | 度 |
| `ex5_additional_ellipse_semi_major_axis` | `float \| None` | km |
| `ex6_additional_ellipse_semi_minor_axis` | `float \| None` | km |
| `ex7_additional_ellipse_azimuth` | `float \| None` | 度 |
| `ex8_target_area_list_type` | `str \| None` | |
| `ex9_target_area_list` | `list[str] \| None` | |
| `ex9_target_area_list_ja` | `list[str] \| None` | |

DCX のレポートには、ほかに `camf` と、`ignore_a12_to_a16`、`ignore_a17_to_a18`、`ignore_ex1`、`ignore_ex2_to_ex7`、`ignore_ex8_to_ex9` があります。
`camf` は、デコードする前の各項目の値です。
`ignore_a12_to_a16` は、そのメッセージで A12〜A16 が使われていないとき `True` です。ほかの `ignore_` で始まるフィールドも同じで、名前にある範囲の項目が使われていないとき `True` です。

## Example
次の例は、L-Alert をデコードします。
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
レポートのフィールドは、`get_params()` で辞書として取り出せます。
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
デコードする前のビットフィールドの値は、`report.camf` に入っています。
```python
>>> print(report.camf.get_params())
```
```python
{'sdmt': 0, 'sdm': 96, 'a1': 1, 'a2': 111, 'a3': 1, 'a4': 74, 'a5': 2, 'a6': 0, 'a7': 9421, 'a8': 2, 'a9': 1, 'a10': 0, 'a11': 773, 'a12': 45761, 'a13': 116395, 'a14': 13, 'a15': 11, 'a16': 48, 'a17': 0, 'a18': 0, 'ex1': 13104, 'ex2': 0, 'ex3': 0, 'ex4': 0, 'ex5': 0, 'ex6': 0, 'ex7': 0, 'ex8': 0, 'ex9': 7376896189632872448, 'ex10': 0, 'vn': 1, 'c1': 0, 'c2': 0, 'c3': 0, 'c4': 0}
```
