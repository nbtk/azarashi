"""Arguments and options that code written for earlier versions passes: msg_type, ignore_dcr and ignore_dcx."""
import inspect
import io
import sys

import pytest

import azarashi
from azarashi.__main__ import main
from azarashi.network import receiver
from azarashi.network import transmitter
from samples import EEW
from samples import EEW_HEX
from samples import FRAME
from samples import L_ALERT

#: a test message of Italy
EWSS = '$GARLM,00D848E8835808C,111015.00,5,BF27865C1CCF02A706F60000*07'

TAKERS = [azarashi.decode, azarashi.decode_stream, azarashi.reset_reading_state, transmitter.Transmitter.start]


@pytest.mark.parametrize('function', TAKERS)
def test_the_signature_shows_msg_format_only(function):
    parameters = inspect.signature(function).parameters
    assert 'msg_format' in parameters and 'msg_type' not in parameters


def test_decode_takes_msg_type_with_a_warning():
    with pytest.warns(DeprecationWarning, match='^msg_type is deprecated and will be removed in 2.0.0; use msg_format$') as warned:
        assert azarashi.decode(EEW_HEX, msg_type='hex') == azarashi.decode(EEW)
    assert [w.filename for w in warned] == [__file__]  # it points to the call


def test_decode_stream_takes_msg_type_with_a_warning():
    with pytest.warns(DeprecationWarning, match='^msg_type is deprecated and will be removed in 2.0.0; use msg_format$') as warned:
        report = azarashi.decode_stream(io.BytesIO(f'{EEW_HEX}\r\n'.encode()), msg_type='hex')
    assert report == azarashi.decode(EEW)
    assert [w.filename for w in warned] == [__file__]


@pytest.mark.parametrize('call', [
    lambda stream: azarashi.reset_reading_state(stream, msg_type='net'),
    lambda stream: transmitter.Transmitter('127.0.0.1').start(stream, msg_type='net'),
])
def test_reset_and_the_transmitter_take_msg_type_with_a_warning(call):
    stream = io.BytesIO(f'{EEW}\r\n'.encode())
    with pytest.warns(DeprecationWarning, match='use msg_format$'), pytest.raises(azarashi.AzarashiUnsupportedFormatError, match='^Message Format net is not a stream format'):
        call(stream)
    assert stream.tell() == 0


@pytest.mark.parametrize('call, name', [
    (lambda stream: azarashi.decode(EEW, 'nmea', msg_type='nmea'), 'decode'),
    (lambda stream: azarashi.decode(EEW, msg_format='nmea', msg_type='nmea'), 'decode'),
    (lambda stream: azarashi.decode_stream(stream, 'nmea', msg_type='nmea'), 'decode_stream'),
    (lambda stream: azarashi.reset_reading_state(stream, msg_format='nmea', msg_type='nmea'), 'reset_reading_state'),
    (lambda stream: transmitter.Transmitter('127.0.0.1').start(stream, 'nmea', msg_type='nmea'), 'start'),
])
def test_both_names_at_once_are_refused_before_anything_is_read(call, name):
    stream = io.BytesIO(f'{EEW}\r\n'.encode())
    with pytest.raises(azarashi.AzarashiArgumentTypeError) as error:
        call(stream)
    assert str(error.value) == f'{name}() takes msg_format or its earlier name msg_type, not both'
    assert stream.tell() == 0


@pytest.mark.parametrize('options, msg_format', [
    ([], 'nmea'),
    (['-t', 'hex'], 'hex'),
    (['--msg-format', 'ublox'], 'ublox'),
    (['--msg-type', 'hex'], 'hex'),
])
def test_the_transmitter_command_takes_msg_type_with_a_warning(options, msg_format, monkeypatch, capsys):
    given = []

    def start(self, stream, msg_format, unique, message_types):
        given.append(msg_format)
        raise EOFError('Encountered EOF')

    monkeypatch.setattr(transmitter.Transmitter, 'start', start)
    monkeypatch.setattr(sys, 'argv', ['transmitter', '-d', '127.0.0.1', *options])
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO()))
    assert transmitter.main() == 0
    assert given == [msg_format]
    warning = 'transmitter: warning: --msg-type is deprecated and will be removed in 2.0.0; use --msg-format\n'
    assert capsys.readouterr().err.count(warning) == ('--msg-type' in options)


# ignore_dcr and ignore_dcx

@pytest.mark.parametrize('ignore, kept', [
    ({'ignore_dcr': False}, ['DCR']),   # DCX was ignored by default
    ({'ignore_dcr': True}, []),
    ({'ignore_dcx': False}, ['DCR', 'DCX']),
    ({'ignore_dcx': True}, ['DCR']),
    ({'ignore_dcr': True, 'ignore_dcx': False}, ['DCX']),
    ({'ignore_dcr': 1, 'ignore_dcx': 0}, ['DCX']),  # any truth value
])  # EWSS never comes: a program written before it does not know its report
def test_the_ignore_arguments_still_work_with_a_warning(ignore, kept):
    reports = []
    with pytest.warns(DeprecationWarning) as warned, pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(io.StringIO(f'{EEW}\n{L_ALERT}\n{EWSS}\n'), callback=reports.append, **ignore)
    assert [report.message_type for report in reports] == kept
    assert [str(w.message) for w in warned] == [
        'ignore_dcr and ignore_dcx are deprecated and will be removed in 2.0.0; use message_types']
    assert warned[0].filename == __file__  # it points to the call


def test_the_ignore_arguments_keep_their_places():
    with pytest.warns(DeprecationWarning):  # as 0.17.1 took them, without their names
        report = azarashi.decode_stream(io.StringIO(EEW + '\n' + L_ALERT + '\n'), 'nmea', None, (), None, False, True, False)
    assert report.message_type == 'DCX'


def test_the_receiver_warns_about_the_ignore_arguments(monkeypatch):
    def decode(*args):
        raise EOFError

    class Socket:
        __enter__ = __exit__ = lambda self, *args: self if not args else None
        bind = recv = lambda self, *args: b''

    monkeypatch.setattr(receiver, 'decode', decode)
    monkeypatch.setattr(receiver.socket, 'socket', lambda *args: Socket())
    with pytest.warns(DeprecationWarning, match='use message_types') as warned, pytest.raises(EOFError):
        receiver.Receiver('127.0.0.1').start(ignore_dcx=False)
    assert warned[0].filename == __file__


@pytest.mark.parametrize('call', [
    lambda stream: azarashi.decode_stream(stream, message_types='DCR', ignore_dcx=True),
    lambda stream: receiver.Receiver('127.0.0.1').start(message_types='DCR', ignore_dcr=False),
])
def test_the_ignore_arguments_are_refused_beside_messages(call):
    stream = io.StringIO(EEW + '\n')
    with pytest.raises(azarashi.AzarashiArgumentTypeError) as error:
        call(stream)
    assert str(error.value) == 'message_types cannot be combined with ignore_dcr or ignore_dcx, which are deprecated'
    assert stream.tell() == 0


@pytest.mark.parametrize('option, kept', [('-r', 'DCX'), ('--ignore-dcr', 'DCX'), ('-x', 'DCR'), ('--ignore-dcx', 'DCR')])
def test_the_ignore_options_still_work_with_a_warning(monkeypatch, capsys, option, kept):
    monkeypatch.setattr(sys, 'argv', ['azarashi', 'nmea', option])
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(f'{EEW}\r\n{L_ALERT}\r\n{EWSS}\r\n'.encode())))
    assert main() == 0
    out, err = capsys.readouterr()
    assert '### EWSS Message' not in out  # as before there was any
    assert ('緊急地震速報' in out, '### DCX Message' in out) == (kept == 'DCR', kept == 'DCX')
    assert err.startswith('azarashi: warning: --ignore-dcr and --ignore-dcx are deprecated and will be removed in 2.0.0; '
                          'use --message-types\n')


@pytest.mark.parametrize('command, arguments, reason', [
    (main, ['azarashi', 'nmea', '-r', '-m', 'dcx'], '--message-types cannot be combined with --ignore-dcr or --ignore-dcx'),
    (receiver.main, ['receiver', '-x', '-m', 'dcr'], '--message-types cannot be combined with --ignore-dcr or --ignore-dcx'),
    (main, ['azarashi', 'nmea', '-r', '-x'], '--ignore-dcr and --ignore-dcx together leave no message'),
])
def test_ignore_options_that_cannot_be_followed(monkeypatch, capsys, command, arguments, reason):
    monkeypatch.setattr(sys, 'argv', arguments)
    with pytest.raises(SystemExit) as error:
        command()
    assert error.value.code == 2 and reason in capsys.readouterr().err


# functions that have another place now

def test_the_json_functions_of_0_17_1_still_work_with_a_warning():
    report = azarashi.decode(EEW)
    for name, value in (('to_json_dict', report.to_json_dict()), ('to_ndjson', report.to_ndjson())):
        with pytest.warns(DeprecationWarning, match=rf'^azarashi\.{name}\(\) is deprecated .* use report\.{name}\(\)$') as warned:
            assert getattr(azarashi, name)(report) == value
        assert warned[0].filename == __file__
    with pytest.warns(DeprecationWarning, match=r'use azarashi\.json_code_tables\(\)$'):
        from azarashi import code_tables
    assert code_tables() == azarashi.json_code_tables()
    with pytest.raises(AttributeError, match="^module 'azarashi' has no attribute 'to_xml'$"):
        azarashi.to_xml  # noqa: B018
    assert not hasattr(azarashi, 'to_xml')


@pytest.mark.parametrize('call', [azarashi.decode, azarashi.decode_stream])
def test_the_format_spresense_is_gone(call):
    with pytest.raises(azarashi.AzarashiUnsupportedFormatError, match='^Unknown Message Format: spresense; give one of nmea, hex, ublox, '):
        call(io.StringIO(EEW) if call is azarashi.decode_stream else EEW, 'spresense')


def test_the_transmitter_reads_ublox_by_default():
    sent = []
    sender = transmitter.Transmitter('127.0.0.1')
    sender.handler = sent.append
    with pytest.raises(azarashi.AzarashiNoMoreData):
        sender.start(io.BytesIO(FRAME))
    assert sent == [azarashi.decode(EEW)]


def test_the_transmitter_reads_the_bytes_of_stdin(monkeypatch):
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(b'\xff\xfe\r\n' + f'{EEW}\r\n'.encode()), encoding='utf-8'))
    sent = []
    sender = transmitter.Transmitter('127.0.0.1')
    sender.handler = sent.append
    with pytest.raises(azarashi.AzarashiNoMoreData):
        sender.start(msg_format='nmea')
    assert sent == [azarashi.decode(EEW)]
