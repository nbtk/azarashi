[azarashi](../README.md) / Preparation

English | [日本語](preparation.ja.md)

# Preparation
This document shows examples of how to make a receiver output the messages.
## u-blox M10S < UART > Raspberry Pi 4 + Ubuntu 22.04 + ubxtool (CLI)
To enable the UART, add `enable_uart=1` to the end of the Raspberry Pi configuration file, `/boot/firmware/config.txt`.
```shell
$ sudo vi /boot/firmware/config.txt
```
```shell
[all]
...

# Enable the UART port
enable_uart=1
```
Reboot, and check that the serial device is recognized.
```shell
$ sudo reboot
```
Look at the state of `/dev/ttyS0`.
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
If there is no `/dev/ttyS0`, see with the dmesg command how the serial device was recognized. The device may have another file name, the setting that enables the UART may be wrong, or enabling it may have failed.
```shell
$ sudo dmesg | grep serial
```
```shell
[    0.525432] bcm2835-aux-uart fe215040.serial: there is not valid maps for state default
[    0.527303] fe215040.serial: ttyS0 at MMIO 0xfe215040 (irq = 21, base_baud = 62500000) is a 16550
```
To read and write the serial device without `sudo`, add the user to the `dialout` group.
```shell
$ sudo usermod -a -G dialout $USER
$ logout # then re-login to the machine
```
Next, enable the output of SFRBX frames. Either send the configuration commands yourself, following the data sheet, or use a configuration tool. This example uses the tool ubxtool. Install it as follows.
```shell
$ sudo apt update
$ sudo apt install gpsd gpsd-clients
```
The following commands set the output of SFRBX frames with ubxtool.
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,1 # sets 'enable'  to ram
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,0,1 # sets 'disable' to ram
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,2 # sets 'enable'  to bbr (battery-backed ram)
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,0,2 # sets 'disable' to bbr (battery-backed ram)
$ ubxtool -f /dev/ttyS0 -s 9600 -g CFG-MSGOUT-UBX_RXM_SFRBX_UART1 | grep -A3 UBX-CFG-VALGET # gets the state
```
Then enable the reception of the QZSS L1S signal.
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-QZSS_ENA,1,1 -z CFG-SIGNAL-QZSS_L1S_ENA,1,1 # sets 'enable' to ram
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-QZSS_ENA,1,2 -z CFG-SIGNAL-QZSS_L1S_ENA,1,2 # sets 'enable' to bbr (battery-backed ram)
$ ubxtool -f /dev/ttyS0 -s 9600 -g CFG-SIGNAL-QZSS_L1S_ENA | grep -A3 UBX-CFG-VALGET # gets the state
```
To receive [Galileo EWSS](ewss.md) messages, enable the reception of the Galileo E1 signal.
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-GAL_ENA,1,1 -z CFG-SIGNAL-GAL_E1_ENA,1,1 # sets 'enable' to ram
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-SIGNAL-GAL_ENA,1,2 -z CFG-SIGNAL-GAL_E1_ENA,1,2 # sets 'enable' to bbr (battery-backed ram)
$ ubxtool -f /dev/ttyS0 -s 9600 -g CFG-SIGNAL-GAL_E1_ENA | grep -A3 UBX-CFG-VALGET # gets the state
```
After power-on, it takes the receiver a while to begin to output frames that carry the messages.
## u-blox F9P < USB > Windows + u-center (GUI)
Download the configuration tool [u-center](https://www.u-blox.com/en/product/u-center) and install it.

Set the output of SFRBX frames in u-center. The following steps set it for USB.
```
Open u-center ->
  View -> Configuration View ->
    CFG (Configuration) -> Revert to default configuration -> Send
    MSG (Messages) -> Messages -> 02-13 RXM-SFRBX ->
      Check the "USB" box and type 1 in the "on" box -> Send
    NMEA (NMEA Protocol) -> NMEA Version -> Select 4.11 -> Send
    CFG (Configuration) -> Save current configuration -> Send
```
Enable the reception of the QZSS L1S signal in u-center. The following steps enable every GPS and QZSS signal. To receive Galileo EWSS messages, check the "Galileo" boxes too.
```
Open u-center ->
  View -> Generation 9 Configuration View -> GNSS Configuration ->
    Check All the "GPS" and "QZSS" boxes ->
      Check the "RAM" and "Flash" boxes in the "Write to layer" ->
        Send Configuration
```
The receiver keeps these settings, so it outputs the frames that carry the messages even when it is connected to another machine. After power-on, it takes the receiver a while to begin to output them.
## Sony Spresense
[Set it to output the NMEA sentences of the QZSS DC Report (QZQSM).](https://developer.sony.com/develop/spresense/docs/arduino_tutorials_ja.html#_qzss_災危通報を出力する) The page is in Japanese.
