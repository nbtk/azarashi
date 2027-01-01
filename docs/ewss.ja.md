[azarashi](../README.ja.md) / [Reports](reports.ja.md) / EWSS

[English](ewss.md) | 日本語

# Galileo EWSS

EWSS（Emergency Warning Satellite Service）は、欧州の測位衛星 Galileo による警報配信サービスです。E1 信号で放送され、Galileo OS SIS ICD で規定されています。警報には、DCX と同じ [CAMF](camf.ja.md) フォーマットが使われています。レポートのクラスは `ewss.EmergencyWarning` です。

u-blox 受信機のストリームから受信するには、受信機の日付と時刻も必要です。設定方法は [Preparation](preparation.ja.md) を参照してください。

azarashi は、Galileo OS SIS ICD が定めるメッセージのレイアウトに対応しています。2026年12月1日に受信されたテスト放送は、これと異なるレイアウトでした。このようなメッセージでは、`LRC Mismatch` の AzarashiInvalidMessageError が送出されます。

**EWSS のサポートは実験的なもので、インタフェースは安定していません。** 引数やオプション、フィールドの名前と値、JSON のフォーマットは、予告なく変更することがあります。

## Fields

[共通フィールド](reports.ja.md#common-fields)のうち、以下は DCR や DCX と内容が異なります。

| フィールド | EWSS での内容 |
|---|---|
| `sentence` | 8ページ分の UBX-RXM-SFRBX フレームを連結したもの、または入力された `$GARLM` センテンスや16進数文字列 |
| `message` | 160ビットのメッセージ（20バイト） |
| `raw` | 122ビットの CAMF（16バイト） |
| `satellite_prn`、`satellite_svid` | Galileo の衛星番号（1〜36）。`$GARLM` センテンスまたは16進数文字列を入力した場合と、[Transmitter](network.ja.md#transmitter) から受信した場合は `None` |
| `nmea` | `$GARLM` センテンス |
| `satellite_id`、`preamble` | 常に `None`（みちびき専用の項目） |
| `message_type` | `'EWSS'` |

警報の内容を表すフィールドは [CAMF](camf.ja.md) を参照してください。EWSS では、A12 から A17 までのフィールドにも必ず値が入ります。

## Handling Warnings

`a1_message_type` が `Test` のメッセージは、ほかの値が実際の警報と同じでも、実際の警報ではありません。`a11_international_library_a_code` が `IC-A-30` のメッセージと、`camf.a10` が 0 で `a4_hazard_type` が `Test alert` のメッセージも同様です。JSON では、いずれも `is_test` が `true` になります。

警報の対象は、主楕円の範囲内で、かつ A2 の国・地域にいる人です。楕円が国境を越えている場合、国境の向こう側にいる人は対象になりません。

- 主楕円は A12〜A16 で表されます。C1〜C4 に値がある場合は、中心と軸の長さに C1〜C4 を、方位角に A16 を使用してください。
- [第二楕円](camf.ja.md#c-fields)に `IC-C-01` 以外の指示文がある場合は、A2 の国・地域のうち第二楕円の範囲内にいる人も対象になります。第二楕円の範囲だけにいる人は、A11 ではなく C10 の指示に従います。
- A2 の `EU Organisations`、`UN Organisations`、`International` は、場所を表す値ではありません。azarashi が対応していないコードでは、`a2_country_region_name` が `Undefined Country/Region (Code: 300)` のような文字列に、JSON の `issuer.country.state` が `unrecognized` になります。これらの場合は、楕円の範囲だけで判断してください。

更新や解除のメッセージでは、`report.camf` の `a2`、`a3`、`a4`、`a6`、`a7` が、対象の警報と同じ値になります。JSON の [`series`](json.ja.md#series) は、これらを連結した値です。発生日時が変わった場合は、別の値を持つ新しい警報が送信されます。指示文の `IC-A-31` と `IC-B-32` は、その地域の以前の警報を置き換えることを表します。

解除のメッセージが送信されないまま終わる警報もあります。`a8_hazard_duration` が `Unknown` 以外の場合は、発生日時から継続時間の上限が過ぎた時点で、警報が終わったものとして扱ってください。`Unknown` の場合は、終わるときに解除のメッセージが送信されます。その直後に同じメッセージを再び受信しても、新しい警報として扱わないでください。その後は、保存した値と発生日時を破棄してください。後の週の別の警報が、同じ5つの値になることがあります。

## Example

以下は、テスト用の警報をデコードする例です。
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
`get_params()` メソッドで、すべてのフィールドを辞書として取得できます。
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
デコード前のビットフィールドの値は `report.camf` に格納されています。
```python
>>> print(report.camf.get_params())
```
```python
{'a1': 0, 'a2': 108, 'a3': 4, 'a4': 71, 'a5': 1, 'a6': 0, 'a7': 2101, 'a8': 2, 'a9': 0, 'a10': 0, 'a11': 140, 'a12': 48935, 'a13': 68792, 'a14': 7, 'a15': 6, 'a16': 30, 'a17': 0, 'a18': 2432, 'c1': 0, 'c2': 4, 'c3': 6, 'c4': 0}
```
