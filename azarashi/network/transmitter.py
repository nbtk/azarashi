#!/usr/bin/env python3

import argparse
import logging
import socket
import sys

from ..reports import Report
from ..reports.ewss import EmergencyWarning
from .log import configure_logging
from ..input_stream import open_streams
from ..exceptions import AzarashiReadOn
from ..exceptions import AzarashiReopenStream
from ..api import Messages
from ..api import carried_messages
from ..api import StreamFormat
from ..api import QzssDcrStream
from ..api import decode_stream
from .._legacy.arguments import takes_msg_type
from .._options import add_messages
from .._options import chosen_messages
from .._options import quiet_on_interrupt

logger = logging.getLogger(__name__)


class Transmitter:
    def __init__(self, dst_host: str = 'ff02::1', dst_port: int = 2112, address_family: int = socket.AF_UNSPEC) -> None:
        self.addr_info = socket.getaddrinfo(dst_host, dst_port,
                                            address_family,
                                            socket.SOCK_DGRAM,
                                            socket.IPPROTO_UDP)[0]

    def handler(self, report: Report) -> None:
        with socket.socket(self.addr_info[0], self.addr_info[1]) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            logger.info(report.nmea)
            if isinstance(report, EmergencyWarning):
                packet = report.nmea.encode()
            else:
                packet = (report.satellite_id or 55).to_bytes(1, 'big') + report.message  # PRN183, as in the sentence
            sock.sendto(packet, self.addr_info[-1])

    @takes_msg_type
    def start(self, stream: QzssDcrStream | None = None, msg_format: StreamFormat = 'ublox',
              unique: bool | float = False,
              messages: Messages | None = None) -> None:
        # sys.stdin as it is now, not as it was when this module was read
        source: QzssDcrStream = getattr(sys.stdin, 'buffer', sys.stdin) if stream is None else stream
        # relay every message by default; receivers choose what to use
        decode_stream(source, msg_format=msg_format, callback=self.handler, unique=unique,
                      messages=carried_messages(msg_format) if messages is None else messages)


@quiet_on_interrupt
def main() -> int:
    configure_logging()
    parser = argparse.ArgumentParser(description='azarashi network transmitter',
                                     formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('-d', '--dst-host', help="destination host", type=str, default='ff02::1')
    parser.add_argument('-p', '--dst-port', help='destination port', type=int, default=2112)
    parser.add_argument('-t', '--msg-format', help="message format", type=str, choices=['hex', 'nmea', 'ublox'],
                        default='nmea')
    parser.add_argument('--msg-type', dest='msg_format', help=argparse.SUPPRESS, type=str,  # the earlier name of -t
                        choices=['hex', 'nmea', 'ublox'], default=argparse.SUPPRESS)
    parser.add_argument('-f', '--input', help='input serial device, file or pySerial URL', type=str, default='stdin')
    parser.add_argument('-b', '--baudrate', help='baud rate of the serial device', type=int, default=9600)
    parser.add_argument('--record', help='append the raw input to this file', type=str, default=None)
    parser.add_argument('-u', '--unique', help='suppress duplicate messages', action='store_true')
    add_messages(parser, 'send')
    args = parser.parse_args()
    messages = chosen_messages(parser, args, args.msg_format)
    # read bytes so that line noise reaches the decoder instead of failing in a text decoder
    stream = open_streams(args.input, args.baudrate, args.record)

    try:
        xmitter = Transmitter(dst_host=args.dst_host, dst_port=args.dst_port)
    except OSError as e:  # e.g. a host name that cannot be resolved
        logger.error(f'[{type(e).__name__}] {e}')
        return 1
    while True:
        try:
            xmitter.start(stream=stream, msg_format=args.msg_format, unique=args.unique, messages=messages)
        except AzarashiReadOn as e:
            logger.warning(f'[{type(e).__name__}] {e}')
        except EOFError as e:
            logger.info(f'{e}')
            break
        except AzarashiReopenStream as e:  # the device is gone (e.g. unplugged); retrying would spin
            logger.error(f'[{type(e).__name__}] {e}')
            stream.close()
            return 1
        except Exception as e:
            logger.warning(f'[{type(e).__name__}] {e}')

    stream.close()
    return 0


if __name__ == '__main__':
    exit(main())
