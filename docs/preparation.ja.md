[azarashi](../README.ja.md) / Preparation

[English](preparation.md) | 日本語

# Preparation

u-blox の受信機の設定例です。以下の3つの設定が必要です。

1. QZSS の L1S 信号の受信を有効にします。DCR と DCX は L1S 信号で放送されています。[EWSS](ewss.ja.md) を受信する場合は、Galileo の E1 信号も必要です。
2. UBX-RXM-SFRBX の出力を有効にします。衛星から受信したメッセージが含まれています。
3. 日付と時刻の出力を有効にします。NMEA の RMC センテンスまたは UBX-NAV-PVT を使用します。DCR や DCX の日時には年や月日が含まれないため、この時刻をもとに補完します。EWSS では必須で、5秒以下の間隔で出力する必要があります。

## u-blox M10S

受信機を Linux マシンに接続し、設定ツールの ubxtool を使って設定します。

以下の例では、シリアルデバイスを `/dev/ttyS0` としています。環境に合わせて読み替えてください。Raspberry Pi の GPIO に接続する場合は、事前に UART を有効にする必要があります。手順とデバイス名は機種によって異なるため、Raspberry Pi 公式ドキュメントの [Configure UARTs](https://www.raspberrypi.com/documentation/computers/configuration.html#uarts) を参照してください。

`sudo` なしでシリアルデバイスにアクセスできるように、ユーザーを `dialout` グループに追加します。
```shell
$ sudo usermod -a -G dialout $USER
$ logout # then re-login to the machine
```
ubxtool をインストールします。
```shell
$ sudo apt update
$ sudo apt install gpsd-clients
```
UBX-RXM-SFRBX の出力を有効にします。それ以外の必要な設定は、デフォルトで有効になっています。
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,1 # RAM
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,2 # BBR
```
`-z` オプションには、設定項目、値、書き込み先のレイヤーを指定します。値は 1 で有効、0 で無効です。レイヤーは 1 が RAM、2 がバッテリーバックアップ RAM（BBR）です。RAM の設定は即座に反映されます。BBR の設定は、バックアップ電源があれば電源を切っても保持されます。

azarashi コマンドで受信できることを確認します。電源投入後、メッセージが出力されるまでしばらく時間がかかります。DCX の警報が出ていない間は、空メッセージ（`### DCX Message - Null Message ###`）が表示されます。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600
```

### Receiving EWSS

EWSS を受信する場合は、ボーレートを 38400 bps に変更します。9600 bps では、受信できる衛星が多いときに帯域が不足し、データが欠落します。
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-UART1-BAUDRATE,38400,2 # BBR
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-UART1-BAUDRATE,38400,1 # RAM
```
RAM に書き込むと、即座にボーレートが切り替わります。以降は、ubxtool の `-s` と azarashi コマンドの `-b` に 38400 を指定してください。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 38400
```

EWSS のメッセージは、警報が出ていない間は届きません。EWSS を受信できる状態であることを確認するには、EWSS だけを指定してコマンドを実行します。Galileo の信号または時刻がない場合は、60秒後に[不足しているものが表示されます](tips.ja.md#nothing-is-printed)。何も表示されなければ、どちらも届いています。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 38400 --message-types ewss
```

### Checking the Settings

メッセージを受信できない場合は、`-g` オプションで現在の設定を確認してください。
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -g CFG-MSGOUT-UBX_RXM_SFRBX_UART1 | grep -A3 UBX-CFG-VALGET
```
下の表と異なる項目があれば、`-z` オプションで変更してください。

| 設定 | 設定項目 | 必要な値 | デフォルト |
|---|---|---|---|
| QZSS L1S 信号の受信 | `CFG-SIGNAL-QZSS_ENA`、`CFG-SIGNAL-QZSS_L1S_ENA` | 1 | 1 |
| Galileo E1 信号の受信（EWSS のみ） | `CFG-SIGNAL-GAL_ENA`、`CFG-SIGNAL-GAL_E1_ENA` | 1 | 1 |
| UBX-RXM-SFRBX の出力 | `CFG-MSGOUT-UBX_RXM_SFRBX_UART1` | 1 | 0 |
| NMEA RMC センテンスの出力 | `CFG-MSGOUT-NMEA_ID_RMC_UART1` | 1 | 1 |
| ボーレート | `CFG-UART1-BAUDRATE` | 9600（EWSS は 38400） | 9600 |

デフォルト値は MAX-M10S（ファームウェア SPG 5.10）のものです。
