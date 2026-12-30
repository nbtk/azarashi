[azarashi](../README.md) / [Reports](reports.md) / EWSS

English | [日本語](ewss.ja.md)

# Galileo EWSS
EWSS, the Emergency Warning Satellite Service, broadcasts warnings from Galileo, the European navigation satellite system. As of December 2026 the service has not officially started. The warnings are written in [CAMF](camf.md), the format that EWSS shares with DCX.

**The support for EWSS is experimental, and its interface is not stable.** The arguments and options, the names and values of the fields, and the form of the JSON can change in any version.

azarashi supports Galileo OS SIS ICD Issue 2.3, published in December 2026. The messages of the test broadcasts until 1 December 2026 have another layout and cannot be decoded. They give the error `LRC Mismatch`.

## Receiving
Receive EWSS with a u-blox receiver. Set it up to do these three things. [Preparation](preparation.md) shows how.

- Receive the Galileo E1 signal. It can be received in Japan too.
- Output UBX-RXM-SFRBX frames.
- Output the date and time, with the NMEA sentence RMC or the UBX-NAV-PVT frame, on the same port.

For the azarashi command, give `--ewss`.
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600 --ewss
```
In a program, give `ignore_ewss=False` to `decode_stream()`.
```python
azarashi.decode_stream(stream, 'ublox', callback=print, ignore_ewss=False)
```
You receive the messages of QZSS along with EWSS. To receive only EWSS, add `-r -x` to the command, or `ignore_dcr=True` in a program.

## Pages
A message comes in eight pages, which one satellite sends two seconds apart. Receiving all of them takes 16 seconds. azarashi gathers the pages of each satellite, and makes a report when there are eight. It drops a message that lacks even one page.

It makes sure that no page is missing by the navigation data in the pages and by the time that the receiver outputs. When one of these errors comes, look at the settings of the receiver again.

- `The Frames are not Eight Pages in a Row`: a page is missing. If this comes again and again, the baud rate may be too low for the amount of data that the receiver outputs.
- `No Time from the Receiver`: the receiver does not output the date and time.

## GARLM Sentences
`nmea` of a report has the message as an NMEA `$GARLM` sentence. If you save it, you can decode it later.
```shell
$ echo '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07' | azarashi nmea --ewss
```
`$GARLM` is originally the sentence for return link messages of search and rescue. The command and `decode_stream()` pass over those messages, and `decode()` raises AzarashiInvalidMessageError for them.

A `$GARLM` does not have the number of the satellite. In a report made from one, `satellite_prn` and `satellite_svid` are `None`.

## Fields
The class of an EWSS report is `ewss.EmergencyWarning`. Of [the fields that every report has](reports.md#common-fields), these differ from DCR and DCX.

| Field | Value in EWSS |
|---|---|
| `sentence` | the UBX-RXM-SFRBX frames of the eight pages, joined, or the `$GARLM` sentence that was given |
| `message` | 20 bytes that hold the 160 bits of the message |
| `raw` | 16 bytes that hold the 122 bits of the CAMF. They are the same whichever satellite sent them. |
| `satellite_prn`, `satellite_svid` | the number of the Galileo satellite, from 1 to 36 |
| `nmea` | the `$GARLM` sentence that azarashi made |
| `satellite_id`, `preamble` | `None`. Only QZSS has them. |
| `message_type` | `'EWSS'` |

The eight frames in `sentence` can be decoded again with `azarashi.decode(report.sentence, 'ublox')`.

The fields of the warning are in [CAMF](camf.md). Those from A12 to A17 always have a value too.

The `type` of the JSON is `galileo.ewss.emergency_warning`. [JSON](json.md) describes the format.

## Example
This example decodes a warning sent as a test. The [README](../README.md#command) shows one as text.
```python
>>> import azarashi
>>> report = azarashi.decode('$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07')
>>> report.a1_message_type, report.a2_country_region_name, report.a4_hazard_type
('Test', 'Italy', 'Heat wave')
>>> report.a12_ellipse_centre_latitude, report.a13_ellipse_centre_longitude, report.a14_ellipse_semi_major_axis
(44.406043, 8.944313, 1.788)
```
