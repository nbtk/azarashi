[azarashi](../README.md) / [Reports](reports.md) / EWSS

# Galileo EWSS
この文書は、Galileo EWSS のレポートを説明します。EWSS（Emergency Warning Satellite Service）は、欧州の測位衛星 Galileo が警報を送信するサービスです。EWSS のメッセージは、DCX と同じ CAMF という共通の形式で書かれています。

**EWSS への対応は実験的なものです。** 次の3点に注意してください。

- **実際の放送では確かめていません。** azarashi は、2026年12月に公開された Galileo OS SIS ICD Issue 2.3 のとおりにメッセージを読みます。この仕様どおりのメッセージは、まだ受信例がありません。
- **2026年12月1日までの試験放送は読めません。** 試験放送のメッセージは、仕様と違う配置で送信されていました。azarashi は、試験放送のメッセージに `LRC Mismatch` のエラーを出します。
- **メッセージが本物かどうかは確かめません。** EWSS のメッセージは、OSNMA という仕組みで認証できます。azarashi は、この認証を検証しません。

## Receiving
EWSS のメッセージは、Galileo の E1-B 信号で届きます。azarashi が EWSS を読めるのは、u-blox の受信機の UBX-RXM-SFRBX フレームからだけです。受信機で、Galileo の受信と UBX-RXM-SFRBX の出力を有効にしてください。
Galileo の衛星は、日本からも受信できます。ただし、欧州向けの警報が、日本から見える衛星からも送信されるかどうかは、確認できていません。

`decode_stream()` は、`ignore_ewss=False` を指定したときに EWSS を読みます。
```python
azarashi.decode_stream(stream, 'ublox', callback=print, ignore_ewss=False)
```
azarashi コマンドでは、`--ewss` を指定します。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600 --ewss
```

1つのメッセージは、同じ衛星が2秒ごとに送る8つのページに分かれて届きます。受信には16秒かかります。`decode_stream()` は、衛星ごとにページを集め、8つ揃ったときにレポートを返します。途中のページを受信できなかったメッセージは、エラーを出さずに捨てます。

`decode()` には、8つのページのフレームを、届いた順につないで渡します。レポートの `sentence` は、この形のバイト列です。

## Fields
EWSS のレポートのクラスは `ewss.EmergencyWarning` です。[どのレポートにもあるフィールド](reports.md#common-fields)の値は、次のとおりです。

| フィールド | EWSS での値 |
|---|---|
| `sentence` | 8つのページの UBX-RXM-SFRBX フレームをつないだもの |
| `message` | 8つのページから取り出した160ビットを入れた20バイト |
| `raw` | CAMF の122ビットを入れた16バイト。どの衛星から届いても同じなので、`==` と `unique` は、同じ警報を1つとみなします |
| `satellite_prn`, `satellite_svid` | Galileo の衛星の番号。1から36です |
| `satellite_id` | `None` |
| `nmea`, `preamble` | 空の文字列 |
| `message_type` | `'EWSS'` |

警報のフィールドは、DCX のレポートの [A Fields](dcx.md#a-fields)、[C Fields](dcx.md#c-fields)、[D Fields](dcx.md#d-fields) と同じです。A12 から A17 までのフィールドは、いつも値を持ちます。`camf` は、受信した A1 から A18 までの値と、C と D の値を持ちます。DCX が CAMF に足した EX のフィールドは、EWSS にはありません。

JSON の `type` は `galileo.ewss.emergency_warning` です。形式は [JSON](json.md) にあります。
