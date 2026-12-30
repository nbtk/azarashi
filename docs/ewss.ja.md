[azarashi](../README.ja.md) / [Reports](reports.ja.md) / EWSS

[English](ewss.md) | 日本語

# Galileo EWSS

EWSS（Emergency Warning Satellite Service）は、欧州の測位衛星 Galileo が警報を送信するサービスです。2026年12月の時点で、正式なサービスはまだ始まっていません。警報は、DCX と共通の [CAMF](camf.ja.md) という形式で書かれています。レポートのクラスは `ewss.EmergencyWarning` だけです。

**EWSS への対応は実験的なもので、インタフェースは安定していません。** 引数とオプション、フィールドの名前や値、JSON の形式を、どの版でも変えることがあります。

azarashi は、2026年12月に公開された Galileo OS SIS ICD Issue 2.3 に対応しています。2026年12月1日までの試験放送のメッセージは、配置がこの仕様と違うので、デコードできません。`LRC Mismatch` のエラーになります。

## Receiving

u-blox の受信機で受信します。受信機には、次の3つを設定してください。設定の例は [Preparation](preparation.ja.md) にあります。

- Galileo の E1 信号を受信します。日本でも受信できます。
- UBX-RXM-SFRBX フレームを出力します。
- 日付と時刻を出力します。NMEA の RMC センテンスか、UBX-NAV-PVT フレームを、同じポートに出力してください。

azarashi コマンドでは、`--ewss` を指定します。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 38400 --ewss
```
プログラムでは、`decode_stream()` に `ignore_ewss=False` を指定します。
```python
azarashi.decode_stream(stream, 'ublox', callback=print, ignore_ewss=False)
```
コマンドでは DCR と DCX も、プログラムでは DCR も一緒に受け取ります。EWSS だけを受け取るときは、コマンドでは `-r -x` を、プログラムでは `ignore_dcr=True` を加えてください。

## Pages

1つのメッセージは、同じ衛星が2秒ごとに送る8つのページに分かれて届きます。全部を受信するのに16秒かかります。azarashi は、衛星ごとにページを集め、8つ揃うとレポートにします。ページが1つでも欠けたメッセージは捨てます。

ページが欠けていないかは、ページに入っている航法データと、受信機が出力する時刻で確かめます。次のエラーが出たときは、受信機の設定を見直してください。

- `The Frames are not Eight Pages in a Row`: ページが欠けました。何度も出るときは、受信機が出力するデータの量に対して、ボーレートが低すぎることがあります。
- `No Time from the Receiver`: 受信機が日付と時刻を出力していません。

## GARLM Sentences

レポートの `nmea` には、メッセージを NMEA の `$GARLM` センテンスにしたものが入ります。保存しておけば、あとからデコードできます。
```shell
$ echo '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07' | azarashi nmea --ewss
```
`$GARLM` は、本来は捜索救助の返信メッセージのセンテンスです。捜索救助のメッセージは、コマンドと `decode_stream()` では読み飛ばし、`decode()` では AzarashiInvalidMessageError になります。

`$GARLM` には衛星の番号がありません。`$GARLM` から作ったレポートでは、`satellite_prn` と `satellite_svid` は `None` です。

## Fields

[すべてのレポートに共通のフィールド](reports.ja.md#common-fields)のうち、DCR や DCX と違うものは次のとおりです。

| フィールド | EWSS での値 |
|---|---|
| `sentence` | 8つのページの UBX-RXM-SFRBX フレームをつないだもの。または、受け取った `$GARLM` センテンス |
| `message` | メッセージの160ビットを入れた20バイト |
| `raw` | CAMF の122ビットを入れた16バイト。どの衛星から届いても同じ値です。 |
| `satellite_prn`, `satellite_svid` | Galileo の衛星の番号。1から36です。 |
| `nmea` | azarashi が作った `$GARLM` センテンス |
| `satellite_id`, `preamble` | `None`。みちびきだけの項目です。 |
| `message_type` | `'EWSS'` |

`sentence` に入っている8つのフレームは、`azarashi.decode(report.sentence, 'ublox')` でもう一度デコードできます。

警報のフィールドは、[CAMF](camf.ja.md) にあります。A12 から A17 までのフィールドにも、必ず値が入ります。

## Example

次の例は、試験の警報のメッセージをデコードして、文章で表示します。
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
`get_params()` は、すべてのフィールドを辞書で返します。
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
デコードする前のビットフィールドの値は、`report.camf` に入っています。
```python
>>> print(report.camf.get_params())
```
```python
{'a1': 0, 'a2': 108, 'a3': 4, 'a4': 71, 'a5': 1, 'a6': 0, 'a7': 2101, 'a8': 2, 'a9': 0, 'a10': 0, 'a11': 140, 'a12': 48935, 'a13': 68792, 'a14': 7, 'a15': 6, 'a16': 30, 'a17': 0, 'a18': 2432, 'c1': 0, 'c2': 4, 'c3': 6, 'c4': 0}
```
