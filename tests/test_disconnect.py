"""What decode_stream() reports when the device goes away, e.g. a USB serial adapter pulled out."""
import contextlib
import errno
import http.client
import io
import os
import pathlib
import re
import signal
import socket
import sys
import threading
import time
import types

import pytest
import serial

import azarashi
from samples import EEW
from samples import FRAME

ROOT = pathlib.Path(__file__).resolve().parent.parent
#: the documents whose examples open a serial device
DOCUMENTS = ['README.md', 'README.ja.md', 'docs/api.md']


needs_pty = pytest.mark.skipif(not hasattr(os, 'openpty'), reason='needs a pseudo terminal')


@pytest.fixture
def pty():
    """A pySerial port on one end of a pty, and the other end to write to and then pull out."""
    if not hasattr(os, 'openpty'):
        pytest.skip('needs a pseudo terminal')
    master, slave = os.openpty()
    port = serial.Serial(os.ttyname(slave), 9600, timeout=None)
    try:
        yield master, port
    finally:
        port.close()
        os.close(slave)
        try:
            os.close(master)
        except OSError:  # the test pulled it out already
            pass


def test_a_device_pulled_out_is_a_stream_error(pty):
    master, port = pty
    os.write(master, EEW.encode() + b'\r\n')
    assert azarashi.decode_stream(port, msg_format='nmea').message_type == 'DCR'
    os.close(master)
    time.sleep(0.1)
    with pytest.raises(azarashi.AzarashiReopenStream) as excinfo:
        azarashi.decode_stream(port, msg_format='nmea')
    assert isinstance(excinfo.value.__cause__, serial.SerialException)


def test_a_device_pulled_out_is_told_apart_from_a_stream_that_ended(pty):
    master, port = pty
    os.close(master)
    time.sleep(0.1)
    with pytest.raises(azarashi.AzarashiReopenStream):
        azarashi.decode_stream(port, msg_format='nmea')
    with pytest.raises(EOFError) as excinfo:
        azarashi.decode_stream(io.StringIO(''), msg_format='nmea')
    assert not isinstance(excinfo.value, azarashi.AzarashiReopenStream)


class _Unplugged:
    """A stream that fails the way pySerial does once the device is gone."""

    def __init__(self, error):
        self._error = error

    def readline(self, *args):
        raise self._error

    def read(self, *args):
        raise self._error

    read1 = read


@pytest.mark.parametrize('msg_format', ['nmea', 'hex', 'ublox'])
@pytest.mark.parametrize('error', [
    serial.SerialException('device reports readiness to read but returned no data'),
    serial.SerialException('read failed: [Errno 6] Device not configured'),
    OSError(5, 'Input/output error'),
])
def test_every_format_reports_a_failing_stream_the_same_way(msg_format, error):
    with pytest.raises(azarashi.AzarashiDisconnectedError) as excinfo:
        azarashi.decode_stream(_Unplugged(error), msg_format=msg_format)
    assert excinfo.value.__cause__ is error
    assert str(excinfo.value) == f'{type(error).__name__}: {error}'


@pytest.mark.parametrize('msg_format', ['nmea', 'hex', 'ublox'])
def test_no_clause_order_turns_a_failing_stream_into_something_else(msg_format):
    def caught(order):
        try:
            azarashi.decode_stream(_Unplugged(serial.SerialException('device disconnected')), msg_format=msg_format)
        except order[0]:
            return 'first'
        except order[1]:
            return 'second'
        except order[2]:
            return 'third'

    stream_error, read_on, ended = azarashi.AzarashiReopenStream, azarashi.AzarashiReadOn, EOFError
    assert caught((stream_error, read_on, ended)) == 'first'
    assert caught((read_on, ended, stream_error)) == 'third'
    assert caught((ended, read_on, stream_error)) == 'third'


@pytest.mark.parametrize('msg_format', ['nmea', 'hex', 'ublox'])
def test_handling_written_for_pyserial_still_catches_a_failing_stream(msg_format):
    # pySerial raises serial.SerialException, which is an OSError: handling written for that has to keep working
    with pytest.raises(OSError):
        azarashi.decode_stream(_Unplugged(serial.SerialException('device disconnected')), msg_format=msg_format)


@pytest.mark.parametrize('msg_format', ['nmea', 'hex', 'ublox'])
def test_a_stream_closed_under_azarashi_is_a_stream_error(tmp_path, msg_format):
    # an io object raises ValueError, not OSError, once it is closed; reopening a device does that
    path = tmp_path / 'closed.nmea'
    path.write_bytes(EEW.encode() + b'\r\n')
    stream = path.open('rb')
    stream.close()
    with pytest.raises(azarashi.AzarashiStreamClosedError) as excinfo:
        azarashi.decode_stream(stream, msg_format=msg_format)
    assert isinstance(excinfo.value.__cause__, ValueError)


def test_a_value_error_from_elsewhere_is_left_alone():
    # only a closed stream turns a ValueError into a stream error, so a bug in a reader still shows
    class Broken:
        closed = False

        def readline(self, *args):
            raise ValueError('a bug in the reader')

    with pytest.raises(ValueError) as excinfo:
        azarashi.decode_stream(Broken(), msg_format='nmea')
    assert not isinstance(excinfo.value, azarashi.AzarashiReadOn)


def _replug(port, slave):
    """Close and open the same port object on a new pty, the way a replugged device comes back."""
    port.close()
    os.close(slave)
    master, slave = os.openpty()
    port.port = os.ttyname(slave)
    port.open()
    return master, slave


@needs_pty
def test_the_first_sentence_after_a_replug_is_not_lost():
    # a read timeout keeps the part of a line it managed to read. Once the device is gone the rest
    # can never arrive, so keeping it would corrupt the first sentence that follows the replug.
    master, slave = os.openpty()
    port = serial.Serial(os.ttyname(slave), 9600, timeout=0.2)
    try:
        os.write(master, EEW[:20].encode())  # no newline, so the read times out with a part in hand
        with pytest.raises(azarashi.AzarashiTimeoutError):
            azarashi.decode_stream(port, msg_format='nmea')
        os.close(master)
        with pytest.raises(azarashi.AzarashiReopenStream):
            azarashi.decode_stream(port, msg_format='nmea')

        master, slave = _replug(port, slave)
        os.write(master, EEW.encode() + b'\r\n')
        assert azarashi.decode_stream(port, msg_format='nmea').message_type == 'DCR'
    finally:
        port.close()
        os.close(slave)
        os.close(master)


@needs_pty
def test_the_first_frame_after_a_replug_is_not_lost():
    master, slave = os.openpty()
    port = serial.Serial(os.ttyname(slave), 9600, timeout=0.2)
    try:
        os.write(master, FRAME[:14])  # the header and part of the payload, then the cable goes
        with pytest.raises((azarashi.AzarashiReopenStream, azarashi.AzarashiTimeoutError)):
            azarashi.decode_stream(port, msg_format='ublox')
        os.close(master)
        with pytest.raises(azarashi.AzarashiReopenStream):
            azarashi.decode_stream(port, msg_format='ublox')

        master, slave = _replug(port, slave)
        os.write(master, FRAME)
        assert azarashi.decode_stream(port, msg_format='ublox').message_type == 'DCR'
    finally:
        port.close()
        os.close(slave)
        os.close(master)


def test_a_stream_that_fails_midway_through_a_frame_is_a_stream_error():
    class HalfFrame:
        def __init__(self):
            self._sent = False

        def read1(self, *args):
            if self._sent:
                raise serial.SerialException('device reports readiness to read but returned no data')
            self._sent = True
            return FRAME[:10]  # the header and part of the payload, then the cable goes

    with pytest.raises(azarashi.AzarashiReopenStream):
        azarashi.decode_stream(HalfFrame(), msg_format='ublox')


@pytest.mark.parametrize('says_so_once', [False, True], ids=['device', 'connection'])
def test_sound_frames_behind_a_damaged_length_are_read_before_the_stream_error(says_so_once):
    class Device(io.BytesIO):
        read1 = None
        has_failed = False

        def read(self, size=-1):
            data = super().read(size)
            if data or self.has_failed and says_so_once:  # a connection that was reset looks like one that ended then
                return data
            self.has_failed = True
            raise OSError('the device was unplugged')

    damaged = bytearray(FRAME)
    damaged[5] ^= 2  # the length, by 512 bytes more
    device = Device(bytes(damaged) + FRAME * 5)
    assert [azarashi.decode_stream(device, 'ublox') for _ in range(5)] == [azarashi.decode(EEW)] * 5
    with pytest.raises(azarashi.AzarashiDisconnectedError):
        azarashi.decode_stream(device, 'ublox')
    device.seek(0)  # opened again
    assert azarashi.decode_stream(device, 'ublox') == azarashi.decode(EEW)


class _Spun(BaseException):
    """Raised at the read that proves an example kept reading a device that is gone. No example may catch it."""


class _Enough(BaseException):
    """Raised to end an example that reconnects, which would otherwise run forever. No example may catch it."""


class _Pulled:
    """A device that hands over one frame, is pulled out, and comes back when it is opened again."""

    #: reads to allow before deciding the example is spinning on a device that is gone
    READS_ALLOWED = 100
    #: reconnects to allow before ending an example that reconnects
    REOPENS_ALLOWED = 3

    def __init__(self, timeout=None):
        self.timeout = timeout
        self._frame = FRAME
        self.reads = 0
        self.reopens = 0

    def read1(self, *args):
        self.reads += 1
        if self.reads > self.READS_ALLOWED:
            raise _Spun(f'still reading after {self.reads} reads')
        if self._frame:
            frame, self._frame = self._frame, b''
            return frame
        raise serial.SerialException('device reports readiness to read but returned no data')

    read = read1

    def close(self):
        pass

    def open(self):
        self.reopens += 1
        if self.reopens > self.REOPENS_ALLOWED:
            raise _Enough(f'reconnected {self.reopens - 1} times')
        self._frame = FRAME  # the device is back, sending again
        self.reads = 0  # and the reads that follow are not a spin

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _device_examples():
    """Every documented example that opens a serial device and reads it in a loop."""
    found = {}
    for document in DOCUMENTS:
        text = (ROOT / document).read_text(encoding='utf-8')
        for i, (language, body) in enumerate(re.findall(r'```(\w*)\n(.*?)```', text, re.S)):
            if language == 'python' and 'serial.Serial' in body and '>>>' not in body:
                found[f'{document} block {i}'] = body
    return found


DEVICE_EXAMPLES = _device_examples()
#: the short ones, which do not say what to do when the device is gone
LEFT_BY_AN_EXCEPTION = [where for where, body in DEVICE_EXAMPLES.items() if 'iter_stream' in body and 'except' not in body]


class _Streaming(_Pulled):
    """A device that keeps sending, as a u-blox receiver does, and is sent SIGTERM while it does."""

    #: reads before the signal arrives
    SIGNALLED_AFTER = 10

    def __init__(self, timeout=None):
        super().__init__(timeout)
        self.closed = False

    def read1(self, *args):
        self.reads += 1
        if self.reads > self.READS_ALLOWED:
            raise _Spun(f'still reading after {self.reads} reads, though told to stop')
        if self.reads == self.SIGNALLED_AFTER:
            signal.raise_signal(signal.SIGTERM)
        return FRAME

    read = read1

    def close(self):
        self.closed = True


def _run_example(where, body, monkeypatch, device=_Pulled):
    """Run a documented example against a device, pulled out unless told otherwise, and return the device."""
    devices = []
    fake = types.ModuleType('serial')
    fake.Serial = lambda *args, **kwargs: devices.append(device(kwargs.get('timeout'))) or devices[-1]
    fake.SerialException = serial.SerialException
    monkeypatch.setitem(sys.modules, 'serial', fake)  # the examples import serial themselves
    clock = types.ModuleType('time')  # an example that waits for the device must not make the test wait
    clock.sleep = lambda seconds: None
    monkeypatch.setitem(sys.modules, 'time', clock)
    handlers = {number: signal.getsignal(number) for number in (signal.SIGTERM, signal.SIGINT)}
    exited, running, raised = None, threading.enumerate(), []
    monkeypatch.setattr(threading, 'excepthook', lambda hook: raised.append(hook.exc_value))
    try:
        exec(compile(body, where, 'exec'), {'__name__': '__main__'})
        for thread in threading.enumerate():  # an example can read in threads of its own
            if thread not in running:
                thread.join(60)
                assert not thread.is_alive()
        if raised:
            raise raised[0]
    except SystemExit as e:  # the examples that end in exit(example()) or sys.exit()
        exited = e.code
    except _Enough:  # the ones that reconnect
        pass
    except azarashi.AzarashiDisconnectedError as e:  # a for loop over iter_stream() raises it, and the program ends
        exited = e
    finally:  # an example that handles signals must not keep handling this process's
        for number, handler in handlers.items():
            signal.signal(number, handler)
    assert devices, f'{where} did not open the device'
    devices[0].exited = exited
    return devices[0]


def test_the_documented_examples_that_open_a_device_are_all_found():
    # the loop of each README, that of decode_stream(), and the Minimal Loop, pySerial, Reconnect, Timeout, Several Receivers and Field
    # Receiver examples
    assert len(DEVICE_EXAMPLES) == 9, list(DEVICE_EXAMPLES)


@pytest.mark.parametrize('where', list(DEVICE_EXAMPLES))
def test_a_documented_example_handles_the_device_being_pulled_out(where, monkeypatch, capsys):
    # an example that keeps reading a device that is gone spins at full speed, so none may:
    # it either stops, or opens the device again
    try:
        device = _run_example(where, DEVICE_EXAMPLES[where], monkeypatch)
    except _Spun as e:
        pytest.fail(f'{where} kept reading the device that was pulled out: {e}')
    assert device.reads > 1  # the example really did read the device
    assert isinstance(device.exited, Exception) is (where in LEFT_BY_AN_EXCEPTION)


def test_the_documented_reconnect_example_reopens_the_same_device(monkeypatch, capsys):
    where = next(w for w in DEVICE_EXAMPLES if 'ser.open()' in DEVICE_EXAMPLES[w])
    device = _run_example(where, DEVICE_EXAMPLES[where], monkeypatch)
    # the same object is reopened, which is what keeps the dedup memory across the reconnect
    assert device.reopens == _Pulled.REOPENS_ALLOWED + 1


def test_the_field_receiver_stops_on_sigterm_while_data_keeps_coming(monkeypatch, capsys):
    # a receiver sends all the time, so a read never times out: the signal itself has to end the reading
    where = next(w for w in DEVICE_EXAMPLES if 'BACKOFF' in DEVICE_EXAMPLES[w])
    device = _run_example(where, DEVICE_EXAMPLES[where], monkeypatch, device=_Streaming)
    assert (device.exited, device.closed) == (0, True)
    assert device.reads == _Streaming.SIGNALLED_AFTER


def test_the_guard_notices_an_example_that_keeps_reading(monkeypatch, capsys):
    # a loop that swallows everything and reads on: the shape the guard above exists to catch
    spinning = ("import azarashi\n"
                "import serial\n"
                "with serial.Serial('/dev/ttyS0', 9600) as ser:\n"
                "    while True:\n"
                "        try:\n"
                "            azarashi.decode_stream(ser, msg_format='ublox', callback=print)\n"
                "        except EOFError:\n"
                "            break\n"
                "        except Exception:\n"
                "            pass\n")
    with pytest.raises(_Spun):
        _run_example('a spinning example', spinning, monkeypatch)


def test_a_failing_callback_is_not_turned_into_a_stream_error():
    # only reading the stream is wrapped: an OSError the callback raises has to reach the caller as it is
    error = OSError('Network is unreachable')

    def callback(report):
        raise error

    with pytest.raises(OSError) as excinfo:
        azarashi.decode_stream(io.StringIO(f'{EEW}\n'), msg_format='nmea', callback=callback)
    assert excinfo.value is error


def test_the_two_reasons_to_reopen_are_told_apart_and_caught_together():
    def raised(stream):
        try:
            azarashi.decode_stream(stream, msg_format='nmea')
        except azarashi.AzarashiReopenStream as e:
            return type(e)

    gone = _Unplugged(serial.SerialException('device disconnected'))
    closed = io.StringIO(f'{EEW}\n')
    closed.close()
    assert raised(gone) is azarashi.AzarashiDisconnectedError
    assert raised(closed) is azarashi.AzarashiStreamClosedError


@pytest.fixture
def idle_socket():
    """A socket with a read timeout that no data ever reaches, and a peer that stays connected."""
    server = socket.socket()
    server.bind(('127.0.0.1', 0))
    server.listen(1)
    held = []
    thread = threading.Thread(target=lambda: held.append(server.accept()), daemon=True)
    thread.start()
    client = socket.create_connection(server.getsockname())
    thread.join(5)
    client.settimeout(0.2)
    try:
        yield client, held[0][0]
    finally:
        client.close()
        for conn, _ in held:
            conn.close()
        server.close()


@pytest.mark.parametrize('msg_format', ['nmea', 'hex', 'ublox'])
@pytest.mark.parametrize('buffering', [-1, 0], ids=['buffered', 'unbuffered'])
def test_a_file_over_a_socket_that_timed_out_needs_a_new_stream(idle_socket, msg_format, buffering):
    """A read timeout on socket.makefile() leaves the file unusable, so a new stream is the way on."""
    client, conn = idle_socket
    stream = client.makefile('rb', buffering=buffering)
    with pytest.raises(azarashi.AzarashiReopenStream):
        azarashi.decode_stream(stream, msg_format=msg_format)

    conn.sendall(EEW.encode() + b'\r\n')  # the data it was waiting for, now that it is there
    time.sleep(0.1)
    with pytest.raises(azarashi.AzarashiReopenStream):
        azarashi.decode_stream(stream, msg_format=msg_format)


def test_a_socket_read_with_a_timeout_resumes_through_pyserial(idle_socket):
    """pySerial's socket:// keeps what it read when the time runs out."""
    _, conn = idle_socket
    server = socket.socket()
    server.bind(('127.0.0.1', 0))
    server.listen(1)
    accepted = []
    thread = threading.Thread(target=lambda: accepted.append(server.accept()), daemon=True)
    thread.start()
    port = serial.serial_for_url(f'socket://{server.getsockname()[0]}:{server.getsockname()[1]}', timeout=0.4)
    thread.join(5)
    peer = accepted[0][0]
    try:
        sentence = EEW.encode() + b'\r\n'
        peer.sendall(sentence[:30])
        with pytest.raises(azarashi.AzarashiTimeoutError):
            azarashi.decode_stream(port, msg_format='nmea')

        peer.sendall(sentence[30:])
        assert azarashi.decode_stream(port, msg_format='nmea').message_type == 'DCR'

        with pytest.raises(azarashi.AzarashiTimeoutError):  # and it can be read again after that
            azarashi.decode_stream(port, msg_format='nmea')
    finally:
        port.close()
        peer.close()
        server.close()


@pytest.mark.parametrize('mistake', ['unknown_format', 'net', 'missing_reader'])
def test_the_loop_of_decode_stream_stops_at_once_on_a_mistake_in_the_call(mistake, monkeypatch, capsys):
    # the documented loop catches the three classes that say how to go on, so a wrong call gets
    # through on the first try instead of being retried; counting calls catches a relapse into that
    body = next(body for body in DEVICE_EXAMPLES.values() if 'except azarashi.AzarashiStopReading:\n            break' in body)
    decode_stream = azarashi.decode_stream
    calls, devices = [], []

    def guarded(stream, *args, **kwargs):
        if len(calls) == 5:
            raise _Spun('configuration retried without consuming input')
        calls.append(1)
        devices.append(stream)
        fmt = {'unknown_format': 'invalid', 'net': 'net', 'missing_reader': 'nmea'}[mistake]
        return decode_stream(stream, fmt, *args[1:], **kwargs)

    monkeypatch.setattr(azarashi, 'decode_stream', guarded)
    with pytest.raises(azarashi.AzarashiFixTheCall):
        _run_example('a loop with a configuration error', body, monkeypatch)
    assert len(calls) == 1
    assert all(device.reads == 0 and device.reopens == 0 for device in devices)


@needs_pty
@pytest.mark.parametrize('msg_format', ['nmea', 'ublox'])
def test_a_serial_port_that_the_program_closed(msg_format):
    master, slave = os.openpty()
    try:
        port = serial.Serial(os.ttyname(slave))
        port.close()
        with pytest.raises(azarashi.AzarashiStreamClosedError, match='^PortNotOpenError: '):
            azarashi.decode_stream(port, msg_format)
        port.open()  # the same object goes on
        os.write(master, FRAME if msg_format == 'ublox' else f'{EEW}\r\n'.encode())
        assert azarashi.decode_stream(port, msg_format) == azarashi.decode(EEW)
        port.close()
    finally:
        os.close(master)
        os.close(slave)


@needs_pty
@pytest.mark.parametrize('msg_format', ['nmea', 'ublox'])
def test_a_serial_port_that_another_thread_closes_amid_a_read(msg_format):
    master, slave = os.openpty()
    try:
        port = serial.Serial(os.ttyname(slave))
        timer = threading.Timer(0.3, port.close)
        timer.start()
        with pytest.raises(azarashi.AzarashiStreamClosedError):
            azarashi.decode_stream(port, msg_format)
        timer.join()
    finally:
        os.close(master)
        os.close(slave)


@pytest.mark.parametrize('msg_format, data', [('nmea', f'{EEW}\r\n'.encode()), ('ublox', FRAME)])
def test_a_port_that_is_closed_amid_a_message_and_opened_again(msg_format, data):
    class Port:
        """Like pySerial, whose read returns nothing when close() wakes it."""
        is_open, timeout = True, 0.1

        def read(self, size=1):
            if not self.data:
                self.is_open = self.staying
            taken, self.data = self.data[:size], self.data[size:]
            return taken

        def readline(self):
            return self.read(len(self.data))

    port = Port()
    port.data, port.staying = data[:20], False
    with pytest.raises(azarashi.AzarashiStreamClosedError):
        for _ in range(2):
            with contextlib.suppress(azarashi.AzarashiTimeoutError):
                azarashi.decode_stream(port, msg_format)
    port.data, port.is_open, port.staying = data, True, True
    assert azarashi.decode_stream(port, msg_format) == azarashi.decode(EEW)


@pytest.mark.parametrize('msg_format, data', [('nmea', f'{EEW}\r\n'.encode()), ('ublox', FRAME + b'\xb5\x62\x02\x13' + FRAME)])
def test_the_end_of_a_stream_that_closes_itself_there(msg_format, data):
    class Response(io.BytesIO):  # of requests or urllib3, over HTTP
        closed = False

        def read(self, size=-1):
            taken = super().read(size)
            self.closed = not taken
            return taken

        def readline(self, size=-1):
            taken = super().readline(size)
            self.closed = not taken
            return taken

        read1 = read

    reports = []
    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(Response(data), msg_format, callback=reports.append)
    assert reports == [azarashi.decode(EEW)] * data.count(data[:20])


@pytest.mark.parametrize('msg_format', ['nmea', 'ublox'])
def test_the_end_of_a_stream_that_only_looks_like_a_port(msg_format):
    class Port(io.BytesIO):
        is_open = True

    with pytest.raises(azarashi.AzarashiNoMoreData):
        azarashi.decode_stream(Port(b''), msg_format)


@pytest.mark.parametrize('msg_format', ['nmea', 'ublox'])
@pytest.mark.parametrize('error, expected', [
    (OSError(errno.EBADF, 'Bad file descriptor'), azarashi.AzarashiStreamClosedError),  # closed, as macOS tells it
    (OSError(errno.ENXIO, 'Device not configured'), azarashi.AzarashiDisconnectedError),  # pulled out
])
def test_how_the_system_ends_the_read_of_a_port(msg_format, error, expected):
    class Port:
        is_open, timeout, fd = True, None, 3

        def read(self, size=1):
            try:
                raise error
            except OSError as e:
                raise serial.SerialException(f'read failed: {e}')  # noqa: B904, as pySerial does

        readline = read

    with pytest.raises(expected):
        azarashi.decode_stream(Port(), msg_format)


@pytest.mark.parametrize('msg_format', ['nmea', 'ublox'])
@pytest.mark.parametrize('error, closes', [
    (type('ProtocolError', (Exception,), {})('Connection broken'), True),  # of urllib3, which is not an OSError
    (http.client.IncompleteRead(b'', 10), False),  # of urllib.request
])
def test_an_http_response_that_breaks_off_is_a_lost_connection(msg_format, error, closes):
    class Response:
        closed = False

        def read(self, size=-1):
            self.closed = closes
            raise error

        readline = read1 = read

    with pytest.raises(azarashi.AzarashiDisconnectedError, match=type(error).__name__):
        azarashi.decode_stream(Response(), msg_format)


def test_a_type_error_of_the_stream_itself_is_not_taken_for_a_closed_one():
    class Broken(io.BytesIO):
        def readline(self, size=-1):
            raise TypeError('a mistake in this class')

    with pytest.raises(TypeError, match='a mistake in this class'):
        azarashi.decode_stream(Broken(b''))


def test_a_stream_whose_closed_is_not_a_truth_value():
    class Stream:
        def closed(self):
            return False

        def readline(self, size=-1):
            raise TypeError('a mistake in this class')

    with pytest.raises(TypeError, match='a mistake in this class'):
        azarashi.decode_stream(Stream())
