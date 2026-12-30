[azarashi](../README.ja.md) / Tips

[English](tips.md) | 日本語

# Tips

よくあるトラブルと対処方法です。

## Nothing Is Printed

受信機のボーレートと `-b` オプションで指定したボーレートが一致していないことが考えられます。ボーレートが異なると、受信したデータをメッセージとして認識できません。エラーにもならないため、何も表示されません。ボーレートは例えば以下のような値です。
```
9600, 19200, 38400, 57600, 115200
```
ボーレートが正しい場合は、[Preparation](preparation.ja.md) を参照して受信機の設定を確認してください。

## UnicodeDecodeError

テキストモードで開いたストリームから破損したデータを読み込むと、以下の例外が発生することがあります。ファイルは `open(path, 'rb')` のようにバイナリモードで開いてください。
```
[UnicodeDecodeError] 'utf-8' codec can't decode byte 0xNN in position XX: ~
```

## Encountered EOF

ファイルの終端に達したときや、パイプの書き込み側が閉じられたときに表示されます。エラーではなく、正常な動作です。

## DCX Satellite Designation Field

[DCX](dcx.ja.md) の衛星指定マスクを監視する場合は、`unique`（コマンドでは `-u`）を指定しないでください。`unique` による重複判定では衛星指定マスクの違いが考慮されないため、変化を見逃すおそれがあります。
