import argparse
import logging
import signal
import socket
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from ..json.fields import fields_as_json
from ..reports import Report
from .log import configure_logging
from ..exceptions import AzarashiDecodeError
from .._options import add_ignore_flags
from .._options import add_message_types
from .._options import add_unique
from .._options import chosen_message_types
from ..api import History
from ..api import MessageTypes
from ..api import check_callback
from ..api import check_unique
from ..api import decode
from ..api import select_message_types

logger = logging.getLogger(__name__)

LONGEST_LOG = 1024  # characters of an error, which quotes the packet, and a packet can have 64 KiB


class Receiver:
    def __init__(self, bind_addr: str = '::', bind_port: int = 2112, bind_iface: str = 'any',
                 address_family: int = socket.AF_UNSPEC) -> None:
        self.addr_info = socket.getaddrinfo(bind_addr, bind_port,
                                            address_family,
                                            socket.SOCK_DGRAM,
                                            socket.IPPROTO_UDP)[0]
        self.bind_iface: bytes | None
        if bind_iface == 'any':
            self.bind_iface = None
        else:
            self.bind_iface = (bind_iface + '\0').encode()

    @staticmethod
    def default_handler(report: Report) -> None:
        logger.info('- - - - - - - - - - - - - - - - - - - - - - - - - - - -\n' + fields_as_json(report) + '\n')

    def start(self,
              callback: Callable[..., object] | None = None,
              callback_args: tuple[Any, ...] | list[Any] = (),
              callback_kwargs: dict[str, Any] | None = None,
              ignore_dcr: bool | None = None,
              ignore_dcx: bool | None = None,
              *,
              unique: bool | float = False,
              message_types: MessageTypes | None = None) -> None:
        """Call back with every message that arrives. It returns only when something raises.

        unique and message_types are those of decode_stream(). What unique remembers is forgotten when this ends.
        """
        check_callback(callback, callback_args, callback_kwargs)
        check_unique(unique)
        chosen = select_message_types(message_types, 'net', ignore_dcr, ignore_dcx, stacklevel=2)
        callback_args = tuple(callback_args)
        if callback_kwargs is None:
            callback_kwargs = {}
        callback = callback or self.default_handler
        with socket.socket(self.addr_info[0], self.addr_info[1]) as sock:
            if self.bind_iface is not None:
                if sys.platform != 'linux':
                    raise OSError('Binding to an interface needs SO_BINDTODEVICE, which only Linux has')
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, self.bind_iface)
            if self.addr_info[0] == socket.AF_INET6:  # :: is to take IPv4 too, which Windows does not do unless told
                sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
            sock.bind(self.addr_info[-1])
            logger.info('listening on %s port %s', *self.addr_info[-1][:2])
            history = History(sock, unique) if unique else None
            while True:
                payload = sock.recv(65535)
                try:
                    report = decode(payload, 'net')
                except AzarashiDecodeError as e:
                    # a datagram that is not a message, e.g. from other software: leaving would drop what is queued
                    logger.warning(f'[{type(e).__name__}] {e}'[:LONGEST_LOG])
                    continue
                if report.message_type not in chosen:
                    continue
                arrived = datetime.now(UTC)  # the clocks of the senders can differ
                keys = [] if history is None else history.news(report, arrived)
                if history is not None and not keys:
                    continue
                callback(report, *callback_args, **callback_kwargs)
                if history is not None:
                    history.remember(keys, arrived)


def _simple_handler(report: Report) -> None:
    logger.info('\n' + str(report) + '\n')


def main() -> int:
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # Ctrl-C ends the command without a traceback
    configure_logging()
    parser = argparse.ArgumentParser(description='azarashi network receiver',
                                     formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('-b', '--bind-addr', help="address to bind", type=str, default='::')
    parser.add_argument('-p', '--bind-port', help='port to bind', type=int, default=2112)
    parser.add_argument('-i', '--bind-iface', help="iface to bind", type=str, default='any')
    add_unique(parser)
    add_message_types(parser, 'output')
    add_ignore_flags(parser)
    parser.add_argument('-v', '--verbose', help='output all fields as JSON', action='store_true')
    args = parser.parse_args()
    message_types = chosen_message_types(parser, args, 'net')
    try:
        recver = Receiver(args.bind_addr, args.bind_port, args.bind_iface)
        recver.start(callback=None if args.verbose else _simple_handler, unique=args.unique, message_types=message_types)
    except (OSError, UnicodeError, OverflowError) as e:  # e.g. an address that this machine does not have, or a port in use
        logger.error(f'[{type(e).__name__}] {e}')
        return 1
    return 0


if __name__ == '__main__':
    exit(main())
