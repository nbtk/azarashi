[azarashi](../README.ja.md) / API

[English](api.md) | 日本語

# API

この文書は、azarashi をプログラムから使うための関数と例外を説明します。メッセージを1つだけデコードするときは [`decode()`](#decode) を、受信機やファイルのデータをデコードし続けるときは [`decode_stream()`](#decode_stream) を使います。

## decode()

```python
azarashi.decode(msg, msg_format='nmea', timestamp=None)
```
- `msg`: デコードするメッセージです。
- `msg_format`: メッセージの形式です。次の表から選びます。デフォルトは `nmea` です。
- `timestamp`: メッセージを受信した時刻です。デフォルトは現在時刻です。メッセージの日時に欠けている年や月日は、この時刻から補います。以前に受信したメッセージをデコードするときは、その時刻を指定してください。タイムゾーンのない `datetime` は、ローカル時刻とみなします。

| `msg_format` | `msg` | 型 |
|---|---|---|
| `nmea` | NMEA の QZQSM センテンスか、EWSS の [GARLM センテンス](ewss.ja.md#garlm-sentences) | `str` か `bytes` |
| `spresense` | `nmea` と同じ | `str` か `bytes` |
| `hex` | QZQSM センテンスからヘッダとチェックサムを除いた、16進63桁の文字列 | `str` か `bytes` |
| `ublox` | UBX-RXM-SFRBX フレーム。EWSS では、8つのページのフレームをつないだもの | `bytes` |
| `net` | [transmitter](network.ja.md#transmitter) が送る UDP パケット | `bytes` |

DCR、DCX、EWSS でないメッセージを渡すと、[AzarashiInvalidMessageError](#azarashiinvalidmessageerror) を送出します。

### Example

`decode()` はレポートを返します。レポートの使い方は [Reports](reports.ja.md) にあります。
```python
>>> import azarashi
>>> report = azarashi.decode('$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05')
>>> report.disaster_category, report.magnitude
('緊急地震速報', '7.2')
```

## decode_stream()

```python
azarashi.decode_stream(stream, msg_format='nmea', callback=None, callback_args=(), callback_kwargs=None, unique=False, ignore_dcr=False, ignore_dcx=True, timestamp=None, ignore_ewss=True)
```
- `stream`: デコードするストリームです。シリアルデバイスは pySerial で、ファイルは `open(path, 'rb')` で開いて渡してください。
- `msg_format`: ストリームの形式です。次の表から選びます。デフォルトは `nmea` です。
- `callback`: レポートを受け取る関数です。指定すると、レポートができるたびに `callback(report, *callback_args, **callback_kwargs)` を呼び、例外が発生するまで続けます。指定しないと、最初のレポートを返して終わります。
- `callback_args`、`callback_kwargs`: `callback` に渡す引数です。
- `unique`: [重複したメッセージ](#duplicates)を無視するかどうかです。デフォルトは `False` で、無視しません。
- `ignore_dcr`: DCR を無視するかどうかです。デフォルトは `False` で、受け取ります。
- `ignore_dcx`: DCX を無視するかどうかです。デフォルトは `True` で、無視します。DCX も受け取るときは `False` を指定してください。
- `timestamp`: [受信時刻](#reception-time)です。デフォルトでは、受信機が出力した日付と時刻を使います。
- `ignore_ewss`: [EWSS](ewss.ja.md) を無視するかどうかです。デフォルトは `True` で、無視します。EWSS も受け取るときは `False` を指定してください。EWSS を受け取れるのは、形式が `ublox` か `nmea` のときです。

| `msg_format` | ストリームの内容 | 読み飛ばすもの |
|---|---|---|
| `nmea` | NMEA センテンス。1行に1件 | QZQSM と、EWSS の GARLM でないセンテンス |
| `spresense` | `nmea` と同じ | `nmea` と同じ |
| `hex` | 16進63桁の文字列。1行に1件 | なし |
| `ublox` | u-blox の受信機の出力 | DCR、DCX、EWSS でないデータ |
| `l1s` | L1S アーカイブ（拡張子は `.l1s`） | DCR、DCX でない記録 |

`nmea` と `hex` では、DCR でも DCX でもない L1S のメッセージが届くと、[AzarashiInvalidMessageError](#azarashiinvalidmessageerror) を送出します。

`net` はストリームでは使えません。UDP パケットを受け取るたびに `decode(data, 'net')` を呼んでください。

引数が間違っているときは、[AzarashiFixTheCall](#azarashifixthecall) を継承した例外を送出します。

### Duplicates

衛星は、同じメッセージを何度も送信します。`unique` を指定すると、`==` で等しいレポートを重複とみなし、無視します。

- `True`: 一度受け取ったメッセージを、そのあとずっと無視します。
- 秒数: その秒数を超えて途切れたあとに届いたメッセージは、もう一度受け取ります。たとえば `unique=60` では、30秒おきに届くメッセージは最初の1回だけ受け取り、60秒を超えて途切れたあとにまた届くと、もう1回受け取ります。

重複の記憶には、次の決まりがあります。

- ストリームのオブジェクトごとに記憶します。2つのストリームに同じメッセージが届くと、それぞれで1回ずつ受け取ります。
- 記憶するのは、直近の256件です。
- `callback` が例外を送出したレポートは記憶しません。同じメッセージが次に届くと、もう一度 `callback` を呼びます。
- 経過時間は、レポートの `timestamp` で計ります。`decode_stream()` に `timestamp` を指定すると時間が進まないので、同じメッセージをもう一度受け取ることはありません。
- [南海トラフ地震に関連する情報](dcr.ja.md#dcrnankaitroughearthquake)は、ほかのストリームのページで本文が完成すると、届いたことのあるページでも、もう1回受け取ります。

### Reception Time

受信時刻は、レポートの `timestamp` に入ります。メッセージの日時に欠けている年や月日も、受信時刻から補います。受信時刻は、次の順に決まります。

1. `timestamp` を指定したときは、その時刻です。
2. ストリームに日付と時刻が入っていれば、その時刻です。`nmea` では RMC センテンス、`ublox` では RMC センテンスか UBX-NAV-PVT フレーム、`l1s` では記録ごとの GPS 時刻を使います。
3. 入っていなければ、現在時刻です。日付と時刻が最初に届くまでも、現在時刻です。

`timestamp` は、日付と時刻の入っていない[記録](cli.ja.md#record-and-replay)を再生するときに指定します。すべてのレポートが同じ時刻になるので、リアルタイムに受信するときは指定しないでください。`l1s` では指定できません。

### Example

次の例は、シリアルデバイスを pySerial で開き、デコードしたレポートを `print()` に渡します。
```python
>>> import azarashi
>>> import serial
>>> ser = serial.Serial('/dev/ttyS0', 9600)
>>> azarashi.decode_stream(ser, msg_format='ublox', callback=print)
```

## reset_reading_state()

```python
azarashi.reset_reading_state(stream, msg_format='nmea')
```

`reset_reading_state()` は、受信の途中のデータを捨てます。`unique` の重複の記憶は残します。

受信を途中でやめて、同じストリームのオブジェクトを開き直すときに使います。使わないと、開き直す前のデータと後のデータがつながって、壊れたメッセージになることがあります。

次の順に呼んでください。

1. そのストリームを使っている `decode_stream()` と `callback` が、すべて終わるのを待ちます。
2. ストリームと形式を渡して、`reset_reading_state()` を呼びます。
3. ストリームを `close()` と `open()` で開き直し、受信を再開します。

次の点に注意してください。

- [AzarashiReopenStream](#azarashireopenstream) を受けたときは、途中のデータはもう捨ててあるので、呼ぶ必要はありません。
- AzarashiTimeoutError を受けたときは、呼ばないでください。次の `decode_stream()` が続きを受信します。
- `l1s` では、アーカイブの先頭から始め直してください。衛星の PRN が先頭にあるからです。
- `ublox` と `l1s` で、`sys.stdin` のような `.buffer` を持つストリームを渡すと、同じ `.buffer` を使うほかのストリームのデータも捨てます。
- ほかのスレッドの `decode_stream()` が同じストリームを使っているときは、終わるまで待ちます。待ち時間は、ストリームの `timeout` より長くなることがあります。

形式やストリームが間違っているときは、何も捨てずに、`decode_stream()` と同じ例外を送出します。

## JSON Output

レポートは、`to_json_dict()` で JSON 用の辞書に、`to_ndjson()` で1行の JSON の文字列にできます。JSON の形式と、`json_schema()`、`json_code_tables()` の説明は [JSON Output](json.ja.md) にあります。

## AzarashiException

azarashi が送出する例外は、すべてこのクラスを継承しています。すべての失敗を同じ場所でログに記録するときなどに捕捉してください。

例外は、次に何をすべきかで4つに分かれます。`decode_stream()` を呼ぶループでは、はじめの3つを捕捉してください。4つ目は、プログラムを直す必要があることを表すので、捕捉しないでください。

| 捕捉するクラス | すべきこと |
| --- | --- |
| [AzarashiReadOn](#azarashireadon) | 次のメッセージに進みます。 |
| [AzarashiReopenStream](#azarashireopenstream) | ストリームを開き直します。 |
| [AzarashiStopReading](#azarashistopreading) | ループを終わります。 |
| [AzarashiFixTheCall](#azarashifixthecall) | プログラムを直します。 |

実際に送出されるのは、この4つを継承した、何が起きたかを表すクラスです。

```
AzarashiException
├── AzarashiReadOn                  次のメッセージに進む
│   ├── AzarashiDecodeError
│   │   ├── AzarashiInvalidMessageError
│   │   └── AzarashiNotImplementedError
│   └── AzarashiTimeoutError
├── AzarashiReopenStream            ストリームを開き直す
│   ├── AzarashiDisconnectedError
│   └── AzarashiStreamClosedError
├── AzarashiStopReading             ループを終わる
│   └── AzarashiNoMoreData
└── AzarashiFixTheCall              プログラムを直す
    ├── AzarashiUnsupportedFormatError
    └── AzarashiArgumentTypeError
```

何が起きたかを表すクラスは、これから増えることがあります。4つのほうを捕捉しておけば、プログラムを書き換えずに済みます。

失敗の理由は、例外の `.message` に入ります。`str()` では、受け取ったメッセージも付きます。

## AzarashiReadOn

AzarashiReadOn は、レポートが得られなかったことを表すクラスです。ストリームはそのまま使えるので、`decode_stream()` をもう一度呼んでください。デコードできなかったメッセージは失われますが、次のメッセージに進みます。タイムアウトのときは、メッセージの続きを受信します。

例は [Minimal Loop](#minimal-loop) にあります。

## AzarashiDecodeError

AzarashiDecodeError は、メッセージをデコードできなかったことを表すクラスです。次の2つのクラスの親で、`ValueError` も継承しています。

## AzarashiInvalidMessageError

AzarashiInvalidMessageError は、メッセージが正しくないときに送出されます。

- チェックサム、CRC、長さが合わないとき
- メッセージが空のとき
- DCR、DCX、EWSS でないメッセージのとき
- DCR の版や災害種別が、azarashi の対応していない値のとき

コード表にない値が入っているだけでは送出されません。その値は、`火山(コード番号：999)` のような名前でレポートに入ります。

## AzarashiNotImplementedError

AzarashiNotImplementedError は、実験的な配信など、azarashi が対応していないメッセージのときに送出されます。無視してかまいません。Python の `NotImplementedError` は継承していません。

## AzarashiTimeoutError

AzarashiTimeoutError は、`timeout` を指定して開いたストリームで、メッセージが届く前に時間が切れたときに送出されます。途中まで届いたデータは残っています。もう一度 `decode_stream()` を呼ぶと、続きを受信します。プログラムの例は [Timeout](#timeout) にあります。

**TCP のソケットで受信するときは、`socket.makefile()` と `settimeout()` を組み合わせないでください。** 一度タイムアウトすると、そのファイルオブジェクトは使えなくなり、[AzarashiReopenStream](#azarashireopenstream) になります。代わりに、pySerial の `socket://` を使ってください。
```python
port = serial.serial_for_url('socket://192.168.1.10:2000', timeout=1)
azarashi.decode_stream(port, 'ublox', print)
```

Python の `TimeoutError` と `OSError` は継承していません。`except OSError` で再接続するプログラムは、タイムアウトでは再接続しません。

## AzarashiReopenStream

AzarashiReopenStream は、ストリームが使えなくなったことを表すクラスです。USB のシリアルデバイスを引き抜いたときや、TCP の接続が切れたときに送出されます。`OSError` も継承しています。

ストリームを閉じて開き直してください。開き直さずに `decode_stream()` を呼び続けると、同じエラーがすぐに返るので、CPU を使い切ります。

pySerial のデバイスは、`close()` と `open()` で**同じオブジェクトを開き直してください**。`unique` の[重複の記憶](#duplicates)が残るので、同じ警報を受け取り直さずに済みます。`serial.Serial()` で新しいオブジェクトを作ると、記憶は空になります。プログラムの例は [Reconnect](#reconnect) にあります。

pySerial の `serial.SerialException` は、azarashi が AzarashiReopenStream に変えて送出します。`except serial.SerialException` では捕捉できません。

自作のストリームのクラスで `__slots__` を使うときは、`__weakref__` を含めてください。含めないと、ストリームを閉じたときに、重複の記憶が消えることがあります。

次の2つのクラスが、何が起きたかを表します。どちらも開き直せばよいので、ループで分ける必要はありません。

### AzarashiDisconnectedError

AzarashiDisconnectedError は、デバイスや接続相手がなくなったときに送出されます。USB のシリアルデバイスの引き抜きや、TCP 接続のリセットがこれに当たります。

### AzarashiStreamClosedError

AzarashiStreamClosedError は、ストリームが閉じられていたときに送出されます。自分のプログラムのどこかで、使っているストリームを閉じていないかを確かめてください。

## AzarashiStopReading

AzarashiStopReading は、データが終わったことを表すクラスです。`EOFError` も継承しています。

### AzarashiNoMoreData

AzarashiNoMoreData は、ファイルの末尾に達したときや、TCP の接続を相手が閉じたときに送出されます。TCP で受信し続けるプログラムでは、もう一度接続してください。デバイスを引き抜いたときは、AzarashiNoMoreData ではなく [AzarashiDisconnectedError](#azarashidisconnectederror) です。

## AzarashiFixTheCall

AzarashiFixTheCall は、関数の呼び出し方が間違っていることを表すクラスです。もう一度呼んでも、ストリームを開き直しても直りません。プログラムを直してください。

### AzarashiUnsupportedFormatError

AzarashiUnsupportedFormatError は、`msg_format` に、その関数が対応していない形式を指定したときに送出されます。`l1s` で `timestamp` を指定したときにも送出されます。`ValueError` も継承しています。

### AzarashiArgumentTypeError

AzarashiArgumentTypeError は、引数の型が違うときに送出されます。`TypeError` も継承しています。

- `decode()` の `msg` が、文字列でもバイト列でもないとき
- `timestamp` が `datetime` でないとき
- `stream` に、必要なメソッドがないとき。`nmea`、`spresense`、`hex` では `readline()`、`ublox` と `l1s` では `read1()` か `read()` が必要です。
- `ublox` と `l1s` で、`stream` がバイト列でなく文字列を返すとき。ファイルはバイナリモードで開いてください。
- `callback` が関数でないとき、`callback_args` がタプルやリストのような並びでないとき、`callback_kwargs` が辞書でないとき
- `unique` が、真偽値でも数値でもないとき
- `msg_format` と、以前の名前の `msg_type` を両方渡したとき

## Earlier Names

以前の版で使っていた名前も、そのまま使えます。例外の名前は次のとおりです。

| 以前の名前 | 今の名前 |
| --- | --- |
| `QzssDcrDecoderException` | `AzarashiInvalidMessageError` |
| `QzssDcrDecoderNotImplementedError` | `AzarashiNotImplementedError` |

レポートのクラスの名前は、たとえば次のように変わりました。

| 以前の名前 | 今の名前 |
| --- | --- |
| `QzssDcReportJmaTsunami` | `reports.dcr.Tsunami` |
| `QzssDcxJAlert` | `reports.dcx.JAlert` |
| `QzssDcReportBase` | `reports.base.Base` |

以前のクラスの名前は、`azarashi.QzssDcxJAlert` でも `azarashi.qzss_dc_report.QzssDcxJAlert` でも使えます。

引数の `msg_format` は、`msg_type` でも指定できます。transmitter の `--msg-format` は、`--msg-type` でも指定できます。mypy や Pyright などの型検査では、`msg_type` はエラーになります。

次の2つは、以前の版と違います。

- ログやエラー出力に出るクラス名は、今の名前です。
- 関数の呼び出し方の間違いは、`QzssDcrDecoderException` では捕捉できません。[AzarashiFixTheCall](#azarashifixthecall) になりました。

## Type Hints

azarashi には型ヒントが付いているので、mypy や Pyright で型を検査できます。

レポートの型は `azarashi.Report` です。`azarashi.Report` は、次の3つのどれかです。

- DCR のレポート: `dcr.Base` とそのサブクラス
- DCX のレポート: `dcx.Base` とそのサブクラス
- EWSS のレポート: `ewss.EmergencyWarning`

クラスごとのフィールドを参照するときは、先に `isinstance()` でクラスを確かめてください。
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
DCX の警報は、`dcx.Base` ではなく `dcx.AlertBase` で確かめてください。`dcx.Base` には、警報のフィールドを持たない `dcx.NullMsg` も含まれます。

EWSS のレポートは `dcx.AlertBase` ではありません。EWSS の警報も使うときは、上の例のように `ewss.EmergencyWarning` も確かめてください。

## Examples

### Minimal Loop

次の例は、受信し続けるプログラムの、いちばん短い形です。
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
デコードできなかったメッセージは、`except azarashi.AzarashiReadOn` の節で捕捉して、次のメッセージに進みます。表示が不要なら、この節は `pass` だけでも構いません。3つの節は、どの順番に書いても同じように動きます。

デバイスを差し直しても受信し続けるときは、[Reconnect](#reconnect) の例を見てください。タイムアウトのたびに別の処理をするときは、[Timeout](#timeout) の例を見てください。

### I/O Stream

次の例は、記録したファイルを再生します。
```python
import azarashi
import sys

def example():
    with open('qzss.ubx', mode='rb') as f:
        while True:
            try:
                azarashi.decode_stream(f, msg_format='ublox', callback=print)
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

### pySerial

次の例は、[pySerial](https://pyserial.readthedocs.io/en/latest/) でシリアルポートを開き、受信したレポートのフィールドを表示します。
```python
import azarashi
import sys
import serial
import pprint

def handler(report):
    pprint.pprint(report.get_params())

def example():
    with serial.Serial('/dev/ttyS0', 9600) as ser:
        while True:
            try:
                azarashi.decode_stream(ser, 'ublox', handler, unique=True)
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

### Reconnect

次の例は、USB のシリアルデバイスを抜き差ししても受信し続けます。`AzarashiReopenStream` を捕捉したら、ポートを閉じて、**同じオブジェクト**を開き直します。理由は [AzarashiReopenStream](#azarashireopenstream) にあります。
```python
import azarashi
import sys
import time
import serial

def example():
    ser = serial.Serial('/dev/ttyS0', 9600)
    while True:
        try:
            azarashi.decode_stream(ser, 'ublox', print, unique=True)
        except azarashi.AzarashiReopenStream as e:
            print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
            ser.close()
            time.sleep(1)  # デバイスが戻るのを待ちます
            try:
                ser.open()  # 同じオブジェクトなので、重複の記憶が残ります
            except OSError as not_back_yet:
                print(f'# [{type(not_back_yet).__name__}] {not_back_yet}', file=sys.stderr)
        except azarashi.AzarashiReadOn as e:
            print(f'# [{type(e).__name__}] {e}', file=sys.stderr)
        except azarashi.AzarashiStopReading as e:
            print(f'{e}', file=sys.stderr)
            return 0

exit(example())
```

### Timeout

シリアルポートを `timeout` 付きで開くと、データが届かないときに `AzarashiTimeoutError` が送出されるので、別の処理ができます。次の例は、終了の合図を確かめます。

データが届き続けている間は、タイムアウトしません。データが途切れない受信機では、この例は終了の合図を確かめられないことがあります。そのときは、[Field Receiver](#field-receiver) の方法で終了してください。

`AzarashiTimeoutError` は [AzarashiReadOn](#azarashireadon) を継承しています。両方を捕捉するときは、`AzarashiTimeoutError` を先に書いてください。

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
                continue  # タイムアウトしました。続きを待ちます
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

次の例は、2台の受信機で同時に受信します。1台が受信できなかったメッセージも、もう1台が受信していれば表示されます。

- 受信機ごとにスレッドを作り、`decode_stream()` を呼びます。
- `callback` には、同じ関数を渡します。`callback` が受け取るのは、そのストリームに届いたメッセージだけだからです。
- `callback` は、それぞれのスレッドから同時に呼ばれます。この例では、ロックを使って1つずつ処理します。
- 同じメッセージを2台とも受信すると、`callback` は2回呼ばれます。`unique` は、1つのストリームの中の重複だけを無視するからです。この例では、`shown` を使って2回目を除きます。

南海トラフ地震に関連する情報は、複数のページに分かれて届きます。このページは、受信機の間で[補い合います](dcr.ja.md#dcrnankaitroughearthquake)。EWSS のメッセージも8つのページに分かれて届きますが、補い合いません。
```python
import azarashi
import sys
import threading
import serial

lock = threading.Lock()
shown = {}  # レポート -> 最後に届いた時刻

def handler(report):
    with lock:
        for old in [r for r, at in shown.items() if (report.timestamp - at).total_seconds() > 3600]:
            del shown[old]  # 1時間届かなかったものは、もう一度届いたら表示します
        if report not in shown:
            print(report, flush=True)
        shown[report] = report.timestamp

def receive(path):
    with serial.Serial(path, 9600) as ser:
        while True:
            try:
                azarashi.decode_stream(ser, 'ublox', handler, ignore_dcx=False)
            except azarashi.AzarashiReadOn as e:
                print(f'# {path} [{type(e).__name__}] {e}', file=sys.stderr)
            except (azarashi.AzarashiReopenStream, azarashi.AzarashiStopReading) as e:
                print(f'# {path} [{type(e).__name__}] {e}', file=sys.stderr)
                return  # 開き直す方法は、Reconnect の例にあります

for path in ('/dev/ttyUSB0', '/dev/ttyUSB1'):
    threading.Thread(target=receive, args=(path,)).start()
```

### Field Receiver

次の例は、現場に置いたまま動かし続ける受信プログラムです。

```python
import logging
import signal
import sys
import time

import azarashi
import serial

#: 抜き差ししても変わらないパス。/dev/ttyUSB0 は、差し直すと ttyUSB1 になることがあります
PORT = '/dev/serial/by-id/usb-u-blox_AG_u-blox_GNSS_receiver-if00'
#: 開き直すまでに待つ秒数
BACKOFF = (1, 2, 5, 10, 30)

logger = logging.getLogger('receiver')

def stop(signum, frame):
    """読み取りや待ち時間の途中でも抜けます。ポートは main() の finally が閉じます"""
    sys.exit(0)

def deliver(report):
    """警報を渡します。ここでの失敗はこのプログラムのものなので、ここで処理します"""
    try:
        print(report, flush=True)
    except Exception:
        # 配信の失敗をログに残し、受信を続けます
        logger.exception('could not hand on the %s alert', report.message_type)

def read(port):
    """データが終わるまで受信します。終了コードか、開き直しを求める None を返します"""
    while True:
        try:
            azarashi.decode_stream(port, 'ublox', deliver, unique=3600 * 24, ignore_dcx=False)
        except azarashi.AzarashiReadOn as e:
            logger.warning('[%s] %s', type(e).__name__, e)  # メッセージを1つ失っただけなので、続けます
        except azarashi.AzarashiStopReading as e:
            logger.info('%s', e)
            return 0  # データが終わりました
        except azarashi.AzarashiStreamClosedError as e:
            logger.error('[%s] %s: このプログラムがポートを閉じました', type(e).__name__, e)
            return 1  # 自分の不具合なので、開き直しません
        except azarashi.AzarashiReopenStream as e:
            logger.warning('[%s] %s', type(e).__name__, e)
            return None  # デバイスが消えました。呼び出し側が開き直します

def main():
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

    # ポートを指定せずに作ります。1つのオブジェクトを開いて閉じて開き直すためです
    port = serial.Serial(baudrate=9600)
    port.port = PORT

    attempt = 0
    while True:
        try:
            port.open()
        except OSError as e:
            seconds = BACKOFF[min(attempt, len(BACKOFF) - 1)]
            logger.warning('[%s] %s: %d秒後に開き直します', type(e).__name__, e, seconds)
            attempt += 1
            time.sleep(seconds)
            continue
        logger.info('reading %s', port.port)
        attempt = 0
        try:
            code = read(port)
        finally:
            port.close()
        if code is not None:
            return code

if __name__ == '__main__':
    sys.exit(main())
```

この例の要点は、次のとおりです。

- **`except` は、子のクラスを先に書きます。** `AzarashiStreamClosedError` は `AzarashiReopenStream` を継承しているので、先に書かないと、`AzarashiReopenStream` の節で捕捉されます。
- **配信に失敗しても、受信を続けます。** `callback` の中の例外は、`decode_stream()` を呼んだところまで伝わります。この例では、`deliver()` の中で捕捉してログに残します。失敗した警報も、`unique` では受け取ったことになります。
- **同じオブジェクトを開き直します。** ポートを指定せずに `serial.Serial` を作ると、開かずにオブジェクトだけを作れます。
- **停止の合図を受けたら、すぐに終わります。** `stop()` が `SystemExit` を送出するので、受信の途中でも、待ち時間の途中でも終わります。
- **終了コードで、systemd に再起動が必要かを伝えます。** 停止の合図を受けたときとデータが終わったときは 0、自分のプログラムの不具合のときは 1 です。`Restart=on-failure` を指定すると、不具合のときだけ再起動します。
- **ログにクラス名を残します。** 何が起きたかは、クラス名でわかります。
