[azarashi](../README.ja.md) / JSON

[English](json.md) | 日本語

# JSON Output v2

この文書は、レポートを JSON にしたときの形式を説明します。JSON は、レポートの `to_json_dict()` と `to_ndjson()`、azarashi コマンドの `--json` で得られます。JSON の全体は [Record](#record) にあります。

- [JSON Schema](../azarashi/json/schemas/report-v2.schema.json): Draft 2020-12。レポートの19種類すべてを定めます。
- [コード表](json/code-tables-v2.json): すべてのコードの名前
- [整形した完全な出力例](json/report-v2.examples.pretty.json)
- [同じ内容の NDJSON](json/report-v2.examples.ndjson)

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

- `report.to_json_dict()`: レポートを、JSON 用の辞書にします。この文書では、この辞書をレコードと呼びます。
- `report.to_ndjson()`: レコードを、1行の JSON の文字列にします。末尾には改行が付いています。
- `json_schema()`: JSON Schema を辞書で返します。
- `json_code_tables()`: [コード表](#code-tables)を辞書で返します。

辞書の型は `dict[str, JsonValue]` です。`JsonValue` は JSON の値を表す型で、`azarashi` から import できます。返された辞書を変更しても、レポートは変わりません。

## CLI

```shell
$ azarashi nmea --input messages.log --json > reports.ndjson
$ azarashi ublox --input /dev/ttyUSB0 --json --unique
```

出力とエラーの扱いは [CLI](cli.ja.md#json-output) にあります。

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

キーがないことと、値が `null` であることは、意味が違います。

- キーがないとき: その項目は、このレコードには当てはまりません。この文書では「省く」と書きます。たとえば、緊急地震速報では `series.key` を省きます。
- 値が `null` のとき: その項目は当てはまりますが、値がわかりません。たとえば、衛星がわからない入力では、`reception.satellite` が `null` です。

| キー | わかること | 内容 |
|---|---|---|
| `schema_version` | 形式の版 | 整数 `2` |
| `type` | レポートの種類 | `qzss.dcr.tsunami` などの固定識別子 |
| `is_test` | 訓練/試験かどうか | 真偽値 |
| `message_id` | メッセージの識別子 | `==` で等しいレポートなら同じ値。[Duplicates](#duplicates) を参照してください。 |
| `series` | ほかのメッセージとのつながり | [Series](#series) を参照してください。つながりのないレポートでは省きます。 |
| `reception` | 受信した時刻と衛星 | 受信ごとに変わる値 |
| `texts` | 文章 | 言語ごとの文章 |
| `data` | 項目ごとの値 | 種類ごとに定めた内容 |

`is_test` は、DCR では通報区分のコードが 7（訓練/試験）のとき、DCX と EWSS では A1 のコードが 0（Test）のときに `true` です。
DCX の空メッセージ（`qzss.dcx.null`）は警報を持たないので、`is_test` は常に `false` です。

### Reception

| キー | 内容 |
|---|---|
| `at` | UTC の受信時刻。ミリ秒まで書き、末尾は `Z` |
| `satellite` | `{"system": "qzss", "prn": 186}`。不明なら `null`。EWSS では `system` が `galileo` で、`prn` は Galileo の衛星の番号です。 |
| `nmea` | azarashi が生成したセンテンス。DCR と DCX では QZQSM、EWSS では GARLM です。行末の改行は含みません。 |

QZQSM センテンスは `$QZQSM,<衛星 ID>,<メッセージの16進63桁>*<チェックサム>` の形です。
衛星 ID は、L1S の PRN の下位6ビットを十進で書いたもので、PRN183 なら 55 です。
衛星がわからない入力では、衛星 ID を 55 にします。受信した衛星は、`satellite` で確かめてください。

GARLM センテンスは `$GARLM,<メッセージの先頭の16進15桁>,<受信時刻の時分秒>,5,<残りの16進24桁>*<チェックサム>` の形です。
GARLM には衛星の番号がないので、GARLM から作ったレポートの `satellite` は `null` です。

### Texts

`texts` は、言語コードをキーにした文章です。`texts` の中身は、`report.get_texts()` と同じです。

| レポート | `ja` | `en` |
|---|---|---|
| DCR（南海トラフ地震に関連する情報と北西太平洋津波情報を除く） | あり | あり |
| DCR の南海トラフ地震に関連する情報 | あり | なし |
| DCR の北西太平洋津波情報 | なし | あり |
| DCX | なし | あり |
| EWSS | なし | あり |

DCX と EWSS の `en` には、`str(report)` にある日本語の行、「A11 - Instruction (ja)」「EX1 - Target area (ja)」「EX9 - Target area list (ja)」は入りません。
日本語の指示と地名は、`data` のそれぞれのコードの `labels.ja` にあります。

## Duplicates

衛星は、同じメッセージを何度も送信します。`message_id` は、同じ内容のメッセージなら同じ値になる文字列です。受信した衛星が違っても変わりません。レポートの `==` が等しいことと、`message_id` が同じことは、同じ意味です。

```text
qzss.dcr:af89a820000324000050400548c5e2c000000003dff8001c000010
qzss.dcx:0de102111de000000000000000000001134000000000000000
galileo.ewss:4d848e8835808cbf27865c1ccf026000
```

`message_id` は、システムとメッセージの種類、コロン、レポートの `raw` の16進をつないだものです。`raw` は、メッセージから次の範囲を取り出したビット列です。最後のバイトの余りのビットは 0 です。

| メッセージ | `raw` の範囲 | `raw` の長さ |
|---|---|---|
| DCR | Message Type から Vn（Version Number）まで | 27バイト（54桁） |
| DCX | CAMF の A1 から Vn まで | 25バイト（50桁） |
| EWSS | CAMF の A1 から A18 まで | 16バイト（32桁） |

別の発表なのに、`message_id` が同じになることもあります。メッセージの中の時刻に、DCR では年が、DCX と EWSS では日付がないからです。たとえば、ほかの内容が同じなら、次の2つは `message_id` が同じです。

- DCR: 2026年3月10日10時0分の発表と、2027年3月10日10時0分の発表
- DCX と EWSS: ある週の「月曜日13時0分に始まる」警報と、次の週の「月曜日13時0分に始まる」警報

DCR の `data.report_time.value` と、DCX と EWSS の `data.onset.value` には、受信時刻から補った年や日付が入っています。別の発表かどうかは、この値も比較して判断してください。ただし `onset` の値は、同じ警報でも、[受信した週によって変わります](#time)。始まる時刻のない警報（A7 が 0）では、`onset` の値は `null` です。

## Series

`lifecycle` は、そのレポートが発表・訂正・取消・更新・解除のどれに当たるかを表します。

| レポート | 元のコード | `lifecycle` |
|---|---|---|
| DCR | 情報形態 0 発表 | `issue` |
| DCR | 情報形態 1 訂正 | `correction` |
| DCR | 情報形態 2 取消 | `cancellation` |
| DCR | 表にない情報形態 | `null` |
| DCX、EWSS | A1 1 Alert | `issue` |
| DCX、EWSS | A1 2 Update | `update` |
| DCX、EWSS | A1 3 All Clear | `all_clear` |

DCX と EWSS の試験（A1 が 0）と、DCX の空メッセージでは、`lifecycle` を省きます。

`key` は、更新や解除が、どの警報についてのものかを見分けるための文字列です。同じ警報についてのレポートは、`key` が同じです。警報を見分けるために仕様が定めた項目の値を、`.` でつないで作ります。

| レポート | `key` の元 | 例 |
|---|---|---|
| DCX の L-Alert と地方公共団体からの情報 | A2・A3・A4・EX1 | `111.1.36.43213` |
| DCX の J-Alert | A2・A3・A4 | `111.2.95` |
| EWSS | A2・A3・A4・A6・A7 | `108.4.71.0.2101` |
| DCR の南海トラフ地震に関連する情報 | 発表時刻・通報区分・情報形態・情報番号・総ページ数 | `2026-08-21T01:35Z.7.0.5.27` |

項目を定めているのは、DCX では IS-QZSS-DCX-004 の 4.2.3.1、EWSS では CAMF Issue 1.2 の 3.4 です。

表の `111.1.36.43213` は、日本（A2=111）の L-Alert（A3=1）が発表した、熊本県宇城市（EX1=43213）の地震（A4=36）の警報です。

`key` を使うときは、次の点に注意してください。

- DCX と EWSS の `key` には、日付が入りません。別の日の別の警報が同じ `key` を持つことがあるので、受信時刻も合わせて判断してください。
- 試験のレポートも、警報と同じ `key` を持つことがあります。先に `is_test` を確かめてください。
- 南海トラフ地震に関連する情報は、1つの発表が複数のページに分かれています。同じ発表のページは、同じ `key` を持ちます。
- 表にないレポートには、`key` がありません。

`lifecycle` も `key` もないレポートでは、`series` を省きます。

## Status

`data` のコード、数量、時刻、位置、楕円には、`status` があります。値を使う前に、`status` が `valid` かを確かめてください。

| `status` | 意味 |
|---|---|
| `valid` | そのまま使ってよい値 |
| `assumed` | 仮の値。緊急地震速報の仮定震源（仕様書の assumptive hypocenter）の深さとマグニチュード |
| `special` | 仕様が定めた特殊な値。値としては使えません。意味は `labels` にあります。 |
| `undefined` | 表にないコード |

`special` のコードには、次のようなものがあります。

- 値がわからないとき: 「不明 / Unknown」
- 値がないとき: 「なし / None」「該当情報なし / No data」「指示なし / No instruction」
- 仕様が値のない印として割り当てた値: 「Not used」
- 気象庁が、表にない値を送るとき: 「その他の警報」「北海道のその他の市町村」など
- 火山の活動時刻が、月や年までしかわからないとき（Du が 6 か 7）

仕様が割り当てていない値は `undefined` です。

## Codes and Labels

```json
{
  "status": "valid",
  "code": "610",
  "table": "qzss.dcr.tsunami_forecast_region",
  "labels": {"ja": "高知県", "en": "Kochi Prefecture"}
}
```

`code` は受信したコード、`table` はそのコードを定めている表の名前です。`code` は十進の文字列で、[コード表](#code-tables)のキーと同じ形です。

`table` は `<仕様の名前>.<表の名前>` です。国や版で中身が変わる表は、そのあとに `.` で国や版を続けます。

| `table` | 表 |
|---|---|
| `qzss.dcr.<表の名前>` | DCR の表。たとえば `qzss.dcr.tsunami_height` です。 |
| `camf.a1_message_type` など | CAMF の A1〜A10、A17、C7〜C10、D1〜D36 |
| `camf.a3_provider_identifier.country_N` | A2 の国 N が割り当てる提供者 |
| `camf.a11_instruction_library.international.version_V.list_a`、`camf.a11_instruction_library.international.version_V.list_b` | CAMF の国際ライブラリ（A9=0）の版 V の List A と List B |
| `camf.a11_instruction_library.country_N.version_V` | 国 N のライブラリ（A9=1）の版 V |
| `camf.c10_instruction_library_for_second_ellipse.version_V` | C10 の指示の、版 V の表。V が0の表は、`.version_0` を付けない `camf.c10_instruction_library_for_second_ellipse` です。 |
| `qzss.dcx.ex1_target_area_code` | DCX の EX1 の地域コード。EX8=1 のときの EX9 の地域コードも同じ表です。 |
| `qzss.dcx.ex2_evacuate_direction_type` | DCX の EX2 |
| `qzss.dcx.ex9_target_area_code_list` | DCX の EX9 の都道府県。`code` は都道府県の番号（北海道1〜沖縄47）で、DCR の都道府県のコードと同じです。 |

N と V は、伝送されたコード値です。

`labels` は、コードの名前です。`ja` は日本語の名前、`en` は英語の名前で、名前がある言語だけが入ります。`undefined` のコードでは、`labels` は `{}` です。

DCR の英語は、気象庁が公表している表現です。気象庁の英語がないものは、azarashi が訳しています。訳したものの一覧は [English Translation Policy](english-translation-policy.md) にあります。防災事項の文では、azarashi が訳したものの末尾に `(Translated by azarashi)` が付きます。日本語と英語の内容が違うときは、日本語が正しい内容です。

「指示なし」などを表すコードの `status` と `labels` は、次のとおりです。

| 項目 | コード | `status` | `labels` |
|---|---|---|---|
| 日本のライブラリの A11 | 0 | `special` | `{"ja": "指示なし", "en": "No instruction"}` |
| 国際ライブラリの List A と List B、C10 | 0 | `special` | `{"en": "No instruction"}` |
| 国際ライブラリの List B | 29、30 | `undefined` | `{}` |
| A4 と、日本、オーストラリア、フィジー、タイの A3 | 0 | `special` | `{"en": "Not used"}` |

azarashi が対応していない版や国のコードは、0 も `undefined` です。

### Instruction

`data.instruction` は、A9 のライブラリ（`library`）、A10 の版（`library_version`）、A11 の指示（`content`）を持ちます。
国際ライブラリ（A9=0）では、`content.list_a` と `content.list_b` がそれぞれ5ビットのコードオブジェクトです。
各オブジェクトには、CAMF の指示の名前 `identifier`（`IC-A-04`、`IC-B-02` など）があります。
azarashi が対応していない A10 の版では、両方のオブジェクトの `status` は `undefined`、`identifier` は `null` です。
`source.a11` は、分割前の10ビット全体の整数です。

国のライブラリ（A9=1）では、`content` が10ビット全体のコードオブジェクトです。
`identifier` と `source` は省きます。

## Code Tables

コード表は、すべてのコードの名前を集めた1つの JSON です。レコードの `table` と `code` で引けます。[docs/json/code-tables-v2.json](json/code-tables-v2.json) にあり、Python では `json_code_tables()` で取り出せます。

`status` と `labels` は、レコードに入るものと同じです。ただし、緊急地震速報の仮定震源の深さとマグニチュードは、コード表では `valid`、レコードでは `assumed` です。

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
| `source` | コードを定める仕様書の表 |
| `codes` | 表にあるコードごとの `status` と `labels`。`status` は `valid` か `special` です。 |

コードの大小は、値の大小を表しません。たとえば、国内津波の高さのコード15「その他の津波の高さ」は、コード6「10m超」より高いという意味ではありません。値を比較するときは、[数量](#quantities)の `value` や `range` を使ってください。

azarashi が対応していない国や版の表は、コード表に入っていません。そのコードは、レコードでは `status` が `undefined`、`labels` が `{}` です。

## Quantities

深さや高さなど、コードが数を表す値は、コードオブジェクトに数を足した形です。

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
| `value` | コードが表す1つの数 |
| `range` | コードが表す範囲。`{"lower": 数, "upper": 数}`。片側がなければその側が `null` |
| `unit` | UCUM の単位。`Cel` は ℃、`"1"` は単位のない数（マグニチュードや倍率など） |
| `relative_to` | 値が倍率や相対的な角度のとき、何に対する値か。同じレコードの項目を指します。CAMF の D4 と C7〜C9 だけです。 |

1つのオブジェクトに、`value` と `range` が両方あることはありません。
「不明」のような `special` のコードでは、`value` が `null` です。
北西太平洋津波の高さの「巨大」「高い」のように、数で表せない `valid` のコードでは、`value` と `range` のどちらも省きます。
範囲が端を含むかどうかは、`labels` の「未満」「超」などの言い回しで判断してください。

震源のマグニチュードのコード126「不明(8.0より大きい)」は、`status` が `special` で、`range` が `{"lower": 8, "upper": null}` です。

### Tsunami Height

国内津波の表示区分と範囲は次のとおりです。h は津波の高さ（m）です。

| コード | 表示 | 範囲 |
|---|---|---|
| 1 | 0.2m未満 | h < 0.2 |
| 2 | 1m | 0.2 ≤ h ≤ 1 |
| 3 | 3m | 1 < h ≤ 3 |
| 4 | 5m | 3 < h ≤ 5 |
| 5 | 10m | 5 < h ≤ 10 |
| 6 | 10m超 | 10 < h |
| 13 / 14 | 該当情報なし / 不明 | `special`、`value` は `null` |
| 15 | その他の津波の高さ | `special`、`value` は `null` |

この範囲の境界は[気象庁の高さ区分](https://www.jma.go.jp/jma/kishou/know/jishin/joho/tsunamiinfo.html)に対応します。

北西太平洋津波の高さのコード1〜4では、`range` は仕様の表の範囲です。たとえば 0.3〜1 です。
508「10m 超」の `range` は `{"lower": 10, "upper": null}` です。
511「不明」の `status` は `special` です。

CAMF の災害別詳細（D1〜D36）のうち、数値や数値の範囲を表す12項目も同じ形で出力します。

| 項目 | 形 | 単位 |
|---|---|---|
| D1 マグニチュード | `range` | `1` |
| D3 主楕円中心から震央への方位 | `value` | `deg` |
| D4 主楕円中心から震央への距離 | `value` | `1`。主楕円の半長軸の何倍か。km は `value` × `main_ellipse.value.semi_major_axis_km` |
| D5 波の高さ | `range` | `m` |
| D6 気温 | `range` | `Cel`（℃） |
| D8 風速 | `range` | `km/h` |
| D9 降水量 | `range` | `mm/h` |
| D13 視程 | `range` | `m` |
| D14 積雪深 | `range` | `cm` |
| D26 10万人あたりの患者数 | `range` | `1` |
| D27 騒音 | `range` | `dB` |
| D29 停電の見込み時間 | `range` | `min` |

仕様の表には、`1.0-1.9` と `2.0-2.9` のように、隣の範囲とのあいだにすきまのある範囲があります。azarashi は、すきまがなくなるように、範囲の上限を次の範囲の下限に合わせます。たとえば、D1 の「1.0-1.9」の `range` は `{"lower": 1.0, "upper": 2.0}`、D8 の「6km/h < v < 11km/h」の `range` は `{"lower": 6, "upper": 12}` です。整数の人数を表す D26 は、仕様の範囲のままです。

表の中で単位が混ざっている項目は、1つの単位に揃えます。視程はメートル、停電の時間は分です。

D2 の地震係数は日本の震度の段階（5弱・5強など）なので、azarashi は数値にせず、コードで出力します。
上の表にないほかの項目も、数値ではない区分なのでコードで出力します。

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
| `value` | UTC の日時。末尾は `Z`。`status` が `valid` でなければ `null` |
| `precision` | どこまでわかっている時刻か。`minute`、`hour`、`day` |
| `labels` | `special` の時刻が何を意味するか |
| `source` | メッセージにある時刻の部分。`status` によらず省きません。 |

`precision` は、`status` が `valid` のときだけあります。

azarashi は、メッセージにない年や月、週を、次の時刻から補います。

| フィールド | 取り得る `status` | `source` | 補う元の時刻 |
|---|---|---|---|
| `report_time` | `valid` | 月・日・時・分 | `reception.at` |
| `occurrence_time`、`reference_time`、降灰の `activity_time` | `valid`、`undefined` | 日・時・分 | `report_time` |
| 火山の `activity_time` | `valid`、`special`、`undefined` | 日・時・分 | `report_time` |
| 津波と北西太平洋津波の `arrival` | `valid`、`special`、`undefined` | 日・時・分 | `report_time` |
| DCX と EWSS の `onset` | `valid`、`special`、`undefined` | 週・週内分 | `reception.at` |

メッセージの時刻の部分が時刻でない値を表すときは、`status` が `special` で、その意味は `labels` にあります。

| フィールド | `labels` |
|---|---|
| 津波の `arrival` | 「津波到達中と推測」、「該当情報なし」と、その英語 |
| 北西太平洋津波の `arrival` | `Arrived or Unknown` |
| 火山の `activity_time` | Du が 6・7 のときの Du の名前。例 `Approximate time (month)` |
| DCX と EWSS の `onset` | `Not used`（A7 が 0） |

火山の `activity_time` の `precision` は、日時の曖昧さ（Du）で決まります。Du が 0〜3 なら `minute`、4 なら `hour`、5 なら `day` です。
火山のレコードは、`activity_time_ambiguity` も省きません。`activity_time_ambiguity` は Du のコードオブジェクトで、表は `qzss.dcr.ambiguity_of_activity_time` です。
この表の英語のラベルは DCR 仕様書の文言です。日本語の表はないので、`labels` に `ja` はありません。

DCX と EWSS の `onset` は、最初に届いた警報の `value` を使ってください。週をまたいで届いた更新や解除では、`status` が `valid` でも、1週間以上遅い日時になることがあります。メッセージには「その週」か「次の週」か（A6）しか入っておらず、更新や解除でも変わらないからです。

## Regions, Forecasts and Positions

地域ごとに繰り返す項目は、1つの地域を1つのオブジェクトにした配列です。
津波の `forecasts` の要素は、`region`・`arrival`・`height` を省きません。
ほかの警報の配列の要素も、地域とその警報内容を一緒に持ちます。洪水の `warnings` の要素も `{region, warning}` です。

DCX の `target_regions` は地域のコードオブジェクトの配列です。
EX1 が 0 のときは、対象地域の指定がないので、`target_regions` は空の配列です。
EX9 のコードは、EX8 によって都道府県か市町村かが変わります。
都道府県なら `qzss.dcx.ex9_target_area_code_list`、市町村なら EX1 と同じ `qzss.dcx.ex1_target_area_code` の表のコードになります。

DCR の位置は、次の形です。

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

緯度経度は符号付きで、北緯と東経が正です。メッセージの位置のコードが位置を表さないときは、`status` は `undefined`、`value` は `null` です。
azarashi は、DCR の緯度経度を小数点以下9桁に、DCX と EWSS の楕円の中心を小数点以下6桁に丸めます。

DCX と EWSS の楕円は、次の形です。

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

`value` の中の軸の長さは km、座標と角度は度です。単位は、キーの名前の末尾に付いています。
角度は、仕様の規約どおり、東を0度として、東から北へ回る向きを正とします。
航海用の北基準の方位角と混同しないでください。

緯度は ±90 度、経度は ±180 度を超えることがあります。
補正楕円の中心は、主楕円の中心に C1・C2 の小さな補正（最大で約0.0024度）を足すので、極や経度180度をわずかに越えることがあります。
追加楕円の中心の経度は、EX4 が東経45度から数えるので、45〜225度です。
災害の中心は主楕円の中心から最大10度ずれるので、緯度は±100度、経度は±190度までになります。楕円の方位 `azimuth_deg` は、どの楕円も -90 度以上 90 度未満です。

楕円の `source` は、その楕円を組み立てた伝送コードです。
`source` がどのフィールドのコードかは、どの楕円かで決まります。`main_ellipse` は A12〜A16、
`specific_settings.refined_ellipse` は C1〜C4 と A16、`evacuation.ellipse` は EX3〜EX7 です。

`specific_settings` は、A17 のコードオブジェクト `type` と、その種類のグループを1つ持ちます。

| A17 | グループ | 内容 |
|---|---|---|
| 0 | `refined_ellipse` | 補正楕円 |
| 1 | `hazard_centre` | 災害の中心。`source` は主楕円の中心からの相対コード（C5・C6） |
| 2 | `second_ellipse` | 主楕円から作る第二楕円。下の表のとおり |
| 3 | `hazard_details` | 災害別詳細 |

第二楕円は、主楕円を動かし、拡げ、主楕円の中心を軸に回して作ります。中心も一緒に回ります（CAMF Issue 1.2 の 3.7.3、Figure 8 から Figure 11）。

| キー | CAMF | 形 | 単位 | `relative_to` | 意味 |
|---|---|---|---|---|---|
| `shift` | C7 | 数量 | `1` | `main_ellipse.semi_major_axis` | 主楕円の中心から第二楕円の中心までの距離。km は `value` × `main_ellipse.value.semi_major_axis_km`。向きは `bearing` で決まります。 |
| `scale_factor` | C8 | 数量 | `1` | `main_ellipse` | 軸の長さの倍率。第二楕円の半長軸は `value` × `semi_major_axis_km`、半短軸は `value` × `semi_minor_axis_km` |
| `bearing` | C9 | 数量 | `deg` | `main_ellipse.azimuth` | 主楕円の方位からの回転角。`main_ellipse.value.azimuth_deg` + `value`（東から北へ）が、第二楕円の方位と、主楕円の中心から見た第二楕円の中心の向きになります。 |
| `instruction` | C10 | コード | | | 第二楕円の中にいる人への指示 |

JSON には、第二楕円の中心の緯度経度と、軸の長さは入りません。上の表の式で求めてください。

`evacuation` は、追加楕円 `ellipse` と、避難方向 `direction`（EX2 のコードオブジェクト）を持ちます。

## Report Types and Field Mapping

この節は、レポートのクラスと `type` の対応と、レポートのフィールドが JSON のどのキーになるかを示します。

レポートの次のフィールドとメソッドは、レコードの `data` の外のキーになります。

| レポート | JSON |
|---|---|
| `timestamp` | `reception.at` |
| `satellite_prn` | `reception.satellite` |
| `nmea` | `reception.nmea` |
| `raw` | `message_id` |
| `get_texts()` | `texts` |

### DCR

どの DCR のレコードの `data` にも、次のキーがあります。

| レポート | `data` のキー |
|---|---|
| `version` | `version` |
| `report_time` | `report_time` |
| `report_classification_no`（通報区分） | `report_classification` |
| `information_type_no`（情報形態） | `information_type` |

災害種別（`disaster_category_no`）は、`type` で表します。

DCR の `version` は `{"status": …, "value": …}` です。`value` が仕様の定める1なら、`status` は `valid`、それ以外なら `undefined` です。

DCR のコードオブジェクトの `code` は、レポートの `_raw` か `_no` のフィールドの値を、十進の文字列にしたものです。
レポートの表示用のフィールド（たとえば `magnitude`）に当たるのは、`labels` です。

災害種別ごとに、`data` には次のキーもあります。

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

長周期地震動の上下限は、コード0「該当情報なし」のときも、`special` のコードオブジェクトです。

### DCX

`qzss.dcx.null` 以外の DCX のレコードの `data` には、次の警報共通のキーがあります。

| CAMF の項目 | `data` のキー |
|---|---|
| Vn | `version` |
| A1 | `message_type` |
| A2 | `country` |
| A3 | `provider` |
| A4 | `hazard` |
| A5 | `severity` |
| A6・A7 | `onset` |
| A8 | `duration` |
| A9・A10・A11 | `instruction` |

`message_type` は CAMF の A1 です。L1S の Message Type（43・44）ではありません。
`hazard` は、`type`・`category`・`definition` の3つのコードオブジェクトを持ちます。
この3つは、1つの A4 のコードを、種類・区分・説明の3つの表で引いたものです。`code` はどれも同じです。

DCX の `version` も同じ形です。L-Alert、J-Alert、地方公共団体からの情報では、`value` が仕様の定める1なら、`status` は `valid`、それ以外なら `undefined` です。
国外の機関からの情報では、`status` は値によらず `valid` です。
種類のわからない DCX では、`status` は値によらず `undefined` です。

クラスごとに、`data` には次のキーもあります。

| クラス | `type` | 警報共通のキーのほかのキー |
|---|---|---|
| `dcx.NullMsg` | `qzss.dcx.null` | なし。`data` は `{}` で、警報共通のキーもありません。 |
| `dcx.OutsideJapan` | `qzss.dcx.outside_japan` | `main_ellipse`、`specific_settings` |
| `dcx.LAlert` | `qzss.dcx.l_alert` | `main_ellipse` か `target_regions` のどちらか一方、`specific_settings` |
| `dcx.JAlert` | `qzss.dcx.j_alert` | `target_regions` |
| `dcx.MTInfo` | `qzss.dcx.mt_info` | `main_ellipse`、`target_regions`、`specific_settings`、`evacuation` |
| `dcx.Unknown` | `qzss.dcx.unknown` | `main_ellipse`、`specific_settings` |

EWSS の `ewss.EmergencyWarning` は `galileo.ewss.emergency_warning` で、`main_ellipse` と `specific_settings` をいつも持ちます。
EWSS には Vn がないので、`version` はありません。ほかの警報共通のキーは、DCX と同じです。

DCX では、`specific_settings` があるかどうかと、その中身は、A17 に応じて決まります。EWSS では、中身だけが A17 に応じて決まります。
`evacuation` は、追加楕円の EX3〜EX7 がすべて0のときは省きます。

CAMF と DCX の項目は、次のキーに入ります。

| CAMF と DCX の項目 | `data` のキー |
|---|---|
| A12〜A16 | `main_ellipse` |
| A17、C1〜C4 | `specific_settings.refined_ellipse` |
| A17、C5〜C6 | `specific_settings.hazard_centre` |
| A17、C7〜C10 | `specific_settings.second_ellipse` |
| A17、D1〜D36 | `specific_settings.hazard_details`。キーは、レポートのフィールド名から `d1_` などを除いた名前です。たとえば `d1_magnitude_on_richter_scale` は `magnitude_on_richter_scale` です。数値を表す12項目は数量、ほかはコードです。 |
| EX1 | `target_regions` |
| EX2〜EX7 | `evacuation` |
| EX8〜EX9 | `target_regions` |
| SDMT・SDM（衛星指定マスク）、EX10（予備）、種類ごとに使われない拡張領域 | 出力しません。元のビット列は `reception.nmea` にあります。 |
| EWSS の160ビットのうち、CAMF でないビット（メッセージコード、LRC、予備） | 出力しません。元のビット列は `reception.nmea` にあります。 |

## Corrections, Cancellations and All Clears

DCX の L-Alert、J-Alert、地方公共団体からの情報と、EWSS の更新と解除は、`series.key` が同じレポートの警報を指します。
DCR の訂正と取消、国外の機関からの情報には、元のレポートと対応づける項目がありません。

レポートを取り消すことと、警報そのものが終わることは別のものです。

| 意味 | レポート | どこで読むか |
|---|---|---|
| レポートの取消 | DCR | `series.lifecycle` が `cancellation`（情報形態 2） |
| 危険の終わり | DCX、EWSS | `series.lifecycle` が `all_clear`（A1 3） |
| 警報の解除（警報すべて） | 気象 | `data.warning_state` のコード 2 解除 |
| 警報の解除 | 津波 | `data.warning` のコード 2 警報解除 |
| 警報の解除（地域ごと） | 洪水 | `data.warnings[].warning` のコード 1 警報解除 |
| 警報の解除（地域ごと） | 海上 | `data.warnings[].warning` のコード 0 海上警報解除 |

## Nankai Trough Pages

1つのレコードの `data.page` は、1ページ分です。本文は、UTF-8 のバイト列の16進で `content_hex` に入っています。文字の途中でページが切れることがあるので、ページを番号の順につなぎ、`00` のバイトを除いてから、文字列に変換してください。同じ発表のページは、`series.key` が同じです。

`texts.ja` には、変換した時点までに届いたページから組み立てた本文が入ります。すべてのページが揃っていれば、完成した本文です。

## Validation and Versioning

レコードをスキーマで検証するときは、`json_schema()` を検証ライブラリに渡してください。format の検証も有効にしてください。`to_json_dict()` は検証しません。スキーマで検証できるのは、形だけです。下限が上限以下であることや、コードと名前の対応は検証しません。

スキーマの `$id` は `urn:azarashi:report:2` です。外部のスキーマは参照しません。

`schema_version` は、JSON の形式の版です。azarashi の版とは別の番号です。次のときに上げます。

- すでにあるキーの意味、形、単位を変えるとき
- すでにあるキーに、`status` や `lifecycle` の新しい種類のような、新しい値を足すとき
- キーを消すとき

次の変更では上げません。プログラムでは、知らないキーと知らない `type` を無視してください。

- キーやレポートの種類を足すとき
- コード表に新しいコードを足すとき
- 表示の文言を直すとき

[EWSS](ewss.ja.md) への対応は実験的なものなので、`type` が `galileo.` で始まるレコードは、`schema_version` を上げずに変えることがあります。0.17.1 までのスキーマは、EWSS のレコードを受け付けません。

互換性を保つのは、`report.to_json_dict()`、`report.to_ndjson()`、`azarashi.json_schema()`、`azarashi.json_code_tables()`、`azarashi.JsonValue` です。`azarashi.json` の中の名前は、互換性の対象ではありません。
