import argparse
import contextlib
import datetime
import errno
import importlib.metadata
import os
import sys
from pprint import pformat

from azarashi import AzarashiReadOn
from azarashi import decode_stream
from azarashi._options import add_ignore_flags
from azarashi._options import add_input
from azarashi._options import add_message_types
from azarashi._options import add_unique
from azarashi._options import chosen_message_types
from azarashi._options import quiet_on_interrupt
from azarashi.api import MessageTypes
from azarashi.api import data_time
from azarashi.exceptions import escaped
from azarashi.input_stream import open_streams
from azarashi._input_watch import InputWatch
from azarashi.reports import Report


def _utc(time: datetime.datetime) -> str:
    return time.astimezone(datetime.UTC).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def _reader_has_gone(error: Exception) -> bool:
    """Whether whoever read the output has ended, as `| head` does. On Windows that is EINVAL."""
    return isinstance(error, BrokenPipeError) or (
        sys.platform == 'win32' and type(error) is OSError and error.errno == errno.EINVAL)


def _version() -> str:
    try:
        return importlib.metadata.version('azarashi')
    except importlib.metadata.PackageNotFoundError:  # run from the source, without being installed
        return '(not installed)'


def _time(text: str) -> datetime.datetime:
    try:
        time = datetime.datetime.fromisoformat(text)
        if time.tzinfo is None:
            raise ValueError('no time zone')
        _utc(time)  # fails at either end of the calendar
        return time
    except (ValueError, OverflowError):
        raise argparse.ArgumentTypeError(
            f'{text!r} is not a date and time with a time zone, such as 2026-09-01T12:00:00Z') from None


def _arguments() -> tuple[argparse.Namespace, MessageTypes]:
    parser = argparse.ArgumentParser(description='azarashi CLI', formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('--version', action='version', version=f'azarashi {_version()}')
    parser.add_argument('msg_format', help='message format', type=str, choices=['hex', 'nmea', 'ublox', 'l1s'])
    add_input(parser)
    parser.add_argument('--time', help='time the input was received, with the time zone, e.g. 2026-09-01T12:00:00Z',
                        type=_time, default=None)
    parser.add_argument('-s', '--source', help='output the source messages', action='store_true')
    add_unique(parser)
    add_message_types(parser, 'output')
    add_ignore_flags(parser)
    parser.add_argument('-v', '--verbose', help="verbose mode", action='store_true')
    parser.add_argument('--json', help='output one JSON record per line (NDJSON)', action='store_true')
    parser.add_argument('--english', help='output the text in English where the report has it', action='store_true')
    args = parser.parse_args()
    if args.json and (args.verbose or args.source):
        parser.error('--json cannot be combined with --verbose or --source')
    if args.english and (args.json or args.verbose):
        parser.error('--english cannot be combined with --json, which gives the names in both languages, or --verbose')
    message_types = chosen_message_types(parser, args, args.msg_format)
    if args.msg_format == 'l1s' and args.time is not None:
        parser.error('--time cannot be used with l1s, which gives the time of every message')
    return args, message_types


def _set_up_output(json: bool) -> None:
    if sys.stderr is None:  # closed: print() would write the errors to stdout
        sys.stderr = open(os.devnull, 'w', errors='backslashreplace')
    if sys.stdout is None:
        sys.exit('# [OSError] the standard output is closed')
    # on Windows a file or a pipe gets the code page of the system, which lacks some characters of the reports
    if reconfigure := getattr(sys.stdout, 'reconfigure', None):
        if json:
            reconfigure(encoding='utf-8')
        elif sys.stdout.errors in ('strict', 'surrogateescape'):  # the defaults, and not what PYTHONIOENCODING asks for
            reconfigure(errors='backslashreplace')


def _print_report(report: Report, args: argparse.Namespace) -> None:
    received = _utc(report.timestamp)  # decode_stream() waits for a message: this is when it arrived
    if args.verbose:
        text = pformat(report.get_params())
    else:
        english = report.get_text('en') if args.english else None
        text = str(report) if english is None else english
    print(f'{received} --------------------------------\n{text}\n')
    if args.source:
        source = escaped(report.sentence) if isinstance(report.sentence, bytes) else report.sentence
        digits = report.message.hex().upper()
        if report.message_type != 'EWSS':
            digits = digits[:-1]  # 250 bits are 63 digits
        print(f'# src: {source}\n# hex: {digits}\n')


def _print_to_stderr(text: str) -> None:
    with contextlib.suppress(OSError):  # e.g. a log on a full disk, which must not end the reception
        print(f'{text}\n', file=sys.stderr)


def _print_error(error: Exception, time: str) -> None:
    _print_to_stderr(f'{time} --------------------------------\n# [{type(error).__name__}] {error}')


@quiet_on_interrupt
def main() -> int:
    args, message_types = _arguments()
    _set_up_output(args.json)
    # read bytes so that line noise reaches the decoder instead of failing in a text decoder
    stream = InputWatch(open_streams(args.input, args.baudrate, args.record), args.msg_format, message_types,
                        named='message_types' in args, tell=lambda text: _print_to_stderr(f'# {text}'))

    def now() -> str:
        return _utc(args.time or data_time(stream, args.msg_format) or datetime.datetime.now(datetime.UTC))

    while True:
        try:
            report = decode_stream(stream, args.msg_format,
                                   unique=args.unique,
                                   timestamp=args.time,
                                   message_types=message_types)
            if args.json:
                try:
                    record = report.to_ndjson()  # built before it is written: stdout gets whole records only
                except Exception as e:  # a report that cannot be converted must not end the stream
                    _print_error(e, now())
                    continue
                sys.stdout.write(record)
            else:
                _print_report(report, args)
            sys.stdout.flush()
        except AzarashiReadOn as e:
            _print_error(e, now())
        except EOFError as e:
            stream.tell_at_end()
            _print_to_stderr(str(e))
            stream.close()
            return 0
        except Exception as e:
            if _reader_has_gone(e):
                # Python flushes the standard streams while it exits, which would raise this again
                os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
            else:
                _print_error(e, now())
            stream.close()
            return 1


if __name__ == '__main__':
    exit(main())
