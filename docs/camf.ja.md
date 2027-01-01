[azarashi](../README.ja.md) / [Reports](reports.ja.md) / CAMF

[English](camf.md) | 日本語

# CAMF

CAMF（Common Alert Message Format）は、[DCX](dcx.ja.md) と [EWSS](ewss.ja.md) で使われている共通の警報フォーマットです。ここでは、DCX（`dcx.AlertBase`）と EWSS（`ewss.EmergencyWarning`）のレポートに共通するフィールドについて説明します。

`a1` や `c1` などのプレフィックスは、CAMF の仕様書の項目番号です。A1 から A10 までのフィールドには、`a6a7_hazard_onset_datetime` を除き、必ず値が入ります。それ以外のフィールドは、メッセージで使用されていない場合 `None` になります。

## A Fields

| フィールド | 型 | 内容 |
|---|---|---|
| `a1_message_type` | `str` | メッセージの種別（`Test`、`Alert`、`Update`、`All Clear` のいずれか） |
| `a2_country_region_name` | `str` | 発信元の国・地域 |
| `a3_provider_identifier` | `str` | 発信元の機関 |
| `a4_hazard_category` | `str` | 災害のカテゴリー（気象は `MET`、地球物理は `GEO` など） |
| `a4_hazard_type` | `str` | 災害の種類 |
| `a4_hazard_definition` | `str` | 災害の定義 |
| `a5_severity` | `str` | 深刻度 |
| `a6_hazard_onset_week` | `str` | 災害が発生する週（今週または翌週） |
| `a7_hazard_onset_time_of_week` | `str` | 災害が発生する曜日と時刻 |
| `a6a7_hazard_onset_datetime` | `datetime \| None` | 災害の発生日時。A6 と A7 から計算した値です。日時の指定がない場合は `None` になります。 |
| `a8_hazard_duration` | `str` | 災害の継続時間 |
| `a9_type_of_library` | `str` | 指示文ライブラリの種類（国際ライブラリまたは国別ライブラリ） |
| `a10_library_version` | `str` | ライブラリのバージョン |
| `a11_international_library_code` | `str \| None` | 国際ライブラリの指示文の識別子（List A と List B を `; ` で連結したもの） |
| `a11_international_library` | `str \| None` | 国際ライブラリの指示文（List A と List B をスペースで連結したもの） |
| `a11_international_library_a_code` | `str \| None` | List A の識別子 |
| `a11_international_library_a` | `str \| None` | List A の指示文 |
| `a11_international_library_b_code` | `str \| None` | List B の識別子 |
| `a11_international_library_b` | `str \| None` | List B の指示文 |
| `a11_japanese_library` | `str \| None` | 日本のライブラリの指示文（英語） |
| `a11_japanese_library_ja` | `str \| None` | 日本のライブラリの指示文（日本語） |
| `a12_ellipse_centre_latitude` | `float \| None` | 主楕円の中心の緯度（度） |
| `a13_ellipse_centre_longitude` | `float \| None` | 主楕円の中心の経度（度） |
| `a14_ellipse_semi_major_axis` | `float \| None` | 主楕円の長半径（km） |
| `a15_ellipse_semi_minor_axis` | `float \| None` | 主楕円の短半径（km） |
| `a16_ellipse_azimuth` | `float \| None` | 主楕円の方位角（度）。東を0度として反時計回り |
| `a17_type_of_specific_settings` | `str \| None` | 追加情報の種類。C と D のどのフィールドが使用されるかを示します。 |

`a6a7_hazard_onset_datetime` は、受信した週を基準に計算した値です。A6 には「今週」か「翌週」かの情報しかなく、同じ警報は同じ A6 と A7 のまま繰り返し送信されます。EWSS では、更新や解除のメッセージの A6 と A7 も同じ値です。そのため、週をまたいで受信すると、最初の警報より1週間以上あとの日時になることがあります。警報が終わるまでは、A6 と A7 が同じ間、最初に受信したレポートの日時を使ってください。週が変わってから初めて受信した警報も、同じように遅い日時になります。この日時を待たずに警報を表示してください。DCX では、解除のメッセージの A7 が元の警報と異なることがあります。

A12 から A16 は主楕円を表します。

A11 は、災害時に取るべき行動を示す指示文です。国際ライブラリでは List A と List B からそれぞれ1つ、日本のライブラリでは1つの指示文が選択されます。国際ライブラリで指示がない場合、識別子は `IC-A-01` または `IC-B-01`、指示文は空文字列になります。List A と List B の両方に指示がない場合は、`a11_international_library` も空文字列になります。

国際ライブラリの #1 と日本のライブラリの #1 に対応しています。未対応のライブラリの場合、`a11_` で始まるフィールドはすべて `None` になり、`str(report)` は `A11 - Instruction: Unsupported library (A9: 0, A10: 1, A11: 97)` のように受信したコードを表示します。A10 は CAMF のほかのコード表にも共通のバージョンです。そのため、#1 以外の場合は、災害の種類などの名称も正しくないことがあります。

## C Fields

| フィールド | 型 | 内容 |
|---|---|---|
| `c1_refined_latitude_of_centre_of_main_ellipse` | `float \| None` | 主楕円の中心の緯度（度）。A12 より高精度 |
| `c2_refined_longitude_of_centre_of_main_ellipse` | `float \| None` | 主楕円の中心の経度（度）。A13 より高精度 |
| `c3_refined_length_of_semi_major_axis` | `float \| None` | 主楕円の長半径（km）。A14 より高精度 |
| `c4_refined_length_of_semi_minor_axis` | `float \| None` | 主楕円の短半径（km）。A15 より高精度 |
| `c5_latitude_of_centre_of_hazard` | `float \| None` | 災害の中心の緯度（度） |
| `c6_longitude_of_centre_of_hazard` | `float \| None` | 災害の中心の経度（度）。±180 度を超えることがあります。184.8 は西経 175.2 度です。 |
| `c7_shift_of_second_ellipse_centre` | `int \| None` | 主楕円の中心から第二楕円の中心までの距離（主楕円の長半径に対する倍率） |
| `c8_homothetic_factor_of_second_ellipse` | `float \| None` | 第二楕円の拡大率（主楕円の軸の長さに対する倍率） |
| `c9_bearing_angle_of_second_ellipse` | `float \| None` | 第二楕円の回転角（度）。主楕円の方位角からの相対値 |
| `c10_instruction_library_for_second_ellipse_code` | `str \| None` | 第二楕円の範囲にいる人への指示文の識別子 |
| `c10_instruction_library_for_second_ellipse` | `str \| None` | 第二楕円の範囲にいる人への指示文 |

第二楕円は、主楕円を移動、拡大・縮小、回転させたものです。方位角は `a16_ellipse_azimuth` と `c9_bearing_angle_of_second_ellipse` の和になります。主楕円の中心から第二楕円の中心への方向も、この角度と一致します。

第二楕円の意味は2通りあります。C10 が `IC-C-01`（指示なし）の場合、第二楕円は避難先となる安全な場所を表します。`IC-A-03` の指示文にある "the area plotted in yellow" は、この場所のことです。C10 がそれ以外の場合、第二楕円は災害の周辺の地域を表し、C10 はそこにいる人への指示文です。両方の楕円の範囲にいる人は、A11 の指示に従います。

C10 の指示文も、未対応のバージョンでは `None` になります。`str(report)` は `C10 - Instruction library for second ellipse: Unsupported library (A10: 1, C10: 7)` のように受信したコードを表示します。

## D Fields

| フィールド | 型 | 内容 |
|---|---|---|
| `d1_magnitude_on_richter_scale` | `str \| None` | 地震のマグニチュード |
| `d2_seismic_coefficient` | `str \| None` | 震度階級 |
| `d3_azimuth_from_centre_of_main_ellipse_to_epicentre` | `float \| None` | 主楕円の中心から見た震央の方位（度）。どの方向を0度とするかは、仕様書に記載がありません。 |
| `d4_vector_length_between_centre_of_main_ellipse_and_epicentre` | `float \| None` | 主楕円の中心から震央までの距離（主楕円の長半径に対する倍率） |
| `d5_wave_height` | `str \| None` | 波の高さ |
| `d6_temperature_range` | `str \| None` | 気温 |
| `d7_hurricane_category` | `str \| None` | ハリケーンのカテゴリー |
| `d8_wind_speed` | `str \| None` | 風速 |
| `d9_rainfall_amounts` | `str \| None` | 降水量 |
| `d10_damage_category` | `str \| None` | 被害のカテゴリー |
| `d11_tornado_probability` | `str \| None` | 竜巻の発生確率 |
| `d12_hail_scale` | `str \| None` | ひょうの大きさ |
| `d13_visibility` | `str \| None` | 視程 |
| `d14_snow_depth` | `str \| None` | 積雪深 |
| `d15_flood_severity` | `str \| None` | 洪水の深刻度 |
| `d16_lightning_intensity` | `str \| None` | 雷の強さ |
| `d17_fog_level` | `str \| None` | 霧の濃さ |
| `d18_drought_level` | `str \| None` | 干ばつのレベル |
| `d19_avalanche_warning_level` | `str \| None` | 雪崩の警戒レベル |
| `d20_ash_fall_amount_and_impact` | `str \| None` | 降灰の量と影響 |
| `d21_geomagnetic_scale` | `str \| None` | 磁気嵐の規模 |
| `d22_terrorism_threat_level` | `str \| None` | テロの脅威レベル |
| `d23_fire_risk_level` | `str \| None` | 火災の危険度 |
| `d24_water_quality` | `str \| None` | 水質 |
| `d25_uv_index` | `str \| None` | UV インデックス |
| `d26_number_of_cases_per_100000_inhabitants` | `str \| None` | 人口10万人あたりの患者数 |
| `d27_noise_range` | `str \| None` | 騒音 |
| `d28_air_quality_index` | `str \| None` | 大気質指数 |
| `d29_outage_estimated_duration` | `str \| None` | 停電などの推定継続時間 |
| `d30_nuclear_event_scale` | `str \| None` | 原子力事象の評価尺度 |
| `d31_chemical_hazard_type` | `str \| None` | 化学災害の種類 |
| `d32_biohazard_level` | `str \| None` | バイオハザードのレベル |
| `d33_biohazard_type` | `str \| None` | バイオハザードの種類 |
| `d34_explosive_hazard_type` | `str \| None` | 爆発物の種類 |
| `d35_infection_type` | `str \| None` | 感染症の種類 |
| `d36_typhoon_category` | `str \| None` | 台風のカテゴリー |

D のどのフィールドが使用されるかは、災害の種類によって異なります。

## Undecoded Values

デコード前のビットフィールドの値は `report.camf` に格納されています。`report.camf.get_params()` で辞書として取得できます。コードの意味は[コード表](json.ja.md#code-tables)を参照してください。
