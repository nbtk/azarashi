[azarashi](../README.ja.md) / [Reports](reports.ja.md) / DCX

[English](dcx.md) | 日本語

# DCX (MT44)

DCX は、気象庁以外の機関が発表する情報です。L1S の Message Type 44 で放送され、IS-QZSS-DCX で規定されています。警報には、EWSS と同じ [CAMF](camf.ja.md) フォーマットが使われています。レポートのクラスは発信元ごとに異なります。

| 発信元 | クラス | 説明 |
|---|---|---|
| L-Alert | `dcx.LAlert` | 一般財団法人マルチメディア振興センターから配信される情報 |
| J-Alert | `dcx.JAlert` | 消防庁と関係省庁から配信される情報 |
| 地方公共団体からの情報 | `dcx.MTInfo` | 地方公共団体から配信される情報 |
| 国外の機関からの情報 | `dcx.OutsideJapan` | 日本国外の機関から配信される情報 |
| 空メッセージ | `dcx.NullMsg` | CAMF フィールドが空のメッセージ。衛星指定マスクのみが含まれます。 |
| 上記以外 | `dcx.Unknown` | 日本の、上記のいずれでもない発信元から配信されたメッセージ |

すべてのクラスは `dcx.Base` を継承し、[共通フィールド](reports.ja.md#common-fields)を持ちます。`dcx.NullMsg` 以外のクラスは `dcx.AlertBase` も継承し、[CAMF](camf.ja.md) のフィールドと、DCX 独自の [EX Fields](#ex-fields) を持ちます。

## Message Type and Satellite Designation

| フィールド | 型 | 内容 |
|---|---|---|
| `dcx_message_type` | `str` | 発信元の種類（`L-Alert`、`J-Alert` など） |
| `dcx_version` | `int` | メッセージフォーマットのバージョン（Vn）。`dcx.NullMsg` にはありません。 |
| `satellite_designation_mask_type` | `str` | 衛星指定マスクの種類（SDMT） |
| `satellite_designation_mask` | `list[str]` | 衛星指定マスク（SDM）。SDMT が 0 の場合は日本向けか国外向けか、1 の場合は送信中か停止中かを、衛星ごとに示します。 |

## EX Fields

CAMF に含まれない、DCX 独自のフィールドです。メッセージで使用されていない場合は `None` になります。

| フィールド | 型 | 内容 |
|---|---|---|
| `ex1_target_area` | `str \| None` | 対象地域（英語） |
| `ex1_target_area_ja` | `str \| None` | 対象地域（日本語） |
| `ex2_evacuate_direction_type` | `str \| None` | 避難方向（追加楕円から離れる、または追加楕円へ向かう） |
| `ex3_additional_ellipse_centre_latitude` | `float \| None` | 追加楕円の中心の緯度（度） |
| `ex4_additional_ellipse_centre_longitude` | `float \| None` | 追加楕円の中心の経度（度） |
| `ex5_additional_ellipse_semi_major_axis` | `float \| None` | 追加楕円の長半径（km） |
| `ex6_additional_ellipse_semi_minor_axis` | `float \| None` | 追加楕円の短半径（km） |
| `ex7_additional_ellipse_azimuth` | `float \| None` | 追加楕円の方位角（度）。東を0度として反時計回り |
| `ex8_target_area_list_type` | `str \| None` | 対象地域リストの種類（都道府県または市町村） |
| `ex9_target_area_list` | `list[str] \| None` | 対象地域のリスト（英語） |
| `ex9_target_area_list_ja` | `list[str] \| None` | 対象地域のリスト（日本語） |

## Unused Items

`ignore_a12_to_a16`、`ignore_a17_to_a18`、`ignore_ex1`、`ignore_ex2_to_ex7`、`ignore_ex8_to_ex9` は、対応するフィールドがメッセージで使用されていないとき `True` になります。ただし、`ignore_a17_to_a18` と `ignore_ex1` は、対応するフィールドが使用されていなくても `False` になることがあります。そのとき、`a17_type_of_specific_settings` または `ex1_target_area` は `None` です。

## Handling Warnings

- `is_test` が `True` のメッセージは、実際の警報ではありません。`a1_message_type` が `Alert` でも、指示文や災害の種類がテストであることを示している場合があるため、`a1_message_type` だけでは判断できません。
- L-Alert と地方公共団体からの情報に主楕円（A12〜A16）がある場合、警報の対象は楕円の範囲にいる人です。`ex1_target_area` は、主楕円がない場合にのみ対象地域を表します。
- 国外の機関からの警報の対象は、主楕円の範囲内で、かつ A2 の国・地域にいる人です。更新や解除のメッセージがどの警報に対するものかを示すフィールドはありません。
- J-Alert は、指示文（`camf.a11`）が 129、130、131、135 のいずれかの Alert によって終わります。これらの指示文は、避難の呼びかけを解除するものです。誤報の場合は、All Clear のメッセージによって終わります。`action` は、どちらの場合も `all_clear` です。
- 発生日時から `a8_hazard_duration` の継続時間の上限が過ぎた時点で、解除のメッセージを受信していなくても、警報は終わりです。`Unknown` の場合は、解除のメッセージを待ってください。解除のメッセージを受信しなくても、L-Alert と地方公共団体からの警報は、最後に受信してから1週間が過ぎた時点で終わりです。J-Alert と国外の機関からの警報については、仕様書に期限の定めがありません。期限を決めてください。
- 追加楕円（EX2〜EX7）も避難の指示です。A11 の指示文と合わせて使用してください。A11 の指示文がなく、追加楕円だけが含まれるメッセージもあります。
- L-Alert と地方公共団体からの情報で、更新や解除のメッセージがどの警報に対するものかを調べるには、`report.camf` の `a2`、`a3`、`a4`、`ex1` を比較してください。J-Alert では、`a2`、`a3`、`a4` を比較し、終わりを伝えるメッセージに含まれる地域だけで終わったものとして扱ってください。JSON の [`series`](json.ja.md#series) は、これらを連結した値です。

## Example

以下は、L-Alert をデコードする例です。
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
`get_params()` メソッドで、すべてのフィールドを辞書として取得できます。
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
デコード前のビットフィールドの値は `report.camf` に格納されています。
```python
>>> print(report.camf.get_params())
```
```python
{'sdmt': 0, 'sdm': 96, 'a1': 1, 'a2': 111, 'a3': 1, 'a4': 74, 'a5': 2, 'a6': 0, 'a7': 9421, 'a8': 2, 'a9': 1, 'a10': 0, 'a11': 773, 'a12': 45761, 'a13': 116395, 'a14': 13, 'a15': 11, 'a16': 48, 'a17': 0, 'a18': 0, 'ex1': 13104, 'ex2': 0, 'ex3': 0, 'ex4': 0, 'ex5': 0, 'ex6': 0, 'ex7': 0, 'ex8': 0, 'ex9': 7376896189632872448, 'ex10': 0, 'vn': 1, 'c1': 0, 'c2': 0, 'c3': 0, 'c4': 0}
```

対象地域をコードで判定するには、[`to_json_dict()`](json.ja.md#areas) の `areas` を使用します。都道府県のコードは2桁、市区町村のコードは5桁で、市区町村のコードの先頭2桁は都道府県のコードです。以下は、J-Alert の対象地域に東京都（13）が含まれるかを調べる例です。東京都の市区町村だけが対象の場合も `True` になります。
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
