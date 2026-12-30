[azarashi](../README.md) / [Reports](reports.md) / EWSS

English | [日本語](ewss.ja.md)

# Galileo EWSS
This document describes the reports of Galileo EWSS. With EWSS, the Emergency Warning Satellite Service, Galileo, the European navigation satellite system, broadcasts warnings. As of December 2026 the service has not officially started. An EWSS message is written in CAMF, the common format that DCX uses too.

**The support for EWSS is experimental, and its interface is not stable.** The arguments and options, the names and values of the fields, and the form of the JSON can change in any version.

azarashi reads messages as Galileo OS SIS ICD Issue 2.3, published in December 2026, lays them out. The messages of the test broadcasts until 1 December 2026 had another layout and cannot be read. azarashi reports a `LRC Mismatch` error for them.

## Receiving
EWSS messages come in the Galileo E1-B signal. azarashi reads them from the UBX-RXM-SFRBX frames of a u-blox receiver. Enable the reception of Galileo and the output of UBX-RXM-SFRBX in the receiver. The date and time are needed too, so have it output the NMEA sentence RMC or UBX-NAV-PVT on the same port. [Preparation](preparation.md) has examples of the settings.
The Galileo signal can be received in Japan too.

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

The pages have no number. azarashi makes sure that eight pages follow one another by the navigation data in the same pages and by the time that the receiver outputs. When the receiver outputs no time, there is the error `No Time from the Receiver` for each message.

azarashi also reads EWSS from the NMEA sentence `$GARLM`. Give `nmea` as the format, and `ignore_ewss=False` or `--ewss`. `nmea` of a report is the `$GARLM` sentence that azarashi made, which you can save and read later. A `$GARLM` with a message of search and rescue is passed over.

To decode a single message, join the frames of eight pages that came one after another from one satellite, in the order they came, and give them to `azarashi.decode(data, 'ublox')`. `sentence` of a report is such a byte string.

## Fields
The class of an EWSS report is `ewss.EmergencyWarning`. The [fields that every report has](reports.md#common-fields) have these values.

| Field | Value in EWSS |
|---|---|
| `sentence` | the UBX-RXM-SFRBX frames of the eight pages, joined, or the `$GARLM` sentence that the message was read from |
| `message` | 20 bytes that hold the 160 bits of the message |
| `raw` | 16 bytes that hold the 122 bits of the CAMF. They are the same whichever satellite sent them, so `==` and `unique` take equal warnings for one. |
| `satellite_prn`, `satellite_svid` | the number of the Galileo satellite, from 1 to 36. A `$GARLM` does not tell it, so it is `None` for a message read from one. |
| `satellite_id` | `None` |
| `nmea` | the `$GARLM` sentence that azarashi made. The field of the time has the reception time. |
| `preamble` | an empty string |
| `message_type` | `'EWSS'` |

`message_header` and `timestamp` are as in a DCX report.

The fields of the warning are the [A Fields](dcx.md#a-fields), [C Fields](dcx.md#c-fields) and [D Fields](dcx.md#d-fields) of a DCX report. Those from A12 to A17 always have a value. `camf` holds the received values of A1 to A18, and those of the C or D fields that A17 selects. EWSS does not have the EX fields that DCX adds to the CAMF.

`a6a7_hazard_onset_datetime` can be a week or more later than the real onset. A6 tells only whether the hazard begins in "this week" or "next week", and azarashi counts from the week of reception. The CAMF, however, keeps A6 and A7 the same in an update and in an All Clear. So when an update or an All Clear comes after the week of the first warning, the date is later by that much. Take the onset from the warning that came first.

The `type` of the JSON is `galileo.ewss.emergency_warning`. [JSON](json.md) gives its form.
