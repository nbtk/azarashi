"""The options by which the commands choose what kinds of messages they pass on."""
import argparse
import sys

from .api import MESSAGES
from .api import MessageName
from .api import carried_messages


def _names(text: str) -> tuple[MessageName, ...]:
    given = [name.strip().upper() for name in text.split(',')]
    if unknown := [name for name in given if name not in MESSAGES]:
        raise argparse.ArgumentTypeError(f'unknown message {unknown[0].lower()!r} (choose from dcr, dcx, ewss)')
    return tuple(name for name in MESSAGES if name in given)


def add_messages(parser: argparse.ArgumentParser, purpose: str) -> None:
    # without a default, so that chosen_messages() can tell whether it was given
    parser.add_argument('-m', '--messages', type=_names, default=argparse.SUPPRESS,
                        help=f'messages to {purpose}, separated by commas: dcr, dcx, ewss (default: all)')


def add_ignore_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument('-r', '--ignore-dcr', help='deprecated, use --messages', action='store_true')
    parser.add_argument('-x', '--ignore-dcx', help='deprecated, use --messages', action='store_true')


def chosen_messages(parser: argparse.ArgumentParser, args: argparse.Namespace, msg_format: str) -> tuple[MessageName, ...]:
    carried = carried_messages(msg_format)
    given: tuple[MessageName, ...] | None = getattr(args, 'messages', None)
    ignored = [name for name, flag in (('DCR', 'ignore_dcr'), ('DCX', 'ignore_dcx')) if getattr(args, flag, False)]
    if given is not None:
        if ignored:
            parser.error('--messages cannot be combined with --ignore-dcr or --ignore-dcx')
        if not set(given) <= set(carried):
            parser.error('ewss needs the nmea or the ublox format, the only ones that carry EWSS messages')
        return given
    if not ignored:
        return carried
    left: tuple[MessageName, ...] = tuple(name for name in carried if name not in ignored)
    if not left:
        parser.error('--ignore-dcr and --ignore-dcx together leave no message')
    print(f'{parser.prog}: warning: --ignore-dcr and --ignore-dcx are deprecated and will be removed in 2.0.0; '
          'use --messages', file=sys.stderr)
    return left
