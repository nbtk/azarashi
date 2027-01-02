"""Frame decoder tests: NMEA, hex, net and u-blox framing, and the checks shared by every message."""
import io
import json
import random
from datetime import UTC, datetime

import pytest

import azarashi
from azarashi.decoders.qzss import base
from azarashi.decoders.qzss.context import Frame
from qzqsm import nmea_checksum
from qzqsm import sentence
from qzqsm import sfrbx
from qzqsm import ubx
from qzqsm import with_fields
from samples import EEW
from samples import EEW_HEX


def _nmea(body):
    """A sentence with a valid checksum around any body, so that the checks after the checksum are reached."""
    return f'${body}*{nmea_checksum(body)}'


def _error(msg, msg_format='nmea'):
    with pytest.raises(azarashi.AzarashiInvalidMessageError) as excinfo:
        azarashi.decode(msg, msg_format)
    return excinfo.value.message


# NMEA

@pytest.mark.parametrize('msg, message', [
    (' \r\n', 'Too Short Sentence: expected 76 characters, but got 0'),  # a blank line
    (EEW[:-1], 'Too Short Sentence: expected 76 characters, but got 75'),
    (EEW + '0', 'Too Long Sentence: expected 76 characters, but got 77'),
    (EEW.replace('*', ','), 'Checksum Not Found'),
    (EEW[:-4] + '**05', 'Checksum Not Found'),
    (EEW[:-4] + '*005', 'Invalid Checksum Length: expected 2 characters, but got 3'),
    (EEW[:-2] + 'ZZ', 'Invalid Checksum'),
    (EEW[:-2] + '+' + EEW[-1], 'Invalid Checksum'),
    (EEW[:-2] + '00', 'Checksum Mismatch: expected 05, but got 00'),
    (_nmea('QZQSM;55,' + EEW_HEX), 'Invalid Sentence'),
    (_nmea('GPQSM,55,' + EEW_HEX), 'Unknown Message Header: $GPQSM'),
    (_nmea('QZQSM,5,0' + EEW_HEX), 'Invalid Satellite ID: 5'),
    (_nmea('QZQSM,AB,' + EEW_HEX), 'Invalid Satellite ID: AB'),
    (_nmea('QZQSM,-5,' + EEW_HEX), 'Invalid Satellite ID: -5'),
    (_nmea('QZQSM,55,' + EEW_HEX[:-1] + 'G'), 'Invalid Message'),
])
def test_nmea_rejects(msg, message):
    assert _error(msg) == message


def test_nmea_ignores_what_follows_the_sentence():
    assert azarashi.decode(EEW + ' 12:34:56\r\n') == azarashi.decode(EEW)


@pytest.mark.parametrize('satellite_id', [55, 56, 57, 58, 61])
def test_nmea_satellite(satellite_id):
    report = azarashi.decode(with_fields(EEW.replace(',55,', f',{satellite_id},'), []))
    assert (report.satellite_id, report.satellite_prn) == (satellite_id, satellite_id | 0x80)
    assert report.nmea.startswith(f'$QZQSM,{satellite_id},')


@pytest.mark.parametrize('msg, msg_format', [(EEW.encode() + b'\r\n', 'nmea'), (EEW_HEX.encode() + b'\n', 'hex')])
def test_text_formats_take_a_line_of_bytes(msg, msg_format):  # as pySerial's readline() gives it
    report = azarashi.decode(msg, msg_format)
    assert report == azarashi.decode(EEW)
    assert isinstance(report.sentence, str)


@pytest.mark.parametrize('msg, msg_format, message', [
    (b'\xff' * 76, 'nmea', 'Checksum Not Found'),
    (b'\xff' * 63, 'hex', 'Invalid Message'),
    ('7' + '0' * 32, 'net', 'Invalid Packet: expected bytes'),
])
def test_wrong_kind_of_input_is_a_decoder_error(msg, msg_format, message):
    assert _error(msg, msg_format) == message


# hex

@pytest.mark.parametrize('msg, message', [
    (' \n', 'Too Short Sentence: expected 63 characters, or 40 for EWSS, but got 0'),
    (EEW_HEX[:-1], 'Too Short Sentence: expected 63 characters, or 40 for EWSS, but got 62'),
    (EEW_HEX + '0', 'Too Long Sentence: expected 63 characters, but got 64'),
    (EEW_HEX[:-1] + 'G', 'Invalid Message'),
    (EEW_HEX[:30] + '  ' + EEW_HEX[32:], 'Invalid Message'),  # bytes.fromhex() would skip the spaces
])
def test_hex_rejects(msg, message):
    assert _error(msg, 'hex') == message


def test_hex_has_no_satellite():
    report = azarashi.decode(EEW_HEX + '\n', 'hex')
    assert (report.satellite_id, report.satellite_prn, report.satellite_svid) == (None, None, None)
    assert report.nmea == with_fields(EEW.replace(',55,', ',00,'), [])
    assert report == azarashi.decode(EEW)
    again = azarashi.decode(report.nmea)
    assert (again.satellite_id, again.satellite_prn, again.nmea) == (None, None, report.nmea)


# net

PACKET = {'message_type': 'DCR', 'message': EEW_HEX, 'timestamp': '2025-12-30T06:53:15.5Z', 'satellite_prn': 185, 'satellite_svid': 3}


def packet(**changes):
    """The packet with other values, or without the keys whose value is ... ."""
    return json.dumps({key: value for key, value in (PACKET | changes).items() if value is not ...}).encode()


def test_net_takes_a_packet():
    report = azarashi.decode(packet(), 'net')
    assert report == azarashi.decode(EEW)
    assert report.timestamp == datetime(2025, 12, 30, 6, 53, 15, 500000, UTC)
    assert (report.satellite_id, report.satellite_prn, report.satellite_svid) == (57, 185, 3)
    assert report.sentence == packet().decode()


def test_net_takes_a_packet_without_what_is_not_known_and_with_what_a_later_version_adds():
    stamp = datetime.now(UTC)
    report = azarashi.decode(packet(timestamp=..., satellite_prn=..., satellite_svid=..., new={'a': [1]}), 'net')
    assert report == azarashi.decode(EEW) and stamp <= report.timestamp <= datetime.now(UTC)
    assert (report.satellite_id, report.satellite_prn, report.satellite_svid) == (None, None, None)


@pytest.mark.parametrize('sent, given, expected', [
    ('2025-12-30T15:53:15+09:00', None, datetime(2025, 12, 30, 6, 53, 15, tzinfo=UTC)),
    ('2025-12-30T15:53:15Z', datetime(2026, 1, 2, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)),  # what the caller gives comes first
])
def test_the_time_of_a_packet(sent, given, expected):
    assert azarashi.decode(packet(timestamp=sent), 'net', timestamp=given).timestamp == expected


@pytest.mark.parametrize('sent', [
    '1970-01-01T00:00:00Z', '2000-01-01T00:00:00Z', '9999-01-01T00:00:00Z',  # a clock that is not set
    None, 'yesterday', 1767077595, '2025-12-30T06:53:15', '2016-12-31T23:59:60Z', '0001-01-01T00:00:00+09:00',
])
def test_a_time_that_cannot_be_used_does_not_lose_the_message(sent):
    stamp = datetime.now(UTC)
    assert stamp <= azarashi.decode(packet(timestamp=sent), 'net').timestamp <= datetime.now(UTC)


@pytest.mark.parametrize('key', ['satellite_prn', 'satellite_svid'])
@pytest.mark.parametrize('sent, expected', [
    (57, 57), (255, 255),  # also a number that azarashi does not know
    (None, None), ('185', None), (True, None), (185.0, None), (-1, None), (256, None), (10 ** 4000, None), ([185], None),
])
def test_no_satellite_number_loses_the_message(key, sent, expected):
    report = azarashi.decode(packet(**{key: sent}), 'net')
    assert report == azarashi.decode(EEW) and getattr(report, key) == expected
    report.to_ndjson()


def test_satellite_0_is_one_that_is_not_known():
    archive = bytes(1) + bytes.fromhex('98800000') + azarashi.decode(EEW).message
    for report in (azarashi.decode(packet(satellite_prn=0), 'net'), azarashi.decode_stream(io.BytesIO(archive), 'l1s')):
        assert report == azarashi.decode(EEW) and report.nmea.startswith('$QZQSM,00,')
        assert (report.satellite_id, report.satellite_prn) == (None, None)


def test_a_warning_of_a_galileo_satellite_that_is_new_is_not_lost():
    ewss = {'message_type': 'EWSS', 'message': '00D848E8835808C5BF27865C1CCF02A706F60000', 'satellite_prn': 37}
    assert azarashi.decode(json.dumps(ewss).encode(), 'net').satellite_prn == 37


@pytest.mark.parametrize('msg, message', [
    (b'', 'Empty Message'),
    (bytes((55,)) + bytes(31), 'Invalid Packet: not JSON'),
    (EEW.encode(), 'Invalid Packet: not JSON'),
    (b'{"message_type":"DCR"', 'Invalid Packet: not JSON'),
    (b'{"a":' * 5000, 'Invalid Packet: not JSON'),
    (b'{"satellite_prn":' + b'1' * 5000 + b'}', 'Invalid Packet: not JSON'),  # more digits than Python converts
    (b'{\xff}', 'Invalid Packet: not JSON'),
    (b'{}', 'Unknown message_type: None'),
    (packet(message_type='SAR'), "Unknown message_type: 'SAR'"),
    (packet(message_type=['DCR']), "Unknown message_type: ['DCR']"),
    (packet(message_type='DCX'), 'The message_type is DCX, but the Message is DCR'),
    (packet(message_type='EWSS'), 'Invalid message: expected 40 hexadecimal digits'),
    (packet(message=...), 'Invalid message: expected 63 hexadecimal digits'),
    (packet(message=EEW_HEX + '0'), 'Invalid message: expected 63 hexadecimal digits'),
    (packet(message=EEW_HEX[:-1] + ' '), 'Invalid message: expected 63 hexadecimal digits'),
    (packet(message=EEW_HEX[:-1] + '\n'), 'Invalid message: expected 63 hexadecimal digits'),
])
def test_net_rejects(msg, message):
    assert _error(msg, 'net') == message


# the packets of azarashi 0.17

def test_net_carries_the_satellite():
    report = azarashi.decode(bytes((58,)) + azarashi.decode(EEW).message, 'net')
    assert (report.satellite_id, report.satellite_prn, report.satellite_svid) == (58, 186, None)
    assert report.nmea == with_fields(EEW.replace(',55,', ',58,'), [])  # with the checksum recomputed


@pytest.mark.parametrize('satellite_id', [9, 32])
def test_a_satellite_id_can_be_the_byte_of_white_space(satellite_id):
    report = azarashi.decode(bytes((satellite_id,)) + azarashi.decode(EEW).message, 'net')
    assert report.satellite_id == satellite_id
    assert azarashi.decode(report.nmea).nmea == report.nmea


def test_net_takes_the_prn_for_the_satellite_id():
    report = azarashi.decode(bytes((183,)) + azarashi.decode(EEW).message, 'net')
    assert (report.satellite_id, report.satellite_prn) == (55, 183)
    assert azarashi.decode(report.nmea) == report


@pytest.mark.parametrize('msg, msg_format', [
    (bytes((55,)) + azarashi.decode(EEW).message, 'net'), (sfrbx(EEW), 'ublox'), (EEW.encode(), 'nmea'), (EEW_HEX.encode(), 'hex')])
def test_a_report_does_not_change_with_the_bytearray_it_was_read_from(msg, msg_format):
    stamp, buffer = datetime.now(UTC), bytearray(msg)
    report = azarashi.decode(buffer, msg_format, timestamp=stamp)
    buffer[:] = bytes(len(buffer))
    assert report.get_params() == azarashi.decode(msg, msg_format, timestamp=stamp).get_params()
    assert hash(report) == hash(azarashi.decode(EEW)) and not isinstance(report.message_header, bytearray)


# u-blox

def _sfrbx_payload(frame):
    return frame[6:-2]


@pytest.mark.parametrize('frame, message', [
    (b'\xB5\x62\x02\x14' + sfrbx(EEW)[4:], "Unknown Message Header: b'\\xb5b\\x02\\x14'"),
    (ubx(b'\x02\x13', bytes((5, 0, 1, 0, 8, 0))), 'Too Short Sentence: expected at least 16 bytes, but got 14'),
    (sfrbx(EEW)[:-1] + b'\x00', 'Checksum Mismatch: expected '),
    (sfrbx(EEW, gnss=0), 'This Sentence is not from QZSS: expected GNSS ID 5, but got 0'),
    (sfrbx(EEW, sig=0), 'The Sentence is not an L1S Signal: expected Signal ID 1, but got 0'),
    (sfrbx(EEW, num_words=9), 'Invalid Message Length: expected 44 bytes for 9 data words, but got 40'),
    (ubx(b'\x02\x13', _sfrbx_payload(sfrbx(EEW, num_words=7))[:-4]),
     'Invalid Message Length: expected at least 8 data words, but got 7'),
])
def test_ublox_rejects(frame, message):
    assert _error(frame, 'ublox').startswith(message)


def test_ublox_checksum_mismatch_names_both_checksums():
    frame = sfrbx(EEW)
    broken = frame[:-2] + bytes((frame[-2] ^ 1, frame[-1]))
    assert _error(broken, 'ublox') == f'Checksum Mismatch: expected {frame[-2]:02X}{frame[-1]:02X}, ' \
                                      f'but got {broken[-2]:02X}{broken[-1]:02X}'


@pytest.mark.parametrize('declared_length', [8, 39, 44, 296])
def test_ublox_rejects_inconsistent_declared_length(declared_length):
    frame = bytearray(sfrbx(EEW))
    frame[4:6] = declared_length.to_bytes(2, 'little')
    # Keep the checksum valid so that only the inconsistent length makes this invalid.
    ck_a = ck_b = 0
    for value in frame[2:-2]:
        ck_a = (ck_a + value) & 0xff
        ck_b = (ck_b + ck_a) & 0xff
    frame[-2:] = bytes((ck_a, ck_b))
    assert _error(bytes(frame), 'ublox') == \
        f'Payload Length Mismatch: declared {declared_length} bytes, but got 40'


@pytest.mark.parametrize('sv, satellite_prn', [
    (1, 183), (2, 184), (3, 185), (4, 186), (7, 189),
    (0, None), (5, None), (6, None), (8, None), (255, None),  # no PRN is assigned to these svIds
])
def test_ublox_satellite(sv, satellite_prn):
    report = azarashi.decode(sfrbx(EEW, sv=sv), 'ublox')
    satellite_id = None if satellite_prn is None else satellite_prn & 0x3f
    assert (report.satellite_prn, report.satellite_id) == (satellite_prn, satellite_id)
    assert report.satellite_svid == sv  # what the receiver said, whether or not it has a PRN number
    assert report.nmea.startswith(f'$QZQSM,{satellite_id or 0:02},')  # 00 is for an unknown satellite


def test_ublox_ignores_extra_data_words():
    frame = ubx(b'\x02\x13', _sfrbx_payload(sfrbx(EEW, num_words=9)) + bytes(4))
    assert azarashi.decode(frame, 'ublox') == azarashi.decode(EEW)


def test_ublox_clears_the_bits_after_the_message():
    frame = bytearray(sfrbx(EEW))
    frame[14 + 28] |= 0x3f  # the least significant byte of the last word: 2 message bits and 6 padding bits
    report = azarashi.decode(ubx(b'\x02\x13', _sfrbx_payload(bytes(frame))), 'ublox')
    assert report.message == azarashi.decode(EEW).message


# the checks after the framing

@pytest.mark.parametrize('msg, message', [
    (EEW[:-4] + ('0' if EEW[-4] != '0' else '1') + '*' + nmea_checksum(EEW[1:-4] + ('0' if EEW[-4] != '0' else '1')),
     'CRC Mismatch: expected 1510FF, but got 1510FC'),
    (sentence([(0, 8, 0x53), (8, 6, 42)]), 'The Message is not DCR or DCX: expected Message Type 43 or 44, but got 42'),
    (sentence([(0, 8, 0x53), (8, 6, 0)]), 'The Message is not DCR or DCX: expected Message Type 43 or 44, but got 0'),
])
def test_message_rejects(msg, message):
    assert _error(msg) == message


@pytest.mark.parametrize('preamble, name', [
    (0x53, 'A'), (0x9A, 'B'), (0xC6, 'C'),
    (0x00, 'Undefined Preamble (Code: 0)'),  # not an error, since a later edition may add patterns; the CRC still applies
])
def test_preamble(preamble, name):
    assert azarashi.decode(with_fields(EEW, [(0, 8, preamble)])).preamble == name


def test_decoder_base_is_abstract():
    context = Frame(sentence=EEW, message=b'', timestamp=datetime.now(UTC))
    with pytest.raises(azarashi.AzarashiNotImplementedError) as excinfo:
        base.ContextDecoder(context).decode()
    assert str(excinfo.value) == 'Decoder Not Implemented'


def test_extract_field_matches_the_bit_string():
    rng = random.Random(250)

    for _ in range(20):
        bits = rng.getrandbits(250)
        decoder = base.ContextDecoder(Frame(
            sentence='', message=(bits << 6).to_bytes(32, 'big'), timestamp=datetime.now(UTC)))
        for pos in range(250):
            for size in range(1, min(64, 250 - pos) + 1):
                assert decoder.extract_field(pos, size) == bits >> (250 - pos - size) & (1 << size) - 1, (pos, size)


# a table that has gained a code which the decoders were not taught

def test_a_message_type_the_table_knows_but_no_decoder_takes(monkeypatch):
    from azarashi.definitions.qzss.l1s import message_types
    monkeypatch.setitem(message_types, 45, 'DCZ')  # a message type of some later edition
    with pytest.raises(azarashi.AzarashiInvalidMessageError) as excinfo:
        azarashi.decode(with_fields(EEW, [(8, 6, 45)]))
    assert excinfo.value.message == 'Unsupported Message Type: 45'


def test_a_disaster_category_the_table_knows_but_no_decoder_takes(monkeypatch):
    from azarashi.definitions.qzss.dcr.disaster_category import disaster_category
    from azarashi.definitions.qzss.dcr.disaster_category import disaster_category_en
    monkeypatch.setitem(disaster_category, 7, '高潮')  # category 7 is not assigned yet
    monkeypatch.setitem(disaster_category_en, 7, 'Storm Surge')
    with pytest.raises(azarashi.AzarashiInvalidMessageError) as excinfo:
        azarashi.decode(with_fields(EEW, [(17, 4, 7)]))
    assert excinfo.value.message == 'Unsupported Disaster Category: 高潮'
