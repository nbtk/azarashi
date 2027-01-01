[azarashi](../README.md) / [Reports](reports.md) / DCR

English | [日本語](dcr.ja.md)

# DCR (MT43)

DCR messages carry the weather and disaster information that JMA issues. They are Message Type 43 of L1S, and IS-QZSS-DCR is their specification. There is a report class for each kind of disaster.

| `disaster_category_no` | Kind of disaster | Class |
|---|---|---|
| 1 | Earthquake Early Warning | `dcr.EarthquakeEarlyWarning` |
| 2 | Hypocenter | `dcr.Hypocenter` |
| 3 | Seismic Intensity | `dcr.SeismicIntensity` |
| 4 | Nankai Trough Earthquake | `dcr.NankaiTroughEarthquake` |
| 5 | Tsunami | `dcr.Tsunami` |
| 6 | Northwest Pacific Tsunami | `dcr.NorthwestPacificTsunami` |
| 8 | Volcano | `dcr.Volcano` |
| 9 | Ash Fall | `dcr.AshFall` |
| 10 | Weather | `dcr.Weather` |
| 11 | Flood | `dcr.Flood` |
| 12 | Typhoon | `dcr.Typhoon` |
| 14 | Marine | `dcr.Marine` |

Every class inherits from `dcr.Base`. Besides [the fields that every report has](reports.md#common-fields), it has these.

| Field | Type | Content |
|---|---|---|
| `version` | `int` | the version of the message format (Vn) |
| `report_classification` | `str` | the report classification: `最優先` (Maximum Priority), `優先` (Priority), `通常` (Regular) or `訓練/試験` (Training/Test) |
| `report_classification_en` | `str` | |
| `report_classification_no` | `int` | 1, 2 and 3 in the order above, and 7 for training or a test |
| `disaster_category` | `str` | the kind of disaster |
| `disaster_category_en` | `str` | |
| `disaster_category_no` | `int` | |
| `report_time` | `datetime` | the report time |
| `information_type` | `str` | the information type: `発表` (Issue), `訂正` (Correction) or `取消` (Cancellation) |
| `information_type_en` | `str` | |
| `information_type_no` | `int` | 0, 1 and 2 in the order above |

A report of training or a test has the same content as a real one. Check that `is_test` is `False` before you act on a report.

`information_type_no` of 2 withdraws an earlier report. A warning that ends is an issue (0), and these fields tell that it is lifted, or that there is none. When a report says only this, its `action` is `all_clear`.

| Class | Field | Value |
|---|---|---|
| `dcr.Tsunami` | `tsunami_warning_code_raw` | 1, 2 |
| `dcr.NorthwestPacificTsunami` | `tsunamigenic_potential_raw` | 0 |
| `dcr.Volcano` | `volcanic_warning_code_raw` | 11, 21, 35 |
| `dcr.Weather` | `weather_warning_state_raw` | 2 |
| `dcr.Flood` | an element of `flood_warning_levels_raw` | 1 |
| `dcr.Marine` | an element of `marine_warning_codes_raw` | 0 |

[Warnings in Force](json.md#warnings-in-force) tells which warnings end then, and how else a warning can end. It is the same for the reports.

The sections below give the fields of each class.

- A row without a content is the item just above it in another form. [Reports](reports.md#reading-fields) says what `_raw`, `_en` and `_no` at the end of a name mean.
- Fields with a value for each region are lists. In the lists of regions, kinds of warning, heights and so on, the elements at the same position belong together.

## dcr.EarthquakeEarlyWarning

The report of an Earthquake Early Warning.

| Field | Type | Content |
|---|---|---|
| `long_period_ground_motion_lower_limit` | `str \| None` | the lower limit of the expected class of long-period ground motion, or `None` when it is not given |
| `long_period_ground_motion_lower_limit_raw` | `int` | |
| `long_period_ground_motion_upper_limit` | `str \| None` | the upper limit of the expected class of long-period ground motion, or `None` when it is not given |
| `long_period_ground_motion_upper_limit_raw` | `int` | |
| `notifications_on_disaster_prevention` | `list[str]` | the notifications on disaster prevention: sentences that say, for example, what to do |
| `notifications_on_disaster_prevention_raw` | `list[int]` | |
| `occurrence_time_of_earthquake` | `datetime \| None` | the time when the earthquake occurred |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` | |
| `depth_of_hypocenter` | `str` | the depth of the hypocenter |
| `depth_of_hypocenter_raw` | `int` | |
| `magnitude` | `str` | the magnitude |
| `magnitude_raw` | `int` | |
| `assumptive` | `bool` | whether the hypocenter is assumptive. When it is `True`, the depth and the magnitude are fixed values. |
| `seismic_epicenter` | `str` | the place name of the epicenter |
| `seismic_epicenter_raw` | `int` | |
| `seismic_intensity_lower_limit` | `str` | the lower limit of the expected seismic intensity |
| `seismic_intensity_lower_limit_raw` | `int` | |
| `seismic_intensity_upper_limit` | `str` | the upper limit of the expected seismic intensity |
| `seismic_intensity_upper_limit_raw` | `int` | |
| `eew_forecast_regions` | `list[str]` | the prefectures and regions that the warning is for |
| `eew_forecast_regions_raw` | `list[int]` | |

## dcr.Hypocenter

The report of information on a hypocenter.

| Field | Type | Content |
|---|---|---|
| `notifications_on_disaster_prevention` | `list[str]` | the notifications on disaster prevention: sentences that say, for example, what to do |
| `notifications_on_disaster_prevention_raw` | `list[int]` | |
| `occurrence_time_of_earthquake` | `datetime \| None` | the time when the earthquake occurred |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` | |
| `depth_of_hypocenter` | `str` | the depth of the hypocenter |
| `depth_of_hypocenter_raw` | `int` | |
| `magnitude` | `str` | the magnitude |
| `magnitude_raw` | `int` | |
| `seismic_epicenter` | `str` | the place name of the epicenter |
| `seismic_epicenter_raw` | `int` | |
| `coordinates_of_hypocenter` | `str` | the latitude and longitude of the hypocenter |
| `coordinates_of_hypocenter_raw` | `Coordinates` | |

## dcr.SeismicIntensity

The report of information on seismic intensity.

| Field | Type | Content |
|---|---|---|
| `occurrence_time_of_earthquake` | `datetime \| None` | the time when the earthquake occurred |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` | |
| `seismic_intensities` | `list[str]` | the seismic intensities |
| `seismic_intensities_raw` | `list[int]` | |
| `prefectures` | `list[str]` | the prefectures |
| `prefectures_raw` | `list[int]` | |

## dcr.NankaiTroughEarthquake

The report of the Nankai Trough earthquake information.

| Field | Type | Content |
|---|---|---|
| `information_serial_code` | `str` | the kind of information, such as `巨大地震警戒` (megaquake warning), `巨大地震注意` (megaquake advisory) and `調査終了` (investigation completed) |
| `information_serial_code_raw` | `int` | |
| `text_information` | `bytes` | the bytes of the text on the one page that this message carried |
| `page_number` | `int` | the number of the page |
| `total_page` | `int` | the number of pages of the text |

The text comes in several pages, and one report has one of them. azarashi gathers the pages of an announcement and puts the text together. Get it with `str(report)` or `report.extract_text_information()`.

- Once all pages are there, `report.completed` is `True`.
- Until then, a string such as `受信中 (3) [2/5]` stands in for the text. It means "receiving": this is the report of page 3, and 2 of 5 pages have come.
- Once the other pages have come, a report received before gives the whole text too.
- Pages with the same report time, report classification, information type, `information_serial_code` and number of pages are taken to be of the same announcement.
- Pages are kept only for the eight announcements that a page came for last.

The pages are gathered from every stream in the process. With two receivers, one makes up for the pages that the other misses.

When a page of another stream completes the text, `decode_stream()` does not call the `callback` until the next page comes on its own stream. With `unique`, the `callback` is then called once, even if that page has come before. To learn at once that the text is complete, give every stream the same function. [Several Receivers](api.md#several-receivers) has an example.

## dcr.Tsunami

The report of a tsunami warning or advisory. [`forecasts`](#tsunami-forecast-records) gives the values region by region.

| Field | Type | Content |
|---|---|---|
| `notifications_on_disaster_prevention` | `list[str]` | the notifications on disaster prevention: sentences that say, for example, what to do |
| `notifications_on_disaster_prevention_raw` | `list[int]` | |
| `tsunami_warning_code` | `str` | the kind of warning, such as `津波警報` (Tsunami Warning), `大津波警報` (Major Tsunami Warning) and `警報解除` (Warning Lifted) |
| `tsunami_warning_code_raw` | `int` | |
| `expected_tsunami_arrival_times` | `list[datetime \| None]` | the expected arrival times of the tsunami, with `None` for a region without a time |
| `expected_tsunami_arrival_times_raw` | `list[DayHourMinute]` | `day` is 0 for the UTC day of the report time, and 1 for the next day |
| `expected_tsunami_arrival_time_types` | `list[str]` | the kinds of arrival time, such as `津波到達中と推測` (Tsunami arrival expected) |
| `expected_tsunami_arrival_time_types_en` | `list[str]` | |
| `tsunami_heights` | `list[str]` | the expected heights of the tsunami |
| `tsunami_heights_raw` | `list[int]` | |
| `tsunami_forecast_regions` | `list[str]` | the tsunami forecast regions |
| `tsunami_forecast_regions_raw` | `list[int]` | |

## dcr.NorthwestPacificTsunami

The report of the Northwest Pacific Tsunami information.

| Field | Type | Content |
|---|---|---|
| `tsunamigenic_potential_en` | `str` | the possibility of a tsunami |
| `tsunamigenic_potential_raw` | `int` | |
| `expected_tsunami_arrival_times` | `list[datetime \| None]` | the expected arrival times of the tsunami, with `None` for a region without a time |
| `expected_tsunami_arrival_times_raw` | `list[DayHourMinute]` | `day` is 0 for the UTC day of the report time, and 1 for the next day |
| `expected_tsunami_arrival_time_types_en` | `list[str]` | the kinds of arrival time |
| `tsunami_heights_en` | `list[str]` | the expected heights of the tsunami |
| `tsunami_heights_raw` | `list[int]` | |
| `coastal_regions_en` | `list[str]` | the coastal regions |
| `coastal_regions_raw` | `list[int]` | |

## dcr.Volcano

The report of information on a volcano, such as a volcanic warning.

| Field | Type | Content |
|---|---|---|
| `ambiguity_of_activity_time_no` | `int` | the code of how exact the activity time is, such as to the hour or the day (Du). From 1 on, `activity_time` is approximate. Only its day and hour count with 4, and only its day with 5. With 6 and 7 only the month or the year is known. |
| `activity_time` | `datetime \| None` | the time of the volcanic activity |
| `activity_time_raw` | `DayHourMinute` | |
| `volcanic_warning_code` | `str` | the kind of warning, such as a Volcanic Alert Level |
| `volcanic_warning_code_raw` | `int` | |
| `volcano_name` | `str` | the name of the volcano |
| `volcano_name_raw` | `int` | |
| `local_governments` | `list[str]` | the municipalities that it is for |
| `local_governments_raw` | `list[int]` | the code of each municipality followed by `00`, such as 4321300 for 43213 |

## dcr.AshFall

The report of an ash fall forecast.

| Field | Type | Content |
|---|---|---|
| `activity_time` | `datetime \| None` | the time of the volcanic activity |
| `activity_time_raw` | `DayHourMinute` | |
| `ash_fall_warning_type` | `str` | the kind of ash fall forecast: `速報` (Preliminary) or `詳細` (Detailed) |
| `ash_fall_warning_type_raw` | `int` | |
| `volcano_name` | `str` | the name of the volcano |
| `volcano_name_raw` | `int` | |
| `expected_ash_fall_times` | `list[str]` | when ash fall is expected, as the time from the reference time: `1時間` (one hour) to `6時間` (six hours) |
| `expected_ash_fall_times_raw` | `list[int]` | |
| `ash_fall_warning_codes` | `list[str]` | what is expected, such as `多量の降灰` (Heavy ash fall) |
| `ash_fall_warning_codes_raw` | `list[int]` | |
| `local_governments` | `list[str]` | the municipalities that it is for |
| `local_governments_raw` | `list[int]` | the code of each municipality followed by `00`, such as 4321300 for 43213 |

## dcr.Weather

The report of weather warnings.

| Field | Type | Content |
|---|---|---|
| `weather_warning_state` | `str` | `発表` (Announcement) or `解除` (Cancel) |
| `weather_warning_state_raw` | `int` | |
| `weather_related_disaster_sub_categories` | `list[str]` | the kinds of warning, such as `大雨特別警報` (Heavy Rain Emergency Warning) and `竜巻注意情報` (Hazardous Wind Watch) |
| `weather_related_disaster_sub_categories_raw` | `list[int]` | |
| `weather_forecast_regions` | `list[str]` | the regions that the warnings are for |
| `weather_forecast_regions_raw` | `list[int]` | |

## dcr.Flood

The report of information on floods of rivers.

| Field | Type | Content |
|---|---|---|
| `flood_warning_levels` | `list[str]` | the kinds of flood information, such as `氾濫危険情報` (Information on potential flood hazards) and `氾濫発生情報` (Information on flooding) |
| `flood_warning_levels_raw` | `list[int]` | |
| `flood_forecast_regions` | `list[str]` | the rivers that they are for |
| `flood_forecast_regions_raw` | `list[int]` | |

## dcr.Typhoon

The report of information on a typhoon.

| Field | Type | Content |
|---|---|---|
| `reference_time` | `datetime \| None` | the reference time |
| `reference_time_raw` | `DayHourMinute` | |
| `reference_time_type` | `str` | `実況` (Analysis), `推定` (Estimate) or `予報` (Forecast) |
| `reference_time_type_raw` | `int` | |
| `elapsed_time_from_reference_time` | `str` | the time from the reference time to the time that the position, the wind speeds and the other values are for |
| `elapsed_time_from_reference_time_raw` | `int` | |
| `typhoon_number` | `str` | the number of the typhoon |
| `typhoon_number_raw` | `int` | |
| `typhoon_scale_category` | `str` | the scale, such as `大型` (Large) and `超大型` (Very large) |
| `typhoon_scale_category_raw` | `int` | |
| `typhoon_intensity_category` | `str` | the intensity, such as `強い` (Strong), `非常に強い` (Very Strong) and `猛烈な` (Violent) |
| `typhoon_intensity_category_raw` | `int` | |
| `coordinates_of_typhoon` | `str` | the latitude and longitude of the centre |
| `coordinates_of_typhoon_raw` | `Coordinates` | |
| `central_pressure` | `str` | the central pressure |
| `central_pressure_raw` | `int` | |
| `maximum_wind_speed` | `str` | the maximum wind speed |
| `maximum_wind_speed_raw` | `int` | |
| `maximum_gust_wind_speed` | `str` | the maximum wind gust speed |
| `maximum_gust_wind_speed_raw` | `int` | |

## dcr.Marine

The report of marine warnings.

| Field | Type | Content |
|---|---|---|
| `marine_warning_codes` | `list[str]` | the kinds of warning, such as `海上強風警報` (Gale Warning) |
| `marine_warning_codes_raw` | `list[int]` | |
| `marine_forecast_regions` | `list[str]` | the sea areas that the warnings are for |
| `marine_forecast_regions_raw` | `list[int]` | |

## Example

This example decodes an Earthquake Early Warning and prints it as text. The text is in Japanese; `report.get_text('en')` gives it in English.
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
`get_params()` returns all fields as a dictionary. The times in the text are in JST, but those in the fields are in UTC.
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
When a value comes that is not a valid time, the field of that time is `None`. The day, hour and minute as received stay in the `_raw` field. A message whose report time is not valid, however, does not become a report. It raises `AzarashiInvalidMessageError`.

Compare reports with `==` to see whether two messages have the same content. `msg2` below has the same content as `msg`, and differs only in the bits that change with each transmission.
```python
>>> msg2 = '$QZQSM,55,9AAF89A820000324000050400548C5E2C000000003DFF8001C0000123FB3EB0*03'
>>> report2 = azarashi.decode(msg2, 'nmea')
>>> report == report2
```
```
True
```

## Tsunami Forecast Records

`forecasts` of `dcr.Tsunami` puts the region, the height and the arrival time together in one record for each region.

```python
if isinstance(report, azarashi.reports.dcr.Tsunami):
    for forecast in report.forecasts:
        print(forecast.region, forecast.height,
              forecast.arrival_time or forecast.arrival_time_type)
```

The type of `forecasts` is `tuple[TsunamiForecast, ...]`. `TsunamiForecast` is a data class in `azarashi.reports.dcr` with these fields.

| Field | Type | Content |
|---|---|---|
| `region` | `str` | the name of the tsunami forecast region |
| `region_code` | `int` | the code of the region as received |
| `height` | `str` | the name of the tsunami height, which can also be 「不明」 (Unknown) or 「該当情報なし」 (No data) |
| `height_code` | `int` | the code of the height as received |
| `arrival_time` | `datetime \| None` | the expected arrival time, or `None` when no time is given |
| `arrival_time_raw` | `DayHourMinute` | the day, hour and minute as received |
| `arrival_time_type` | `str` | the kind of arrival time: 「津波の到達予想時刻」 (expected arrival time), 「津波到達中と推測」 (Tsunami arrival expected), 「該当情報なし」 (No data) and so on |

The records are copies made from the lists of the report. Changing a record does not change the report. If you change the lists of the report so that their lengths differ, `forecasts` raises `ValueError`. `forecasts` is not in the dictionary of `get_params()`.
