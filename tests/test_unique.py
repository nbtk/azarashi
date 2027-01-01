"""decode_stream(unique=...) deduplication behaviour.

unique=True  -> the same as a day
unique=False -> no deduplication
unique=<sec> -> re-report a duplicate last seen more than <sec> seconds ago
"""
import datetime
import functools
import io
import operator
import queue
import threading

import pytest

import azarashi
from azarashi import api as DI

J_ALERT = '$QZQSM,57,C6B0840DE3E21171208800000000000000000FE00000000000000000B8C7F50*72'
MSG = '$QZQSM,55,C6AF89A820000324000050400548C5E2C000000003DFF8001C00001185443FC*05\n'


def _run(stream, unique):
    calls = []
    try:
        azarashi.decode_stream(stream, 'nmea', callback=calls.append,
                               unique=unique)
    except EOFError:
        pass
    return len(calls)


def _seeded_stale(seconds_old):
    """Deliver the first copy through the public API at an earlier reception time."""
    received = datetime.datetime.now(datetime.UTC) - datetime.timedelta(seconds=seconds_old)
    stream = io.StringIO(MSG * 2)
    azarashi.decode_stream(stream, unique=True, timestamp=received)
    return stream


def test_unique_false_no_dedup():
    DI.caches.clear()
    assert _run(io.StringIO(MSG + MSG), False) == 2


def test_unique_true_suppresses_duplicates():
    DI.caches.clear()
    assert _run(io.StringIO(MSG + MSG), True) == 1


def test_unique_true_is_a_day_since_the_last_copy():
    assert _run(_seeded_stale(24 * 3600 - 60), True) == 0
    assert _run(_seeded_stale(24 * 3600 + 60), True) == 1


def _at(*times):
    """A J-Alert, which has a day of the week and no date, received at these times."""
    def rmc(time):
        body = f'GNRMC,{time:%H%M%S}.00,A,3539.0,N,13945.0,E,0.0,,{time:%d%m%y},,,A'
        return f'${body}*{functools.reduce(operator.xor, body.encode()):02X}'

    return io.StringIO(''.join(f'{rmc(time)}\r\n{J_ALERT}\r\n' for time in times))


def test_the_same_warning_a_week_later_is_news():
    first = datetime.datetime(2026, 9, 14, 2, 24)
    ten_minutes = datetime.timedelta(minutes=10)
    on_the_air = [first + ten_minutes * i for i in range(6 * 24 * 5)]  # for five days
    assert _run(_at(*on_the_air), True) == 1
    assert _run(_at(*on_the_air[:100], *on_the_air[160:]), True) == 1  # ten hours were missed
    onsets = []
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(_at(first, first + datetime.timedelta(days=7)), unique=True,
                               callback=lambda report: onsets.append(report.a6a7_hazard_onset_datetime.day))
    assert onsets == [17, 24]


def test_a_wrong_time_ahead_does_not_hide_the_copies_after_it():
    first = datetime.datetime(2026, 9, 14, 2, 24)
    assert _run(_at(datetime.datetime(2045, 9, 14), first, first + datetime.timedelta(minutes=10)), True) == 2


def test_unique_seconds_expiry():
    assert _run(_seeded_stale(2.0), 1) == 1        # 2s old, threshold 1s -> re-fire
    assert _run(_seeded_stale(0.5), 1) == 0        # 0.5s old, threshold 1s -> suppress


def test_unique_accepts_float():
    assert _run(_seeded_stale(2.0), 1.5) == 1
    assert _run(_seeded_stale(1.0), 1.5) == 0


def test_unique_zero_and_negative_disable_dedup():
    DI.caches.clear()
    assert _run(io.StringIO(MSG + MSG), 0) == 2
    DI.caches.clear()
    assert _run(io.StringIO(MSG + MSG), -5) == 2


@pytest.mark.parametrize('offsets, delivered', [
    ([0, 30, 60, 120, 181], [0, 181]),  # every suppressed copy refreshes the last reception
    ([0, 0, 0], [0]),  # a fixed replay timestamp does not expire
    ([0, -10, 20, 81], [0, 81]),  # reception time, even when the clock moves backwards
])
def test_unique_seconds_uses_the_last_reception_time(monkeypatch, offsets, delivered):
    start = datetime.datetime(2026, 3, 10, tzinfo=datetime.UTC)
    times = iter(start + datetime.timedelta(seconds=offset) for offset in offsets)
    decode = DI._decode  # what decode_stream() decodes each message with

    def at_reception(msg, msg_format, timestamp):
        return decode(msg, msg_format, timestamp=next(times))

    monkeypatch.setattr(DI, '_decode', at_reception)
    reports = []
    with pytest.raises(azarashi.AzarashiStopReading):
        azarashi.decode_stream(io.StringIO(MSG * len(offsets)), unique=60, callback=reports.append)
    assert [(report.timestamp - start).total_seconds() for report in reports] == delivered


def test_mutating_a_delivered_report_does_not_change_duplicate_history():
    stream = io.StringIO(MSG * 2)
    report = azarashi.decode_stream(stream, unique=True)
    report.raw = b'edited'
    report.timestamp += datetime.timedelta(days=1)
    with pytest.raises(EOFError):
        azarashi.decode_stream(stream, unique=True)


def test_callback_mutation_does_not_change_reception_time_or_reservation(monkeypatch):
    start = datetime.datetime(2026, 9, 21, tzinfo=datetime.UTC)
    times = iter([start, start + datetime.timedelta(seconds=61), start + datetime.timedelta(seconds=62)])
    decode = DI._decode
    monkeypatch.setattr(DI, '_decode', lambda msg, msg_format, timestamp: decode(msg, msg_format, next(times)))
    seen = []

    def callback(report):
        seen.append(report)
        report.raw = b'edited'
        report.timestamp += datetime.timedelta(days=1)

    with pytest.raises(EOFError):
        azarashi.decode_stream(io.StringIO(MSG * 3), unique=60, callback=callback)
    assert len(seen) == 2


def test_mutating_failed_callback_does_not_leave_a_reservation():
    stream = io.StringIO(MSG * 2)

    def fail(report):
        report.raw = b'edited'
        raise ValueError('delivery failed')

    with pytest.raises(ValueError, match='delivery failed'):
        azarashi.decode_stream(stream, unique=True, callback=fail)
    assert azarashi.decode_stream(stream, unique=True) == azarashi.decode(MSG.strip())


def test_history_does_not_keep_the_delivered_report_alive():
    import gc
    import weakref

    stream = io.StringIO(MSG)
    report = azarashi.decode_stream(stream, unique=True)
    ref = weakref.ref(report)
    del report
    gc.collect()
    assert ref() is None


def test_callback_mutation_keeps_inflight_suppression():
    stream = io.StringIO(MSG * 2)
    entered, release = threading.Event(), threading.Event()
    errors, completed = [], []

    def callback(report):
        report.raw = b'edited'
        entered.set()
        completed.append(release.wait(5))

    def deliver():
        try:
            azarashi.decode_stream(stream, unique=True, callback=callback)
        except EOFError:
            pass
        except BaseException as error:
            errors.append(error)

    thread = threading.Thread(target=deliver)
    thread.start()
    try:
        assert entered.wait(5)
        with pytest.raises(EOFError):
            azarashi.decode_stream(stream, unique=True)
    finally:
        release.set()
        thread.join(5)
    assert not thread.is_alive() and errors == [] and completed == [True]


def test_a_delivery_that_failed_is_over_while_another_thread_waits_for_data():
    lines, waiting, failed = queue.Queue(), threading.Event(), threading.Event()
    delivered = []

    class Stream:
        def readline(self):
            waiting.set()
            return lines.get(timeout=10)

    stream = Stream()

    def fail(report):
        waiting.clear()
        other.start()
        assert waiting.wait(5)  # the other thread has the lock of the stream now
        raise OSError('cannot be delivered')

    def read_first():
        with pytest.raises(OSError, match='cannot be delivered'):
            azarashi.decode_stream(stream, unique=True, callback=fail)
        failed.set()

    def read_on():
        with pytest.raises(EOFError):
            azarashi.decode_stream(stream, unique=True, callback=delivered.append)

    first, other = threading.Thread(target=read_first), threading.Thread(target=read_on)
    lines.put(MSG)
    first.start()
    try:
        assert failed.wait(5)  # it does not wait for the next data
        lines.put(MSG)
    finally:
        lines.put('')
        first.join(5)
        other.join(5)
    assert delivered == [azarashi.decode(MSG)]


def test_report_reference_to_its_stream_does_not_leak_through_history():
    import gc
    import weakref

    stream = io.StringIO(MSG)
    report = azarashi.decode_stream(stream, unique=True)
    report.application_stream = stream
    ref = weakref.ref(stream)
    del report, stream
    gc.collect()
    assert ref() is None


def test_a_message_in_delivery_stays_so_when_another_is_delivered():
    history = DI.History(io.StringIO(), True)  # of a stream that several threads read
    first, second = azarashi.decode(MSG), azarashi.decode(J_ALERT)
    assert history.begin(first, first.timestamp)
    history.end(history.begin(second, second.timestamp), second.timestamp)
    assert not history.begin(first, first.timestamp)
