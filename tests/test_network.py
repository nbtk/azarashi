"""azarashi.network transmitter/receiver tests (loopback only)."""
import datetime
import io
import json
import logging
import socket
import subprocess
import sys
import threading
import time

import pytest
import serial

import azarashi
from azarashi.network import receiver
from azarashi.network import transmitter
from ewss import ITALY
from ewss import warning
from qzqsm import sfrbx
from qzqsm import with_fields
from samples import EEW
from samples import EEW_HEX
from samples import L_ALERT


#: the sentence of an EWSS message
EWSS = azarashi.decode(b''.join(warning(**ITALY)), 'ublox').nmea


class _Enough(Exception):
    pass


@pytest.fixture(autouse=True)
def commands_in_threads(monkeypatch):
    monkeypatch.setattr('signal.signal', lambda *_: None)  # which only the main thread can call


@pytest.fixture
def udp_sink():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(('127.0.0.1', 0))
        sock.settimeout(5)
        yield sock


RECEIVED = datetime.datetime(2025, 12, 30, 6, 53, 15, 123456, tzinfo=datetime.UTC)


@pytest.mark.parametrize('msg, msg_format, satellite', [
    (sfrbx(EEW, sv=3), 'ublox', (185, 3)),
    (sfrbx(EEW, sv=6), 'ublox', (None, 6)),  # a satellite without a PRN number in azarashi
    (with_fields(EEW.replace(',55,', ',00,'), []), 'nmea', (None, None)),
    (EEW_HEX, 'hex', (None, None)),
    (L_ALERT, 'nmea', (183, None)),
    (b''.join(warning(svid=11, **ITALY)), 'ublox', (11, 11)),
    (EWSS, 'nmea', (None, None)),
])
def test_a_packet_gives_the_report_again(udp_sink, msg, msg_format, satellite):
    report = azarashi.decode(msg, msg_format, timestamp=RECEIVED)
    transmitter.Transmitter('127.0.0.1', udp_sink.getsockname()[1], socket.AF_INET).handler(report)
    received = azarashi.decode(udp_sink.recv(65535), 'net')
    assert received == report and received.message == report.message
    assert (received.satellite_prn, received.satellite_svid) == satellite == (report.satellite_prn, report.satellite_svid)
    assert received.satellite_id == (report.satellite_id if report.message_type != 'EWSS' else None)
    assert received.to_json_dict()['reception']['at'] == '2025-12-30T06:53:15.123Z'
    assert received.timestamp == RECEIVED and str(received) == str(report)


@pytest.mark.parametrize('prn', [0, 55, 128, 183, 255])
def test_a_report_of_an_archive_with_any_prn_passes(prn):
    archive = bytes((prn,)) + bytes.fromhex('98800000') + azarashi.decode(EEW).message
    report = azarashi.decode_stream(io.BytesIO(archive), 'l1s')
    received = azarashi.decode(transmitter.packet_of(report), 'net')
    assert received == report and received.satellite_prn == report.satellite_prn == (prn or None)


@pytest.mark.parametrize('satellite_id', range(100))
def test_every_satellite_id_of_a_sentence_passes(satellite_id):
    report = azarashi.decode(with_fields(EEW.replace(',55,', f',{satellite_id:02},'), []))
    assert azarashi.decode(transmitter.packet_of(report), 'net').satellite_prn == report.satellite_prn


@pytest.mark.parametrize('first_byte', [0, 55, 183, 193, 255])
def test_a_packet_of_0_17_can_be_sent_on(first_byte):
    report = azarashi.decode(bytes((first_byte,)) + azarashi.decode(EEW).message, 'net')
    assert report.satellite_prn == (first_byte & 0x3f | 0x80 if first_byte else None)
    assert azarashi.decode(transmitter.packet_of(report), 'net').satellite_prn == report.satellite_prn


def test_a_packet_has_the_time_in_utc():
    tokyo = datetime.timezone(datetime.timedelta(hours=9))
    report = azarashi.decode(EEW)
    report.timestamp = datetime.datetime(2026, 9, 17, 12, tzinfo=tokyo)
    assert json.loads(transmitter.packet_of(report))['timestamp'] == '2026-09-17T03:00:00.000000Z'


def test_transmitter_forwards_sentence_after_line_noise(monkeypatch, udp_sink):
    monkeypatch.setattr(sys, 'argv', ['transmitter', '-d', '127.0.0.1', '-p', str(udp_sink.getsockname()[1]),
                                      '-t', 'nmea'])
    stdin = io.BytesIO(b'\xff\xfe\r\n' + EEW.encode() + b'\r\n')
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(stdin, encoding='utf-8', errors='strict'))
    assert transmitter.main() == 0
    assert azarashi.decode(udp_sink.recv(65535), 'net') == azarashi.decode(EEW, 'nmea')


def test_transmitter_stops_when_the_serial_device_is_gone(monkeypatch, udp_sink):
    class Unplugged:
        closed = False

        def readline(self):
            raise serial.SerialException('device reports readiness to read but returned no data')

        def close(self):
            self.closed = True

    stream = Unplugged()
    monkeypatch.setattr('azarashi.input_stream.open_input', lambda path, baudrate=9600: stream)
    monkeypatch.setattr(sys, 'argv', ['transmitter', '-d', '127.0.0.1', '-p', str(udp_sink.getsockname()[1]),
                                      '-t', 'nmea', '-f', '/dev/ttyUSB0'])
    result = []
    thread = threading.Thread(target=lambda: result.append(transmitter.main()), daemon=True)
    thread.start()
    thread.join(5)
    assert result == [1] and stream.closed


@pytest.mark.parametrize('options', [[], ['-u']])  # with -u, the next copy of the alert is relayed
def test_transmitter_survives_a_failed_send(monkeypatch, udp_sink, options):
    sent = []

    def flaky_handler(self, report):
        if not sent:
            sent.append('failed')
            raise OSError('Network is unreachable')
        sent.append(report.message_type)

    monkeypatch.setattr(transmitter.Transmitter, 'handler', flaky_handler)
    monkeypatch.setattr(sys, 'argv', ['transmitter', '-d', '127.0.0.1', '-p', str(udp_sink.getsockname()[1]),
                                      '-t', 'nmea', *options])
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(f'{EEW}\r\n{EEW}\r\n'.encode())))
    assert transmitter.main() == 0
    assert sent == ['failed', 'DCR']


def test_transmitter_relays_every_message(udp_sink):
    xmitter = transmitter.Transmitter('127.0.0.1', udp_sink.getsockname()[1], socket.AF_INET)
    with pytest.raises(EOFError):
        xmitter.start(io.BytesIO(f'{EEW}\r\n{L_ALERT}\r\n{EWSS}\r\n'.encode()), msg_format='nmea')
    received = [azarashi.decode(udp_sink.recv(65535), 'net') for _ in range(3)]
    assert [r.message_type for r in received] == ['DCR', 'DCX', 'EWSS']


@pytest.mark.parametrize('start_kwargs, expected_types', [
    ({}, {'DCR', 'DCX', 'EWSS'}),  # as with decode_stream()
    ({'message_types': ('DCR', 'DCX')}, {'DCR', 'DCX'}),
    ({'message_types': 'DCX'}, {'DCX'}),
    ({'message_types': 'EWSS'}, {'EWSS'}),
])
def test_receiver_filters_message_types(start_kwargs, expected_types):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    received = []

    def callback(report):
        received.append(report.message_type)
        if len(received) == 6:
            raise _Enough

    recver = receiver.Receiver('127.0.0.1', port, address_family=socket.AF_INET)
    thread = threading.Thread(target=lambda: pytest.raises(_Enough, recver.start, callback, **start_kwargs),
                              daemon=True)
    thread.start()
    payloads = [bytes(300), *map(_datagram, (EWSS, EEW, L_ALERT))]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        deadline = time.monotonic() + 5
        while thread.is_alive() and time.monotonic() < deadline:
            for payload in payloads:
                sender.sendto(payload, ('127.0.0.1', port))
            time.sleep(0.01)
    thread.join(1)
    assert not thread.is_alive()
    assert set(received) == expected_types


def test_log_time_is_utc_with_z():
    from azarashi.network.log import _utc_formatter
    record = logging.LogRecord('azarashi', logging.INFO, 'receiver.py', 1, 'hello', None, None)
    record.created, record.msecs = 1789300000.25, 250.0  # 2026-09-13T11:46:40.250 UTC
    assert _utc_formatter().format(record) == '2026-09-13T11:46:40.250Z - INFO - hello'


@pytest.mark.parametrize('args, expected', [([], None), (['-i', 'eth0'], b'eth0\0')])
def test_receiver_passes_bind_iface(monkeypatch, args, expected):
    started = []
    monkeypatch.setattr(receiver.Receiver, 'start', lambda self, **kwargs: started.append(self))
    monkeypatch.setattr(sys, 'argv', ['receiver', *args])
    receiver.main()
    assert started[0].bind_iface == expected


@pytest.mark.parametrize('args, expected', [
    ([], ('DCR', 'DCX', 'EWSS')),  # the command shows all, like the azarashi CLI
    (['-m', 'ewss'], ('EWSS',)),
    (['--message-types', 'dcr,ewss', '-v'], ('DCR', 'EWSS')),
    (['-r', '-v'], ('DCX',)),
    (['-x'], ('DCR',)),
])
def test_receiver_command_filter_options(monkeypatch, args, expected):
    started = []
    monkeypatch.setattr(receiver.Receiver, 'start', lambda self, **kwargs: started.append(kwargs))
    monkeypatch.setattr(sys, 'argv', ['receiver', *args])
    receiver.main()
    assert started[0]['message_types'] == expected


@pytest.mark.parametrize('datagram, warning', [
    (b'hello', "[AzarashiInvalidMessageError] Invalid Packet: not JSON -> b'\\x68\\x65\\x6C\\x6C\\x6F'"),
    (b'{"a":' * 1500, ('[AzarashiInvalidMessageError] Invalid Packet: not JSON -> ' + '{"a":' * 1500)[:1024]),
    (b'', '[AzarashiInvalidMessageError] Empty Message'),
    (bytes((55,)) + bytes(32), '[AzarashiInvalidMessageError] The Message is not DCR or DCX: '
                               "expected Message Type 43 or 44, but got 0 -> b'\\x37" + '\\x00' * 32 + "'"),
])
def test_receiver_skips_datagrams_that_are_not_messages(caplog, datagram, warning):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    recver = receiver.Receiver('127.0.0.1', port, address_family=socket.AF_INET)
    received = []
    payload = bytes((55,)) + azarashi.decode(EEW).message
    with caplog.at_level(logging.WARNING, logger=receiver.logger.name):
        thread = threading.Thread(target=recver.start, args=(received.append,), daemon=True)
        thread.start()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
            deadline = time.monotonic() + 5  # until the socket is bound, datagrams are dropped
            while time.monotonic() < deadline and not (received and warning in [r.getMessage() for r in caplog.records]):
                sender.sendto(datagram, ('127.0.0.1', port))
                sender.sendto(payload, ('127.0.0.1', port))  # right behind it: nothing queued may be lost
                time.sleep(0.01)
        messages = [r.getMessage() for r in caplog.records]
    assert thread.is_alive()
    assert received and received[0] == azarashi.decode(EEW)
    assert warning in messages


def test_receiver_command_keeps_receiving_after_an_empty_datagram(monkeypatch, caplog):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    monkeypatch.setattr(sys, 'argv', ['receiver', '-b', '127.0.0.1', '-p', str(port)])
    payload = bytes((55,)) + azarashi.decode(EEW).message
    with caplog.at_level(logging.INFO, logger=receiver.logger.name):
        thread = threading.Thread(target=receiver.main, daemon=True)
        thread.start()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
            warning = '[AzarashiInvalidMessageError] Empty Message'
            deadline = time.monotonic() + 5  # until the socket is bound, datagrams are dropped
            while time.monotonic() < deadline:
                messages = [r.getMessage() for r in caplog.records]
                if warning in messages and any('緊急地震速報' in m for m in messages[messages.index(warning):]):
                    break
                sender.sendto(b'', ('127.0.0.1', port))
                sender.sendto(payload, ('127.0.0.1', port))
                time.sleep(0.01)
        messages = [r.getMessage() for r in caplog.records]
    assert thread.is_alive()
    assert warning in messages
    assert any('緊急地震速報' in message for message in messages[messages.index(warning):])  # after the empty one


def test_receiver_handlers_log_the_report(caplog):
    report = azarashi.decode(EEW)
    with caplog.at_level(logging.INFO, logger=receiver.logger.name):
        receiver.Receiver.default_handler(report)
        receiver._simple_handler(report)
    verbose, simple = [r.getMessage() for r in caplog.records]
    assert json.loads(verbose.split('\n', 1)[1])['disaster_category'] == '緊急地震速報'
    assert simple == f'\n{report}\n'


@pytest.mark.parametrize('options, handler', [([], receiver._simple_handler), (['-v'], receiver.Receiver.default_handler)])
def test_receiver_command_logs_all_the_fields_with_verbose(monkeypatch, options, handler):
    def start(self, callback=None, unique=False, message_types=None):
        started.append(callback or self.default_handler)

    started = []
    monkeypatch.setattr(receiver.Receiver, 'start', start)
    monkeypatch.setattr(sys, 'argv', ['receiver', *options])
    assert receiver.main() == 0 and started == [handler]


def test_transmitter_command_warns_about_decoder_errors(monkeypatch, caplog, udp_sink, tmp_path):
    record = tmp_path / 'record.nmea'
    data = f'{EEW[:-2]}00\r\n{EEW}\r\n'.encode()
    monkeypatch.setattr(sys, 'argv', ['transmitter', '-d', '127.0.0.1', '-p', str(udp_sink.getsockname()[1]),
                                      '-t', 'nmea', '--record', str(record)])
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(data)))
    with caplog.at_level(logging.WARNING, logger=transmitter.logger.name):
        assert transmitter.main() == 0
    assert [r.getMessage() for r in caplog.records] == [f'[AzarashiInvalidMessageError] Checksum Mismatch: expected 05, but got 00 -> {EEW[:-2]}00']
    assert azarashi.decode(udp_sink.recv(65535), 'net') == azarashi.decode(EEW)
    assert record.read_bytes() == data


@pytest.mark.parametrize('options, expected', [([], ['EWSS', 'DCR']), (['-m', 'dcr,dcx'], ['DCR']), (['-m', 'ewss'], ['EWSS']), (['-t', 'hex'], [])])
def test_the_transmitter_command_sends_every_message_unless_told_otherwise(monkeypatch, udp_sink, options, expected):
    monkeypatch.setattr(sys, 'argv', ['transmitter', '-d', '127.0.0.1', '-p', str(udp_sink.getsockname()[1]), *options])
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(f'{EWSS}\r\n{EEW}\r\n'.encode())))
    assert transmitter.main() == 0
    assert [azarashi.decode(udp_sink.recv(65535), 'net').message_type for _ in expected] == expected


def test_transmitter_command_warns_about_unimplemented_decoders(monkeypatch, caplog):
    errors = [azarashi.AzarashiNotImplementedError('Decoder Not Implemented')]

    def start(self, stream, msg_format, unique, message_types):
        if errors:
            raise errors.pop()
        raise EOFError('Encountered EOF')

    monkeypatch.setattr(transmitter.Transmitter, 'start', start)
    monkeypatch.setattr(sys, 'argv', ['transmitter', '-d', '127.0.0.1'])
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO()))
    with caplog.at_level(logging.WARNING, logger=transmitter.logger.name):
        assert transmitter.main() == 0
    assert [r.getMessage() for r in caplog.records] == ['[AzarashiNotImplementedError] Decoder Not Implemented']


@pytest.mark.parametrize('module', ['azarashi.network.receiver', 'azarashi.network.transmitter'])
def test_network_commands_run_as_modules(module):
    result = subprocess.run([sys.executable, '-m', module, '--help'], capture_output=True, encoding='utf-8', timeout=60)
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith('usage: ')


def test_receiver_binds_to_an_interface_only_on_linux(monkeypatch):
    recver = receiver.Receiver('127.0.0.1', 0, bind_iface='eth0', address_family=socket.AF_INET)
    monkeypatch.setattr(sys, 'platform', 'darwin')
    with pytest.raises(OSError, match='SO_BINDTODEVICE'):
        recver.start()


@pytest.mark.parametrize('command, options', [
    (receiver, ['-b', '192.0.2.1']),  # an address that no machine has
    (receiver, ['-b', 'host.invalid']),
    (transmitter, ['-d', 'host.invalid']),
])
def test_an_address_that_cannot_be_used_is_told_in_a_line(monkeypatch, caplog, command, options):
    monkeypatch.setattr(sys, 'argv', ['command', *options])
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO()))
    assert command.main() == 1
    assert len(caplog.records) == 1 and caplog.records[0].levelname == 'ERROR'


def _loopback_receiver(monkeypatch, datagrams):
    """A receiver whose socket gives these datagrams, and then ends."""
    class Socket(socket.socket):
        left = list(datagrams)

        def recv(self, size):
            if not self.left:
                raise _Enough
            return self.left.pop(0)

    monkeypatch.setattr(receiver.socket, 'socket', Socket)
    return receiver.Receiver('127.0.0.1', 0, address_family=socket.AF_INET)


def _datagram(sentence, **options):
    return transmitter.packet_of(azarashi.decode(sentence, **options))


@pytest.mark.parametrize('unique, expected', [(False, ['DCR', 'DCR', 'DCX', 'DCR']), (True, ['DCR', 'DCX'])])
def test_receiver_leaves_out_duplicates_when_told(monkeypatch, unique, expected):
    received = []
    recver = _loopback_receiver(monkeypatch, map(_datagram, (EEW, EEW, L_ALERT, EEW)))
    with pytest.raises(_Enough):
        recver.start(lambda report: received.append(report.message_type), unique=unique)
    assert received == expected


def test_receiver_delivers_a_message_again_after_the_time_that_unique_gives(monkeypatch):
    first = datetime.datetime(2026, 9, 1, tzinfo=datetime.UTC)
    seconds = [0, 50, 100, 200]  # the third is within a minute of the second, and the last is not
    arrivals = iter(seconds)

    class Clock:
        @staticmethod
        def now(zone):
            return first + datetime.timedelta(seconds=next(arrivals))

    received = []
    recver = _loopback_receiver(monkeypatch, [_datagram(EEW, timestamp=first + datetime.timedelta(seconds=s)) for s in seconds])
    monkeypatch.setattr(receiver, 'datetime', Clock)
    with pytest.raises(_Enough):
        recver.start(lambda report: received.append((report.timestamp - first).total_seconds()), unique=60)
    assert received == [0, 200]


def test_two_transmitters_whose_clocks_differ_do_not_repeat_a_message(monkeypatch):
    received, now = [], datetime.datetime.now(datetime.UTC)
    clocks = [now - datetime.timedelta(days=40), now] * 3
    recver = _loopback_receiver(monkeypatch, [_datagram(EEW, timestamp=clock) for clock in clocks])
    with pytest.raises(_Enough):
        recver.start(received.append, unique=True)
    assert len(received) == 1


def test_receiver_command_takes_unique(monkeypatch):
    given = {}
    monkeypatch.setattr(receiver.Receiver, 'start', lambda self, **kwargs: given.update(kwargs))
    monkeypatch.setattr(sys, 'argv', ['receiver', '-b', '127.0.0.1', '-p', '0', '-u'])
    assert receiver.main() == 0
    assert given['unique'] is True


@pytest.mark.parametrize('arguments', [{'callback': 'print'}, {'callback_kwargs': 1}, {'unique': 'yes'}])
def test_receiver_refuses_a_wrong_call_before_it_receives(arguments):
    with pytest.raises(azarashi.AzarashiArgumentTypeError):
        receiver.Receiver('127.0.0.1', 0, address_family=socket.AF_INET).start(**arguments)


def test_receiver_takes_ipv4_on_the_address_of_ipv6():
    try:
        recver = receiver.Receiver('::', 0)
        socket.socket(socket.AF_INET6, socket.SOCK_DGRAM).close()
    except OSError:
        pytest.skip('no IPv6')
    options = []

    class Socket(socket.socket):
        def recv(self, size):
            options.append(self.getsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY))
            raise _Enough

    with pytest.MonkeyPatch.context() as patch, pytest.raises(_Enough):
        patch.setattr(receiver.socket, 'socket', Socket)
        recver.start(print)
    assert options == [0]


def test_what_a_datagram_carries_does_not_reach_the_terminal(monkeypatch, caplog):
    with caplog.at_level(logging.WARNING, logger=receiver.logger.name), pytest.raises(_Enough):
        _loopback_receiver(monkeypatch, [b'$GARLM,\x1b[2J\x07', b'{"message_type":"\x1b[2J\x07"}', b'{"message_type":"\\u001b[2J\\u0007"}']).start(print)
    assert '\\x1b[2J\\x07' in caplog.text and '\x1b' not in caplog.text
