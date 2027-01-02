[azarashi](../README.ja.md) / Reports

[English](reports.md) | 日本語

# Reports

`decode()`、`iter_stream()`、`decode_stream()` で取得するレポートオブジェクトのリファレンスです。関数の使い方は [API](api.ja.md) を参照してください。

## Kinds of Reports

レポートのクラスはメッセージの種類によって異なります。クラスは `azarashi.reports` にあります。ドキュメントでは、`azarashi.reports.dcr.Tsunami` を `dcr.Tsunami` のように省略して表記します。各クラスのフィールドは、以下のドキュメントを参照してください。

- [DCR](dcr.ja.md): 気象庁が発表する防災気象情報です。災害種別ごとにクラスがあります。
- [DCX](dcx.ja.md): 気象庁以外の機関が発表する情報です。発信元ごとにクラスがあります。
- [EWSS](ewss.ja.md): Galileo が放送する警報です。クラスは1つです。

DCX と EWSS に共通のフィールドは [CAMF](camf.ja.md) を参照してください。

メッセージの種類は `isinstance()` または `message_type` で判別できます。

## Reading Fields

フィールドには属性としてアクセスします。`get_params()` メソッドを使うと、すべてのフィールドを辞書として取得できます。取得した辞書を変更しても、元のレポートには影響しません。JSON に変換する場合は [`to_json_dict()`](json.ja.md) を使ってください。

DCX と EWSS では、メッセージで使用されていないフィールドは `None` になり、`get_params()` の辞書には含まれません。

フィールド名のサフィックスには以下の意味があります。

- `_raw`: デコード前の値です。コード表に定義のない値もそのまま格納されます。
- `_en`: 英語名です。
- `_no`: コード番号です。レポートのクラスやテキストのフォーマットは、この番号で決まります。

プログラムで値を判定するときは、`_raw` と `_no` のフィールド、または DCX と EWSS のレポートの `camf` にある数値を使用してください。ほかのフィールドの文言は、今後のバージョンで修正されることがあります。

日時のフィールドは、タイムゾーンが UTC の `datetime` オブジェクトです。日時として不正な値を受信した場合は `None` になります。

`DayHourMinute` 型と `Coordinates` 型のフィールドには、デコード前の値が辞書で格納されています。

| 型 | キー |
|---|---|
| `DayHourMinute` | `day`、`hour`、`minute` |
| `Coordinates` | 緯度は `lat_ns`、`lat_d`、`lat_m`、`lat_s`、経度は `lon_ew`、`lon_d`、`lon_m`、`lon_s`。`lat_ns` と `lon_ew` は、0 が北緯・東経、1 が南緯・西経です。 |

## Common Fields

すべてのレポートに共通のフィールドです。以下は DCR と DCX の内容です。EWSS で内容が異なるフィールドは [EWSS](ewss.ja.md#fields) を参照してください。

| フィールド | 型 | 内容 |
|---|---|---|
| `sentence` | `str \| bytes` | 入力されたデータ（NMEA センテンス、UBX フレーム、16進数文字列など） |
| `message` | `bytes` | 250ビットの L1S メッセージ（32バイト） |
| `nmea` | `str` | `message` から生成した QZQSM センテンス |
| `raw` | `bytes` | `message` からプリアンブルや CRC など、衛星や送信ごとに変わる部分を除いたもの。`==` による比較に使われます。 |
| `timestamp` | `datetime` | 受信時刻 |
| `message_header` | `str \| bytes \| None` | 入力データのヘッダー。NMEA では `'$QZQSM'`、u-blox では UBX-RXM-SFRBX のヘッダー |
| `satellite_id` | `int \| None` | みちびきの衛星 ID。QZQSM センテンスに含まれる番号で、PRN の下位6ビット |
| `satellite_prn` | `int \| None` | 衛星の PRN |
| `satellite_svid` | `int \| None` | u-blox の受信機が出力する衛星番号（svId） |
| `preamble` | `str \| None` | L1S のプリアンブル（`'A'`、`'B'`、`'C'` のいずれか） |
| `message_type` | `str` | `'DCR'`、`'DCX'`、`'EWSS'` のいずれか |
| `is_test` | `bool` | 訓練またはテストのメッセージかどうか |
| `action` | `str \| None` | [メッセージの働き](json.ja.md#action)（`'issue'`、`'update'`、`'correction'`、`'cancellation'`、`'all_clear'`、`'test'`、`'unrecognized'` のいずれか）。DCX の空メッセージでは `None` |

`hex` フォーマットのようにヘッダーや衛星の情報を含まない入力では、`message_header`、`satellite_id`、`satellite_prn` は `None` になります。`satellite_svid` は u-blox の受信機で受信したメッセージでのみ設定されます。

DCR の訓練/試験のレポートの `action` は、実際の警報と同じ値になります。DCX と EWSS では、Alert でも、指示文や災害の種類がテストであることを示している場合、`is_test` は `True` になります。

## Text

`str(report)` は、レポートをヒューマンリーダブルなテキストに変換します。言語を指定する場合は `get_text()` メソッドを使います。
```python
report.get_text()            # デフォルトの言語
report.get_text('en')        # 英語。なければ None
report.get_text('en', 'ja')  # 英語。なければ日本語
report.get_texts()           # すべての言語: {'ja': '…', 'en': '…'}
```
デフォルトの言語と、テキストに含まれる時刻のタイムゾーンは以下のとおりです。

| レポート | デフォルト | ほかに選択できる言語 | タイムゾーン | 時刻の例 |
|---|---|---|---|---|
| DCR | 日本語 | 英語 | JST | 8月21日9時4分（日本語）、09:04 JST, 21 Aug.（英語） |
| DCR（南海トラフ地震に関連する情報） | 日本語 | なし | JST | 8月21日9時4分 |
| DCR（北西太平洋津波情報） | 英語 | なし | UTC | --08-21T00:04Z |
| DCX、EWSS（日本語を含むもの） | 日本語の行を含む英語（`ja`） | 英語 | UTC | 2026-09-17T01:00:00Z |
| DCX、EWSS（日本語を含まないもの） | 英語 | なし | UTC | 2026-09-17T01:00:00Z |

- DCR の英訳には気象庁の公式訳を使用し、公式訳がないものは azarashi が独自に翻訳しています。詳細は [English Translation Policy](english-translation-policy.md) を参照してください。
- DCX と EWSS のテキストでは、指示文と対象地域に日本語がある場合、`(ja)` の行に日本語も表示されます。`get_text('ja')` はこのテキストを返し、`get_text('en')` は `(ja)` の行を除いたテキストを返します。
- 火山の活動時刻は、日付までしかわからない場合に限り、UTC の日付で表示されます。

## Construction, Mutation and Subclassing

レポートの作成には `decode()`、`iter_stream()`、`decode_stream()` のいずれかを使ってください。コンストラクタの引数はバージョンによって変わることがあります。

レポートのフィールドは変更できますが、ほかのフィールドには反映されません。例えば `magnitude` を変更しても、`magnitude_raw`、`message`、`raw`、`nmea` は元の値のままです。JSON は `magnitude_raw` から生成されるため、こちらも変わりません。

レポートには独自の属性を追加できます。追加した属性は `get_params()` の辞書に含まれますが、JSON には含まれません。値は `copy.deepcopy()` でコピーできるオブジェクトにしてください。

フィールドを変更するときは、元の値と同じ型の値を設定してください。タイムゾーンのない日時や、長さの異なるリストなどを設定すると、テキストや JSON への変換に失敗することがあります。

レポートの等価演算子 `==` は、クラスと `raw` が一致するときに `True` を返します。衛星や受信時刻が異なっていても、内容が同じであれば等しいとみなされます。レポートは set の要素や dict のキーとしても使用できますが、その場合は `raw` を変更しないでください。

レポートのクラスは継承できます。`raw` が一致していても、サブクラスのレポートと親クラスのレポートは等しくなりません。

このドキュメントと [DCR](dcr.ja.md)、[DCX](dcx.ja.md)、[CAMF](camf.ja.md) に記載されている属性とメソッドは、同じメジャーバージョンの間、互換性を維持します。[EWSS](ewss.ja.md) と、`azarashi.definitions`、`azarashi.decoders`、`azarashi.json` 以下のモジュールは対象外です。
