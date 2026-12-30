"""Galileo EWSS messages: the pages of a receiver, the message they make, and its report."""
import datetime
import io
import itertools
import math
import queue
import random

import pytest

import azarashi
from azarashi.decoders.galileo.inav import Part, are_in_a_row, part_of
from azarashi.network.transmitter import Transmitter
from azarashi.reports import ewss as reports
from azarashi.streams import ewss as ewss_stream
from ewss import A_SIZES
from ewss import BROADCAST_2026_12_01
from ewss import ITALY
from ewss import SPARE
from ewss import SYNC_PATTERNS
from ewss import camf
from ewss import crc24q
from ewss import message
from ewss import page
from ewss import pages
from ewss import warning
from ewss import word_of
from qzqsm import sentence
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


def _read(frames, **options):
    """The reports of a recording, and the errors decode_stream() raised between them."""
    stream, reports_, errors = io.BytesIO(b''.join(frames)), [], []
    while True:
        try:
            azarashi.decode_stream(stream, 'ublox', callback=reports_.append, **{'ignore_ewss': False, **options})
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
    # Table 40, whose first page starts at second 1; words 0, 5 and 6 give the time of week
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
    assert all(bits[column::20].count('1') % 2 == 0 for column in range(20))  # Table 68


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
    assert (report.nmea, report.preamble, report.timestamp) == ('', '', RECEIVED)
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
    assert record['reception'] == {'at': '2026-12-01T11:10:15.000Z', 'satellite': {'system': 'galileo', 'prn': 5}}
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
    # CAMF Issue 1.2, 3.4: A2, A3, A4, A6 and A7, which an update and an All Clear repeat as they were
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
    {'satellite': None}, {'satellite': {'system': 'qzss', 'prn': 5}}, {'satellite': {'system': 'galileo', 'prn': 37}},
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

def test_galileo_is_read_only_when_it_is_asked_for():
    frames = _interleave(warning(**ITALY), [FRAME] * 8)
    assert [r.message_type for r in _read(frames, ignore_ewss=True)[0]] == ['DCR'] * 8
    assert [r.message_type for r in _read(frames)[0]] == ['DCR'] * 7 + ['EWSS', 'DCR']
    assert [r.message_type for r in _read(frames, ignore_dcr=True)[0]] == ['EWSS']
    default = io.BytesIO(b''.join(warning(**ITALY)))
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(default, 'ublox')


def test_the_transmitter_refuses_an_ewss_report():
    # its packet is an L1S message, which decode(packet, 'net') reads
    report = azarashi.decode(b''.join(warning(**ITALY)), 'ublox')
    with pytest.raises(azarashi.AzarashiArgumentTypeError, match='DCR and DCX reports, but got an EWSS report'):
        Transmitter('127.0.0.1').handler(report)


def test_ignore_ewss_leaves_the_other_formats_alone():
    assert azarashi.decode_stream(io.StringIO(L_ALERT + '\n'), ignore_dcx=False, ignore_ewss=False).message_type == 'DCX'


def test_the_pages_of_several_satellites_are_kept_apart():
    france = {**ITALY, 'a2': 74}
    reports_, errors = _read(_interleave(warning(svid=5, **ITALY), warning(svid=9, **france), [FRAME] * 8,
                                         [page(SPARE, svid=11)] * 8), ignore_dcr=True)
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
        reports_, errors = _read([frames[i] for i in received])
        assert reports_ == [] and errors == ['The Frames are not Eight Pages in a Row']


def test_a_message_is_read_wherever_it_starts():
    for first in (*range(15), *range(302392, 302400)):  # each page of a sub-frame, and over the end of a week
        assert len(_read(warning(copies=2, first=first, **ITALY))[0]) == 2


class _Clock:
    now = 1_800_000_000.0

    def time(self):
        return self.now


@pytest.mark.parametrize('waited, read', [(2, True), (16, True), (16.1, False), (32, False)])
@pytest.mark.parametrize('number', range(1, 8))
def test_a_message_whose_next_page_comes_late_is_dropped(monkeypatch, number, waited, read):
    clock = _Clock()
    monkeypatch.setattr(ewss_stream, 'time', clock)
    pending, joined = ewss_stream.Pending(), []
    for i, frame in enumerate(warning(**ITALY)):
        clock.now += waited if i == number else 2
        joined.append(ewss_stream.add_frame(pending, frame))
    assert [frames is not None for frames in joined] == [False] * 7 + [read]


@pytest.mark.parametrize('takes', [5, 17, 60])
def test_a_slow_callback_does_not_cost_the_message_of_another_satellite(monkeypatch, takes):
    # what comes while the callback runs waits in the buffer of the device
    clock = _Clock()
    monkeypatch.setattr(ewss_stream, 'time', clock)
    italy, france = (warning(svid=svid, copies=3, **{**ITALY, 'a2': a2}) for svid, a2 in ((1, 108), (2, 74)))
    receiver = _Receiver(clock, [(clock.now + i * 2, frame) for i, both in enumerate(zip(italy, france, strict=True)) for frame in both])
    received = []

    def callback(report):
        received.append(report.a2_country_region_name)
        clock.now += takes

    with pytest.raises(azarashi.AzarashiNoMoreData):
        while True:
            azarashi.decode_stream(receiver, 'ublox', callback=callback, ignore_ewss=False)
    assert received == ['Italy', 'France'] * 3


class _PolledDevice:
    """Gives what has come by now, and otherwise waits for the timeout; the caller may do other work between two reads."""

    def __init__(self, clock, sent, timeout):
        self.clock, self.sent, self.timeout, self.buffer = clock, sent, timeout, b''

    def read(self, size=1):
        arrival = self.sent[0][0] if self.sent else math.inf
        if not self.buffer and arrival > self.clock.now + self.timeout:
            self.clock.now += self.timeout
            return b''
        while not self.buffer or self.sent and self.sent[0][0] <= self.clock.now:
            arrival, frame = self.sent.pop(0)
            self.clock.now = max(self.clock.now, arrival)
            self.buffer += frame
        data, self.buffer = self.buffer[:size], self.buffer[size:]
        return data


@pytest.mark.parametrize('received, whole, timeout, pause', [
    *((range(24), 3, *wait) for wait in ((0, 0.1), (0, 5), (1, 0), (1, 1), (1, 20), (0.1, 60))),
    # what waits in the buffer for a minute tells no more than a recording does, so not with a pause of 60 s
    *(((0, 1, 17, 33, 34, 35, 36, 52), 0, *wait) for wait in ((0, 0.1), (0, 5), (1, 0), (1, 1), (1, 20))),
])
def test_a_device_that_is_read_now_and_then(monkeypatch, received, whole, timeout, pause):
    # whatever the caller does between two reads, whole messages are read and pages far apart are not joined
    clock = _Clock()
    monkeypatch.setattr(ewss_stream, 'time', clock)
    bits, period = message(camf(**ITALY)), 8 if whole else 10
    sent = [(clock.now + i * 2, page(('1' if i % period == 0 else '0') + '1' + bits[i % period * 20:i % period * 20 + 20],
                                     word=word_of(i), sync=SYNC_PATTERNS[i % 3])) for i in received]
    device, received_reports, end = _PolledDevice(clock, sent, timeout), [], clock.now + 400
    while clock.now < end:
        try:
            received_reports.append(azarashi.decode_stream(device, 'ublox', ignore_ewss=False))
        except azarashi.AzarashiTimeoutError:
            clock.now += pause
    assert len(received_reports) == whole


#: an L1S message that corrects positions, as most of them do
NO_REPORT = sfrbx(sentence([(8, 6, 50)]))


@pytest.mark.parametrize('takes, every', [(0, 1), (0.45, 1), (0.6, 1), (0.9, 1), (2.2, 4), (5, 10)])
def test_short_callbacks_do_not_hide_a_late_page(monkeypatch, takes, every):
    # the time spent reading while the pages are missing is less than the longest wait, but QZSS sent a message each second
    clock = _Clock()
    monkeypatch.setattr(ewss_stream, 'time', clock)
    old, new = warning(first=0, **ITALY)[:7], warning(first=15, **ITALY)[7:]  # the words have the same places again
    sent = [(clock.now + i * 2, frame) for i, frame in enumerate(old)] + [(clock.now + 44, new[0])]
    sent += [(clock.now + 0.3 + i, FRAME if i % every == 0 else NO_REPORT) for i in range(60)]
    device, received = _PolledDevice(clock, sorted(sent), timeout=60), []

    def callback(report):
        received.append(report.message_type)
        clock.now += takes

    with pytest.raises(azarashi.AzarashiTimeoutError):
        while True:
            azarashi.decode_stream(device, 'ublox', callback=callback, ignore_ewss=False)
    assert received == ['DCR'] * (60 // every)


@pytest.mark.parametrize('others', [
    [(i * 2, page(SPARE, svid=11, word=word_of(i), sync=SYNC_PATTERNS[i % 3])) for i in range(30)],
    [(i, NO_REPORT) for i in range(60)],
])
def test_what_other_satellites_sent_shows_a_late_page_in_a_recording(others):
    old, new = warning(first=0, **ITALY)[:7], warning(first=15, **ITALY)[7:]
    joined = b''.join([*old, *new])
    assert azarashi.decode(joined, 'ublox').message_type == 'EWSS'  # the decoder does not see the loss
    sent = [(i * 2, frame) for i, frame in enumerate(old)] + [(44, new[0])]
    assert _read([frame for _, frame in sorted(sent + others)]) == ([], [])
    # nor does a recording without the others show it, as the documents say
    assert len(_read([frame for _, frame in sent])[0]) == 1
    whole = [(i * 2, frame) for i, frame in enumerate(warning(copies=2, **ITALY))]
    assert len(_read([frame for _, frame in sorted(whole + others)])[0]) == 2


def test_many_satellites_in_view_do_not_make_a_page_late():
    # they send at the same time, so what each of them sent is counted apart
    galileo = [warning(svid=svid, copies=3, **ITALY) for svid in range(1, 25)]
    qzss = [[bytes(NO_REPORT)] * 48 for _ in range(4)]
    qzss = [[ubx(b'\x02\x13', frame[6:7] + bytes((svid,)) + frame[8:-2]) for frame in frames]
            for svid, frames in zip((2, 3, 4, 7), qzss, strict=True)]
    frames = [frame for i in range(24) for frame in
              [satellite[i] for satellite in galileo] + [satellite[i * 2 + n] for satellite in qzss for n in range(2)]]
    received, errors = _read(frames)
    assert errors == [] and sorted(report.satellite_svid for report in received) == sorted([*range(1, 25)] * 3)


@pytest.mark.parametrize('microseconds', [0, 100, 1000])
def test_a_slow_computer_reads_what_waited_during_a_callback(monkeypatch, microseconds):
    # reading what waited takes seconds then, and is no wait: the pages came in time
    clock = _Clock()
    monkeypatch.setattr(ewss_stream, 'time', clock)
    sent = [(clock.now + (start + i) * 2, frame)
            for start in (0, 3, 6) for i, frame in enumerate(warning(svid=start + 1, copies=4, first=start, **ITALY))]
    sent += [(clock.now + i / 2, FRAME + bytes(200)) for i in range(160)]
    received = []

    class SlowDevice(_PolledDevice):
        def read(self, size=1):
            clock.now += microseconds / 1e6
            return super().read(size)

    def callback(report):
        if report.message_type == 'EWSS':
            received.append(report.satellite_svid)
            clock.now += 20

    device = SlowDevice(clock, sorted(sent), timeout=5)
    with pytest.raises(azarashi.AzarashiTimeoutError):
        while True:
            azarashi.decode_stream(device, 'ublox', callback=callback, ignore_ewss=False)
    assert sorted(received) == [1] * 4 + [4] * 4 + [7] * 4


def test_a_stream_that_raises_when_it_has_nothing_is_read_as_a_device_is(monkeypatch):
    clock = _Clock()
    monkeypatch.setattr(ewss_stream, 'time', clock)
    waiting = queue.Queue()

    class Stream:
        def read1(self):
            return waiting.get_nowait()

    stream = Stream()
    for frames, seconds in ((warning(first=0, **ITALY)[:7], 32), (warning(first=15, **ITALY)[7:], 1)):
        for frame in frames:
            waiting.put(frame)
        for _ in range(seconds * 10):
            with pytest.raises(queue.Empty):
                azarashi.decode_stream(stream, 'ublox', ignore_ewss=False)
            clock.now += 0.1


def test_a_file_that_grows_is_read_as_a_device_is(monkeypatch, tmp_path):
    # reading on from its end finds nothing until more is written; 30 s later the words have the same places again
    clock = _Clock()
    monkeypatch.setattr(ewss_stream, 'time', clock)
    path = tmp_path / 'growing.ubx'
    with open(path, 'wb') as written, open(path, 'rb') as stream:
        for wait, frames in ((2, warning(first=0, **ITALY)[:7]), (30, warning(first=15, **ITALY)[7:])):
            for _ in range(wait):
                clock.now += 1
                with pytest.raises(azarashi.AzarashiNoMoreData):
                    azarashi.decode_stream(stream, 'ublox', ignore_ewss=False)
            written.write(b''.join(frames))
            written.flush()
        with pytest.raises(azarashi.AzarashiNoMoreData):
            azarashi.decode_stream(stream, 'ublox', ignore_ewss=False)


@pytest.mark.parametrize('step', [-9 * 3600, -60, 60, 9 * 3600])
def test_a_clock_that_is_set_does_not_silence_what_comes_after(monkeypatch, step):
    clock = _Clock()
    monkeypatch.setattr(ewss_stream, 'time', clock)
    device = _PolledDevice(clock, [], timeout=1)
    with pytest.raises(azarashi.AzarashiTimeoutError):
        azarashi.decode_stream(device, 'ublox', ignore_ewss=False)
    clock.now += step
    device.sent = [(clock.now + i * 2, frame) for i, frame in enumerate(warning(copies=3, **ITALY))]
    device.timeout = 60  # no read finds nothing from here on
    assert [azarashi.decode_stream(device, 'ublox', ignore_ewss=False).message_type for _ in range(3)] == ['EWSS'] * 3


def test_pages_passed_over_without_ewss_are_missed(monkeypatch):
    clock = _Clock()
    monkeypatch.setattr(ewss_stream, 'time', clock)
    frames = warning(first=0, **ITALY)
    late = warning(first=15, **ITALY)  # the same words but for their times, 30 s later
    sent = [(clock.now + i * 2, frame) for i, frame in enumerate(frames[:7])]
    sent += [(clock.now + 13, FRAME), (clock.now + 43, FRAME), (clock.now + 44, late[7])]
    receiver = _Receiver(clock, sent)
    assert azarashi.decode_stream(receiver, 'ublox', ignore_ewss=False).message_type == 'DCR'
    assert azarashi.decode_stream(receiver, 'ublox', ignore_ewss=True).message_type == 'DCR'
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(receiver, 'ublox', ignore_ewss=False)


def test_losses_that_only_the_clock_shows_do_not_make_another_message(monkeypatch):
    # with two spare pages between the copies, 15 pages lost three times leave the parts 1, 2, 8, 4, 5, 6, 7 and 3 in
    # pages whose words are those of eight pages in a row; the decoder takes them for a message
    bits = message(camf(**ITALY))
    received = (0, 1, 17, 33, 34, 35, 36, 52)
    frames = [page(('1' if i % 10 == 0 else '0') + '1' + bits[i % 10 * 20:i % 10 * 20 + 20],
                   word=word_of(i), sync=SYNC_PATTERNS[i % 3]) for i in received]
    clock = _Clock()
    monkeypatch.setattr(ewss_stream, 'time', clock)
    pending, joined = ewss_stream.Pending(), []
    for i, frame in zip(received, frames, strict=True):
        clock.now = 1_800_000_000 + i * 2
        joined.append(ewss_stream.add_frame(pending, frame))
    assert joined == [None] * 8
    assert azarashi.decode(b''.join(frames), 'ublox').a8_hazard_duration == 'Unknown'  # not what was sent


class _Receiver:
    """Gives the frames one at a time, each at the time it was sent."""

    def __init__(self, clock, sent):
        self.clock, self.sent = clock, iter(sent)

    def read(self, size=1):
        sent, frame = next(self.sent, (0, b''))
        self.clock.now = max(self.clock.now, sent)  # it waited in a buffer when nobody read
        return frame


@pytest.mark.parametrize('burst', [1, 3, 6, 15, 30, 120])  # pages lost in a row
@pytest.mark.parametrize('spares', range(4))  # between two copies
def test_every_whole_copy_is_read_and_nothing_else(monkeypatch, burst, spares):
    # five satellites send an alert for ten minutes and then its update, and pages are lost for one of them or for all
    rnd = random.Random(burst * 10 + spares)
    alert = {**ITALY, 'a7': rnd.randrange(1, 10080), 'a11': rnd.randrange(1024), 'a14': rnd.randrange(32)}
    sent, whole = [], []
    for svid in range(1, 6):
        copies = [message(camf(**{**alert, 'a1': 1 + (i * (8 + spares) >= 300), 'a5': 1 + svid % 3})) for i in range(75)]
        fields = [field for bits in copies
                  for field in [('1' if i == 0 else '0') + '1' + bits[i * 20:i * 20 + 20] for i in range(8)] + [SPARE] * spares]
        lost = set()
        for source in (rnd, random.Random(burst)):  # the second loses the same pages for every satellite
            lost |= {start + i for start in range(600) if source.random() < 0.02 for i in range(burst)}
        sent += [(1_800_000_000 + number * 2 + svid / 10,
                  page(fields[number], svid=svid, word=word_of(number), sync=SYNC_PATTERNS[number % 3]))
                 for number in range(600) if number not in lost]
        starts = range(0, 593, 8 + spares)
        whole += [(svid, copies[i]) for i, start in enumerate(starts) if lost.isdisjoint(range(start, start + 8))]
    clock = _Clock()
    monkeypatch.setattr(ewss_stream, 'time', clock)
    receiver, received = _Receiver(clock, sorted(sent)), []
    while True:
        try:
            report = azarashi.decode_stream(receiver, 'ublox', ignore_ewss=False)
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
    stream = io.BytesIO(b''.join(frames[:3] + [FRAME] + frames[3:6] + [FRAME] + frames[6:]))
    kinds = [azarashi.decode_stream(stream, 'ublox', ignore_ewss=ignored).message_type for ignored in (False, True, False)]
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

    frames = warning(**ITALY)
    device = Device(b''.join(frames[:7]))
    with pytest.raises(azarashi.AzarashiDisconnectedError):
        azarashi.decode_stream(device, 'ublox', ignore_ewss=False)
    device.reopened = True
    device.write(frames[7])
    device.seek(-len(frames[7]), io.SEEK_END)
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(device, 'ublox', ignore_ewss=False)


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
                return azarashi.decode_stream(port, 'ublox', ignore_ewss=False)
            except azarashi.AzarashiTimeoutError:
                if len(port.frames) == 4 and port.reset:
                    azarashi.reset_reading_state(port, 'ublox')
        return None

    for reset in (False, True):
        port = _Port(warning(**ITALY))
        port.reset = reset
        assert (read(port) is None) is reset


def test_qzss_is_read_the_same_beside_galileo():
    frames = [FRAME, sfrbx(L_ALERT)]
    assert _read(frames, ignore_dcx=False)[0] == _read(frames, ignore_dcx=False, ignore_ewss=True)[0]
