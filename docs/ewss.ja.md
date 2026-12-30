[azarashi](../README.ja.md) / [Reports](reports.ja.md) / EWSS

[English](ewss.md) | 日本語

# Galileo EWSS
EWSS（Emergency Warning Satellite Service）は、欧州の測位衛星 Galileo が警報を送信するサービスです。2026年12月の時点で、正式なサービスはまだ始まっていません。警報は、DCX と共通の [CAMF](camf.ja.md) という形式で書かれています。

**EWSS への対応は実験的なもので、インタフェースは安定していません。** 引数とオプション、フィールドの名前や値、JSON の形式を、どの版でも変えることがあります。

azarashi は、2026年12月に公開された Galileo OS SIS ICD Issue 2.3 に対応しています。2026年12月1日までの試験放送のメッセージは、配置がこの仕様と違うので、デコードできません。`LRC Mismatch` のエラーになります。

## Receiving
u-blox の受信機で受信します。受信機には、次の3つを設定してください。設定の例は [Preparation](preparation.ja.md) にあります。

- Galileo の E1 信号を受信します。日本でも受信できます。
- UBX-RXM-SFRBX フレームを出力します。
- 日付と時刻を出力します。NMEA の RMC センテンスか、UBX-NAV-PVT フレームを、同じポートに出力してください。

azarashi コマンドでは、`--ewss` を指定します。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600 --ewss
```
プログラムでは、`decode_stream()` に `ignore_ewss=False` を指定します。
```python
azarashi.decode_stream(stream, 'ublox', callback=print, ignore_ewss=False)
```
みちびきの災危通報も、一緒に受け取ります。EWSS だけを受け取るときは、コマンドでは `-r -x` を、プログラムでは `ignore_dcr=True` を加えてください。

## Pages
1つのメッセージは、同じ衛星が2秒ごとに送る8つのページに分かれて届きます。全部を受信するのに16秒かかります。azarashi は、衛星ごとにページを集め、8つ揃うとレポートにします。ページが1つでも欠けたメッセージは捨てます。

ページが欠けていないかは、ページに入っている航法データと、受信機が出力する時刻で確かめます。次のエラーが出たときは、受信機の設定を見直してください。

- `The Frames are not Eight Pages in a Row`: ページが欠けました。何度も出るときは、受信機が出力するデータの量に対して、ボーレートが低すぎることがあります。
- `No Time from the Receiver`: 受信機が日付と時刻を出力していません。

## GARLM Sentences
レポートの `nmea` には、メッセージを NMEA の `$GARLM` センテンスにしたものが入ります。保存しておけば、あとからデコードできます。
```shell
$ echo '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07' | azarashi nmea --ewss
```
`$GARLM` は、本来は捜索救助の返信メッセージのセンテンスです。捜索救助のメッセージは、コマンドと `decode_stream()` では読み飛ばし、`decode()` では AzarashiInvalidMessageError になります。

`$GARLM` には衛星の番号がありません。`$GARLM` から作ったレポートでは、`satellite_prn` と `satellite_svid` は `None` です。

## Fields
EWSS のレポートのクラスは `ewss.EmergencyWarning` です。[どのレポートにもあるフィールド](reports.ja.md#common-fields)のうち、DCR や DCX と違うものは次のとおりです。

| フィールド | EWSS での値 |
|---|---|
| `sentence` | 8つのページの UBX-RXM-SFRBX フレームをつないだもの。または、受け取った `$GARLM` センテンス |
| `message` | メッセージの160ビットを入れた20バイト |
| `raw` | CAMF の122ビットを入れた16バイト。どの衛星から届いても同じ値です。 |
| `satellite_prn`, `satellite_svid` | Galileo の衛星の番号。1から36です。 |
| `nmea` | azarashi が作った `$GARLM` センテンス |
| `satellite_id`, `preamble` | `None`。みちびきだけの項目です。 |
| `message_type` | `'EWSS'` |

`sentence` に入っている8つのフレームは、`azarashi.decode(report.sentence, 'ublox')` でもう一度デコードできます。

警報のフィールドは、[CAMF](camf.ja.md) にあります。A12 から A17 までのフィールドにも、必ず値が入ります。

JSON の `type` は `galileo.ewss.emergency_warning` です。形式は [JSON](json.ja.md) にあります。

## Example
次の例は、試験の警報をデコードします。文章で表示した例は [README](../README.ja.md#command) にあります。
```python
>>> import azarashi
>>> report = azarashi.decode('$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07')
>>> report.a1_message_type, report.a2_country_region_name, report.a4_hazard_type
('Test', 'Italy', 'Heat wave')
>>> report.a12_ellipse_centre_latitude, report.a13_ellipse_centre_longitude, report.a14_ellipse_semi_major_axis
(44.406043, 8.944313, 1.788)
```
