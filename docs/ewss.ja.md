[azarashi](../README.ja.md) / [Reports](reports.ja.md) / EWSS

[English](ewss.md) | 日本語

# Galileo EWSS
EWSS（Emergency Warning Satellite Service）は、欧州の測位衛星 Galileo が警報を送信するサービスです。2026年12月の時点で、正式なサービスはまだ始まっていません。メッセージは、DCX と同じ CAMF という共通の形式で書かれています。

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
| `satellite_id` | `None` |
| `nmea` | azarashi が作った `$GARLM` センテンス |
| `preamble` | 空の文字列 |
| `message_type` | `'EWSS'` |

`sentence` に入っている8つのフレームは、`azarashi.decode(report.sentence, 'ublox')` でもう一度デコードできます。

警報のフィールドは、DCX のレポートの [A Fields](dcx.ja.md#a-fields)、[C Fields](dcx.ja.md#c-fields)、[D Fields](dcx.ja.md#d-fields) と同じです。DCX と違い、A12 から A17 までのフィールドには必ず値が入ります。EX のフィールドは DCX だけのものなので、EWSS にはありません。

災害の始まる日時（`a6a7_hazard_onset_datetime`）は、最初に届いた警報の値を使ってください。週をまたいで届いた更新や解除では、1週間以上遅い日時になることがあります。メッセージには「その週」か「次の週」かしか入っておらず、更新や解除でも変わらないからです。

JSON の `type` は `galileo.ewss.emergency_warning` です。形式は [JSON](json.ja.md) にあります。
