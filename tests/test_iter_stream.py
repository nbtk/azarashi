"""iter_stream(): what it gives, passes over, raises and goes on after."""
import gzip
import io
import itertools
import logging
import os
import pathlib
import random
import subprocess
import sys
import threading
import time
import warnings
import zipfile
from datetime import UTC, datetime

import pytest
import serial

import azarashi
from azarashi.reports import dcx
from ewss import ITALY
from ewss import timed
from ewss import warning
from qzqsm import jma
from qzqsm import sfrbx
from samples import EEW
from samples import L_ALERT

ROOT = pathlib.Path(__file__).resolve().parent
RECORDING = gzip.decompress((ROOT / 'ublox_260924.ubx.gz').read_bytes())
BAD = EEW[:-2] + '00'  # the checksum
UNSUPPORTED = b'\xb5\x62' + bytes(20)
RECEIVED = datetime(2026, 9, 24, 3, tzinfo=UTC)
LINES = f'{EEW}\r\n{BAD}\r\n{L_ALERT}\r\n'.encode()

needs_pty = pytest.mark.skipif(not hasattr(os, 'openpty'), reason='there is no pseudo terminal')


def _by_decode_stream(stream, msg_format, **options):
    """The reports and the errors that a loop of decode_stream() gives, as texts."""
    reports, errors = [], []
    while True:
        try:
            reports.append(azarashi.decode_stream(stream, msg_format, **options))
        except azarashi.AzarashiReadOn as e:
            errors.append(f'{type(e).__name__} {e}')
        except EOFError:
            return [(str(r), r.timestamp) for r in reports], errors


def _by_iter_stream(stream, msg_format, **options):
    errors = []
    reports = list(azarashi.iter_stream(stream, msg_format, on_error=lambda e: errors.append(f'{type(e).__name__} {e}'), **options))
    return [(str(r), r.timestamp) for r in reports], errors


# the same as decode_stream()

@pytest.mark.parametrize('options', [{}, {'unique': True}, {'unique': 5}, {'message_types': 'DCR'},
                                     {'message_types': ('DCX', 'EWSS')}, {'unique': True, 'message_types': ['DCR']}], ids=str)
@pytest.mark.parametrize('seed', [None, 1, 2])
def test_a_recording_gives_what_decode_stream_gives(options, seed):
    start = 0 if seed is None else 150_000 * seed
    data = bytearray(RECORDING[start:start + 150_000])
    if seed is not None:
        damage = random.Random(seed)
        for at in damage.sample(range(len(data)), 300):
            data[at] ^= 1 << damage.randrange(8)
        del data[1000:1003], data[90_000:90_500]
    options = {**options, 'timestamp': RECEIVED}  # the recording has no time
    reports, errors = _by_iter_stream(io.BytesIO(data), 'ublox', **options)
    assert (reports, errors) == _by_decode_stream(io.BytesIO(data), 'ublox', **options)
    assert reports


@pytest.mark.parametrize('msg_format, data', [
    ('nmea', LINES),
    ('nmea', LINES.decode()),
    ('hex', '\n'.join(s.split(',')[2].split('*')[0] for s in (EEW, L_ALERT)) + '\nnonsense\n'),
    ('ublox', b'noise' + sfrbx(EEW) + UNSUPPORTED + sfrbx(L_ALERT)),
    ('ublox', timed(warning(**ITALY)) + sfrbx(EEW)),
], ids=['nmea', 'nmea text', 'hex', 'ublox', 'ewss'])
def test_every_format_gives_what_decode_stream_gives(msg_format, data):
    open_ = io.StringIO if isinstance(data, str) else io.BytesIO
    options = {} if isinstance(data, bytes) and b'RMC' in data else {'timestamp': RECEIVED}
    reports, errors = _by_iter_stream(open_(data), msg_format, **options)
    assert (reports, errors) == _by_decode_stream(open_(data), msg_format, **options)
    assert reports


def test_ewss_is_given_unless_other_kinds_are_named():
    data = timed(warning(**ITALY)) + sfrbx(EEW)
    assert {r.message_type for r in azarashi.iter_stream(io.BytesIO(data), 'ublox')} == {'EWSS', 'DCR'}
    assert {r.message_type for r in azarashi.iter_stream(io.BytesIO(data), 'ublox', message_types='EWSS')} == {'EWSS'}


def test_the_format_is_nmea_by_default():
    assert [r.message_type for r in azarashi.iter_stream(io.BytesIO(LINES), on_error=lambda e: None)] == ['DCR', 'DCX']


def test_a_given_time_is_that_of_every_report():
    received = datetime(2020, 1, 2, tzinfo=UTC)
    assert {r.timestamp for r in azarashi.iter_stream(io.StringIO(f'{EEW}\n{L_ALERT}\n'), timestamp=received)} == {received}


# reports come as they are received

def test_a_report_is_given_before_more_is_read():
    class Lines:
        reads = 0

        def readline(self):
            self.reads += 1
            return f'{EEW}\n' if self.reads < 50 else ''

    stream = Lines()
    reports = azarashi.iter_stream(stream)
    assert stream.reads == 0  # making it reads nothing
    next(reports)
    assert stream.reads == 1
    next(reports)
    assert stream.reads == 2
    assert iter(reports) is reports


def test_leaving_the_loop_loses_nothing():
    stream = io.BytesIO(sfrbx(EEW) + sfrbx(L_ALERT) + sfrbx(EEW))
    for report in azarashi.iter_stream(stream, 'ublox'):
        assert report.message_type == 'DCR'
        break
    assert azarashi.decode_stream(stream, 'ublox').message_type == 'DCX'  # the two can be mixed
    assert [r.message_type for r in azarashi.iter_stream(stream, 'ublox')] == ['DCR']


# damaged messages

def test_a_damaged_message_is_logged_and_passed_over(caplog):
    with caplog.at_level(logging.DEBUG):
        reports = list(azarashi.iter_stream(io.BytesIO(LINES)))
    assert [r.message_type for r in reports] == ['DCR', 'DCX']
    assert [(r.name, r.levelname) for r in caplog.records] == [('azarashi', 'WARNING')]
    assert caplog.records[0].getMessage().startswith('[AzarashiInvalidMessageError] Checksum Mismatch')


def test_a_program_that_sets_up_no_logging_sees_the_warning():
    program = f'import azarashi, io\nfor r in azarashi.iter_stream(io.BytesIO({LINES!r})): print(r.message_type)'
    run = subprocess.run([sys.executable, '-c', program], capture_output=True, text=True, check=True, cwd=ROOT.parent)
    assert run.stdout.split() == ['DCR', 'DCX']
    assert run.stderr.startswith('[AzarashiInvalidMessageError] Checksum Mismatch') and 'Traceback' not in run.stderr


def test_on_error_takes_the_place_of_the_log(caplog):
    errors = []
    list(azarashi.iter_stream(io.BytesIO(LINES), on_error=errors.append))
    assert [type(e) for e in errors] == [azarashi.AzarashiInvalidMessageError] and str(errors[0]).endswith(BAD)
    assert caplog.records == []


def test_an_exception_of_on_error_reaches_the_caller_and_the_iterator_goes_on():
    def on_error(error):
        raise error

    reports = azarashi.iter_stream(io.BytesIO(LINES), on_error=on_error)
    assert next(reports).message_type == 'DCR'
    with pytest.raises(azarashi.AzarashiInvalidMessageError):
        next(reports)
    assert next(reports).message_type == 'DCX'


def test_exceptions_of_the_loop_reach_the_caller_as_they_are():
    for mine in (OSError('mine'), EOFError('mine'), azarashi.AzarashiTimeoutError('mine'), StopIteration('mine')):
        with pytest.raises(type(mine)) as raised:
            for _ in azarashi.iter_stream(io.BytesIO(LINES)):
                raise mine
        assert raised.value is mine


def test_a_failure_of_the_loop_is_told_from_a_device_that_is_gone():
    # both are an OSError, and only the second is cured by opening the stream again
    with pytest.raises(OSError) as raised:
        for _ in azarashi.iter_stream(io.BytesIO(LINES)):
            open('/there/is/no/such/folder/report.txt')
    assert not isinstance(raised.value, azarashi.AzarashiException)


def test_a_message_of_a_later_version_goes_to_on_error():
    errors = []
    lines = io.StringIO(f'{jma(1, version=9)}\n{EEW}\n')
    assert [r.message_type for r in azarashi.iter_stream(lines, on_error=errors.append)] == ['DCR']
    assert [e.message for e in errors] == ['Unsupported JMA-DC Report Version: 9']


# the end

def test_it_stays_at_its_end():
    stream = io.BytesIO(LINES)
    reports = azarashi.iter_stream(stream, on_error=lambda e: None)
    assert len(list(reports)) == 2
    stream.seek(0)
    assert list(reports) == []  # as an iterator has to
    assert next(reports, None) is None
    assert len(list(azarashi.iter_stream(stream, on_error=lambda e: None))) == 2


@pytest.mark.parametrize('msg_format', ['nmea', 'hex', 'ublox', 'l1s'])
def test_an_empty_stream_gives_nothing(msg_format):
    assert list(azarashi.iter_stream(io.BytesIO(), msg_format)) == []


# timeouts

class _Pausing:
    """A port whose reads time out between the parts of the data, and which is gone after them."""
    timeout = 0.01

    def __init__(self, *parts):
        self._parts = list(parts)
        self.timeouts = 0

    def read(self, size=1):
        if not self._parts:
            raise serial.SerialException('gone')
        if self._parts[0] == b'':
            self.timeouts += 1
            self._parts.pop(0)
            return b''
        data, self._parts[0] = self._parts[0][:size], self._parts[0][size:]
        if not self._parts[0]:
            self._parts.pop(0)
        return data

    def readline(self):
        line = bytearray()
        while not line.endswith(b'\n') and (byte := self.read(1)):
            line += byte
        return bytes(line)


@pytest.mark.parametrize('msg_format, message', [('ublox', sfrbx(EEW)), ('nmea', f'{EEW}\r\n'.encode())])
@pytest.mark.parametrize('cut', [1, 30, 44])
def test_a_read_that_times_out_amid_a_message_does_not_end_it(msg_format, message, cut):
    port = _Pausing(b'', message[:cut], b'', b'', message[cut:], b'')
    errors = []
    reports = azarashi.iter_stream(port, msg_format, on_error=errors.append)
    assert next(reports) == azarashi.decode(EEW)
    with pytest.raises(azarashi.AzarashiDisconnectedError):
        next(reports)
    assert port.timeouts == 4 and errors == []


# the device

def test_a_device_that_is_gone_raises_and_the_iterator_goes_on_when_it_is_back():
    class Device:
        frames = sfrbx(EEW)

        def read(self, size):
            if not self.frames:
                raise OSError('unplugged')
            data, self.frames = self.frames[:size], self.frames[size:]
            return data

    device = Device()
    reports = azarashi.iter_stream(device, 'ublox', unique=True)
    assert next(reports).message_type == 'DCR'
    for _ in range(3):  # never an end, which would look like the end of a file
        with pytest.raises(OSError) as raised:
            next(reports)
        assert type(raised.value) is azarashi.AzarashiDisconnectedError
    device.frames = sfrbx(EEW) + sfrbx(L_ALERT)
    assert next(reports).message_type == 'DCX'  # the same object remembers what has come
    device.frames = sfrbx(EEW) + sfrbx(L_ALERT)
    with pytest.raises(OSError):
        next(azarashi.iter_stream(device, 'ublox', unique=True))  # and another iterator over it does too


def test_a_closed_stream_raises():
    stream = io.BytesIO(LINES)
    reports = azarashi.iter_stream(stream)
    next(reports)
    stream.close()
    with pytest.raises(azarashi.AzarashiStreamClosedError):
        next(reports)


@needs_pty
@pytest.mark.parametrize('msg_format', ['nmea', 'ublox'])
def test_a_serial_port(msg_format):
    master, slave = os.openpty()
    message, other = ((sfrbx(EEW), sfrbx(L_ALERT)) if msg_format == 'ublox' else
                      (f'{EEW}\r\n'.encode(), f'{L_ALERT}\r\n'.encode()))
    given = []
    try:
        with serial.Serial(os.ttyname(slave), timeout=0.05) as port:
            def write():
                for part in (message[:20], message[20:], message, other):
                    time.sleep(0.12)
                    os.write(master, part)

            writer = threading.Thread(target=write)
            writer.start()
            for report in azarashi.iter_stream(port, msg_format, unique=True):
                given.append(report.message_type)
                if report.message_type == 'DCX':
                    break
            writer.join()
    finally:
        os.close(master)
        os.close(slave)
    assert given == ['DCR', 'DCX']


@needs_pty
def test_a_port_closed_by_another_thread_ends_the_loop_with_an_exception():
    master, slave = os.openpty()
    try:
        port = serial.Serial(os.ttyname(slave))
        timer = threading.Timer(0.2, port.close)
        timer.start()
        with pytest.raises(azarashi.AzarashiStreamClosedError):
            for _ in azarashi.iter_stream(port, 'ublox'):
                pass
        timer.join()
    finally:
        os.close(master)
        os.close(slave)


# unique

def test_unique_counts_a_report_as_received_when_it_is_given():
    stream = io.StringIO(f'{EEW}\n{EEW}\n{L_ALERT}\n')
    with pytest.raises(RuntimeError):
        for _ in azarashi.iter_stream(stream, unique=True):
            raise RuntimeError('the program could not handle it')
    assert [r.message_type for r in azarashi.iter_stream(stream, unique=True)] == ['DCX']


def test_threads_can_share_an_iterator():
    count = 400
    reports = azarashi.iter_stream(io.BytesIO(sfrbx(EEW) * count), 'ublox')
    given = []
    threads = [threading.Thread(target=lambda: given.extend(reports)) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert len(given) == count


# the call

@pytest.mark.parametrize('arguments, error', [
    ({'msg_format': 'rtcm'}, azarashi.AzarashiUnsupportedFormatError),
    ({'msg_format': 'net'}, azarashi.AzarashiUnsupportedFormatError),
    ({'msg_format': 0}, azarashi.AzarashiArgumentTypeError),
    ({'unique': 'yes'}, azarashi.AzarashiArgumentTypeError),
    ({'timestamp': 'now'}, azarashi.AzarashiArgumentTypeError),
    ({'message_types': 'DRC'}, azarashi.AzarashiUnsupportedFormatError),
    ({'message_types': ()}, azarashi.AzarashiUnsupportedFormatError),
    ({'message_types': iter(['DCR'])}, azarashi.AzarashiArgumentTypeError),
    ({'msg_format': 'l1s', 'message_types': 'EWSS'}, azarashi.AzarashiUnsupportedFormatError),
    ({'msg_format': 'l1s', 'timestamp': datetime.now()}, azarashi.AzarashiUnsupportedFormatError),
    ({'on_error': 'log'}, azarashi.AzarashiArgumentTypeError),
], ids=str)
def test_a_wrong_call_is_refused_at_once(arguments, error):
    with pytest.raises(error):
        azarashi.iter_stream(io.BytesIO(LINES), **arguments)  # before a report is asked for


def test_a_stream_without_its_reader_is_refused_at_once():
    with pytest.raises(azarashi.AzarashiArgumentTypeError):
        azarashi.iter_stream(object(), 'ublox')


def test_a_stream_that_gives_the_wrong_kind_ends_the_loop_with_an_exception():
    with pytest.raises(azarashi.AzarashiArgumentTypeError):
        list(azarashi.iter_stream(io.StringIO('text'), 'ublox'))


def test_the_chosen_kinds_are_kept_when_the_list_changes():
    kinds = ['DCR']
    reports = azarashi.iter_stream(io.StringIO(f'{EEW}\n{L_ALERT}\n{EEW}\n'), message_types=kinds)
    kinds.append('DCX')
    assert [r.message_type for r in reports] == ['DCR', 'DCR']


def test_it_gives_no_warning_of_its_own():
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        assert len(list(azarashi.iter_stream(io.BytesIO(RECORDING[:100_000]), 'ublox'))) > 10


def test_null_messages_are_given_too():
    reports = azarashi.iter_stream(io.BytesIO(RECORDING), 'ublox')
    assert any(isinstance(report, dcx.NullMsg) for report in itertools.islice(reports, 500))


# what the reading must not lose or use up

@needs_pty
@pytest.mark.parametrize('timeout', [0, 0.001])
def test_a_port_that_does_not_wait_does_not_use_up_the_cpu(timeout):
    import tty
    master, slave = os.openpty()
    tty.setraw(slave)
    reports = []
    with serial.Serial(os.ttyname(slave), timeout=timeout) as port:
        def read():
            for report in azarashi.iter_stream(port, 'ublox'):
                reports.append(report)
                return
        thread = threading.Thread(target=read, daemon=True)
        used = time.process_time()
        thread.start()
        time.sleep(1)
        used = time.process_time() - used
        os.write(master, sfrbx(EEW))
        thread.join(5)
    os.close(master)
    os.close(slave)
    assert reports == [azarashi.decode(EEW)]
    assert used < 0.5


NOISY = f'{EEW}\n'.encode() + b'$GNG\xff\xfeA\n' + f'{L_ALERT}\n'.encode()


def _types(stream, msg_format='nmea', **options):
    return [report.message_type for report in azarashi.iter_stream(stream, msg_format, **options)]


def test_line_noise_in_a_text_stream_loses_no_message(tmp_path):
    path = tmp_path / 'messages.log'
    path.write_bytes(NOISY)
    with open(path, encoding='utf-8') as f:
        assert _types(f) == ['DCR', 'DCX']
    with open(path, encoding='utf-8') as f:
        assert azarashi.decode_stream(f).message_type == 'DCR'
        assert azarashi.decode_stream(f).message_type == 'DCX'


def test_a_text_stream_keeps_its_encoding_and_what_the_program_has_read(tmp_path):
    path = tmp_path / 'messages.log'
    path.write_text(f'title\n{EEW}\n{L_ALERT}\n', encoding='utf-16')
    with open(path, encoding='utf-16') as f:
        assert _types(f) == ['DCR', 'DCX']
    with open(path, encoding='utf-16') as f:
        assert f.readline() == 'title\n'
        assert _types(f) == ['DCR', 'DCX'] and f.errors == 'strict'


class _Interrupted(io.RawIOBase):
    """A stream whose read raises once, when it comes to a place in the data."""

    def __init__(self, data, at, error):
        self._data, self._at, self._error = io.BytesIO(data), at, error

    def readable(self):
        return True

    def read(self, size=-1):
        if self._error is not None and self._data.tell() == self._at:
            error, self._error = self._error, None
            raise error
        return self._data.read(size)


@pytest.mark.parametrize('error', [KeyboardInterrupt, RuntimeError])
@pytest.mark.parametrize('at', range(len(sfrbx(EEW))))
def test_an_exception_while_a_frame_is_read_loses_nothing(at, error):
    stream, kinds = _Interrupted(sfrbx(EEW) + sfrbx(L_ALERT), at, error()), []
    with pytest.raises(error):
        for report in azarashi.iter_stream(stream, 'ublox'):
            kinds.append(report.message_type)
    assert kinds + _types(stream, 'ublox') == ['DCR', 'DCX']


@pytest.mark.parametrize('msg_format, data', [('ublox', sfrbx(EEW) + sfrbx(L_ALERT)), ('nmea', f'{EEW}\n{L_ALERT}\n'.encode())])
def test_a_file_in_a_zip_archive_is_read(tmp_path, msg_format, data):
    with zipfile.ZipFile(tmp_path / 'recordings.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('recording', data)
    with zipfile.ZipFile(tmp_path / 'recordings.zip') as archive, archive.open('recording') as f:
        assert _types(f, msg_format) == ['DCR', 'DCX']
