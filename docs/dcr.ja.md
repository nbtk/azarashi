[azarashi](../README.ja.md) / [Reports](reports.ja.md) / DCR

[English](dcr.md) | 日本語

# DCR (MT43)

DCR は、気象庁が発表する防災気象情報です。L1S の Message Type 43 で放送され、IS-QZSS-DCR で規定されています。レポートのクラスは災害種別ごとに異なります。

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

すべてのクラスは `dcr.Base` を継承しています。[共通フィールド](reports.ja.md#common-fields)に加えて、以下のフィールドを持ちます。

| フィールド | 型 | 内容 |
|---|---|---|
| `version` | `int` | メッセージフォーマットのバージョン（Vn） |
| `report_classification` | `str` | 通報区分（`最優先`、`優先`、`通常`、`訓練/試験` のいずれか） |
| `report_classification_en` | `str` | |
| `report_classification_no` | `int` | 上の並びの順に 1、2、3。`訓練/試験` は 7 |
| `disaster_category` | `str` | 災害種別 |
| `disaster_category_en` | `str` | |
| `disaster_category_no` | `int` | |
| `report_time` | `datetime` | 発表時刻 |
| `information_type` | `str` | 情報形態（`発表`、`訂正`、`取消` のいずれか） |
| `information_type_en` | `str` | |
| `information_type_no` | `int` | 上の並びの順に 0、1、2 |

訓練/試験のレポートの内容は、実際の警報と同じです。処理する前に、`is_test` が `False` であることを確認してください。

`information_type_no` の 2 は、以前のレポートの取消を表します。警報が解除されたことや、警報がないことは、発表（0）として送信され、以下のフィールドで示されます。レポートの内容がこれだけの場合、`action` は `all_clear` になります。

| クラス | フィールド | 値 |
|---|---|---|
| `dcr.Tsunami` | `tsunami_warning_code_raw` | 1、2 |
| `dcr.NorthwestPacificTsunami` | `tsunamigenic_potential_raw` | 0 |
| `dcr.Volcano` | `volcanic_warning_code_raw` | 11、21、35 |
| `dcr.Weather` | `weather_warning_state_raw` | 2 |
| `dcr.Flood` | `flood_warning_levels_raw` の要素 | 1 |
| `dcr.Marine` | `marine_warning_codes_raw` の要素 | 0 |

解除によって終わる警報の範囲と、解除以外で警報が終わる条件は、[Warnings in Force](json.ja.md#warnings-in-force) を参照してください。レポートを使用する場合も同じです。

以下は、クラスごとのフィールドの一覧です。

- 内容が空欄の行は、すぐ上のフィールドのデコード前の値や英語名などです。`_raw`、`_en`、`_no` の意味は [Reports](reports.ja.md#reading-fields) を参照してください。
- 地域ごとの値を持つフィールドはリストです。地域、警報の種類、高さなどのリストは、同じインデックスの要素が対応しています。

## dcr.EarthquakeEarlyWarning

緊急地震速報です。

| フィールド | 型 | 内容 |
|---|---|---|
| `long_period_ground_motion_lower_limit` | `str \| None` | 予想長周期地震動階級の下限。発表されていない場合は `None` |
| `long_period_ground_motion_lower_limit_raw` | `int` | |
| `long_period_ground_motion_upper_limit` | `str \| None` | 予想長周期地震動階級の上限。発表されていない場合は `None` |
| `long_period_ground_motion_upper_limit_raw` | `int` | |
| `notifications_on_disaster_prevention` | `list[str]` | 防災事項（警戒や避難の呼びかけなど） |
| `notifications_on_disaster_prevention_raw` | `list[int]` | |
| `occurrence_time_of_earthquake` | `datetime \| None` | 地震発生時刻 |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` | |
| `depth_of_hypocenter` | `str` | 震源の深さ |
| `depth_of_hypocenter_raw` | `int` | |
| `magnitude` | `str` | マグニチュード |
| `magnitude_raw` | `int` | |
| `assumptive` | `bool` | 仮定震源要素かどうか。`True` の場合、深さとマグニチュードは固定値です。 |
| `seismic_epicenter` | `str` | 震央地名 |
| `seismic_epicenter_raw` | `int` | |
| `seismic_intensity_lower_limit` | `str` | 予想震度の下限 |
| `seismic_intensity_lower_limit_raw` | `int` | |
| `seismic_intensity_upper_limit` | `str` | 予想震度の上限 |
| `seismic_intensity_upper_limit_raw` | `int` | |
| `eew_forecast_regions` | `list[str]` | 対象地域（都道府県、地方） |
| `eew_forecast_regions_raw` | `list[int]` | |

## dcr.Hypocenter

震源に関する情報です。

| フィールド | 型 | 内容 |
|---|---|---|
| `notifications_on_disaster_prevention` | `list[str]` | 防災事項（警戒や避難の呼びかけなど） |
| `notifications_on_disaster_prevention_raw` | `list[int]` | |
| `occurrence_time_of_earthquake` | `datetime \| None` | 地震発生時刻 |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` | |
| `depth_of_hypocenter` | `str` | 震源の深さ |
| `depth_of_hypocenter_raw` | `int` | |
| `magnitude` | `str` | マグニチュード |
| `magnitude_raw` | `int` | |
| `seismic_epicenter` | `str` | 震央地名 |
| `seismic_epicenter_raw` | `int` | |
| `coordinates_of_hypocenter` | `str` | 震源の緯度・経度 |
| `coordinates_of_hypocenter_raw` | `Coordinates` | |

## dcr.SeismicIntensity

震度に関する情報です。

| フィールド | 型 | 内容 |
|---|---|---|
| `occurrence_time_of_earthquake` | `datetime \| None` | 地震発生時刻 |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` | |
| `seismic_intensities` | `list[str]` | 震度 |
| `seismic_intensities_raw` | `list[int]` | |
| `prefectures` | `list[str]` | 都道府県 |
| `prefectures_raw` | `list[int]` | |

## dcr.NankaiTroughEarthquake

南海トラフ地震に関連する情報です。

| フィールド | 型 | 内容 |
|---|---|---|
| `information_serial_code` | `str` | 地震関連情報の種類（`巨大地震警戒`、`巨大地震注意`、`調査終了` など） |
| `information_serial_code_raw` | `int` | |
| `text_information` | `bytes` | このメッセージに含まれる1ページ分の本文 |
| `page_number` | `int` | ページ番号 |
| `total_page` | `int` | 総ページ数 |

本文は複数のページに分割されて放送され、1つのレポートには1ページ分が格納されます。azarashi は同じ発表のページを集めて本文を復元します。本文は `str(report)` または `report.extract_text_information()` で取得できます。

- すべてのページを受信すると、`report.completed` が `True` になります。
- 受信が完了するまでは、本文の代わりに `受信中 (3) [2/5]` のような文字列が返ります。これは3ページ目のレポートで、全5ページのうち2ページを受信済みであることを示します。
- 残りのページを受信すると、それ以前に受け取ったレポートからも本文を取得できるようになります。
- 発表時刻、通報区分、情報形態、`information_serial_code`、総ページ数がすべて一致するページを、同じ発表とみなします。
- ページを保持するのは、直近8件の発表までです。

ページは同じプロセス内のすべてのストリームで共有されます。受信機を2台接続している場合、片方が取りこぼしたページをもう片方で補完できます。

`decode_stream()` がコールバック関数を呼び出すのは、自身のストリームからページを受信したときだけです。ほかのストリームのページで本文が完成しても、すぐには呼び出されず、自身のストリームで次のページを受信したときに呼び出されます。`unique` を指定していても、このときだけは受信済みのページで1回呼び出されます。本文の完成をすぐに検知したい場合は、すべてのストリームに同じコールバック関数を渡してください。サンプルコードは [Several Receivers](api.ja.md#several-receivers) にあります。

## dcr.Tsunami

津波警報などの情報です。[`forecasts`](#tsunami-forecast-records) を使うと、地域ごとの値をまとめて取得できます。

| フィールド | 型 | 内容 |
|---|---|---|
| `notifications_on_disaster_prevention` | `list[str]` | 防災事項（警戒や避難の呼びかけなど） |
| `notifications_on_disaster_prevention_raw` | `list[int]` | |
| `tsunami_warning_code` | `str` | 警報の種類（`津波警報`、`大津波警報`、`警報解除` など） |
| `tsunami_warning_code_raw` | `int` | |
| `expected_tsunami_arrival_times` | `list[datetime \| None]` | 津波到達予想時刻。時刻が発表されていない地域は `None` |
| `expected_tsunami_arrival_times_raw` | `list[DayHourMinute]` | `day` は、発表時刻と同じ日（UTC）の場合は 0、翌日の場合は 1 |
| `expected_tsunami_arrival_time_types` | `list[str]` | 到達予想時刻の種類（`津波到達中と推測` など） |
| `expected_tsunami_arrival_time_types_en` | `list[str]` | |
| `tsunami_heights` | `list[str]` | 予想される津波の高さ |
| `tsunami_heights_raw` | `list[int]` | |
| `tsunami_forecast_regions` | `list[str]` | 津波予報区 |
| `tsunami_forecast_regions_raw` | `list[int]` | |

## dcr.NorthwestPacificTsunami

北西太平洋津波情報です。

| フィールド | 型 | 内容 |
|---|---|---|
| `tsunamigenic_potential_en` | `str` | 津波発生の可能性 |
| `tsunamigenic_potential_raw` | `int` | |
| `expected_tsunami_arrival_times` | `list[datetime \| None]` | 津波到達予想時刻。時刻が発表されていない地域は `None` |
| `expected_tsunami_arrival_times_raw` | `list[DayHourMinute]` | `day` は、発表時刻と同じ日（UTC）の場合は 0、翌日の場合は 1 |
| `expected_tsunami_arrival_time_types_en` | `list[str]` | 到達予想時刻の種類 |
| `tsunami_heights_en` | `list[str]` | 予想される津波の高さ |
| `tsunami_heights_raw` | `list[int]` | |
| `coastal_regions_en` | `list[str]` | 沿岸地域 |
| `coastal_regions_raw` | `list[int]` | |

## dcr.Volcano

噴火警報など、火山に関する情報です。

| フィールド | 型 | 内容 |
|---|---|---|
| `ambiguity_of_activity_time_no` | `int` | 活動時刻の曖昧さ（Du）。日や時など、どの単位まで判明しているかを示すコード。1 以上の場合、`activity_time` はおおよその時刻です。4 では日と時、5 では日だけが有効です。6 と 7 では、月または年しか判明していません。 |
| `activity_time` | `datetime \| None` | 火山の活動時刻 |
| `activity_time_raw` | `DayHourMinute` | |
| `volcanic_warning_code` | `str` | 警報の種類（噴火警戒レベルなど） |
| `volcanic_warning_code_raw` | `int` | |
| `volcano_name` | `str` | 火山名 |
| `volcano_name_raw` | `int` | |
| `local_governments` | `list[str]` | 対象の市町村 |
| `local_governments_raw` | `list[int]` | 市町村のコードの末尾に `00` を付けた数値。43213 の場合は 4321300 |

## dcr.AshFall

降灰予報です。

| フィールド | 型 | 内容 |
|---|---|---|
| `activity_time` | `datetime \| None` | 火山の活動時刻 |
| `activity_time_raw` | `DayHourMinute` | |
| `ash_fall_warning_type` | `str` | 降灰予報の種類（`速報` または `詳細`） |
| `ash_fall_warning_type_raw` | `int` | |
| `volcano_name` | `str` | 火山名 |
| `volcano_name_raw` | `int` | |
| `expected_ash_fall_times` | `list[str]` | 降灰予想時間。基点時刻からの経過時間（`1時間` から `6時間` まで） |
| `expected_ash_fall_times_raw` | `list[int]` | |
| `ash_fall_warning_codes` | `list[str]` | 予想される現象（`多量の降灰` など） |
| `ash_fall_warning_codes_raw` | `list[int]` | |
| `local_governments` | `list[str]` | 対象の市町村 |
| `local_governments_raw` | `list[int]` | 市町村のコードの末尾に `00` を付けた数値。43213 の場合は 4321300 |

## dcr.Weather

気象警報などの情報です。

| フィールド | 型 | 内容 |
|---|---|---|
| `weather_warning_state` | `str` | `発表` または `解除` |
| `weather_warning_state_raw` | `int` | |
| `weather_related_disaster_sub_categories` | `list[str]` | 警報の種類（`大雨特別警報`、`竜巻注意情報` など） |
| `weather_related_disaster_sub_categories_raw` | `list[int]` | |
| `weather_forecast_regions` | `list[str]` | 対象地域 |
| `weather_forecast_regions_raw` | `list[int]` | |

## dcr.Flood

指定河川の洪水に関する情報です。

| フィールド | 型 | 内容 |
|---|---|---|
| `flood_warning_levels` | `list[str]` | 洪水情報の種類（`氾濫危険情報`、`氾濫発生情報` など） |
| `flood_warning_levels_raw` | `list[int]` | |
| `flood_forecast_regions` | `list[str]` | 対象の河川 |
| `flood_forecast_regions_raw` | `list[int]` | |

## dcr.Typhoon

台風に関する情報です。

| フィールド | 型 | 内容 |
|---|---|---|
| `reference_time` | `datetime \| None` | 基点時刻 |
| `reference_time_raw` | `DayHourMinute` | |
| `reference_time_type` | `str` | 基点時刻の種類（`実況`、`推定`、`予報` のいずれか） |
| `reference_time_type_raw` | `int` | |
| `elapsed_time_from_reference_time` | `str` | 基点時刻からの経過時間。台風の位置や風速などは、この時間が経過した時点の値です。 |
| `elapsed_time_from_reference_time_raw` | `int` | |
| `typhoon_number` | `str` | 台風番号 |
| `typhoon_number_raw` | `int` | |
| `typhoon_scale_category` | `str` | 大きさの階級（`大型`、`超大型` など） |
| `typhoon_scale_category_raw` | `int` | |
| `typhoon_intensity_category` | `str` | 強さの階級（`強い`、`非常に強い`、`猛烈な` など） |
| `typhoon_intensity_category_raw` | `int` | |
| `coordinates_of_typhoon` | `str` | 台風の中心の緯度・経度 |
| `coordinates_of_typhoon_raw` | `Coordinates` | |
| `central_pressure` | `str` | 中心気圧 |
| `central_pressure_raw` | `int` | |
| `maximum_wind_speed` | `str` | 最大風速 |
| `maximum_wind_speed_raw` | `int` | |
| `maximum_gust_wind_speed` | `str` | 最大瞬間風速 |
| `maximum_gust_wind_speed_raw` | `int` | |

## dcr.Marine

海上警報です。

| フィールド | 型 | 内容 |
|---|---|---|
| `marine_warning_codes` | `list[str]` | 警報の種類（`海上強風警報` など） |
| `marine_warning_codes_raw` | `list[int]` | |
| `marine_forecast_regions` | `list[str]` | 対象の海域 |
| `marine_forecast_regions_raw` | `list[int]` | |

## Example

以下は、緊急地震速報をデコードする例です。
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
`get_params()` メソッドで、すべてのフィールドを辞書として取得できます。テキストの時刻は JST ですが、フィールドの時刻は UTC です。
```python
>>> from pprint import pprint
>>> pprint(report.get_params())
```
```python
{'action': 'issue',
 'assumptive': False,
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
 'is_test': True,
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
日時として不正な値を受信した場合、そのフィールドは `None` になります。受信した日、時、分の値は `_raw` のフィールドで確認できます。ただし、発表時刻が不正なメッセージはデコードできず、`AzarashiInvalidMessageError` が送出されます。

重複して受信した同一内容のメッセージかどうかは、等価演算子で判別できます。以下の `msg2` は `msg` と同じ内容で、送信ごとに変わるビットだけが異なります。
```python
>>> msg2 = '$QZQSM,55,9AAF89A820000324000050400548C5E2C000000003DFF8001C0000123FB3EB0*03'
>>> report2 = azarashi.decode(msg2, 'nmea')
>>> report == report2
```
```
True
```

## Tsunami Forecast Records

`dcr.Tsunami` の `forecasts` を使うと、津波予報区、高さ、到達予想時刻を地域ごとにまとめて取得できます。

```python
if isinstance(report, azarashi.reports.dcr.Tsunami):
    for forecast in report.forecasts:
        print(forecast.region, forecast.height,
              forecast.arrival_time or forecast.arrival_time_type)
```

`forecasts` の型は `tuple[TsunamiForecast, ...]` です。`TsunamiForecast` は `azarashi.reports.dcr` で定義されているデータクラスで、以下のフィールドを持ちます。

| フィールド | 型 | 内容 |
|---|---|---|
| `region` | `str` | 津波予報区 |
| `region_code` | `int` | 津波予報区のコード |
| `height` | `str` | 津波の高さ。`不明` や `該当情報なし` の場合もあります。 |
| `height_code` | `int` | 津波の高さのコード |
| `arrival_time` | `datetime \| None` | 到達予想時刻。時刻が発表されていない場合は `None` |
| `arrival_time_raw` | `DayHourMinute` | デコード前の日、時、分 |
| `arrival_time_type` | `str` | 到達予想時刻の種類（`津波の到達予想時刻`、`津波到達中と推測`、`該当情報なし` など） |

`forecasts` はレポートのリストから生成されるコピーなので、変更してもレポートには影響しません。リストのフィールドを変更して長さが一致しなくなった場合は、`ValueError` が送出されます。`forecasts` は `get_params()` の辞書には含まれません。
