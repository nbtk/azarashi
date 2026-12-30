[azarashi](../README.ja.md) / Preparation

[English](preparation.md) | 日本語

# Preparation

この文書では、受信機の設定方法を例で説明します。u-blox の受信機では、次の3つを設定します。

1. QZSS の L1S 信号を受信します。DCR と DCX は、この信号で届きます。[EWSS](ewss.ja.md) も受け取るときは、Galileo の E1 信号も受信します。
2. UBX-RXM-SFRBX フレームを出力します。衛星から届いたメッセージは、このフレームに入っています。
3. 日付と時刻を出力します。NMEA の RMC センテンスか、UBX-NAV-PVT フレームを使います。メッセージの日付には年や月日が欠けているので、azarashi はこの時刻から補います。EWSS を受け取るときは必須です。

## u-blox M10S

Linux の機器につなぎ、設定ツール ubxtool で設定します。

次の例では、シリアルデバイスを `/dev/ttyS0` と書きます。つないだデバイスの名前に読み替えてください。Raspberry Pi の GPIO につなぐときは、先に UART を有効にしてください。有効にする方法とデバイスの名前は機種によって違うので、Raspberry Pi の文書の [Configure UARTs](https://www.raspberrypi.com/documentation/computers/configuration.html#uarts) を見てください。

`sudo` を使わずにシリアルデバイスを使えるように、ユーザーを `dialout` グループに追加します。
```shell
$ sudo usermod -a -G dialout $USER
$ logout # then re-login to the machine
```
ubxtool をインストールします。
```shell
$ sudo apt update
$ sudo apt install gpsd-clients
```
UBX-RXM-SFRBX フレームの出力を有効にします。ほかに必要な設定は、デフォルトで有効です。
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,1 # RAM
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,2 # BBR
```
`-z` には、設定の名前、値、保存先を指定します。値は 1 が有効、0 が無効です。保存先は、1 が RAM、2 がバッテリーバックアップ RAM（BBR）です。RAM の設定はすぐに反映されます。BBR の設定は、バックアップ電源がある間は、電源を切っても残ります。

azarashi コマンドで受信できることを確認します。電源を入れてからメッセージを出力し始めるまでには、しばらく時間がかかります。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600
```

### Receiving EWSS

EWSS も受け取るときは、ボーレートを 38400 bps に上げます。9600 bps では、受信する衛星が多いときにデータが欠けます。
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-UART1-BAUDRATE,38400,2 # BBR
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-UART1-BAUDRATE,38400,1 # RAM
```
RAM に書き込むと、すぐにボーレートが変わります。そのあとは、ubxtool の `-s` にも、azarashi コマンドの `-b` にも、38400 を指定してください。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 38400 --ewss
```

### Checking the Settings

メッセージが届かないときは、受信機の設定を `-g` で確認してください。
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -g CFG-MSGOUT-UBX_RXM_SFRBX_UART1 | grep -A3 UBX-CFG-VALGET
```
表のとおりでない設定は、`-z` で変えてください。

| 設定 | 名前 | 必要な値 | デフォルト |
|---|---|---|---|
| QZSS の L1S 信号の受信 | `CFG-SIGNAL-QZSS_ENA`、`CFG-SIGNAL-QZSS_L1S_ENA` | 1 | 1 |
| Galileo の E1 信号の受信（EWSS） | `CFG-SIGNAL-GAL_ENA`、`CFG-SIGNAL-GAL_E1_ENA` | 1 | 1 |
| UBX-RXM-SFRBX フレームの出力 | `CFG-MSGOUT-UBX_RXM_SFRBX_UART1` | 1 | 0 |
| NMEA の RMC センテンスの出力 | `CFG-MSGOUT-NMEA_ID_RMC_UART1` | 1 | 1 |
| ボーレート | `CFG-UART1-BAUDRATE` | 9600（EWSS では 38400） | 9600 |

デフォルトは、MAX-M10S のファームウェア SPG 5.10 の値です。

## Sony Spresense

Sony のチュートリアル[「QZSS 災危通報を出力する」](https://developer.sony.com/develop/spresense/docs/arduino_tutorials_ja.html#_qzss_災危通報を出力する)のとおりに設定してください。Spresense は、DCR と DCX を NMEA の QZQSM センテンスで出力します。
