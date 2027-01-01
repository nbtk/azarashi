[azarashi](../README.ja.md) / API

[English](api.md) | 日本語

# API

azarashi の関数と例外のリファレンスです。1つのメッセージをデコードする場合は [`decode()`](#decode) を、受信機やファイルから連続して読み込む場合は [`iter_stream()`](#iter_stream) を使います。

## decode()

```python
azarashi.decode(msg, msg_format='nmea', timestamp=None)
```
- `msg`: デコードするメッセージです。
- `msg_format`: メッセージのフォーマットです。以下の表の値を指定できます。デフォルトは `nmea` です。
- `timestamp`: メッセージの受信時刻です。デフォルトは、`net` ではパケットに含まれる時刻、それ以外のフォーマットでは現在時刻です。メッセージの日時に含まれない年や月日は、この時刻をもとに補完されます。過去に受信したメッセージをデコードする場合は、受信した時刻を指定してください。タイムゾーンのない `datetime` はローカル時刻とみなされます。

| `msg_format` | `msg` | 型 |
|---|---|---|
| `nmea` | NMEA の QZQSM センテンス、または EWSS の GARLM センテンス | `str` または `bytes` |
| `hex` | メッセージだけの16進数文字列。DCR と DCX は63桁、EWSS は40桁です。 | `str` または `bytes` |
| `ublox` | UBX-RXM-SFRBX フレーム。EWSS の場合は8ページ分のフレームを連結したもの | `bytes` |
| `net` | [トランスミッター](network.ja.md#transmitter)が送信する UDP パケット | `bytes` |

DCR、DCX、EWSS 以外のメッセージを渡すと、[AzarashiInvalidMessageError](#azarashiinvalidmessageerror) が送出されます。

### Example

戻り値はレポートオブジェクトです。使い方は [Reports](reports.ja.md) を参照してください。
```python
>>> import azarashi
>>> report = azarashi.decode('$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05')
>>> report.disaster_category, report.magnitude
('緊急地震速報', '7.2')
```

## decode_stream()

```python
azarashi.decode_stream(stream, msg_format='nmea', callback=None, callback_args=(), callback_kwargs=None, unique=False, ignore_dcr=None, ignore_dcx=None, timestamp=None, *, message_types=None)
```
- `stream`: 入力ストリームです。シリアルポートは pySerial で、ファイルは `open(path, 'rb')` で開いて渡してください。pySerial のポートは、`io.BufferedReader` や `io.TextIOWrapper` で包まずにそのまま渡してください。包むと、タイムアウトがデータの終わりと判定されます。
- `msg_format`: ストリームのフォーマットです。以下の表の値を指定できます。デフォルトは `nmea` です。
- `callback`: コールバック関数です。指定した場合、メッセージをデコードするたびに `callback(report, *callback_args, **callback_kwargs)` を呼び出し、例外が発生するまで処理を続けます。指定しない場合は、最初にデコードしたレポートを返します。
- `callback_args`、`callback_kwargs`: コールバック関数に渡す引数とキーワード引数です。
- `unique`: [重複したメッセージ](#duplicates)を無視したいときは `True` または秒数を指定してください。デフォルトは `False` です。
- `message_types`: 受信するメッセージの種類です。`'DCR'`、`'DCX'`、`'EWSS'` のいずれか、または `('DCR', 'DCX')` のようなタプルやリストを指定してください。デフォルトではすべての種類を受信します。指定しなかった種類のメッセージは破棄されるため、種類ごとに `decode_stream()` を呼び分けると取りこぼします。複数の種類を受信する場合は、まとめて指定して `message_type` で判別してください。`l1s` には [EWSS](ewss.ja.md) が含まれません。
- `timestamp`: [受信時刻](#reception-time)です。デフォルトでは、受信機が出力する日付と時刻を使用します。
- `ignore_dcr`、`ignore_dcx`: 非推奨です。v2.0.0 で削除される予定です。代わりに `message_types` を使用してください。

| `msg_format` | ストリームの内容 | スキップされるデータ |
|---|---|---|
| `nmea` | NMEA センテンス（1行に1メッセージ） | QZQSM と EWSS の GARLM 以外のセンテンス |
| `hex` | 16進数文字列（1行に1メッセージ） | なし |
| `ublox` | u-blox の受信機の出力 | DCR、DCX、EWSS 以外のデータ |
| `l1s` | L1S アーカイブ（拡張子 `.l1s`） | DCR、DCX 以外のレコード |

`nmea` と `hex` では、DCR と DCX 以外の L1S メッセージを受信すると [AzarashiInvalidMessageError](#azarashiinvalidmessageerror) が送出されます。

レポートのフィールドは種類によって異なります。デフォルトではすべての種類が渡され、今後のバージョンで種類が追加されることもあります。特定の種類だけを処理する場合は、`message_types` で指定してください。フィールドを参照する前に `isinstance()` でクラスを確認してください。DCX には、警報を含まない空メッセージ（`dcx.NullMsg`）もあります。サンプルコードは [Type Hints](#type-hints) にあります。

`net` は指定できません。UDP パケットを受信するたびに `decode(data, 'net')` を呼び出してください。

引数に誤りがある場合は、[AzarashiFixTheCall](#azarashifixthecall) のサブクラスが送出されます。

### Duplicates

同じメッセージは繰り返し放送されます。`unique` を指定すると、等価演算子 `==` で等しいと判定されるレポートを重複とみなして無視します。

- `True`: 同じメッセージは最初の1回だけ処理されます。24時間を超えて途切れたあとに再び受信した場合は、もう一度処理されます。
- 秒数: 24時間の代わりに、指定した秒数で判定します。例えば `unique=60` の場合、30秒間隔で放送されているメッセージは最初の1回だけ処理されます。放送が止まり、60秒を超えてから再開すると、もう一度処理されます。

重複の判定には以下の仕様があります。

- 受信済みのメッセージはストリームオブジェクトごとに管理されます。2つのストリームで同じメッセージを受信した場合は、それぞれで1回ずつ処理されます。
- 判定の対象は直近の4096件です。
- DCX と EWSS の警報の更新は、以前の更新と同じ内容になることがあります。例えば、深刻度が引き上げられ、引き下げられたあと、再び引き上げられた場合です。`True` を指定すると、24時間以内に再び受信した同じ内容の更新は無視されます。受信するには、メッセージが繰り返される間隔より長い秒数を指定してください。
- コールバック関数が例外を送出した場合、そのメッセージは受信済みとして扱われません。同じメッセージを再び受信すると、もう一度コールバック関数が呼び出されます。
- 経過時間はレポートの `timestamp` から計算されます。`decode_stream()` に `timestamp` を指定した場合は時刻が進まないため、どれだけ間隔が空いても、同じメッセージが再び処理されることはありません。
- [南海トラフ地震に関連する情報](dcr.ja.md#dcrnankaitroughearthquake)は、ほかのストリームで受信したページによって本文が完成した場合、受信済みのページでももう一度処理されます。

### Reception Time

受信時刻はレポートの `timestamp` に格納され、メッセージの日時に含まれない年や月日の補完にも使われます。受信時刻は以下の優先順位で決まります。

1. `timestamp` を指定した場合は、その時刻を使用します。
2. ストリームに日付と時刻が含まれている場合は、それを使用します。`nmea` では RMC センテンス、`ublox` では RMC センテンスまたは UBX-NAV-PVT、`l1s` ではレコードごとの GPS 時刻が対象です。
3. どちらもない場合は、現在時刻を使用します。ストリームから最初の日付と時刻を受信するまでの間も同様です。

`timestamp` は、日付と時刻を含まない[記録データ](cli.ja.md#record-and-replay)を再生するときに指定してください。すべてのレポートの受信時刻が同じ値になるため、リアルタイムに受信する場合は指定しないでください。`l1s` では指定できません。`ublox` の EWSS は、日付と時刻を含まない記録データからは `timestamp` を指定しても受信できません。

### Example

シリアルポートを pySerial で開き、デコードしたレポートを `print()` に渡す例です。
```python
>>> import azarashi
>>> import serial
>>> ser = serial.Serial('/dev/ttyS0', 9600)
>>> azarashi.decode_stream(ser, msg_format='ublox', callback=print)
```

`decode_stream()` を繰り返し呼び出し、例外を自分で処理する例です。
```python
import azarashi
import sys
import serial

with serial.Serial('/dev/ttyS0', 9600) as ser:
    while True:
        try:
            azarashi.decode_stream(ser, 'ublox', print)
        except azarashi.AzarashiReadOn as e:
            print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
        except azarashi.AzarashiReopenStream as e:
            print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
            break
        except azarashi.AzarashiStopReading:
            break
```
デコードに失敗したメッセージは `except azarashi.AzarashiReadOn` で捕捉し、次のメッセージに進みます。エラーを表示する必要がなければ `pass` だけでも構いません。3つの `except` 節の順序は動作に影響しません。

## iter_stream()

```python
azarashi.iter_stream(stream, msg_format='nmea', *, unique=False, timestamp=None, message_types=None, on_error=None)
```
ストリームのレポートを `for` 文で1件ずつ取得します。データが終わると、ループも終わります。サンプルコードは [Minimal Loop](#minimal-loop) を参照してください。

- `on_error`: 例外を引数に取る関数です。デコードに失敗したメッセージごとに例外を渡して呼び出し、次のメッセージに進みます。省略すると、例外を `logging` のロガー `azarashi` に警告として出力します。`logging` を設定していないプログラムでは、標準エラー出力に表示されます。
- 他の引数は [`decode_stream()`](#decode_stream) と同じです。

| 発生したこと | ループの動作 |
|---|---|
| メッセージのデコードに失敗した（[AzarashiReadOn](#azarashireadon)） | `on_error` を呼び出し、次へ進む |
| 読み込みがタイムアウトした（[AzarashiTimeoutError](#azarashitimeouterror)） | 待ち続ける |
| データが終わった（[AzarashiStopReading](#azarashistopreading)） | 終わる |
| ストリームが使えなくなった（[AzarashiReopenStream](#azarashireopenstream)） | 例外を送出する |
| 呼び出し方に誤りがある（[AzarashiFixTheCall](#azarashifixthecall)） | 例外を送出する |

- ストリームを開き直す場合は、[Reconnect](#reconnect) のように、ループの外側で `AzarashiReopenStream` を捕捉してください。`OSError` では捕捉しないでください。ディスクの空き不足など、ループの中で起きたプログラム自身のエラーも `OSError` です。
- デコードに失敗した時点で停止する場合は、受け取った例外を送出する関数を `on_error` に指定してください。
- `socket.makefile()` で作成したストリームでは、相手が接続を閉じたときにもループが終わります。受信を続ける場合は、ループの後で接続し直してください。
- `unique` を指定すると、ループがレポートを取得した時点で受信済みになります。その後の処理に失敗しても、再送された同じメッセージは取得できません。もう一度取得する必要がある場合は、`decode_stream()` の `callback` を使用してください。
- メッセージが届かない間に別の処理を行う場合は、[Timeout](#timeout) のように `decode_stream()` を使用してください。

## reset_reading_state()

```python
azarashi.reset_reading_state(stream, msg_format='nmea')
```

`reset_reading_state()` は、受信途中のデータと、ストリームから読み込み済みでまだ返していないメッセージを破棄します。`unique` の重複判定に使われる受信済みメッセージの情報は保持されます。

受信を中断し、同じストリームオブジェクトを開き直すときに使用します。呼び出さずに開き直すと、中断前後のデータがつながり、破損したメッセージになることがあります。

以下の手順で使用してください。

1. ストリームを使用している `decode_stream()` とコールバック関数がすべて終了するまで待ちます。
2. ストリームとフォーマットを指定して `reset_reading_state()` を呼び出します。
3. ストリームを `close()` と `open()` で開き直し、受信を再開します。

以下の点に注意してください。

- [AzarashiReopenStream](#azarashireopenstream) が送出された場合は、受信途中のデータがすでに破棄されているため、呼び出す必要はありません。
- AzarashiTimeoutError が送出された場合は、呼び出さないでください。次の `decode_stream()` で続きから受信できます。
- `l1s` では、アーカイブの先頭から読み込み直してください。衛星の PRN は先頭にのみ記録されています。
- `ublox` と `l1s` で `sys.stdin` のように `.buffer` を持つストリームを渡した場合、同じ `.buffer` を共有するほかのストリームのデータも破棄されます。
- 別のスレッドの `decode_stream()` が同じストリームを使用している場合、`reset_reading_state()` は受信中のメッセージの読み取りとデコードが終わるまで待機します。`decode_stream()` の終了は待たないため、必ず手順1を先に行ってください。待機時間はストリームの `timeout` より長くなることがあります。

フォーマットまたはストリームに誤りがある場合は、データを破棄せずに、`decode_stream()` と同じ例外を送出します。

## JSON Output

レポートの `to_json_dict()` メソッドは JSON に変換できる辞書を、`to_ndjson()` メソッドは1行の JSON 文字列を返します。JSON のフォーマット、`json_schema()`、`json_code_tables()` については [JSON Output](json.ja.md) を参照してください。

## AzarashiException

azarashi が送出するすべての例外の基底クラスです。すべてのエラーをまとめてログに記録する場合などに使用してください。

例外は、取るべき対応によって4つに分類されています。`decode_stream()` を繰り返し呼び出すプログラムでは、最初の3つを捕捉してください。4つ目はプログラムの誤りを示します。捕捉して続行せず、プログラムを修正してください。

| 例外クラス | 対応 |
| --- | --- |
| [AzarashiReadOn](#azarashireadon) | 次のメッセージに進みます。 |
| [AzarashiReopenStream](#azarashireopenstream) | ストリームを開き直します。 |
| [AzarashiStopReading](#azarashistopreading) | ループを終了します。 |
| [AzarashiFixTheCall](#azarashifixthecall) | プログラムを修正します。 |

実際に送出されるのは、エラーの原因を示す以下のサブクラスです。

```
AzarashiException
├── AzarashiReadOn                  次のメッセージに進みます。
│   ├── AzarashiDecodeError
│   │   ├── AzarashiInvalidMessageError
│   │   └── AzarashiNotImplementedError
│   └── AzarashiTimeoutError
├── AzarashiReopenStream            ストリームを開き直します。
│   ├── AzarashiDisconnectedError
│   └── AzarashiStreamClosedError
├── AzarashiStopReading             ループを終了します。
│   └── AzarashiNoMoreData
└── AzarashiFixTheCall              プログラムを修正します。
    ├── AzarashiUnsupportedFormatError
    └── AzarashiArgumentTypeError
```

サブクラスは今後追加される可能性があります。上の4つのクラスで捕捉しておけば、追加されてもプログラムを変更する必要はありません。

エラーメッセージは例外の `.message` に格納されています。`str()` で変換すると、受信したメッセージも含まれます。

## AzarashiReadOn

レポートを取得できなかったことを示す基底クラスです。ストリームは引き続き使用できるため、`decode_stream()` を再度呼び出してください。デコードに失敗したメッセージは失われ、次のメッセージに進みます。タイムアウトの場合は、メッセージの続きから受信します。

サンプルコードは [`decode_stream()`](#decode_stream) を参照してください。

## AzarashiDecodeError

デコードに失敗したことを示す基底クラスです。以下の2つのサブクラスがあります。`ValueError` も継承しています。

## AzarashiInvalidMessageError

メッセージが不正な場合に送出されます。

- チェックサム、CRC、LRC、長さのいずれかが正しくないとき
- メッセージが空のとき
- DCR、DCX、EWSS 以外のメッセージのとき
- DCR のバージョンまたは災害種別に対応していないとき
- DCR の発表時刻が不正なとき
- EWSS の8つのフレームが連続したページでないとき、または受信機が時刻を出力していないとき
- L1S アーカイブの一部が破損しているとき、またはレコードの時刻がそれより前のレコードの時刻とつながらないとき

コード表に定義のない値が含まれているだけでは送出されません。該当する値は `火山(コード番号：999)` のような文字列になります。

## AzarashiNotImplementedError

デコーダーが未実装のメッセージのための例外です。現在のバージョンでは送出されません。対応していないメッセージを受信した場合は、[AzarashiInvalidMessageError](#azarashiinvalidmessageerror) が送出されます。Python の `NotImplementedError` は継承していません。

## AzarashiTimeoutError

`timeout` を設定したストリームで、メッセージの受信が完了する前にタイムアウトしたときに送出されます。受信途中のデータは保持されるため、`decode_stream()` を再度呼び出すと続きから受信します。サンプルコードは [Timeout](#timeout) を参照してください。

**TCP ソケットを使用する場合は、`socket.makefile()` と `settimeout()` を組み合わせないでください。** 一度タイムアウトするとファイルオブジェクトが使用できなくなり、[AzarashiReopenStream](#azarashireopenstream) が送出されます。代わりに pySerial の `socket://` を使用してください。
```python
port = serial.serial_for_url('socket://192.168.1.10:2000', timeout=1)
for report in azarashi.iter_stream(port, 'ublox'):
    print(report)
```

Python の `TimeoutError` と `OSError` は継承していません。そのため、`except OSError` で再接続するプログラムでも、タイムアウトでは再接続しません。

## AzarashiReopenStream

ストリームが使用できなくなったことを示す基底クラスです。USB シリアルデバイスが取り外されたときや、TCP 接続が切断されたときに送出されます。`OSError` も継承しています。

ストリームを開き直してください。開き直さずに `decode_stream()` を繰り返し呼び出すと、同じエラーがすぐに繰り返され、CPU 使用率が高くなります。

pySerial を使用する場合は、新しいオブジェクトを作成せず、`close()` と `open()` で**同じオブジェクトを開き直してください**。`unique` の[重複判定](#duplicates)が引き継がれるため、同じ警報が再び処理されるのを防げます。`serial.Serial()` で新しいオブジェクトを作成すると、重複判定はリセットされます。サンプルコードは [Reconnect](#reconnect) を参照してください。

pySerial の `serial.SerialException` は AzarashiReopenStream に変換されます。`except serial.SerialException` では捕捉できません。

独自のストリームクラスで `__slots__` を使用する場合は、`__weakref__` を含めてください。含まれていないと、ストリームを閉じたときに重複判定がリセットされることがあります。

以下の2つのサブクラスがあります。どちらもストリームを開き直せば受信を再開できます。

### AzarashiDisconnectedError

デバイスまたは接続先が失われたときに送出されます。USB シリアルデバイスの取り外しや、TCP 接続のリセットなどが該当します。

接続先の電源断やネットワークの断線は通知されないため、この例外は送出されません。`decode_stream()` は待ち続けます。`socket://` は `timeout` を指定して開き、メッセージを受信しないまま AzarashiTimeoutError が1分程度続いたら、ストリームを開き直してください。

### AzarashiStreamClosedError

ストリームが閉じられているときに送出されます。使用中のストリームをプログラムのどこかで閉じていないか確認してください。

## AzarashiStopReading

入力が終了したことを示す基底クラスです。`EOFError` も継承しています。

### AzarashiNoMoreData

ファイルの終端に達したときに送出されます。`socket.makefile()` で作成したストリームでは、相手側が TCP 接続を閉じたときにも送出されます。pySerial の `socket://` や `rfc2217://` の接続が閉じられた場合や、デバイスが取り外された場合は、AzarashiNoMoreData ではなく [AzarashiDisconnectedError](#azarashidisconnectederror) が送出されます。

## AzarashiFixTheCall

関数の呼び出し方に誤りがあることを示す基底クラスです。再試行したり、ストリームを開き直したりしても解決しません。プログラムを修正してください。

### AzarashiUnsupportedFormatError

`msg_format` に対応していないフォーマットを指定したときに送出されます。`message_types` に未対応の種類や空のリストを指定したとき、EWSS に対応していないフォーマットで EWSS を指定したとき、`l1s` で `timestamp` を指定したときにも送出されます。`ValueError` も継承しています。

### AzarashiArgumentTypeError

引数の型が正しくないときに送出されます。`TypeError` も継承しています。

- `decode()` の `msg` が文字列でもバイト列でもないとき
- `timestamp` が `datetime` オブジェクトではないとき
- `stream` に必要なメソッドがないとき。`nmea` と `hex` では `readline()`、`ublox` と `l1s` では `read1()` または `read()` が必要です。
- `ublox` または `l1s` で、`stream` がバイト列ではなく文字列を返すとき。ファイルはバイナリモードで開いてください。
- `callback` が呼び出し可能ではないとき、`callback_args` がタプルやリストなどのシーケンスではないとき、`callback_kwargs` が辞書ではないとき
- `unique` が真偽値でも数値でもないとき
- `message_types` が文字列でも、文字列のタプルやリストなどでもないとき
- `msg_format` と旧名の `msg_type` を両方指定したとき、または `message_types` と、`ignore_dcr` か `ignore_dcx` を同時に指定したとき

## Earlier Names

以前のバージョンで使われていた名前は非推奨です。v2.0.0 で削除される予定です。それまでは使用できますが、`DeprecationWarning` の警告が出ます。mypy や Pyright などの型チェッカーではエラーになります。

関数と例外クラスの対応は以下のとおりです。

| 旧名 | 新名 |
| --- | --- |
| `azarashi.to_json_dict(report)` | `report.to_json_dict()` |
| `azarashi.to_ndjson(report)` | `report.to_ndjson()` |
| `azarashi.code_tables()` | `azarashi.json_code_tables()` |
| `QzssDcrDecoderException` | `AzarashiInvalidMessageError` |
| `QzssDcrDecoderNotImplementedError` | `AzarashiNotImplementedError` |

レポートクラスの名前も変更されています。以下は一例です。

| 旧名 | 新名 |
| --- | --- |
| `QzssDcReportJmaTsunami` | `reports.dcr.Tsunami` |
| `QzssDcxJAlert` | `reports.dcx.JAlert` |
| `QzssDcReportBase` | `reports.base.Base` |

旧名は `azarashi.QzssDcxJAlert` と `azarashi.qzss_dc_report.QzssDcxJAlert` のどちらの形でも使用できます。

引数の `msg_format` の旧名は `msg_type`、トランスミッターの `--msg-format` の旧名は `--msg-type` です。

以前のバージョン向けに作成したプログラムでは、以下の5点に注意してください。

- `decode_stream()` は EWSS も渡します。DCX も、`ignore_dcx=False` を指定しなくても渡します。DCR だけを処理するプログラムでは、`message_types='DCR'` を指定してください。
- JSON は `schema_version` 3 の形式になりました。形式は [JSON Output](json.ja.md) を参照してください。
- フォーマット `spresense` は使用できなくなりました。`nmea` を指定してください。
- ログやエラー出力に表示されるクラス名は新名になりました。
- 関数の呼び出し方の誤りは、`QzssDcrDecoderException` では捕捉できなくなりました。代わりに [AzarashiFixTheCall](#azarashifixthecall) が送出されます。

## Type Hints

型ヒントに対応しているため、mypy や Pyright などの型チェッカーを使用できます。

レポートの型は `azarashi.Report` です。以下の型の Union として定義されています。

- DCR: `dcr.Base` とそのサブクラス
- DCX: `dcx.Base` とそのサブクラス
- EWSS: `ewss.EmergencyWarning`

クラス固有のフィールドにアクセスするには、`isinstance()` で型を絞り込んでください。
```python
import azarashi
from azarashi import reports

def handler(report: azarashi.Report) -> None:
    if isinstance(report, reports.dcr.Tsunami):
        for arrival in report.expected_tsunami_arrival_times:  # datetime | None
            print(arrival)
    elif isinstance(report, (reports.dcx.AlertBase, reports.ewss.EmergencyWarning)):
        print(report.a6a7_hazard_onset_datetime)  # datetime | None
```
DCX の警報を判定するときは、`dcx.Base` ではなく `dcx.AlertBase` を使用してください。`dcx.Base` には、警報のフィールドを持たない `dcx.NullMsg` も含まれます。

EWSS のレポートは `dcx.AlertBase` を継承していません。EWSS の警報も処理する場合は、上の例のように `ewss.EmergencyWarning` も指定してください。

## Examples

### Minimal Loop

連続して受信する最小限のプログラムです。
```python
import azarashi
import serial

with serial.Serial('/dev/ttyS0', 9600) as ser:
    for report in azarashi.iter_stream(ser, 'ublox'):
        print(report)
```

デバイスの抜き差しに対応する場合は [Reconnect](#reconnect) を、タイムアウト時に別の処理を行う場合は [Timeout](#timeout) を参照してください。

### I/O Stream

記録したファイルを再生する例です。
```python
import azarashi

with open('qzss.ubx', mode='rb') as f:
    for report in azarashi.iter_stream(f, 'ublox'):
        print(report)
```

### pySerial

[pySerial](https://pyserial.readthedocs.io/en/latest/) でシリアルポートを開き、受信したレポートのフィールドを表示する例です。
```python
import azarashi
import serial
import pprint

with serial.Serial('/dev/ttyS0', 9600) as ser:
    for report in azarashi.iter_stream(ser, 'ublox', unique=True):
        pprint.pprint(report.get_params())
```

### Reconnect

USB シリアルデバイスを抜き差ししても受信を継続する例です。`AzarashiReopenStream` を捕捉したらポートを閉じ、**同じオブジェクト**を開き直します。理由は [AzarashiReopenStream](#azarashireopenstream) を参照してください。
```python
import azarashi
import sys
import time
import serial

ser = serial.Serial('/dev/ttyS0', 9600)
while True:
    try:
        for report in azarashi.iter_stream(ser, 'ublox', unique=True):
            print(report)
        break  # データが終わりました。
    except azarashi.AzarashiReopenStream as e:
        print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
        ser.close()
        time.sleep(1)  # デバイスの復帰を待ちます。
        try:
            ser.open()  # 同じオブジェクトを開き直し、重複判定を引き継ぎます。
        except Exception as not_back_yet:  # pySerial は OSError ではない termios.error も送出します。
            print(f'# [{type(not_back_yet).__name__}] {not_back_yet}', file=sys.stderr)
```

### Timeout

シリアルポートに `timeout` を設定すると、データを受信できないときに `AzarashiTimeoutError` が送出されるため、その間に別の処理を実行できます。以下は、終了フラグを確認する例です。

受信機がデータを出力し続けている間はタイムアウトしないため、終了フラグが確認されないことがあります。その場合は [Field Receiver](#field-receiver) の方法で終了してください。

`AzarashiTimeoutError` は [AzarashiReadOn](#azarashireadon) のサブクラスです。両方を捕捉する場合は、`AzarashiTimeoutError` を先に記述してください。

```python
import azarashi
import signal
import sys
import serial

stopping = False

def stop(signum, frame):
    global stopping
    stopping = True

signal.signal(signal.SIGTERM, stop)

def example():
    with serial.Serial('/dev/ttyS0', 9600, timeout=1) as ser:
        while True:
            try:
                azarashi.decode_stream(ser, 'ublox', print, unique=True)
            except azarashi.AzarashiTimeoutError:
                if stopping:
                    return 0
                continue  # タイムアウトしたので、続きを受信します。
            except azarashi.AzarashiDecodeError as e:
                print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
            except azarashi.AzarashiStopReading as e:
                print(f'{e}', file=sys.stderr)
                return 0
            except Exception as e:
                print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
                return 1

exit(example())
```

### Several Receivers

2台の受信機で同時に受信する例です。片方が取りこぼしたメッセージも、もう片方で受信できれば表示されます。

- 受信機ごとにスレッドを作成し、それぞれで `decode_stream()` を呼び出します。
- `callback` には同じ関数を渡します。コールバック関数が受け取るのは、そのストリームで受信したメッセージだけです。
- コールバック関数は複数のスレッドから同時に呼び出されるため、ロックで排他制御します。
- 2台が同じメッセージを受信すると、コールバック関数は2回呼び出されます。`unique` の重複判定はストリームごとに行われるため、この例では `shown` を使って2回目を除外しています。

南海トラフ地震に関連する情報は複数のページに分割されて放送されますが、受信機の間で[ページを補完](dcr.ja.md#dcrnankaitroughearthquake)できます。
```python
import azarashi
import sys
import threading
import serial

lock = threading.Lock()
shown = {}  # レポート -> 最後に受信した時刻

def handler(report):
    with lock:
        for old in [r for r, at in shown.items() if (report.timestamp - at).total_seconds() > 3600]:
            del shown[old]  # 1時間受信しなければ、次に受信したときに再び表示します。
        if report not in shown:
            print(report, flush=True)
        shown[report] = report.timestamp

def receive(path):
    with serial.Serial(path, 9600) as ser:
        while True:
            try:
                azarashi.decode_stream(ser, 'ublox', handler)
            except azarashi.AzarashiReadOn as e:
                print(f'# {path} [{type(e).__name__}] {e}', file=sys.stderr)
            except (azarashi.AzarashiReopenStream, azarashi.AzarashiStopReading) as e:
                print(f'# {path} [{type(e).__name__}] {e}', file=sys.stderr)
                return  # 開き直す方法は Reconnect の例を参照してください。

for path in ('/dev/ttyUSB0', '/dev/ttyUSB1'):
    threading.Thread(target=receive, args=(path,)).start()
```

### Field Receiver

現場に設置して動かし続けるプログラムの例です。

```python
import logging
import signal
import sys
import time

import azarashi
import serial

#: 抜き差ししても変わらないパス。/dev/ttyUSB0 は、接続し直すと ttyUSB1 になることがあります。
PORT = '/dev/serial/by-id/usb-u-blox_AG_u-blox_GNSS_receiver-if00'
#: 開き直すまでの待ち時間（秒）
BACKOFF = (1, 2, 5, 10, 30)

logger = logging.getLogger('receiver')

def stop(signum, frame):
    """受信中や待機中でも終了します。ポートは main() の finally で閉じます。"""
    sys.exit(0)

def deliver(report):
    """警報を配信します。配信のエラーが受信に影響しないように、ここで処理します。"""
    try:
        print(report, flush=True)
    except Exception:
        # 配信の失敗をログに記録して、受信を続けます。
        logger.exception('警報を配信できませんでした: %s', report.message_type)

def read(port):
    """入力が終わるまで受信します。戻り値は終了コードです。None の場合は開き直しが必要です。"""
    while True:
        try:
            azarashi.decode_stream(port, 'ublox', deliver, unique=True)
        except azarashi.AzarashiReadOn as e:
            logger.warning('[%s] %s', type(e).__name__, e)  # 失ったのは1メッセージだけなので、受信を続けます。
        except azarashi.AzarashiStopReading as e:
            logger.info('%s', e)
            return 0  # 入力が終了しました。
        except azarashi.AzarashiStreamClosedError as e:
            logger.error('[%s] %s: このプログラムがポートを閉じました', type(e).__name__, e)
            return 1  # プログラムの不具合なので、開き直しません。
        except azarashi.AzarashiReopenStream as e:
            logger.warning('[%s] %s', type(e).__name__, e)
            return None  # デバイスが失われました。呼び出し元で開き直します。

def main():
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

    # 同じオブジェクトを開き直せるように、ポートを指定せずに作成します。
    port = serial.Serial(baudrate=9600)
    port.port = PORT

    attempt = 0
    while True:
        try:
            port.open()
        except Exception as e:  # pySerial は OSError ではない termios.error も送出します。
            port.close()  # socket:// は、開くのに失敗しても開いたままになることがあります。
            seconds = BACKOFF[min(attempt, len(BACKOFF) - 1)]
            logger.warning('[%s] %s: %d秒後に開き直します', type(e).__name__, e, seconds)
            attempt += 1
            time.sleep(seconds)
            continue
        logger.info('受信を開始します: %s', port.port)
        attempt = 0
        try:
            code = read(port)
        finally:
            port.close()
        if code is not None:
            return code
        time.sleep(BACKOFF[0])  # 開いた直後の失敗が繰り返されることがあります。

if __name__ == '__main__':
    sys.exit(main())
```

この例のポイントは以下のとおりです。

- **サブクラスを先に捕捉します。** `AzarashiStreamClosedError` は `AzarashiReopenStream` のサブクラスです。先に記述しないと、`AzarashiReopenStream` の `except` 節で捕捉されます。
- **配信に失敗しても受信を継続します。** コールバック関数の中で発生した例外は `decode_stream()` の呼び出し元に伝わるため、`deliver()` の中で捕捉してログに記録します。配信に失敗した警報も、`unique` では受信済みとして扱われます。
- **同じオブジェクトを開き直します。** ポートを指定せずに `serial.Serial` を作成すると、ポートを開かずにオブジェクトだけを用意できます。
- **終了シグナルを受けたら即座に終了します。** `stop()` が `SystemExit` を送出するため、受信中でも待機中でも終了できます。
- **終了コードで再起動の要否を systemd に伝えます。** シグナルを受けたときと入力が終了したときは 0、プログラムの不具合のときは 1 を返します。`Restart=on-failure` を設定すると、不具合が発生したときだけ再起動します。
- **例外のクラス名をログに記録します。** クラス名からエラーの原因がわかります。
