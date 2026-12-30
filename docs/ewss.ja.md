[azarashi](../README.ja.md) / [Reports](reports.ja.md) / EWSS

[English](ewss.md) | 日本語

# Galileo EWSS

EWSS（Emergency Warning Satellite Service）は、欧州の測位衛星 Galileo による警報配信サービスです。2026年12月時点では、まだ正式に開始されていません。警報には、DCX と同じ [CAMF](camf.ja.md) フォーマットが使われています。レポートのクラスは `ewss.EmergencyWarning` です。

**EWSS のサポートは実験的なもので、インタフェースは安定していません。** 引数やオプション、フィールドの名前と値、JSON のフォーマットは、予告なく変更することがあります。

2026年12月に公開された Galileo OS SIS ICD Issue 2.3 に対応しています。2026年12月1日まで行われていた試験放送はメッセージの構造が異なるため、デコードできません。`LRC Mismatch` エラーになります。

## Receiving

u-blox の受信機が必要です。受信機を以下のように設定してください。設定例は [Preparation](preparation.ja.md) にあります。

- Galileo の E1 信号の受信を有効にします。日本でも受信できます。
- UBX-RXM-SFRBX の出力を有効にします。
- 日付と時刻の出力を有効にします。NMEA の RMC センテンスまたは UBX-NAV-PVT を、同じポートに出力してください。

コマンドでは `--ewss` オプションを指定します。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 38400 --ewss
```
プログラムでは `decode_stream()` に `ignore_ewss=False` を指定します。
```python
azarashi.decode_stream(stream, 'ublox', callback=print, ignore_ewss=False)
```
上の例では、EWSS 以外のメッセージも出力されます（コマンドでは DCR と DCX、プログラムでは DCR）。EWSS だけを出力する場合は、コマンドでは `-r -x` を、プログラムでは `ignore_dcr=True` を追加してください。

## Pages

1つのメッセージは8つのページに分割され、同じ衛星から2秒間隔で送信されます。すべて受信するには16秒かかります。azarashi は衛星ごとにページを集め、8ページそろった時点でデコードします。1ページでも欠落すると、そのメッセージは破棄されます。

ページの欠落は、ページに含まれる航法データと、受信機が出力する時刻から検出します。以下のエラーが発生する場合は、受信機の設定を確認してください。

- `The Frames are not Eight Pages in a Row`: ページが欠落しています。頻発する場合は、データ量に対してボーレートが不足している可能性があります。
- `No Time from the Receiver`: 受信機から日付と時刻が出力されていません。

## GARLM Sentences

レポートの `nmea` には、メッセージを NMEA の `$GARLM` センテンスに変換したものが格納されます。保存しておけば、あとからデコードできます。
```shell
$ echo '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07' | azarashi nmea --ewss
```
`$GARLM` は本来、捜索救助サービスのリターンリンクメッセージに使われるセンテンスです。捜索救助のメッセージには対応していません。コマンドと `decode_stream()` ではスキップされ、`decode()` では AzarashiInvalidMessageError が送出されます。

`$GARLM` には衛星の情報が含まれないため、`$GARLM` をデコードしたレポートでは `satellite_prn` と `satellite_svid` が `None` になります。

## Fields

[共通フィールド](reports.ja.md#common-fields)のうち、以下は DCR や DCX と内容が異なります。

| フィールド | EWSS での内容 |
|---|---|
| `sentence` | 8ページ分の UBX-RXM-SFRBX フレームを連結したもの、または入力された `$GARLM` センテンス |
| `message` | 160ビットのメッセージ（20バイト） |
| `raw` | 122ビットの CAMF（16バイト）。どの衛星から受信しても同じ値になります。 |
| `satellite_prn`, `satellite_svid` | Galileo の衛星番号（1〜36） |
| `nmea` | `$GARLM` センテンス |
| `satellite_id`, `preamble` | 常に `None`（みちびき専用の項目） |
| `message_type` | `'EWSS'` |

`sentence` に格納されている8フレームは、`azarashi.decode(report.sentence, 'ublox')` で再度デコードできます。

警報の内容を表すフィールドは [CAMF](camf.ja.md) を参照してください。EWSS では、A12 から A17 までのフィールドにも必ず値が入ります。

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
