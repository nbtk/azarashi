[azarashi](../README.ja.md) / Tips

[English](tips.md) | 日本語

# Tips

この文書は、よくあるつまずきと対処をまとめます。

## Nothing Is Printed

ボーレートを確認してください。受信機のボーレートと、`-b` で指定したボーレートが違うと、データが壊れて届きます。azarashi コマンドは、壊れたデータをエラーを出さずに読み飛ばすので、何も表示されません。よく使われるボーレートは次のとおりです。
```
9600, 19200, 38400, 57600, 115200
```
ボーレートが合っているときは、受信機の設定を [Preparation](preparation.ja.md) と比べてください。

## UnicodeDecodeError

ストリームをテキストモードで開いていると、壊れたデータが届いたときに、次の例外が送出されることがあります。ファイルは `open(path, 'rb')` のように、バイナリモードで開いてください。
```
[UnicodeDecodeError] 'utf-8' codec can't decode byte 0xNN in position XX: ~
```

## Encountered EOF

エラーではありません。ファイルの末尾に達したときや、標準入力につないだプログラムが終了したときに、azarashi コマンドがこの表示を出して終了します。

## DCX Satellite Designation Field

[DCX](dcx.ja.md) の衛星指定マスクの変化を調べるときは、`unique` を指定しないでください。`unique` は、衛星指定マスクだけが違うメッセージを重複とみなします。
