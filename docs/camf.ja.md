[azarashi](../README.ja.md) / [Reports](reports.ja.md) / CAMF

[English](camf.md) | 日本語

# CAMF

CAMF（Common Alert Message Format）は、[DCX](dcx.ja.md) と [EWSS](ewss.ja.md) に共通の、警報の形式です。この文書は、DCX の警報（`dcx.AlertBase`）と EWSS の警報（`ewss.EmergencyWarning`）が共通に持つフィールドを説明します。

名前の先頭の `a1` や `c1` は、CAMF の仕様の項目の番号です。A1 から A10 までのフィールドには、`a6a7_hazard_onset_datetime` を除いて、必ず値が入ります。ほかのフィールドは、メッセージで使われていなければ `None` です。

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
| `a6a7_hazard_onset_datetime` | `datetime \| None` | 災害の始まる日時。A6 と A7 から計算します。始まる日時のない警報では `None` です。 |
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

災害の始まる日時（`a6a7_hazard_onset_datetime`）は、最初に届いた警報の値を使ってください。週をまたいで届いた更新や解除では、1週間以上遅い日時になることがあります。メッセージには「その週」か「次の週」かしか入っておらず、更新や解除でも変わらないからです。

A12 から A16 は、警報の対象の範囲を表す楕円です。この文書では、主楕円と呼びます。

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

## Undecoded Values

`report.camf` には、デコードする前の各項目の値が入っています。`report.camf.get_params()` で、辞書として取り出せます。
