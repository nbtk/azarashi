[azarashi](../README.ja.md) / Preparation

[English](preparation.md) | 日本語

# Preparation

この文書では、受信機の設定方法を例で説明します。u-blox の受信機では、次の3つを設定します。

1. QZSS の L1S 信号を受信します。DCR と DCX は、この信号で届きます。[EWSS](ewss.ja.md) も受け取るときは、Galileo の E1 信号も受信します。
2. UBX-RXM-SFRBX フレームを出力します。衛星から届いたメッセージは、このフレームに入っています。
3. 日付と時刻を出力します。NMEA の RMC センテンスか、UBX-NAV-PVT フレームを使います。メッセージの日付には年や月日が欠けているので、azarashi はこの時刻から補います。EWSS を受け取るときは必須です。

## u-blox M10S < UART > Raspberry Pi 4 + Ubuntu 22.04 + ubxtool (CLI)

まず、Raspberry Pi の UART を有効にします。設定ファイル `/boot/firmware/config.txt` の末尾に `enable_uart=1` を追記してください。
```shell
$ sudo vi /boot/firmware/config.txt
```
```shell
[all]
...

# Enable the UART port
enable_uart=1
```
再起動します。
```shell
$ sudo reboot
```
シリアルデバイス `/dev/ttyS0` があることを確認します。
```shell
$ stat /dev/ttyS0
```
```shell
  File: /dev/ttyS0
  Size: 0         	Blocks: 0          IO Block: 4096   character special file
Device: 5h/5d	Inode: 602         Links: 1     Device type: 4,40
Access: (0660/crw-rw----)  Uid: (    0/    root)   Gid: (   20/ dialout)
...
```
`/dev/ttyS0` がないときは、dmesg コマンドで、シリアルデバイスがどう認識されているかを確認してください。別の名前になっていることや、UART の設定が間違っていることがあります。
```shell
$ sudo dmesg | grep serial
```
```shell
[    0.525432] bcm2835-aux-uart fe215040.serial: there is not valid maps for state default
[    0.527303] fe215040.serial: ttyS0 at MMIO 0xfe215040 (irq = 21, base_baud = 62500000) is a 16550
```
`sudo` を使わずにシリアルデバイスを使えるように、ユーザーを `dialout` グループに追加します。
```shell
$ sudo usermod -a -G dialout $USER
$ logout # then re-login to the machine
```
次に、受信機を設定します。ここでは設定ツール ubxtool を使います。
```shell
$ sudo apt update
$ sudo apt install gpsd gpsd-clients
```
設定は、受信機の RAM と、バッテリーバックアップ RAM（BBR）の両方に書き込みます。RAM の設定はすぐに反映されます。BBR の設定は、バックアップ電源がある間は、電源を切っても残ります。コマンドの `-z` には、設定の名前、値、保存先を指定します。値は 1 が有効、0 が無効で、保存先は 1 が RAM、2 が BBR です。

QZSS の L1S 信号の受信を有効にします。
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-QZSS_ENA,1,1 -z CFG-SIGNAL-QZSS_L1S_ENA,1,1 # RAM
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-QZSS_ENA,1,2 -z CFG-SIGNAL-QZSS_L1S_ENA,1,2 # BBR
```
EWSS も受け取るときは、Galileo の E1 信号の受信を有効にします。
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-GAL_ENA,1,1 -z CFG-SIGNAL-GAL_E1_ENA,1,1 # RAM
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-GAL_ENA,1,2 -z CFG-SIGNAL-GAL_E1_ENA,1,2 # BBR
```
UBX-RXM-SFRBX フレームと、NMEA の RMC センテンスの出力を有効にします。
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,1 -z CFG-MSGOUT-NMEA_ID_RMC_UART1,1,1 # RAM
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,2 -z CFG-MSGOUT-NMEA_ID_RMC_UART1,1,2 # BBR
```
今の設定は、`-g` で確認できます。
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -g CFG-MSGOUT-UBX_RXM_SFRBX_UART1 | grep -A3 UBX-CFG-VALGET
```
最後に、azarashi コマンドで受信できることを確認します。電源を入れてからメッセージを出力し始めるまでには、しばらく時間がかかります。
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600
```

## Sony Spresense

Sony のチュートリアル[「QZSS 災危通報を出力する」](https://developer.sony.com/develop/spresense/docs/arduino_tutorials_ja.html#_qzss_災危通報を出力する)のとおりに設定してください。Spresense は、DCR と DCX を NMEA の QZQSM センテンスで出力します。
