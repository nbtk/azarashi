"""What the commands share: their options, and the way they end."""
import argparse
import functools
import sys
from collections.abc import Callable

from .api import MESSAGE_TYPES
from .api import MessageName
from .api import carried_message_types


def _names(text: str) -> tuple[MessageName, ...]:
    given = [name.strip().upper() for name in text.split(',')]
    if unknown := [name for name in given if name not in MESSAGE_TYPES]:
        raise argparse.ArgumentTypeError(f'unknown message type {unknown[0].lower()!r} (choose from dcr, dcx, ewss)')
    return tuple(name for name in MESSAGE_TYPES if name in given)


def _show_unless_interrupt(show: Callable[..., object], kind: type[BaseException], *rest: object) -> None:
    if not issubclass(kind, KeyboardInterrupt):
        show(kind, *rest)


def quiet_on_interrupt(main: Callable[[], int]) -> Callable[[], int]:
    """End a command that Ctrl-C stops without a traceback.

    The interrupt goes on to Python, which then ends as a program killed by the signal does. A shell
    needs that to end a loop around the command, and does not do so for an exit code.
    """
    @functools.wraps(main)
    def wrapper() -> int:
        try:
            return main()
        except KeyboardInterrupt:
            sys.excepthook = functools.partial(_show_unless_interrupt, sys.excepthook)
            raise

    return wrapper


def add_input(parser: argparse.ArgumentParser) -> None:
    parser.add_argument('-f', '--input', help='input serial device, file or pySerial URL', type=str, default='stdin')
    parser.add_argument('-b', '--baudrate', help='baud rate of the serial device', type=int, default=9600)
    parser.add_argument('--record', help='append the raw input to this file', type=str, default=None)


def add_unique(parser: argparse.ArgumentParser) -> None:
    parser.add_argument('-u', '--unique', help='suppress duplicate messages', action='store_true')


def add_message_types(parser: argparse.ArgumentParser, purpose: str) -> None:
    # without a default, so that chosen_message_types() can tell whether it was given
    parser.add_argument('-m', '--message-types', type=_names, action='extend', default=argparse.SUPPRESS,
                        help=f'types of messages to {purpose}, separated by commas: dcr, dcx, ewss (default: all)')


def add_ignore_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument('-r', '--ignore-dcr', help='deprecated, use --message-types', action='store_true')
    parser.add_argument('-x', '--ignore-dcx', help='deprecated, use --message-types', action='store_true')


def chosen_message_types(parser: argparse.ArgumentParser, args: argparse.Namespace, msg_format: str) -> tuple[MessageName, ...]:
    carried = carried_message_types(msg_format)
    given: list[MessageName] | None = getattr(args, 'message_types', None)
    ignored = [name for name, flag in (('DCR', 'ignore_dcr'), ('DCX', 'ignore_dcx')) if getattr(args, flag, False)]
    if given is not None:
        if ignored:
            parser.error('--message-types cannot be combined with --ignore-dcr or --ignore-dcx')
        if not set(given) <= set(carried):
            parser.error(f'{msg_format} carries no EWSS message')
        return tuple(name for name in carried if name in given)
    if not ignored:
        return carried
    left: tuple[MessageName, ...] = tuple(name for name in ('DCR', 'DCX') if name not in ignored)  # -r and -x do not give EWSS
    if not left:
        parser.error('--ignore-dcr and --ignore-dcx together leave no message')
    print(f'{parser.prog}: warning: --ignore-dcr and --ignore-dcx are deprecated and will be removed in 2.0.0; '
          'use --message-types', file=sys.stderr)
    return left
