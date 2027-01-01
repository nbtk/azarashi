import argparse
import json
import logging
import socket
import sys
from datetime import UTC

from ..reports import Report
from .log import configure_logging
from ..decoders.net import DIGITS
from ..input_stream import open_streams
from ..exceptions import AzarashiReadOn
from ..exceptions import AzarashiReopenStream
from ..api import MessageTypes
from ..api import StreamFormat
from ..api import QzssDcrStream
from ..api import decode_stream
from .._legacy.arguments import takes_msg_type
from .._input_watch import InputWatch
from .._options import add_input
from .._options import add_message_types
from .._options import add_unique
from .._options import chosen_message_types
from .._options import quiet_on_interrupt

logger = logging.getLogger(__name__)


def packet_of(report: Report) -> bytes:
    """The UDP packet from which the receiver makes the same report."""
    fields = {
        'message_type': report.message_type,
        'message': report.message.hex().upper()[:DIGITS[report.message_type]],
        'timestamp': report.timestamp.astimezone(UTC).isoformat(timespec='microseconds').replace('+00:00', 'Z'),
        'satellite_prn': report.satellite_prn,
        'satellite_svid': report.satellite_svid,
    }
    return json.dumps({key: value for key, value in fields.items() if value is not None}, separators=(',', ':')).encode()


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
            sock.sendto(packet_of(report), self.addr_info[-1])

    @takes_msg_type
    def start(self, stream: QzssDcrStream | None = None, msg_format: StreamFormat = 'ublox',
              unique: bool | float = False,
              *,
              message_types: MessageTypes | None = None) -> None:
        """Send every message of the stream, or of the standard input. The arguments and the exceptions are
        those of decode_stream()."""
        # sys.stdin as it is now, not as it was when this module was read
        source: QzssDcrStream = getattr(sys.stdin, 'buffer', sys.stdin) if stream is None else stream
        decode_stream(source, msg_format=msg_format, callback=self.handler, unique=unique, message_types=message_types)


class _WatchedTransmitter(Transmitter):
    """Tells the watch on the input of the messages that it sends."""

    def __init__(self, watch: InputWatch, dst_host: str, dst_port: int) -> None:
        super().__init__(dst_host, dst_port)
        self._watch = watch

    def handler(self, report: Report) -> None:
        self._watch.has_given(report.message_type)
        super().handler(report)


@quiet_on_interrupt
def main() -> int:
    configure_logging()
    parser = argparse.ArgumentParser(description='azarashi network transmitter',
                                     formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('-d', '--dst-host', help="destination host", type=str, default='ff02::1')
    parser.add_argument('-p', '--dst-port', help='destination port', type=int, default=2112)
    parser.add_argument('-t', '--msg-format', help="message format", type=str, choices=['hex', 'nmea', 'ublox'],
                        default='nmea')
    parser.add_argument('--msg-type', help=argparse.SUPPRESS, type=str, choices=['hex', 'nmea', 'ublox'])
    add_input(parser)
    add_unique(parser)
    add_message_types(parser, 'send')
    args = parser.parse_args()
    if args.msg_type is not None:
        print(f'{parser.prog}: warning: --msg-type is deprecated and will be removed in 2.0.0; use --msg-format',
              file=sys.stderr)
        args.msg_format = args.msg_type
    message_types = chosen_message_types(parser, args, args.msg_format)
    # read bytes so that line noise reaches the decoder instead of failing in a text decoder
    stream = InputWatch(open_streams(args.input, args.baudrate, args.record), args.msg_format, message_types,
                        named='message_types' in args, tell=logger.warning)

    try:
        xmitter = _WatchedTransmitter(stream, dst_host=args.dst_host, dst_port=args.dst_port)
    except (OSError, UnicodeError, OverflowError) as e:  # e.g. a host name that cannot be resolved
        logger.error(f'[{type(e).__name__}] {e}')
        return 1
    while True:
        try:
            xmitter.start(stream=stream, msg_format=args.msg_format, unique=args.unique, message_types=message_types)
        except AzarashiReadOn as e:
            logger.warning(f'[{type(e).__name__}] {e}')
        except EOFError as e:
            stream.tell_at_end()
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
