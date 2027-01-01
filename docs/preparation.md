[azarashi](../README.md) / Preparation

English | [日本語](preparation.ja.md)

# Preparation

This document shows by example how to set up a u-blox receiver. It needs three settings.

1. Receive the QZSS L1S signal, which carries DCR and DCX. To receive [EWSS](ewss.md) too, also receive the Galileo E1 signal.
2. Output UBX-RXM-SFRBX frames. They contain the messages from the satellites.
3. Output the date and time, with the NMEA sentence RMC or the UBX-NAV-PVT frame. The dates in messages lack the year or the day, and azarashi completes them from this time. EWSS cannot be received without it, and needs it at least every 5 seconds.

## u-blox M10S

Connect it to a Linux machine, and set it up with the tool ubxtool.

The examples call the serial device `/dev/ttyS0`. Use the name of the device that you connected instead. On the GPIO of a Raspberry Pi, enable the UART first. How to do it and the name of the device depend on the model. See [Configure UARTs](https://www.raspberrypi.com/documentation/computers/configuration.html#uarts) in the documentation of Raspberry Pi.

Add the user to the `dialout` group, so that you can use the serial device without `sudo`.
```shell
$ sudo usermod -a -G dialout $USER
$ logout # then re-login to the machine
```
Install ubxtool.
```shell
$ sudo apt update
$ sudo apt install gpsd-clients
```
Enable the output of UBX-RXM-SFRBX frames. The other settings that are needed are enabled by default.
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,1 # RAM
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-MSGOUT-UBX_RXM_SFRBX_UART1,1,2 # BBR
```
`-z` takes the name of the setting, the value and the layer. The value is 1 to enable and 0 to disable. The layer is 1 for the RAM and 2 for the battery-backed RAM (BBR). A setting in the RAM takes effect at once. One in the BBR stays when the power is turned off, as long as there is backup power.

Check with the azarashi command that messages come. After power-on, it takes the receiver a while to begin to output them. While there is no DCX alert, the command shows null messages (`### DCX Message - Null Message ###`).
```shell
$ azarashi ublox -f /dev/ttyS0 -b 9600
```

### Receiving EWSS

To receive EWSS too, raise the baud rate to 38400 bps. At 9600 bps, data is lost when many satellites are received.
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-UART1-BAUDRATE,38400,2 # BBR
$ ubxtool -f /dev/ttyS0 -s 9600 -z CFG-UART1-BAUDRATE,38400,1 # RAM
```
Writing it to the RAM changes the baud rate at once. After that, give 38400 to `-s` of ubxtool and to `-b` of the azarashi command.
```shell
$ azarashi ublox -f /dev/ttyS0 -b 38400
```

While there is no warning, no EWSS message comes. To check that EWSS can be received, name it alone. When the signal of Galileo or the time is missing, the command [says so](tips.md#nothing-is-printed) after 60 seconds. When it prints nothing, both are there.
```shell
$ azarashi ublox -f /dev/ttyS0 -b 38400 --message-types ewss
```

### Checking the Settings

When no messages come, check the settings of the receiver with `-g`.
```shell
$ ubxtool -f /dev/ttyS0 -s 9600 -g CFG-MSGOUT-UBX_RXM_SFRBX_UART1 | grep -A3 UBX-CFG-VALGET
```
Change a setting that is not as in the table with `-z`.

| Setting | Name | Value needed | Default |
|---|---|---|---|
| Reception of the QZSS L1S signal | `CFG-SIGNAL-QZSS_ENA`, `CFG-SIGNAL-QZSS_L1S_ENA` | 1 | 1 |
| Reception of the Galileo E1 signal (EWSS) | `CFG-SIGNAL-GAL_ENA`, `CFG-SIGNAL-GAL_E1_ENA` | 1 | 1 |
| Output of UBX-RXM-SFRBX frames | `CFG-MSGOUT-UBX_RXM_SFRBX_UART1` | 1 | 0 |
| Output of the NMEA sentence RMC | `CFG-MSGOUT-NMEA_ID_RMC_UART1` | 1 | 1 |
| Baud rate | `CFG-UART1-BAUDRATE` | 9600 (38400 for EWSS) | 9600 |

The defaults are those of a MAX-M10S with the firmware SPG 5.10.
