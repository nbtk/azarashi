[azarashi](../README.ja.md) / JSON

[English](json.md) | 日本語

# JSON Output v2

レポートを JSON に変換したときのフォーマットのリファレンスです。JSON は、レポートの `to_json_dict()` と `to_ndjson()`、または azarashi コマンドの `--json` オプションで出力できます。全体の構造は [Record](#record) を参照してください。

- [JSON Schema](../azarashi/json/schemas/report-v2.schema.json): 19種類すべてのレポートを定義しています。Draft 2020-12 に準拠しています。
- [コード表](json/code-tables-v2.json): すべてのコードの名称
- [出力例（整形済み）](json/report-v2.examples.pretty.json)
- [出力例（NDJSON）](json/report-v2.examples.ndjson)

## API

```python
import sys
import azarashi

report = azarashi.decode(sentence, 'nmea')
record = report.to_json_dict()
sys.stdout.write(report.to_ndjson())
schema = azarashi.json_schema()
tables = azarashi.json_code_tables()
```

- `report.to_json_dict()`: レポートを JSON に変換できる辞書にして返します。このドキュメントでは、この辞書をレコードと呼びます。
- `report.to_ndjson()`: レコードを1行の JSON 文字列にして返します。末尾には改行が付きます。
- `json_schema()`: JSON Schema を辞書で返します。
- `json_code_tables()`: [コード表](#code-tables)を辞書で返します。

辞書の型は `dict[str, JsonValue]` です。`JsonValue` は JSON の値を表す型で、`azarashi` からインポートできます。返された辞書を変更しても、レポートには影響しません。

## CLI

```shell
$ azarashi nmea --input messages.log --json > reports.ndjson
$ azarashi ublox --input /dev/ttyUSB0 --json --unique
```

出力とエラーの扱いについては [CLI](cli.ja.md#json-output) を参照してください。

## Record

```json
{
  "schema_version": 2,
  "type": "qzss.dcx.l_alert",
  "is_test": false,
  "message_id": "qzss.dcx:cde14816c7200000000000000000002a334000000000000010",
  "series": {"lifecycle": "all_clear", "key": "111.1.36.43213"},
  "reception": {
    "at": "2026-03-07T06:00:00.000Z",
    "satellite": {"system": "qzss", "prn": 185},
    "nmea": "$QZQSM,57,C6B084CDE14816C7200000000000000000002A33400000000000001112B9590*70"
  },
  "texts": {"en": "### DCX Message - L-Alert ###\n..."},
  "data": {"...": "..."}
}
```

キーが存在しない場合と、値が `null` の場合では、意味が異なります。

- キーが存在しない場合: その項目は、このレコードには該当しません。例えば、緊急地震速報には `series.key` がありません。
- 値が `null` の場合: その項目は該当しますが、値が不明です。例えば、入力に衛星の情報が含まれない場合、`reception.satellite` は `null` になります。

| キー | 項目 | 内容 |
|---|---|---|
| `schema_version` | フォーマットのバージョン | 整数 `2` |
| `type` | レポートの種類 | `qzss.dcr.tsunami` などの識別子 |
| `is_test` | 訓練/試験かどうか | 真偽値 |
| `message_id` | メッセージの識別子 | `==` で等しいレポートは同じ値になります。[Duplicates](#duplicates) を参照してください。 |
| `series` | ほかのメッセージとの関連 | [Series](#series) を参照してください。関連のないレポートには存在しません。 |
| `reception` | 受信時刻と衛星 | 受信ごとに変わる値 |
| `texts` | テキスト | 言語ごとのテキスト |
| `data` | デコード結果 | レポートの種類ごとに異なる項目 |

`is_test` は、DCR では通報区分が 7（訓練/試験）、DCX と EWSS では A1 が 0（Test）のときに `true` になります。DCX の空メッセージ（`qzss.dcx.null`）には警報が含まれないため、`is_test` は常に `false` です。

### Reception

| キー | 内容 |
|---|---|
| `at` | 受信時刻（UTC）。ミリ秒単位で、末尾は `Z` |
| `satellite` | `{"system": "qzss", "prn": 186}`。不明な場合は `null`。EWSS では `system` が `galileo` になり、`prn` は Galileo の衛星番号です。 |
| `nmea` | azarashi が生成したセンテンス。DCR と DCX では QZQSM、EWSS では GARLM です。末尾の改行は含みません。 |

QZQSM センテンスのフォーマットは `$QZQSM,<衛星 ID>,<63桁の16進数のメッセージ>*<チェックサム>` です。衛星 ID は L1S の PRN の下位6ビットを10進数で表したもので、例えば PRN183 では 55 になります。入力に衛星の情報が含まれない場合、衛星 ID は 55 になります。受信した衛星は `satellite` で確認してください。

GARLM センテンスのフォーマットは `$GARLM,<メッセージの先頭15桁>,<受信時刻の時分秒>,5,<メッセージの残り24桁>*<チェックサム>` です。メッセージは16進数で表します。GARLM センテンスには衛星の情報が含まれないため、GARLM から作成したレポートの `satellite` は `null` になります。

### Texts

`texts` には、言語コードをキーとしてテキストが格納されます。内容は `report.get_texts()` と同じです。

| レポート | `ja` | `en` |
|---|---|---|
| DCR | あり | あり |
| DCR（南海トラフ地震に関連する情報） | あり | なし |
| DCR（北西太平洋津波情報） | なし | あり |
| DCX、EWSS | なし | あり |

`str(report)` で `(ja)` の行に併記される日本語は、`en` には含まれません。日本語の指示文と地名は、`data` の各コードの `labels.ja` で取得できます。

## Duplicates

同じメッセージは繰り返し放送されます。`message_id` は、内容が同じメッセージであれば、受信した衛星が異なっていても同じ値になります。`message_id` が一致するかどうかは、レポートを `==` で比較した結果と同じです。

```text
qzss.dcr:af89a820000324000050400548c5e2c000000003dff8001c000010
qzss.dcx:0de102111de000000000000000000001134000000000000000
galileo.ewss:4d848e8835808cbf27865c1ccf026000
```

`message_id` は、メッセージの種類とレポートの `raw` の16進数表記をコロンで連結したものです。`raw` はメッセージの以下の範囲を取り出したビット列で、最後のバイトの余ったビットは 0 で埋められます。

| メッセージ | `raw` の範囲 | `raw` の長さ |
|---|---|---|
| DCR | Message Type から Vn（Version Number）まで | 27バイト（54桁） |
| DCX | CAMF の A1 から Vn まで | 25バイト（50桁） |
| EWSS | CAMF の A1 から A18 まで | 16バイト（32桁） |

DCR の日時には年が、DCX と EWSS の日時には日付が含まれないため、別の発表でも `message_id` が一致することがあります。例えば以下の2つは、ほかの内容が同じであれば `message_id` も同じになります。

- DCR: 2026年3月10日10時0分の発表と、2027年3月10日10時0分の発表
- DCX と EWSS: ある週の月曜日13時0分に発生する災害の警報と、翌週の月曜日13時0分に発生する災害の警報

DCR の `data.report_time.value` と、DCX、EWSS の `data.onset.value` には、受信時刻をもとに補完した年や日付が含まれています。別の発表かどうかを判別するには、これらの値も比較してください。ただし `onset` の値は、同じ警報でも[受信した週によって変わることがあります](#time)。発生日時の指定がない警報（A7 が 0）では、`onset` の値は `null` になります。

## Series

`lifecycle` は、レポートが発表、訂正、取消、更新、解除のどれに該当するかを示します。

| レポート | 元のコード | `lifecycle` |
|---|---|---|
| DCR | 情報形態が 0（発表） | `issue` |
| DCR | 情報形態が 1（訂正） | `correction` |
| DCR | 情報形態が 2（取消） | `cancellation` |
| DCR | 未定義の情報形態 | `null` |
| DCX、EWSS | A1 が 1（Alert） | `issue` |
| DCX、EWSS | A1 が 2（Update） | `update` |
| DCX、EWSS | A1 が 3（All Clear） | `all_clear` |

DCX と EWSS のテスト（A1 が 0）と、DCX の空メッセージには `lifecycle` がありません。

`key` は、更新や解除のメッセージがどの警報に対するものかを識別するための文字列です。同じ警報に関するレポートは、`key` が一致します。`key` は、仕様書で警報の識別に使うと定められた項目の値を `.` で連結したものです。

| レポート | `key` に使われる項目 | 例 |
|---|---|---|
| DCX（L-Alert、地方公共団体からの情報） | A2、A3、A4、EX1 | `111.1.36.43213` |
| DCX（J-Alert） | A2、A3、A4 | `111.2.95` |
| EWSS | A2、A3、A4、A6、A7 | `108.4.71.0.2101` |
| DCR（南海トラフ地震に関連する情報） | 発表時刻、通報区分、情報形態、地震関連情報の種類、総ページ数 | `2026-08-21T01:35Z.7.0.5.27` |

警報の識別に使う項目は、DCX では IS-QZSS-DCX-004 の 4.2.3.1、EWSS では CAMF Issue 1.2 の 3.4 で規定されています。

例えば `111.1.36.43213` は、日本（A2=111）の L-Alert（A3=1）から配信された、熊本県宇城市（EX1=43213）の地震（A4=36）の警報を表します。

`key` を使用するときは、以下の点に注意してください。

- DCX と EWSS の `key` には日付が含まれないため、別の日に発表された警報と一致することがあります。受信時刻もあわせて判断してください。
- テストのレポートの `key` が、実際の警報の `key` と一致することがあります。先に `is_test` を確認してください。
- 南海トラフ地震に関連する情報は、1つの発表が複数のページに分割されています。同じ発表のページは `key` が一致します。
- 上の表にないレポートには `key` がありません。

`lifecycle` と `key` のどちらもないレポートには、`series` がありません。

## Status

`data` に含まれるコード、数量、時刻、位置、楕円には `status` があります。値を使用する前に、`status` が `valid` であることを確認してください。

| `status` | 意味 |
|---|---|
| `valid` | 有効な値 |
| `assumed` | 仮の値。緊急地震速報の仮定震源要素（仕様書の assumptive hypocenter）の深さとマグニチュード |
| `special` | 仕様書で特別な意味が割り当てられた値。数値や時刻としては使用できません。意味は `labels` で確認できます。 |
| `undefined` | コード表に定義のない値 |

`special` には、以下のようなものがあります。

- 不明な値: 「不明 / Unknown」
- 該当する値がないことを示すコード: 「なし / None」「該当情報なし / No data」「指示なし / No instruction」
- 仕様書で未使用とされている値: 「Not used」
- コード表にない値の代わりに気象庁が使用する値: 「その他の警報」「北海道のその他の市町村」など
- 月または年までしか判明していない火山の活動時刻（Du が 6 または 7）

## Codes and Labels

```json
{
  "status": "valid",
  "code": "610",
  "table": "qzss.dcr.tsunami_forecast_region",
  "labels": {"ja": "高知県", "en": "Kochi Prefecture"}
}
```

`code` は受信したコード、`table` はそのコードが定義されている表の名前です。`code` は10進数の文字列で、[コード表](#code-tables)のキーに対応しています。このドキュメントでは、このオブジェクトをコードオブジェクトと呼びます。

`table` のフォーマットは `<仕様の名前>.<表の名前>` です。国やバージョンによって内容が異なる表では、末尾に `.` で区切って国とバージョンが付きます。

| `table` | 内容 |
|---|---|
| `qzss.dcr.<表の名前>` | DCR の表（`qzss.dcr.tsunami_height` など） |
| `camf.a1_message_type` など | CAMF の A1〜A10、A17、C7〜C10、D1〜D36 |
| `camf.a3_provider_identifier.country_N` | 国 N（A2）の A3 |
| `camf.a11_instruction_library.international.version_V.list_a`、`camf.a11_instruction_library.international.version_V.list_b` | 国際ライブラリ（A9=0）のバージョン V の List A と List B |
| `camf.a11_instruction_library.country_N.version_V` | 国 N の国別ライブラリ（A9=1）のバージョン V |
| `camf.c10_instruction_library_for_second_ellipse.version_V` | C10 の指示文のバージョン V。V が 0 の場合は `.version_0` が付かず、`camf.c10_instruction_library_for_second_ellipse` になります。 |
| `qzss.dcx.ex1_target_area_code` | DCX の EX1 の地域コード。EX8=1 のときの EX9 にも使用されます。 |
| `qzss.dcx.ex2_evacuate_direction_type` | DCX の EX2 |
| `qzss.dcx.ex9_target_area_code_list` | DCX の EX9 の都道府県コード。`code` は 1（北海道）から 47（沖縄県）までで、DCR の都道府県コードと同じです。 |

N と V は、受信したコードの値です。

`labels` はコードの名称です。日本語の名称は `ja`、英語の名称は `en` に格納されます。名称がない言語のキーは存在しません。`status` が `undefined` のコードでは、`labels` は `{}` になります。

DCR の英訳には気象庁の公式訳を使用し、公式訳がないものは azarashi が独自に翻訳しています。独自訳の一覧は [English Translation Policy](english-translation-policy.md) にあります。防災事項の独自訳には、末尾に `(Translated by azarashi)` が付きます。日本語と英語で内容が異なる場合は、日本語が優先されます。

「指示なし」など、値がないことを示すコードの `status` と `labels` は以下のとおりです。

| 項目 | コード | `status` | `labels` |
|---|---|---|---|
| A11（日本のライブラリ） | 0 | `special` | `{"ja": "指示なし", "en": "No instruction"}` |
| A11（国際ライブラリの List A、List B）、C10 | 0 | `special` | `{"en": "No instruction"}` |
| A11（国際ライブラリの List B） | 29、30 | `undefined` | `{}` |
| A4、および日本、オーストラリア、フィジー、タイの A3 | 0 | `special` | `{"en": "Not used"}` |

azarashi が対応していない国やバージョンでは、コード 0 も `undefined` になります。

### Instruction

`data.instruction` には、A9 のライブラリ（`library`）、A10 のバージョン（`library_version`）、A11 の指示文（`content`）が格納されます。国際ライブラリ（A9=0）では、`content.list_a` と `content.list_b` に、それぞれ5ビットのコードを表すコードオブジェクトが格納されます。各オブジェクトの `identifier` は、CAMF で定義された指示文の識別子（`IC-A-04`、`IC-B-02` など）です。A10 のバージョンに対応していない場合は、両方のオブジェクトの `status` が `undefined`、`identifier` が `null` になります。`source.a11` は、分割前の10ビットの値です。

国別ライブラリ（A9=1）では、`content` に10ビットのコードを表すコードオブジェクトが格納されます。`identifier` と `source` はありません。

## Code Tables

コード表は、すべてのコードの名称をまとめた1つの JSON ファイルです。レコードの `table` と `code` をキーにして参照できます。ファイルは [docs/json/code-tables-v2.json](json/code-tables-v2.json) にあり、Python では `json_code_tables()` で取得できます。

`status` と `labels` は、レコードの値と同じです。ただし、緊急地震速報の仮定震源要素の深さとマグニチュードは、コード表では `valid`、レコードでは `assumed` になります。

```json
{
  "schema_version": 2,
  "tables": {
    "qzss.dcr.seismic_intensity_lower_limit": {
      "source": "IS-QZSS-DCR-017 Table 4.1.2-8",
      "codes": {
        "1": {"status": "valid", "labels": {"ja": "震度0", "en": "Seismic intensity of 0"}},
        "15": {"status": "special", "labels": {"ja": "不明", "en": "Unknown"}}
      }
    }
  }
}
```

| キー | 内容 |
|---|---|
| `source` | 仕様書の表番号 |
| `codes` | コードごとの `status` と `labels`。`status` は `valid` または `special` です。 |

コードの大小関係は、値の大小関係と一致しません。例えば、国内津波の高さのコード 15「その他の津波の高さ」は、コード 6「10m超」より高いことを意味しません。値を比較する場合は、[数量](#quantities)の `value` または `range` を使用してください。

azarashi が対応していない国やバージョンの表は、コード表に含まれません。該当するコードは、レコードでは `status` が `undefined`、`labels` が `{}` になります。

## Quantities

深さや高さなど、数値を表すコードには、コードオブジェクトに数値の情報が追加されます。

```json
{
  "status": "valid",
  "value": 40,
  "unit": "km",
  "code": "40",
  "table": "qzss.dcr.depth_of_hypocenter",
  "labels": {"ja": "40km", "en": "40 km"}
}
```

| キー | 内容 |
|---|---|
| `value` | 単一の数値 |
| `range` | 数値の範囲。`{"lower": 下限, "upper": 上限}` の形式で、上限または下限がない場合は `null` |
| `unit` | UCUM の単位。`Cel` は ℃、`"1"` は無次元量（マグニチュードや倍率など） |
| `relative_to` | 倍率や相対角度の基準。同じレコード内の項目を示します。CAMF の D4 と C7〜C9 にのみ存在します。 |

1つのオブジェクトに `value` と `range` の両方が含まれることはありません。「不明」などの `special` のコードと、`undefined` のコードでは、`value` は `null` になります。北西太平洋津波の高さの `Huge` や `High` のように、数値で表せない `valid` のコードには、`value` も `range` もありません。範囲の境界値を含むかどうかは、`labels` の「未満」や「超」などの表現で判断してください。

例外として、震源のマグニチュードのコード 126「不明(8.0より大きい)」は、`status` が `special`、`range` が `{"lower": 8, "upper": null}` になります。

### Tsunami Height

国内津波の高さのコードと範囲は以下のとおりです。h は津波の高さ（m）です。

| コード | 名称 | 範囲 |
|---|---|---|
| 1 | 0.2m未満 | h < 0.2 |
| 2 | 1m | 0.2 ≤ h ≤ 1 |
| 3 | 3m | 1 < h ≤ 3 |
| 4 | 5m | 3 < h ≤ 5 |
| 5 | 10m | 5 < h ≤ 10 |
| 6 | 10m超 | 10 < h |
| 13 / 14 | 該当情報なし / 不明 | `special`、`value` は `null` |
| 15 | その他の津波の高さ | `special`、`value` は `null` |

範囲の境界は[気象庁の高さ区分](https://www.jma.go.jp/jma/kishou/know/jishin/joho/tsunamiinfo.html)に対応しています。

北西太平洋津波の高さのコード 1〜4 では、`range` は仕様書の表の範囲（0.3〜1 など）になります。コード 508 `More than 10m` の `range` は `{"lower": 10, "upper": null}` です。コード 511 `Unknown` の `status` は `special` です。

### Hazard Details

CAMF の災害別詳細（D1〜D36）のうち、数値を表す以下の12項目も同じフォーマットで出力されます。

| 項目 | キー | 単位 |
|---|---|---|
| D1 マグニチュード | `range` | `1` |
| D3 主楕円の中心から震央への方位角 | `value` | `deg` |
| D4 主楕円の中心から震央までの距離 | `value` | `1`（主楕円の長半径に対する倍率）。km に換算するには `value` × `main_ellipse.value.semi_major_axis_km` を計算してください。 |
| D5 波の高さ | `range` | `m` |
| D6 気温 | `range` | `Cel`（℃） |
| D8 風速 | `range` | `km/h` |
| D9 降水量 | `range` | `mm/h` |
| D13 視程 | `range` | `m` |
| D14 積雪深 | `range` | `cm` |
| D26 10万人あたりの患者数 | `range` | `1` |
| D27 騒音 | `range` | `dB` |
| D29 停電などの推定継続時間 | `range` | `min` |

仕様書の表には、`1.0-1.9` と `2.0-2.9` のように範囲が連続していないものがあります。azarashi は、範囲が連続するように、上限を次の範囲の下限に合わせます。例えば、D1 の「1.0-1.9」の `range` は `{"lower": 1.0, "upper": 2.0}`、D8 の「6km/h < v < 11km/h」の `range` は `{"lower": 6, "upper": 12}` になります。人数を表す D26 は整数なので、仕様書の範囲をそのまま使用します。

仕様書の表に複数の単位が混在している項目は、1つの単位に統一されます。視程はメートル、停電などの継続時間は分です。

D2 は日本の震度階級（5弱、5強など）で表されるため、数量ではなくコードとして出力されます。上の表にないほかの項目も数値ではないため、コードとして出力されます。

## Time

```json
{
  "status": "valid",
  "value": "2026-08-21T00:01:00Z",
  "precision": "minute",
  "source": {"day": 21, "hour": 0, "minute": 1}
}
```

| キー | 内容 |
|---|---|
| `value` | 日時（UTC）。末尾は `Z`。`status` が `valid` でない場合は `null` |
| `precision` | 時刻の精度（`minute`、`hour`、`day` のいずれか） |
| `labels` | `special` の時刻の意味 |
| `source` | メッセージに含まれる時刻の値。`status` にかかわらず、必ず存在します。 |

`precision` は、`status` が `valid` の場合にのみ存在します。

メッセージに含まれない年や月、週は、以下の時刻をもとに補完されます。

| 項目 | `status` | `source` | 補完に使用する時刻 |
|---|---|---|---|
| `report_time` | `valid` | 月、日、時、分 | `reception.at` |
| `occurrence_time`、`reference_time`、降灰の `activity_time` | `valid`、`undefined` | 日、時、分 | `report_time` |
| 火山の `activity_time` | `valid`、`special`、`undefined` | 日、時、分 | `report_time` |
| 津波と北西太平洋津波の `arrival` | `valid`、`special`、`undefined` | 日、時、分 | `report_time` |
| DCX と EWSS の `onset` | `valid`、`special`、`undefined` | 週、曜日と時刻（分単位の通し番号） | `reception.at` |

時刻以外の意味を持つ値を受信した場合、`status` は `special` になり、その意味が `labels` に格納されます。

| 項目 | `labels` |
|---|---|
| 津波の `arrival` | 「津波到達中と推測」「該当情報なし」とその英訳 |
| 北西太平洋津波の `arrival` | `Arrived or Unknown` |
| 火山の `activity_time` | Du が 6 または 7 のときの Du の名称（`Approximate time (month)` など） |
| DCX と EWSS の `onset` | `Not used`（A7 が 0） |

火山の `activity_time` の `precision` は、活動時刻の曖昧さ（Du）で決まります。Du が 0〜3 の場合は `minute`、4 の場合は `hour`、5 の場合は `day` です。火山のレコードには、Du のコードオブジェクト `activity_time_ambiguity` も必ず含まれます。表は `qzss.dcr.ambiguity_of_activity_time` です。この表の `labels` は DCR の仕様書の英語表記で、日本語（`ja`）はありません。

DCX と EWSS の `onset` は、最初に受信した警報の `value` を使用してください。メッセージには「今週」か「翌週」か（A6）の情報しかなく、更新や解除のメッセージでも元の値のまま送信されます。そのため、週をまたいで受信すると、`status` が `valid` でも1週間以上あとの日時になることがあります。

## Regions, Forecasts and Positions

地域ごとの情報は、1つの地域を1つのオブジェクトで表した配列で出力されます。津波の `forecasts` の要素には、`region`、`arrival`、`height` が必ず含まれます。ほかの警報の配列も、地域と警報の内容を1つの要素にまとめています。例えば、洪水の `warnings` の要素は `{region, warning}` です。

DCX の `target_regions` は、地域のコードオブジェクトの配列です。対象地域が指定されていない場合（EX1 が 0）は、空の配列になります。`main_ellipse` もある場合は、楕円が警報の対象範囲を表し、`target_regions` にはその市区町村が入ります。楕円は、市区町村より広いことも狭いこともあります。EX9 のコードは、EX8 の値によって都道府県または市町村を表します。都道府県の場合は `qzss.dcx.ex9_target_area_code_list`、市町村の場合は EX1 と同じ `qzss.dcx.ex1_target_area_code` の表が使用されます。

DCR の位置のフォーマットは以下のとおりです。

```json
{
  "status": "valid",
  "value": {"latitude": 26.6, "longitude": 127.6},
  "unit": "deg",
  "source": {
    "latitude_hemisphere": 0, "latitude_degrees": 26, "latitude_minutes": 36, "latitude_seconds": 0,
    "longitude_hemisphere": 0, "longitude_degrees": 127, "longitude_minutes": 36, "longitude_seconds": 0
  }
}
```

緯度と経度は符号付きの数値で、北緯と東経が正の値です。受信したコードが有効な位置を表していない場合は、`status` が `undefined`、`value` が `null` になります。DCR の緯度と経度は小数点以下9桁、DCX と EWSS の楕円の中心は小数点以下6桁に丸められます。

DCX と EWSS の楕円のフォーマットは以下のとおりです。

```json
{
  "status": "valid",
  "value": {
    "centre": {"latitude_deg": 5.11284, "longitude_deg": 95.769926},
    "semi_major_axis_km": 165.324,
    "semi_minor_axis_km": 90.407,
    "azimuth_deg": -45.0
  },
  "source": {"centre_latitude": 34629, "centre_longitude": 100404, "semi_major_axis": 22, "semi_minor_axis": 20, "azimuth": 16}
}
```

`value` の軸の長さの単位は km、座標と角度の単位は度です。キーのサフィックスが単位を示しています。角度は仕様書の定義に従い、東を0度として反時計回りを正とします。北を基準とする一般的な方位角とは異なるため、注意してください。

緯度は ±90 度、経度は ±180 度の範囲を超えることがあります。補正楕円の中心は、主楕円の中心に C1 と C2 の補正値（最大で約0.0024度）を加えて計算するため、極や経度180度をわずかに超えることがあります。追加楕円の中心の経度は、EX4 が東経45度を基準としているため、45〜225度の範囲になります。災害の中心は主楕円の中心から最大10度離れるため、緯度は ±100 度、経度は ±190 度の範囲になります。`azimuth_deg` は、すべての楕円で -90 度以上 90 度未満です。

楕円の `source` は、受信したコードの値です。対応するフィールドは楕円によって異なります。`main_ellipse` は A12〜A16、`specific_settings.refined_ellipse` は C1〜C4 と A16、`evacuation.ellipse` は EX3〜EX7 です。

`specific_settings` には、A17 のコードオブジェクト `type` と、その値に対応する以下のいずれか1つが含まれます。

| A17 | キー | 内容 |
|---|---|---|
| 0 | `refined_ellipse` | 補正楕円 |
| 1 | `hazard_centre` | 災害の中心。`source` は主楕円の中心に対する相対位置のコード（C5、C6） |
| 2 | `second_ellipse` | 主楕円をもとにした第二楕円。詳細は下の表を参照してください。 |
| 3 | `hazard_details` | 災害別詳細 |

第二楕円は、主楕円を移動、拡大したあと、主楕円の中心を軸に回転させたものです。第二楕円の中心も一緒に回転します（CAMF Issue 1.2 の 3.7.3、Figure 8〜11）。

| キー | CAMF | 種類 | 単位 | `relative_to` | 内容 |
|---|---|---|---|---|---|
| `shift` | C7 | 数量 | `1` | `main_ellipse.semi_major_axis` | 主楕円の中心から第二楕円の中心までの距離。km に換算するには `value` × `main_ellipse.value.semi_major_axis_km` を計算してください。方向は `bearing` で決まります。 |
| `scale_factor` | C8 | 数量 | `1` | `main_ellipse` | 軸の長さの倍率。第二楕円の長半径は `value` × `semi_major_axis_km`、短半径は `value` × `semi_minor_axis_km` |
| `bearing` | C9 | 数量 | `deg` | `main_ellipse.azimuth` | 主楕円の方位角からの回転角。`main_ellipse.value.azimuth_deg` + `value` が第二楕円の方位角になります。主楕円の中心から第二楕円の中心への方向も、この角度と一致します。 |
| `instruction` | C10 | コード | | | 第二楕円の範囲にいる人への指示文 |

第二楕円の中心の座標と軸の長さは JSON に含まれません。上の表の式で計算してください。

`evacuation` には、追加楕円 `ellipse` と、避難方向 `direction`（EX2 のコードオブジェクト）が含まれます。

## Report Types and Field Mapping

レポートのクラスと `type`、レポートのフィールドと JSON のキーの対応を示します。

以下のフィールドとメソッドは、`data` 以外のキーに対応します。

| レポート | JSON |
|---|---|
| `timestamp` | `reception.at` |
| `satellite_prn` | `reception.satellite` |
| `nmea` | `reception.nmea` |
| `raw` | `message_id` |
| `get_texts()` | `texts` |

### DCR

DCR のすべてのレコードの `data` には、以下のキーが含まれます。

| レポート | `data` のキー |
|---|---|
| `version` | `version` |
| `report_time` | `report_time` |
| `report_classification_no`（通報区分） | `report_classification` |
| `information_type_no`（情報形態） | `information_type` |

災害種別（`disaster_category_no`）は `type` で示されます。

DCR の `version` は、常に `{"status": "valid", "value": 1}` です。

DCR のコードオブジェクトの `code` は、レポートの `_raw` または `_no` のフィールドの値を10進数の文字列にしたものです。`magnitude` などのヒューマンリーダブルなフィールドは、`labels` に対応します。

災害種別ごとに、以下のキーも含まれます。

| クラス | `type` | `data` のキー |
|---|---|---|
| `dcr.EarthquakeEarlyWarning` | `qzss.dcr.earthquake_early_warning` | `occurrence_time`、`depth`、`magnitude`、`epicenter`、`intensity_lower`、`intensity_upper`、`long_period_ground_motion_lower`、`long_period_ground_motion_upper`、`target_regions`、`notifications` |
| `dcr.Hypocenter` | `qzss.dcr.hypocenter` | `occurrence_time`、`depth`、`magnitude`、`epicenter`、`position`、`notifications` |
| `dcr.SeismicIntensity` | `qzss.dcr.seismic_intensity` | `occurrence_time`、`observations`（要素のキーは `region`、`intensity`） |
| `dcr.NankaiTroughEarthquake` | `qzss.dcr.nankai_trough_earthquake` | `information_serial`、`page`（キーは `number`、`total`、`content_hex`） |
| `dcr.Tsunami` | `qzss.dcr.tsunami` | `warning`、`notifications`、`forecasts`（要素のキーは `region`、`height`、`arrival`） |
| `dcr.NorthwestPacificTsunami` | `qzss.dcr.northwest_pacific_tsunami` | `tsunamigenic_potential`、`forecasts`（要素のキーは `region`、`height`、`arrival`） |
| `dcr.Volcano` | `qzss.dcr.volcano` | `volcano`、`warning`、`activity_time`、`activity_time_ambiguity`、`target_regions` |
| `dcr.AshFall` | `qzss.dcr.ash_fall` | `volcano`、`warning_type`、`activity_time`、`forecasts`（要素のキーは `region`、`elapsed_time`、`warning`） |
| `dcr.Weather` | `qzss.dcr.weather` | `warning_state`、`warnings`（要素のキーは `region`、`warning`） |
| `dcr.Flood` | `qzss.dcr.flood` | `warnings`（要素のキーは `region`、`warning`） |
| `dcr.Typhoon` | `qzss.dcr.typhoon` | `reference_time`、`reference_time_type`、`elapsed_time`、`number`、`scale_category`、`intensity_category`、`position`、`central_pressure`、`maximum_wind_speed`、`maximum_gust_wind_speed` |
| `dcr.Marine` | `qzss.dcr.marine` | `warnings`（要素のキーは `region`、`warning`） |

長周期地震動階級の上限と下限がコード 0「該当情報なし」の場合は、`special` のコードオブジェクトになります。

### CAMF

DCX の警報と EWSS のレコードの `data` には、[CAMF](camf.ja.md) の項目に対応する以下のキーが含まれます。A1 から A11 までのキーは、すべての警報に含まれます。

| CAMF の項目 | `data` のキー |
|---|---|
| A1 | `message_type` |
| A2 | `country` |
| A3 | `provider` |
| A4 | `hazard` |
| A5 | `severity` |
| A6、A7 | `onset` |
| A8 | `duration` |
| A9、A10、A11 | `instruction` |
| A12〜A16 | `main_ellipse` |
| A17、C1〜C4 | `specific_settings.refined_ellipse` |
| A17、C5〜C6 | `specific_settings.hazard_centre` |
| A17、C7〜C10 | `specific_settings.second_ellipse` |
| A17、D1〜D36 | `specific_settings.hazard_details`。キーは、レポートのフィールド名から `d1_` などのプレフィックスを除いたものです。例えば `d1_magnitude_on_richter_scale` は `magnitude_on_richter_scale` になります。数値を表す12項目は数量、それ以外はコードとして出力されます。 |

`message_type` は CAMF の A1 です。L1S の Message Type（43、44）ではありません。

`hazard` には、`type`、`category`、`definition` の3つのコードオブジェクトが含まれます。いずれも同じ A4 のコードを、種類、カテゴリー、定義の表でそれぞれ参照したものなので、`code` は同じ値になります。

### DCX

クラスごとの `data` のキーは以下のとおりです。

| クラス | `type` | `data` のキー（A1 から A11 までのキーと `version` を除く） |
|---|---|---|
| `dcx.NullMsg` | `qzss.dcx.null` | なし。A1 から A11 までのキーと `version` もなく、`data` は `{}` になります。 |
| `dcx.OutsideJapan` | `qzss.dcx.outside_japan` | `main_ellipse`、`specific_settings` |
| `dcx.LAlert` | `qzss.dcx.l_alert` | `target_regions`、`specific_settings`、`main_ellipse`（楕円がある場合） |
| `dcx.JAlert` | `qzss.dcx.j_alert` | `target_regions` |
| `dcx.MTInfo` | `qzss.dcx.mt_info` | `target_regions`、`specific_settings`、`main_ellipse`（楕円がある場合）、`evacuation`（追加楕円がある場合） |
| `dcx.Unknown` | `qzss.dcx.unknown` | `main_ellipse`、`specific_settings` |

`specific_settings` は、メッセージで A17 が使用されている場合にのみ存在します。

DCX 独自の項目は、以下のキーに対応します。

| DCX の項目 | `data` のキー |
|---|---|
| Vn | `version` |
| EX1 | `target_regions` |
| EX2〜EX7 | `evacuation` |
| EX8〜EX9 | `target_regions` |
| SDMT、SDM（衛星指定マスク）、EX10（予備）、使用されない拡張領域 | 出力されません。元のビット列は `reception.nmea` で確認できます。 |

`version` のフォーマットは `{"status": …, "value": …}` です。`status` はクラスによって以下のように決まります。

- L-Alert、J-Alert、地方公共団体からの情報: `value` が仕様書で定められた 1 の場合は `valid`、それ以外の場合は `undefined` です。
- 国外の機関からの情報: 常に `valid` です。
- 種類が不明な DCX: 常に `undefined` です。

追加楕円の EX3〜EX7 がすべて 0 の場合、`evacuation` は存在しません。

### EWSS

| クラス | `type` | `data` のキー |
|---|---|---|
| `ewss.EmergencyWarning` | `galileo.ewss.emergency_warning` | A1 から A11 までのキー、`main_ellipse`、`specific_settings` |

`main_ellipse` と `specific_settings` は必ず存在します。EWSS には Vn がないため、`version` はありません。

160ビットのメッセージのうち、CAMF 以外の部分（メッセージコード、LRC、予備）は出力されません。元のビット列は `reception.nmea` で確認できます。

## Corrections, Cancellations and All Clears

DCX（L-Alert、J-Alert、地方公共団体からの情報）と EWSS の更新と解除は、`series.key` が一致する警報に対するものです。DCR の訂正と取消、国外の機関からの情報には、元のレポートを特定できる項目がありません。

レポートの取消と、警報の解除は意味が異なります。

| 意味 | レポート | 該当する値 |
|---|---|---|
| レポートの取消 | DCR | `series.lifecycle` が `cancellation`（情報形態が 2） |
| 危険の解消 | DCX、EWSS | `series.lifecycle` が `all_clear`（A1 が 3） |
| 警報の解除（すべての地域） | 気象 | `data.warning_state` のコード 2（解除） |
| 警報の解除 | 津波 | `data.warning` のコード 2（警報解除） |
| 警報の解除（地域ごと） | 洪水 | `data.warnings[].warning` のコード 1（警報解除） |
| 警報の解除（地域ごと） | 海上 | `data.warnings[].warning` のコード 0（海上警報解除） |

## Nankai Trough Pages

`data.page` には1ページ分の本文が含まれます。`content_hex` は、UTF-8 でエンコードされた本文の16進数表記です。文字の途中でページが分割されることがあるため、すべてのページを番号順に連結し、`00` のバイトを取り除いてからデコードしてください。同じ発表のページは `series.key` が一致します。

`texts.ja` には、JSON に変換した時点で受信済みのページから復元した本文が格納されます。すべてのページを受信済みであれば、完全な本文になります。

## Validation and Versioning

レコードを検証するには、`json_schema()` をバリデーションライブラリに渡してください。`format` の検証も有効にしてください。`to_json_dict()` 自体は検証を行いません。また、下限が上限以下であることや、コードと名称の対応は、スキーマでは検証できません。

スキーマの `$id` は `urn:azarashi:report:2` です。外部のスキーマは参照していません。

`schema_version` は JSON フォーマットのバージョンで、azarashi 本体のバージョンとは独立しています。以下の変更があったときに更新されます。

- 既存のキーの意味、フォーマット、単位の変更
- 既存のキーが取り得る値の追加（`status` や `lifecycle` の種類の追加など）
- キーの削除

以下の変更では更新されません。未知のキーと `type` は無視するように実装してください。

- キーやレポートの種類の追加
- コード表へのコードの追加
- 名称やテキストの表記の修正

[EWSS](ewss.ja.md) のサポートは実験的なものであるため、`type` が `galileo.` で始まるレコードのフォーマットは、`schema_version` を更新せずに変更することがあります。バージョン 0.17.1 以前のスキーマは、EWSS のレコードに対応していません。

互換性を維持する対象は、`report.to_json_dict()`、`report.to_ndjson()`、`azarashi.json_schema()`、`azarashi.json_code_tables()`、`azarashi.JsonValue` です。`azarashi.json` 以下のモジュールは対象外です。
