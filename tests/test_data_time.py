"""The reception time that the data of a receiver gives."""
import datetime
import functools
import io
import operator
import os
import subprocess
import sys

import pytest

import azarashi
from azarashi.streams import data_time
from ewss import ITALY
from ewss import warning
from qzqsm import ubx
from samples import FRAME

UTC = datetime.UTC
#: a time zone of the computer or its clock has no part in it: the messages were received years ago
RECEIVED = datetime.datetime(2024, 9, 24, 1, 2, 3, tzinfo=UTC)
SENTENCE = azarashi.decode(FRAME, 'ublox').nmea


def rmc(utc, status='A', date=None, talker='GN'):
    date = f'{utc:%d%m%y}' if date is None else date
    return nmea(f'{talker}RMC,{utc:%H%M%S}.00,{status},3539.51,N,13944.72,E,0.01,,{date},,,{status}')


def nmea(body):
    return f'${body}*{functools.reduce(operator.xor, body.encode()):02X}\r\n'.encode()


def pvt(utc, valid=0b111):
    date = utc.year.to_bytes(2, 'little') + bytes((utc.month, utc.day, utc.hour, utc.minute, utc.second, valid))
    return ubx(b'\x01\x07', bytes(4) + date + bytes(80))


def received(*data, msg_format='ublox', **options):
    return azarashi.decode_stream(io.BytesIO(b''.join(data)), msg_format, **options).timestamp


def _keep_time(report, times):
    times.append(report.timestamp)


def is_now(time):
    return abs(datetime.datetime.now(UTC) - time) < datetime.timedelta(minutes=1)


@pytest.mark.parametrize('utc', [RECEIVED, datetime.datetime(2024, 12, 31, 23, 59, 59, tzinfo=UTC), datetime.datetime(2028, 2, 29, tzinfo=UTC)])
def test_the_reception_time_is_that_of_the_data(utc):
    assert received(rmc(utc), FRAME) == received(rmc(utc), SENTENCE.encode(), msg_format='nmea') == utc
    assert received(rmc(utc, status='V'), FRAME) == received(pvt(utc), FRAME) == utc  # without a position too


@pytest.mark.parametrize('inside', [b'\xb5', b'\xb5\x62\x02', b'\xb5\x62\x02\x13\xff\xff'], ids=['1', '3', 'whole header'])
def test_a_timeout_amid_what_looks_like_a_header_keeps_the_time(inside):
    class Port:
        """A port with a read timeout, which every second read runs into."""
        timeout = 0

        def __init__(self, data):
            self.reads = [part for i in range(len(data)) for part in (data[i:i + 1], b'')]

        def read(self, size):
            return self.reads.pop(0)

    date = pvt(RECEIVED)[6:-2]
    port = Port(ubx(b'\x01\x07', date[:24] + inside + date[24 + len(inside):]) + FRAME)
    while True:
        try:
            report = azarashi.decode_stream(port, 'ublox')
        except azarashi.AzarashiTimeoutError:
            continue
        assert report.timestamp == RECEIVED
        break


def test_the_missing_parts_of_a_date_come_from_it():
    # an earthquake early warning of 10 March: seven months before, the computer would take the year for another
    report = azarashi.decode_stream(io.BytesIO(rmc(datetime.datetime(2024, 3, 10, 1, 0, 8, tzinfo=UTC)) + FRAME), 'ublox')
    assert report.report_time == datetime.datetime(2024, 3, 10, 1, 0, tzinfo=UTC)
    report = azarashi.decode_stream(io.StringIO(rmc(datetime.datetime(2021, 3, 10, 1, 0, 8, tzinfo=UTC)).decode() + SENTENCE))
    assert report.report_time == datetime.datetime(2021, 3, 10, 1, 0, tzinfo=UTC)


def test_a_time_that_is_given_comes_first():
    given = datetime.datetime(2023, 1, 1, tzinfo=UTC)
    assert received(rmc(RECEIVED), FRAME, timestamp=given) == given


@pytest.mark.parametrize('data', [
    b'',
    rmc(RECEIVED, date=''),
    rmc(RECEIVED, date='320124'),
    rmc(RECEIVED, date='060180'),  # what a receiver begins with before it knows the date
    rmc(RECEIVED).replace(b'*', b'*0'),
    rmc(RECEIVED)[:20],
    nmea('GNRMC,010203.00,A,3539.51,N'),
    b'$GNRMC,,V,,,,,,,,,,N*4D\r\n',
    pvt(RECEIVED, valid=0b10),
    pvt(RECEIVED, valid=0b01),
    pvt(RECEIVED)[:-1] + b'\x00',
    pvt(datetime.datetime(2015, 1, 1, tzinfo=UTC)),
])
def test_without_a_valid_time_it_is_that_of_the_computer(data):
    assert is_now(received(data, FRAME))
    if data[:1] == b'$':
        assert is_now(received(data + b'\r\n', SENTENCE.encode(), msg_format='nmea'))


@pytest.mark.parametrize('kept', [6, 20, 40, 99])
@pytest.mark.parametrize('report', [pvt, rmc])
def test_a_frame_that_is_cut_off_does_not_hide_the_next_time(report, kept):
    later = RECEIVED + datetime.timedelta(seconds=2)
    cut = pvt(RECEIVED + datetime.timedelta(seconds=1))[:kept]
    assert received(pvt(RECEIVED), cut, report(later), FRAME) == later
    assert received(cut, cut, report(later), FRAME) == later
    if report is rmc:
        assert received(cut.replace(b'\n', b''), rmc(later), SENTENCE.encode(), msg_format='nmea') == later


def test_an_ewss_report_has_it_too():
    frames = warning(first=0, **ITALY)
    utc = datetime.datetime(2026, 12, 1, 9, tzinfo=UTC)
    data = [piece for i, frame in enumerate(frames) for piece in (rmc(utc + datetime.timedelta(seconds=i * 2)), frame)]
    report = azarashi.decode_stream(io.BytesIO(b''.join(data)), 'ublox', message_types='EWSS')
    assert report.timestamp == utc + datetime.timedelta(seconds=14)
    assert report.a6a7_hazard_onset_datetime == datetime.datetime(2026, 12, 1, 11, tzinfo=UTC)


def test_a_replay_gives_the_same_times_every_time():
    data = b''.join(rmc(RECEIVED + datetime.timedelta(seconds=i)) + FRAME for i in range(100))
    for _ in range(2):
        times, stream = [], io.BytesIO(data)
        with pytest.raises(azarashi.AzarashiNoMoreData):
            while True:
                azarashi.decode_stream(stream, 'ublox', callback=_keep_time, callback_args=(times,))
        assert times == [RECEIVED + datetime.timedelta(seconds=i) for i in range(100)]


def test_the_clock_of_the_computer_goes_on_when_the_receiver_falls_silent(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(data_time.time, 'monotonic', lambda: now[0])
    stream = io.BytesIO(rmc(RECEIVED) + FRAME * 3 + rmc(RECEIVED + datetime.timedelta(seconds=70)) + FRAME)
    times = []
    for waited in (0, 5, 60, 10):
        now[0] += waited
        times.append((azarashi.decode_stream(stream, 'ublox').timestamp - RECEIVED).total_seconds())
    assert times == [0, 0, 65, 70]


def test_the_command_goes_by_it(tmp_path):
    path = tmp_path / 'saved.ubx'
    damaged = FRAME[:20] + bytes((FRAME[20] ^ 1,)) + FRAME[21:]
    path.write_bytes(rmc(RECEIVED) + FRAME + rmc(RECEIVED + datetime.timedelta(seconds=1)) + damaged)
    ended = subprocess.run([sys.executable, '-m', 'azarashi', 'ublox', '-f', str(path)], capture_output=True, text=True,
                           encoding='utf-8', env={**os.environ, 'PYTHONIOENCODING': 'utf-8'}, check=True)
    assert ended.stdout.startswith('2024-09-24T01:02:03.000000Z ---') and '2024-09-24T01:02:04.000000Z ---' in ended.stderr


def test_every_byte_can_be_in_a_frame_with_the_time():
    utc = datetime.datetime(2026, 10, 10, 10, 10, 10, tzinfo=UTC)  # 10 is a line feed
    assert received(pvt(utc), FRAME) == utc


def test_much_that_is_no_frame_is_not_kept():
    stream = io.BytesIO(rmc(RECEIVED) + bytes(200_000) + FRAME)
    clock = data_time.data_clocks.get(stream.read1)
    assert azarashi.decode_stream(stream, 'ublox').timestamp == RECEIVED and not clock._passed_over
    stream.write(bytes(200_000))
    stream.seek(-200_000, io.SEEK_END)
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(stream, 'ublox')
    assert len(clock._passed_over) < 2 ** 16


@pytest.mark.parametrize('second', [59, 60])
def test_a_date_far_ahead_is_no_time(second):
    date = (9999).to_bytes(2, 'little') + bytes((12, 31, 23, 59, second, 0b111))
    stream = io.BytesIO(rmc(RECEIVED) + ubx(b'\x01\x07', bytes(4) + date + bytes(80)) + FRAME)
    assert azarashi.decode_stream(stream, 'ublox').timestamp == RECEIVED


def test_a_reset_forgets_it():
    stream = io.BytesIO(rmc(RECEIVED) + FRAME)
    assert azarashi.decode_stream(stream, 'ublox').timestamp == RECEIVED
    azarashi.reset_reading_state(stream, 'ublox')
    stream.seek(len(rmc(RECEIVED)))
    assert is_now(azarashi.decode_stream(stream, 'ublox').timestamp)


def test_duplicates_expire_by_it():
    data = b''.join(rmc(RECEIVED + datetime.timedelta(seconds=i)) + FRAME for i in (0, 10, 3500, 7200))
    times, stream = [], io.BytesIO(data)
    with pytest.raises(azarashi.AzarashiNoMoreData):
        while True:
            azarashi.decode_stream(stream, 'ublox', callback=_keep_time, callback_args=(times,), unique=3600)
    assert times == [RECEIVED, RECEIVED + datetime.timedelta(seconds=7200)]
