[azarashi](../README.md) / JSON

English | [日本語](json.ja.md)

# JSON Output v2

This document describes the format of a report as JSON. You get the JSON with `to_json_dict()` and `to_ndjson()` of a report, and with `--json` of the azarashi command. [Record](#record) shows it as a whole.

- [JSON Schema](../azarashi/json/schemas/report-v2.schema.json): Draft 2020-12. It defines all 19 report types
- [Code tables](json/code-tables-v2.json): the names of all codes
- [Complete examples, formatted](json/report-v2.examples.pretty.json)
- [The same as NDJSON](json/report-v2.examples.ndjson)

## API

```python
import sys
import azarashi

report = azarashi.decode(sentence, 'nmea')
record = report.to_json_dict()
sys.stdout.write(report.to_ndjson())
schema = azarashi.json_schema()
tables = azarashi.json_code_tables()
```

- `report.to_json_dict()`: turns the report into a dictionary for JSON. This document calls that dictionary a record.
- `report.to_ndjson()`: turns the record into a string of one line of JSON, with a newline at the end.
- `json_schema()`: returns the JSON Schema as a dictionary.
- `json_code_tables()`: returns the [code tables](#code-tables) as a dictionary.

The type of the dictionaries is `dict[str, JsonValue]`. `JsonValue` is the type of a JSON value, and can be imported from `azarashi`. Changing a dictionary that was returned does not change the report.

## CLI

```shell
$ azarashi nmea --input messages.log --json > reports.ndjson
$ azarashi ublox --input /dev/ttyUSB0 --json --unique
```

[CLI](cli.md#json-output) describes the output and how errors are handled.

## Record

```json
{
  "schema_version": 2,
  "type": "qzss.dcx.l_alert",
  "is_test": false,
  "message_id": "qzss.dcx:cde14816c7200000000000000000002a334000000000000010",
  "series": {"lifecycle": "all_clear", "key": "111.1.36.43213"},
  "reception": {
    "at": "2026-03-07T06:00:00.000Z",
    "satellite": {"system": "qzss", "prn": 185},
    "nmea": "$QZQSM,57,C6B084CDE14816C7200000000000000000002A33400000000000001112B9590*70"
  },
  "texts": {"en": "### DCX Message - L-Alert ###\n..."},
  "data": {"...": "..."}
}
```

A key that is not there and a value that is `null` mean different things.

- A key is not there: the item does not apply to this record. This document says that the key is "left out". An Earthquake Early Warning, for example, leaves out `series.key`.
- The value is `null`: the item applies, but its value is not known. For example, `reception.satellite` is `null` when the input does not tell the satellite.

| Key | What it tells | Content |
|---|---|---|
| `schema_version` | which version of the format | the integer `2` |
| `type` | what the report is | a fixed identifier such as `qzss.dcr.tsunami` |
| `is_test` | whether it is a training or a test | a truth value |
| `message_id` | which message it is | the same for reports equal by `==`. See [Duplicates](#duplicates). |
| `series` | how it relates to other messages | see [Series](#series). Left out for a report that relates to none. |
| `reception` | when and from which satellite it was received | values that change with each reception |
| `texts` | what it says | the text in each language |
| `data` | its content, item by item | defined for each type |

`is_test` is `true` when the report classification of DCR is 7 (Training/Test), and when A1 of DCX and EWSS is 0 (Test). The null message of DCX (`qzss.dcx.null`) has no warning, so its `is_test` is always `false`.

### Reception

| Key | Content |
|---|---|
| `at` | the reception time in UTC, to the millisecond, ending in `Z` |
| `satellite` | `{"system": "qzss", "prn": 186}`, or `null` when not known. For EWSS, `system` is `galileo` and `prn` is the number of the Galileo satellite. |
| `nmea` | the sentence that azarashi made: QZQSM for DCR and DCX, and GARLM for EWSS. It has no newline at the end. |

A QZQSM sentence has the form `$QZQSM,<satellite ID>,<63 hexadecimal digits of the message>*<checksum>`. The satellite ID is the lower six bits of the L1S PRN, written in decimal: 55 for PRN183. When the input does not tell the satellite, the satellite ID is 55. See `satellite` for the satellite that the message came from.

A GARLM sentence has the form `$GARLM,<the first 15 hexadecimal digits of the message>,<hours, minutes and seconds of the reception time>,5,<the other 24 digits>*<checksum>`. It does not have the number of the satellite, so `satellite` is `null` for a report made from one.

### Texts

`texts` holds the text by language code. Its content is the same as that of `report.get_texts()`.

| Report | `ja` | `en` |
|---|---|---|
| DCR | yes | yes |
| Nankai Trough earthquake information of DCR | yes | no |
| Northwest Pacific Tsunami information of DCR | no | yes |
| DCX, EWSS | no | yes |

`en` does not have the Japanese lines of `str(report)`, marked "(ja)". The Japanese instructions and place names are in `labels.ja` of the codes in `data`.

## Duplicates

Satellites send the same message many times. `message_id` is a string that is the same for messages with the same content, whichever satellite they came from. Two reports have the same `message_id` exactly when they are equal by `==`.

```text
qzss.dcr:af89a820000324000050400548c5e2c000000003dff8001c000010
qzss.dcx:0de102111de000000000000000000001134000000000000000
galileo.ewss:4d848e8835808cbf27865c1ccf026000
```

A `message_id` is the system and kind of message, a colon, and `raw` of the report in hexadecimal. `raw` is the following part of the message. The bits left over in the last byte are 0.

| Message | Part in `raw` | Length of `raw` |
|---|---|---|
| DCR | from the Message Type to Vn (Version Number) | 27 bytes (54 digits) |
| DCX | from A1 of the CAMF to Vn | 25 bytes (50 digits) |
| EWSS | from A1 to A18 of the CAMF | 16 bytes (32 digits) |

Different announcements can have the same `message_id` too. The times in a message have no year in DCR, and no date in DCX and EWSS. If all else is the same, these two, for example, have the same `message_id`.

- DCR: an announcement of 10:00 on 10 March 2026, and one of 10:00 on 10 March 2027
- DCX and EWSS: a warning in one week that "begins at 13:00 on Monday", and one in the next week that "begins at 13:00 on Monday"

`data.report_time.value` of DCR and `data.onset.value` of DCX and EWSS have the year or date completed from the reception time. Compare these values too to judge whether it is another announcement. The value of `onset`, however, [changes with the week of reception](#time) even for the same warning. For a warning without an onset (A7 is 0), it is `null`.

## Series

`lifecycle` tells whether the report is an issue, a correction, a cancellation, an update or an all clear.

| Report | Code behind it | `lifecycle` |
|---|---|---|
| DCR | information type is 0 (Issue) | `issue` |
| DCR | information type is 1 (Correction) | `correction` |
| DCR | information type is 2 (Cancellation) | `cancellation` |
| DCR | an information type that is not in the table | `null` |
| DCX, EWSS | A1 is 1 (Alert) | `issue` |
| DCX, EWSS | A1 is 2 (Update) | `update` |
| DCX, EWSS | A1 is 3 (All Clear) | `all_clear` |

Tests of DCX and EWSS (A1 is 0) and the null message of DCX leave out `lifecycle`.

`key` is a string that tells which warning an update or an all clear is about. Reports about the same warning have the same `key`. It joins with `.` the values of the items by which the specification tells warnings apart.

| Report | What `key` is made of | Example |
|---|---|---|
| L-Alert and information from local governments of DCX | A2, A3, A4, EX1 | `111.1.36.43213` |
| J-Alert of DCX | A2, A3, A4 | `111.2.95` |
| EWSS | A2, A3, A4, A6, A7 | `108.4.71.0.2101` |
| Nankai Trough earthquake information of DCR | report time, report classification, information type, kind of information, number of pages | `2026-08-21T01:35Z.7.0.5.27` |

The items are defined in IS-QZSS-DCX-004, 4.2.3.1, for DCX, and in CAMF Issue 1.2, 3.4, for EWSS.

`111.1.36.43213` in the table is a warning of an earthquake (A4=36) for Uki City in Kumamoto Prefecture (EX1=43213), issued by L-Alert (A3=1) in Japan (A2=111).

Note these points when you use `key`.

- `key` of DCX and EWSS has no date. Another warning on another day can have the same `key`, so take the reception time into account too.
- A test can have the same `key` as a warning. Check `is_test` first.
- One announcement of the Nankai Trough earthquake information comes in several pages. All its pages have the same `key`.
- Reports that are not in the table have no `key`.

A report with neither `lifecycle` nor `key` leaves out `series`.

## Status

Every code, quantity, time, position and ellipse in `data` has a `status`. Before you use a value, check that its `status` is `valid`.

| `status` | Meaning |
|---|---|
| `valid` | a value to use as it is |
| `assumed` | a provisional value: the depth and magnitude of the assumptive hypocenter in an Earthquake Early Warning |
| `special` | a special value that the specification defines. It cannot be used as a value. `labels` has its meaning. |
| `undefined` | a code that is not in the table |

`special` codes are, for example:

- The value is not known: 「不明 / Unknown」
- There is no value: 「なし / None」, 「該当情報なし / No data」, 「指示なし / No instruction」
- A value that the specification assigned to say that there is none: "Not used"
- JMA sends a value that is not in the table: 「その他の警報 / Other Warning」, 「北海道のその他の市町村」 (other municipalities of Hokkaido) and so on
- The activity time of a volcano is known only to the month or the year (Du is 6 or 7)

## Codes and Labels

```json
{
  "status": "valid",
  "code": "610",
  "table": "qzss.dcr.tsunami_forecast_region",
  "labels": {"ja": "高知県", "en": "Kochi Prefecture"}
}
```

`code` is the code as received, and `table` the name of the table that defines it. `code` is a decimal string, in the same form as the keys of the [code tables](#code-tables). This document calls such an object a code object.

`table` is `<name of the specification>.<name of the table>`. A table whose content depends on a country or a version goes on with `.` and the country or version.

| `table` | Table |
|---|---|
| `qzss.dcr.<name of the table>` | a DCR table, such as `qzss.dcr.tsunami_height` |
| `camf.a1_message_type` and others | A1 to A10, A17, C7 to C10 and D1 to D36 of the CAMF |
| `camf.a3_provider_identifier.country_N` | the providers that country N in A2 assigns |
| `camf.a11_instruction_library.international.version_V.list_a`, `camf.a11_instruction_library.international.version_V.list_b` | List A and List B of version V of the international library (A9=0) of the CAMF |
| `camf.a11_instruction_library.country_N.version_V` | version V of the library of country N (A9=1) |
| `camf.c10_instruction_library_for_second_ellipse.version_V` | the instructions of C10 in version V. The table for V=0 is `camf.c10_instruction_library_for_second_ellipse`, without `.version_0`. |
| `qzss.dcx.ex1_target_area_code` | the area codes of EX1 of DCX. The area codes of EX9 when EX8=1 are in the same table. |
| `qzss.dcx.ex2_evacuate_direction_type` | EX2 of DCX |
| `qzss.dcx.ex9_target_area_code_list` | the prefectures of EX9 of DCX. `code` is the number of the prefecture, from 1 for Hokkaido to 47 for Okinawa, the same as the prefecture code of DCR. |

N and V are the code values as transmitted.

`labels` has the name of the code: `ja` in Japanese and `en` in English. It has only the languages in which there is a name. For an `undefined` code, `labels` is `{}`.

The English of DCR is the wording that JMA publishes. Where JMA has none, azarashi has translated it. The [English Translation Policy](english-translation-policy.md) lists what it translated. A sentence of the notifications on disaster prevention that azarashi translated ends in `(Translated by azarashi)`. If the two languages differ, the Japanese is authoritative.

These are the `status` and `labels` of codes that stand for "no instruction" and the like.

| Item | Code | `status` | `labels` |
|---|---|---|---|
| A11 of the Japanese library | 0 | `special` | `{"ja": "指示なし", "en": "No instruction"}` |
| List A and List B of the international library, C10 | 0 | `special` | `{"en": "No instruction"}` |
| List B of the international library | 29, 30 | `undefined` | `{}` |
| A4, and A3 of Japan, Australia, Fiji and Thailand | 0 | `special` | `{"en": "Not used"}` |

For a version or a country that azarashi does not support, code 0 is `undefined` too.

### Instruction

`data.instruction` has the library in A9 (`library`), the version in A10 (`library_version`) and the instruction in A11 (`content`). For the international library (A9=0), `content.list_a` and `content.list_b` are each a code object of five bits. Each has `identifier`, the name of the instruction in the CAMF, such as `IC-A-04` or `IC-B-02`. For a version in A10 that azarashi does not support, `status` of both is `undefined` and `identifier` is `null`. `source.a11` is the integer of the whole ten bits before they are split.

For the library of a country (A9=1), `content` is a code object of the whole ten bits. `identifier` and `source` are left out.

## Code Tables

The code tables are one JSON with the names of all codes. Look them up by `table` and `code` of a record. The file is [docs/json/code-tables-v2.json](json/code-tables-v2.json), and in Python `json_code_tables()` gives them.

`status` and `labels` are the same as in a record. The exception is the depth and magnitude of the assumptive hypocenter in an Earthquake Early Warning, which are `valid` in the code tables and `assumed` in a record.

```json
{
  "schema_version": 2,
  "tables": {
    "qzss.dcr.seismic_intensity_lower_limit": {
      "source": "IS-QZSS-DCR-017 Table 4.1.2-8",
      "codes": {
        "1": {"status": "valid", "labels": {"ja": "震度0", "en": "Seismic intensity of 0"}},
        "15": {"status": "special", "labels": {"ja": "不明", "en": "Unknown"}}
      }
    }
  }
}
```

| Key | Content |
|---|---|
| `source` | the table of the specification that defines the codes |
| `codes` | `status` and `labels` of each code in the table. `status` is `valid` or `special`. |

A larger code does not mean a larger value. For example, code 15 of the domestic tsunami height, 「その他の津波の高さ / Other Tsunami Height」, is not higher than code 6, 「10m超 / Over 10 m」. To compare values, use `value` and `range` of the [quantity](#quantities).

The code tables do not have the tables of a country or a version that azarashi does not support. In a record, a code of such a table has the `status` `undefined` and the `labels` `{}`.

## Quantities

A value whose code stands for a number, such as a depth or a height, is a code object with the number added.

```json
{
  "status": "valid",
  "value": 40,
  "unit": "km",
  "code": "40",
  "table": "qzss.dcr.depth_of_hypocenter",
  "labels": {"ja": "40km", "en": "40 km"}
}
```

| Key | Content |
|---|---|
| `value` | the one number that the code stands for |
| `range` | the range that the code stands for: `{"lower": number, "upper": number}`. A side that is open is `null`. |
| `unit` | the unit in UCUM. `Cel` is ℃, and `"1"` is a number without a unit, such as a magnitude or a factor. |
| `relative_to` | for a factor or a relative angle, what the value is relative to: an item of the same record. Only D4 and C7 to C9 of the CAMF have it. |

An object never has both `value` and `range`. For a `special` code such as 「不明 / Unknown」, and for an `undefined` code, `value` is `null`. For a `valid` code that no number expresses, such as "Huge" and "High" of the Northwest Pacific tsunami height, both `value` and `range` are left out. Whether a range includes its ends is told by the wording of `labels`, such as "less than" and "over".

There is one exception. Code 126 of the magnitude of a hypocenter, 「不明(8.0より大きい) / Unknown (Over 8.0)」, has the `status` `special` and the `range` `{"lower": 8, "upper": null}`.

### Tsunami Height

These are the classes and ranges of a domestic tsunami. h is the height of the tsunami in metres.

| Code | Label | Range |
|---|---|---|
| 1 | 0.2m未満 / Less than 0.2 m | h < 0.2 |
| 2 | 1m / 1 m | 0.2 ≤ h ≤ 1 |
| 3 | 3m / 3 m | 1 < h ≤ 3 |
| 4 | 5m / 5 m | 3 < h ≤ 5 |
| 5 | 10m / 10 m | 5 < h ≤ 10 |
| 6 | 10m超 / Over 10 m | 10 < h |
| 13 / 14 | 該当情報なし / No data, 不明 / Unknown | `special`, `value` is `null` |
| 15 | その他の津波の高さ / Other Tsunami Height | `special`, `value` is `null` |

The limits of the ranges are those of [JMA's classes of height](https://www.jma.go.jp/jma/kishou/know/jishin/joho/tsunamiinfo.html) (in Japanese).

For codes 1 to 4 of the Northwest Pacific tsunami height, `range` is the range in the table of the specification, such as 0.3 to 1. `range` of 508, "More than 10m", is `{"lower": 10, "upper": null}`. `status` of 511, "Unknown", is `special`.

### Hazard Details

Of the details by hazard in the CAMF, D1 to D36, the twelve items that stand for a number or a range of numbers have the same form.

| Item | Form | Unit |
|---|---|---|
| D1 magnitude | `range` | `1` |
| D3 direction from the centre of the main ellipse to the epicentre | `value` | `deg` |
| D4 distance from the centre of the main ellipse to the epicentre | `value` | `1`, in lengths of the semi-major axis of the main ellipse. In km it is `value` × `main_ellipse.value.semi_major_axis_km`. |
| D5 wave height | `range` | `m` |
| D6 temperature | `range` | `Cel` (℃) |
| D8 wind speed | `range` | `km/h` |
| D9 rainfall | `range` | `mm/h` |
| D13 visibility | `range` | `m` |
| D14 snow depth | `range` | `cm` |
| D26 cases per 100,000 inhabitants | `range` | `1` |
| D27 noise | `range` | `dB` |
| D29 estimated duration of an outage | `range` | `min` |

The tables of the specification have ranges with a gap between one and the next, such as `1.0-1.9` and `2.0-2.9`. azarashi closes the gaps: the upper limit of a range is the lower limit of the next. For example, `range` of "1.0-1.9" in D1 is `{"lower": 1.0, "upper": 2.0}`, and that of "6km/h < v < 11km/h" in D8 is `{"lower": 6, "upper": 12}`. D26, a whole number of people, keeps the ranges of the specification.

Items whose unit differs within a table are given in one unit: visibility in metres, and the duration of an outage in minutes.

The seismic coefficient in D2 is a grade of the Japanese seismic intensity scale, such as 5 lower and 5 upper, so azarashi gives it as a code and not as a number. The other items that are not in the table above are classes and not numbers, and are given as codes too.

## Time

```json
{
  "status": "valid",
  "value": "2026-08-21T00:01:00Z",
  "precision": "minute",
  "source": {"day": 21, "hour": 0, "minute": 1}
}
```

| Key | Content |
|---|---|
| `value` | the date and time in UTC, ending in `Z`. `null` unless `status` is `valid`. |
| `precision` | how precisely the time is known: `minute`, `hour` or `day` |
| `labels` | what a `special` time means |
| `source` | the part of the message that has the time. It is there whatever the `status`. |

`precision` is there only when `status` is `valid`.

azarashi completes the year, month or week that a message lacks from these times.

| Field | Possible `status` | `source` | Completed from |
|---|---|---|---|
| `report_time` | `valid` | month, day, hour, minute | `reception.at` |
| `occurrence_time`, `reference_time`, `activity_time` of an ash fall | `valid`, `undefined` | day, hour, minute | `report_time` |
| `activity_time` of a volcano | `valid`, `special`, `undefined` | day, hour, minute | `report_time` |
| `arrival` of a tsunami and a Northwest Pacific tsunami | `valid`, `special`, `undefined` | day, hour, minute | `report_time` |
| `onset` of DCX and EWSS | `valid`, `special`, `undefined` | week, minute of the week | `reception.at` |

When the time in the message has a value that is not a time, `status` is `special` and `labels` has its meaning.

| Field | `labels` |
|---|---|
| `arrival` of a tsunami | 「津波到達中と推測 / Tsunami arrival expected」 and 「該当情報なし / No data」 |
| `arrival` of a Northwest Pacific tsunami | `Arrived or Unknown` |
| `activity_time` of a volcano | the name of Du when it is 6 or 7, such as `Approximate time (month)` |
| `onset` of DCX and EWSS | `Not used` (A7 is 0) |

`precision` of `activity_time` of a volcano depends on the ambiguity of the time, Du: `minute` for 0 to 3, `hour` for 4, and `day` for 5. A volcano record always has `activity_time_ambiguity` too. It is the code object of Du, in the table `qzss.dcr.ambiguity_of_activity_time`. The English labels of that table are the words of the DCR specification. There is no Japanese table, so `labels` has no `ja`.

Take `onset` of DCX and EWSS from `value` of the warning that came first. In an update or an all clear that comes in a later week, it can be a week or more too late, even when `status` is `valid`. The message has only "this week" or "next week" (A6), and that does not change in an update or an all clear.

## Regions, Forecasts and Positions

Items that are repeated for regions are arrays with one object for each region. The elements of `forecasts` of a tsunami always have `region`, `arrival` and `height`. The elements of the arrays of other warnings also have the region and its warning together. Those of `warnings` of a flood are `{region, warning}` too.

`target_regions` of DCX is an array of code objects of regions. When EX1 is 0, no target area is given, so `target_regions` is an empty array. When there is a `main_ellipse` too, the ellipse is the area that the warning is for, and `target_regions` has the municipality it belongs to. The ellipse can be larger or smaller than the municipality. Whether a code of EX9 is a prefecture or a municipality depends on EX8. A prefecture is a code of the table `qzss.dcx.ex9_target_area_code_list`, and a municipality one of `qzss.dcx.ex1_target_area_code`, the same as in EX1.

A position of DCR has this form.

```json
{
  "status": "valid",
  "value": {"latitude": 26.6, "longitude": 127.6},
  "unit": "deg",
  "source": {
    "latitude_hemisphere": 0, "latitude_degrees": 26, "latitude_minutes": 36, "latitude_seconds": 0,
    "longitude_hemisphere": 0, "longitude_degrees": 127, "longitude_minutes": 36, "longitude_seconds": 0
  }
}
```

Latitudes and longitudes are signed: north and east are positive. When the position in the message does not stand for a position, `status` is `undefined` and `value` is `null`. azarashi rounds latitudes and longitudes of DCR to nine decimal places, and the centres of ellipses of DCX and EWSS to six.

An ellipse of DCX and EWSS has this form.

```json
{
  "status": "valid",
  "value": {
    "centre": {"latitude_deg": 5.11284, "longitude_deg": 95.769926},
    "semi_major_axis_km": 165.324,
    "semi_minor_axis_km": 90.407,
    "azimuth_deg": -45.0
  },
  "source": {"centre_latitude": 34629, "centre_longitude": 100404, "semi_major_axis": 22, "semi_minor_axis": 20, "azimuth": 16}
}
```

Lengths of axes in `value` are in km, and coordinates and angles in degrees. The unit is at the end of the name of the key. Angles follow the specification: 0 is east, and they grow from east to north. Do not take them for navigational bearings, which start from north.

A latitude can go beyond ±90 degrees, and a longitude beyond ±180. The centre of a refined ellipse adds the small corrections of C1 and C2, at most about 0.0024 degrees, to the centre of the main ellipse, so it can go slightly beyond a pole or the longitude of 180 degrees. The longitude of the centre of an additional ellipse is 45 to 225 degrees, as EX4 counts from 45 degrees east. The centre of the hazard is up to 10 degrees away from the centre of the main ellipse, so its latitude goes up to ±100 degrees and its longitude up to ±190. `azimuth_deg` of every ellipse is at least -90 and less than 90 degrees.

`source` of an ellipse holds the transmitted codes that the ellipse was made from. Which fields they are of depends on the ellipse: A12 to A16 for `main_ellipse`, C1 to C4 and A16 for `specific_settings.refined_ellipse`, and EX3 to EX7 for `evacuation.ellipse`.

`specific_settings` has `type`, the code object of A17, and one group of that kind.

| A17 | Group | Content |
|---|---|---|
| 0 | `refined_ellipse` | the refined ellipse |
| 1 | `hazard_centre` | the centre of the hazard. `source` has the codes relative to the centre of the main ellipse (C5 and C6). |
| 2 | `second_ellipse` | a second ellipse made from the main one, as in the table below |
| 3 | `hazard_details` | details by hazard |

The second ellipse is made by moving the main ellipse, scaling it, and turning it around the centre of the main ellipse. Its centre is turned too (CAMF Issue 1.2, 3.7.3, Figures 8 to 11).

| Key | CAMF | Form | Unit | `relative_to` | Meaning |
|---|---|---|---|---|---|
| `shift` | C7 | quantity | `1` | `main_ellipse.semi_major_axis` | the distance from the centre of the main ellipse to that of the second. In km it is `value` × `main_ellipse.value.semi_major_axis_km`. `bearing` gives the direction. |
| `scale_factor` | C8 | quantity | `1` | `main_ellipse` | the factor for the axes. The semi-major axis of the second ellipse is `value` × `semi_major_axis_km`, and the semi-minor axis `value` × `semi_minor_axis_km`. |
| `bearing` | C9 | quantity | `deg` | `main_ellipse.azimuth` | the angle by which it is turned from the azimuth of the main ellipse. `main_ellipse.value.azimuth_deg` + `value` (from east to north) is both the azimuth of the second ellipse and the direction of its centre from the centre of the main ellipse. |
| `instruction` | C10 | code | | | the instruction for people in the second ellipse |

The JSON does not have the latitude and longitude of the centre of the second ellipse, or the lengths of its axes. Work them out as the table says.

`evacuation` has an additional ellipse, `ellipse`, and the direction to evacuate, `direction`, the code object of EX2.

## Report Types and Field Mapping

This section shows the `type` of each report class, and the key of the JSON that each field of a report becomes.

These fields and methods of a report become keys outside of `data`.

| Report | JSON |
|---|---|
| `timestamp` | `reception.at` |
| `satellite_prn` | `reception.satellite` |
| `nmea` | `reception.nmea` |
| `raw` | `message_id` |
| `get_texts()` | `texts` |

### DCR

`data` of every DCR record has these keys.

| Report | Key in `data` |
|---|---|
| `version` | `version` |
| `report_time` | `report_time` |
| `report_classification_no` | `report_classification` |
| `information_type_no` | `information_type` |

`type` stands for the kind of disaster (`disaster_category_no`).

`version` of DCR is always `{"status": "valid", "value": 1}`.

`code` of a code object of DCR is the value of the `_raw` or `_no` field of the report as a decimal string. `labels` corresponds to the field of the report for display, such as `magnitude`.

Depending on the kind of disaster, `data` also has these keys.

| Class | `type` | Keys in `data` |
|---|---|---|
| `dcr.EarthquakeEarlyWarning` | `qzss.dcr.earthquake_early_warning` | `occurrence_time`, `depth`, `magnitude`, `epicenter`, `intensity_lower`, `intensity_upper`, `long_period_ground_motion_lower`, `long_period_ground_motion_upper`, `target_regions`, `notifications` |
| `dcr.Hypocenter` | `qzss.dcr.hypocenter` | `occurrence_time`, `depth`, `magnitude`, `epicenter`, `position`, `notifications` |
| `dcr.SeismicIntensity` | `qzss.dcr.seismic_intensity` | `occurrence_time`, `observations` (its elements have `region`, `intensity`) |
| `dcr.NankaiTroughEarthquake` | `qzss.dcr.nankai_trough_earthquake` | `information_serial`, `page` (it has `number`, `total`, `content_hex`) |
| `dcr.Tsunami` | `qzss.dcr.tsunami` | `warning`, `notifications`, `forecasts` (its elements have `region`, `height`, `arrival`) |
| `dcr.NorthwestPacificTsunami` | `qzss.dcr.northwest_pacific_tsunami` | `tsunamigenic_potential`, `forecasts` (its elements have `region`, `height`, `arrival`) |
| `dcr.Volcano` | `qzss.dcr.volcano` | `volcano`, `warning`, `activity_time`, `activity_time_ambiguity`, `target_regions` |
| `dcr.AshFall` | `qzss.dcr.ash_fall` | `volcano`, `warning_type`, `activity_time`, `forecasts` (its elements have `region`, `elapsed_time`, `warning`) |
| `dcr.Weather` | `qzss.dcr.weather` | `warning_state`, `warnings` (its elements have `region`, `warning`) |
| `dcr.Flood` | `qzss.dcr.flood` | `warnings` (its elements have `region`, `warning`) |
| `dcr.Typhoon` | `qzss.dcr.typhoon` | `reference_time`, `reference_time_type`, `elapsed_time`, `number`, `scale_category`, `intensity_category`, `position`, `central_pressure`, `maximum_wind_speed`, `maximum_gust_wind_speed` |
| `dcr.Marine` | `qzss.dcr.marine` | `warnings` (its elements have `region`, `warning`) |

The limits of long-period ground motion are a `special` code object when the code is 0, 「該当情報なし / No data」.

### CAMF

`data` of a DCX warning and of EWSS has keys for the items of the [CAMF](camf.md). Every warning has the keys from A1 to A11.

| Item of the CAMF | Key in `data` |
|---|---|
| A1 | `message_type` |
| A2 | `country` |
| A3 | `provider` |
| A4 | `hazard` |
| A5 | `severity` |
| A6, A7 | `onset` |
| A8 | `duration` |
| A9, A10, A11 | `instruction` |
| A12 to A16 | `main_ellipse` |
| A17, C1 to C4 | `specific_settings.refined_ellipse` |
| A17, C5, C6 | `specific_settings.hazard_centre` |
| A17, C7 to C10 | `specific_settings.second_ellipse` |
| A17, D1 to D36 | `specific_settings.hazard_details`. A key is the name of the field of the report without `d1_` and the like: `d1_magnitude_on_richter_scale` is `magnitude_on_richter_scale`. The twelve items that stand for numbers are quantities, the others codes. |

`message_type` is A1 of the CAMF, not the Message Type of L1S (43 or 44).

`hazard` has three code objects, `type`, `category` and `definition`. They look up the one code of A4 in three tables, so `code` is the same in all three.

### DCX

Depending on the class, `data` has these keys.

| Class | `type` | Keys besides those from A1 to A11 and `version` |
|---|---|---|
| `dcx.NullMsg` | `qzss.dcx.null` | none. `data` is `{}`, without the keys from A1 to A11 and `version` either. |
| `dcx.OutsideJapan` | `qzss.dcx.outside_japan` | `main_ellipse`, `specific_settings` |
| `dcx.LAlert` | `qzss.dcx.l_alert` | `target_regions`, `specific_settings`, and `main_ellipse` when the message has it |
| `dcx.JAlert` | `qzss.dcx.j_alert` | `target_regions` |
| `dcx.MTInfo` | `qzss.dcx.mt_info` | `target_regions`, `specific_settings`, and `main_ellipse` and `evacuation` when the message has them |
| `dcx.Unknown` | `qzss.dcx.unknown` | `main_ellipse`, `specific_settings` |

There is a `specific_settings` only when the message uses A17.

The items that only DCX has go to these keys.

| Item of DCX | Key in `data` |
|---|---|
| Vn | `version` |
| EX1 | `target_regions` |
| EX2 to EX7 | `evacuation` |
| EX8, EX9 | `target_regions` |
| SDMT and SDM (the satellite designation mask), EX10 (spare), and extended fields that a kind of message does not use | not in the output. The bits are in `reception.nmea`. |

`version` is `{"status": …, "value": …}`. How `status` is decided depends on the class.

- L-Alert, J-Alert and information from local governments: `valid` when `value` is 1, which the specification defines, and otherwise `undefined`.
- Information from organizations outside Japan: always `valid`.
- DCX of an unknown kind: always `undefined`.

`evacuation` is left out when EX3 to EX7 of the additional ellipse are all 0.

### EWSS

| Class | `type` | Keys in `data` |
|---|---|---|
| `ewss.EmergencyWarning` | `galileo.ewss.emergency_warning` | the keys from A1 to A11, `main_ellipse`, `specific_settings` |

`main_ellipse` and `specific_settings` are always there. There is no `version`, because EWSS has no Vn.

The bits of the 160 of EWSS that are not CAMF (the message code, the LRC and spare bits) are not in the output. The bits are in `reception.nmea`.

## Corrections, Cancellations and All Clears

An update or an all clear of L-Alert, J-Alert, the information from local governments and EWSS is about the warning of the report with the same `series.key`. Corrections and cancellations of DCR, and information from organizations outside Japan, have no item that ties them to the report they are about.

That a report is cancelled and that the warning itself ends are different things.

| Meaning | Report | Where to read it |
|---|---|---|
| the report is cancelled | DCR | `series.lifecycle` is `cancellation` (information type is 2) |
| the danger is over | DCX, EWSS | `series.lifecycle` is `all_clear` (A1 is 3) |
| the warning is cleared, for the whole warning | Weather | code 2 of `data.warning_state`, 「解除 / Cancel」 |
| the warning is cleared | Tsunami | code 2 of `data.warning`, 「警報解除 / Warning Lifted」 |
| the warning is cleared, by region | Flood | code 1 of `data.warnings[].warning`, 「警報解除 / Warning Lifted」 |
| the warning is cleared, by region | Marine | code 0 of `data.warnings[].warning`, 「海上警報解除 / Marine Warning Lifted」 |

## Nankai Trough Pages

`data.page` of a record is one page. `content_hex` has its text, the bytes of the UTF-8 in hexadecimal. A character can be cut at the end of a page, so join the pages in the order of their numbers and remove the bytes of `00` before you turn them into a string. The pages of an announcement have the same `series.key`.

`texts.ja` has the text put together from the pages received by the time of the conversion. It is the whole text once all pages are there.

## Validation and Versioning

To validate a record, give `json_schema()` to a validation library. Enable the validation of formats too. `to_json_dict()` does not validate. The schema validates only the form. It does not validate that a lower limit is not above the upper one, or that a name belongs to its code.

`$id` of the schema is `urn:azarashi:report:2`. It refers to no other schema.

`schema_version` is the version of the JSON format, a number apart from the version of azarashi. It is raised in these cases.

- The meaning, the form or the unit of an existing key changes
- An existing key gets a new value, such as a new kind of `status` or `lifecycle`
- A key is removed

It is not raised for these changes. A program should ignore a key or a `type` that it does not know.

- A key or a kind of report is added
- A new code is added to the code tables
- Wording for display is corrected

The support for [EWSS](ewss.md) is experimental, so records whose `type` begins with `galileo.` can change without a new `schema_version`. The schemas up to 0.17.1 do not accept EWSS records.

What is kept compatible is `report.to_json_dict()`, `report.to_ndjson()`, `azarashi.json_schema()`, `azarashi.json_code_tables()` and `azarashi.JsonValue`. The names in `azarashi.json` are not.
