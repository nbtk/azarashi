[azarashi](../README.ja.md) / Reports

[English](reports.md) | 日本語

# Reports

この文書は、`decode()` と `decode_stream()` が返すレポートを説明します。使い方は [API](api.ja.md) にあります。

## Kinds of Reports

レポートのクラスは、メッセージの種類によって変わります。クラスごとのフィールドは、それぞれの文書にあります。

- [DCR](dcr.ja.md): 気象庁が発表する防災気象情報です。災害種別ごとにクラスが分かれます。
- [DCX](dcx.ja.md): 気象庁以外の機関が発表する情報です。発信元ごとにクラスが分かれます。
- [EWSS](ewss.ja.md): Galileo の衛星が送信する警報です。クラスは1つです。

DCX と EWSS の警報に共通のフィールドは、[CAMF](camf.ja.md) の文書にあります。

種類は、`isinstance()` か `message_type` で確かめられます。

## Reading Fields

フィールドは、属性として参照します。`get_params()` を使うと、すべてのフィールドを辞書で取り出せます。辞書を変更しても、もとのレポートは変わりません。JSON にするときは、[`to_json_dict()`](json.ja.md) を使ってください。

DCX と EWSS では、そのメッセージで使われていないフィールドは `None` です。`get_params()` の辞書には入りません。

名前の末尾には、次の意味があります。

- `_raw`: 受信した値そのものです。コード表に名前のない値も、ここに残ります。
- `_en`: 英語の表記です。
- `_no`: 受信したコードです。レポートのクラスや文章の形は、このコードで決まります。

日時のフィールドは、タイムゾーンが UTC の `datetime` です。時刻として正しくない値が届いたときは `None` になります。

型が `DayHourMinute` と `Coordinates` のフィールドは、受信した値の辞書です。

| 型 | キー |
|---|---|
| `DayHourMinute` | `day`、`hour`、`minute` |
| `Coordinates` | 緯度の `lat_ns`、`lat_d`、`lat_m`、`lat_s` と、経度の `lon_ew`、`lon_d`、`lon_m`、`lon_s`。`lat_ns` と `lon_ew` は、0 が北緯か東経、1 が南緯か西経です。 |

## Common Fields

どのレポートにも、次のフィールドがあります。表の内容は DCR と DCX のものです。EWSS で違うものは [EWSS の文書](ewss.ja.md#fields)にあります。

| フィールド | 型 | 内容 |
|---|---|---|
| `sentence` | `str \| bytes` | 受け取った入力。NMEA センテンス、UBX フレーム、16進数の文字列など |
| `message` | `bytes` | 250ビットの L1S メッセージを入れた32バイト |
| `nmea` | `str` | azarashi が `message` から作った QZQSM センテンス |
| `raw` | `bytes` | `message` から、プリアンブルや CRC など、衛星や送信ごとに変わる部分を除いたもの。`==` は、これを比較します。 |
| `timestamp` | `datetime` | 受信時刻 |
| `message_header` | `str \| bytes \| None` | 入力のヘッダ。NMEA では `'$QZQSM'`、u-blox では UBX-RXM-SFRBX のヘッダのバイト列 |
| `satellite_id` | `int \| None` | みちびきの衛星 ID。QZQSM センテンスに入る番号で、PRN の下位6ビット |
| `satellite_prn` | `int \| None` | 衛星の PRN |
| `satellite_svid` | `int \| None` | u-blox の受信機が衛星に付けた番号 |
| `preamble` | `str \| None` | L1S のプリアンブル。`'A'`、`'B'`、`'C'` のどれか |
| `message_type` | `str` | `'DCR'`、`'DCX'`、`'EWSS'` のどれか |

`hex` 形式のようにヘッダや衛星の情報を持たないメッセージでは、`message_header` と `satellite_id` と `satellite_prn` は `None` です。`satellite_svid` は u-blox から受け取ったときだけ値が入ります。

## Text

`str(report)` は、レポートを文章にします。言語を選ぶときは `get_text()` を使います。
```python
report.get_text()            # デフォルトの言語の文章です
report.get_text('en')        # 英語の文章です。なければ None です
report.get_text('en', 'ja')  # 英語の文章です。なければ日本語の文章です
report.get_texts()           # すべての言語の文章です。{'ja': '…', 'en': '…'}
```
デフォルトの言語と、文章の中の時刻のタイムゾーンは、レポートによって違います。

| レポート | デフォルトの言語 | ほかに選べる言語 | 時刻 | 時刻の例 |
|---|---|---|---|---|
| DCR | 日本語 | 英語 | JST | 8月21日9時4分、09:04 JST, 21 Aug. |
| DCR の南海トラフ地震に関連する情報 | 日本語 | なし | JST | 8月21日9時4分 |
| DCR の北西太平洋津波情報 | 英語 | なし | UTC | --08-21T00:04Z |
| DCX、EWSS | 英語 | なし | UTC | 2026-09-17T01:00:00Z |

- DCR の英語は、気象庁が公表している表現です。気象庁の英語がない部分は、azarashi が訳しています。詳しくは [English Translation Policy](english-translation-policy.md) にあります。
- 英語の文章の中の指示と地名に日本語があれば、`str(report)` には「(ja)」の付いた日本語の行も入ります。`get_text('en')` には入りません。
- 火山の活動時刻は、日付しかわからないときだけ、UTC の日付で表示します。

## Construction, Mutation and Subclassing

レポートは `decode()` か `decode_stream()` で作ってください。コンストラクタの引数は、版によって変わります。

レポートのフィールドは変更できます。変わるのは、変更したフィールドだけです。たとえば `magnitude` を変更しても、`magnitude_raw`、`message`、`raw`、`nmea` は変わりません。JSON も変わりません。JSON は `magnitude_raw` から作るからです。

レポートには、自分の属性を追加できます。追加した属性は `get_params()` の辞書に入りますが、JSON には入りません。値は、`copy.deepcopy()` でコピーできるものにしてください。

フィールドには、もとの値と同じ型の値を設定してください。タイムゾーンのない日時や、長さの揃わないリストなどを設定すると、`str()` や JSON への変換が失敗することがあります。

レポートの `==` は、クラスと `raw` が同じときに真です。衛星や受信時刻が違っても、同じ内容なら等しくなります。レポートは set の要素や dict のキーにもできますが、その間は `raw` を変更しないでください。

レポートのクラスは継承できます。継承したクラスのレポートと、もとのクラスのレポートは、`raw` が同じでも等しくなりません。

azarashi は、この文書と [DCR](dcr.ja.md)、[DCX](dcx.ja.md)、[CAMF](camf.ja.md) の文書に載っているレポートの属性とメソッドの互換性を、版番号の先頭の数が変わるまで保ちます。[EWSS](ewss.ja.md) は、この約束の対象外です。`azarashi.definitions`、`azarashi.decoders`、`azarashi.json` の中の名前も対象外です。
