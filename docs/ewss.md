[azarashi](../README.md) / [Reports](reports.md) / EWSS

English | [日本語](ewss.ja.md)

# Galileo EWSS
This document describes the reports of Galileo EWSS. With EWSS, the Emergency Warning Satellite Service, Galileo, the European navigation satellite system, broadcasts warnings. As of December 2026 the service has not officially started. An EWSS message is written in CAMF, the common format that DCX uses too.

**The support for EWSS is experimental.** The names and values of the fields and the form of the JSON can change in a later version. Note three things.

- **It has not been checked with a real broadcast.** azarashi reads messages as Galileo OS SIS ICD Issue 2.3, published in December 2026, lays them out. No reception of a message with that layout has been found yet.
- **The test broadcasts until 1 December 2026 cannot be read.** In the recordings that have been published, every message of those tests was sent with a layout other than that of the ICD. azarashi reports a `LRC Mismatch` error for them.
- **azarashi does not check whether a message is genuine.** It does not use OSNMA, the authentication of Galileo. A warning sent on a forged signal is shown as a real one is.

## Receiving
EWSS messages come in the Galileo E1-B signal. azarashi can read them only from the UBX-RXM-SFRBX frames of a u-blox receiver. Enable the reception of Galileo and the output of UBX-RXM-SFRBX in the receiver. [Preparation](preparation.md) has examples of the settings.
The Galileo signal can be received in Japan too. It has not been confirmed whether the satellites in view from Japan also broadcast the warnings meant for Europe.

`decode_stream()` reads EWSS when you give `ignore_ewss=False`. It reads the DCR of QZSS as well. To receive only EWSS, give `ignore_dcr=True` too.
```python
azarashi.decode_stream(stream, 'ublox', callback=print, ignore_ewss=False)
```
For the azarashi command, give `--ewss`.
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600 --ewss
```
Pages are lost when the receiver outputs too much data for the baud rate. EWSS can be read only when eight pages come one after another, so raise the baud rate then.

A message comes in eight pages, which one satellite sends 2 seconds apart. Receiving it takes 16 seconds. `decode_stream()` gathers the pages of each satellite, and gives a report when there are eight. A message with a page that was not received is dropped. When the first page of the next message was not received either, there can be the error `The Frames are not Eight Pages in a Row`.

The pages have no number. azarashi makes sure that eight pages follow one another by the kind and the time of the navigation data in the same pages. It takes the navigation data to come in the order of Table 40 of the Galileo OS SIS ICD. If a satellite sends it in another order, azarashi cannot read the EWSS of that satellite, and gives the same error.

A message whose next page has not come after 16 seconds is dropped too, without an error. That time is measured by the time spent reading, and by how much of the signal of other Galileo satellites and of QZSS L1S was received in the meantime. A page that came while azarashi was not reading, as during a callback, is not taken to be late. If another program collects the data and hands it over 16 seconds or more apart, azarashi may be unable to read EWSS.

Saved data does not tell when a page came. When the other Galileo satellites and the QZSS L1S signal were not received well enough at the same time either, azarashi cannot tell how long a gap was. A gap of a multiple of 30 seconds can then, rarely, give the report of an old warning that has since been updated or cleared. Several such gaps can, very rarely, make a warning with another content. The same goes for data read in one go after a long callback or a long time without reading. Do slow work in another thread.

To decode a single message, join the frames of eight pages that came one after another from one satellite, in the order they came, and give them to `azarashi.decode(data, 'ublox')`. `sentence` of a report is such a byte string.

## Fields
The class of an EWSS report is `ewss.EmergencyWarning`. The [fields that every report has](reports.md#common-fields) have these values.

| Field | Value in EWSS |
|---|---|
| `sentence` | the UBX-RXM-SFRBX frames of the eight pages, joined |
| `message` | 20 bytes that hold the 160 bits taken from the eight pages |
| `raw` | 16 bytes that hold the 122 bits of the CAMF. They are the same whichever satellite sent them, so `==` and `unique` take equal warnings for one |
| `satellite_prn`, `satellite_svid` | the number of the Galileo satellite, from 1 to 36 |
| `satellite_id` | `None` |
| `nmea`, `preamble` | an empty string |
| `message_type` | `'EWSS'` |

`message_header` and `timestamp` are as in a DCX report.

The fields of the warning are the [A Fields](dcx.md#a-fields), [C Fields](dcx.md#c-fields) and [D Fields](dcx.md#d-fields) of a DCX report. Those from A12 to A17 always have a value. `camf` holds the received values of A1 to A18, and those of the C or D fields that A17 selects. EWSS does not have the EX fields that DCX adds to the CAMF.

`a6a7_hazard_onset_datetime` can be a week or more later than the real onset. A6 tells only whether the hazard begins in "this week" or "next week", and azarashi counts from the week of reception. The CAMF, however, keeps A6 and A7 the same in an update and in an All Clear. So when an update or an All Clear comes after the week of the first warning, the date is later by that much. Take the onset from the warning that came first.

The `type` of the JSON is `galileo.ewss.emergency_warning`. [JSON](json.md) gives its form.
