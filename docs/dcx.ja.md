[azarashi](../README.ja.md) / [Reports](reports.ja.md) / DCX

[English](dcx.md) | 日本語

# DCX (MT44)
DCX は、気象庁以外の機関が発表するメッセージです。L1S の Message Type 44 で、仕様は IS-QZSS-DCX です。警報は、CAMF という共通の形式で書かれています。レポートのクラスは、発信元ごとに分かれます。

| 発信元 | クラス | 説明 |
|---|---|---|
| L-Alert | `dcx.LAlert` | 一般財団法人マルチメディア振興センターが発表します。 |
| J-Alert | `dcx.JAlert` | 消防庁と関係省庁が発表します。 |
| 地方公共団体からの情報 | `dcx.MTInfo` | 地方公共団体が発表します。 |
| 国外の機関からの情報 | `dcx.OutsideJapan` | 日本国外の機関が発表します。 |
| 空メッセージ | `dcx.NullMsg` | 警報を持ちません。入っているのは衛星指定マスクだけです。 |
| 上記以外 | `dcx.Unknown` | 発信元の種類がわからない、日本のメッセージです。正確にデコードできない可能性が高いので、無視してください。 |

どのクラスも `dcx.Base` を継承し、[すべてのレポートに共通のフィールド](reports.ja.md#common-fields)を持ちます。`dcx.NullMsg` 以外のクラスは `dcx.AlertBase` も継承し、次の節からの警報のフィールドを持ちます。

名前の先頭の `a1` や `c1` は、CAMF と DCX の仕様の項目の番号です。A1 から A10 までの項目は、どの警報にもあります。ほかの項目は、メッセージで使われていなければ `None` です。

## Message Type and Satellite Designation
| フィールド | 型 | 内容 |
|---|---|---|
| `dcx_message_type` | `str` | 発信元の種類。`L-Alert`、`J-Alert` など |
| `dcx_version` | `int` | メッセージの形式の版（Vn） |
| `satellite_designation_mask_type` | `str` | 衛星指定マスクの種類（SDMT） |
| `satellite_designation_mask` | `list[str]` | 衛星指定マスク（SDM）。衛星ごとの、日本向けか国外向けかの割り当て |

## A Fields
| フィールド | 型 | 内容 |
|---|---|---|
| `a1_message_type` | `str` | `Test`、`Alert`、`Update`、`All Clear` のどれか |
| `a2_country_region_name` | `str` | 警報を発表した国や地域 |
| `a3_provider_identifier` | `str` | 警報を発表した機関 |
| `a4_hazard_category` | `str` | 災害の分類。気象の `MET`、地球物理の `GEO` など |
| `a4_hazard_type` | `str` | 災害の種類 |
| `a4_hazard_definition` | `str` | 災害の説明 |
| `a5_severity` | `str` | 深刻さ |
| `a6_hazard_onset_week` | `str` | 災害の始まる週。受信した週か、その次の週 |
| `a7_hazard_onset_time_of_week` | `str` | 災害の始まる曜日と時刻 |
| `a6a7_hazard_onset_datetime` | `datetime \| None` | 災害の始まる日時。A6 と A7 から計算します。 |
| `a8_hazard_duration` | `str` | 災害の続く時間 |
| `a9_type_of_library` | `str` | 指示文のライブラリの種類。国際ライブラリか、国のライブラリ |
| `a10_library_version` | `str` | ライブラリの版 |
| `a11_international_library_code` | `str \| None` | 国際ライブラリの指示の識別子。List A と List B を `; ` でつないだもの |
| `a11_international_library` | `str \| None` | 国際ライブラリの指示文。List A と List B を空白でつないだもの |
| `a11_international_library_a_code` | `str \| None` | List A の識別子 |
| `a11_international_library_a` | `str \| None` | List A の指示文 |
| `a11_international_library_b_code` | `str \| None` | List B の識別子 |
| `a11_international_library_b` | `str \| None` | List B の指示文 |
| `a11_japanese_library` | `str \| None` | 日本のライブラリの指示文（英語） |
| `a11_japanese_library_ja` | `str \| None` | 日本のライブラリの指示文（日本語） |
| `a12_ellipse_centre_latitude` | `float \| None` | 主楕円の中心の緯度（度） |
| `a13_ellipse_centre_longitude` | `float \| None` | 主楕円の中心の経度（度） |
| `a14_ellipse_semi_major_axis` | `float \| None` | 主楕円の半長軸（km） |
| `a15_ellipse_semi_minor_axis` | `float \| None` | 主楕円の半短軸（km） |
| `a16_ellipse_azimuth` | `float \| None` | 主楕円の方位。東から北へ測った角度（度） |
| `a17_type_of_specific_settings` | `str \| None` | このあとに入っている詳細の種類。C か D のどのフィールドを使うかが決まります。 |

A11 は、災害のときに取るべき行動を伝える指示文です。国際ライブラリの指示文は、List A と List B から1つずつ選ばれます。日本のライブラリの指示文は1つです。

azarashi が対応しているのは、国際ライブラリの #1 と、日本のライブラリの #1 です。ほかのライブラリの A11 では、`a11_` で始まるフィールドはすべて `None` です。`str(report)` は、`A11 - Instruction: Unsupported library (A9: 0, A10: 1, A11: 97)` のように、受信した番号を表示します。

## C Fields
| フィールド | 型 | 内容 |
|---|---|---|
| `c1_refined_latitude_of_centre_of_main_ellipse` | `float \| None` | 主楕円の中心の、より細かい緯度（度） |
| `c2_refined_longitude_of_centre_of_main_ellipse` | `float \| None` | 主楕円の中心の、より細かい経度（度） |
| `c3_refined_length_of_semi_major_axis` | `float \| None` | 主楕円の、より細かい半長軸（km） |
| `c4_refined_length_of_semi_minor_axis` | `float \| None` | 主楕円の、より細かい半短軸（km） |
| `c5_latitude_of_centre_of_hazard` | `float \| None` | 災害の中心の緯度（度） |
| `c6_longitude_of_centre_of_hazard` | `float \| None` | 災害の中心の経度（度） |
| `c7_shift_of_second_ellipse_centre` | `int \| None` | 主楕円の中心から第二楕円の中心までの距離。主楕円の半長軸の何倍か |
| `c8_homothetic_factor_of_second_ellipse` | `float \| None` | 第二楕円の大きさ。軸の長さが主楕円の何倍か |
| `c9_bearing_angle_of_second_ellipse` | `float \| None` | 第二楕円の向き。主楕円の方位からの角度（度） |
| `c10_instruction_library_for_second_ellipse_code` | `str \| None` | 第二楕円の中にいる人への指示の識別子 |
| `c10_instruction_library_for_second_ellipse` | `str \| None` | 第二楕円の中にいる人への指示文 |

第二楕円は、主楕円をずらして、大きさと向きを変えたものです。`a16_ellipse_azimuth` に `c9_bearing_angle_of_second_ellipse` を足した角度が、第二楕円の方位です。主楕円の中心から見た、第二楕円の中心の方向も、同じ角度です。

C10 の指示文も、対応していない版では `None` です。`str(report)` は、`C10 - Instruction library for second ellipse: Unsupported library (A10: 1, C10: 7)` のように、受信した番号を表示します。

## D Fields
| フィールド | 型 | 内容 |
|---|---|---|
| `d1_magnitude_on_richter_scale` | `str \| None` | 地震のマグニチュード |
| `d2_seismic_coefficient` | `str \| None` | 震度階級 |
| `d3_azimuth_from_centre_of_main_ellipse_to_epicentre` | `float \| None` | 主楕円の中心から見た震央の方位（度） |
| `d4_vector_length_between_centre_of_main_ellipse_and_epicentre` | `float \| None` | 主楕円の中心から震央までの距離。主楕円の半長軸の何倍か |
| `d5_wave_height` | `str \| None` | 波の高さ |
| `d6_temperature_range` | `str \| None` | 気温 |
| `d7_hurricane_category` | `str \| None` | ハリケーンの階級 |
| `d8_wind_speed` | `str \| None` | 風速 |
| `d9_rainfall_amounts` | `str \| None` | 降水量 |
| `d10_damage_category` | `str \| None` | 被害の階級 |
| `d11_tornado_probability` | `str \| None` | 竜巻の確率 |
| `d12_hail_scale` | `str \| None` | ひょうの大きさの階級 |
| `d13_visibility` | `str \| None` | 視程 |
| `d14_snow_depth` | `str \| None` | 積雪の深さ |
| `d15_flood_severity` | `str \| None` | 洪水の深刻さ |
| `d16_lightning_intensity` | `str \| None` | 雷の強さ |
| `d17_fog_level` | `str \| None` | 霧の濃さ |
| `d18_drought_level` | `str \| None` | 干ばつの程度 |
| `d19_avalanche_warning_level` | `str \| None` | 雪崩の警戒レベル |
| `d20_ash_fall_amount_and_impact` | `str \| None` | 降灰の量と影響 |
| `d21_geomagnetic_scale` | `str \| None` | 磁気嵐の階級 |
| `d22_terrorism_threat_level` | `str \| None` | テロの脅威レベル |
| `d23_fire_risk_level` | `str \| None` | 火災の危険度 |
| `d24_water_quality` | `str \| None` | 水質 |
| `d25_uv_index` | `str \| None` | 紫外線の指数（UV インデックス） |
| `d26_number_of_cases_per_100000_inhabitants` | `str \| None` | 人口10万人あたりの患者数 |
| `d27_noise_range` | `str \| None` | 騒音 |
| `d28_air_quality_index` | `str \| None` | 大気質の指数 |
| `d29_outage_estimated_duration` | `str \| None` | 停電などが続く見込みの時間 |
| `d30_nuclear_event_scale` | `str \| None` | 原子力事故の階級 |
| `d31_chemical_hazard_type` | `str \| None` | 化学物質の危険の種類 |
| `d32_biohazard_level` | `str \| None` | 生物災害の危険度 |
| `d33_biohazard_type` | `str \| None` | 生物災害の種類 |
| `d34_explosive_hazard_type` | `str \| None` | 爆発物の危険の種類 |
| `d35_infection_type` | `str \| None` | 感染症の種類 |
| `d36_typhoon_category` | `str \| None` | 台風の階級 |

D の項目は、災害の種類によって、使われるものが違います。

## EX Fields
| フィールド | 型 | 内容 |
|---|---|---|
| `ex1_target_area` | `str \| None` | 対象の地域（英語） |
| `ex1_target_area_ja` | `str \| None` | 対象の地域（日本語） |
| `ex2_evacuate_direction_type` | `str \| None` | 追加楕円から離れるか、追加楕円へ向かうか |
| `ex3_additional_ellipse_centre_latitude` | `float \| None` | 追加楕円の中心の緯度（度） |
| `ex4_additional_ellipse_centre_longitude` | `float \| None` | 追加楕円の中心の経度（度） |
| `ex5_additional_ellipse_semi_major_axis` | `float \| None` | 追加楕円の半長軸（km） |
| `ex6_additional_ellipse_semi_minor_axis` | `float \| None` | 追加楕円の半短軸（km） |
| `ex7_additional_ellipse_azimuth` | `float \| None` | 追加楕円の方位。東から北へ測った角度（度） |
| `ex8_target_area_list_type` | `str \| None` | 一覧の種類。都道府県か、市町村 |
| `ex9_target_area_list` | `list[str] \| None` | 対象の地域の一覧（英語） |
| `ex9_target_area_list_ja` | `list[str] \| None` | 対象の地域の一覧（日本語） |

## Undecoded Values
`camf` には、デコードする前の各項目の値が入っています。

`ignore_a12_to_a16`、`ignore_a17_to_a18`、`ignore_ex1`、`ignore_ex2_to_ex7`、`ignore_ex8_to_ex9` は、名前にある範囲の項目がメッセージで使われていないとき、`True` です。

## Example
次の例は、L-Alert のメッセージをデコードして、文章で表示します。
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
`get_params()` は、すべてのフィールドを辞書で返します。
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
