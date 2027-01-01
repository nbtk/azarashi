"""What the commands say when the input gives no message."""
import io
import sys
import threading

import pytest

import azarashi
from azarashi import _input_watch
from azarashi.__main__ import main
from azarashi._input_watch import InputWatch
from azarashi.network import transmitter
from ewss import ITALY
from ewss import pages
from ewss import rmc
from ewss import warning
from qzqsm import sfrbx
from qzqsm import ubx
from samples import EEW

ALL = ('DCR', 'DCX', 'EWSS')
L1S = sfrbx(EEW)
E1B = b''.join(warning(**ITALY))
OTHER_SFRBX = sfrbx(EEW, sig=0)  # L1 C/A of QZSS
NMEA = rmc(0)
NO_TIME = b'$GNVTG,,T,,M,0.010,N,0.019,K,A*3A\r\n'
QZQSM = EEW.encode() + b'\r\n'
NOISE = bytes(range(256)) * 20

BAUD = 'no message in the input: the data is neither NMEA nor UBX; check the format'
SFRBX = 'no message in the input: the data has no UBX-RXM-SFRBX; turn on its output in the receiver'
AS_UBLOX = 'no message in the input: the data has UBX-RXM-SFRBX; give ublox as the format'
AS_NMEA = 'no message in the input: the data has QZQSM or GARLM sentences; give nmea as the format'
NO_SENTENCE = ('no message in the input: the data has no QZQSM or GARLM sentence; '
               'check the antenna and the settings of the receiver')
SIGNAL = 'no signal for {} in the input: UBX-RXM-SFRBX has no {}; check the antenna, and that the receiver has the signal turned on'
NO_L1S = SIGNAL.format('DCR, DCX', 'L1S of QZSS')
NO_E1B = SIGNAL.format('EWSS', 'E1-B of Galileo')
TIME = 'no time for EWSS in the input: the data has no date and time; turn on the output of RMC or UBX-NAV-PVT in the receiver'


def _told(data, msg_format, message_types=ALL, named=False, size=700):
    told = []
    watch = InputWatch(io.BytesIO(data), msg_format, message_types, named, told.append)
    while watch.read(size):
        pass
    watch.tell_at_end()
    watch.tell_at_end()  # never twice
    watch.close()
    return told


@pytest.mark.parametrize('msg_format, data, expected', [
    ('ublox', b'', []),
    ('ublox', NOISE, [BAUD]),
    ('ublox', L1S[:-1] + b'\x00', [BAUD]),  # a wrong checksum
    ('ublox', NMEA, [SFRBX]),
    ('ublox', ubx(b'\x01\x07', bytes(92)), [SFRBX]),
    ('ublox', QZQSM, [AS_NMEA]),
    ('ublox', OTHER_SFRBX, [NO_L1S]),
    ('ublox', NMEA + E1B, [NO_L1S]),  # nothing is shown but for a warning of EWSS
    ('ublox', L1S, []),
    ('ublox', NOISE + L1S + NOISE, []),
    ('nmea', NOISE, [BAUD]),
    ('nmea', QZQSM.replace(b'*05', b'*06'), [BAUD]),
    ('nmea', NMEA, [NO_SENTENCE]),
    ('nmea', NMEA + L1S, [AS_UBLOX]),
    ('nmea', NMEA + QZQSM, []),
    ('hex', NMEA + L1S, [AS_UBLOX]),
    ('hex', QZQSM, [AS_NMEA]),
    ('hex', b'no message\n', []),  # the command reports the line itself
    ('l1s', L1S, [AS_UBLOX]),
    ('l1s', NOISE, []),
])
def test_what_is_told_of_an_input_without_messages(msg_format, data, expected):
    assert _told(data, msg_format) == expected


@pytest.mark.parametrize('message_types, data, expected', [
    (('EWSS',), NMEA + E1B, []),  # no warning is no fault
    (('EWSS',), NMEA + L1S, [NO_E1B]),
    (('EWSS',), E1B + NO_TIME, [TIME]),
    (('DCR', 'EWSS'), NMEA + L1S, [NO_E1B]),
    (('DCR', 'EWSS'), NMEA + E1B, [SIGNAL.format('DCR', 'L1S of QZSS')]),
    (ALL, NMEA + OTHER_SFRBX, [SIGNAL.format('DCR, DCX, EWSS', 'L1S of QZSS and no E1-B of Galileo')]),
    (('DCR', 'DCX'), L1S, []),
])
def test_the_signals_of_the_kinds_that_were_named_are_looked_for(message_types, data, expected):
    assert _told(data, 'ublox', message_types, named=True) == expected


@pytest.mark.parametrize('at', range(_input_watch._BLOCK - len(L1S) - 1, _input_watch._BLOCK + 1, 7))
def test_a_frame_between_two_blocks_is_seen(at):
    assert _told(bytes(at) + L1S + bytes(at), 'ublox', size=_input_watch._BLOCK) == []


def test_pages_without_a_message_are_the_signal_too():
    assert _told(NMEA + b''.join(pages('0' * 160)), 'ublox', ('EWSS',), named=True) == []


class _Port:
    """A serial port that gives its data, and then waits until the test ends."""

    baudrate = 9600

    def __init__(self, data, ended):
        self._data, self._ended = io.BytesIO(data), ended

    def read(self, size=1):
        return self._data.read(size) or self._ended.wait(10) and b''


@pytest.mark.parametrize('data, expected', [
    (b'', 'no data in 0.2 seconds: check the connection and the power of the receiver'),
    (b'\x80\x00 without the end of a line', 'no message in 0.2 seconds: the data is neither NMEA nor UBX; check the baud rate (-b)'),
    (QZQSM, None),
])
def test_it_is_told_while_the_reader_waits(monkeypatch, data, expected):
    monkeypatch.setattr(_input_watch, 'SECONDS', 0.2)
    told, ended, called = [], threading.Event(), threading.Event()
    watch = InputWatch(_Port(data, ended), 'nmea', ALL, False, lambda text: (told.append(text), called.set()))
    lines = []
    reader = threading.Thread(target=lambda: lines.extend(iter(watch.readline, b'')), daemon=True)
    reader.start()
    assert called.wait(5 if expected else 0.6) is (expected is not None)
    assert told == ([expected] if expected else [])
    ended.set()
    reader.join(5)
    assert lines == ([data] if data else [])


def test_the_command_tells_it_before_the_end_and_succeeds(monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['azarashi', 'ublox'])
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(NMEA)))
    assert main() == 0
    out, err = capsys.readouterr()
    assert out == '' and err == f'# {SFRBX}\n\nEncountered EOF\n\n'


def test_the_command_says_nothing_of_messages_that_it_was_told_to_leave_out(monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['azarashi', 'ublox', '-m', 'dcx'])
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(L1S)))
    assert main() == 0
    assert capsys.readouterr() == ('', 'Encountered EOF\n\n')


def test_the_transmitter_tells_it_too(monkeypatch, caplog):
    monkeypatch.setattr(sys, 'argv', ['transmitter', '-d', '127.0.0.1'])  # the format is nmea when -t is forgotten
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(L1S)))
    assert transmitter.main() == 0
    assert [r.getMessage() for r in caplog.records if r.levelname == 'WARNING'] == [AS_UBLOX]


def test_the_samples_are_what_they_are_named():
    assert azarashi.decode(L1S, 'ublox').message_type == 'DCR' and azarashi.decode(E1B, 'ublox').message_type == 'EWSS'
