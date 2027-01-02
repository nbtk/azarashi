[azarashi](../README.ja.md) / JSON

[English](json.md) | 日本語

# JSON Output v3

レポートを JSON に変換したときのフォーマットのリファレンスです。JSON は、レポートの `to_json_dict()` と `to_ndjson()`、または azarashi コマンドの `--json` オプションで出力できます。全体の構造は [Record](#record) を参照してください。

- [JSON Schema](../azarashi/json/schemas/report-v3.schema.json): 19種類すべてのレポートを定義しています。Draft 2020-12 に準拠しています。
- [コード表](json/code-tables-v3.json): すべてのコードの名称
- [出力例（整形済み）](json/report-v3.examples.pretty.json)
- [出力例（NDJSON）](json/report-v3.examples.ndjson)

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

以下は、地震の警報を解除する L-Alert のレコードです。

```json
{
  "schema_version": 3,
  "type": "qzss.dcx.l_alert",
  "message_id": "qzss.dcx:cde14816c7200000000000000000002a334000000000000010",
  "is_test": false,
  "action": "all_clear",
  "series": "111.1.36.43213",
  "title": {"en": "Earthquake"},
  "issuer": {
    "code": "1",
    "en": "Foundation for MultiMedia Communications",
    "country": {"code": "111", "en": "Japan"}
  },
  "severity": {"code": "0", "state": "unknown", "en": "Unknown"},
  "event": {
    "type": "earthquake",
    "code": "36",
    "category": "GEO",
    "time": {"at": "2026-03-06T01:10:00Z"},
    "duration": {"code": "0", "state": "unknown", "en": "Unknown"}
  },
  "areas": [
    {"type": "municipality", "code": "43213", "ja": "熊本県宇城市", "en": "Uki City, Kumamoto Prefecture"}
  ],
  "ellipses": [],
  "instructions": [],
  "reception": {
    "at": "2026-03-07T06:00:00.000Z",
    "satellite_prn": 185,
    "nmea": "$QZQSM,57,C6B084CDE14816C7200000000000000000002A33400000000000001112B9590*70"
  }
}
```

レコードのキーは以下のとおりです。「CAMF」は、共通のフォーマットを使用する DCX の警報と EWSS を指します。A1 や A2 は、[CAMF](camf.ja.md) のフィールドの名前です。

| キー | 内容 | レポート |
|---|---|---|
| `schema_version` | フォーマットのバージョン。整数 `3` | すべて |
| `type` | [レポートの種類](#report-types) | すべて |
| `message_id` | メッセージの識別子。[Duplicates](#duplicates) を参照してください。 | すべて |
| `is_test` | 訓練/試験のメッセージかどうか | すべて |
| `action` | 発表、解除など、[メッセージの働き](#action) | DCR、CAMF |
| `series` | メッセージの対象となる[警報の識別子](#series) | CAMF |
| `title` | 災害の名称。CAMF では英語のみ | DCR、CAMF |
| `issuer` | 警報の発表機関。`country` は国名 | DCR、CAMF |
| `issued_at` | 警報の発表時刻 | DCR |
| `format_version` | azarashi が対応していないフォーマットのバージョン。このキーがあるメッセージは、正しく解釈できていないことがあります。 | L-Alert、J-Alert、地方公共団体からの情報 |
| `priority` | 通報区分（優先度）。訓練/試験のメッセージには存在しません。 | DCR |
| `severity` | 災害の深刻度。`level` は `moderate`、`severe`、`extreme` のいずれか | CAMF |
| `warning` | メッセージ全体に適用される警報 | DCR の一部 |
| `event` | [災害の種類、時刻、場所](#event) | DCR、CAMF |
| `areas` | [対象地域](#areas)と、地域ごとの警報 | DCR と CAMF の一部 |
| `ellipses` | 警報の対象範囲を表す[楕円](#ellipses) | CAMF |
| `evacuate_to` | 避難先を表す[楕円](#ellipses) | CAMF |
| `evacuate_from` | 離れるべき範囲を表す[楕円](#ellipses) | CAMF の一部 |
| `instructions` | 取るべき行動の指示文 | DCR の一部、CAMF |
| `page`、`text` | 南海トラフ地震に関連する情報の本文。[Nankai Trough Pages](#nankai-trough-pages) を参照してください。 | DCR の一部 |
| `reception` | [受信時刻と衛星](#reception) | すべて |

メッセージに値が含まれない項目は、キーが存在しません。値が `null` になることはありません。`areas`、`ellipses`、`instructions` は、レポートの種類がその項目に対応していて、メッセージに値が含まれない場合、空の配列になります。

### Action

| `action` | 意味 | DCR | CAMF |
|---|---|---|---|
| `issue` | 警報や情報の発表 | 情報形態が 0 | A1 が 1（Alert） |
| `update` | 警報の更新 | | A1 が 2（Update） |
| `correction` | 以前のレポートの訂正 | 情報形態が 1 | |
| `cancellation` | 以前のレポートの取消 | 情報形態が 2 | |
| `all_clear` | 警報の解除、または警報がないことの通知 | 情報形態が 0 で、すべての `warning` の `state` が `lifted` または `none` | A1 が 3（All Clear）、または避難の呼びかけを解除する J-Alert |
| `test` | テスト | | A1 が 0（Test）、または指示文か災害の種類がテストであることを示す |
| `unrecognized` | azarashi が対応していない値 | 情報形態、または気象の警報状態が未定義の値 | |

DCR では、1つのレポートに警報の解除と発表の両方が含まれることがあります。この場合、`action` は `issue` になり、解除された地域の `warning` の [`state`](#state) が `lifted` になります。

避難の呼びかけを解除する J-Alert の指示文（A11）は、129、130、131、135 のいずれかです。

DCR の訓練/試験のメッセージの `action` は、実際の警報と同じ値になります。先に `is_test` を確認してください。

### Series

`series` は、同じ警報に関するメッセージで同じ値になります。更新や解除のメッセージがどの警報に対するものかを調べるときに使用してください。値は、仕様書で警報の識別に使うと定められた項目を `.` で連結したものです。

| レポート | 項目 | 例 |
|---|---|---|
| L-Alert、地方公共団体からの情報 | A2、A3、A4、EX1 | `111.1.36.43213` |
| J-Alert | A2、A3、A4 | `111.2.95` |
| EWSS | A2、A3、A4、A6、A7 | `108.4.71.0.2101` |

例えば `111.1.36.43213` は、日本（A2=111）の L-Alert（A3=1）から配信された、熊本県宇城市（EX1=43213）の地震（A4=36）の警報を表します。

- これらの項目には日付が含まれないため、別の日に発表された警報の `series` が一致することがあります。
- テストの `series` が、実際の警報の `series` と一致することがあります。
- J-Alert の `series` には、地域が含まれません。1つの警報が、対象地域ごとに複数のメッセージに分かれることがあります。J-Alert が終わる地域は、終わりを伝えるメッセージに含まれる地域だけとして扱ってください。
- DCR と、国外の機関からの DCX には、以前のメッセージを特定できる項目がないため、`series` がありません。

### Reception

| キー | 内容 |
|---|---|
| `at` | 受信時刻（UTC、ミリ秒単位） |
| `satellite_prn` | 衛星の PRN。EWSS では Galileo の衛星番号です。入力に衛星の情報が含まれない場合は存在しません。 |
| `nmea` | azarashi が生成したセンテンス。DCR と DCX では QZQSM、EWSS では GARLM です。末尾の改行は含みません。 |

レコードに含まれない項目も、`nmea` には含まれています。レコードの `at` を使用して `azarashi.decode(nmea, 'nmea', timestamp=datetime.fromisoformat(at))` を呼び出すと、元のレポートを復元できます。`timestamp` を省略すると、年や日付は現在の時刻から補完されます。

QZQSM センテンスのフォーマットは `$QZQSM,<衛星 ID>,<63桁の16進数のメッセージ>*<チェックサム>` です。衛星 ID は L1S の PRN の下位6ビットを10進数で表したもので、例えば PRN183 では 55 になります。入力に衛星の情報が含まれない場合、衛星 ID は 00 になります。

GARLM センテンスのフォーマットは `$GARLM,<メッセージの先頭15桁>,<受信時刻の時分秒>,5,<メッセージの残り24桁>*<チェックサム>` です。メッセージは16進数で表します。GARLM センテンスには衛星の情報が含まれないため、GARLM から作成したレポートには `satellite_prn` がありません。

### Warnings in Force

発表中の警報の一覧を管理するときは、`is_test` が `true` のレコードを除いたうえで、以下の点に注意してください。

DCR:

- 1つの発表が、地域や警報ごとに複数のメッセージに分かれることがあります。`action` が `all_clear` のレポートで解除されるのは、そのレポートに含まれる警報だけです。ほかの警報や注意報が残っていることがあります。津波注意報の指示文などが含まれるため、`instructions` も表示してください。
- 警報は、`type`、地域、`warning` のコードの組み合わせごとに管理してください。火山の場合は、火山のコード `event.place.code` も組み合わせに加えてください。緊急地震速報には `warning` がありません。`state` が `lifted` または `none` の `warning` は、発表中の警報ではありません。
- 発表中の警報は、同じ地域について、以下のときに終わります。レポートの新しさは、受信した順序ではなく `issued_at` で判断してください。

  | 警報 | 終わるとき |
  |---|---|
  | 津波、洪水、海上 | `type` が同じ、より新しいレポートを受信したとき |
  | 北西太平洋津波 | 一定の時間が過ぎたとき（最長10時間）。より新しいレポートは、別の地震に関するものの場合があります。 |
  | 火山 | 同じ火山の、コードが `52` と `62` 以外の、より新しいレポートを受信したとき |
  | 火山の噴火（コード `52`、`62`） | 一定の時間が過ぎたとき（最長24時間） |
  | 気象（コード `1` から `6`） | 同じコード、またはコード `7` の `state` が `lifted` になったとき |
  | 土砂災害警戒情報（コード `23`） | 同じコードの `state` が `lifted` になったとき |
  | 記録的短時間大雨情報（コード `21`）、竜巻注意情報（コード `22`） | 一定の時間が過ぎたとき（最長3時間） |
  | 緊急地震速報 | 一定の時間が過ぎたとき（最長5分） |
  | 降灰予報 | 一定の時間が過ぎたとき（速報は最長1時間、詳細は最長6時間） |
  | 南海トラフ地震 | コードが `4`、`5`、`6` の、より新しいレポートを受信したとき。受信しないこともあるため、期限も決めてください。 |

  「一定の時間が過ぎたとき」の警報には、終わったことを確実に示すメッセージがありません。括弧内は、衛星が送信を続ける時間です。これを目安に、終わったものとして扱う時間を決めてください。
- 1つの発表で、同じ地域に複数の警報が出ることがあります。`issued_at` が同じ警報は、すべて残してください。ただし、`action` が `correction` のレポートは、`issued_at` が同じ、訂正ではないレポートより新しいものとして扱ってください。
- 海上警報は、発表時より広い海域を単位として解除されることがあります。コードの末尾が `00` の海域がこれに当たります。例えば `3100` には、`3110` から `3140` までの海域が含まれます。
- `action` が `cancellation` のレポートは、以前のレポートを取り消します。含まれている警報を一覧から削除してください。ただし、`issued_at` がそのレポートより新しい警報は残してください。`state` が `lifted` または `none` の場合は、何も削除しないでください。
- 解除のメッセージが送信される時間は、気象、洪水、海上が3時間、津波が10時間、火山が24時間です。それより長く受信が途切れると、終わった警報が一覧に残ることがあります。

CAMF:

- `event.time` から `event.duration.max` 時間が過ぎた時点で、解除のメッセージを受信していなくても、警報は終わりです。`event.time` に `at` がない場合は、受信時刻から数えてください。
- `event.duration` の `state` が `unknown` の場合は、解除のメッセージを待ってください。解除のメッセージを受信しなくても、L-Alert と地方公共団体からの警報は、最後に受信してから1週間が過ぎた時点で終わりです。J-Alert と国外の機関からの DCX については、仕様書に期限の定めがありません。期限を決めてください。
- 国外の機関からの DCX では、解除のメッセージがどの警報に対するものかを特定できません。
- 警報が終わった直後に受信した、同じ `message_id` のレコードは、同じメッセージの繰り返しです。新しい警報として扱わないでください。その後は、保存した `series` を破棄してください。後の別の警報が、同じ `series` になることがあります。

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

DCR の `issued_at` と、DCX、EWSS の `event.time` には、受信時刻をもとに補完した年や日付が含まれているため、上のような2つの発表では値が異なります。ただし `event.time` は、同じ警報でも[受信した週によって変わることがあります](#time)。

## Named Values

メッセージにコードで含まれる値は、コードと名称を持つオブジェクトになります。

```json
{"code": "3", "ja": "津波警報", "en": "Tsunami Warning"}
```

| キー | 内容 |
|---|---|
| `code` | コード（文字列） |
| `state` | 通常の値ではない場合に、その種類を表します。 |
| `ja`、`en` | 日本語と英語の名称。名称がない言語のキーは存在しません。 |
| `grade` | 震度（`0`〜`7`）、または長周期地震動階級（`1`〜`4`）。`5-` は5弱、`5+` は5強を表します。`<4` のように `<` が付く場合は「未満」を表します。 |
| `min`、`max`、`value`、`unit` | コードが表す[数値](#numbers) |

プログラムで値を判定するときは、名称ではなく `code`、`state`、`grade` を使用してください。名称は、azarashi の今後のバージョンで修正されることがあります。

`code` は、以下を除いて仕様書のコードと同じです。

- 市町村のコードは、DCR と DCX で共通の5桁の JIS X 0402 のコードです。例えば `43213` は熊本県宇城市です。DCR には7桁のコードもあり、`0199999` は「北海道のその他の市町村」です。
- 都道府県のコードは、DCR と DCX で共通の2桁のコードです。例えば `01` は北海道です。
- 府県予報区のコードは6桁、洪水予報区域のコードは12桁です。
- 国際ライブラリの指示文のコードは、`IC-A-05` などの CAMF の識別子です。

同じコードでも、コード表が異なれば意味が異なります。例えば、`instructions` の `131` は、DCR と J-Alert で異なる指示文を表します。

DCR の英語の名称には気象庁の公式訳を使用し、公式訳がないものは azarashi が独自に翻訳しています。独自訳の一覧は [English Translation Policy](english-translation-policy.md) にあります。`instructions` の独自訳には、末尾に `(Translated by azarashi)` が付きます。原文は日本語です。

### State

| `state` | 意味 |
|---|---|
| `unrecognized` | 仕様書に定義がない値、または azarashi が対応していない値。名称はありません。 |
| `unknown` | 発表機関が不明とした値 |
| `none` | 該当するものがないことを表す値。「津波なし」や、警報が発表されていない火山（レベル1）など |
| `no_data` | 該当情報なし |
| `other` | コード表にない値の代わりに使用される値。「その他の警報」など |
| `lifted` | 警報の解除 |
| `or_greater` | 上限が下限と同じか、それより大きいことを表す値（〜程度以上） |
| `assumed` | 緊急地震速報の仮定震源要素。`depth` と `magnitude` には値がありません。 |
| `arrived` | 津波到達中と推測 |
| `arrived_or_unknown` | 津波が到達済み、または到達時刻が不明 |

### Code Tables

コード表は、すべてのコードの名称をまとめた1つの JSON ファイルです。ファイルは [docs/json/code-tables-v3.json](json/code-tables-v3.json) にあり、Python では `json_code_tables()` で取得できます。

```json
{
  "schema_version": 3,
  "tables": {
    "qzss.dcr.tsunami_warning_code": {
      "source": "...",
      "codes": {
        "1": {"state": "none", "ja": "津波なし", "en": "No Tsunami"},
        "2": {"state": "lifted", "ja": "警報解除", "en": "Warning Lifted"},
        "3": {"ja": "津波警報", "en": "Tsunami Warning"},
        "4": {"ja": "大津波警報", "en": "Major Tsunami Warning"},
        "5": {"ja": "大津波警報：発表", "en": "Major Tsunami Warning: Issued"},
        "15": {"state": "other", "ja": "その他の警報", "en": "Other Warning"}
      }
    }
  }
}
```

`source` は仕様書の表番号です。`codes` には、レコードで `code` と一緒に出力される値が格納されています。`state` のうち、`assumed` と気象の `lifted` は、メッセージの別の項目で決まるため、コード表には含まれません。

JSON Schema の `description` には、その値のコード表の名前が書かれています。国やライブラリによって内容が異なる CAMF の項目のコード表は以下のとおりです。

| コード表 | 内容 |
|---|---|
| `camf.a3_provider_identifier.country_N` | 国 N（A2）の発表機関 |
| `camf.a11_instruction_library.international.list_a`、`camf.a11_instruction_library.international.list_b` | 国際ライブラリの List A と List B の指示文 |
| `camf.a11_instruction_library.country_111` | 日本のライブラリの指示文 |

`camf.a4_hazard_type` には、災害の `type`、`category`、`definition`（定義）も含まれます。

コードの大小関係は、値の大小関係と一致しません。例えば、津波の高さのコード 15「その他の津波の高さ」は、コード 6「10m超」より高いことを意味しません。数値は [`min` と `max`](#numbers) で比較してください。

## Numbers

```json
{"value": 40, "unit": "km"}
```

レコードの数値が整数のときは、45.0 ではなく 45 のように小数部を付けません。単一の数値は `value` と `unit` で表します。範囲を表すコードには `min` と `max` があり、下限または上限がない場合は一方だけになります。

```json
{"code": "3", "min": 1, "max": 3, "unit": "m", "ja": "3m", "en": "3 m"}
```

`unit` は UCUM の単位で、`km`、`m`、`cm`、`km/h`、`m/s`、`mm/h`、`hPa`、`h`、`min`、`dB`、`Cel`（℃）のいずれかです。マグニチュードなど、単位のない数値には `unit` がありません。範囲の境界値を含むかどうかは、名称で確認してください。津波の高さの `Huge` など、数値で表せないコードには名称だけがあります。

### Tsunami Height

`qzss.dcr.tsunami` の津波の高さのコードと範囲は以下のとおりです。h は津波の高さ（m）です。

| コード | 名称 | 範囲 |
|---|---|---|
| 1 | 0.2m未満 | h < 0.2 |
| 2 | 1m | 0.2 ≤ h ≤ 1 |
| 3 | 3m | 1 < h ≤ 3 |
| 4 | 5m | 3 < h ≤ 5 |
| 5 | 10m | 5 < h ≤ 10 |
| 6 | 10m超 | 10 < h |

範囲の境界は[気象庁の高さ区分](https://www.jma.go.jp/jma/kishou/know/jishin/joho/tsunamiinfo.html)に対応しています。

### Hazard Details

CAMF の災害別詳細（D1〜D36）は、以下のキーで `event` に格納されます。

| 項目 | キー | 単位 |
|---|---|---|
| D1 | `magnitude` | |
| D5 | `wave_height` | `m` |
| D6 | `temperature` | `Cel` |
| D8 | `wind_speed` | `km/h` |
| D9 | `rainfall` | `mm/h` |
| D13 | `visibility` | `m` |
| D14 | `snow_depth` | `cm` |
| D26 | `cases_per_100000` | |
| D27 | `noise` | `dB` |
| D29 | `outage_duration` | `min` |

これらの値は範囲です。仕様書の表には、`1.0-1.9` と `2.0-2.9` のように範囲が連続していないものがあります。azarashi は次の範囲の下限を上限とするため、`1.0-1.9` の `min` は 1、`max` は 2 になります。人数を表す D26 では、仕様書の数値をそのまま使用します。

ほかの項目には名称だけがあります。D2 は日本の震度階級で、`grade` もあります。

| 項目 | キー |
|---|---|
| D2、D7、D10、D11、D12 | `intensity`、`hurricane_category`、`damage_category`、`tornado_probability`、`hail_scale` |
| D15、D16、D17、D18、D19 | `flood_severity`、`lightning_intensity`、`fog_level`、`drought_level`、`avalanche_level` |
| D20、D21、D22、D23、D24 | `ash_fall`、`geomagnetic_scale`、`terrorism_threat_level`、`fire_risk_level`、`water_quality` |
| D25、D28、D30、D31、D32 | `uv_index`、`air_quality`、`nuclear_event_scale`、`chemical_type`、`biohazard_level` |
| D33、D34、D35、D36 | `biohazard_type`、`explosive_type`、`infection`、`typhoon_category` |

D3 と D4 は [`place`](#event) に格納されます。

## Time

```json
{"at": "2026-08-21T00:01:00Z"}
```

`at` は日時（UTC）です。`issued_at` の値は、同じフォーマットの文字列です。メッセージの値が時刻として正しくない場合は、`at` の代わりに `state` が `unrecognized` になります。

メッセージには年が含まれず、月や週が含まれないものもあります。azarashi は、以下の時刻をもとにこれらを補完します。

| 値 | メッセージに含まれる項目 | 補完に使用する時刻 |
|---|---|---|
| DCR の `issued_at` | 月、日、時、分 | `reception.at` |
| DCR の `event.time` と `arrival` | 日、時、分 | `issued_at` |
| CAMF の `event.time` | 今週か翌週か、曜日、時、分 | `reception.at` |

`arrival` は津波の到達予想時刻です。時刻の代わりに、`state`（`arrived`、`no_data`、`arrived_or_unknown`）とその名称が格納されることがあります。

火山の活動時刻は、おおよその時刻であることがあります。この場合、`approximate` が `true` になります。時または日までしか判明していない場合は、`precision` が `hour` または `day` になります。月または年までしか判明していない場合は `at` がなく、`state` が `unknown`、`precision` が `month` または `year` になります。

```json
{"at": "2026-08-21T02:00:00Z", "approximate": true, "precision": "hour"}
```

DCX と EWSS の `event.time` は、受信した週を基準に計算した値です。A6 には「今週」か「翌週」かの情報しかなく、同じ警報は同じ A6 と A7 のまま繰り返し送信されます。EWSS では、更新や解除のメッセージの A6 と A7 も同じ値です。そのため、週をまたいで受信すると、`at` が、最初に受信したレコードの `at` より1週間以上あとの日時になることがあります。[警報が終わる](#warnings-in-force)までは、`series` が同じレコードの `at` が、最初に受信したレコードの `at` からちょうど1週間または数週間あとになっている場合、最初の `at` を使ってください。`series` がない場合は、`message_id` が同じレコードと比較してください。週が変わってから初めて受信した警報の `at` も、同じように遅い日時になります。`event.time` を待たずに警報を表示してください。DCX では、解除のメッセージの A7 が元の警報と異なることがあります。

## Event

`event` は災害の内容を表します。`type` は、`earthquake`、`tsunami`、`flood`、`heat_wave` など、DCR、DCX、EWSS で共通の識別子です。CAMF で使用する識別子は、`camf.a4_hazard_type` の表にあります。DCR では、ほかに `weather` と `marine` も使用します。

| キー | 内容 | レポート |
|---|---|---|
| `type` | 災害の種類。災害の指定がない CAMF には存在しません。 | DCR、CAMF |
| `code`、`category` | 災害のコードとカテゴリー（A4） | CAMF |
| `state` | A4 が未使用の場合は `none`、azarashi が対応していない値の場合は `unrecognized` | CAMF |
| `time` | 発生時刻。発生時刻の指定がない CAMF には存在しません。 | DCR の一部、CAMF |
| `duration` | 継続時間 | CAMF |
| `place` | 発生場所 | DCR の一部、CAMF |

`event` には、[災害別詳細](#hazard-details)と、[DCR の種類ごとのキー](#dcr)も含まれます。

`place` は以下のいずれかです。

| `place.type` | 内容 | レポート |
|---|---|---|
| `epicenter` | 震央地名の `code` と名称。震源のレポートには `position` もあります。 | DCR |
| `volcano` | 火山の `code` と名称 | DCR |
| `typhoon_center` | 台風の中心の `position` | DCR |
| `hazard_center` | 災害の中心の `position`（C5、C6） | CAMF |
| `epicenter_offset` | 震央の位置。1番目の楕円の中心からの `offset` で表します。`azimuth_deg`（D3）は方位角、`distance_km`（D4）は距離です。方位角 0 の方向は、仕様書に記載がありません。 | CAMF |

`position` の `latitude` と `longitude` の単位は度で、北緯と東経が正の値です。DCR のメッセージの値が位置として正しくない場合は、代わりに `state` が `unrecognized` になります。

## Areas

`areas` の要素には、地域の `type`、`code`、名称と、その地域に対する警報または時刻が1つ含まれます。1つの地域に2つの警報がある場合は、同じ地域の要素が2つになります。

```json
{
  "type": "tsunami_forecast_region",
  "code": "610",
  "ja": "高知県",
  "en": "Kochi Prefecture",
  "wave_height": {"code": "3", "min": 1, "max": 3, "unit": "m", "ja": "3m", "en": "3 m"},
  "arrival": {"at": "2026-08-21T01:05:00Z"}
}
```

| `type` | 地域 | コード表 |
|---|---|---|
| `municipality` | 市町村 | DCR は `qzss.dcr.local_government`、DCX は `qzss.dcx.ex1_target_area_code` |
| `prefecture` | 都道府県 | DCR は `qzss.dcr.prefecture`、DCX は `qzss.dcx.ex1_target_area_code` |
| `eew_forecast_region` | 緊急地震速報の予報区 | `qzss.dcr.eew_forecast_region` |
| `tsunami_forecast_region` | 津波予報区 | `qzss.dcr.tsunami_forecast_region` |
| `coastal_region` | 北西太平洋の沿岸地域 | `qzss.dcr.coastal_region` |
| `weather_forecast_region` | 府県予報区 | `qzss.dcr.weather_forecast_region` |
| `flood_forecast_region` | 洪水予報区域（河川） | `qzss.dcr.flood_forecast_region` |
| `marine_forecast_region` | 海上予報区 | `qzss.dcr.marine_forecast_region` |

`weather_forecast_region` には、範囲が重なる地域があります。例えば `130000`（東京都）は `130010`（東京地方）を含みます。対象の場所を含むすべての地域を確認してください。

`code` は、`type` と組み合わせて比較してください。例えば `37` は、`prefecture` では香川県、`eew_forecast_region` では島根を表します。

DCX では、札幌市中央区（`01101`）のような政令指定都市の区も対象になります。DCR では、札幌市（`01100`）のように市が対象になります。

L-Alert、J-Alert、地方公共団体からの情報の `areas` は、市町村または都道府県です。**`ellipses` にも楕円がある場合、警報の対象は楕円の範囲にいる人です。`areas` の地域全体ではありません。** `areas` が空の配列で、楕円もない場合は、メッセージに対象地域の指定がありません。

国外の機関からの DCX と EWSS には `areas` がありません。警報の対象は、楕円の範囲にいる人のうち、`issuer.country` の国にいる人です。`EU Organisations` のように `issuer.country` が場所を表さない場合は、楕円の範囲だけで判断してください。

## Ellipses

`ellipses` は警報の対象範囲、`evacuate_to` は避難先、`evacuate_from` は離れるべき範囲です。

```json
{
  "latitude": 44.406043,
  "longitude": 8.945686,
  "semi_major_axis_km": 1.439,
  "semi_minor_axis_km": 1.322,
  "bearing_deg": 95.625
}
```

`latitude` と `longitude` は中心の座標で、単位は度です。`bearing_deg` は長軸の方位角で、北を 0 度として時計回りに、0 度以上 180 度未満の値で表します。CAMF の方位角は東から北に向かって数えるため、この値とは異なります。

| メッセージの楕円 | レコードのキー |
|---|---|
| 主楕円（A12〜A16） | `ellipses` の1番目。メッセージに補正値（C1〜C4）がある場合は、補正後の楕円です。 |
| 指示文がある第二楕円（C7〜C10） | `ellipses` の2番目。専用の `instructions` があります。 |
| 指示文がない第二楕円 | `evacuate_to` |
| 「Head to the additional target area range.」の追加楕円（EX2〜EX7） | `evacuate_to` |
| 「Leave the additional target area range.」の追加楕円 | `evacuate_from` |

`ellipses` の2番目の楕円の範囲だけにいる人は、その楕円の `instructions` に従います。それ以外の人は、レコードの `instructions` に従います。

`evacuate_to` と `evacuate_from` も、避難の指示です。レコードの `instructions` と合わせて使用してください。`instructions` が空の配列で、どちらかだけがあるレコードもあります。

第二楕円は、地球を球とみなして主楕円から計算しています。

## Report Types

このセクションの表には、DCR のすべてのレポート、または CAMF のすべての警報に共通するキー以外のキーを示します。

### DCR

| クラス | `type` | キー |
|---|---|---|
| `dcr.EarthquakeEarlyWarning` | `qzss.dcr.earthquake_early_warning` | `event`（`time`、`place`、`depth`、`magnitude`、`expected_intensity`、`expected_long_period_motion`）、`areas`、`instructions` |
| `dcr.Hypocenter` | `qzss.dcr.hypocenter` | `event`（`time`、`place`、`depth`、`magnitude`）、`instructions` |
| `dcr.SeismicIntensity` | `qzss.dcr.seismic_intensity` | `event`（`time`）、`areas`（`intensity`） |
| `dcr.NankaiTroughEarthquake` | `qzss.dcr.nankai_trough_earthquake` | `warning`、`page`、`text` |
| `dcr.Tsunami` | `qzss.dcr.tsunami` | `warning`、`areas`（`wave_height`、`arrival`）、`instructions` |
| `dcr.NorthwestPacificTsunami` | `qzss.dcr.northwest_pacific_tsunami` | `warning`、`areas`（`wave_height`、`arrival`） |
| `dcr.Volcano` | `qzss.dcr.volcano` | `warning`、`event`（`time`、`place`）、`areas` |
| `dcr.AshFall` | `qzss.dcr.ash_fall` | `event`（`time`、`place`、`basis`）、`areas`（`warning`、`after`） |
| `dcr.Weather` | `qzss.dcr.weather` | `areas`（`warning`） |
| `dcr.Flood` | `qzss.dcr.flood` | `areas`（`warning`） |
| `dcr.Typhoon` | `qzss.dcr.typhoon` | `event`（`number`、`time`、`basis`、`lead`、`place`、`size`、`strength`、`central_pressure`、`max_wind`、`max_gust`） |
| `dcr.Marine` | `qzss.dcr.marine` | `areas`（`warning`） |

- `expected_intensity` と `expected_long_period_motion` には、下限の `lower` と上限の `upper` があります。長周期地震動の情報がないメッセージには、`expected_long_period_motion` がありません。
- 降灰の `basis` は、速報か詳細かを表します。`after` は、`event.time` から降灰までの時間です。
- 台風の `basis` は、値が実況、推定、予報のどれかを表します。`time` は、位置や強さがいつの時点のものかを表します。この時刻は、メッセージに含まれる基点時刻（予報などの基準となる時刻）に、`lead` の時間を加えたものです。

### CAMF

DCX の警報と EWSS には、必ず `action`、`issuer`、`severity`、`event`、`instructions` があります。`title` は、災害の指定がない場合と、azarashi が対応していない災害の場合には存在しません。

| クラス | `type` | キー |
|---|---|---|
| `dcx.OutsideJapan` | `qzss.dcx.outside_japan` | `ellipses`、`evacuate_to` |
| `dcx.LAlert` | `qzss.dcx.l_alert` | `series`、`areas`、`ellipses`、`evacuate_to` |
| `dcx.JAlert` | `qzss.dcx.j_alert` | `series`、`areas` |
| `dcx.MTInfo` | `qzss.dcx.mt_info` | `series`、`areas`、`ellipses`、`evacuate_to`、`evacuate_from` |
| `dcx.Unknown` | `qzss.dcx.unknown` | `ellipses`、`evacuate_to` |
| `ewss.EmergencyWarning` | `galileo.ewss.emergency_warning` | `series`、`ellipses`、`evacuate_to` |

`instructions` は、国際ライブラリでは List A と List B から1つずつ、最大2つの指示文です。日本のライブラリでは1つです。azarashi が対応していないライブラリやバージョンでは、A11 全体の値が `code`、`state` が `unrecognized` になります。

空メッセージ（`dcx.NullMsg`、`qzss.dcx.null`）には警報が含まれません。レコードのキーは、`schema_version`、`type`、`message_id`、`is_test`、`reception` だけです。

## Nankai Trough Pages

南海トラフ地震に関連する情報の本文は、複数のメッセージに分割されています。1つのメッセージには1ページ分の本文が含まれます。

```json
{"number": 1, "total": 27, "data": "e58d97e6b5b7e38388e383a9e38395e6b2bf", "announcement": "2026-08-21T01:35Z.7.0.5.27"}
```

| `page` のキー | 内容 |
|---|---|
| `number`、`total` | ページ番号と総ページ数 |
| `data` | このページの本文。UTF-8 でエンコードしたものを16進数で表します。 |
| `announcement` | 同じ本文のページで同じ値になる識別子 |
| `state` | `number` がページ番号として正しくない場合は `unrecognized`。この場合、`announcement` は存在しません。 |

`text.ja` は本文の全文です。レコードを作成した時点で、azarashi がすべてのページを受信済みの場合にのみ存在します。

レコードから本文を復元するには、`announcement` が同じページの `data` を `number` の順に連結し、`00` のバイトを取り除いてからデコードしてください。文字の途中でページが分割されることがあります。

## Validation and Versioning

レコードを検証するには、`json_schema()` をバリデーションライブラリに渡してください。`format` の検証も有効にしてください。`to_json_dict()` 自体は検証を行いません。また、`min` が `max` より小さいことや、コードと名称の対応は、スキーマでは検証できません。

スキーマの `$id` は `urn:azarashi:report:3` です。外部のスキーマは参照していません。レポートの種類ごとの定義は、`$defs` にクラス名で格納されています。

`schema_version` は JSON フォーマットのバージョンで、azarashi 本体のバージョンとは独立しています。以下の変更があったときに更新されます。

- 既存のキーの意味、フォーマット、単位の変更
- 既存のキーが取り得る値の追加（`state` や `action` の種類の追加など）
- キーの削除

以下の変更では更新されません。

- キーやレポートの種類の追加
- コード表へのコードの追加と、`event.type` の種類の追加
- 名称の表記の修正

未知のキーや `type` があってもエラーにならないように実装してください。

[EWSS](ewss.ja.md) のサポートは実験的なものであるため、`type` が `galileo.` で始まるレコードのフォーマットは、`schema_version` を更新せずに変更することがあります。
