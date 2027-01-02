[azarashi](../README.md) / Reports

English | [日本語](reports.ja.md)

# Reports

This document describes the reports that `decode()`, `iter_stream()` and `decode_stream()` give. [API](api.md) shows how to get them.

## Kinds of Reports

The class of a report depends on the kind of message. The classes are in `azarashi.reports`. The documents shorten their names, for example `azarashi.reports.dcr.Tsunami` to `dcr.Tsunami`. The fields of each class are in the document of its kind.

- [DCR](dcr.md): weather and disaster information from JMA, with a class for each kind of disaster.
- [DCX](dcx.md): information from organizations other than JMA, with a class for each kind of sender.
- [EWSS](ewss.md): warnings that Galileo satellites broadcast, with one class.

The fields that warnings of DCX and EWSS share are in [CAMF](camf.md).

`isinstance()` or `message_type` tells the kind.

## Reading Fields

Use the fields as attributes. `get_params()` returns all of them as a dictionary. Changing the dictionary does not change the report. For JSON, use [`to_json_dict()`](json.md).

In DCX and EWSS, a field that the message does not use is `None`. It is not in the dictionary of `get_params()`.

The end of a name has a meaning.

- `_raw`: the value as received. A value that has no name in the code table is still here.
- `_en`: the English.
- `_no`: the code as received. It decides the class of the report and the form of its text.

For a decision in a program, use the numbers: the fields with `_raw` or `_no`, and the `camf` of a DCX or EWSS report. The wording of the other fields can be corrected in a later version.

A field with a date and time is a `datetime` in the time zone UTC. It is `None` when the value received is not a valid time.

A field of the type `DayHourMinute` or `Coordinates` is a dictionary of the values received.

| Type | Keys |
|---|---|
| `DayHourMinute` | `day`, `hour` and `minute` |
| `Coordinates` | `lat_ns`, `lat_d`, `lat_m` and `lat_s` for the latitude, and `lon_ew`, `lon_d`, `lon_m` and `lon_s` for the longitude. In `lat_ns` and `lon_ew`, 0 is north or east, and 1 is south or west. |

## Common Fields

Every report has the following fields. The table is for DCR and DCX. The [EWSS document](ewss.md#fields) gives what differs in EWSS.

| Field | Type | Content |
|---|---|---|
| `sentence` | `str \| bytes` | the input as received: an NMEA sentence, a UBX frame, a hexadecimal string and so on |
| `message` | `bytes` | 32 bytes that hold the L1S message of 250 bits |
| `nmea` | `str` | the QZQSM sentence that azarashi made from `message` |
| `raw` | `bytes` | `message` without what changes from one satellite or transmission to another, such as the preamble and the CRC. `==` compares it. |
| `timestamp` | `datetime` | the reception time |
| `message_header` | `str \| bytes \| None` | the header of the input: `'$QZQSM'` for NMEA, the bytes of the UBX-RXM-SFRBX header for u-blox |
| `satellite_id` | `int \| None` | the satellite ID of QZSS: the number in a QZQSM sentence, the lower six bits of the PRN |
| `satellite_prn` | `int \| None` | the PRN of the satellite |
| `satellite_svid` | `int \| None` | the number a u-blox receiver gives the satellite |
| `preamble` | `str \| None` | the preamble of L1S: `'A'`, `'B'` or `'C'` |
| `message_type` | `str` | `'DCR'`, `'DCX'` or `'EWSS'` |
| `is_test` | `bool` | whether the message is for training or a test |
| `action` | `str \| None` | [what the message does](json.md#action): `'issue'`, `'update'`, `'correction'`, `'cancellation'`, `'all_clear'`, `'test'` or `'unrecognized'`. It is `None` for a null message of DCX. |

`message_header`, `satellite_id` and `satellite_prn` are `None` for a message without a header or a satellite, as in the `hex` format. `satellite_svid` has a value only when the message came from a u-blox receiver.

A DCR report for training or a test has the same `action` as a real one. In DCX and EWSS, `is_test` is `True` also for an Alert whose instruction or hazard says that it is a test.

## Text

`str(report)` turns a report into text. To choose the language, use `get_text()`.
```python
report.get_text()            # the text in the default language, the same as str(report)
report.get_text('en')        # the English text, or None
report.get_text('en', 'ja')  # the English text, or the Japanese one if there is none
report.get_texts()           # the text in every language: {'ja': '…', 'en': '…'}
```
The default language and the time zone of the times in the text depend on the report.

| Report | Default language | Other language | Times | Example of a time |
|---|---|---|---|---|
| DCR | Japanese | English | JST | 8月21日9時4分 (Japanese), 09:04 JST, 21 Aug. (English) |
| Nankai Trough earthquake information of DCR | Japanese | none | JST | 8月21日9時4分 |
| Northwest Pacific Tsunami information of DCR | English | none | UTC | --08-21T00:04Z |
| DCX and EWSS with Japanese | English, with lines in Japanese (`ja`) | English | UTC | 2026-09-17T01:00:00Z |
| DCX and EWSS without Japanese | English | none | UTC | 2026-09-17T01:00:00Z |

- The English of DCR is the wording that JMA publishes. Where JMA has none, azarashi has translated it. See the [English Translation Policy](english-translation-policy.md) for the details.
- The text of DCX and EWSS gives the instruction and the target areas in Japanese too, in lines marked "(ja)", when the message has them. `get_text('ja')` gives this text, and `get_text('en')` gives the text without these lines.
- The activity time of a volcano is shown as the UTC date when only the date is known.

## Construction, Mutation and Subclassing

Make reports with `decode()`, `iter_stream()` or `decode_stream()`. The arguments of the constructors change from version to version.

The fields of a report can be changed. Only the field you change changes. For example, changing `magnitude` does not change `magnitude_raw`, `message`, `raw` or `nmea`. The JSON does not change either, because it is made from `magnitude_raw`.

You can add attributes of your own to a report. They are in the dictionary of `get_params()`, but not in the JSON. Their values must be ones that `copy.deepcopy()` can copy.

Give a field a value of the same type as before. With a date and time without a time zone, or lists of different lengths, `str()` or the conversion to JSON can fail.

`==` of two reports is true when their class and `raw` are the same. Reports with the same content are equal even when the satellite or the reception time differs. A report can be an element of a set or a key of a dict. Do not change its `raw` while it is.

The classes of reports can be inherited from. A report of the new class and one of the original class are not equal, even with the same `raw`.

azarashi keeps the attributes and methods of reports that this document and those of [DCR](dcr.md), [DCX](dcx.md) and [CAMF](camf.md) list compatible until the first part of the version number changes. This promise does not cover [EWSS](ewss.md), nor the names in `azarashi.definitions`, `azarashi.decoders` and `azarashi.json`.
