"""Galileo EWSS messages: the pages of a receiver, the message they make, and its report."""
import dataclasses
import datetime
import functools
import io
import itertools
import operator
import random
import socket
import threading
from time import sleep

import pytest

import azarashi
from azarashi.decoders.galileo.inav import Part, are_in_a_row, part_of
from azarashi.network.transmitter import Transmitter
from azarashi.reports import ewss as reports
from azarashi.streams import data_time, ewss_sharing
from azarashi.streams.data_time import DataClock
from ewss import A_SIZES
from ewss import BROADCAST_2026_12_01
from ewss import ITALY
from ewss import SPARE
from ewss import SYNC_PATTERNS
from ewss import WEEK_BEGAN
from ewss import camf
from ewss import crc24q
from ewss import message
from ewss import page
from ewss import pages
from ewss import pvt
from ewss import rmc
from ewss import timed
from ewss import warning
from ewss import word_of
from qzqsm import sfrbx
from qzqsm import ubx
from samples import FRAME
from samples import L_ALERT
from test_dcx_fields import B4_FIELDS
from test_dcx_fields import dcx

UTC = datetime.UTC
RECEIVED = datetime.datetime(2026, 12, 1, 11, 10, 15, tzinfo=UTC)
#: pages a u-blox receiver reported, the four parts of a SAR message of E07. From the tests of
#: pygnssutils (github.com/semuconsulting/pygnssutils, BSD 3-Clause, Copyright 2020 semuadmin).
RECEIVED_PAGES = [bytes.fromhex(frame) for frame in (
    'b562021328000207010008310220f1bf0a037dba47330515c4270040bcab52c45a952ab31797ac40349600c08b4794a9',
    'b562021328000207010008310200fcc03205e001c018ece20a9000802a253dadaaaa88f4f17d4f6a63e60000810c1c22',
    'b56202132800020701000831020055559500555555555555555500c0c555e7fd4a9800364b40354a50f100c00a1e7227',
    'b56202132800020701000831020038dcd910abe7ce6f6185429c00c0fe07a509c0bb0f0080f4f356026e00c30bbbc5df')]


@pytest.fixture(autouse=True)
def _no_pages_of_another_test(monkeypatch):
    monkeypatch.setattr(ewss_sharing.shared, '_pages', {})


def _read(frames, **options):
    """The reports of a recording, and the errors decode_stream() raised between them."""
    ewss_sharing.shared._pages.clear()  # another recording of the same time would supply the pages that are missing
    stream, reports_, errors = io.BytesIO(timed(frames)), [], []
    while True:
        try:
            azarashi.decode_stream(stream, 'ublox', callback=reports_.append, **{'messages': ('DCR', 'EWSS'), **options})
        except azarashi.AzarashiReadOn as e:
            errors.append(e.message)
        except azarashi.AzarashiStopReading:
            return reports_, errors


def _interleave(*messages):
    """The frames of several satellites as a receiver reports them, a page of each in turn."""
    return [frame for turn in zip(*messages, strict=True) for frame in turn]


# ---- the page

def test_the_field_is_read_from_received_pages():
    parts = [part_of(frame) for frame in RECEIVED_PAGES]
    assert parts[0] == Part(starts=True, is_long=False, data=0xa9634, page_of_week=None, pages_of_subframe=(11,))
    assert [part.starts for part in parts] == [True, False, False, False]
    # the satellite sent them one after another: the words 3, 5, 0 and 16
    assert [part.pages_of_subframe for part in parts] == [(11,), (12,), (13,), (14,)]
    assert are_in_a_row(parts) and not are_in_a_row(parts[::2])


def test_the_place_of_a_page_is_read_from_its_word():
    # the first page starts at second 1; words 0, 5 and 6 give the time of week
    def place(word):
        part = part_of(page(SPARE, word=word.ljust(128, '0')))
        return part.page_of_week, part.pages_of_subframe

    assert [place(word_of(302385 + i)) for i in range(15)] == [
        (None, (0,)), (None, (1,)), (302387, (2,)), (None, (3,)), (None, (4,)), (None, (5,)), (None, (6,)), (None, (7, 14)),
        (302393, (8,)), (None, (9,)), (None, (10,)), (None, (11,)), (302397, (12,)), (302398, (13,)), (None, (7, 14))]
    assert [place(f'{kind:06b}') for kind in (9, 10, 18, 20)] == [(None, (3,)), (None, (4,)), (None, (5,)), (None, (6,))]


def test_the_place_of_an_unknown_word_is_read_from_the_pattern():
    # 23 is no kind of word yet, 63 is a dummy word, and the time of the spare word is not valid
    for word in (f'{23:06b}', f'{63:06b}', *(f'{time:08b}' + '1' * 120 for time in (0, 1, 3))):
        places = [part_of(page(SPARE, word=word.ljust(128, '0'), sync=sync)).pages_of_subframe
                  for sync in (*SYNC_PATTERNS, '11111101')]
        assert part_of(page(SPARE, word=word.ljust(128, '0'), sync='10000100')).pages_of_subframe == ()
        assert places == [(0, 3, 6, 9, 12), (1, 4, 7, 10, 13), (2, 5, 8, 11, 14), ()]


def test_the_pattern_tells_which_of_its_two_pages_word_16_is():
    places = [part_of(page(SPARE, word=f'{16:06b}'.ljust(128, '0'), sync=sync)).pages_of_subframe
              for sync in (*SYNC_PATTERNS, '11111101')]
    assert places == [(7, 14), (7,), (14,), (7, 14)]


def test_a_page_with_a_wrong_crc_or_an_alert_page_has_no_part():
    field = '11' + '0' * 20
    assert part_of(page(field)) is not None
    assert part_of(page(field, crc='0' * 24)) is None
    assert part_of(page(field, page_type='1')) is None
    frame = page(field)
    halves = frame[:14] + frame[30:46] + frame[14:30] + frame[46:]
    assert part_of(halves) is None and part_of(frame[:14] + frame[30:46] * 2 + frame[46:]) is None


def test_the_builder_makes_pages_as_they_are_received():
    # the tests below stand on the builder, so it is held to pages it did not make
    for frame in RECEIVED_PAGES:
        words = [frame[i:i + 4][::-1] for i in range(14, 46, 4)]
        bits = f"{int.from_bytes(b''.join(words), 'big'):0256b}"
        even, odd = bits[:114], bits[128:]
        assert crc24q(even + odd[:82]) == odd[82:106]
        built = page(odd[58:80], svid=7, word=even[2:] + odd[2:18], sync=odd[106:114])
        built_bits = f"{int.from_bytes(b''.join(built[i:i + 4][::-1] for i in range(14, 46, 4)), 'big'):0256b}"
        assert len(built) == len(frame) and built[:7] == frame[:7]
        assert built_bits[:114] == even and built_bits[128:146] == odd[:18] and built_bits[186:208] == odd[58:80]
        assert built_bits[234:242] == odd[106:114] and odd[106:114] in SYNC_PATTERNS


def test_the_builder_makes_the_lrc_the_icd_describes():
    bits = message(camf(**ITALY))
    assert len(bits) == 160 and bits[:4] == '0000' and bits[60:64] == '0101' and bits[150:] == '0' * 10
    assert all(bits[column::20].count('1') % 2 == 0 for column in range(20))


# ---- the message and its report

def test_the_report_of_a_warning():
    report = azarashi.decode(b''.join(warning(svid=5, **ITALY)), 'ublox', RECEIVED)
    assert type(report) is reports.EmergencyWarning and report.message_type == 'EWSS'
    assert (report.a1_message_type, report.a2_country_region_name) == ('Alert', 'Italy')
    assert (report.a4_hazard_category, report.a4_hazard_type) == ('MET', 'Heat wave')
    assert report.a6a7_hazard_onset_datetime == datetime.datetime(2026, 12, 1, 11, 0, tzinfo=UTC)
    # the values GalileoSARlib reads from the same fields
    assert report.a12_ellipse_centre_latitude == 44.406043 and report.a13_ellipse_centre_longitude == 8.944313
    assert (report.a14_ellipse_semi_major_axis, report.a15_ellipse_semi_minor_axis) == (1.788, 1.322)
    assert report.a16_ellipse_azimuth == -5.625
    assert report.c2_refined_longitude_of_centre_of_main_ellipse == 8.945686
    assert report.c3_refined_length_of_semi_major_axis == 1.439
    assert {name: getattr(report.camf, name) for name in ITALY} == ITALY


def test_every_bit_of_the_camf_comes_from_its_place():
    for bit in range(122):
        bits = ''.join('1' if i == bit else '0' for i in range(122))
        report = azarashi.decode(b''.join(pages(message(bits))), 'ublox')
        assert int.from_bytes(report.raw, 'big') == 1 << (127 - bit)
        assert f"{int.from_bytes(report.message, 'big'):0160b}" == message(bits)


def _alerts():
    """Alerts of every kind of specific settings and of every hazard with details, and random ones."""
    yield from ({**ITALY, 'a17': a17, 'a18': a18} for a17 in range(4) for a18 in (0, 0x2aaa, 0x7fff))
    yield from ({**ITALY, 'a4': a4, 'a17': 3, 'a18': 0x1234} for hazards, _ in B4_FIELDS for a4 in hazards)
    values = random.Random(20261210)
    yield from ({name: values.randrange(1 << size) for name, size in A_SIZES.items()} for _ in range(300))


def test_a_camf_reads_the_same_from_galileo_as_from_qzss():
    compared = 0
    for fields in _alerts():
        if fields['a2'] == 111:
            continue  # DCX reads what Japan sends by its own rules
        galileo = azarashi.decode(b''.join(warning(**fields)), 'ublox', RECEIVED)
        qzss = azarashi.decode(dcx(**fields), timestamp=RECEIVED)
        assert type(qzss) is azarashi.reports.dcx.OutsideJapan
        ours, theirs = ({name: value for name, value in report.get_params().items() if name[0] in 'acd'
                         and name[1:2].isdigit()} for report in (galileo, qzss))
        assert ours == theirs, fields
        assert {name: getattr(galileo.camf, name) for name in fields} == fields
        compared += 1
    assert compared > 330


def test_what_a_report_carries_beside_the_alert():
    frames = warning(svid=11, **ITALY)
    report = azarashi.decode(b''.join(frames), 'ublox', RECEIVED)
    assert report.sentence == b''.join(frames) and len(report.message) == 20
    assert (report.satellite_prn, report.satellite_svid, report.satellite_id) == (11, 11, None)
    assert (report.preamble, report.timestamp) == (None, RECEIVED)
    assert azarashi.decode(report.sentence, 'ublox', RECEIVED).get_params().keys() == report.get_params().keys()
    assert not any(name.startswith(('_', 'ignore_')) for name in report.get_params())


def test_the_text():
    text = str(azarashi.decode(b''.join(warning(**ITALY)), 'ublox', RECEIVED))
    assert text.startswith('### EWSS Message ###\nA1 - Message type: Alert\nA2 - Country/region name: Italy\n')
    assert text.endswith('\nC4 - Refined length of semi minor axis: 1.322')
    exercise = azarashi.decode(b''.join(warning(**{**ITALY, 'a1': 0})), 'ublox', RECEIVED)
    assert exercise.get_text('en').startswith('### EWSS Message ###\n*** This is a test message ***\n')


def test_the_japanese_library_is_marked_only_in_the_whole_text():
    report = azarashi.decode(b''.join(warning(**{**ITALY, 'a2': 111, 'a9': 1, 'a11': 126})), 'ublox')
    assert report.a11_japanese_library and '(ja): ' in str(report)
    assert '(ja): ' not in report.get_text('en')


def _record(**fields):
    return azarashi.decode(b''.join(warning(**{**ITALY, **fields})), 'ublox', RECEIVED).to_json_dict()


def test_the_json_record():
    record = _record()
    assert (record['schema_version'], record['type'], record['is_test']) == (2, 'galileo.ewss.emergency_warning', False)
    assert record['message_id'] == 'galileo.ewss:4d848e8835808cbf27865c1ccf026000'
    assert record['reception'] == {'at': '2026-12-01T11:10:15.000Z', 'satellite': {'system': 'galileo', 'prn': 5},
                                   'nmea': _garlm(message(camf(**ITALY)), '111015.00')}
    assert record['series'] == {'lifecycle': 'issue', 'key': '108.4.71.0.2101'}
    assert record['data']['main_ellipse']['value']['centre'] == {'latitude_deg': 44.406043, 'longitude_deg': 8.944313}
    assert record['data']['onset']['value'] == '2026-12-01T11:00:00Z'
    assert 'version' not in record['data'] and _record(a1=0)['is_test'] is True


def test_the_json_data_is_that_of_the_same_camf_from_qzss():
    for fields in _alerts():
        if fields['a2'] == 111:
            continue  # DCX reads what Japan sends by its own rules
        galileo = azarashi.decode(b''.join(warning(**fields)), 'ublox', RECEIVED).to_json_dict()
        qzss = azarashi.decode(dcx(**fields), timestamp=RECEIVED).to_json_dict()
        assert galileo['data'] == {key: value for key, value in qzss['data'].items() if key != 'version'}
        assert galileo['is_test'] == qzss['is_test']


def test_the_series_key_is_the_alert_identifier_of_the_camf():
    # A2, A3, A4, A6 and A7, which an update and an All Clear repeat as they were
    def key(received, **fields):
        frames = b''.join(warning(**{**ITALY, **fields}))
        return azarashi.decode(frames, 'ublox', received).to_json_dict()['series']['key']

    sunday, monday = datetime.datetime(2026, 12, 6, 23, 0, tzinfo=UTC), datetime.datetime(2026, 12, 7, 1, 0, tzinfo=UTC)
    assert key(sunday, a6=1) == key(monday, a6=1, a1=2) == key(monday, a6=1, a1=3) == '108.4.71.1.2101'
    others = [key(sunday, **{'a6': 1, **change}) for change in ({'a2': 74}, {'a3': 5}, {'a4': 72}, {'a6': 0}, {'a7': 0})]
    assert len({key(sunday, a6=1), *others}) == 6


def test_a_test_message_has_a_series_key_and_no_lifecycle():
    assert _record(a1=0, a7=0)['series'] == {'key': '108.4.71.0.0'}


@pytest.mark.parametrize('change', [
    {'satellite': {'system': 'qzss', 'prn': 5}}, {'satellite': {'system': 'galileo', 'prn': 37}},
    {'nmea': '$QZQSM,55,' + '0' * 63 + '*00'},
])
def test_the_schema_holds_the_reception_to_galileo(change):
    jsonschema = pytest.importorskip('jsonschema')
    validator = jsonschema.Draft202012Validator(azarashi.json_schema())
    record = _record()
    validator.validate(record)
    record['reception'].update(change)
    assert not validator.is_valid(record)


def test_the_schema_holds_a_qzss_report_to_qzss():
    jsonschema = pytest.importorskip('jsonschema')
    validator = jsonschema.Draft202012Validator(azarashi.json_schema())
    record = azarashi.decode(L_ALERT).to_json_dict()
    assert validator.is_valid(record)
    record['reception']['satellite']['system'] = 'galileo'
    assert not validator.is_valid(record)


def test_the_schema_takes_a_type_of_another_system():
    # docs/json.md: a later release may add types, and values that only they have, without a new schema_version
    jsonschema = pytest.importorskip('jsonschema')
    record = _record()
    record['type'], record['message_id'] = 'other.service.warning', 'other.service:00'
    record['reception']['satellite']['system'], record['series']['lifecycle'] = 'other', 'extension'
    jsonschema.Draft202012Validator(azarashi.json_schema()).validate(record)


# ---- the sentence $GARLM

def _garlm(bits, time='083559.00', code=None, body=None):
    """The sentence of a message: 60 bits in the field of the beacon, 4 in that of the code, and 96 in the body."""
    digits = f'{int(bits, 2):040X}'
    sentence = f'GARLM,{digits[:15]},{time},{digits[15] if code is None else code},{digits[16:] if body is None else body}'
    return f'${sentence}*{functools.reduce(operator.xor, sentence.encode()):02X}'


def test_a_report_has_its_sentence():
    bits, received = message(camf(**ITALY)), RECEIVED.replace(microsecond=987654)
    report = azarashi.decode(b''.join(warning(**ITALY)), 'ublox', received)
    assert report.nmea == _garlm(bits, '111015.98') and len(report.nmea) == 62
    assert report.nmea.startswith('$GARLM,04D848E8835808C,111015.98,5,')


@pytest.mark.parametrize('time', ['083559.00', '083559', '083559.123', ''])
def test_the_sentence_gives_the_report_again(time):
    report = azarashi.decode(b''.join(warning(**ITALY)), 'ublox', RECEIVED)
    sentence = _garlm(message(camf(**ITALY)), time)
    for given in (sentence, sentence.encode() + b'\r\n', bytearray(sentence.encode())):
        again = azarashi.decode(given, 'nmea', RECEIVED)
        assert again == report and str(again) == str(report) and again.message == report.message
        assert (again.sentence, again.nmea, again.message_header, again.timestamp) == (sentence, sentence, '$GARLM', RECEIVED)
        assert (again.satellite_prn, again.satellite_svid, again.satellite_id) == (None, None, None)
    record = again.to_json_dict()
    assert record['reception'] == {'at': '2026-12-01T11:10:15.000Z', 'satellite': None, 'nmea': sentence}
    pytest.importorskip('jsonschema').Draft202012Validator(azarashi.json_schema()).validate(record)


def test_the_digits_of_a_sentence_can_be_small():
    sentence = f'GARLM,{int(message(camf(**ITALY)), 2):040x}'
    sentence = f'{sentence[:21]},,{sentence[21]},{sentence[22:]}'
    report = azarashi.decode(f'${sentence}*{functools.reduce(operator.xor, sentence.encode()):02x}')
    assert report.nmea == _garlm(message(camf(**ITALY)), '')


@pytest.mark.parametrize('sentence, error', [
    (_garlm(message(camf(**ITALY)), code='3', body='C45B'), 'The Message is not EWSS: expected Message Code 0101, but got 0011'),
    (_garlm(message(camf(**ITALY)))[:-2] + '01', 'Checksum Mismatch: expected 00, but got 01'),
    (_garlm(message(camf(**ITALY), lrc='0' * 20)), 'LRC Mismatch'),
    (_garlm(message(camf(**ITALY)), body='1234'), 'An EWSS Message is 15 and 24 Hex Digits, but got 15 and 4'),
    (_garlm(message(camf(**ITALY)), time='noon'), 'Invalid Sentence'),
    ('$GARLM,04D8,083559.00,5,BF27865C1CCF02A306F60000*3C', 'An EWSS Message is 15 and 24 Hex Digits, but got 4 and 24'),
    (_garlm(message(camf(**ITALY)))[:-1], 'Invalid Sentence'),
    ('$GARLM', 'Invalid Sentence'),
])
def test_a_sentence_that_is_not_one_of_ewss_is_refused(sentence, error):
    with pytest.raises(azarashi.AzarashiInvalidMessageError) as excinfo:
        azarashi.decode(sentence)
    assert str(excinfo.value).startswith(error) and str(excinfo.value).endswith(f' -> {sentence}')


def test_a_stream_of_sentences():
    ewss, sar = _garlm(message(camf(**ITALY))), '$GARLM,00000078A9FBAD5,083559.00,1,C45B*55'
    lines = [L_ALERT, sar, ewss, f'noise{ewss}', L_ALERT + ewss + L_ALERT, ewss[:30], f'{ewss[:30]}{ewss}']

    def read(messages=('DCR', 'DCX', 'EWSS'), **options):
        stream, kinds, errors = io.StringIO('\r\n'.join(lines)), [], 0
        while True:
            try:
                kinds.append(azarashi.decode_stream(stream, messages=messages, **options).message_type)
            except azarashi.AzarashiReadOn:
                errors += 1
            except azarashi.AzarashiStopReading:
                return kinds, errors

    assert read() == (['DCX', 'EWSS', 'EWSS', 'DCX', 'EWSS', 'DCX', 'EWSS'], 0)
    lines.append(ewss[:-2] + '01')  # its checksum is wrong
    assert read()[1] == 1
    assert read(messages=('DCR', 'DCX')) == (['DCX', 'DCX', 'DCX'], 0)
    # what is left of a line belongs to the next call, whatever that asks for
    stream = io.StringIO(L_ALERT + ewss + L_ALERT)
    kinds = [azarashi.decode_stream(stream, messages=messages).message_type for messages in (('DCX', 'EWSS'), 'DCX')]
    assert kinds == ['DCX', 'DCX']


def test_the_network_carries_the_sentence():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sink:
        sink.bind(('127.0.0.1', 0))
        sink.settimeout(10)
        stream = io.BytesIO(timed(warning(**ITALY)) + FRAME)
        for messages, expected in ((('DCR', 'EWSS'), ['EWSS', 'DCR']), ('EWSS', ['EWSS']), (('DCR', 'DCX'), ['DCR'])):
            stream.seek(0)
            with pytest.raises(azarashi.AzarashiNoMoreData):
                Transmitter('127.0.0.1', sink.getsockname()[1]).start(stream, 'ublox', messages=messages)
            assert [azarashi.decode(sink.recv(256), 'net').message_type for _ in expected] == expected


# ---- what is refused

@pytest.mark.parametrize('bit', [*range(60), *range(64, 160)])  # the message code has an error of its own
def test_one_wrong_bit_is_refused(bit):
    bits = message(camf(**ITALY))
    flipped = bits[:bit] + str(1 - int(bits[bit])) + bits[bit + 1:]
    with pytest.raises(azarashi.AzarashiInvalidMessageError, match='LRC Mismatch'):
        azarashi.decode(b''.join(pages(flipped)), 'ublox')


def test_the_layout_of_the_test_broadcasts_is_refused():
    # read with the layout of the ICD, this Alert of Italy would be an All Clear of San Marino
    bits = f'{int(BROADCAST_2026_12_01, 16):0160b}'
    assert bits[:56] + bits[64:130] == camf(**ITALY)
    reports_, errors = _read(pages(bits))
    assert reports_ == [] and errors == ['LRC Mismatch: expected 34D59, but got 60000']


def _with_num_words(number, frame):
    return ubx(frame[2:4], frame[6:10] + bytes((number,)) + frame[11:-2])


def _changed(number, frame):
    frames = warning(**ITALY)
    frames[number] = frame
    return b''.join(frames)


@pytest.mark.parametrize('sentence, error', [
    (warning(**ITALY)[0], 'An EWSS Message is 8 Galileo frames joined, but got 1'),
    (b''.join(warning(**ITALY)) + b'\x00', 'An EWSS Message is 8 Galileo frames joined, but got 9'),
    (b''.join(warning(**ITALY))[:-1], 'Frame 8 is not an E1-B Frame of the Same Satellite with a Right Checksum'),
    (_changed(3, warning(svid=6, **ITALY)[3]), 'Frame 4 is not an E1-B Frame'),
    (_changed(3, page('01' + '0' * 20, sig=5)), 'Frame 4 is not an E1-B Frame'),
    (_changed(3, warning(**ITALY)[3][:-1] + b'\x00'), 'Frame 4 is not an E1-B Frame'),
    (_changed(3, FRAME), 'Frame 4 is not an E1-B Frame'),
    (_changed(3, ubx(b'\x02\x13', bytes((2, 5, 1, 0, 8, 0, 2, 0)))), 'Frame 4 is not an E1-B Frame'),
    (_changed(3, _with_num_words(7, warning(**ITALY)[3])), 'Frame 4 is not an E1-B Frame'),
    (_changed(3, page(SPARE)), 'Frame 4 does not carry Part 4 of an EWSS Message'),
    (_changed(3, page('00' + '0' * 20)), 'Frame 4 does not carry Part 4 of an EWSS Message'),
    (_changed(3, page('01' + '0' * 20, crc='0' * 24)), 'Frame 4 does not carry Part 4 of an EWSS Message'),
    (_changed(3, page('01' + '0' * 20, page_type='1')), 'Frame 4 does not carry Part 4 of an EWSS Message'),
    (_changed(3, ubx(b'\x02\x15', warning(**ITALY)[3][6:-2])), 'Frame 4 is not an E1-B Frame'),
    (_changed(0, page('01' + '0' * 20)), 'Frame 1 does not carry Part 1 of an EWSS Message'),
    (b''.join(pages(message(camf(**ITALY), code='0001'))),
     'The Message is not EWSS: expected Message Code 0101, but got 0001'),
])
def test_frames_that_are_not_one_message_are_refused(sentence, error):
    with pytest.raises(azarashi.AzarashiInvalidMessageError) as excinfo:
        azarashi.decode(sentence, 'ublox')
    assert excinfo.value.message.startswith(error)


@pytest.mark.parametrize('svid, valid', [(0, False), (1, True), (36, True), (37, False), (255, False)])
def test_a_satellite_has_a_number_of_galileo(svid, valid):
    assert len(_read(warning(svid=svid, **ITALY))[0]) == valid
    if not valid:
        with pytest.raises(azarashi.AzarashiInvalidMessageError, match='Frame 1 is not an E1-B Frame'):
            azarashi.decode(b''.join(warning(svid=svid, **ITALY)), 'ublox')


#: a flood in Italy whose parts, joined as 1, 4, 5, 6, 7, 8, 2, 3, read as a volcanic mud flow in the Pacific
FLOOD = {**ITALY, 'a4': 68, 'a5': 3, 'a14': 13, 'a15': 12}


def test_pages_in_a_wrong_order_are_refused():
    # the LRC adds up each column of the parts, so it is right in any order of them
    frames = warning(**FLOOD)
    for wrong in (frames[:1] + frames[3:] + frames[1:3], [*frames[:3], frames[4], frames[3], *frames[5:]]):
        with pytest.raises(azarashi.AzarashiInvalidMessageError, match='The Frames are not Eight Pages in a Row'):
            azarashi.decode(b''.join(wrong), 'ublox')


def test_no_loss_from_two_copies_puts_the_parts_in_another_order():
    # every way eight pages can be left of two copies when the start of the second is lost, from every place in a sub-frame
    received = [(0, *rest) for rest in itertools.combinations([*range(1, 8), *range(9, 16)], 7)]
    for first in range(15):
        parts = [part_of(frame) for frame in warning(copies=2, first=first, **ITALY)]
        taken = [[i % 8 for i in pages] for pages in received if are_in_a_row([parts[i] for i in pages])]
        assert taken == [list(range(8))]


# ---- reading a stream

def test_galileo_is_read_unless_it_is_left_out():
    frames = _interleave(warning(**ITALY), [FRAME] * 8)
    assert [r.message_type for r in _read(frames, messages='DCR')[0]] == ['DCR'] * 8
    assert [r.message_type for r in _read(frames)[0]] == ['DCR'] * 7 + ['EWSS', 'DCR']
    assert [r.message_type for r in _read(frames, messages='EWSS')[0]] == ['EWSS']
    default = io.BytesIO(timed(warning(**ITALY)))
    assert azarashi.decode_stream(default, 'ublox').message_type == 'EWSS'


def test_a_format_without_ewss_messages_is_refused():
    stream = io.BytesIO(b'an archive')
    with pytest.raises(azarashi.AzarashiUnsupportedFormatError) as excinfo:
        azarashi.decode_stream(stream, 'l1s', messages=('DCX', 'EWSS'))
    assert str(excinfo.value) == 'Message Format l1s carries no EWSS message'
    assert stream.tell() == 0


def test_the_digits_of_a_message():
    sent = azarashi.decode(b''.join(warning(**ITALY)), 'ublox')
    digits = sent.message.hex()
    for text in (digits, digits.upper().encode(), f' {digits}\r\n'):
        report = azarashi.decode(text, 'hex', timestamp=sent.timestamp)
        assert report == sent and report.message == sent.message and report.nmea == sent.nmea
        assert (report.sentence, report.message_header, report.satellite_prn) == (
            text.decode() if isinstance(text, bytes) else text.strip(), None, None)
    lines = f'{digits}\n{azarashi.decode(L_ALERT).message.hex()[:-1]}\n{digits}\n'
    for messages, expected in (('EWSS', ['EWSS', 'EWSS']), ('DCX', ['DCX']), (('DCX', 'EWSS'), ['EWSS', 'DCX', 'EWSS'])):
        reports_ = []
        with pytest.raises(azarashi.AzarashiNoMoreData):
            azarashi.decode_stream(io.StringIO(lines), 'hex', reports_.append, messages=messages)
        assert [report.message_type for report in reports_] == expected


@pytest.mark.parametrize('digits, reason', [
    ('G' + '0' * 39, 'Invalid Message'),
    ('0' * 40, 'The Message is not EWSS: expected Message Code 0101, but got 0000'),
    ('00D848E8835808C5BF27865C1CCF02A706F60001', 'LRC Mismatch'),
])
def test_digits_that_are_no_message(digits, reason):
    with pytest.raises(azarashi.AzarashiInvalidMessageError, match=f'^{reason}'):
        azarashi.decode(digits, 'hex')


def test_the_pages_of_several_satellites_are_kept_apart():
    france = {**ITALY, 'a2': 74}
    reports_, errors = _read(_interleave(warning(svid=5, **ITALY), warning(svid=9, **france), [FRAME] * 8,
                                         [page(SPARE, svid=11)] * 8), messages='EWSS')
    assert errors == [] and [(r.satellite_prn, r.camf.a2) for r in reports_] == [(5, 108), (9, 74)]


def test_a_warning_from_several_satellites_is_one_for_unique():
    frames = [*warning(svid=5, **ITALY), *warning(svid=9, **ITALY)]
    first, second = _read(frames)[0]
    assert first == second and hash(first) == hash(second)
    assert len(_read(frames, unique=True)[0]) == 1


@pytest.mark.parametrize('lost', range(8))
def test_a_message_with_a_lost_page_is_dropped_and_the_next_is_read(lost):
    frames = warning(**ITALY)
    reports_, errors = _read(frames[:lost] + frames[lost + 1:] + [page(SPARE)] + frames)
    assert len(reports_) == 1 and errors == []


def test_lost_pages_never_join_two_copies_into_another_message():
    # with the start of the second copy lost, eight parts still follow the start of the first
    frames = warning(copies=3, **FLOOD)
    sent, = _read(frames[:8])[0]
    for others in itertools.combinations([*range(1, 8), *range(9, 16)], 2):
        lost = sorted((8, *others))
        reports_, errors = _read([frame for i, frame in enumerate(frames) if i not in lost])
        assert reports_ and all(report == sent for report in reports_), lost
        assert all(error == 'The Frames are not Eight Pages in a Row' for error in errors)


@pytest.mark.parametrize('received, changes', [
    ((0, 1, 2, 6, 7, 11, 12, 13), {'a4': 82, 'a5': 3, 'a7': 4376, 'a11': 583, 'a15': 4, 'a16': 61}),
    ((0, 4, 5, 9, 10, 14, 15, 19), {'a4': 41, 'a5': 2, 'a7': 2267, 'a11': 773, 'a14': 24, 'a15': 29, 'a16': 49}),
])
def test_losses_of_three_pages_do_not_make_another_message(received, changes):
    # the synchronisation patterns are in order, and the parts have the message code and the LRC of a message
    bits = message(camf(**{**ITALY, **changes}))
    joined = ''.join(bits[i % 8 * 20:i % 8 * 20 + 20] for i in received)
    assert joined != bits and joined[60:64] == '0101'
    assert all(joined[column::20].count('1') % 2 == 0 for column in range(20))
    for first in range(15):
        frames = pages(bits, bits, bits, first=first)
        chosen = [frames[i] for i in received]
        with pytest.raises(azarashi.AzarashiInvalidMessageError, match='The Frames are not Eight Pages in a Row'):
            azarashi.decode(b''.join(chosen), 'ublox')
        assert _read(chosen)[0] == []


def test_a_message_is_read_wherever_it_starts():
    for first in (*range(15), *range(302392, 302400)):  # each page of a sub-frame, and over the end of a week
        assert len(_read(warning(copies=2, first=first, **ITALY))[0]) == 2


# ---- the time that the receiver reports

BEGAN = datetime.datetime(2026, 12, 1, 9, tzinfo=datetime.UTC)


def _clock(utc):
    clock = DataClock()
    clock.utc = utc
    return clock


@pytest.mark.parametrize('took, read', [(14, True), (7, True), (21, True), (22, False), (44, False), (-14, True), (-3600, False)])
def test_a_message_that_took_too_long_has_a_page_missing(took, read):
    gatherer, frames = ewss_sharing.Gatherer(), warning(**ITALY)
    for i, frame in enumerate(frames):
        assert not gatherer.messages
        gatherer.add(_clock(BEGAN + datetime.timedelta(seconds=took * i / 7)), frame)
    assert [message_ for message_, _ in gatherer.messages] == ([b''.join(frames)] if read else [])


@pytest.mark.parametrize('times', [[None] * 8, [BEGAN] * 8, [BEGAN] * 7 + [BEGAN + datetime.timedelta(seconds=6)]])
def test_without_a_time_that_goes_on_no_message_is_read(times):
    gatherer, frames = ewss_sharing.Gatherer(), warning(**ITALY)
    for time, frame in zip(times[:7], frames, strict=False):
        gatherer.add(_clock(time), frame)
    with pytest.raises(azarashi.AzarashiInvalidMessageError, match='No Time from the Receiver'):
        gatherer.add(_clock(times[7]), frames[7])
    assert not gatherer.messages


def test_a_message_that_began_before_the_first_time_is_passed_over():
    # the receiver reports the time each second, and the stream begins between two of them
    first, second = warning(first=1000, **ITALY), warning(first=1008, **ITALY)
    assert len(_read([*first, *second])[0]) == 2
    ewss_sharing.shared._pages.clear()
    stream = io.BytesIO(first[0] + timed([*first[1:], *second]))
    assert azarashi.decode_stream(stream, 'ublox', messages=('DCR', 'EWSS')).message_type == 'EWSS'
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(stream, 'ublox', messages=('DCR', 'EWSS'))


def test_a_receiver_that_reports_no_time_gives_an_error_for_each_message():
    stream, errors = io.BytesIO(b''.join(warning(copies=3, **ITALY)) + FRAME), []
    while True:
        try:
            report = azarashi.decode_stream(stream, 'ublox', messages=('DCR', 'EWSS'))
            break
        except azarashi.AzarashiReadOn as e:
            errors.append(e.message)
    assert errors == ['No Time from the Receiver: EWSS needs the NMEA sentence RMC or UBX-NAV-PVT'] * 3
    assert report.message_type == 'DCR'  # which is read all the same


#: what the receiver reports the time with, each second or less often
CLOCKS = {'RMC': rmc, 'UBX-NAV-PVT': pvt, 'every 5 s': lambda second: rmc(second) if second % 5 == 0 else b''}


def _sent(numbers, frames, clock, after):
    """The pages by their number, and the time in every second, before the page that ends in it or after."""
    sent = [((number * 2 + 3, 1), frame) for number, frame in zip(numbers, frames, strict=True)]
    sent += [((second, 2 * after), clock(second)) for second in range(numbers[0] * 2 - 5, numbers[-1] * 2 + 5)]
    return io.BytesIO(b''.join(frame for _, frame in sorted(sent, key=lambda each: each[0])))


@pytest.mark.parametrize('clock', CLOCKS)
@pytest.mark.parametrize('after', [False, True])
@pytest.mark.parametrize('lost', [15, 30, 45])
def test_a_loss_that_the_words_do_not_show_is_seen_by_the_time(clock, after, lost):
    # the words have the same places in the sub-frame again, and none after the loss gives the time
    frames = warning(first=0, **ITALY)[:7] + warning(first=lost, **ITALY)[7:]
    assert azarashi.decode(b''.join(frames), 'ublox').message_type == 'EWSS'
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(_sent([*range(7), 7 + lost], frames, CLOCKS[clock], after), 'ublox', messages=('DCR', 'EWSS'))


@pytest.mark.parametrize('clock', CLOCKS)
@pytest.mark.parametrize('after', [False, True])
@pytest.mark.parametrize('first', [0, 1, 2, 3, 4, 7, 14, 43200 - 4, 302400 - 9])  # over midnight and the week too
def test_the_time_does_not_cost_a_whole_message(clock, after, first):
    frames = [frame for i in range(3) for frame in warning(first=first + i * 8, **ITALY)]
    stream = _sent(range(first, first + 24), frames, CLOCKS[clock], after)
    assert [azarashi.decode_stream(stream, 'ublox', messages=('DCR', 'EWSS')).message_type for _ in range(3)] == ['EWSS'] * 3


def test_losses_that_only_the_time_shows_do_not_make_another_message():
    # with two spare pages between the copies, 15 pages lost three times leave the parts 1, 2, 8, 4, 5, 6, 7 and 3 in
    # pages whose words are those of eight pages in a row; the decoder takes them for a message
    bits = message(camf(**ITALY))
    received = (0, 1, 17, 33, 34, 35, 36, 52)
    frames = [page(('1' if i % 10 == 0 else '0') + '1' + bits[i % 10 * 20:i % 10 * 20 + 20],
                   word=word_of(i), sync=SYNC_PATTERNS[i % 3]) for i in received]
    assert azarashi.decode(b''.join(frames), 'ublox').a8_hazard_duration == 'Unknown'  # not what was sent
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(_sent(received, frames, rmc, False), 'ublox', messages=('DCR', 'EWSS'))


def test_pages_passed_over_without_ewss_are_missed():
    old, late = warning(first=0, **ITALY)[:7], warning(first=15, **ITALY)[7:]
    stream = io.BytesIO(timed(old) + FRAME + rmc(43) + FRAME + timed(late))
    kinds = [azarashi.decode_stream(stream, 'ublox', messages=messages).message_type for messages in (('DCR', 'EWSS'), 'DCR')]
    assert kinds == ['DCR', 'DCR']
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(stream, 'ublox', messages=('DCR', 'EWSS'))


def test_many_satellites_in_view_do_not_make_a_page_late():
    galileo = [warning(svid=svid, copies=3, **ITALY) for svid in range(1, 25)]
    received, errors = _read(_interleave(*galileo))
    assert errors == [] and sorted(report.satellite_svid for report in received) == sorted([*range(1, 25)] * 3)


@pytest.mark.parametrize('burst', [1, 3, 6, 15, 30, 120])  # pages lost in a row
@pytest.mark.parametrize('spares', range(4))  # between two copies
def test_every_whole_copy_is_read_and_nothing_else(burst, spares):
    # five satellites send an alert for ten minutes and then its update, and pages are lost for one of them or for all
    rnd = random.Random(burst * 10 + spares)
    alert = {**ITALY, 'a7': rnd.randrange(1, 10080), 'a11': rnd.randrange(1024), 'a14': rnd.randrange(32)}
    sent, whole = [((second, 0), rmc(second)) for second in range(1210)], []
    for svid in range(1, 6):
        copies = [message(camf(**{**alert, 'a1': 1 + (i * (8 + spares) >= 300), 'a5': 1 + svid % 3})) for i in range(75)]
        fields = [field for bits in copies
                  for field in [('1' if i == 0 else '0') + '1' + bits[i * 20:i * 20 + 20] for i in range(8)] + [SPARE] * spares]
        lost = set()
        for source in (rnd, random.Random(burst)):  # the second loses the same pages for every satellite
            lost |= {start + i for start in range(600) if source.random() < 0.02 for i in range(burst)}
        sent += [((number * 2 + 3, svid), page(fields[number], svid=svid, word=word_of(number), sync=SYNC_PATTERNS[number % 3]))
                 for number in range(600) if number not in lost]
        starts = range(0, 593, 8 + spares)
        whole += [(svid, copies[i]) for i, start in enumerate(starts) if lost.isdisjoint(range(start, start + 8))]
    stream, received = io.BytesIO(b''.join(frame for _, frame in sorted(sent))), []
    while True:
        try:
            report = azarashi.decode_stream(stream, 'ublox', messages=('DCR', 'EWSS'))
            received.append((report.satellite_svid, f'{int.from_bytes(report.message, "big"):0160b}'))
        except azarashi.AzarashiNoMoreData:
            break
        except azarashi.AzarashiInvalidMessageError:
            pass
    assert sorted(received) == sorted(whole) and whole


def test_a_gap_of_whole_subframes_is_seen_by_the_time():
    # 15 pages later every word has the same place again, so only its time tells
    joined = b''.join(warning(first=1, **ITALY)[:4] + warning(first=1 + 15, **ITALY)[4:])
    with pytest.raises(azarashi.AzarashiInvalidMessageError, match='The Frames are not Eight Pages in a Row'):
        azarashi.decode(joined, 'ublox')


def test_pages_of_two_messages_do_not_make_one():
    italy, france = message(camf(**ITALY)), message(camf(**{**ITALY, 'a2': 74}))
    frames = pages(italy, france)
    assert _read(frames[:4] + frames[5:8] + frames[9:]) == ([], ['The Frames are not Eight Pages in a Row'])


def test_a_satellite_that_sends_no_sync_patterns_is_read_by_its_words():
    # E11, E12 and E19 end their pages with 11111101 in public recordings, the test messages of 2025 among them
    bits = message(camf(**ITALY))
    fields = [('1' if i == 0 else '0') + '1' + bits[i * 20:i * 20 + 20] for i in range(8)]
    frames = [page(field, word=word_of(i), sync='11111101') for i, field in enumerate(fields)]
    assert len(_read(frames)[0]) == 1
    # with neither a known word nor a pattern, nothing tells that the pages are in a row
    dummy = f'{63:06b}'.ljust(128, '0')
    assert _read([page(field, word=dummy, sync='11111101') for field in fields]) == (
        [], ['The Frames are not Eight Pages in a Row'])


def test_a_stream_may_start_or_change_what_it_reads_amid_a_message():
    frames = warning(copies=2, **ITALY)
    assert len(_read(frames[3:])[0]) == 1
    stream = io.BytesIO(timed(frames[:3]) + FRAME + timed(frames[3:6]) + FRAME + timed(frames[6:]))
    kinds = [azarashi.decode_stream(stream, 'ublox', messages=messages).message_type
             for messages in (('DCR', 'EWSS'), 'DCR', ('DCR', 'EWSS'))]
    assert kinds == ['DCR', 'DCR', 'EWSS']


def test_a_copy_that_is_cut_off_does_not_spoil_the_next():
    frames = warning(copies=2, **ITALY)
    assert len(_read(frames[:5] + frames[8:])[0]) == 1


def test_other_signals_with_the_same_number_do_not_break_a_message():
    # the svId 5 of E5b-I, of GPS L1 C/A and of BeiDou B1I
    others = [page('11' + '0' * 20, sig=5), *(ubx(b'\x02\x13', bytes((gnss, 5, 0, 0, 10, 0, 2, 0)) + bytes(40)) for gnss in (0, 3))]
    assert len(_read([frame for part in warning(svid=5, **ITALY) for frame in (part, *others)])[0]) == 1


def test_a_device_opened_again_does_not_go_on_with_the_message():
    class Device(io.BytesIO):
        def read(self, size=-1):
            data = super().read(1)
            if not data and not self.reopened:
                raise OSError('the device was unplugged')
            return data
        read1 = None
        reopened = False

    old, late = timed(warning(first=0, **ITALY)[:7]), timed(warning(first=15, **ITALY)[7:])
    device = Device(old)
    with pytest.raises(azarashi.AzarashiDisconnectedError):
        azarashi.decode_stream(device, 'ublox', messages=('DCR', 'EWSS'))
    device.reopened = True
    device.write(late)
    device.seek(-len(late), io.SEEK_END)
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(device, 'ublox', messages=('DCR', 'EWSS'))


def test_a_short_part_breaks_the_message():
    frames = warning(**ITALY)
    assert _read(frames[:4] + [page('00' + '0' * 20)] + frames[5:]) == ([], [])


def test_a_damaged_page_breaks_the_message():
    frames = warning(**ITALY)
    bad_crc = page('01' + '0' * 20, crc='0' * 24)
    bad_checksum = frames[4][:-1] + bytes((frames[4][-1] ^ 1,))
    for damaged in (bad_crc, bad_checksum):
        assert _read(frames[:4] + [damaged] + frames[5:] + frames) == (_read(frames)[0], [])


def test_sar_messages_and_other_signals_are_passed_over():
    long_sar = pages(message(camf(**ITALY), code='0010'))
    e5b = [page('11' + '0' * 20, sig=5)] * 8
    assert _read(RECEIVED_PAGES * 2 + long_sar + e5b) == ([], [])


def test_a_longer_frame_is_read():
    # receivers have added a word to the frames of L1S messages; one here must not matter either
    assert len(_read(pages(message(camf(**ITALY)), num_words=9))[0]) == 1


class _Port(io.BytesIO):
    """A port with a read timeout, which gives a frame at a time and then times out."""
    timeout = 1
    read1 = None

    def __init__(self, frames):
        super().__init__()
        self.frames = list(frames)

    def read(self, size=-1):
        if not self.data:
            self.data = self.frames.pop(0) if self.frames else b''
            return b''
        byte, self.data = self.data[:1], self.data[1:]
        return byte

    data = b''


def test_pages_are_kept_over_a_read_timeout_and_dropped_by_a_reset():
    def read(port):
        while port.frames or port.data:
            try:
                return azarashi.decode_stream(port, 'ublox', messages=('DCR', 'EWSS'))
            except azarashi.AzarashiTimeoutError:
                if len(port.frames) == 4 and port.reset:
                    azarashi.reset_reading_state(port, 'ublox')
        return None

    for reset in (False, True):
        port = _Port(timed([frame]) for frame in warning(**ITALY))
        port.reset = reset
        assert (read(port) is None) is reset


def test_qzss_is_read_the_same_beside_galileo():
    frames = [FRAME, sfrbx(L_ALERT)]
    assert _read(frames, messages=('DCR', 'DCX', 'EWSS'))[0] == _read(frames, messages=('DCR', 'DCX'))[0]


# ---- several receivers

#: a page just before the week begins, whose word has the time. It shows that the clock of a receiver is right
TIMED_PAGE = page(SPARE, svid=36, word=word_of(302398))


#: the number of the first page of the week, from the beginning of GPS time
_NUMBERS = int((WEEK_BEGAN - datetime.datetime(1980, 1, 6, tzinfo=datetime.UTC)).total_seconds() + 18) // 2


def _number_of(part, now):
    """The number that a page gets when the receiver reported a time last, or None."""
    numbered = ewss_sharing._NumberedPages()
    numbered.add(now, 5, (dataclasses.replace(part, is_long=True), b''))
    return numbered._pages[0][0][1] if numbered._pages else None


class _Receiver(io.BytesIO):
    """A receiver whose data comes bit by bit, and what decode_stream() gives of it."""

    def __init__(self, *begins, **options):
        super().__init__()
        self.given, self.options = [], {'messages': 'EWSS', **options}
        self.comes(*(begins or (rmc(-1), TIMED_PAGE)))

    def comes(self, *frames):
        at = self.tell()
        self.seek(0, io.SEEK_END)
        self.write(b''.join(frames))
        self.seek(at)
        while True:
            try:
                azarashi.decode_stream(self, 'ublox', self.given.append, **self.options)
            except azarashi.AzarashiInvalidMessageError as e:
                assert e.message == 'The Frames are not Eight Pages in a Row'
            except azarashi.AzarashiNoMoreData:
                return


def _later(*seconds):
    """Data of other satellites, which shows only that the time goes on."""
    return b''.join(rmc(second) + FRAME for second in seconds)


def _receive(received, count=2, last=None, **options):
    """Receivers that receive at the same time, each the pages for which received(receiver, page) is true."""
    ewss_sharing.shared._pages.clear()
    receivers = [_Receiver(**options) for _ in range(count)]
    for second in range(2, (last or max(number for _, number in received)) * 2 + 8):
        for i, receiver in enumerate(receivers):
            frames = [frame for (satellite, number), (frame, by) in received.items() if number * 2 + 3 == second and i in by]
            receiver.comes(rmc(second), *frames, FRAME)
    return [receiver.given for receiver in receivers]


def _by(lost, *, count=2, svid=5, first=0, copies=1, **fields):
    """The pages of a message and who receives them: every receiver but those that lost says for the page."""
    frames = warning(svid=svid, first=first, copies=copies, **(fields or ITALY))
    return {(svid, first + i): (frame, set(range(count)) - lost.get(i, set())) for i, frame in enumerate(frames)}


def test_receivers_complete_a_message_that_none_has_whole():
    one, other = _receive(_by({2: {0}, 7: {1}}))
    sent, = _read(warning(first=0, **ITALY))[0]
    assert one == other == [sent]
    assert one[0].sentence == other[0].sentence == sent.sentence


@pytest.mark.parametrize('lost', range(8))
def test_every_receiver_of_a_part_is_given_the_message_once(lost):
    # the second has it whole, and the third has one page of it
    given = _receive(_by({i: ({0} if i == lost else set()) | ({2} if i != 3 else set()) for i in range(8)}, count=3), count=3)
    assert [len(reports_) for reports_ in given] == [1, 1, 1]


def test_a_receiver_without_any_part_is_not_given_the_message():
    other = _by({i: {0, 1} - {0} for i in range(8)}, svid=9)
    given = _receive({**_by({i: {1} for i in range(8)}), **other})
    assert [[report.satellite_prn for report in reports_] for reports_ in given] == [[5, 9], []]


def test_a_receiver_that_has_missed_the_last_page_is_given_the_message_with_the_next_time():
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    for i, frame in enumerate(frames[:7]):
        for receiver in (one, other):
            receiver.comes(rmc(i * 2 + 3), frame)
    other.comes(rmc(17), frames[7])
    one.comes(rmc(17), FRAME)
    assert (len(one.given), len(other.given)) == (0, 1)
    other.comes(_later(18))
    one.comes(rmc(18))
    assert len(one.given) == 0  # the time alone is no frame
    one.comes(FRAME)
    assert one.given == other.given


@pytest.mark.parametrize('late', [1, 5, 20])
def test_a_page_that_another_receives_later_completes_the_message(late):
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    one.comes(timed([*frames[:2], *frames[3:]]))
    one.comes(_later(*range(18, 18 + late)))
    assert one.given == []
    other.comes(rmc(3), frames[0], rmc(5), frames[1], rmc(7), frames[2], _later(8))
    one.comes(_later(18 + late))
    assert len(one.given) == 1 and other.given == []


def test_a_page_that_comes_too_late_does_not():
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    one.comes(timed([*frames[:2], *frames[3:]]), _later(*range(18, 53)))
    other.comes(timed(frames[:3]), _later(8))
    one.comes(_later(53, 54))
    assert one.given == []


@pytest.mark.parametrize('silence', [10, 40, 300])
def test_a_receiver_without_data_is_given_the_message_when_its_data_comes_again(silence):
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    one.comes(timed(frames[:3]))
    other.comes(timed(frames), _later(*range(18, 18 + silence)))
    one.comes(_later(*range(18 + silence, 22 + silence)))
    assert [report.timestamp for report in one.given] == [report.timestamp for report in other.given]


def test_the_report_after_a_completed_message_has_its_own_time():
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(messages=('DCR', 'EWSS')), _Receiver())
    one.comes(timed(frames[:3]))
    other.comes(timed(frames), _later(18))
    one.given.clear()
    one.comes(_later(20, 21, 22))
    assert [(report.message_type, (report.timestamp - WEEK_BEGAN).total_seconds()) for report in one.given] == [
        ('DCR', 20), ('DCR', 21), ('EWSS', 17), ('DCR', 22)]


def test_a_message_that_is_completed_a_week_later_by_the_calendar_has_its_own_onset():
    # the week of the onset begins on Monday 00:00 UTC, which is second 86,418
    frames, (one, other) = warning(first=43199, **{**ITALY, 'a7': 7 * 24 * 60}), (_Receiver(), _Receiver())
    one.comes(timed(frames[:4]), _later(86408))
    other.comes(timed(frames), _later(86416))
    one.comes(_later(86420, 86421, 86422))
    assert [report.a6a7_hazard_onset_datetime for report in one.given] == [other.given[0].a6a7_hazard_onset_datetime]


def test_a_message_is_not_given_to_a_receiver_without_data_for_too_long():
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    one.comes(timed(frames[:3]))
    other.comes(timed(frames), _later(18))
    one.comes(_later(*range(700, 710)))
    assert one.given == []


@pytest.mark.parametrize('before', [True, False])  # whether a page comes before the time of its end
def test_a_message_is_given_once_when_the_data_breaks_off_after_it(before):
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    one.comes(rmc(2), *(part for i, frame in enumerate(frames) for part in ((frame, rmc(i * 2 + 3)) if before else (rmc(i * 2 + 3), frame))))
    assert len(one.given) == 1
    other.comes(timed(frames), _later(18))
    one.comes(_later(*range(300, 310)))
    assert len(one.given) == 1


def test_a_break_that_only_the_clock_of_the_computer_shows_is_seen(monkeypatch):
    # the clock of the other is set back by the half minute for which its data is missing
    old, new = warning(first=5, **ITALY), warning(first=20, **FLOOD)
    one, other, now = _Receiver(), _Receiver(), [0.0]
    monkeypatch.setattr(data_time.time, 'monotonic', lambda: now[0])
    other.comes(rmc(19), page(SPARE, svid=36, word=word_of(8)), _later(20))
    now[0] += 31
    other.comes(rmc(21), new[4], rmc(23), new[5], _later(24, 25))
    one.comes(*(part for i in range(8) if i not in (4, 5) for part in (rmc(13 + i * 2), old[i])), _later(28, 29))
    assert not {(5, _NUMBERS + 9), (5, _NUMBERS + 10)} & ewss_sharing.shared._pages.keys()
    assert one.given == []


def test_pages_of_a_wrong_clock_are_not_supplied_when_it_is_set_right_in_a_break(monkeypatch):
    # the clock of the other is half a minute ahead, and goes on as if nothing was missing
    old, other, now = warning(first=5, **FLOOD), _Receiver(), [0.0]
    monkeypatch.setattr(data_time.time, 'monotonic', lambda: now[0])
    other.comes(rmc(51), old[4], rmc(53), old[5], _later(54))
    now[0] += 31
    other.comes(_later(55, 56), rmc(57), page(SPARE, svid=36, word=word_of(27)), _later(58, 59))
    assert not {(5, _NUMBERS + 24), (5, _NUMBERS + 25)} & ewss_sharing.shared._pages.keys()


@pytest.mark.parametrize('blocked', [7, 20, 100])
def test_a_program_that_is_slow_to_read_supplies_its_pages(blocked, monkeypatch):
    frames, one, other, now = warning(first=0, **ITALY), _Receiver(), _Receiver(), [0.0]
    monkeypatch.setattr(data_time.time, 'monotonic', lambda: now[0])
    for second in range(19):
        now[0] = second if second < 10 else second + blocked
        page_ = frames[(second - 3) // 2] if second % 2 and 3 <= second < 18 else FRAME
        other.comes(rmc(second), page_)
        one.comes(rmc(second), FRAME if second == 9 else page_)
    for receiver in (other, one):  # a word shows that the clock of the receiver is right
        receiver.comes(rmc(19), page(SPARE, svid=36, word=word_of(8)), _later(20, 21))
    assert len(one.given) == len(other.given) == 1


def test_a_receiver_that_has_frames_only_now_and_then_supplies_its_pages(monkeypatch):
    # the time comes every second, but it is read with the next frame
    frames, one, other, now = warning(first=0, **ITALY), _Receiver(), _Receiver(), [0.0]
    monkeypatch.setattr(data_time.time, 'monotonic', lambda: now[0])
    for second in range(40):
        now[0] = second
        page_ = frames[(second - 3) // 2] if second % 2 and 3 <= second < 18 else b''
        one.comes(rmc(second), b'' if second == 7 else page_)
        other.comes(rmc(second), page_ if second in (7, 15) else b'')
        if second > 25:
            other.comes(FRAME)
            one.comes(FRAME)
    assert len(one.given) == len(other.given) == 1


def test_a_last_page_that_comes_late_does_not_give_the_message_again():
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    other.comes(timed(frames), _later(18))
    one.comes(timed(frames[:7]), _later(17, 18))
    assert len(one.given) == 1
    one.comes(frames[7], _later(*range(19, 60)))
    assert len(one.given) == 1


def test_a_page_whose_number_is_shown_late_does_not_give_the_message_again():
    # after a gap, no word shows that the time is right until the message has been given
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    other.comes(timed(frames), _later(18))
    one.comes(rmc(3), frames[0], _later(4), rmc(15), frames[6], rmc(17), frames[7], _later(18, 19))
    assert len(one.given) == 1
    one.comes(rmc(20), page(SPARE, svid=36, word=word_of(8)), _later(21, 22))
    assert len(one.given) == 1


def test_messages_of_other_times_do_not_supply_a_page():
    # an update that has the other pages in common, and the same message half a minute later
    alert, update = {**ITALY, 'a1': 1}, {**ITALY, 'a1': 2}
    for fields, first in ((update, 8), (alert, 15), (alert, 30), (alert, 302400 * 2)):
        ewss_sharing.shared._pages.clear()
        given = _receive({**_by({i: {0} for i in range(8)}, first=first % 302400 or 45, **fields), **_by({2: {0, 1}}, **alert)})
        assert given[0] == [], first


def test_the_same_page_received_differently_is_not_supplied():
    frames, others = warning(first=0, **ITALY), warning(first=0, **{**ITALY, 'a5': 3})
    one, other, third = _Receiver(), _Receiver(), _Receiver()
    third.comes(timed(others), _later(18))
    other.comes(timed(frames), _later(18))
    one.comes(timed([*frames[:1], *frames[2:]]), _later(18, 19))
    assert len(other.given) == len(third.given) == 1 and one.given == []


@pytest.mark.parametrize('ahead', [-300, -45, -30, -14, 14, 30, 45, 300])
def test_a_receiver_whose_clock_is_wrong_supplies_no_page(ahead):
    frames, (one, other) = warning(first=20, **ITALY), (_Receiver(), _Receiver(rmc(0)))
    other.comes(*(part for i, frame in enumerate(frames) for part in (rmc(43 + i * 2 + ahead), frame)), _later(58 + ahead))
    one.comes(timed([*frames[:2], *frames[3:]]), _later(58, 59))
    assert len(other.given) == 1 and one.given == []


@pytest.mark.parametrize('received', [(0, 1, 2, 3), (3, 4, 5)])  # up to the word with a time, and from it on
def test_pages_numbered_by_a_wrong_clock_do_not_get_into_another_message(received):
    # half a minute later the words have the same places, and only those with a time show that the clock is ahead
    old, new = warning(first=5, **FLOOD), warning(first=20, **ITALY)
    one, other = _Receiver(), _Receiver(rmc(0))
    other.comes(*(part for i in received for part in (rmc(13 + i * 2 + 30), old[i])))
    other.comes(_later(44 + received[-1] * 2))
    other.comes(rmc(30), page(SPARE, svid=36, word=word_of(13)), _later(31))  # the clock is right again
    one.comes(timed([frame for i, frame in enumerate(new) if i not in received or i == 3]), _later(58, 59))
    assert one.given == []


def test_a_clock_that_is_set_wrong_supplies_no_page_until_a_word_shows_it():
    old, new = warning(first=5, **FLOOD), warning(first=20, **ITALY)
    one, other = _Receiver(), _Receiver()
    other.comes(*(part for i in (4, 5) for part in (rmc(13 + i * 2 + 30), old[i])), _later(54))
    one.comes(timed(new[:4] + new[6:]), _later(58, 59))
    assert one.given == []


def test_a_word_that_shows_a_wrong_clock_is_against_the_pages_before_it():
    old, new = warning(first=5, **FLOOD), warning(first=20, **ITALY)
    one, other = _Receiver(), _Receiver()
    other.comes(*(part for i in (4, 5, 7) for part in (rmc(13 + i * 2 + 30), old[i])))
    # the clock is set right while half a minute of the data is missing, and so the time seems to go on
    other.comes(rmc(58), page(SPARE, svid=36, word=word_of(27)), _later(59))
    one.comes(timed(new[:4] + new[6:]), _later(58, 59))
    assert one.given == []


@pytest.mark.parametrize('lag', range(-6, 3))
def test_the_number_of_a_page_is_known_by_its_word_and_the_time(lag):
    for number, frame in enumerate(warning(first=302395, copies=3, **ITALY), 302395):
        now = WEEK_BEGAN + datetime.timedelta(seconds=number * 2 + 3 + lag)
        assert _number_of(part_of(frame), now) % 302400 == number % 302400
        # of the satellites that send no patterns the word alone tells it
        without_pattern = page(SPARE, word=word_of(number), sync='11111101')
        assert _number_of(part_of(without_pattern), now) % 302400 == number % 302400


@pytest.mark.parametrize('lag', [-8, -7, 3, 4, 7, 8])
def test_a_page_that_is_far_from_the_time_has_no_number(lag):
    for number, frame in enumerate(warning(first=302395, copies=3, **ITALY), 302395):
        if part_of(frame).page_of_week is not None:
            assert _number_of(part_of(frame), WEEK_BEGAN + datetime.timedelta(seconds=number * 2 + 3 + lag)) is None


def test_receivers_that_report_the_time_every_five_seconds_complete_a_message():
    frames, receivers = _by({2: {0}, 7: {1}}, first=5), [_Receiver(), _Receiver()]
    for second in range(2, 40):
        for i, receiver in enumerate(receivers):
            receiver.comes(rmc(second) if second % 5 == 0 else b'', FRAME,
                           *(frame for (_, number), (frame, by) in frames.items() if number * 2 + 3 == second and i in by))
    assert [len(receiver.given) for receiver in receivers] == [1, 1]


def test_a_message_broken_off_by_another_does_not_make_one_with_it():
    frames = warning(first=0, **ITALY)[:4] + warning(first=4, **FLOOD)
    assert _read(frames) == (_read(warning(first=4, **FLOOD))[0], [])


def test_pages_that_are_not_in_a_row_do_not_cost_the_message_that_others_complete():
    # the first receives the pages 0 to 6 of the one message and 1 of the next, which are eight
    lost = {i: {0} for i in (7, 8, *range(10, 16))}
    assert [len(reports_) for reports_ in _receive(_by(lost, copies=2))] == [2, 2]


def test_pages_that_come_before_the_time_after_a_gap_are_not_taken_for_earlier_ones():
    # half a minute later the words have the same places. The receivers report the time every five seconds
    old, new = warning(first=5, **FLOOD), warning(first=20, **ITALY)
    one, other = _Receiver(), _Receiver()
    one.comes(rmc(13), old[0])
    other.comes(rmc(13), old[0], new[1], new[2], _later(48), rmc(49), page(SPARE, svid=36, word=word_of(23)), _later(50))
    one.comes(*(part for i in range(3, 8) for part in (rmc(13 + i * 2), old[i])), _later(28, 29))
    assert one.given == other.given == []
    assert not {(5, _NUMBERS + 6), (5, _NUMBERS + 7)} & ewss_sharing.shared._pages.keys()


@pytest.mark.parametrize('reported', [
    lambda second: not 224 <= second < 230,
    lambda second: second % 7 == 0,
    lambda second: second % 5 == 0,
])
@pytest.mark.parametrize('count', [1, 2])
def test_a_message_is_given_once_whenever_the_time_comes(reported, count):
    frames = {(5, 107 + i): (frame, set(range(count))) for i, frame in enumerate(warning(first=107, copies=3, **ITALY))}
    receivers = [_Receiver() for _ in range(count)]
    for second in range(200, 320):
        for i, receiver in enumerate(receivers):
            pages_ = [frame for (_, number), (frame, by) in frames.items() if number * 2 + 3 == second and i in by]
            receiver.comes(rmc(second) if reported(second) else b'', *pages_, FRAME)
    assert [len(receiver.given) for receiver in receivers] == [3] * count


@pytest.mark.parametrize('again', range(8))
@pytest.mark.parametrize('every', [1, 5])
def test_a_message_is_given_once_when_a_page_comes_again(again, every):
    # the page of the message that comes again is near enough to the time only for a while
    frames, receiver = warning(first=0, **ITALY), _Receiver()
    for second in range(60):
        pages_ = [frames[(second - 3) // 2]] if second % 2 and 3 <= second < 18 else []
        if second in (17, 19, 22):
            pages_.append(frames[again])
        receiver.comes(rmc(second) if second % every == 0 else b'', *pages_, FRAME)
    assert len(receiver.given) == 1


def test_a_message_is_given_once_when_the_clock_is_set_back_and_its_last_page_comes_again():
    frames, receiver = warning(first=0, **ITALY), _Receiver()
    receiver.comes(timed(frames), rmc(16), FRAME, rmc(17), frames[7], rmc(19), page(SPARE, svid=36, word=word_of(8)))
    receiver.comes(_later(*range(20, 70)))
    assert len(receiver.given) == 1


def test_a_message_is_given_once_when_the_clock_is_set_far_back():
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    other.comes(timed(frames), _later(18))
    one.comes(rmc(0), frames[0], frames[1], rmc(5), *frames[2:4], rmc(10), *frames[4:6], rmc(15), *frames[6:8])
    one.comes(rmc(8), FRAME, rmc(9), page(SPARE, svid=36, word=word_of(2)), _later(*range(10, 60)))
    assert len(one.given) == 1


def test_a_message_is_given_once_when_others_supply_a_page_of_it_later():
    # the number of the last page is not proven, as the clock is set after it
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    one.comes(timed(frames), _later(24, *range(25, 45)))
    assert len(one.given) == 1
    other.comes(timed(frames), _later(18))
    one.comes(_later(45, 46, 47))
    assert len(one.given) == 1


def test_the_same_message_is_given_again_a_week_later():
    frames, week = warning(first=0, **ITALY), 7 * 24 * 3600
    receiver = _Receiver()
    receiver.comes(timed(frames), _later(18))
    receiver.comes(*(part for i, frame in enumerate(frames) for part in (rmc(week + i * 2 + 3), frame)), _later(week + 18))
    assert len(receiver.given) == 2


def test_a_message_without_a_time_in_its_words_is_given_as_often_as_it_is_sent():
    bits, receiver = message(camf(**ITALY)), _Receiver()
    for number in range(16):
        field = ('1' if number % 8 == 0 else '0') + '1' + bits[number % 8 * 20:number % 8 * 20 + 20]
        dummy = page(field, word=f'{63:06b}'.ljust(128, '0'), sync=SYNC_PATTERNS[number % 3])
        receiver.comes(rmc(number * 2 + 3), dummy)
    assert len(receiver.given) == 2


def test_a_wrong_page_in_between_does_not_cost_the_message():
    # the eight pages up to it have the time of the message, and the same places but one
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    other.comes(timed(frames), _later(18))
    one.comes(timed(frames[:6]), frames[1], rmc(15), frames[6], rmc(17), frames[7], _later(18, 19))
    assert len(one.given) == 1


def test_a_damaged_pattern_does_not_cost_the_message_that_others_complete():
    # the CRC does not cover the pattern, by which the word of the last page has its place
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    bits = message(camf(**ITALY))
    damaged = page('01' + bits[140:160], word=word_of(7), sync=SYNC_PATTERNS[2])
    other.comes(timed(frames), _later(18))
    one.comes(timed([*frames[:7], damaged]), _later(18, 19))
    assert len(one.given) == 1


def test_a_message_that_is_whole_when_the_time_goes_back_is_given():
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver())
    other.comes(timed(frames), _later(18))
    one.comes(timed([*frames[:3], *frames[4:]]), _later(8, 9))
    assert len(one.given) == 1


def test_a_page_that_only_the_pattern_places_has_no_number():
    dummy = page(SPARE, word=f'{63:06b}'.ljust(128, '0'))
    assert _number_of(part_of(dummy), WEEK_BEGAN + datetime.timedelta(seconds=18)) is None


def test_the_first_second_of_the_first_leap_second_offset_can_be_the_time():
    clock = DataClock()
    clock.utc = datetime.datetime(2017, 1, 1, tzinfo=datetime.UTC)
    ewss_sharing.Gatherer().add(clock, page(SPARE, word=word_of(0)))


def test_a_message_is_given_once_when_the_clock_is_set():
    receiver = _Receiver()
    for i, frame in enumerate(warning(first=0, copies=3, **ITALY)):
        receiver.comes(rmc(i * 2 + (5 if i < 14 else 3)), frame)
    receiver.comes(_later(*range(52, 90)))
    assert len(receiver.given) == 3


def test_a_message_completed_before_a_call_without_ewss_is_not_given_later():
    satellites = {svid: warning(first=0, svid=svid, **ITALY) for svid in (3, 4)}
    one, other = _Receiver(), _Receiver()
    for receiver, received in ((one, slice(1, None)), (other, slice(None))):
        for i, frames in enumerate(zip(*satellites.values(), strict=True)):
            receiver.comes(rmc(i * 2 + 3), *(frames if i in range(8)[received] else ()))
    other.comes(_later(18))
    at = one.tell()
    one.write(_later(18, 19))
    one.seek(at)
    assert azarashi.decode_stream(one, 'ublox', messages='EWSS').satellite_prn == 3
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(one, 'ublox', messages='DCX')
    one.comes()
    assert one.given == []


def _read_again(stream, times=3):
    """The satellites and the times of the reports that a recording gives each time it is read."""
    for _ in range(times):
        stream.seek(0)
        given = []
        with pytest.raises(azarashi.AzarashiNoMoreData):
            azarashi.decode_stream(stream, 'ublox', given.append, messages='EWSS')
        yield [(report.satellite_prn, report.timestamp) for report in given]


@pytest.mark.parametrize('copies', [1, 3])
def test_a_recording_that_is_read_again_gives_the_same(copies):
    frames, other, end = warning(first=0, copies=copies, **ITALY), _Receiver(), copies * 16 + 2
    other.comes(timed(frames), _later(end))
    stream = io.BytesIO(rmc(-1) + TIMED_PAGE + timed(frames[:2] + frames[3:]) + _later(end, end + 1))
    first, *again = _read_again(stream)
    assert len(first) == copies and again == [first] * 2


def test_a_recording_gives_the_messages_of_several_satellites_in_the_same_order_again():
    pairs = zip(warning(first=0, svid=9, **ITALY), warning(first=0, svid=3, **ITALY), strict=True)
    pages_ = b''.join(rmc(i * 2 + 3) + b''.join(pair) for i, pair in enumerate(pairs))
    stream = io.BytesIO(rmc(-1) + TIMED_PAGE + pages_ + _later(18))
    first, *again = _read_again(stream)
    assert [svid for svid, _ in first] == [9, 3] and again == [first] * 2


def test_a_program_that_does_not_ask_for_ewss_supplies_no_page():
    frames, (one, other) = warning(first=0, **ITALY), (_Receiver(), _Receiver(messages='DCR'))
    other.comes(timed(frames), _later(18))
    one.comes(timed(frames[1:]), _later(18, 19))
    assert one.given == []


def test_eight_pages_of_shorter_messages_do_not_make_one():
    data = message(camf(**ITALY))
    receiver = _Receiver()
    for i in range(8):
        part = ('10' if i == 0 else '00') + data[i * 20:i * 20 + 20]
        receiver.comes(rmc(i * 2 + 3), page(part, word=word_of(i), sync=SYNC_PATTERNS[i % 3]))
    receiver.comes(_later(18, 19))
    assert receiver.given == []


def test_the_pages_kept_for_other_receivers_are_limited(monkeypatch):
    monkeypatch.setattr(ewss_sharing, 'PAGES_KEPT', 20)
    _Receiver().comes(timed(warning(first=0, copies=10, **ITALY)), _later(162))
    assert sorted(number % 302400 for _, number in ewss_sharing.shared._pages) == list(range(60, 80))


def test_messages_completed_together_are_given_one_after_another():
    # several satellites, each of which has a page missing on the one and another page on the other
    satellites = {place: page_ for svid in range(1, 11) for place, page_ in _by({svid % 8: {0}, (svid + 3) % 8: {1}}, svid=svid).items()}
    for reports_ in _receive(satellites):
        assert sorted(report.satellite_prn for report in reports_) == list(range(1, 11))


def test_unique_passes_a_completed_message_on_once():
    lost = {i: {i // 8 % 2} for i in range(3, 80, 8)}
    for reports_ in _receive(_by(lost, copies=10), unique=True):
        assert len(reports_) == 1


def test_receivers_with_losses_are_given_what_they_receive_together():
    rnd = random.Random(7)
    for _ in range(30):
        first, sent = rnd.randrange(15), {}
        for svid in rnd.sample(range(1, 37), 3):
            place, frames = first, {}
            for i in range(4):
                fields = {**ITALY, 'a5': i % 4, 'a11': rnd.randrange(1024)}
                for j, frame in enumerate(warning(svid=svid, first=place, **fields)):
                    frames[svid, place + j] = (frame, {k for k in range(2) if rnd.random() > 0.15})
                place += 8
            sent |= frames
        given = _receive(sent)
        for i, reports_ in enumerate(given):
            expected = []
            for svid, start in sorted((svid, number) for svid, number in sent if (number - first) % 8 == 0):
                pages_ = [sent[svid, start + j] for j in range(8)]
                if all(by for _, by in pages_) and any(i in by for _, by in pages_):
                    expected.append(azarashi.decode(b''.join(frame for frame, _ in pages_), 'ublox').message)
            assert sorted(report.message for report in reports_) == sorted(expected)


def test_receivers_read_by_threads_complete_a_message():
    frames = warning(first=0, copies=20, **ITALY)
    given, ends = [[], []], [socket.socketpair() for _ in range(2)]

    def receive(i):
        with ends[i][0].makefile('rb') as stream, pytest.raises(azarashi.AzarashiNoMoreData):
            azarashi.decode_stream(stream, 'ublox', given[i].append, messages='EWSS')

    threads = [threading.Thread(target=receive, args=(i,)) for i in range(2)]
    for thread in threads:
        thread.start()
    for number, frame in enumerate(frames):
        for i, (_, end) in enumerate(ends):
            end.sendall(rmc(number * 2 + 3) + (frame if number % 8 != 2 + 3 * i else b''))
        sleep(0.002)
    for second in range(323, 328):
        for _, end in ends:
            end.sendall(rmc(second) + FRAME)
        sleep(0.05)
    for _, end in ends:
        end.close()
    for thread in threads:
        thread.join(10)
    assert [len(reports_) for reports_ in given] == [20, 20]
