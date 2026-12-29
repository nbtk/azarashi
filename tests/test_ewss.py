"""Galileo EWSS messages: the pages of a receiver, the message they make, and its report."""
import datetime
import io
import random

import pytest

import azarashi
from azarashi.decoders.galileo.inav import Part, part_of
from azarashi.reports import ewss as reports
from ewss import A_SIZES
from ewss import BROADCAST_2026_12_01
from ewss import ITALY
from ewss import SPARE
from ewss import camf
from ewss import crc24q
from ewss import message
from ewss import page
from ewss import pages
from ewss import warning
from qzqsm import sfrbx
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
    assert parts[0] == Part(starts=True, is_long=False, data=0xa9634)
    assert [part.starts for part in parts] == [True, False, False, False]


def test_a_page_with_a_wrong_crc_or_an_alert_page_has_no_part():
    field = '11' + '0' * 20
    assert part_of(page(field)) is not None
    assert part_of(page(field, crc='0' * 24)) is None
    assert part_of(page(field, page_type='1')) is None


def test_the_builder_makes_pages_as_they_are_received():
    # the tests below stand on the builder, so it is held to pages it did not make
    for frame in RECEIVED_PAGES:
        words = [frame[i:i + 4][::-1] for i in range(14, 46, 4)]
        bits = f"{int.from_bytes(b''.join(words), 'big'):0256b}"
        even, odd = bits[:114], bits[128:]
        assert crc24q(even + odd[:82]) == odd[82:106]
        built = page(odd[58:80], svid=7, word=even[2:] + odd[2:18])
        built_bits = f"{int.from_bytes(b''.join(built[i:i + 4][::-1] for i in range(14, 46, 4)), 'big'):0256b}"
        assert len(built) == len(frame) and built[:7] == frame[:7]
        assert built_bits[:114] == even and built_bits[128:146] == odd[:18] and built_bits[186:208] == odd[58:80]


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
    assert record['series'] == {'lifecycle': 'issue', 'key': '108.4.71.2026-12-01T11:00Z'}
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


def test_the_series_key_holds_over_the_end_of_a_week():
    # CAMF Issue 1.2, 3.4: A2, A3, A4 and the onset name an alert. A6 counts weeks from the reception, so an
    # update sent in the week of the onset has another A6 than the alert sent the week before
    def key(received, **fields):
        frames = b''.join(warning(**{**ITALY, **fields}))
        return azarashi.decode(frames, 'ublox', received).to_json_dict()['series']['key']

    sunday, monday = datetime.datetime(2026, 12, 6, 23, 0, tzinfo=UTC), datetime.datetime(2026, 12, 7, 1, 0, tzinfo=UTC)
    assert key(sunday, a6=1) == key(monday, a6=0, a1=2) == '108.4.71.2026-12-08T11:00Z'
    assert key(sunday, a6=1) != key(sunday, a6=1, a7=2102)


@pytest.mark.parametrize('a7', [0, 10081])  # not used, and reserved
def test_an_alert_without_an_onset_has_no_series_key(a7):
    assert _record(a7=a7)['series'] == {'lifecycle': 'issue'}
    assert 'series' not in _record(a7=a7, a1=0)


@pytest.mark.parametrize('change', [
    {'satellite': None}, {'satellite': {'system': 'qzss', 'prn': 5}}, {'satellite': {'system': 'galileo', 'prn': 64}},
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
    (_changed(3, page(SPARE)), 'Frame 4 does not carry Part 4 of an EWSS Message'),
    (_changed(0, page('01' + '0' * 20)), 'Frame 1 does not carry Part 1 of an EWSS Message'),
    (b''.join(pages(message(camf(**ITALY), code='0001'))),
     'The Message is not EWSS: expected Message Code 0101, but got 0001'),
])
def test_frames_that_are_not_one_message_are_refused(sentence, error):
    with pytest.raises(azarashi.AzarashiInvalidMessageError) as excinfo:
        azarashi.decode(sentence, 'ublox')
    assert excinfo.value.message.startswith(error)


# ---- reading a stream

def test_galileo_is_read_only_when_it_is_asked_for():
    frames = _interleave(warning(**ITALY), [FRAME] * 8)
    assert [r.message_type for r in _read(frames, ignore_ewss=True)[0]] == ['DCR'] * 8
    assert [r.message_type for r in _read(frames)[0]] == ['DCR'] * 7 + ['EWSS', 'DCR']
    assert [r.message_type for r in _read(frames, ignore_dcr=True)[0]] == ['EWSS']
    default = io.BytesIO(b''.join(warning(**ITALY)))
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(default, 'ublox')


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


def test_pages_of_two_messages_do_not_make_one():
    # page 5 of one message and page 1 of the next are lost, so eight parts still follow the start
    france = warning(**{**ITALY, 'a2': 74})
    italy = warning(**ITALY)
    reports_, errors = _read(italy[:4] + italy[5:] + france[1:])
    assert reports_ == [] and len(errors) == 1 and errors[0].startswith('LRC Mismatch')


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
