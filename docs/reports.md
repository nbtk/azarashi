[azarashi](../README.md) / Reports

English | [日本語](reports.ja.md)

# Reports
This document describes the reports that `decode()` and `decode_stream()` return. The class depends on the kind of message; use `isinstance()` to see which one you have. [API](api.md) shows how to get reports.

`get_params()` returns the fields of a report as a dictionary. Changing that dictionary, or a list in it, does not change the report. In DCX and EWSS reports, the fields of items that the message does not use are not in the dictionary; read as attributes, they are `None`. This document and those of [DCR](dcr.md), [DCX](dcx.md) and [EWSS](ewss.md) list every field. The values of the dictionary include `bytes`, `datetime`, `CAMF` and other objects. To turn a report into JSON, use [`report.to_json_dict()`](json.md).

The suffix of a field name has a meaning.

- `_raw`: the value as received. A value that has no name in its code table is still in the `_raw` field.
- `_en`: the English.
- `_no`: the code as received. azarashi chooses the class of the report and the form of its text by it.

Note three things about the values.

- Every date and time is in UTC, with its time zone.
- A field of the type `DayHourMinute` or `Coordinates` is a dictionary of received values. The keys of `DayHourMinute` are `day`, `hour` and `minute`. The keys of `Coordinates` are `lat_ns`, `lat_d`, `lat_m` and `lat_s` for the latitude, and `lon_ew`, `lon_d`, `lon_m` and `lon_s` for the longitude. In `lat_ns` and `lon_ew`, 0 is north or east and 1 is south or west.
- When a value cannot be read as a time, the field of that time is `None`.

`print(report)` and `str(report)` give the report as text. It is in Japanese for DCR, and in English for DCX, EWSS and the Northwest Pacific Tsunami information.
The text of DCX and EWSS also has Japanese lines, marked "(ja)".

`report.get_text()` gives the text in the language you ask for, by a code such as `'ja'` or `'en'`.

```python
report.get_text()            # the text in the language the report is written in; never None
report.get_text('en')        # the English text, or None
report.get_text('en', 'ja')  # the English text, or the Japanese one, or None
report.get_texts()           # the text in every language the report has: {'ja': '…', 'en': '…'}
```

The dictionary of `report.get_texts()` begins with the language the report is written in. `get_texts()` returns a new dictionary at each call.
`texts` in the JSON has the same content.

| Report | `get_text()` | `get_text('ja')` | `get_text('en')` |
|---|---|---|---|
| DCR, except the Nankai Trough earthquake and the Northwest Pacific Tsunami information | Japanese | Japanese | English |
| Nankai Trough earthquake information of DCR | Japanese | Japanese | `None` |
| Northwest Pacific Tsunami information of DCR | English | `None` | English |
| DCX | English | `None` | English |
| EWSS | English | `None` | English |

- The Japanese of DCR is the same string as `str(report)`.
- The English of DCR is the English that JMA publishes. Where JMA has none, azarashi has translated it. The [English Translation Policy](english-translation-policy.md) gives the sources and the rules.
- The English of DCX and EWSS is `str(report)` without the "(ja)" lines.
- The English of the Northwest Pacific Tsunami information is the same string as `str(report)`.

The times in the text are in JST or in UTC, depending on the report.

| Report | Output | Time zone | Example |
|---|---|---|---|
| DCR, except the Nankai Trough earthquake and the Northwest Pacific Tsunami information | `str(report)` | JST | 8月21日9時4分 |
| DCR, except the Nankai Trough earthquake and the Northwest Pacific Tsunami information | `report.get_text('en')` | JST | 09:04 JST, 21 Aug. |
| Nankai Trough earthquake information of DCR | `str(report)` | JST | 8月21日9時4分 |
| Nankai Trough earthquake information of DCR | `report.get_text('en')` | none (it returns `None`) | |
| Northwest Pacific Tsunami information of DCR | `str(report)` | UTC | --08-21T00:04Z |
| Northwest Pacific Tsunami information of DCR | `report.get_text('en')` | UTC | --08-21T00:04Z |
| DCX | `str(report)` | UTC | 2026-09-17T01:00:00Z |
| DCX | `report.get_text('en')` | UTC | 2026-09-17T01:00:00Z |
| EWSS | `str(report)` | UTC | 2026-12-01T11:00:00Z |
| EWSS | `report.get_text('en')` | UTC | 2026-12-01T11:00:00Z |

The activity time of a volcano in DCR is an exception: when only its date is valid (Du=5), the text shows the UTC date as it is.

## Construction, Mutation and Subclassing

Get reports from `decode()` or `decode_stream()`.
The arguments of the constructors change from version to version. A report cannot be made from the dictionary of `get_params()`.

The fields of a report, and the lists and dictionaries in them, can be changed. Only the field you change changes.
For example, changing `magnitude` does not change `magnitude_raw`, `message`, `raw` or `nmea`.
`labels` in the JSON does not change either, because it comes from the code in `magnitude_raw` and not from `magnitude`.

You can add attributes of your own to a report. Give them names that no field has.
They are in the dictionary of `get_params()`, but not in the JSON.
`get_params()` copies the values with `copy.deepcopy()`, so add only values that it can copy.

When you change a field, give it a value that fits its type and its meaning.
With a date and time without a time zone, NaN, a value of another type, or lists of different lengths, `str()` or the conversion to JSON can fail.

`==` of two reports is true when their class and `raw` are the same. Reports are equal even when the satellite, the reception time or the fields for display differ.
Do not change `raw` while a report is in a set or a key of a dict. The report could no longer be found there.

You can also inherit from a report class and add methods.
A report of your class and one of the original class are not equal, even with the same `raw`.

azarashi keeps the attributes and methods of reports that this document and those of [DCR](dcr.md) and [DCX](dcx.md) list compatible until the first part of the version number changes. The support for [EWSS](ewss.md) is experimental, and its names and values can change.
The names of earlier versions can be used too. For example, `QzssDcReportJmaTsunami` is still there, as `dcr.Tsunami`.
The names in `azarashi.definitions`, `azarashi.decoders` and `azarashi.json` change from version to version.

## Common Fields
Every report has the following fields. The table is for DCR and DCX. In EWSS, [some of them differ](ewss.md#fields).
| Field | Type | Content |
|---|---|---|
| `sentence` | `str \| bytes` | the input as received: an NMEA sentence, a UBX frame, a hexadecimal string and so on |
| `message` | `bytes` | 32 bytes that hold the L1S message of 250 bits |
| `nmea` | `str` | the QZQSM sentence that azarashi made from `message`. For EWSS it is a GARLM sentence. |
| `raw` | `bytes` | `message` without what changes from one satellite or transmission to another, such as the preamble and the CRC. `==` compares it. [Duplicates](json.md#duplicates) tells which bits. |
| `timestamp` | `datetime` | the reception time |
| `message_header` | `str \| bytes \| None` | the header of the input: `'$QZQSM'` for NMEA, the bytes of the UBX-RXM-SFRBX header for u-blox |
| `satellite_id` | `int \| None` | the satellite ID, the lower six bits of the PRN |
| `satellite_prn` | `int \| None` | the PRN of the satellite |
| `satellite_svid` | `int \| None` | the number a u-blox receiver gives the satellite |
| `preamble` | `str` | the preamble: `'A'`, `'B'` or `'C'` |
| `message_type` | `str` | `'DCR'`, `'DCX'` or `'EWSS'` |

`message_header`, `satellite_id` and `satellite_prn` are `None` for a message without a header or a satellite, as in the `hex` format. `satellite_svid` has a value only when the message came from a u-blox receiver.

## DCR and DCX
There are two kinds of message, with their own classes and fields.

- [DCR (MT43)](dcr.md): weather and disaster information from JMA, with a class for each kind of disaster.
- [DCX (MT44)](dcx.md): messages from organizations other than JMA, with a class for each kind of sender.

There are also the [EWSS](ewss.md) messages that Galileo satellites broadcast. `decode_stream()` reads EWSS only when you give `ignore_ewss=False`.
