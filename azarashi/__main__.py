import argparse
import datetime
import os
import sys
from pprint import pformat

from azarashi import AzarashiReadOn
from azarashi import decode_stream
from azarashi.api import data_time
from azarashi.input_stream import RecordingStream
from azarashi.input_stream import open_input


def _utc(time: datetime.datetime) -> str:
    return time.astimezone(datetime.UTC).isoformat().replace('+00:00', 'Z')


def main() -> int:
    parser = argparse.ArgumentParser(description='azarashi CLI', formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('msg_format', help='message format', type=str, choices=['hex', 'nmea', 'ublox', 'l1s'])
    parser.add_argument('-f', '--input', help='input serial device or file', type=str, default='stdin')
    parser.add_argument('-b', '--baudrate', help='baud rate of the serial device', type=int, default=9600)
    parser.add_argument('--record', help='append the raw input to this file', type=str, default=None)
    parser.add_argument('--time', help='time the input was received, e.g. 2026-09-01T12:00:00Z',
                        type=datetime.datetime.fromisoformat, default=None)
    parser.add_argument('-s', '--source', help='output the source messages', action='store_true')
    parser.add_argument('-u', '--unique', help='suppress duplicate messages', action='store_true')
    parser.add_argument('-r', '--ignore-dcr', help='ignore dcr messages', action='store_true')
    parser.add_argument('-x', '--ignore-dcx', help='ignore dcx messages', action='store_true')
    parser.add_argument('--ewss', help='output Galileo EWSS messages too (nmea and ublox, experimental)', action='store_true')
    parser.add_argument('-v', '--verbose', help="verbose mode", action='store_true')
    parser.add_argument('--json', help='output one JSON record per line (NDJSON)', action='store_true')
    parser.add_argument('--english', help='output the text in English where the report has it', action='store_true')
    args = parser.parse_args()
    if args.json and (args.verbose or args.source):
        parser.error('--json cannot be combined with --verbose or --source')
    if args.english and (args.json or args.verbose):
        parser.error('--english cannot be combined with --json, which gives the texts in every language, or --verbose')
    if args.ewss and args.msg_format not in ('nmea', 'ublox'):
        parser.error('--ewss needs the nmea or the ublox format, the only ones that carry EWSS messages')
    if args.msg_format == 'l1s' and args.time is not None:
        parser.error('--time cannot be used with l1s, which gives the time of every message')
    # on Windows a file or a pipe gets the code page of the system, which lacks some characters of the reports
    if reconfigure := getattr(sys.stdout, 'reconfigure', None):  # not every stream a caller puts there has it
        if args.json:
            reconfigure(encoding='utf-8')
        elif sys.stdout.errors == 'strict':  # otherwise PYTHONIOENCODING says what to do
            reconfigure(errors='backslashreplace')
    # read bytes so that line noise reaches the decoder instead of failing in a text decoder
    source = open_input(args.input, args.baudrate)
    stream = source if args.record is None else RecordingStream(source, open(args.record, mode='ab'))

    def now() -> str:
        return _utc(args.time or data_time(stream, args.msg_format) or datetime.datetime.now(datetime.UTC))

    while True:
        try:
            report = decode_stream(stream, args.msg_format,
                                   unique=args.unique,
                                   ignore_dcr=args.ignore_dcr,
                                   ignore_dcx=args.ignore_dcx,
                                   timestamp=args.time,
                                   ignore_ewss=not args.ewss)
            if args.json:
                try:
                    record = report.to_ndjson()  # built before it is written: stdout gets whole records only
                except Exception as e:  # a report that cannot be converted must not end the stream
                    print(f'{now()} --------------------------------\n'
                          f'# [{type(e).__name__}] {e}\n', file=sys.stderr)
                    continue
                sys.stdout.write(record)
                sys.stdout.flush()
                continue
            received = _utc(report.timestamp)  # decode_stream() waits for a message: this is when it arrived
            if args.verbose is True:
                print(f'{received} --------------------------------\n{pformat(report.get_params())}\n')
            else:
                text = report.get_text('en') if args.english else None
                print(f'{received} --------------------------------\n{report if text is None else text}\n')

            if args.source is True:
                sentence = report.sentence
                if isinstance(sentence, bytes):
                    src = "b'" + ''.join(r'\x%02X' % c for c in sentence) + "'"
                else:
                    src = sentence
                digits = report.message.hex().upper()
                if report.message_type != 'EWSS':
                    digits = digits[:-1]  # 250 bits are 63 digits
                print(f'# src: {src}\n# hex: {digits}\n')

            sys.stdout.flush()
        except AzarashiReadOn as e:
            print(f'{now()} --------------------------------\n'
                  f'# [{type(e).__name__}] {e}\n', file=sys.stderr)
        except EOFError as e:
            print(f'{e}\n', file=sys.stderr)
            stream.close()
            return 0
        except BrokenPipeError:  # whoever read the output has gone, as `| head` does
            # Python flushes the standard streams while it exits, which would raise this again
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
            stream.close()
            return 1
        except Exception as e:
            print(f'{now()} --------------------------------\n'
                  f'# [{type(e).__name__}] {e}\n', file=sys.stderr)
            stream.close()
            return 1


if __name__ == '__main__':
    exit(main())
