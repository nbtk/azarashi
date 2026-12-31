"""Page assembly of Nankai Trough earthquake information."""
import copy
import datetime
import gzip
import io
import os
import pathlib
import pickle
import re
import sys
import threading
import types

import pytest

import azarashi
from azarashi import api
from azarashi.reports import dcr
from azarashi.reports.dcr import NankaiTroughEarthquake as Nankai
from qzqsm import sfrbx
from qzqsm import ubx
from qzqsm import with_fields
from samples import EEW
from samples import FRAME
from samples import L_ALERT

TESTS = os.path.dirname(os.path.realpath(__file__))
LOG = os.path.join(TESTS, 'qzqsm_260924.log')
RECORDING = os.path.join(TESTS, 'ublox_260924.ubx.gz')  # the same announcement from two satellites
REPORT_MINUTE = (35, 6)
PAGE_NUMBER = (201, 6)
TOTAL_PAGE = (207, 6)
TEXT_BYTES = [(57 + i * 8, 8) for i in range(18)]


@pytest.fixture(autouse=True)
def fresh_assembly(monkeypatch):
    monkeypatch.setattr(Nankai, '_announcements', {})


def _field(sentence, pos, size):
    bits = int(sentence.split(',')[2].split('*')[0], 16) >> 2  # 250-bit message
    return bits >> (250 - pos - size) & ((1 << size) - 1)


def _announcement_a():
    """page number -> sentence of the 27-page announcement in the log (issued at 01:35 UTC)"""
    pages = {}
    with open(LOG, encoding='utf-8') as f:
        for line in f:
            if line.startswith('$QZQSM') and _field(line, 17, 4) == 4:  # disaster category: Nankai Trough
                pages.setdefault(_field(line, *PAGE_NUMBER), line.strip())
    assert sorted(pages) == list(range(1, 28))
    return pages


def _announcement_b():
    """A later announcement (01:40 UTC) with the same layout and a text of 'B's."""
    pages = {}
    for page, sentence in _announcement_a().items():
        text = [(pos, size, ord('B')) for pos, size in TEXT_BYTES]
        pages[page] = with_fields(sentence, [(*REPORT_MINUTE, 40), *text])
    return pages


def test_pages_are_assembled():
    report = None
    for page, sentence in _announcement_a().items():
        report = azarashi.decode(sentence)
        assert report.completed is (page == 27)
    text = report.extract_text_information()
    assert text.startswith('南海トラフ沿いのプレート境界で')
    assert text.endswith('防災対応をとってください。')  # without the 0s after the last character


def test_duplicate_pages_from_several_satellites():
    reports = []
    with gzip.open(RECORDING) as f, pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(f, 'ublox', callback=reports.append)
    nankai = [r for r in reports if isinstance(r, Nankai)]
    assert len(nankai) == 386 and {r.satellite_prn for r in nankai} == {185, 189}
    assert nankai[-1].completed is True
    assert nankai[-1].extract_text_information().startswith('南海トラフ沿いのプレート境界で')


def test_pages_of_different_announcements_are_not_mixed():
    a, b = _announcement_a(), _announcement_b()
    for page in range(1, 11):  # announcement A: pages 1-10
        azarashi.decode(a[page])
    for page in range(11, 28):  # announcement B: pages 1-10 were missed
        report = azarashi.decode(b[page])
    assert report.completed is False
    assert report.extract_text_information() == '受信中 (27) [17/27]'


def test_issue_and_cancellation_pages_have_separate_keys_and_are_not_assembled_together():
    pages = _announcement_a()
    for page in range(1, 27):
        issued = azarashi.decode(with_fields(pages[page], [(41, 2, 0)]))
    issue_key = issued.to_json_dict()['series']['key']
    cancelled = azarashi.decode(with_fields(pages[27], [(41, 2, 2)]))
    cancellation = cancelled.to_json_dict()['series']
    assert cancellation['lifecycle'] == 'cancellation' and cancellation['key'] != issue_key
    assert cancelled.completed is False and [set(pages) for pages in Nankai._announcements.values()] == [set(range(1, 27)), {27}]
    assert cancelled.extract_text_information() == '受信中 (27) [1/27]'


def test_newer_announcement_is_assembled_beside_a_partial_one():
    a, b = _announcement_a(), _announcement_b()
    for page in range(1, 11):
        azarashi.decode(a[page])
    for page in range(1, 28):
        report = azarashi.decode(b[page])
    assert report.completed is True
    assert report.extract_text_information() == 'B' * 18 * 27


def test_an_older_announcement_is_read_after_a_newer_one():
    # as a recording is, by a program that has received something since
    a, b = _announcement_a(), _announcement_b()
    newer = [azarashi.decode(b[page]) for page in b]
    older = [azarashi.decode(a[page]) for page in a]
    assert all(report.completed for report in newer + older)
    assert older[0].extract_text_information().startswith('南海トラフ沿いのプレート境界で')
    assert newer[0].extract_text_information() == 'B' * 18 * 27


@pytest.mark.parametrize('lag', [0, 1, 3, 10])
def test_two_receivers_make_up_for_the_pages_each_of_them_misses(lag):
    # the second gives the last page of the older announcement when the first has begun the newer one
    a, b = _announcement_a(), _announcement_b()
    pages = [*a.items(), *b.items()]
    whole = set()
    for i in range(len(pages) + lag):
        for missed, position in ((27, i), (1, i - lag)):
            if 0 <= position < len(pages) and pages[position][0] != missed:
                report = azarashi.decode(pages[position][1])
                if report.completed:
                    whole.add(report.extract_text_information()[:4])
    assert whole == {'南海トラ', 'BBBB'}


def test_streams_read_at_the_same_time_share_the_pages():
    a, b = _announcement_a(), _announcement_b()
    received, errors = [], []

    def receive(missed):
        stream = io.StringIO(''.join(f'{pages[page]}\n' for pages in (a, b) for page in pages if page not in missed))
        try:
            while True:
                azarashi.decode_stream(stream, callback=received.append)
        except azarashi.AzarashiNoMoreData:
            pass
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=receive, args=(range(start, 28, 3),)) for start in (1, 2, 3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    # a stream that is ahead of the others is told of a text once more when they have completed it
    assert errors == [] and len({id(report) for report in received}) == 3 * 2 * 18 and all(report.completed for report in received)
    assert {report.extract_text_information()[:4] for report in received} == {'南海トラ', 'BBBB'}


def test_the_documented_example_reads_several_receivers(monkeypatch, capsys):
    # one of them misses the last page and the other the first two; both give the same alert of another kind
    document = pathlib.Path(TESTS, '..', 'docs', 'api.md').read_text(encoding='utf-8')
    example, = re.findall(r'### Several Receivers.*?```python\n(.*?)```', document, re.S)
    frames = {page: sfrbx(sentence) for page, sentence in _announcement_a().items()}
    sent = {'/dev/ttyUSB0': [FRAME, FRAME, *(frames[page] for page in range(1, 27))],
            '/dev/ttyUSB1': [*(frames[page] for page in range(3, 28)), FRAME]}
    serial = types.ModuleType('serial')
    serial.Serial = lambda path, baudrate: io.BytesIO(b''.join(sent[path]))
    monkeypatch.setitem(sys.modules, 'serial', serial)
    running = threading.enumerate()
    exec(compile(example, 'Several Receivers', 'exec'), {'__name__': '__main__'})
    for thread in threading.enumerate():
        if thread not in running:
            thread.join(60)
    printed, noted = capsys.readouterr()
    assert (printed.count('緊急地震速報\n'), printed.count('南海トラフ地震に関連する情報が')) == (1, 27)
    assert printed.count('防災対応をとってください。') >= 1  # the whole text, which neither received
    assert sorted(noted.split()[1] for noted in noted.splitlines()) == ['/dev/ttyUSB0', '/dev/ttyUSB1']


@pytest.mark.parametrize('unique, again', [(False, [True] * 53), (True, [True]), (3600, [True])])
def test_a_stream_is_told_of_a_text_that_another_completed(unique, again):
    # each stream has a callback of its own, and the first never receives the last page
    a = _announcement_a()
    first, last = [], []
    stream = io.StringIO(''.join(f'{a[page]}\n' for _ in range(3) for page in range(1, 27)))
    for _ in range(26):
        first.append(azarashi.decode_stream(stream, unique=unique).completed)
    last.append(azarashi.decode_stream(io.StringIO(a[27] + '\n'), unique=unique).completed)
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(stream, callback=lambda report: first.append(report.completed), unique=unique)
    assert last == [True] and first == [False] * 26 + again


def test_unique_passes_every_page_of_a_stream_whatever_another_has_received():
    a = _announcement_a()
    for sentence in a.values():
        azarashi.decode(sentence)
    received = []
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(io.StringIO('\n'.join([*a.values(), *a.values()]) + '\n'), callback=received.append, unique=True)
    assert [report.page_number for report in received] == list(a)


def test_the_pages_of_the_latest_announcements_are_kept():
    a = _announcement_a()
    minutes = range(dcr._ANNOUNCEMENTS_KEPT + 1)
    first = [azarashi.decode(with_fields(a[1], [(*REPORT_MINUTE, minute)])) for minute in minutes]
    assert len(Nankai._announcements) == dcr._ANNOUNCEMENTS_KEPT
    second = [azarashi.decode(with_fields(a[2], [(*REPORT_MINUTE, minute)])) for minute in reversed(minutes)]
    # a page of the one that was dropped begins it again; the report from before keeps the page it has
    assert [report.extract_text_information() for report in second] == ['受信中 (2) [2/27]'] * 8 + ['受信中 (2) [1/27]']
    assert [report.extract_text_information() for report in first] == ['受信中 (1) [1/27]'] + ['受信中 (1) [2/27]'] * 8


def test_a_report_keeps_the_pages_of_its_announcement():
    reports = [azarashi.decode(sentence) for sentence in _announcement_a().values()]
    text = reports[0].extract_text_information()
    Nankai._announcements.clear()
    for report in reports[0], copy.deepcopy(reports[0]), pickle.loads(pickle.dumps(reports[0])):
        assert report.completed is True and report.extract_text_information() == text
    assert not [name for name in reports[0].get_params() if name.startswith('_')]


def test_page_that_differs_from_the_one_received_restarts_the_assembly():
    a = _announcement_a()
    azarashi.decode(a[1])
    azarashi.decode(a[2])
    changed = with_fields(a[1], [(*TEXT_BYTES[0], ord('C'))])  # the same page of the same announcement, other text
    report = azarashi.decode(changed)
    assert report.extract_text_information() == '受信中 (1) [1/27]'
    assert list(Nankai._announcements.values()) == [{1: report.text_information}]


def _with_page(sentence, page, total):
    return with_fields(sentence, [(*PAGE_NUMBER, page), (*TOTAL_PAGE, total)])


@pytest.mark.parametrize('page, total, code', [  # the code is the page number and the total page (12 bits)
    (0, 1, 1),
    (1, 0, 64),
    (0, 0, 0),
    (5, 3, 323),  # beyond the total page
])
def test_page_that_cannot_be_placed_is_a_code(page, total, code):
    report = azarashi.decode(_with_page(_announcement_a()[1], page, total))
    assert (report.page_number, report.total_page) == (page, total)
    assert report.extract_text_information() == f'ページ番号・総ページ数(コード番号：{code})'
    assert str(report).endswith(f'\nページ番号・総ページ数(コード番号：{code})')
    assert report.completed is False and Nankai._announcements == {}


@pytest.mark.parametrize('page, total', [(0, 27), (1, 0), (28, 27)])
def test_page_that_cannot_be_placed_does_not_break_the_assembly(page, total):
    a = _announcement_a()
    for number in range(1, 27):
        azarashi.decode(a[number])
    azarashi.decode(_with_page(a[1], page, total))  # the same announcement time
    report = azarashi.decode(a[27])
    assert report.completed is True
    assert report.extract_text_information().startswith('南海トラフ沿いのプレート境界で')


class _WatchingTheLock(dict):
    """Records whether the assembly lock was held each time the pages were touched."""

    def __init__(self, *args):
        super().__init__(*args)
        self.held = []

    def _note(self):
        self.held.append(dcr._assembly_lock._is_owned())

    def __getitem__(self, key):
        self._note()
        return super().__getitem__(key)

    def __setitem__(self, key, value):
        self._note()
        super().__setitem__(key, value)


def test_the_pages_are_read_and_placed_under_the_lock():
    # a report renders its text from a callback, which decode_stream runs outside its own lock, while
    # another thread can be adding a page
    a = _announcement_a()
    for number in range(1, 27):
        report = azarashi.decode(a[number])
    (announcement, pages), = Nankai._announcements.items()
    Nankai._announcements[announcement] = watched = _WatchingTheLock(pages)
    report = azarashi.decode(a[27])
    assert watched.held == [True]
    assert report.extract_text_information().startswith('南海トラフ沿いのプレート境界で')
    assert watched.held == [True] * 28


# ---- small announcements, and what decode_stream() tells of them

def _page(minute, page, total=3, text=None, changes=()):
    """A page of an announcement of that minute; text fills the whole page."""
    fields = [(*REPORT_MINUTE, minute), (*PAGE_NUMBER, page), (*TOTAL_PAGE, total), *changes]
    if text is not None:
        fields += [(pos, size, ord(text)) for pos, size in TEXT_BYTES]
    return with_fields(_announcement_a()[page], fields)


class _Stream(io.StringIO):
    """A stream that more sentences can come on."""

    def __init__(self, *sentences):
        super().__init__()
        self.come(*sentences)

    def come(self, *sentences):
        at = self.tell()
        self.seek(0, io.SEEK_END)
        self.write(''.join(f'{sentence}\n' for sentence in sentences))
        self.seek(at)

    def told(self, callback=lambda report: None, **options):
        """What is told of all that came: the minute, the page, and whether the text is whole."""
        told = []

        def note(report):
            told.append((report.report_time.minute, report.page_number, report.completed))
            callback(report)

        with pytest.raises(azarashi.AzarashiNoMoreData):
            azarashi.decode_stream(self, callback=note, **options)
        return told


def test_the_announcement_that_a_page_came_for_last_is_kept_longest():
    azarashi.decode(_page(59, 1))
    for minute in range(dcr._ANNOUNCEMENTS_KEPT - 1):
        azarashi.decode(_page(minute, 1))
    azarashi.decode(_page(59, 2))
    azarashi.decode(_page(30, 1))  # the oldest of the others goes
    assert azarashi.decode(_page(59, 3)).completed


def test_a_whole_text_in_hand_stays_whole():
    report = [azarashi.decode(_page(1, page)) for page in (1, 2, 3)][0]
    text = report.extract_text_information()
    azarashi.decode(_page(1, 2, text='X'))  # another text under the same announcement
    assert report.completed and report.extract_text_information() == text


@pytest.mark.parametrize('change', [(14, 3, 1), (53, 4, 6), (*TOTAL_PAGE, 4)])  # classification, serial code, total page
def test_the_pages_of_another_announcement_are_kept_apart(change):
    azarashi.decode(_page(1, 1))
    azarashi.decode(_page(1, 2))
    assert not azarashi.decode(_page(1, 3, changes=[change])).completed
    assert len(Nankai._announcements) == 2


def test_each_text_that_another_stream_completed_is_told_once():
    stream = _Stream(_page(1, 1), _page(1, 2), _page(2, 1), _page(2, 2))
    stream.told(unique=True)
    azarashi.decode(_page(1, 3))
    azarashi.decode(_page(2, 3))
    stream.come(_page(1, 1), _page(2, 1), _page(1, 2), _page(2, 2))
    assert stream.told(unique=True) == [(1, 2, True), (2, 2, True)]


RMC = '$GNRMC,013500.00,A,3539.51,N,13944.72,E,0.01,,210826,,,A*77'


@pytest.mark.parametrize('data', [RMC, 'noise', EEW, L_ALERT])
@pytest.mark.parametrize('unique', [False, True])
def test_a_text_that_another_stream_completes_is_told_with_the_next_data(data, unique):
    stream = _Stream(_page(1, 1), _page(1, 2))
    assert stream.told(unique=unique, messages='DCR') == [(1, 1, False), (1, 2, False)]
    azarashi.decode(_page(1, 3))
    stream.come(data)
    told, others = [], []
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(stream, callback=lambda report: (told if isinstance(report, Nankai) else others).append(report),
                               unique=unique, messages='DCR')
    assert [(report.page_number, report.completed) for report in told] == [(2, True)] and len(others) == (data == EEW)
    stream.come(data)
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(stream, callback=told.append, unique=True, messages='DCR')
    assert [report for report in told if isinstance(report, Nankai)] == told[:1]


def test_a_text_that_another_stream_completes_is_returned_without_a_callback():
    stream = _Stream(_page(1, 1), RMC, EEW)
    assert not azarashi.decode_stream(stream).completed
    azarashi.decode(_page(1, 2))
    azarashi.decode(_page(1, 3))
    assert azarashi.decode_stream(stream).completed
    assert azarashi.decode_stream(stream).disaster_category_no == 1


def test_a_stream_that_has_no_page_is_not_told():
    stream = _Stream(EEW, RMC)
    for page in (1, 2, 3):
        azarashi.decode(_page(1, page))
    assert [type(azarashi.decode_stream(stream)).__name__] == ['EarthquakeEarlyWarning']
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(stream)


OTHER_SIGNAL = ubx(b'\x02\x13', bytes((0, 5, 0, 0, 10, 0, 2, 0)) + bytes(40))  # GPS L1 C/A


def _record(second, message):
    return ((2438 << 20) + second).to_bytes(4, 'big') + message


@pytest.mark.parametrize('msg_format, page, more', [
    ('ublox', sfrbx, OTHER_SIGNAL),
    ('nmea', lambda sentence: f'{sentence}\n'.encode(), f'{RMC}\n'.encode()),
    ('l1s', lambda sentence: b'\xb7' + _record(1, azarashi.decode(sentence).message), _record(2, b'\x53' + bytes((50 << 2,)) + bytes(30))),
])
def test_a_stream_that_is_being_read_is_told_with_its_next_data(msg_format, page, more):
    first = page(_page(1, 1))
    Nankai._announcements.clear()

    class Stream(io.BytesIO):
        """The other pages come elsewhere once this stream has given its first one."""
        read1 = None

        def _wait(self):
            if self.tell() == len(first):
                for number in (2, 3):
                    azarashi.decode(_page(1, number))

        def read(self, size=-1):
            self._wait()
            return super().read(1)

        def readline(self, size=-1):
            self._wait()
            return super().readline()

    told = []
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(Stream(first + more), msg_format, lambda report: told.append(report.completed))
    assert told == [False, True]


def test_a_completed_text_waits_for_a_call_that_asks_for_dcr():
    stream = _Stream(_page(1, 1), RMC, L_ALERT, RMC)
    assert not azarashi.decode_stream(stream).completed
    azarashi.decode(_page(1, 2))
    azarashi.decode(_page(1, 3))
    assert azarashi.decode_stream(stream, messages='DCX').message_type == 'DCX'
    assert azarashi.decode_stream(stream).completed


def test_a_completed_text_is_told_once_to_a_callback_that_changes_the_report():
    def change(report):
        report.report_time = report.report_time.replace(tzinfo=None)

    stream = _Stream(_page(1, 1))
    stream.told(change)
    azarashi.decode(_page(1, 2))
    azarashi.decode(_page(1, 3))
    assert stream.told(change) == [(1, 1, True)]
    assert stream.told(change) == []


def test_a_text_that_is_completed_after_a_reset_is_not_told():
    stream = _Stream(_page(1, 1))
    stream.told()
    azarashi.reset_reading_state(stream)
    azarashi.decode(_page(1, 2))
    azarashi.decode(_page(1, 3))
    assert stream.told() == []


def test_another_text_under_the_same_announcement_is_told():
    stream, texts = _Stream(*(_page(1, page) for page in (1, 2, 3)), _page(1, 2, text='X'), _page(1, 1), _page(1, 3)), []
    stream.told(lambda report: texts.append(report.extract_text_information()) if report.completed else None, unique=True)
    assert len(texts) == 2 and 'X' * 18 not in texts[0] and 'X' * 18 in texts[1]


def test_a_failed_callback_does_not_use_up_the_whole_text():
    stream = _Stream(*(_page(1, page) for page in (1, 2, 3)))

    def fail(report):
        if report.completed:
            raise ValueError

    with pytest.raises(ValueError):
        azarashi.decode_stream(stream, callback=fail, unique=True)
    stream.come(_page(1, 1), _page(1, 2))
    assert stream.told(unique=True) == [(1, 1, True)]


def test_a_new_page_is_told_while_the_text_is_being_told():
    for page in (1, 2, 3):
        azarashi.decode(_page(1, page))
    stream, told = _Stream(_page(1, 1), _page(1, 2)), []

    def callback(report):
        told.append(report.page_number)
        if report.page_number == 1:
            told.append(azarashi.decode_stream(stream, unique=True).page_number)

    stream.told(callback, unique=True)
    assert told == [1, 2]


def test_a_page_that_is_not_told_keeps_the_text_from_being_told_again(monkeypatch):
    start, decode = datetime.datetime(2026, 9, 24, tzinfo=datetime.UTC), api._decode
    seconds = iter([0, 1, 2, 50, 51, 52, 100, 101])
    monkeypatch.setattr(api, '_decode', lambda msg, msg_format, timestamp: decode(
        msg, msg_format, start + datetime.timedelta(seconds=next(seconds))))
    stream = _Stream(*(_page(1, page) for page in (1, 2, 3, 1, 2, 3, 1, 2)))
    assert [page for _, page, _ in stream.told(unique=60)] == [1, 2, 3]


@pytest.mark.parametrize('protocol', range(pickle.HIGHEST_PROTOCOL + 1))
def test_a_copy_has_the_pages_received_by_then(protocol):
    azarashi.decode(_page(1, 1))
    report = azarashi.decode(_page(1, 2))
    copies = [copy.copy(report), copy.deepcopy(report), pickle.loads(pickle.dumps(report, protocol))]
    azarashi.decode(_page(1, 3))
    assert report.completed
    assert [each.extract_text_information() for each in copies] == ['受信中 (2) [2/3]'] * 3


def test_a_report_that_v0_17_1_pickled_has_its_own_page():
    report = azarashi.decode(_page(1, 2))
    old = Nankai.__new__(Nankai)
    old.__setstate__(dict(report.__dict__))  # its state was the fields alone
    assert old == report and not old.completed and old.extract_text_information() == '受信中 (2) [1/3]'


def test_reports_are_copied_while_pages_come():
    reports, failures, stop = [azarashi.decode(_page(1, 1, total=27))], [], threading.Event()

    def copy_them():
        while not stop.is_set():
            try:
                copy.deepcopy(reports[-1])
            except RuntimeError as e:  # a dict that another thread changes
                failures.append(e)
                return

    thread = threading.Thread(target=copy_them)
    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        thread.start()
        for minute in range(40):
            for page in range(1, 28):
                reports.append(azarashi.decode(_page(minute, page, total=27)))
    finally:
        stop.set()
        thread.join()
        sys.setswitchinterval(interval)
    assert failures == []


def test_a_report_is_rendered_while_its_thread_decodes():
    # as by a signal handler, which runs in the main thread wherever that is
    report = azarashi.decode(_page(1, 1))
    with dcr._assembly_lock:
        assert report.extract_text_information() == '受信中 (1) [1/3]'
