"""The L1S archive: a byte of PRN, then a record of GPS time and L1S message for each second."""
import datetime
import io
import random
import sys

import pytest

import azarashi
from azarashi import __main__ as cli
from azarashi.decoders.l1s import Decoder
from azarashi.decoders.l1s import _gps_to_utc
from qzqsm import set_fields
from qzqsm import with_crc
from samples import EEW
from samples import L_ALERT

PRN = 184  # QZS-2
WEEK, SECOND = 2436, 345618  # 2026-09-17 00:00:00 UTC, 18 seconds of GPS time ahead of it
START = datetime.datetime(2026, 9, 17, tzinfo=datetime.UTC)
AUGMENTATION = (with_crc(set_fields(0, [(0, 8, 0x53), (8, 6, 50)])) << 6).to_bytes(32, 'big')  # message type 50: not DCR or DCX


def _record(message, second=SECOND, week=WEEK):
    return (week << 20 | second).to_bytes(4, 'big') + message


def _message(sentence):
    return azarashi.decode(sentence).message


def archive(*records, prn=PRN):
    return bytes((prn,)) + b''.join(records)


class OneByte:
    """A stream read one byte at a time, as pySerial is."""

    def __init__(self, data):
        self._data = io.BytesIO(data)

    def read(self, size):
        return self._data.read(size)


def test_each_message_takes_its_satellite_and_time_from_the_archive():
    report = azarashi.decode_stream(io.BytesIO(archive(_record(_message(EEW), SECOND + 5))), 'l1s')
    assert report == azarashi.decode(EEW)
    assert report.timestamp == START + datetime.timedelta(seconds=5)
    assert (report.satellite_prn, report.satellite_id) == (PRN, PRN & 0x3f)
    assert report.nmea.startswith('$QZQSM,56,')  # the satellite id of PRN 184


def test_the_json_gives_the_satellite_and_the_time_of_the_archive():
    record = azarashi.decode_stream(io.BytesIO(archive(_record(_message(EEW)))), 'l1s').to_json_dict()
    assert record['reception']['satellite_prn'] == PRN
    assert record['reception']['at'] == '2026-09-17T00:00:00.000Z'


def test_records_that_are_not_dcr_or_dcx_are_passed_over():
    stream = io.BytesIO(archive(_record(AUGMENTATION), _record(AUGMENTATION, SECOND + 1),
                                _record(_message(L_ALERT), SECOND + 2)))
    report = azarashi.decode_stream(stream, 'l1s', message_types=('DCR', 'DCX'))
    assert report == azarashi.decode(L_ALERT)
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(stream, 'l1s', message_types=('DCR', 'DCX'))


def test_a_record_with_a_crc_mismatch_shows_the_record():
    message = _message(EEW)
    broken = message[:-1] + bytes((message[-1] ^ 0x40,))  # the last bit of the CRC
    with pytest.raises(azarashi.AzarashiInvalidMessageError, match='CRC Mismatch') as excinfo:
        azarashi.decode_stream(io.BytesIO(archive(_record(broken))), 'l1s')
    assert excinfo.value.instance.sentence == bytes((PRN,)) + _record(broken)  # what str() shows
    assert excinfo.value.instance.nmea == ''
    assert '$QZQSM' not in str(excinfo.value)


def test_the_prn_is_read_once_per_stream():
    stream = io.BytesIO(archive(_record(_message(EEW)), _record(_message(EEW), SECOND + 1)))
    first = azarashi.decode_stream(stream, 'l1s')
    second = azarashi.decode_stream(stream, 'l1s')
    assert (first.satellite_prn, second.satellite_prn) == (PRN, PRN)
    assert second.timestamp - first.timestamp == datetime.timedelta(seconds=1)


def test_a_stream_read_a_byte_at_a_time():
    report = azarashi.decode_stream(OneByte(archive(_record(AUGMENTATION), _record(_message(EEW), SECOND + 1))), 'l1s')
    assert report == azarashi.decode(EEW) and report.satellite_prn == PRN


def test_an_archive_read_again_from_its_start_after_a_reset():
    stream = io.BytesIO(archive(_record(_message(EEW)), _record(_message(EEW), SECOND + 1)))
    first = azarashi.decode_stream(stream, 'l1s')
    stream.seek(0)
    azarashi.reset_reading_state(stream, 'l1s')
    assert azarashi.decode_stream(stream, 'l1s') == first
    assert first.timestamp == START


def test_another_archive_after_a_reset_gives_its_own_prn():
    stream = OneByte(archive(_record(_message(EEW))))
    azarashi.decode_stream(stream, 'l1s')
    stream._data = io.BytesIO(archive(_record(_message(EEW), SECOND - 60), prn=189))
    azarashi.reset_reading_state(stream, 'l1s')
    report = azarashi.decode_stream(stream, 'l1s')
    assert (report.satellite_prn, report.timestamp) == (189, START - datetime.timedelta(seconds=60))


def _read_all(stream):
    reports, errors = [], []
    while True:
        try:
            reports.append(azarashi.decode_stream(stream, 'l1s'))
        except azarashi.AzarashiNoMoreData:
            return reports, errors
        except azarashi.AzarashiInvalidMessageError as e:
            errors.append(e.message)


OUT_OF_STEP = 'Record Out of Step: the rest of the archive cannot be read'


@pytest.mark.parametrize('at', range(0, 36, 5))
@pytest.mark.parametrize('added', [None, b'\0', b'\xff'], ids=['lost', 'zero added', 'ones added'])
def test_a_byte_lost_or_added_ends_the_reading_with_an_error(at, added):
    records = [_record(_message(EEW), SECOND + i) for i in range(10)]
    records[4] = records[4][:at] + (added or b'') + records[4][at + (added is None):]
    reports, errors = _read_all(io.BytesIO(archive(*records)))
    times = [report.timestamp for report in reports]  # the damaged one is sound when only its spare bits changed
    assert times[:4] == [START + datetime.timedelta(seconds=i) for i in range(4)] and len(times) <= 5
    assert errors[-1] == OUT_OF_STEP and len(errors) <= 2  # the first can be of the CRC


def test_what_is_out_of_step_among_the_records_that_are_passed_over_is_told():
    records = [_record(AUGMENTATION, SECOND + i) for i in range(10)]
    records[4] = records[4][1:]
    assert _read_all(io.BytesIO(archive(*records))) == ([], [OUT_OF_STEP])


@pytest.mark.parametrize('bit', range(36 * 8))
def test_a_damaged_bit_costs_no_other_record(bit):
    records = [_record(_message(EEW), SECOND + i) for i in range(6)]
    records[2] = (int.from_bytes(records[2], 'big') ^ 1 << bit).to_bytes(36, 'big')
    reports, errors = _read_all(io.BytesIO(archive(*records)))
    sound = {START + datetime.timedelta(seconds=i) for i in (0, 1, 3, 4, 5)}
    assert sound <= {report.timestamp for report in reports} and len(errors) <= 1


@pytest.mark.parametrize('data', [random.Random(2).randbytes(30000), b'This is a text. ' * 200], ids=['random', 'text'])
def test_a_file_that_is_no_archive_gives_an_error(data):
    reports, errors = _read_all(io.BytesIO(data))
    assert reports == [] and 1 <= len(errors) <= 2 and errors[-1] == OUT_OF_STEP


def test_another_archive_on_the_same_stream_after_a_disconnection_begins_with_its_prn():
    class Device:
        def __init__(self):
            self.data = io.BytesIO()

        def read(self, size):
            if data := self.data.read(size):
                return data
            raise OSError('the device was unplugged')

    device = Device()
    for prn, second in ((184, SECOND), (189, SECOND - 5000)):
        device.data = io.BytesIO(archive(*(_record(_message(EEW), second + i) for i in range(3)), prn=prn))
        assert [azarashi.decode_stream(device, 'l1s').satellite_prn for _ in range(3)] == [prn] * 3
        with pytest.raises(azarashi.AzarashiDisconnectedError):
            azarashi.decode_stream(device, 'l1s')


def test_a_record_with_a_preamble_the_spec_does_not_define_is_read():
    message = bytes((0xFF,)) + _message(EEW)[1:]  # not A, B or C: a later edition may add patterns
    reports, errors = _read_all(io.BytesIO(archive(_record(message), _record(_message(EEW), SECOND + 1))))
    assert not any(e == OUT_OF_STEP for e in errors)
    assert reports[-1].timestamp == START + datetime.timedelta(seconds=1)


@pytest.mark.parametrize('data', [b'', bytes((PRN,)), archive(_record(_message(EEW))[:20])],
                         ids=['empty', 'the PRN alone', 'a record cut short'])
def test_the_end_of_the_archive_ends_the_reading(data):
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(io.BytesIO(data), 'l1s')


def test_a_second_past_the_week_is_a_message_that_cannot_be_read():
    stream = io.BytesIO(archive(_record(_message(EEW), 604800), _record(_message(EEW))))
    with pytest.raises(azarashi.AzarashiInvalidMessageError, match='Invalid Second of the Week'):
        azarashi.decode_stream(stream, 'l1s')
    assert azarashi.decode_stream(stream, 'l1s').timestamp == START  # reading on reaches the next record


def test_a_record_of_another_length_is_a_message_that_cannot_be_read():
    record = bytes((PRN,)) + _record(_message(EEW))
    with pytest.raises(azarashi.AzarashiInvalidMessageError) as excinfo:
        Decoder(record[:-1]).decode()  # the stream reads whole records: only a direct call gives another length
    assert excinfo.value.message == 'Invalid Record Length: expected 37 bytes, but got 36'


def test_gps_time_is_utc_behind_the_leap_seconds():
    assert _gps_to_utc(WEEK, SECOND) == START
    assert _gps_to_utc(1930, 18) == datetime.datetime(2017, 1, 1, tzinfo=datetime.UTC)
    assert _gps_to_utc(1930, 17) is None  # before the GPS-UTC offsets the table knows


def test_a_time_before_the_offsets_known_is_a_message_that_cannot_be_read():
    with pytest.raises(azarashi.AzarashiInvalidMessageError, match='Time Before the GPS-UTC Offsets Known'):
        azarashi.decode_stream(io.BytesIO(archive(_record(_message(EEW), 0, week=1930))), 'l1s')


def test_a_timestamp_is_refused_before_anything_is_read():
    stream = io.BytesIO(archive(_record(_message(EEW))))
    with pytest.raises(azarashi.AzarashiUnsupportedFormatError, match='gives the time of every message'):
        azarashi.decode_stream(stream, 'l1s', timestamp=START)
    assert stream.tell() == 0


def test_decode_refuses_a_record_alone():
    with pytest.raises(azarashi.AzarashiUnsupportedFormatError, match='use decode_stream'):
        azarashi.decode(archive(_record(_message(EEW))), 'l1s')


def test_the_archive_is_read_as_bytes():
    with pytest.raises(azarashi.AzarashiArgumentTypeError, match='open the stream in binary mode'):
        azarashi.decode_stream(io.StringIO('text'), 'l1s')


def _cli(monkeypatch, capsys, args):
    monkeypatch.setattr(sys, 'argv', ['azarashi', *args])
    code = cli.main()
    return (code, *capsys.readouterr())


def test_the_command_reads_an_archive(monkeypatch, capsys, tmp_path):
    path = tmp_path / 'Q002_20260917.l1s'
    path.write_bytes(archive(_record(AUGMENTATION), _record(_message(EEW), SECOND + 60)))
    code, out, err = _cli(monkeypatch, capsys, ['l1s', '-f', str(path), '--json'])
    report = azarashi.decode_stream(io.BytesIO(archive(_record(_message(EEW)))), 'l1s')
    assert code == 0 and out.count('\n') == 1
    assert '"at":"2026-09-17T00:01:00.000Z"' in out and f'"nmea":"{report.nmea}"' in out


def test_the_command_refuses_a_time_for_an_archive(monkeypatch, capsys, tmp_path):
    path = tmp_path / 'archive.l1s'
    path.write_bytes(archive(_record(_message(EEW))))
    with pytest.raises(SystemExit) as exit_:
        _cli(monkeypatch, capsys, ['l1s', '-f', str(path), '--time', '2026-09-17T00:00:00Z'])
    assert exit_.value.code == 2 and 'gives the time of every message' in capsys.readouterr().err


def test_an_archive_opened_again_does_not_go_on_with_the_bytes_of_before():
    class Port:
        def __init__(self, *reads):
            self.reads = list(reads)

        def read(self, size):
            read = self.reads.pop(0)
            if isinstance(read, OSError):
                raise read
            return read

    data = archive(_record(_message(EEW)))
    port = Port(data[:30], OSError('unplugged'), data)
    with pytest.raises(azarashi.AzarashiDisconnectedError):
        azarashi.decode_stream(port, 'l1s')
    assert azarashi.decode_stream(port, 'l1s') == azarashi.decode(EEW)


def test_the_spare_bits_of_a_record_are_not_of_the_message():
    record = _record(_message(EEW))
    filled = record[:-1] + bytes((record[-1] | 0x3f,))
    clean, spare = (azarashi.decode_stream(io.BytesIO(archive(each)), 'l1s') for each in (record, filled))
    assert spare.message == clean.message == azarashi.decode(EEW).message
