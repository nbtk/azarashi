import errno
import weakref
from collections.abc import Callable
from typing import Any, Generic, TypeVar

from ..exceptions import AzarashiArgumentTypeError
from ..exceptions import AzarashiDisconnectedError
from ..exceptions import AzarashiNoMoreData
from ..exceptions import AzarashiReopenStream
from ..exceptions import AzarashiStreamClosedError
from ..exceptions import AzarashiTimeoutError

_T = TypeVar('_T')


class StreamKeyedDict(Generic[_T]):
    """Values keyed by stream identity, whatever its equality and hash. They are dropped when the stream is collected.

    Those of a stream that cannot be weakly referenced are kept, and the stream with them.
    """

    def __init__(self) -> None:
        self._values: dict[int, tuple[Callable[[], object], _T]] = {}

    def get(self, stream: object, default: _T | None = None) -> _T | None:
        owner, value = self._values.get(id(stream), (None, None))
        return value if owner is not None and owner() is stream else default

    def __setitem__(self, stream: object, value: _T) -> None:
        key = id(stream)
        try:
            self._values[key] = weakref.ref(stream, lambda _: self._values.pop(key, None)), value
        except TypeError:
            self._values[key] = lambda: stream, value

    def discard(self, stream: object) -> None:
        self._values.pop(id(stream), None)

    def clear(self) -> None:
        self._values.clear()


def _owner_of(reader: Callable[..., Any]) -> object:
    """The stream that a reader is a method of, or the reader itself when it is not a method."""
    owner: object = getattr(reader, '__self__', None)
    return reader if owner is None else owner


class ReaderStore(Generic[_T]):
    """Values per bound reader method or unbound callable, retained according to StreamKeyedDict."""

    def __init__(self, factory: Callable[[], _T]) -> None:
        self._factory = factory
        self._by_owner: StreamKeyedDict[dict[str, _T]] = StreamKeyedDict()  # owner -> {name of the method: value}
        _stores.add(self)

    def get(self, reader: Callable[..., Any]) -> _T:
        owner = _owner_of(reader)
        name = '' if owner is reader else reader.__name__
        values = self._by_owner.get(owner)
        if values is None:
            values = {}
            self._by_owner[owner] = values
        if name not in values:
            values[name] = self._factory()
        return values[name]

    def discard(self, reader: Callable[..., Any]) -> None:
        """Discard every method's state for this owner, or this unbound callable's state."""
        self._by_owner.discard(_owner_of(reader))


_stores: weakref.WeakSet[ReaderStore[Any]] = weakref.WeakSet()


def discard_reading_state(reader: Callable[..., Any]) -> None:
    """Discard what every store keeps for the owner of a reader."""
    for store in _stores:
        store.discard(reader)


def _has_read_timeout(reader: Callable[..., Any]) -> bool:
    """Whether an empty or partial read may only mean that the stream's read timeout expired (e.g. pySerial)."""
    return getattr(getattr(reader, '__self__', None), 'timeout', None) is not None


def _is_closed_port(stream: object) -> bool:
    """Whether this is a pySerial port that the program closed, e.g. while another thread was reading it."""
    # close() wakes the read before it says that the port is not open, but on Linux after dropping the fd
    is_open: object = getattr(stream, 'is_open', None)
    return is_open is not None and (not is_open or getattr(stream, 'fd', 0) is None)


def _is_of_closed_fd(error: Exception) -> bool:
    causes = (error, error.__context__)  # pySerial raises its own error for that of the system
    return any(isinstance(cause, OSError) and cause.errno == errno.EBADF for cause in causes)


def _empty_read_error(reader: Callable[..., Any]) -> AzarashiTimeoutError | AzarashiReopenStream | AzarashiNoMoreData:
    """The error for a read that delivered nothing."""
    owner = getattr(reader, '__self__', None)
    if _is_closed_port(owner):
        return AzarashiStreamClosedError('the stream was closed')
    if _has_read_timeout(reader):
        return AzarashiTimeoutError('Timed Out')
    if hasattr(owner, 'rfc2217_send_subnegotiation'):  # pySerial's rfc2217://, which does not raise an error itself
        return AzarashiDisconnectedError('the connection was closed')
    return AzarashiNoMoreData('Encountered EOF')


def _check_read_kind(data: object, kinds: tuple[type, ...], expected: str) -> None:
    """Refuse what a stream gave when its format cannot read that kind; None is a read that brought nothing."""
    if data is not None and not isinstance(data, kinds):
        raise AzarashiArgumentTypeError(f'the stream gave {type(data).__name__}, but {expected}')


def _read_stream(reader: Callable[..., _T], reader_args: tuple[Any, ...]) -> _T:
    """Read from a stream, reporting a stream that failed rather than one that ended."""
    try:
        return reader(*reader_args)
    # a TimeoutError is here on purpose: a file over a socket with settimeout() raises it and is
    # left unusable, so the way on is a new stream, not another read. pySerial hands over what it
    # read instead of raising, and that is the read timeout AzarashiTimeoutError is for.
    except Exception as e:
        owner = getattr(reader, '__self__', None)
        closed = getattr(owner, 'closed', False) is True
        # an io object raises ValueError once it is closed, and a pySerial port PortNotOpenError, or TypeError or
        # AttributeError when it is closed amid the read. On macOS that read fails as one of a closed fd
        if _is_closed_port(owner) or closed and isinstance(e, ValueError) or _is_of_closed_fd(e):
            raise AzarashiStreamClosedError(f'{type(e).__name__}: {e}') from e
        if isinstance(e, OSError):  # e.g. serial.SerialException once the device is unplugged
            raise AzarashiDisconnectedError(f'{type(e).__name__}: {e}') from e
        raise  # an error from somewhere else is not the stream failing


def pop_bytes(size: int,
              buf: bytearray,
              reader: Callable[..., bytes | None],
              reader_args: tuple[Any, ...],
              msg_format: str) -> bytes:
    """Read the binary stream until buf holds size bytes, and take them. What was read stays in buf when a read fails."""
    while size > len(buf):
        data = _read_stream(reader, reader_args)
        _check_read_kind(data, (bytes, bytearray, memoryview), f'{msg_format} reads bytes: open the stream in binary mode')
        if not data:
            raise _empty_read_error(reader)
        buf += data
    ret = bytes(buf[:size])
    del buf[:size]
    return ret


_partial_lines: ReaderStore[list[Any]] = ReaderStore(list)  # the parts of a line, str or bytes as read
#: what is kept of a line without an end. The longest sentence is 76 characters, so the one that is coming is in it
max_partial_line = 1024


def read_line(reader: Callable[..., str | bytes], reader_args: tuple[Any, ...]) -> str | bytes:
    """Read a line; a line cut off by a read timeout is kept and completed on the next call."""
    partial = _partial_lines.get(reader)
    try:
        line = _read_stream(reader, reader_args)
        _check_read_kind(line, (str, bytes, bytearray), 'a line is read as str or bytes')
        if not line:
            raise _empty_read_error(reader)
    except AzarashiReopenStream:
        partial.clear()  # the rest of the line can never arrive, and would corrupt the next one
        raise
    if _has_read_timeout(reader):
        complete = line.endswith(b'\n') if isinstance(line, (bytes, bytearray)) else line.endswith('\n')
        if not complete:
            partial[:] = [line[:0].join(partial + [line])[-max_partial_line:]]
            raise AzarashiTimeoutError('Timed Out')
    if partial:
        line = line[:0].join(partial + [line])
        partial.clear()
    return line
