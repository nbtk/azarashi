[azarashi](../README.md) / [Reports](reports.md) / DCR

English | [日本語](dcr.ja.md)

# DCR (MT43)
This document describes the reports of DCR. DCR messages, Message Type 43 of L1S, carry weather and disaster information from JMA. The specification is IS-QZSS-DCR. A DCR report inherits from `dcr.Base`.

There is a class for each kind of disaster. Every class has these common fields.
| Field | Type |
|---|---|
| `version` | `int` |
| `report_classification` | `str` |
| `report_classification_en` | `str` |
| `report_classification_no` | `int` |
| `disaster_category` | `str` |
| `disaster_category_en` | `str` |
| `disaster_category_no` | `int` |
| `report_time` | `datetime` |
| `information_type` | `str` |
| `information_type_en` | `str` |
| `information_type_no` | `int` |

`decode()` and `decode_stream()` return a report of one of the following classes.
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

## dcr.EarthquakeEarlyWarning
`dcr.EarthquakeEarlyWarning` is the report of an Earthquake Early Warning. Its `disaster_category_no` is 1. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `long_period_ground_motion_lower_limit` | `str \| None` |
| `long_period_ground_motion_lower_limit_raw` | `int` |
| `long_period_ground_motion_upper_limit` | `str \| None` |
| `long_period_ground_motion_upper_limit_raw` | `int` |
| `notifications_on_disaster_prevention` | `list[str]` |
| `notifications_on_disaster_prevention_raw` | `list[int]` |
| `occurrence_time_of_earthquake` | `datetime \| None` |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` |
| `depth_of_hypocenter` | `str` |
| `depth_of_hypocenter_raw` | `int` |
| `magnitude` | `str` |
| `magnitude_raw` | `int` |
| `assumptive` | `bool` |
| `seismic_epicenter` | `str` |
| `seismic_epicenter_raw` | `int` |
| `seismic_intensity_lower_limit` | `str` |
| `seismic_intensity_lower_limit_raw` | `int` |
| `seismic_intensity_upper_limit` | `str` |
| `seismic_intensity_upper_limit_raw` | `int` |
| `eew_forecast_regions` | `list[str]` |
| `eew_forecast_regions_raw` | `list[int]` |

## dcr.Hypocenter
`dcr.Hypocenter` is the report of information on a hypocenter. Its `disaster_category_no` is 2. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `notifications_on_disaster_prevention` | `list[str]` |
| `notifications_on_disaster_prevention_raw` | `list[int]` |
| `occurrence_time_of_earthquake` | `datetime \| None` |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` |
| `depth_of_hypocenter` | `str` |
| `depth_of_hypocenter_raw` | `int` |
| `magnitude` | `str` |
| `magnitude_raw` | `int` |
| `seismic_epicenter` | `str` |
| `seismic_epicenter_raw` | `int` |
| `coordinates_of_hypocenter` | `str` |
| `coordinates_of_hypocenter_raw` | `Coordinates` |

## dcr.SeismicIntensity
`dcr.SeismicIntensity` is the report of information on seismic intensity. Its `disaster_category_no` is 3. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `occurrence_time_of_earthquake` | `datetime \| None` |
| `occurrence_time_of_earthquake_raw` | `DayHourMinute` |
| `seismic_intensities` | `list[str]` |
| `seismic_intensities_raw` | `list[int]` |
| `prefectures` | `list[str]` |
| `prefectures_raw` | `list[int]` |

## dcr.NankaiTroughEarthquake
`dcr.NankaiTroughEarthquake` is the report of the Nankai Trough earthquake information. Its `disaster_category_no` is 4. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `information_serial_code` | `str` |
| `information_serial_code_raw` | `int` |
| `text_information` | `bytes` |
| `page_number` | `int` |
| `total_page` | `int` |

The text of the Nankai Trough earthquake information comes in several pages. azarashi gathers the pages it receives and puts the text together.
It does so for each announcement. Pages with the same report time, classification, information type, serial code and total page are taken to be of the same announcement.
Within a process, the pages of an announcement are put together whichever stream or thread they came on. With several receivers at once, the others make up for the pages that one of them misses.
azarashi waits for further pages of only the eight announcements that a page came for last. When a page of an older one comes later, that announcement begins anew.

`text_information` is the bytes of the one page that the message of the report carried.
Read the text with `extract_text_information()` or `str(report)`. Both make it from the pages of the same announcement that have come by then.
So once the later pages have come, the whole text can also be read from a report received before.
Until all pages are there, they give a string such as `受信中 (3) [2/5]` in place of the text: receiving, page 3, 2 of 5 pages received.
`completed` is `True` once every page of the announcement of the report is there.

`decode_stream()` passes on a report when a message comes on its stream. When a page received on another stream completes the text, it does so when the next page of the announcement comes on this one.
With `unique` it does not pass on a page that has come before. If the pages of another stream have completed the text, though, it passes it on once more.
To learn of the completed text at once, whichever stream completed it, give every stream the same function. [Several Receivers](api.md#several-receivers) has an example.

## dcr.Tsunami
`dcr.Tsunami` is the report of a tsunami warning or advisory. Its `disaster_category_no` is 5. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `notifications_on_disaster_prevention` | `list[str]` |
| `notifications_on_disaster_prevention_raw` | `list[int]` |
| `tsunami_warning_code` | `str` |
| `tsunami_warning_code_raw` | `int` |
| `expected_tsunami_arrival_times` | `list[datetime \| None]` |
| `expected_tsunami_arrival_times_raw` | `list[DayHourMinute]` |
| `expected_tsunami_arrival_time_types` | `list[str]` |
| `expected_tsunami_arrival_time_types_en` | `list[str]` |
| `tsunami_heights` | `list[str]` |
| `tsunami_heights_raw` | `list[int]` |
| `tsunami_forecast_regions` | `list[str]` |
| `tsunami_forecast_regions_raw` | `list[int]` |

## dcr.NorthwestPacificTsunami
`dcr.NorthwestPacificTsunami` is the report of the Northwest Pacific Tsunami information. Its `disaster_category_no` is 6. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `tsunamigenic_potential_en` | `str` |
| `tsunamigenic_potential_raw` | `int` |
| `expected_tsunami_arrival_times` | `list[datetime \| None]` |
| `expected_tsunami_arrival_times_raw` | `list[DayHourMinute]` |
| `expected_tsunami_arrival_time_types_en` | `list[str]` |
| `tsunami_heights_en` | `list[str]` |
| `tsunami_heights_raw` | `list[int]` |
| `coastal_regions_en` | `list[str]` |
| `coastal_regions_raw` | `list[int]` |

## dcr.Volcano
`dcr.Volcano` is the report of information on a volcano. Its `disaster_category_no` is 8. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `ambiguity_of_activity_time_no` | `int` |
| `activity_time` | `datetime \| None` |
| `activity_time_raw` | `DayHourMinute` |
| `volcanic_warning_code` | `str` |
| `volcanic_warning_code_raw` | `int` |
| `volcano_name` | `str` |
| `volcano_name_raw` | `int` |
| `local_governments` | `list[str]` |
| `local_governments_raw` | `list[int]` |

## dcr.AshFall
`dcr.AshFall` is the report of an ash fall forecast. Its `disaster_category_no` is 9. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `activity_time` | `datetime \| None` |
| `activity_time_raw` | `DayHourMinute` |
| `ash_fall_warning_type` | `str` |
| `ash_fall_warning_type_raw` | `int` |
| `volcano_name` | `str` |
| `volcano_name_raw` | `int` |
| `expected_ash_fall_times` | `list[str]` |
| `expected_ash_fall_times_raw` | `list[int]` |
| `ash_fall_warning_codes` | `list[str]` |
| `ash_fall_warning_codes_raw` | `list[int]` |
| `local_governments` | `list[str]` |
| `local_governments_raw` | `list[int]` |

## dcr.Weather
`dcr.Weather` is the report of a weather warning. Its `disaster_category_no` is 10. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `weather_warning_state` | `str` |
| `weather_warning_state_raw` | `int` |
| `weather_related_disaster_sub_categories` | `list[str]` |
| `weather_related_disaster_sub_categories_raw` | `list[int]` |
| `weather_forecast_regions` | `list[str]` |
| `weather_forecast_regions_raw` | `list[int]` |

## dcr.Flood
`dcr.Flood` is the report of a flood forecast. Its `disaster_category_no` is 11. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `flood_warning_levels` | `list[str]` |
| `flood_warning_levels_raw` | `list[int]` |
| `flood_forecast_regions` | `list[str]` |
| `flood_forecast_regions_raw` | `list[int]` |

## dcr.Typhoon
`dcr.Typhoon` is the report of information on a typhoon. Its `disaster_category_no` is 12. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `reference_time` | `datetime \| None` |
| `reference_time_raw` | `DayHourMinute` |
| `reference_time_type` | `str` |
| `reference_time_type_raw` | `int` |
| `elapsed_time_from_reference_time` | `str` |
| `elapsed_time_from_reference_time_raw` | `int` |
| `typhoon_number` | `str` |
| `typhoon_number_raw` | `int` |
| `typhoon_scale_category` | `str` |
| `typhoon_scale_category_raw` | `int` |
| `typhoon_intensity_category` | `str` |
| `typhoon_intensity_category_raw` | `int` |
| `coordinates_of_typhoon` | `str` |
| `coordinates_of_typhoon_raw` | `Coordinates` |
| `central_pressure` | `str` |
| `central_pressure_raw` | `int` |
| `maximum_wind_speed` | `str` |
| `maximum_wind_speed_raw` | `int` |
| `maximum_gust_wind_speed` | `str` |
| `maximum_gust_wind_speed_raw` | `int` |

## dcr.Marine
`dcr.Marine` is the report of a marine warning. Its `disaster_category_no` is 14. Besides the common fields above, it has these.
| Field | Type |
|---|---|
| `marine_warning_codes` | `list[str]` |
| `marine_warning_codes_raw` | `list[int]` |
| `marine_forecast_regions` | `list[str]` |
| `marine_forecast_regions_raw` | `list[int]` |

## Example
This example decodes an Earthquake Early Warning. `decode()` returns a report. Give it to `print()` to see it as readable text. The text is in Japanese; `report.get_text('en')` gives it in English.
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
`get_params()` gives the fields of a report as a dictionary. Every time in it is a `datetime` with the UTC time zone. In the text of `str()` the times are in JST.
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
When a value cannot be read as a time, the field of that time is `None`. The day, hour and minute as received stay in the field whose name ends in `_raw`: for `occurrence_time_of_earthquake`, in `occurrence_time_of_earthquake_raw`. Only the report time, `report_time`, does not become `None`: a value that cannot be read raises `AzarashiInvalidMessageError`.

To see whether you have received the same message twice, compare the reports with `==`. `msg2` below differs from `msg` only in the preamble and in the last bits, which are not in `raw`.
```python
>>> msg2 = '$QZQSM,55,9AAF89A820000324000050400548C5E2C000000003DFF8001C0000123FB3EB0*03'
>>> report2 = azarashi.decode(msg2, 'nmea')
>>> report == report2
```
```
True
```

## Tsunami Forecast Records

`Tsunami.forecasts` returns a `tuple[TsunamiForecast, ...]`.
With it you can read one record for each region, instead of putting regions, heights and arrival times together by their index.

```python
if isinstance(report, azarashi.reports.dcr.Tsunami):
    for forecast in report.forecasts:
        print(forecast.region, forecast.height,
              forecast.arrival_time or forecast.arrival_time_type)
```

`TsunamiForecast` is a data class in `azarashi.reports.dcr`.

| Field | Type | Content |
|---|---|---|
| `region` | `str` | the name of the tsunami forecast region |
| `region_code` | `int` | the code of the region as received |
| `height` | `str` | the name of the tsunami height, which can also be 「不明」 (Unknown) or 「該当情報なし」 (No data) |
| `height_code` | `int` | the code of the height as received |
| `arrival_time` | `datetime \| None` | the expected arrival time. `None` when the tsunami is presumed to have arrived, when there is no information, or for a value that is not in the table. |
| `arrival_time_raw` | `DayHourMinute` | the day, hour and minute as received |
| `arrival_time_type` | `str` | the kind of arrival time: 「津波の到達予想時刻」 (expected arrival time), 「津波到達中と推測」 (Tsunami arrival expected), 「該当情報なし」 (No data), or the name of a value that is not in the table |

The records of `forecasts` are copies of the values in the lists of the report. Changing a record does not change the report.
If you change the lists of regions, heights and arrival times so that their lengths differ, `forecasts` raises `ValueError`.
`forecasts` is not in the dictionary of `get_params()`.
