[azarashi](../README.ja.md) / [Reports](reports.ja.md) / EWSS

[English](ewss.md) | 日本語

# Galileo EWSS
この文書は、Galileo EWSS のレポートを説明します。EWSS（Emergency Warning Satellite Service）は、欧州の測位衛星 Galileo が警報を送信するサービスです。2026年12月の時点で、正式なサービスはまだ始まっていません。EWSS のメッセージは、DCX と同じ CAMF という共通の形式で書かれています。

**EWSS への対応は実験的なものです。** フィールドの名前や値、JSON の形式を、あとの版で変えることがあります。次の3点に注意してください。

- **実際の放送では確かめていません。** azarashi は、2026年12月に公開された Galileo OS SIS ICD Issue 2.3 のとおりにメッセージを読みます。この仕様どおりのメッセージの受信例は、まだ見つかっていません。
- **2026年12月1日までの試験放送は読めません。** 公開されている受信記録を調べたところ、試験放送のメッセージは、どれも仕様と違う配置で送信されていました。azarashi は、そのメッセージに `LRC Mismatch` のエラーを出します。
- **メッセージが本物かどうかは確かめません。** azarashi は、Galileo の認証の仕組み（OSNMA）による検証をしません。偽の電波で送信された警報も、本物と同じように表示します。

## Receiving
EWSS のメッセージは、Galileo の E1-B 信号で届きます。azarashi が EWSS を読めるのは、u-blox の受信機の UBX-RXM-SFRBX フレームからだけです。受信機で、Galileo の受信と UBX-RXM-SFRBX の出力を有効にしてください。設定の例は、[Preparation](preparation.ja.md) にあります。
Galileo の信号は、日本でも受信できます。ただし、欧州向けの警報が、日本から見える衛星からも送信されるかどうかは、確認できていません。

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

ページには番号がないので、azarashi は、同じページが運ぶ航法データの種類と時刻で、8つのページが続いていることを確かめます。航法データの順番は、Galileo OS SIS ICD の Table 40 のとおりとみなします。衛星がこれと違う順番で送信すると、azarashi は、その衛星の EWSS を読めず、同じエラーを出します。

次のページを16秒待っても届かなかったメッセージも、エラーを出さずに捨てます。待った時間は、データを読んだ時間と、その間に受信した、ほかの Galileo の衛星や QZSS の L1S 信号の量で測ります。コールバックの処理など、azarashi がデータを読んでいない間に届いたページは、遅れたとはみなしません。ほかのプログラムがデータをため込み、16秒以上の間隔でまとめて渡すと、EWSS を読めないことがあります。

保存したデータからは、ページが届いた時刻がわかりません。ほかの Galileo の衛星や QZSS の L1S 信号も、同じときに十分に受信できていないと、azarashi は、途切れの長さがわかりません。そのため、30秒の倍数の長さの途切れがあると、まれに、すでに更新や解除をされた古い警報のレポートを返すことがあります。途切れが重なると、ごくまれに、内容の違う警報を作ることもあります。コールバックや読み取りの間隔が長く、その間に届いたデータをまとめて読むときも同じです。時間のかかる処理は、別のスレッドでしてください。

1つのメッセージだけをデコードするときは、同じ衛星から続けて届いた8つのページのフレームを、届いた順につないで、`azarashi.decode(data, 'ublox')` に渡します。レポートの `sentence` は、この形のバイト列です。

## Fields
EWSS のレポートのクラスは `ewss.EmergencyWarning` です。[どのレポートにもあるフィールド](reports.ja.md#common-fields)の値は、次のとおりです。

| フィールド | EWSS での値 |
|---|---|
| `sentence` | 8つのページの UBX-RXM-SFRBX フレームをつないだもの |
| `message` | 8つのページから取り出した160ビットを入れた20バイト |
| `raw` | CAMF の122ビットを入れた16バイト。どの衛星から届いても同じなので、`==` と `unique` は、同じ警報を1つとみなします |
| `satellite_prn`, `satellite_svid` | Galileo の衛星の番号。1から36です |
| `satellite_id` | `None` |
| `nmea`, `preamble` | 空の文字列 |
| `message_type` | `'EWSS'` |

`message_header` と `timestamp` は、DCX のレポートと同じです。

警報のフィールドは、DCX のレポートの [A Fields](dcx.ja.md#a-fields)、[C Fields](dcx.ja.md#c-fields)、[D Fields](dcx.ja.md#d-fields) と同じです。A12 から A17 までのフィールドは、いつも値を持ちます。`camf` は、受信した A1 から A18 までの値と、A17 が選ぶ C か D の値を持ちます。DCX が CAMF に足した EX のフィールドは、EWSS にはありません。

`a6a7_hazard_onset_datetime` は、実際より1週間以上遅い日時になることがあります。A6 は、災害の始まる週が「その週」か「次の週」かだけを表し、azarashi は受信した週から数えます。一方、CAMF は、更新や解除のときに A6 と A7 を変えないように定めています。そのため、最初の警報の週が終わったあとに届いた更新や解除では、日時がその分だけ遅くなります。始まる日時は、最初に届いた警報の値を使ってください。

JSON の `type` は `galileo.ewss.emergency_warning` です。形式は [JSON](json.ja.md) にあります。
