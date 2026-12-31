import contextlib
import os
import stat
import sys
from collections.abc import Callable
from typing import Any, BinaryIO

import serial


def open_input(path: str, baudrate: int = 9600) -> BinaryIO | serial.SerialBase:
    """Open the input of the command line tools as a binary stream.

    'stdin', regular files and named pipes are read as they are. Anything else, such as a
    serial device, a port name like COM3 or a pySerial URL, is opened with pySerial.
    """
    if path == 'stdin':
        return sys.stdin.buffer
    try:
        is_file = not stat.S_ISCHR(os.stat(path).st_mode)
    except OSError:  # COM3, socket://... and other names that are not paths
        is_file = False
    if is_file:
        return open(path, mode='rb')
    return serial.serial_for_url(path, baudrate=baudrate, timeout=None)


def _is_same_file(source: BinaryIO | serial.SerialBase, copy: BinaryIO) -> bool:
    try:
        copied = os.fstat(copy.fileno())
        return not stat.S_ISCHR(copied.st_mode) and os.path.samestat(os.fstat(source.fileno()), copied)  # e.g. /dev/null
    except (AttributeError, OSError, ValueError):  # a stream without a file descriptor
        return False


def open_streams(path: str, baudrate: int, record: str | None) -> 'BinaryIO | serial.SerialBase | RecordingStream':
    """Open the input, and the file that it is recorded to, or end the command with the reason that it cannot."""
    try:
        if sys.stdin is None and path == 'stdin':
            raise OSError('the standard input is closed')
        source = open_input(path, baudrate)
        if record is None:
            return source
        copy = open(record, mode='ab')
        if _is_same_file(source, copy):
            raise ValueError(f'{record} is the input too, and would grow without end')
        return RecordingStream(source, copy)
    except (OSError, ValueError, OverflowError) as e:  # the last two for a port or a baud rate that pySerial does not take
        sys.exit(f'# [{type(e).__name__}] {e}')


class RecordingStream:
    """Passes a binary stream through while appending every byte read from it to a file.

    If the file cannot be written, recording stops with a warning on stderr and reading goes on,
    since what was read has to reach the decoder.
    """

    def __init__(self, stream: BinaryIO | serial.SerialBase, record: BinaryIO) -> None:
        self._stream = stream
        self._record: BinaryIO | None = record

    def __getattr__(self, name: str) -> Any:
        return getattr(self._stream, name)

    def _copy(self, data: bytes) -> bytes:
        if data and self._record is not None:
            try:
                self._record.write(data)
                self._record.flush()
            except (OSError, ValueError) as e:  # e.g. a full disk, or a record file closed elsewhere
                record, self._record = self._record, None
                with contextlib.suppress(OSError, ValueError):  # closing flushes what could not be written
                    record.close()
                with contextlib.suppress(OSError):  # stderr can be a file on the same full disk
                    print(f'# recording stopped: [{type(e).__name__}] {e}', file=sys.stderr)
        return data

    def read(self, *args: Any) -> bytes:
        return self._copy(self._stream.read(*args))

    def read1(self, *args: Any) -> bytes:
        read1: Callable[..., bytes] | None = getattr(self._stream, 'read1', None)
        if callable(read1):
            return self._copy(read1(*args))
        return self._copy(self._stream.read(1))  # one byte at a time, as decode_stream() reads such streams

    def readline(self, *args: Any) -> bytes:
        return self._copy(self._stream.readline(*args))

    def close(self) -> None:
        try:
            self._stream.close()
        finally:
            if self._record is not None:
                self._record.close()
