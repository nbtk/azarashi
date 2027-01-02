[azarashi](../README.md) / JSON

English | [日本語](json.ja.md)

# JSON Output v3

This is the reference for the form of a report in JSON. `to_json_dict()` and `to_ndjson()` of a report give it, and so does the option `--json` of the command azarashi. [Record](#record) shows the whole.

- [JSON Schema](../azarashi/json/schemas/report-v3.schema.json): defines all 19 types of reports, in Draft 2020-12
- [Code tables](json/code-tables-v3.json): the names of all codes
- [Examples, formatted](json/report-v3.examples.pretty.json)
- [Examples in NDJSON](json/report-v3.examples.ndjson)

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

- `report.to_json_dict()` returns the report as a dictionary that can be turned into JSON. This document calls it a record.
- `report.to_ndjson()` returns the record as a string of one line of JSON, with a newline at the end.
- `json_schema()` returns the JSON Schema as a dictionary.
- `json_code_tables()` returns the [code tables](#code-tables) as a dictionary.

The type of these dictionaries is `dict[str, JsonValue]`. `JsonValue` is the type of a JSON value, and can be imported from `azarashi`. Changing a dictionary does not change the report.

## CLI

```shell
$ azarashi nmea --input messages.log --json > reports.ndjson
$ azarashi ublox --input /dev/ttyUSB0 --json --unique
```

[CLI](cli.md#json-output) describes the output and how errors are handled.

## Record

This is the record of an L-Alert, which ends a warning of an earthquake.

```json
{
  "schema_version": 3,
  "type": "qzss.dcx.l_alert",
  "message_id": "qzss.dcx:cde14816c7200000000000000000002a334000000000000010",
  "is_test": false,
  "action": "all_clear",
  "series": "111.1.36.43213",
  "title": {"en": "Earthquake"},
  "issuer": {
    "code": "1",
    "en": "Foundation for MultiMedia Communications",
    "country": {"code": "111", "en": "Japan"}
  },
  "severity": {"code": "0", "state": "unknown", "en": "Unknown"},
  "event": {
    "type": "earthquake",
    "code": "36",
    "category": "GEO",
    "time": {"at": "2026-03-06T01:10:00Z"},
    "duration": {"code": "0", "state": "unknown", "en": "Unknown"}
  },
  "areas": [
    {"type": "municipality", "code": "43213", "ja": "熊本県宇城市", "en": "Uki City, Kumamoto Prefecture"}
  ],
  "ellipses": [],
  "instructions": [],
  "reception": {
    "at": "2026-03-07T06:00:00.000Z",
    "satellite_prn": 185,
    "nmea": "$QZQSM,57,C6B084CDE14816C7200000000000000000002A33400000000000001112B9590*70"
  }
}
```

The keys of a record are as follows. CAMF stands for the warnings of DCX and EWSS, which have the same form. A1, A2 and the like are the names of their fields, which [CAMF](camf.md) describes.

| Key | Content | Reports |
|---|---|---|
| `schema_version` | the version of this form, the integer `3` | all |
| `type` | the [type of the report](#report-types) | all |
| `message_id` | the identifier of the message. See [Duplicates](#duplicates). | all |
| `is_test` | whether the message is for training or a test | all |
| `action` | [what the message does](#action): issues a warning, lifts it, and so on | DCR, CAMF |
| `series` | the identifier of the [warning](#series) that the message is about | CAMF |
| `title` | the name of the disaster. CAMF has it in English only. | DCR, CAMF |
| `issuer` | who issued the warning, and the country in `country` | DCR, CAMF |
| `issued_at` | when the warning was issued | DCR |
| `format_version` | the version of the format, when it is not one that azarashi knows. The message can then have been read wrongly. | L-Alert, J-Alert and information from local governments |
| `priority` | how urgent the report is (report classification). A message for training or a test has none. | DCR |
| `severity` | how severe the hazard is. `level` is `moderate`, `severe` or `extreme`. | CAMF |
| `warning` | the warning that applies to the whole message | some of DCR |
| `event` | [what happens, when and where](#event) | DCR, CAMF |
| `areas` | the [areas](#areas), and the warning for each | some of DCR and CAMF |
| `ellipses` | the [ellipses](#ellipses) that the warning is for | CAMF |
| `evacuate_to` | the [ellipses](#ellipses) to go to | CAMF |
| `evacuate_from` | the [ellipses](#ellipses) to leave | some of CAMF |
| `instructions` | what people are to do | some of DCR, CAMF |
| `page`, `text` | the text of information on the Nankai Trough. See [Nankai Trough Pages](#nankai-trough-pages). | some of DCR |
| `reception` | [when and how the message was received](#reception) | all |

A key that the message gives no value for is left out. No value is `null`. `areas`, `ellipses` and `instructions` are empty arrays when the type of the report can have them and the message has none.

### Action

| `action` | Meaning | DCR | CAMF |
|---|---|---|---|
| `issue` | issues a warning or information | information type 0 | A1 is 1 (Alert) |
| `update` | updates a warning | | A1 is 2 (Update) |
| `correction` | corrects an earlier report | information type 1 | |
| `cancellation` | withdraws an earlier report | information type 2 | |
| `all_clear` | says that there is no warning, or no longer one | information type 0, and the `state` of every `warning` is `lifted` or `none` | A1 is 3 (All Clear), or a J-Alert cancels the call for evacuation |
| `test` | is a test | | A1 is 0 (Test), or the instruction or the hazard says that the message is a test |
| `unrecognized` | azarashi does not know | another information type, or for the weather another warning state | |

A DCR report can lift some warnings and issue others. Its `action` is then `issue`, and the [`state`](#state) of the `warning` of each area that is lifted is `lifted`.

A J-Alert that cancels the call for evacuation has an instruction (A11) of 129, 130, 131 or 135.

DCR messages for training or a test have the same `action` as real ones. Check `is_test` first.

### Series

`series` is the same for every message about one warning. Use it to find the warning that an update or an all clear is about. It joins with `.` the fields by which the specification tells warnings apart.

| Report | Fields | Example |
|---|---|---|
| L-Alert and information from local governments | A2, A3, A4, EX1 | `111.1.36.43213` |
| J-Alert | A2, A3, A4 | `111.2.95` |
| EWSS | A2, A3, A4, A6, A7 | `108.4.71.0.2101` |

For example, `111.1.36.43213` is the warning of an earthquake (A4=36) in Uki City (EX1=43213) from L-Alert (A3=1) of Japan (A2=111).

- The fields have no date, so warnings of different days can have the same `series`.
- A test can have the same `series` as a real warning.
- A J-Alert has no area in `series`. One warning can come in several messages, each for other areas. Take a J-Alert as ended only in the areas of the message that ends it.
- DCR, and DCX from outside Japan, have no field that tells which earlier message they are about, and so no `series`.

### Reception

| Key | Content |
|---|---|
| `at` | when the message was received, in UTC and milliseconds |
| `satellite_prn` | the PRN of the satellite. In EWSS it is the number of the Galileo satellite. It is left out when the input does not tell the satellite. |
| `nmea` | the sentence that azarashi makes of the message: QZQSM for DCR and DCX, GARLM for EWSS, without the newline |

The parts of the message that the record does not give are in `nmea`. `azarashi.decode(nmea, 'nmea', timestamp=datetime.fromisoformat(at))`, with the `at` of the record, gives the report again. Without `timestamp`, the year and the date are completed from the current time.

The form of a QZQSM sentence is `$QZQSM,<satellite ID>,<message in 63 hex digits>*<checksum>`. The satellite ID is the lower 6 bits of the PRN of L1S in decimal, 55 for PRN 183 for example. It is 00 when the input does not tell the satellite.

The form of a GARLM sentence is `$GARLM,<first 15 digits of the message>,<hour, minute and second of the reception>,5,<the other 24 digits>*<checksum>`, with the message in hex. It does not tell the satellite, so a report made from a GARLM sentence has no `satellite_prn`.

### Warnings in Force

To keep a list of the warnings in force, leave out the records whose `is_test` is `true`, and note the following.

DCR:

- One announcement can come in several messages, each for other areas or other warnings. A report of `all_clear` ends only the warnings in it. Another warning or an advisory can remain. Show its `instructions` too, such as those for a tsunami advisory.
- Keep each warning by its `type`, the area and the code of `warning`. For a volcano, add the code of the volcano, `event.place.code`. An Earthquake Early Warning has no `warning`. A `warning` whose `state` is `lifted` or `none` is not in force.
- A warning in force ends in the same area as follows. Tell which report is newer by `issued_at`, not by the order of reception.

  | Warning | It ends when |
  |---|---|
  | tsunami, flood, marine | a newer report of the same `type` comes |
  | northwest Pacific tsunami | some time has passed (up to 10 hours). A newer report can be about another earthquake. |
  | volcano | a newer report of the same volcano comes with a code other than `52` and `62` |
  | eruption of a volcano (code `52`, `62`) | some time has passed (up to 24 hours) |
  | weather (code `1` to `6`) | the same code or the code `7` comes with the `state` `lifted` |
  | 土砂災害警戒情報 (code `23`) | the same code comes with the `state` `lifted` |
  | 記録的短時間大雨情報 (code `21`), 竜巻注意情報 (code `22`) | some time has passed (up to 3 hours) |
  | Earthquake Early Warning | some time has passed (up to 5 minutes) |
  | ash fall | some time has passed (up to 1 hour for `速報`, 6 hours for `詳細`) |
  | Nankai Trough earthquake | a newer report with the code `4`, `5` or `6` comes. None may come, so set a time too. |

  No message tells for certain that the warnings that end when some time has passed are over. The time in parentheses is how long the satellites go on sending them. Use it to decide when to take them as over.
- One announcement can give an area more than one warning. Keep all that have the same `issued_at`. Take a report of `correction` as newer, though, than a report with the same `issued_at` that is not a correction.
- A marine warning can be lifted for a wider area than it was issued for. The area codes that end in `00` are such areas: `3100` has `3110` to `3140` in it.
- A report of `cancellation` withdraws an earlier report. Remove the warnings in it from the list, except those with a later `issued_at`. When their `state` is `lifted` or `none`, remove nothing.
- A message that lifts a warning is sent for 3 hours for the weather, a flood and the sea, 10 hours for a tsunami, and 24 hours for a volcano. After a longer gap in the reception, warnings that are over can stay in the list.

CAMF:

- A warning is over when `event.duration.max` hours have passed since `event.time`, even when no all clear comes. When `event.time` has no `at`, count from the reception.
- When the `state` of `event.duration` is `unknown`, wait for the all clear. When none has come, a warning from L-Alert or a local government is over a week after it was last received. The specification sets no such time for a J-Alert and for DCX from outside Japan. Set one yourself.
- In DCX from outside Japan, nothing tells which warning an all clear is about.
- A record with the same `message_id` that comes just after the warning is over is the same message again. Do not take it for a new warning. Then forget the `series`. A later warning can have the same one.

## Duplicates

The same message is broadcast again and again. Messages with the same content have the same `message_id`, whichever satellite they come from. Two reports whose `message_id` is the same are equal with `==`, and the other way round.

```text
qzss.dcr:af89a820000324000050400548c5e2c000000003dff8001c000010
qzss.dcx:0de102111de000000000000000000001134000000000000000
galileo.ewss:4d848e8835808cbf27865c1ccf026000
```

`message_id` is the kind of the message, a colon, and the `raw` of the report in hex. `raw` has the following part of the message, and the unused bits of its last byte are 0.

| Message | Part in `raw` | Length of `raw` |
|---|---|---|
| DCR | from Message Type to Vn (Version Number) | 27 bytes (54 digits) |
| DCX | from A1 of the CAMF to Vn | 25 bytes (50 digits) |
| EWSS | from A1 to A18 of the CAMF | 16 bytes (32 digits) |

The times in DCR have no year, and those in DCX and EWSS no date, so two different warnings can have the same `message_id`. If everything else in them is the same, these have:

- DCR: a report issued at 10:00 on March 10, 2026, and one issued at 10:00 on March 10, 2027
- DCX and EWSS: a warning of a hazard at 13:00 on the Monday of one week, and one at 13:00 on the Monday of the next

`issued_at` of DCR and `event.time` of DCX and EWSS have the year and the date that azarashi works out from the time of reception, so they differ between such warnings. `event.time` can also [differ for one warning by the week it is received in](#time).

## Named Values

A value that the message gives as a code is an object with the code and its names.

```json
{"code": "3", "ja": "津波警報", "en": "Tsunami Warning"}
```

| Key | Content |
|---|---|
| `code` | the code, as a string |
| `state` | what the value is, when it is not an ordinary one |
| `ja`, `en` | the names in Japanese and in English. A language without a name is left out. |
| `grade` | the seismic intensity from `0` to `7`, or the class of long-period ground motion from `1` to `4`. `5-` is 5-lower, `5+` is 5-upper, and `<` is less than, as in `<4`. |
| `min`, `max`, `value`, `unit` | the [number](#numbers) that the code stands for |

Use `code`, `state` and `grade` in a program, rather than the names. A later version of azarashi can correct the names.

The codes are those of the specifications, except for the following.

- The code of a municipality is that of JIS X 0402 in 5 digits, in DCR and in DCX. `43213` is Uki City. DCR also has codes of 7 digits: `0199999` is the other municipalities of Hokkaido.
- The code of a prefecture has 2 digits, in DCR and in DCX. `01` is Hokkaido.
- The code of a weather forecast region has 6 digits, and that of a flood forecast region 12.
- The code of an instruction of the international library is its identifier in the CAMF, such as `IC-A-05`.

The same code can mean something else in another code table. `131` in `instructions` is one thing in DCR and another in a J-Alert.

The English names in DCR are those of the Japan Meteorological Agency. Those that the agency does not have are translations by azarashi, which the [English Translation Policy](english-translation-policy.md) lists. Such a translation in `instructions` ends with `(Translated by azarashi)`. The Japanese is the original.

### State

| `state` | Meaning |
|---|---|
| `unrecognized` | the specification does not define this value, or azarashi does not know it. It has no name. |
| `unknown` | the issuer says that the value is not known |
| `none` | there is nothing of the kind, such as no tsunami, or a volcano with no warning (level 1) |
| `no_data` | the message has no such information (該当情報なし) |
| `other` | a value that the code table does not have, such as その他の警報 (Other Warning) |
| `lifted` | the warning is lifted |
| `or_greater` | the upper limit is the lower limit or greater (〜程度以上) |
| `assumed` | the hypocenter of an Earthquake Early Warning is assumed. `depth` and `magnitude` then have no value. |
| `arrived` | the tsunami is thought to have arrived |
| `arrived_or_unknown` | the tsunami has arrived, or its time is not known |

### Code Tables

The code tables have the names of all codes, in one JSON file. The file is [docs/json/code-tables-v3.json](json/code-tables-v3.json), and `json_code_tables()` returns the same.

```json
{
  "schema_version": 3,
  "tables": {
    "qzss.dcr.tsunami_warning_code": {
      "source": "...",
      "codes": {
        "1": {"state": "none", "ja": "津波なし", "en": "No Tsunami"},
        "2": {"state": "lifted", "ja": "警報解除", "en": "Warning Lifted"},
        "3": {"ja": "津波警報", "en": "Tsunami Warning"},
        "4": {"ja": "大津波警報", "en": "Major Tsunami Warning"},
        "5": {"ja": "大津波警報：発表", "en": "Major Tsunami Warning: Issued"},
        "15": {"state": "other", "ja": "その他の警報", "en": "Other Warning"}
      }
    }
  }
}
```

`source` is the table in the specification. `codes` has what a record gives beside each code. Two values of `state` come from another field of the message and are not in the tables: `assumed`, and `lifted` for the weather.

In the schema, the `description` of a value names its code table. The tables of CAMF fields that depend on the country or the library are as follows.

| Code table | Content |
|---|---|
| `camf.a3_provider_identifier.country_N` | the issuers of the country N (A2) |
| `camf.a11_instruction_library.international.list_a`, `camf.a11_instruction_library.international.list_b` | the instructions of List A and List B of the international library |
| `camf.a11_instruction_library.country_111` | the instructions of the Japanese library |

`camf.a4_hazard_type` also has the `type`, the `category` and the `definition` of each hazard.

A greater code does not mean a greater value. For example, 15 of the tsunami height, その他の津波の高さ (Other Tsunami Height), is not higher than 6, 10m超 (Over 10 m). Compare numbers with [`min` and `max`](#numbers).

## Numbers

```json
{"value": 40, "unit": "km"}
```

A whole number has no fraction part anywhere in a record: 45 and not 45.0. An exact number has `value` and `unit`. A code that stands for a range has `min` and `max`, and one without the other when the range is open.

```json
{"code": "3", "min": 1, "max": 3, "unit": "m", "ja": "3m", "en": "3 m"}
```

`unit` is a unit of the UCUM: `km`, `m`, `cm`, `km/h`, `m/s`, `mm/h`, `hPa`, `h`, `min`, `dB` or `Cel`, which is °C. A number without a unit, such as a magnitude, has no `unit`. Whether a range includes its ends is in the names. A code that stands for no number, such as `Huge` for the height of a tsunami, has names only.

### Tsunami Height

The heights of `qzss.dcr.tsunami` are the following, where h is the height in meters.

| Code | Name | Range |
|---|---|---|
| 1 | 0.2m未満 (Less than 0.2 m) | h < 0.2 |
| 2 | 1m | 0.2 ≤ h ≤ 1 |
| 3 | 3m | 1 < h ≤ 3 |
| 4 | 5m | 3 < h ≤ 5 |
| 5 | 10m | 5 < h ≤ 10 |
| 6 | 10m超 (Over 10 m) | 10 < h |

The ranges are [those of the Japan Meteorological Agency](https://www.jma.go.jp/jma/kishou/know/jishin/joho/tsunamiinfo.html).

### Hazard Details

The details of a hazard in the CAMF (D1 to D36) are in `event` by these keys.

| Field | Key | Unit |
|---|---|---|
| D1 | `magnitude` | |
| D5 | `wave_height` | `m` |
| D6 | `temperature` | `Cel` |
| D8 | `wind_speed` | `km/h` |
| D9 | `rainfall` | `mm/h` |
| D13 | `visibility` | `m` |
| D14 | `snow_depth` | `cm` |
| D26 | `cases_per_100000` | |
| D27 | `noise` | `dB` |
| D29 | `outage_duration` | `min` |

These are ranges. In some tables of the specification the ranges have gaps, as in `1.0-1.9` and `2.0-2.9`. azarashi takes the start of the next range as the end, so the first has a `min` of 1 and a `max` of 2. D26, a number of people, keeps the numbers of the specification.

The other fields are names. D2 is the seismic intensity of Japan, with `grade`.

| Fields | Keys |
|---|---|
| D2, D7, D10, D11, D12 | `intensity`, `hurricane_category`, `damage_category`, `tornado_probability`, `hail_scale` |
| D15, D16, D17, D18, D19 | `flood_severity`, `lightning_intensity`, `fog_level`, `drought_level`, `avalanche_level` |
| D20, D21, D22, D23, D24 | `ash_fall`, `geomagnetic_scale`, `terrorism_threat_level`, `fire_risk_level`, `water_quality` |
| D25, D28, D30, D31, D32 | `uv_index`, `air_quality`, `nuclear_event_scale`, `chemical_type`, `biohazard_level` |
| D33, D34, D35, D36 | `biohazard_type`, `explosive_type`, `infection`, `typhoon_category` |

D3 and D4 are in [`place`](#event).

## Time

```json
{"at": "2026-08-21T00:01:00Z"}
```

`at` is a time in UTC. The value of `issued_at` is a string of the same form. When the fields of the message are not a time, there is a `state` of `unrecognized` and no `at`.

The messages have no year, and some have no month or week. azarashi works them out from another time.

| Value | In the message | Worked out from |
|---|---|---|
| `issued_at` of DCR | month, day, hour, minute | `reception.at` |
| `event.time` and `arrival` of DCR | day, hour, minute | `issued_at` |
| `event.time` of CAMF | this week or the next, day of the week, hour, minute | `reception.at` |

`arrival` is when a tsunami is expected to arrive. In place of a time it can have a `state` of `arrived`, `no_data` or `arrived_or_unknown`, with its names.

The time of a volcano can be approximate. `approximate` is then `true`, and `precision` is `hour` or `day` when the time is known to the hour or the day only. When only the month or the year is known, there is no `at`, `state` is `unknown`, and `precision` is `month` or `year`.

```json
{"at": "2026-08-21T02:00:00Z", "approximate": true, "precision": "hour"}
```

`event.time` of DCX and EWSS is counted from the week of the reception. A6 has only "this week" or "next week", and a warning is repeated with the same A6 and A7. In EWSS, an update and an all clear have the same A6 and A7 too. When one of them is received in a later week, its `at` can therefore be a week or more after the `at` of the first one. Until the warning is [over](#warnings-in-force), keep the first `at` when a record of the same `series` has an `at` just one week or several whole weeks later. Without a `series`, compare the records of the same `message_id`. A warning that is first received in a later week has such a late `at` too, so do not wait for `event.time` to show a warning. In DCX, an all clear can have another A7 than its warning.

## Event

`event` has what happens. Its `type` is a word that DCR, DCX and EWSS share, such as `earthquake`, `tsunami`, `flood` or `heat_wave`. The words of the CAMF are in the table `camf.a4_hazard_type`. DCR has `weather` and `marine` besides.

| Key | Content | Reports |
|---|---|---|
| `type` | the kind of event. CAMF without a hazard has none. | DCR, CAMF |
| `code`, `category` | the code and the category of the hazard (A4) | CAMF |
| `state` | `none` when A4 is not used, `unrecognized` when azarashi does not know it | CAMF |
| `time` | when it happens. CAMF without an onset has none. | some of DCR, CAMF |
| `duration` | how long it lasts | CAMF |
| `place` | where it happens | some of DCR, CAMF |

The [details of the hazard](#hazard-details) and the [other keys of DCR](#dcr) are in `event` too.

`place` is one of these.

| `place.type` | Content | Reports |
|---|---|---|
| `epicenter` | `code` and names of the region of the epicenter. A hypocenter report also has `position`. | DCR |
| `volcano` | `code` and names of the volcano | DCR |
| `typhoon_center` | `position` of the center of the typhoon | DCR |
| `hazard_center` | `position` of the center of the hazard (C5, C6) | CAMF |
| `epicenter_offset` | the epicenter, by its `offset` from the center of the first ellipse: `azimuth_deg` (D3) and `distance_km` (D4). The specification does not say which direction an azimuth of 0 is. | CAMF |

`position` has `latitude` and `longitude` in degrees, with north and east positive. When the fields of a DCR message are not a position, it has a `state` of `unrecognized` instead.

## Areas

Each element of `areas` is an area with what the message says of it: its `type`, `code` and names, and one warning or one time. An area with two warnings comes twice.

```json
{
  "type": "tsunami_forecast_region",
  "code": "610",
  "ja": "高知県",
  "en": "Kochi Prefecture",
  "wave_height": {"code": "3", "min": 1, "max": 3, "unit": "m", "ja": "3m", "en": "3 m"},
  "arrival": {"at": "2026-08-21T01:05:00Z"}
}
```

| `type` | Area | Code table |
|---|---|---|
| `municipality` | a municipality | `qzss.dcr.local_government` in DCR, `qzss.dcx.ex1_target_area_code` in DCX |
| `prefecture` | a prefecture | `qzss.dcr.prefecture` in DCR, `qzss.dcx.ex1_target_area_code` in DCX |
| `eew_forecast_region` | a region of Earthquake Early Warnings | `qzss.dcr.eew_forecast_region` |
| `tsunami_forecast_region` | a coast of Japan | `qzss.dcr.tsunami_forecast_region` |
| `coastal_region` | a coast of the northwest Pacific | `qzss.dcr.coastal_region` |
| `weather_forecast_region` | a prefecture or a part of one | `qzss.dcr.weather_forecast_region` |
| `flood_forecast_region` | a river | `qzss.dcr.flood_forecast_region` |
| `marine_forecast_region` | a sea | `qzss.dcr.marine_forecast_region` |

Regions of `weather_forecast_region` can overlap: `130000` (東京都) includes `130010` (東京地方). Check every region that your place is in.

Compare `code` together with `type`. `37` is Kagawa Prefecture as a `prefecture`, and Shimane as an `eew_forecast_region`.

DCX can also give a ward of a city, such as `01101`, Chuo Ward of Sapporo City. DCR gives the city, `01100`.

`areas` of L-Alert, J-Alert and information from local governments has municipalities and prefectures. **When the record has `ellipses` too, the warning is for the people in the ellipses, and not for the whole of the areas.** When `areas` is empty and there are no ellipses, the message does not specify the area.

DCX from outside Japan and EWSS have no `areas`. Their warnings are for the people in the ellipses who are in the country of `issuer.country`. When the `issuer.country` is not a place, such as `EU Organisations`, go by the ellipses alone.

## Ellipses

`ellipses` has the areas that the warning is for, `evacuate_to` those to go to, and `evacuate_from` those to leave.

```json
{
  "latitude": 44.406043,
  "longitude": 8.945686,
  "semi_major_axis_km": 1.439,
  "semi_minor_axis_km": 1.322,
  "bearing_deg": 95.625
}
```

`latitude` and `longitude` are the center, in degrees. `bearing_deg` is the direction of the major axis in degrees clockwise from north, from 0 to less than 180. The azimuth in the CAMF is counted from east to north, so the two are different numbers.

| Ellipse in the message | In the record |
|---|---|
| main ellipse (A12 to A16) | the first of `ellipses`. When the message refines it (C1 to C4), this is the refined one. |
| second ellipse (C7 to C10) with an instruction | the second of `ellipses`, with its own `instructions` |
| second ellipse with no instruction | `evacuate_to` |
| additional ellipse (EX2 to EX7) with "Head to the additional target area range." | `evacuate_to` |
| additional ellipse with "Leave the additional target area range." | `evacuate_from` |

People who are in the second of `ellipses` and not in the first follow its `instructions`. All others follow the `instructions` of the record.

`evacuate_to` and `evacuate_from` are instructions too, which go together with the `instructions` of the record. A record can have one of them while its `instructions` are empty.

The second ellipse is worked out from the main one on a sphere.

## Report Types

The keys of a record in this section are beside those that every DCR report or every CAMF warning has.

### DCR

| Class | `type` | Keys |
|---|---|---|
| `dcr.EarthquakeEarlyWarning` | `qzss.dcr.earthquake_early_warning` | `event`: `time`, `place`, `depth`, `magnitude`, `expected_intensity`, `expected_long_period_motion`; `areas`; `instructions` |
| `dcr.Hypocenter` | `qzss.dcr.hypocenter` | `event`: `time`, `place`, `depth`, `magnitude`; `instructions` |
| `dcr.SeismicIntensity` | `qzss.dcr.seismic_intensity` | `event`: `time`; `areas` with `intensity` |
| `dcr.NankaiTroughEarthquake` | `qzss.dcr.nankai_trough_earthquake` | `warning`, `page`, `text` |
| `dcr.Tsunami` | `qzss.dcr.tsunami` | `warning`; `areas` with `wave_height` and `arrival`; `instructions` |
| `dcr.NorthwestPacificTsunami` | `qzss.dcr.northwest_pacific_tsunami` | `warning`; `areas` with `wave_height` and `arrival` |
| `dcr.Volcano` | `qzss.dcr.volcano` | `warning`; `event`: `time`, `place`; `areas` |
| `dcr.AshFall` | `qzss.dcr.ash_fall` | `event`: `time`, `place`, `basis`; `areas` with `warning` and `after` |
| `dcr.Weather` | `qzss.dcr.weather` | `areas` with `warning` |
| `dcr.Flood` | `qzss.dcr.flood` | `areas` with `warning` |
| `dcr.Typhoon` | `qzss.dcr.typhoon` | `event`: `number`, `time`, `basis`, `lead`, `place`, `size`, `strength`, `central_pressure`, `max_wind`, `max_gust` |
| `dcr.Marine` | `qzss.dcr.marine` | `areas` with `warning` |

- `expected_intensity` and `expected_long_period_motion` have `lower` and `upper`. A message without information on long-period ground motion has no `expected_long_period_motion`.
- `basis` of an ash fall is whether the information is preliminary (速報) or detailed (詳細). `after` is the time from `event.time` to the ash fall.
- `basis` of a typhoon is whether its values are an analysis, an estimate or a forecast. `time` is the time of the position and the strength. It is the reference time of the message plus `lead`.

### CAMF

Every warning of DCX and EWSS has `action`, `issuer`, `severity`, `event` and `instructions`, and `title` unless the hazard is not used or not known.

| Class | `type` | Keys |
|---|---|---|
| `dcx.OutsideJapan` | `qzss.dcx.outside_japan` | `ellipses`, `evacuate_to` |
| `dcx.LAlert` | `qzss.dcx.l_alert` | `series`, `areas`, `ellipses`, `evacuate_to` |
| `dcx.JAlert` | `qzss.dcx.j_alert` | `series`, `areas` |
| `dcx.MTInfo` | `qzss.dcx.mt_info` | `series`, `areas`, `ellipses`, `evacuate_to`, `evacuate_from` |
| `dcx.Unknown` | `qzss.dcx.unknown` | `ellipses`, `evacuate_to` |
| `ewss.EmergencyWarning` | `galileo.ewss.emergency_warning` | `series`, `ellipses`, `evacuate_to` |

`instructions` has up to two instructions from the international library, one of List A and one of List B, or one from the Japanese library. For a library or a version that azarashi does not have, it has the whole of A11 as `code` with a `state` of `unrecognized`.

A null message (`dcx.NullMsg`, `qzss.dcx.null`) has no warning. Its record has `schema_version`, `type`, `message_id`, `is_test` and `reception` only.

## Nankai Trough Pages

Information on a Nankai Trough earthquake is a text in several messages, each of which has one page.

```json
{"number": 1, "total": 27, "data": "e58d97e6b5b7e38388e383a9e38395e6b2bf", "announcement": "2026-08-21T01:35Z.7.0.5.27"}
```

| Key of `page` | Content |
|---|---|
| `number`, `total` | the number of this page, and how many there are |
| `data` | the text of this page, in UTF-8 and hex |
| `announcement` | the same for every page of one text |
| `state` | `unrecognized` when `number` is not one of the pages. There is then no `announcement`. |

`text.ja` is the whole text. It is there when azarashi had received every page by the time the record was made.

To put the text together from records, join the `data` of the pages that have the same `announcement` in the order of `number`, remove the bytes `00`, and then decode it. A character can go on in the next page.

## Validation and Versioning

To validate a record, give `json_schema()` to a validator, and make it check `format` too. `to_json_dict()` does not validate. The schema cannot check whether `min` is below `max`, or whether the names are those of the code.

The `$id` of the schema is `urn:azarashi:report:3`. It refers to no other schema. Each type of report is in its `$defs` under the name of the class.

`schema_version` is the version of this form, and not that of azarashi. It goes up when

- the meaning, the form or the unit of a key changes
- a key can have a value it could not have before, such as a new `state` or `action`
- a key is removed

It stays the same when

- a key or a type of report is added
- a code is added to a code table, or a word to `event.type`
- the wording of a name is corrected

Write your program so that a key or a `type` it does not know is not an error.

The support for [EWSS](ewss.md) is experimental, so the form of a record whose `type` begins with `galileo.` can change while `schema_version` stays the same.
