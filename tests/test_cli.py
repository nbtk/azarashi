"""azarashi CLI tests."""
import datetime
import io
import json
import os
import re
import signal
import subprocess
import sys
import time

import pytest

import azarashi
from azarashi import __main__ as cli
from azarashi.network import receiver
from azarashi.network import transmitter
from ewss import ITALY
from ewss import timed
from ewss import warning
from samples import EEW
from samples import EEW_HEX
from samples import FRAME
from samples import L_ALERT

NOISE = b'\xff\xfe\r\n'


def _run(monkeypatch, capsys, args, stdin=b''):
    monkeypatch.setattr(sys, 'argv', ['azarashi', *args])
    # the real stdin decodes strictly under a UTF-8 locale
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(stdin), encoding='utf-8', errors='strict'))
    code = cli.main()
    out, err = capsys.readouterr()
    return code, out, err


def test_records_and_replays(monkeypatch, capsys, tmp_path):
    record = tmp_path / 'record.ubx'
    record.write_bytes(b'')  # recording appends
    data = b'noise' + FRAME + b'$GNGGA,,*00\r\n' + FRAME
    code, live, err = _run(monkeypatch, capsys, ['ublox', '--record', str(record)], data)
    assert code == 0 and live.count('\n緊急地震速報\n') == 2
    assert record.read_bytes() == data
    code, replay, err = _run(monkeypatch, capsys, ['ublox', '-f', str(record)])
    assert code == 0 and replay.count('\n緊急地震速報\n') == 2


def test_passes_the_baud_rate(monkeypatch, capsys):
    opened = []

    def fake_open_input(path, baudrate=9600):
        opened.append((path, baudrate))
        return io.BytesIO(FRAME)

    monkeypatch.setattr('azarashi.input_stream.open_input', fake_open_input)
    code, out, err = _run(monkeypatch, capsys, ['ublox', '-f', '/dev/ttyUSB0', '-b', '115200'])
    assert code == 0 and opened == [('/dev/ttyUSB0', 115200)]
    _run(monkeypatch, capsys, ['ublox', '-f', '/dev/ttyS0'])
    assert opened[-1] == ('/dev/ttyS0', 9600)


def test_errors_do_not_go_to_the_output_when_stderr_is_closed(monkeypatch, capsys):
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(f'{EEW[:-2]}00\n{EEW}\n'.encode())))
    monkeypatch.setattr(sys, 'stderr', None)
    monkeypatch.setattr(sys, 'argv', ['azarashi', 'nmea', '--json'])
    assert cli.main() == 0
    assert len(capsys.readouterr().out.splitlines()) == 1


def test_a_closed_stdout_is_told_in_a_line(monkeypatch):
    monkeypatch.setattr(sys, 'stdout', None)
    monkeypatch.setattr(sys, 'argv', ['azarashi', 'nmea'])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == '# [OSError] the standard output is closed'  # which Python writes to stderr, with status 1


@pytest.mark.parametrize('time', [
    'noon',
    '2026-09-01T12:00:00', '2026-09-01',  # no time zone
    '0001-01-01T00:00:00+09:00', '9999-12-31T23:59:59-09:00',  # no UTC
])
def test_a_time_that_cannot_be_read_is_told_with_an_example(monkeypatch, capsys, time):
    monkeypatch.setattr(sys, 'argv', ['azarashi', 'nmea', '--time', time])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    assert (f"argument --time: '{time}' is not a date and time with a time zone, such as 2026-09-01T12:00:00Z"
            in capsys.readouterr().err)


@pytest.mark.parametrize('time', ['2026-09-01T12:00:00Z', '2026-09-01T21:00:00+09:00', '2026-09-01T07:00:00-05:00'])
def test_a_time_is_read_in_the_time_zone_that_it_gives(monkeypatch, capsys, time):
    code, out, _ = _run(monkeypatch, capsys, ['nmea', '--json', '--time', time], EEW.encode() + b'\n')
    assert code == 0
    assert json.loads(out)['reception']['at'] == '2026-09-01T12:00:00.000Z'


def test_errors_that_cannot_be_written_do_not_end_the_command(monkeypatch, capsys):
    class FullDisk(io.StringIO):
        def write(self, text):
            raise OSError(28, 'No space left on device')

    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(f'{EEW[:-2]}00\n{EEW}\n'.encode())))
    monkeypatch.setattr(sys, 'stderr', FullDisk())
    monkeypatch.setattr(sys, 'argv', ['azarashi', 'nmea', '--json'])
    assert cli.main() == 0
    assert len(capsys.readouterr().out.splitlines()) == 1


def test_line_noise_does_not_end_the_command_when_stderr_is_closed():
    # an encoding that has no replacement character, as that of a computer in Japan
    env = {**os.environ, 'PYTHONUTF8': '0', 'PYTHONCOERCECLOCALE': '0', 'LC_ALL': 'C', 'PYTHONWARNINGS': 'ignore'}
    program = 'import sys; sys.stderr = None; from azarashi.__main__ import main; sys.exit(main())'
    result = subprocess.run([sys.executable, '-c', program, 'nmea', '--json'], env=env, capture_output=True, timeout=60,
                            input=b'%s\n$QZQSM,57,\xff\xfeC6B0\n%s\n' % (EEW.encode(), L_ALERT.encode()))
    assert result.returncode == 0 and len(result.stdout.splitlines()) == 2


def test_nmea_line_noise_from_stdin(monkeypatch, capsys):
    code, out, err = _run(monkeypatch, capsys, ['nmea'], NOISE + EEW.encode() + b'\r\n')
    assert code == 0
    assert '\n緊急地震速報\n' in out


def test_nmea_line_noise_from_file(monkeypatch, capsys, tmp_path):
    path = tmp_path / 'noise.nmea'
    path.write_bytes(NOISE + EEW.encode() + b'\r\n')
    code, out, err = _run(monkeypatch, capsys, ['nmea', '-f', str(path)])
    assert code == 0
    assert '\n緊急地震速報\n' in out


def test_hex_line_noise_from_stdin(monkeypatch, capsys):
    code, out, err = _run(monkeypatch, capsys, ['hex'], NOISE + EEW_HEX.encode() + b'\n')
    assert code == 0
    assert '\n緊急地震速報\n' in out
    assert '[AzarashiInvalidMessageError]' in err


def test_ublox_from_stdin_with_source(monkeypatch, capsys):
    code, out, err = _run(monkeypatch, capsys, ['ublox', '-s'], FRAME)
    assert code == 0
    assert '\n緊急地震速報\n' in out
    assert "# src: b'\\xB5\\x62\\x02\\x13" in out


def test_header_time_is_utc_with_z(monkeypatch, capsys):
    before = datetime.datetime.now(datetime.UTC)
    code, out, err = _run(monkeypatch, capsys, ['nmea'], EEW.encode() + b'\r\n')
    header = out.splitlines()[0]
    match = re.fullmatch(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{6})?Z) -{32}', header)
    assert match, header
    assert before <= datetime.datetime.fromisoformat(match.group(1)) <= datetime.datetime.now(datetime.UTC)


def test_header_time_is_when_the_message_arrived(monkeypatch, capsys):
    def decode_stream(stream, msg_format, **kwargs):
        time.sleep(0.3)  # the message takes a while to arrive
        return azarashi.decode_stream(stream, msg_format, **kwargs)

    monkeypatch.setattr(cli, 'decode_stream', decode_stream)
    started = datetime.datetime.now(datetime.UTC)
    code, out, err = _run(monkeypatch, capsys, ['nmea'], EEW.encode() + b'\r\n')
    header = datetime.datetime.fromisoformat(out.splitlines()[0].split(' ')[0])
    assert header - started >= datetime.timedelta(seconds=0.3)


def test_given_time_replaces_the_clock(monkeypatch, capsys):
    args = ['hex', '-v', '--time', '2019-05-01T00:00:00Z']
    code, out, err = _run(monkeypatch, capsys, args, NOISE + EEW_HEX.encode() + b'\n')
    assert code == 0
    assert out.startswith('2019-05-01T00:00:00.000000Z -')
    assert "'report_time': datetime.datetime(2019, 3, 10, 1, 0," in out
    assert err.startswith('2019-05-01T00:00:00.000000Z -')  # the noise, dated as the input it came with


def test_verbose_prints_every_field(monkeypatch, capsys):
    code, out, err = _run(monkeypatch, capsys, ['nmea', '-v'], EEW.encode() + b'\r\n')
    assert code == 0
    assert "'disaster_category': '緊急地震速報'," in out
    assert "'magnitude': '7.2'," in out


def test_source_of_a_text_message(monkeypatch, capsys):
    code, out, err = _run(monkeypatch, capsys, ['nmea', '-s'], EEW.encode() + b'\r\n')
    assert code == 0
    assert f'# src: {EEW}\n# hex: {EEW_HEX}\n' in out


def test_dcx_is_shown_unless_ignored(monkeypatch, capsys):
    l_alert = L_ALERT.encode() + b'\r\n'
    code, out, err = _run(monkeypatch, capsys, ['nmea'], EEW.encode() + b'\r\n' + l_alert)
    assert '### DCX Message - L-Alert ###' in out and '\n緊急地震速報\n' in out
    code, out, err = _run(monkeypatch, capsys, ['nmea', '--message-types', 'dcr'], EEW.encode() + b'\r\n' + l_alert)
    assert '### DCX Message' not in out and '\n緊急地震速報\n' in out
    code, out, err = _run(monkeypatch, capsys, ['nmea', '-m', 'dcx', '-u'], EEW.encode() + b'\r\n' + l_alert * 2)
    assert out.count('### DCX Message - L-Alert ###') == 1 and '緊急地震速報' not in out


def test_decoder_errors_are_reported_and_skipped(monkeypatch, capsys):
    errors = [azarashi.AzarashiNotImplementedError('Decoder Not Implemented'),
              azarashi.AzarashiInvalidMessageError('Bad Message')]

    def decode_stream(stream, msg_format, **kwargs):
        if errors:
            raise errors.pop()
        return azarashi.decode_stream(stream, msg_format, **kwargs)

    monkeypatch.setattr(cli, 'decode_stream', decode_stream)
    code, out, err = _run(monkeypatch, capsys, ['nmea'], EEW.encode() + b'\r\n')
    assert code == 0
    assert '# [AzarashiInvalidMessageError] Bad Message\n' in err
    assert '# [AzarashiNotImplementedError] Decoder Not Implemented\n' in err
    assert err.endswith('Encountered EOF\n\n')
    assert '\n緊急地震速報\n' in out


def test_unexpected_errors_stop_with_status_1(monkeypatch, capsys):
    class Stream(io.BytesIO):
        def read1(self, size=-1):
            raise OSError('device disconnected')

    stream = Stream()
    monkeypatch.setattr('azarashi.input_stream.open_input', lambda path, baudrate=9600: stream)
    code, out, err = _run(monkeypatch, capsys, ['ublox', '-f', '/dev/ttyACM0'])
    assert code == 1
    assert '# [AzarashiDisconnectedError] OSError: device disconnected\n' in err
    assert stream.closed


def test_run_as_a_module(tmp_path):
    path = tmp_path / 'eew.nmea'
    path.write_bytes(EEW.encode() + b'\r\n')
    result = subprocess.run([sys.executable, '-m', 'azarashi', 'nmea', '-f', str(path)],
                            capture_output=True, encoding='utf-8', timeout=60, env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
    assert result.returncode == 0, result.stderr
    assert '\n緊急地震速報\n' in result.stdout
    assert result.stderr == 'Encountered EOF\n\n'


# what a file or a pipe gets on Windows, where the errors are surrogateescape by default
@pytest.mark.parametrize('encoding', ['cp932', 'cp1252', 'cp932:surrogateescape', 'cp1252:surrogateescape'])
def test_a_code_page_without_some_characters_does_not_stop_the_output(encoding):
    def run(*options):
        return subprocess.run([sys.executable, '-m', 'azarashi', 'nmea', '-f', 'tests/qzqsm_260821.log', *options],
                              capture_output=True, timeout=60, env={**os.environ, 'PYTHONIOENCODING': encoding})

    records = run('--json')
    assert records.returncode == 0, records.stderr
    names = [json.loads(line)['type'] for line in records.stdout.decode('utf-8').splitlines()]
    assert len(names) == 50
    texts = run('--english')
    assert texts.returncode == 0, texts.stderr
    assert '\\u02dd' in texts.stdout.decode(encoding.split(':')[0])  # the double acute of a position, which the code page lacks


def test_json_output_contains_only_complete_records(monkeypatch, capsys):
    data = NOISE + EEW.encode() + b'\n' + L_ALERT.encode() + b'\n'
    code, out, err = _run(monkeypatch, capsys, ['nmea', '--json', '--time', '2026-03-07T06:00:00Z'], data)
    assert code == 0
    rows = [json.loads(line) for line in out.splitlines()]
    assert len(rows) == 2
    assert rows[0]['type'] == 'qzss.dcr.earthquake_early_warning'
    assert rows[1]['type'] == 'qzss.dcx.l_alert'
    assert rows[0]['reception']['at'] == '2026-03-07T06:00:00.000Z'
    assert rows[0]['title']['ja'] == '緊急地震速報'
    assert err  # noise and EOF diagnostics stay off stdout


def test_json_filters_and_unique_work(monkeypatch, capsys):
    data = (EEW + '\n' + EEW + '\n' + L_ALERT + '\n').encode()
    code, out, _ = _run(monkeypatch, capsys, ['nmea', '--json', '--unique', '--ignore-dcx'], data)
    assert code == 0
    assert len(out.splitlines()) == 1
    assert json.loads(out)['type'] == 'qzss.dcr.earthquake_early_warning'


def test_json_rejects_conflicting_display_flags_before_opening(monkeypatch, capsys):
    import pytest
    for flag in ('--source', '--verbose'):
        with pytest.raises(SystemExit) as exc:
            _run(monkeypatch, capsys, ['nmea', '--json', flag, '--input', '/nonexistent/input'])
        assert exc.value.code == 2
        assert '--json cannot be combined' in capsys.readouterr().err


def test_json_binary_and_hex_inputs_keep_recording(monkeypatch, capsys, tmp_path):
    for kind, data in (('ublox', FRAME), ('hex', (EEW_HEX + '\n').encode())):
        recording = tmp_path / kind
        code, out, _ = _run(monkeypatch, capsys, [kind, '--json', '--record', str(recording)], data)
        assert code == 0
        assert json.loads(out)['type'] == 'qzss.dcr.earthquake_early_warning'
        assert recording.read_bytes() == data


def test_json_skips_a_report_it_cannot_convert(monkeypatch, capsys):

    from azarashi.reports.base import MessageBase
    convert = MessageBase.to_ndjson
    failed = []

    def to_ndjson(report):
        if not failed:
            failed.append(report)
            raise ValueError('JSON numbers must be finite')
        return convert(report)

    monkeypatch.setattr(MessageBase, 'to_ndjson', to_ndjson)
    data = (EEW + '\n' + L_ALERT + '\n').encode()
    code, out, err = _run(monkeypatch, capsys, ['nmea', '--json'], data)
    assert code == 0  # the unconvertible report is reported and the stream goes on
    assert '# [ValueError] JSON numbers must be finite\n' in err
    rows = [json.loads(line) for line in out.splitlines()]
    assert [row['type'] for row in rows] == ['qzss.dcx.l_alert']


@pytest.mark.parametrize('args', [['nmea', '--json'], ['nmea']])
def test_a_closed_pipe_ends_quietly(args, tmp_path):
    path = tmp_path / 'many.nmea'
    path.write_bytes(((EEW + '\n') * 200).encode())
    reader = subprocess.Popen(['head', '-1'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    assert reader.stdin is not None and reader.stdout is not None
    writer = subprocess.Popen([sys.executable, '-m', 'azarashi', *args, '-f', str(path)],
                              stdout=reader.stdin, stderr=subprocess.PIPE)
    reader.stdin.close()
    first, err = reader.stdout.read(), writer.stderr.read() if writer.stderr else b''
    reader.wait(timeout=60)
    writer.wait(timeout=60)
    assert first.count(b'\n') == 1  # head took its line
    assert b'BrokenPipeError' not in err and b'Exception ignored' not in err


def test_ewss_is_shown_unless_it_is_left_out(monkeypatch, capsys):
    data = timed(warning(**ITALY)) + FRAME
    code, out, err = _run(monkeypatch, capsys, ['ublox', '-m', 'dcr,dcx'], data)
    assert code == 0 and 'EWSS' not in out and '\n緊急地震速報\n' in out
    code, out, err = _run(monkeypatch, capsys, ['ublox', '-s'], data)
    assert code == 0 and '\n### EWSS Message ###\nA1 - Message type: Alert\n' in out and '\n緊急地震速報\n' in out
    assert re.search(r'^# hex: [0-9A-F]{40}$', out, re.M) and re.search(r'^# hex: [0-9A-F]{63}$', out, re.M)
    code, out, err = _run(monkeypatch, capsys, ['ublox', '-m', 'ewss'], data)
    assert code == 0 and '\n### EWSS Message ###\n' in out and '緊急地震速報' not in out


def test_ewss_as_json(monkeypatch, capsys):
    code, out, err = _run(monkeypatch, capsys, ['ublox', '--json'], timed(warning(**ITALY)) + FRAME)
    assert code == 0
    assert [json.loads(line)['type'] for line in out.splitlines()] == [
        'galileo.ewss.emergency_warning', 'qzss.dcr.earthquake_early_warning']


def test_ewss_is_read_from_its_sentence_too(monkeypatch, capsys):
    sentence = azarashi.decode(b''.join(warning(**ITALY)), 'ublox').nmea
    code, out, err = _run(monkeypatch, capsys, ['nmea', '-s'], f'{sentence}\r\n'.encode())
    assert code == 0 and '\n### EWSS Message ###\nA1 - Message type: Alert\n' in out and f'\n# src: {sentence}\n' in out


def test_ewss_needs_a_format_that_carries_it(monkeypatch, capsys):
    with pytest.raises(SystemExit) as excinfo:
        _run(monkeypatch, capsys, ['l1s', '-m', 'dcr,ewss'])
    assert excinfo.value.code == 2 and 'l1s carries no EWSS message' in capsys.readouterr().err


def test_the_hex_that_source_shows_can_be_read(monkeypatch, capsys):
    code, out, err = _run(monkeypatch, capsys, ['ublox', '-s'], timed(warning(**ITALY)) + FRAME)
    shown = re.findall(r'^# hex: (.*)$', out, re.M)
    code, again, err = _run(monkeypatch, capsys, ['hex', '-s'], ''.join(f'{digits}\r\n' for digits in shown).encode())
    assert code == 0 and re.findall(r'^# hex: (.*)$', again, re.M) == shown and len(shown) == 2
    assert '\n### EWSS Message ###\n' in again and '\n緊急地震速報\n' in again


@pytest.mark.parametrize('module', ['azarashi', 'azarashi.network.transmitter'])
@pytest.mark.parametrize('options, reason', [
    (['-f', '/nonexistent/ttyS0'], '/nonexistent/ttyS0'),
    (['-f', '/dev/ttyS0', '-b', '-1'], ''),
    (['--record', '/nonexistent/record'], '/nonexistent/record'),
    (['-f', 'loop://', '-b', str(2 ** 70)], ''),
])
def test_what_cannot_be_opened_is_told_in_a_line(module, options, reason):
    arguments = ['nmea', *options] if module == 'azarashi' else options
    result = subprocess.run([sys.executable, '-m', module, *arguments], input='', capture_output=True, encoding='utf-8', timeout=60)
    assert result.returncode == 1 and reason in result.stderr
    assert re.fullmatch(r'# \[\w+\] .*\n', result.stderr)


@pytest.mark.parametrize('module', ['azarashi', 'azarashi.network.transmitter'])
@pytest.mark.parametrize('given', ['by name', 'by another name', 'by stdin'])
def test_the_input_is_not_recorded_to_itself(tmp_path, module, given):
    path, link = tmp_path / 'input', tmp_path / 'link'
    path.write_bytes(NOISE)
    os.link(path, link)
    options = {'by name': ['-f', path, '--record', path],
               'by another name': ['-f', path, '--record', link],
               'by stdin': ['--record', path]}[given]
    arguments = ['nmea', *options] if module == 'azarashi' else options
    with open(path) as stdin:
        result = subprocess.run([sys.executable, '-m', module, *arguments], stdin=stdin, capture_output=True, encoding='utf-8', timeout=5)
    assert result.returncode == 1 and 'is the input too' in result.stderr and result.stdout == ''
    assert path.read_bytes() == NOISE


def test_a_device_can_be_both_the_input_and_the_record():
    with open(os.devnull) as nothing:
        result = subprocess.run([sys.executable, '-m', 'azarashi', 'nmea', '--record', os.devnull], stdin=nothing, capture_output=True, timeout=60)
    assert (result.returncode, result.stdout) == (0, b'')


@pytest.mark.skipif(sys.platform == 'win32', reason='needs a POSIX shell')
@pytest.mark.parametrize('module', ['azarashi nmea', 'azarashi.network.transmitter'])
def test_a_closed_stdin_is_told_in_a_line(module):
    result = subprocess.run(f'{sys.executable} -m {module} <&-', shell=True, capture_output=True, encoding='utf-8', timeout=60)
    assert (result.returncode, result.stderr) == (1, '# [OSError] the standard input is closed\n')


@pytest.mark.parametrize('module, option', [('receiver', '-b'), ('transmitter', '-d')])
def test_an_address_that_cannot_be_used_is_told_in_a_line(module, option):
    result = subprocess.run([sys.executable, '-m', f'azarashi.network.{module}', option, 'a..b'],
                            stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8', timeout=60)
    assert result.returncode == 1 and len(result.stderr.splitlines()) == 1


@pytest.mark.parametrize('message_types, unknown', [('dcr,sar', 'sar'), ('', ''), ('dcr,', '')])
def test_unknown_message_types_are_refused(monkeypatch, capsys, message_types, unknown):
    with pytest.raises(SystemExit) as excinfo:
        _run(monkeypatch, capsys, ['nmea', '-m', message_types])
    assert excinfo.value.code == 2 and f'unknown message type {unknown!r} (choose from dcr, dcx, ewss)' in capsys.readouterr().err


def test_several_messages_options_add_up(monkeypatch, capsys):
    data = f'{EEW}\r\n{L_ALERT}\r\n{azarashi.decode(b"".join(warning(**ITALY)), "ublox").nmea}\r\n'.encode()
    code, out, err = _run(monkeypatch, capsys, ['nmea', '-m', 'dcx', '-m', 'dcr'], data)
    assert '緊急地震速報' in out and '### DCX Message' in out and '### EWSS Message' not in out


@pytest.mark.skipif(sys.platform == 'win32', reason='needs POSIX signals')
def test_ctrl_c_ends_the_command_as_the_signal_does():
    """After an exit code, a shell would go on with the loop that runs the command."""
    process = subprocess.Popen([sys.executable, '-m', 'azarashi', 'nmea', '--json'],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    try:
        process.stdin.write(f'{EEW}\r\n'.encode())
        process.stdin.flush()
        assert json.loads(process.stdout.readline())  # it is reading now
        process.send_signal(signal.SIGINT)
        assert process.wait(timeout=60) == -signal.SIGINT and process.stderr.read() == b''
    finally:
        process.kill()
        process.communicate()


@pytest.mark.parametrize('module', [cli, transmitter, receiver])
def test_ctrl_c_ends_every_command_quietly(monkeypatch, capsys, module):
    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(sys, 'excepthook', sys.excepthook)  # to be put back
    monkeypatch.setattr(sys, 'argv', ['command', 'nmea'] if module is cli else ['command'])
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO()))
    monkeypatch.setattr(*(module.Receiver, 'start') if module is receiver else (module, 'decode_stream'), interrupted)
    with pytest.raises(KeyboardInterrupt) as excinfo:
        module.main()
    sys.excepthook(excinfo.type, excinfo.value, excinfo.tb)
    assert capsys.readouterr() == ('', '')
    sys.excepthook(ValueError, ValueError('a later mistake of the caller'), None)
    assert 'ValueError: a later mistake of the caller' in capsys.readouterr().err


def test_the_version_is_told(monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['azarashi', '--version'])
    with pytest.raises(SystemExit) as end:
        cli.main()
    assert end.value.code == 0 and capsys.readouterr().out.startswith('azarashi ')
