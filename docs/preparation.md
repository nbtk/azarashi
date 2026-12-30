[azarashi](../README.md) / Preparation

English | [日本語](preparation.ja.md)

# Preparation
This document shows by example how to set up a receiver. A u-blox receiver needs three settings.

1. Receive the QZSS L1S signal, which carries DCR and DCX. To receive [EWSS](ewss.md) too, also receive the Galileo E1 signal.
2. Output UBX-RXM-SFRBX frames. They contain the messages from the satellites.
3. Output the date and time, with the NMEA sentence RMC or the UBX-NAV-PVT frame. The dates in messages lack the year or the day, and azarashi completes them from this time. EWSS cannot be received without it.
## u-blox M10S < UART > Raspberry Pi 4 + Ubuntu 22.04 + ubxtool (CLI)
First, enable the UART of the Raspberry Pi. Add `enable_uart=1` to the end of the configuration file `/boot/firmware/config.txt`.
```shell
$ sudo vi /boot/firmware/config.txt
```
```shell
[all]
...

# Enable the UART port
enable_uart=1
```
Reboot.
```shell
$ sudo reboot
```
Check that there is a serial device `/dev/ttyS0`.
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
If there is no `/dev/ttyS0`, see with the dmesg command how the serial device was recognized. It may have another name, or the setting of the UART may be wrong.
```shell
$ sudo dmesg | grep serial
```
```shell
[    0.525432] bcm2835-aux-uart fe215040.serial: there is not valid maps for state default
[    0.527303] fe215040.serial: ttyS0 at MMIO 0xfe215040 (irq = 21, base_baud = 62500000) is a 16550
```
Add the user to the `dialout` group, so that you can use the serial device without `sudo`.
```shell
$ sudo usermod -a -G dialout $USER
$ logout # then re-login to the machine
```
Next, set up the receiver. This example uses the tool ubxtool.
```shell
$ sudo apt update
$ sudo apt install gpsd gpsd-clients
```
Write each setting to both the RAM and the battery-backed RAM (BBR) of the receiver. A setting in the RAM takes effect at once. One in the BBR stays when the power is turned off, as long as there is backup power. `-z` takes the name of the setting, the value and the layer. The value is 1 to enable and 0 to disable, and the layer is 1 for the RAM and 2 for the BBR.

Enable the reception of the QZSS L1S signal.
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-QZSS_ENA,1,1 -z CFG-SIGNAL-QZSS_L1S_ENA,1,1 # RAM
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-QZSS_ENA,1,2 -z CFG-SIGNAL-QZSS_L1S_ENA,1,2 # BBR
```
To receive EWSS too, enable the reception of the Galileo E1 signal.
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-GAL_ENA,1,1 -z CFG-SIGNAL-GAL_E1_ENA,1,1 # RAM
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-GAL_ENA,1,2 -z CFG-SIGNAL-GAL_E1_ENA,1,2 # BBR
```
Enable the output of UBX-RXM-SFRBX frames and of the NMEA sentence RMC.
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,1 -z CFG-MSGOUT-NMEA_ID_RMC_UART1,1,1 # RAM
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,2 -z CFG-MSGOUT-NMEA_ID_RMC_UART1,1,2 # BBR
```
`-g` shows the present setting.
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -g CFG-MSGOUT-UBX_RXM_SFRBX_UART1 | grep -A3 UBX-CFG-VALGET
```
Finally, check with the azarashi command that messages come. After power-on, it takes the receiver a while to begin to output them.
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600
```
## u-blox F9P < USB > Windows + u-center (GUI)
Install the configuration tool [u-center](https://www.u-blox.com/en/product/u-center).

The following steps set the output of UBX-RXM-SFRBX frames and of the NMEA sentence RMC to USB.
```
Open u-center ->
  View -> Configuration View ->
    CFG (Configuration) -> Revert to default configuration -> Send
    MSG (Messages) -> Messages -> 02-13 RXM-SFRBX ->
      Check the "USB" box and type 1 in the "on" box -> Send
    MSG (Messages) -> Messages -> F0-04 NMEA GxRMC ->
      Check the "USB" box and type 1 in the "on" box -> Send
    NMEA (NMEA Protocol) -> NMEA Version -> Select 4.11 -> Send
    CFG (Configuration) -> Save current configuration -> Send
```
The following steps enable the reception of every GPS and QZSS signal, the QZSS L1S signal among them. To receive EWSS too, check the "Galileo" boxes as well.
```
Open u-center ->
  View -> Generation 9 Configuration View -> GNSS Configuration ->
    Check All the "GPS" and "QZSS" boxes ->
      Check the "RAM" and "Flash" boxes in the "Write to layer" ->
        Send Configuration
```
The settings are saved in the receiver, so it keeps them when you connect it to another machine. After power-on, it takes the receiver a while to begin to output messages.
## Sony Spresense
Set it up as the tutorial of Sony, ["QZSS 災危通報を出力する"](https://developer.sony.com/develop/spresense/docs/arduino_tutorials_ja.html#_qzss_災危通報を出力する) (in Japanese), shows. A Spresense outputs DCR and DCX as NMEA QZQSM sentences.
