[azarashi](../README.ja.md) / [Reports](reports.ja.md) / DCR

[English](dcr.md) | 日本語

# DCR (MT43)

DCR は、気象庁が発表する防災気象情報です。L1S の Message Type 43 で、仕様は IS-QZSS-DCR です。レポートのクラスは、災害種別ごとに分かれます。

| `disaster_category_no` | 災害種別 | クラス |
|---|---|---|
| 1 | 緊急地震速報 | `dcr.EarthquakeEarlyWarning` |
| 2 | 震源 | `dcr.Hypocenter` |
| 3 | 震度 | `dcr.SeismicIntensity` |
| 4 | 南海トラフ地震 | `dcr.NankaiTroughEarthquake` |
| 5 | 津波 | `dcr.Tsunami` |
| 6 | 北西太平洋津波 | `dcr.NorthwestPacificTsunami` |
| 8 | 火山 | `dcr.Volcano` |
| 9 | 降灰 | `dcr.AshFall` |
| 10 | 気象 | `dcr.Weather` |
| 11 | 洪水 | `dcr.Flood` |
| 12 | 台風 | `dcr.Typhoon` |
| 14 | 海上 | `dcr.Marine` |

どのクラスも `dcr.Base` を継承しています。[すべてのレポートに共通のフィールド](reports.ja.md#common-fields)のほかに、次のフィールドがあります。

| フィールド | 型 | 内容 |
|---|---|---|
| `version` | `int` | メッセージの形式の版（Vn） |
| `report_classification` | `str` | 通報区分。`最優先`、`優先`、`通常`、`訓練/試験` のどれか |
| `report_classification_en` | `str` | |
| `report_classification_no` | `int` | |
| `disaster_category` | `str` | 災害種別 |
| `disaster_category_en` | `str` | |
| `disaster_category_no` | `int` | |
| `report_time` | `datetime` | 発表時刻 |
| `information_type` | `str` | 情報形態。`発表`、`訂正`、`取消` のどれか |
| `information_type_en` | `str` | |
| `information_type_no` | `int` | |

これより下の節には、クラスごとのフィールドを載せています。

- 内容が空の行は、すぐ上の項目を別の形で表したものです。名前の末尾の `_raw`、`_en`、`_no` の意味は [Reports](reports.ja.md#reading-fields) にあります。
- 地域ごとの値を持つフィールドはリストです。地域、警報の種類、高さなどのリストは、同じ位置の要素どうしが1組です。

## dcr.EarthquakeEarlyWarning

緊急地震速報のレポートです。

| フィールド | 型 | 内容 |
|---|---|---|
| `long_period_ground_motion_lower_limit` | `str \| None` | 予想される長周期地震動階級の下限。発表されていなければ `None` |
| `long_period_ground_motion_lower_limit_raw` | `int` | |
| `long_period_ground_motion_upper_limit` | `str \| None` | 予想される長周期地震動階級の上限。発表されていなければ `None` |
| `long_period_ground_motion_upper_limit_raw` | `int` | |
| `notifications_on_disaster_prevention` | `list[str]` | 防災事項。取るべき行動などを伝える文 |
| `notifications_on_disaster_prevention_raw` | `list[int]` | |
| `occurrence_time_of_earthquake` | `datetime \| None` | 地震発生時刻 |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` | |
| `depth_of_hypocenter` | `str` | 震源の深さ |
| `depth_of_hypocenter_raw` | `int` | |
| `magnitude` | `str` | マグニチュード |
| `magnitude_raw` | `int` | |
| `assumptive` | `bool` | 仮定震源要素かどうか。`True` のとき、深さとマグニチュードは仮の値です。 |
| `seismic_epicenter` | `str` | 震央地名 |
| `seismic_epicenter_raw` | `int` | |
| `seismic_intensity_lower_limit` | `str` | 予想される震度の下限 |
| `seismic_intensity_lower_limit_raw` | `int` | |
| `seismic_intensity_upper_limit` | `str` | 予想される震度の上限 |
| `seismic_intensity_upper_limit_raw` | `int` | |
| `eew_forecast_regions` | `list[str]` | 対象の都道府県と地方 |
| `eew_forecast_regions_raw` | `list[int]` | |

## dcr.Hypocenter

震源の情報のレポートです。

| フィールド | 型 | 内容 |
|---|---|---|
| `notifications_on_disaster_prevention` | `list[str]` | 防災事項。取るべき行動などを伝える文 |
| `notifications_on_disaster_prevention_raw` | `list[int]` | |
| `occurrence_time_of_earthquake` | `datetime \| None` | 地震発生時刻 |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` | |
| `depth_of_hypocenter` | `str` | 震源の深さ |
| `depth_of_hypocenter_raw` | `int` | |
| `magnitude` | `str` | マグニチュード |
| `magnitude_raw` | `int` | |
| `seismic_epicenter` | `str` | 震央地名 |
| `seismic_epicenter_raw` | `int` | |
| `coordinates_of_hypocenter` | `str` | 震源の緯度と経度 |
| `coordinates_of_hypocenter_raw` | `Coordinates` | |

## dcr.SeismicIntensity

震度の情報のレポートです。

| フィールド | 型 | 内容 |
|---|---|---|
| `occurrence_time_of_earthquake` | `datetime \| None` | 地震発生時刻 |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` | |
| `seismic_intensities` | `list[str]` | 震度 |
| `seismic_intensities_raw` | `list[int]` | |
| `prefectures` | `list[str]` | 都道府県 |
| `prefectures_raw` | `list[int]` | |

## dcr.NankaiTroughEarthquake

南海トラフ地震に関連する情報のレポートです。

| フィールド | 型 | 内容 |
|---|---|---|
| `information_serial_code` | `str` | 地震関連情報の種類。`巨大地震警戒`、`巨大地震注意`、`調査終了` など |
| `information_serial_code_raw` | `int` | |
| `text_information` | `bytes` | このメッセージで届いた1ページ分の本文のバイト列 |
| `page_number` | `int` | ページの番号 |
| `total_page` | `int` | 本文の総ページ数 |

本文は、複数のページに分かれて届きます。1つのレポートが持つのは1ページ分です。azarashi は、同じ発表のページを集めて本文を組み立てます。本文は、`str(report)` か `report.extract_text_information()` で取り出せます。

- すべてのページが揃うと、`report.completed` が `True` になります。
- 揃うまでは、本文の代わりに `受信中 (3) [2/5]` のような文字列を返します。これは、3ページ目のレポートで、5ページのうち2ページが届いていることを表します。
- 残りのページが届くと、先に受け取ったレポートからも本文を取り出せます。
- 発表時刻、通報区分、情報形態、`information_serial_code`、総ページ数が同じページを、同じ発表とみなします。
- ページを集めておくのは、最近届いた8つの発表の分だけです。

ページは、1つのプロセスの中のすべてのストリームから集めます。受信機を2台つなぐと、1台が受信できなかったページを、もう1台のページで補えます。

ほかのストリームのページで本文が完成しても、`decode_stream()` は、自分のストリームに次のページが届くまで `callback` を呼びません。`unique` を指定していても、そのときは、届いたことのあるページで1回だけ呼びます。本文の完成をすぐに知りたいときは、すべてのストリームに同じ関数を渡してください。プログラムの例は [Several Receivers](api.ja.md#several-receivers) にあります。

## dcr.Tsunami

津波警報などのレポートです。地域ごとの値は、[`forecasts`](#tsunami-forecast-records) を使うと1件ずつ取り出せます。

| フィールド | 型 | 内容 |
|---|---|---|
| `notifications_on_disaster_prevention` | `list[str]` | 防災事項。取るべき行動などを伝える文 |
| `notifications_on_disaster_prevention_raw` | `list[int]` | |
| `tsunami_warning_code` | `str` | 警報の種類。`津波警報`、`大津波警報`、`警報解除` など |
| `tsunami_warning_code_raw` | `int` | |
| `expected_tsunami_arrival_times` | `list[datetime \| None]` | 津波到達予想時刻。時刻が発表されていない地域では `None` |
| `expected_tsunami_arrival_times_raw` | `list[DayHourMinute]` | |
| `expected_tsunami_arrival_time_types` | `list[str]` | 到達予想時刻の種類。`津波到達中と推測` など |
| `expected_tsunami_arrival_time_types_en` | `list[str]` | |
| `tsunami_heights` | `list[str]` | 予想される津波の高さ |
| `tsunami_heights_raw` | `list[int]` | |
| `tsunami_forecast_regions` | `list[str]` | 津波予報区 |
| `tsunami_forecast_regions_raw` | `list[int]` | |

## dcr.NorthwestPacificTsunami

北西太平洋津波情報のレポートです。

| フィールド | 型 | 内容 |
|---|---|---|
| `tsunamigenic_potential_en` | `str` | 津波が発生する可能性 |
| `tsunamigenic_potential_raw` | `int` | |
| `expected_tsunami_arrival_times` | `list[datetime \| None]` | 津波到達予想時刻。時刻が発表されていない地域では `None` |
| `expected_tsunami_arrival_times_raw` | `list[DayHourMinute]` | |
| `expected_tsunami_arrival_time_types_en` | `list[str]` | 到達予想時刻の種類 |
| `tsunami_heights_en` | `list[str]` | 予想される津波の高さ |
| `tsunami_heights_raw` | `list[int]` | |
| `coastal_regions_en` | `list[str]` | 沿岸の地域 |
| `coastal_regions_raw` | `list[int]` | |

## dcr.Volcano

噴火警報など、火山の情報のレポートです。

| フィールド | 型 | 内容 |
|---|---|---|
| `ambiguity_of_activity_time_no` | `int` | 活動時刻が、日や時までなど、どこまでわかっているかを表すコード（Du） |
| `activity_time` | `datetime \| None` | 火山が活動した日時 |
| `activity_time_raw` | `DayHourMinute` | |
| `volcanic_warning_code` | `str` | 噴火警戒レベルなど、警報の種類 |
| `volcanic_warning_code_raw` | `int` | |
| `volcano_name` | `str` | 火山の名前 |
| `volcano_name_raw` | `int` | |
| `local_governments` | `list[str]` | 対象の市町村 |
| `local_governments_raw` | `list[int]` | |

## dcr.AshFall

降灰予報のレポートです。

| フィールド | 型 | 内容 |
|---|---|---|
| `activity_time` | `datetime \| None` | 火山が活動した日時 |
| `activity_time_raw` | `DayHourMinute` | |
| `ash_fall_warning_type` | `str` | 降灰予報の種類。`速報` か `詳細` |
| `ash_fall_warning_type_raw` | `int` | |
| `volcano_name` | `str` | 火山の名前 |
| `volcano_name_raw` | `int` | |
| `expected_ash_fall_times` | `list[str]` | 降灰が予想される時間。基点時刻からの時間で、`1時間` から `6時間` まで |
| `expected_ash_fall_times_raw` | `list[int]` | |
| `ash_fall_warning_codes` | `list[str]` | 予想される現象。`多量の降灰` など |
| `ash_fall_warning_codes_raw` | `list[int]` | |
| `local_governments` | `list[str]` | 対象の市町村 |
| `local_governments_raw` | `list[int]` | |

## dcr.Weather

気象警報などのレポートです。

| フィールド | 型 | 内容 |
|---|---|---|
| `weather_warning_state` | `str` | `発表` か `解除` |
| `weather_warning_state_raw` | `int` | |
| `weather_related_disaster_sub_categories` | `list[str]` | 警報の種類。`大雨特別警報`、`竜巻注意情報` など |
| `weather_related_disaster_sub_categories_raw` | `list[int]` | |
| `weather_forecast_regions` | `list[str]` | 対象の地域 |
| `weather_forecast_regions_raw` | `list[int]` | |

## dcr.Flood

指定河川の洪水の情報のレポートです。

| フィールド | 型 | 内容 |
|---|---|---|
| `flood_warning_levels` | `list[str]` | 洪水の情報の種類。`氾濫危険情報`、`氾濫発生情報` など |
| `flood_warning_levels_raw` | `list[int]` | |
| `flood_forecast_regions` | `list[str]` | 対象の河川 |
| `flood_forecast_regions_raw` | `list[int]` | |

## dcr.Typhoon

台風の情報のレポートです。

| フィールド | 型 | 内容 |
|---|---|---|
| `reference_time` | `datetime \| None` | 基点時刻 |
| `reference_time_raw` | `DayHourMinute` | |
| `reference_time_type` | `str` | `実況`、`推定`、`予報` のどれか |
| `reference_time_type_raw` | `int` | |
| `elapsed_time_from_reference_time` | `str` | 基点時刻から、このレポートの位置や風速の時刻までの時間 |
| `elapsed_time_from_reference_time_raw` | `int` | |
| `typhoon_number` | `str` | 台風番号 |
| `typhoon_number_raw` | `int` | |
| `typhoon_scale_category` | `str` | 大きさ。`大型`、`超大型` など |
| `typhoon_scale_category_raw` | `int` | |
| `typhoon_intensity_category` | `str` | 強さ。`強い`、`非常に強い`、`猛烈な` など |
| `typhoon_intensity_category_raw` | `int` | |
| `coordinates_of_typhoon` | `str` | 中心の緯度と経度 |
| `coordinates_of_typhoon_raw` | `Coordinates` | |
| `central_pressure` | `str` | 中心気圧 |
| `central_pressure_raw` | `int` | |
| `maximum_wind_speed` | `str` | 最大風速 |
| `maximum_wind_speed_raw` | `int` | |
| `maximum_gust_wind_speed` | `str` | 最大瞬間風速 |
| `maximum_gust_wind_speed_raw` | `int` | |

## dcr.Marine

海上警報のレポートです。

| フィールド | 型 | 内容 |
|---|---|---|
| `marine_warning_codes` | `list[str]` | 警報の種類。`海上強風警報` など |
| `marine_warning_codes_raw` | `list[int]` | |
| `marine_forecast_regions` | `list[str]` | 対象の海域 |
| `marine_forecast_regions_raw` | `list[int]` | |

## Example

次の例は、緊急地震速報のメッセージをデコードして、文章で表示します。
```python
>>> import azarashi
>>> msg = '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05'
>>> report = azarashi.decode(msg, 'nmea')
>>> print(report)
```
```
防災気象情報(緊急地震速報)(発表)(訓練/試験)
*** これは訓練です ***
緊急地震速報
強い揺れに警戒してください。

発表時刻: 3月10日10時0分

震央地名: 日向灘
地震発生時刻: 10日10時0分
深さ: 10km
マグニチュード: 7.2
震度(下限): 震度6弱
震度(上限): 〜程度以上
島根、岡山、広島、山口、香川、愛媛、高知、福岡、佐賀、長崎、熊本、大分、宮崎、鹿児島、中国、四国、九州
```
`get_params()` は、すべてのフィールドを辞書で返します。文章の中の時刻は JST ですが、フィールドの時刻は UTC です。
```python
>>> from pprint import pprint
>>> pprint(report.get_params())
```
```python
{'assumptive': False,
 'depth_of_hypocenter': '10km',
 'depth_of_hypocenter_raw': 10,
 'disaster_category': '緊急地震速報',
 'disaster_category_en': 'Earthquake Early Warning',
 'disaster_category_no': 1,
 'eew_forecast_regions': ['島根', '岡山', '広島', '山口', '香川', '愛媛',
                          '高知', '福岡', '佐賀', '長崎', '熊本', '大分',
                          '宮崎', '鹿児島', '中国', '四国', '九州'],
 'eew_forecast_regions_raw': [37, 38, 39, 40, 42, 43,
                              44, 45, 46, 47, 48, 49,
                              50, 51, 66, 67, 68],
 'information_type': '発表',
 'information_type_en': 'Issue',
 'information_type_no': 0,
 'long_period_ground_motion_lower_limit': None,
 'long_period_ground_motion_lower_limit_raw': 0,
 'long_period_ground_motion_upper_limit': None,
 'long_period_ground_motion_upper_limit_raw': 0,
 'magnitude': '7.2',
 'magnitude_raw': 72,
 'message': b'\xc6\xaf\x89\xa8 \x00\x03$\x00\x00P@\x05H\xc5\xe2\xc0\x00\x00\x00'
            b'\x03\xdf\xf8\x00\x1c\x00\x00\x11\x85D?\xc0',
 'message_header': '$QZQSM',
 'message_type': 'DCR',
 'nmea': '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05',
 'notifications_on_disaster_prevention': ['強い揺れに警戒してください。'],
 'notifications_on_disaster_prevention_raw': [201],
 'occurrence_time_of_earthquake': datetime.datetime(2024, 3, 10, 1, 0, tzinfo=datetime.timezone.utc),
 'occurrence_time_of_earthquake_raw': {'day': 10, 'hour': 1, 'minute': 0},
 'preamble': 'C',
 'raw': b'\xaf\x89\xa8 \x00\x03$\x00\x00P@\x05H\xc5\xe2\xc0\x00\x00\x00\x03'
        b'\xdf\xf8\x00\x1c\x00\x00\x10',
 'report_classification': '訓練/試験',
 'report_classification_en': 'Training/Test',
 'report_classification_no': 7,
 'report_time': datetime.datetime(2024, 3, 10, 1, 0, tzinfo=datetime.timezone.utc),
 'satellite_id': 55,
 'satellite_prn': 183,
 'satellite_svid': None,
 'seismic_epicenter': '日向灘',
 'seismic_epicenter_raw': 791,
 'seismic_intensity_lower_limit': '震度6弱',
 'seismic_intensity_lower_limit_raw': 8,
 'seismic_intensity_upper_limit': '〜程度以上',
 'seismic_intensity_upper_limit_raw': 11,
 'sentence': '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05',
 'timestamp': datetime.datetime(2024, 6, 21, 6, 40, 34, 960948, tzinfo=datetime.timezone.utc),
 'version': 1}
```
時刻として正しくない値が届くと、その時刻のフィールドは `None` になります。受信した日、時、分は、`_raw` のフィールドに残ります。ただし、発表時刻が正しくないメッセージは、レポートになりません。`AzarashiInvalidMessageError` を送出します。

同じ内容のメッセージかどうかは、レポートを `==` で比較するとわかります。次の `msg2` は、`msg` と同じ内容で、送信のたびに変わるビットだけが違います。
```python
>>> msg2 = '$QZQSM,55,9AAF89A820000324000050400548C5E2C000000003DFF8001C0000123FB3EB0*03'
>>> report2 = azarashi.decode(msg2, 'nmea')
>>> report == report2
```
```
True
```

## Tsunami Forecast Records

`dcr.Tsunami` の `forecasts` は、地域、高さ、到達予想時刻を、地域ごとに1つのレコードにまとめます。

```python
if isinstance(report, azarashi.reports.dcr.Tsunami):
    for forecast in report.forecasts:
        print(forecast.region, forecast.height,
              forecast.arrival_time or forecast.arrival_time_type)
```

`forecasts` の型は `tuple[TsunamiForecast, ...]` です。`TsunamiForecast` は `azarashi.reports.dcr` にあるデータクラスで、次のフィールドがあります。

| フィールド | 型 | 内容 |
|---|---|---|
| `region` | `str` | 津波予報区の名前 |
| `region_code` | `int` | 受信した津波予報区のコード |
| `height` | `str` | 津波の高さの名前。「不明」や「該当情報なし」も入ります。 |
| `height_code` | `int` | 受信した津波の高さのコード |
| `arrival_time` | `datetime \| None` | 到達予想時刻。時刻が発表されていないときは `None` |
| `arrival_time_raw` | `DayHourMinute` | 受信した日、時、分 |
| `arrival_time_type` | `str` | 到達予想時刻の種類。「津波の到達予想時刻」「津波到達中と推測」「該当情報なし」など |

レコードは、レポートのリストから作った写しです。レコードを変更しても、レポートは変わりません。レポートのリストを変更して長さが揃わなくなると、`forecasts` は `ValueError` を送出します。`forecasts` は `get_params()` の辞書には入りません。
