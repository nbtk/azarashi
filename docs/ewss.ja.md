[azarashi](../README.ja.md) / [Reports](reports.ja.md) / EWSS

[English](ewss.md) | 日本語

# Galileo EWSS
この文書は、Galileo EWSS のレポートを説明します。EWSS（Emergency Warning Satellite Service）は、欧州の測位衛星 Galileo が警報を送信するサービスです。2026年12月の時点で、正式なサービスはまだ始まっていません。EWSS のメッセージは、DCX と同じ CAMF という共通の形式で書かれています。

**EWSS への対応は実験的なもので、インタフェースは安定していません。** 引数とオプション、フィールドの名前や値、JSON の形式を、どの版でも変えることがあります。

azarashi は、2026年12月に公開された Galileo OS SIS ICD Issue 2.3 のとおりにメッセージを読みます。2026年12月1日までの試験放送のメッセージは、これと違う配置で送信されていたので、読めません。azarashi は、そのメッセージに `LRC Mismatch` のエラーを出します。

## Receiving
EWSS のメッセージは、Galileo の E1-B 信号で届きます。azarashi は、u-blox の受信機の UBX-RXM-SFRBX フレームから EWSS を読みます。受信機で、Galileo の受信と、UBX-RXM-SFRBX の出力を有効にしてください。日付と時刻も必要です。NMEA の RMC センテンスか UBX-NAV-PVT を、同じポートに出力してください。設定の例は、[Preparation](preparation.ja.md) にあります。
Galileo の信号は、日本でも受信できます。

`decode_stream()` は、`ignore_ewss=False` を指定したときに EWSS を読みます。QZSS の DCR も、同じように読みます。EWSS だけを受け取るときは、`ignore_dcr=True` も指定してください。
```python
azarashi.decode_stream(stream, 'ublox', callback=print, ignore_ewss=False)
```
azarashi コマンドでは、`--ewss` を指定します。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600 --ewss
```
受信機が出力するデータの量がボーレートに対して多すぎると、ページが欠けます。EWSS は8つのページが続けて届かないと読めないので、そのときはボーレートを上げてください。

1つのメッセージは、同じ衛星が2秒ごとに送る8つのページに分かれて届きます。受信には16秒かかります。`decode_stream()` は、衛星ごとにページを集め、8つ揃ったときにレポートを返します。途中のページを受信できなかったメッセージは捨てます。次のメッセージの先頭のページも受信できなかったときは、`The Frames are not Eight Pages in a Row` のエラーを出すことがあります。

ページには番号がないので、azarashi は、同じページが運ぶ航法データと、受信機が出力する時刻で、8つのページが続いていることを確かめます。受信機が時刻を出力しないと、メッセージごとに `No Time from the Receiver` のエラーを出します。

NMEA の `$GARLM` センテンスに入った EWSS も読めます。形式に `nmea` を指定し、`ignore_ewss=False` か `--ewss` を指定してください。レポートの `nmea` は、azarashi が作った `$GARLM` センテンスです。保存しておいて、あとから読めます。捜索救助のメッセージの入った `$GARLM` は読み飛ばします。

1つのメッセージだけをデコードするときは、同じ衛星から続けて届いた8つのページのフレームを、届いた順につないで、`azarashi.decode(data, 'ublox')` に渡します。レポートの `sentence` は、この形のバイト列です。

## Fields
EWSS のレポートのクラスは `ewss.EmergencyWarning` です。[どのレポートにもあるフィールド](reports.ja.md#common-fields)の値は、次のとおりです。

| フィールド | EWSS での値 |
|---|---|
| `sentence` | 8つのページの UBX-RXM-SFRBX フレームをつないだもの。`$GARLM` から読んだときは、そのセンテンスです。 |
| `message` | メッセージの160ビットを入れた20バイト |
| `raw` | CAMF の122ビットを入れた16バイト。どの衛星から届いても同じなので、`==` と `unique` は、同じ警報を1つとみなします。 |
| `satellite_prn`, `satellite_svid` | Galileo の衛星の番号。1から36です。`$GARLM` には衛星の番号がないので、`$GARLM` から読んだときは `None` です。 |
| `satellite_id` | `None` |
| `nmea` | azarashi が作った `$GARLM` センテンス。時刻の欄には受信時刻が入ります。 |
| `preamble` | 空の文字列 |
| `message_type` | `'EWSS'` |

`message_header` と `timestamp` は、DCX のレポートと同じです。

警報のフィールドは、DCX のレポートの [A Fields](dcx.ja.md#a-fields)、[C Fields](dcx.ja.md#c-fields)、[D Fields](dcx.ja.md#d-fields) と同じです。A12 から A17 までのフィールドは、いつも値を持ちます。`camf` は、受信した A1 から A18 までの値と、A17 が選ぶ C か D の値を持ちます。DCX が CAMF に足した EX のフィールドは、EWSS にはありません。

`a6a7_hazard_onset_datetime` は、実際より1週間以上遅い日時になることがあります。A6 は、災害の始まる週が「その週」か「次の週」かだけを表し、azarashi は受信した週から数えます。一方、CAMF は、更新や解除のときに A6 と A7 を変えないように定めています。そのため、最初の警報の週が終わったあとに届いた更新や解除では、日時がその分だけ遅くなります。始まる日時は、最初に届いた警報の値を使ってください。

JSON の `type` は `galileo.ewss.emergency_warning` です。形式は [JSON](json.ja.md) にあります。
