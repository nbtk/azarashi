import contextlib
import inspect
import io
import logging
import numbers
import threading
import time
import warnings
from collections.abc import Callable, Collection, Hashable, Iterable, Iterator
from decimal import Decimal
from datetime import datetime
from functools import partial
from typing import Any, Literal, Protocol, TypeAlias, cast

from .streams import hex_message_extractor
from .streams import nmea_message_extractor
from .streams import l1s_message_extractor
from .streams import ublox_message_extractor
from .streams.state import StreamKeyedDict
from .streams.state import discard_reading_state
from .streams.state import reader_lock as _reader_lock
from .streams.state import stream_lock
from .streams.data_time import data_clocks
from .decoders import hex as hex_decoder
from .decoders import net as net_decoder
from .decoders import nmea as nmea_decoder
from .decoders import l1s as l1s_decoder
from .decoders import ubx as ublox_decoder
from .exceptions import AzarashiArgumentTypeError
from .exceptions import AzarashiInvalidMessageError
from .exceptions import AzarashiReadOn
from .exceptions import AzarashiStopReading
from .exceptions import AzarashiTimeoutError
from .exceptions import AzarashiUnsupportedFormatError
from ._legacy.arguments import takes_msg_type
from .reports import Report

StreamFormat: TypeAlias = Literal['nmea', 'hex', 'ublox', 'l1s']
#: 'net' carries one datagram and not a stream, and a record of 'l1s' needs the PRN at the head of its archive
MessageFormat: TypeAlias = Literal['nmea', 'hex', 'ublox', 'net']
MessageName: TypeAlias = Literal['DCR', 'DCX', 'EWSS']
MESSAGE_TYPES: tuple[MessageName, ...] = ('DCR', 'DCX', 'EWSS')


class SupportsReadline(Protocol):
    """A stream of lines, for 'nmea' and 'hex': a text or binary file, pySerial, ..."""

    def readline(self) -> str | bytes: ...


class SupportsRead1(Protocol):
    """A buffered binary stream, for 'ublox' and 'l1s'."""

    def read1(self) -> bytes: ...


class SupportsRead(Protocol):
    """A binary stream that is read one byte at a time, for 'ublox' and 'l1s': pySerial, an unbuffered file, ..."""

    def read(self, size: int, /) -> bytes | None: ...


QzssDcrStream: TypeAlias = SupportsReadline | SupportsRead1 | SupportsRead

ReportKey: TypeAlias = tuple[type[Report], Hashable]
caches: StreamKeyedDict[dict[ReportKey, datetime]] = StreamKeyedDict()
deliveries: StreamKeyedDict[set[ReportKey]] = StreamKeyedDict()
cache_size = 4096
#: seconds for unique=True. A DCX message has a day of the week and no date, so the same warning a week later is the same message
UNIQUE_PERIOD = 24 * 60 * 60


def _cached(cache: dict[ReportKey, datetime], keys: Collection[ReportKey], received: datetime) -> dict[ReportKey, datetime]:
    updated = {k: stamp for k, stamp in cache.items() if k not in keys}
    updated.update(dict.fromkeys(keys, received))
    return dict(list(updated.items())[-cache_size:])


#: for caches and deliveries. The lock of the stream does not do, as another thread holds it while it waits for data
_history_lock = threading.RLock()


class History:
    """What a stream, or a receiver, has delivered, for unique."""

    def __init__(self, stream: object, unique: bool | float) -> None:
        self._stream = stream
        self._period = UNIQUE_PERIOD if unique is True else unique

    def begin(self, report: Report, received: datetime) -> list[ReportKey]:
        """The keys of the news in a report that is to be delivered, or none when it brings no news."""
        news = [(type(report), part) for part in report._news()]  # pyright: ignore[reportPrivateUsage]
        with _history_lock:
            cache = caches.get(self._stream) or {}
            in_delivery = deliveries.get(self._stream) or set()  # by another thread
            keys = [key for key in news if key not in in_delivery]
            # no keys are left when all of them are in delivery, and that is no news either
            if all(self._is_recent(cache.get(key), received) for key in keys):
                caches[self._stream] = _cached(cache, keys, received)
                return []
            deliveries[self._stream] = in_delivery | set(keys)
            return keys

    def _is_recent(self, seen: datetime | None, received: datetime) -> bool:
        # one that is far ahead is not recent: its time was wrong, and would hide every later one
        return seen is not None and abs((received - seen).total_seconds()) <= self._period

    def end(self, keys: list[ReportKey], delivered: datetime | None) -> None:
        """Finish a delivery: of a report received at that time, or None when it failed, so that the next copy is delivered."""
        with _history_lock:
            if delivered is not None:
                caches[self._stream] = _cached(caches.get(self._stream) or {}, keys, delivered)
            deliveries[self._stream] = (deliveries.get(self._stream) or set()) - set(keys)


def _check_format(msg_format: object, formats: tuple[str, ...]) -> None:
    if not isinstance(msg_format, str):
        raise AzarashiArgumentTypeError(f'msg_format must be a str, not {type(msg_format).__name__}')
    if msg_format not in formats:
        raise AzarashiUnsupportedFormatError(f'Unknown Message Format: {msg_format}; give one of {", ".join(formats)}')


def _check_message(msg: object) -> None:
    if not isinstance(msg, (str, bytes, bytearray)):
        raise AzarashiArgumentTypeError(f'msg must be str or bytes, not {type(msg).__name__}')


def _check_timestamp(timestamp: object) -> None:
    if timestamp is not None and not isinstance(timestamp, datetime):
        raise AzarashiArgumentTypeError(f'timestamp must be a datetime, not {type(timestamp).__name__}')


def check_callback(callback: object, callback_args: object, callback_kwargs: object) -> None:
    if callback is not None and not callable(callback):
        raise AzarashiArgumentTypeError(f'callback must be callable, not {type(callback).__name__}')
    try:
        iter(cast(Iterable[Any], callback_args))  # raises for what cannot be iterated
    except TypeError:
        raise AzarashiArgumentTypeError(
            f'callback_args must be a sequence, not {type(callback_args).__name__}') from None
    if callback_kwargs is None:
        return
    keys = getattr(callback_kwargs, 'keys', None)  # ** asks for this method
    if not callable(keys) or not all(isinstance(key, str) for key in cast(Iterable[object], keys())):
        raise AzarashiArgumentTypeError(
            f'callback_kwargs must map names to values, not {type(callback_kwargs).__name__}')


def _check_on_error(on_error: object) -> None:
    if on_error is not None and not callable(on_error):
        raise AzarashiArgumentTypeError(f'on_error must be callable, not {type(on_error).__name__}')


def check_unique(unique: object) -> None:
    if unique is not None and not isinstance(unique, (numbers.Real, Decimal)):  # a bool is a number too
        raise AzarashiArgumentTypeError(
            f'unique must be a truth value or a number of seconds, not {type(unique).__name__}')


#: what message_types= takes. A tuple is a Collection too, but mypy reads ('DCR',) as a tuple of str without it
MessageTypes: TypeAlias = MessageName | tuple[MessageName, ...] | Collection[MessageName]


def carried_message_types(msg_format: str) -> tuple[MessageName, ...]:
    """Give the kinds of messages that a format can carry."""
    return ('DCR', 'DCX') if msg_format == 'l1s' else MESSAGE_TYPES


def select_message_types(message_types: MessageTypes | None, msg_format: str,
                    ignore_dcr: bool | None, ignore_dcx: bool | None, stacklevel: int) -> tuple[MessageName, ...]:
    """Give the kinds of messages to pass on, all that the format carries unless the caller says otherwise."""
    if ignore_dcr is None and ignore_dcx is None:
        return carried_message_types(msg_format) if message_types is None else _check_message_types(message_types)
    if message_types is not None:
        raise AzarashiArgumentTypeError('message_types cannot be combined with ignore_dcr or ignore_dcx, which are deprecated')
    warnings.warn('ignore_dcr and ignore_dcx are deprecated and will be removed in 2.0.0; use message_types',
                  DeprecationWarning, stacklevel=stacklevel + 1)
    # DCX only when it is asked for, and never EWSS
    ignored = {'DCR': bool(ignore_dcr), 'DCX': ignore_dcx is None or bool(ignore_dcx), 'EWSS': True}
    return tuple(name for name in MESSAGE_TYPES if not ignored[name])


def _check_message_types(message_types: object) -> tuple[MessageName, ...]:
    names = (message_types,) if isinstance(message_types, str) else message_types
    # an iterator is refused too: it would be empty at the next call
    if not isinstance(names, Collection) or not all(isinstance(name, str) for name in cast(Collection[object], names)):
        raise AzarashiArgumentTypeError(
            f'message_types must be a name or a collection of names, not {type(message_types).__name__}')
    given = cast(Collection[str], names)
    for name in given:
        if name not in MESSAGE_TYPES:
            raise AzarashiUnsupportedFormatError(f'Unknown Message Type: {name}; give DCR, DCX or EWSS')
    if not given:
        raise AzarashiUnsupportedFormatError('message_types is empty; give at least one of DCR, DCX and EWSS')
    return tuple(name for name in MESSAGE_TYPES if name in given)


def _check_carried(message_types: Collection[MessageName], msg_format: str) -> None:
    if 'EWSS' in message_types and 'EWSS' not in carried_message_types(msg_format):
        raise AzarashiUnsupportedFormatError(f'Message Format {msg_format} carries no EWSS message')


@takes_msg_type
def decode(msg: str | bytes, msg_format: MessageFormat = 'nmea', timestamp: datetime | None = None) -> Report:
    """Decode one message.

    timestamp is the time it was received, by default now. It completes the dates in the message.
    AzarashiDecodeError is raised for a message that cannot be decoded.
    """
    _check_message(msg)
    if cast(str, msg_format) == 'l1s':  # a caller can pass it in spite of the annotation
        raise AzarashiUnsupportedFormatError(
            'Message Format l1s is read as a stream, which gives the PRN; use decode_stream()')
    _check_format(msg_format, ('nmea', 'hex', 'ublox', 'net'))
    _check_timestamp(timestamp)
    return _decode(msg, msg_format, timestamp)


def _decode(msg: str | bytes, msg_format: str, timestamp: datetime | None) -> Report:
    if not msg:
        raise AzarashiInvalidMessageError('Empty Message')

    if msg_format == 'hex':
        return hex_decoder.Decoder(msg, timestamp=timestamp).decode()
    if msg_format == 'net':
        return net_decoder.Decoder(msg, timestamp=timestamp).decode()
    if msg_format == 'nmea':
        return nmea_decoder.Decoder(msg, timestamp=timestamp).decode()
    if msg_format == 'l1s':
        return l1s_decoder.Decoder(msg, timestamp=timestamp).decode()
    return ublox_decoder.Decoder(msg, timestamp=timestamp).decode()


_EXTRACTORS: dict[str, Callable[..., str | bytes]] = {
    'nmea': nmea_message_extractor,
    'hex': hex_message_extractor,
    'ublox': ublox_message_extractor,
    'l1s': l1s_message_extractor,
}


def _read1_arguments(read1: Callable[..., Any]) -> tuple[Any, ...]:
    """read1() of a file in a zip archive, unlike the others, needs a size."""
    if inspect.ismethod(read1):  # the others are not written in Python
        try:
            inspect.signature(read1).bind()
        except TypeError:
            return (-1,)
    return ()


def _replace_undecodable(stream: QzssDcrStream) -> None:
    """Let line noise through a text stream, as through a binary one. The checksum rejects it.

    The error that it raises instead would also lose the lines after it that have been read ahead.
    """
    if isinstance(stream, io.TextIOWrapper) and stream.errors == 'strict':
        with contextlib.suppress(io.UnsupportedOperation):  # the program has read from it before
            stream.reconfigure(errors='replace')


def _select_reader(stream: QzssDcrStream, msg_format: str) -> tuple[Callable[..., Any], tuple[Any, ...]]:
    """The method that reads a stream in a format, and its arguments."""
    if msg_format == 'net':
        raise AzarashiUnsupportedFormatError(
            "Message Format net is not a stream format; use decode(data, 'net') for each datagram")
    _check_format(msg_format, tuple(_EXTRACTORS))
    if msg_format in ('nmea', 'hex'):
        if callable(readline := getattr(stream, 'readline', None)):
            return readline, ()
        raise AzarashiArgumentTypeError(f'readline() does not exist: {type(stream)}')
    for owner in (stream, getattr(stream, 'buffer', None)):  # the buffer of a text stream, such as sys.stdin
        if callable(read1 := getattr(owner, 'read1', None)):
            return read1, _read1_arguments(read1)
    if callable(read := getattr(stream, 'read', None)):
        return read, (1,)  # positional: raw streams (io.FileIO, SocketIO) reject read(size=1)
    raise AzarashiArgumentTypeError(f'Neither read() nor read1() exists: {type(stream)}')


def _check_stream_timestamp(timestamp: object, msg_format: str) -> None:
    _check_timestamp(timestamp)
    if msg_format == 'l1s' and timestamp is not None:
        raise AzarashiUnsupportedFormatError(
            'Message Format l1s gives the time of every message; do not give a timestamp')


def data_time(stream: QzssDcrStream, msg_format: str) -> datetime | None:
    """The last time that the data of a stream gave, or None."""
    return data_clocks.get(_select_reader(stream, msg_format)[0]).now()


@takes_msg_type
def reset_reading_state(stream: QzssDcrStream, msg_format: StreamFormat = 'nmea') -> None:
    """Throw away what has been read and not returned yet. What unique remembers is kept.

    End every decode_stream() and callback that uses the stream before you call this.
    """
    reader, _ = _select_reader(stream, msg_format)
    with stream_lock(stream), _reader_lock(reader):
        discard_reading_state(reader)


@takes_msg_type
def decode_stream(stream: QzssDcrStream,
                  msg_format: StreamFormat = 'nmea',
                  callback: Callable[..., object] | None = None,
                  callback_args: tuple[Any, ...] | list[Any] = (),
                  callback_kwargs: dict[str, Any] | None = None,
                  unique: bool | float = False,
                  ignore_dcr: bool | None = None,
                  ignore_dcx: bool | None = None,
                  timestamp: datetime | None = None,
                  *,
                  message_types: MessageTypes | None = None) -> Report:
    """Read a stream until the next message, and return its report. With a callback, go on for ever.

    unique passes over a message that came before within 24 hours, or within a number of seconds.
    message_types chooses the kinds: 'DCR', 'DCX', 'EWSS', or several of them. By default all are given,
    and a later version can add a kind. ignore_dcr and ignore_dcx are deprecated.

    AzarashiReadOn is raised where the next call goes on, AzarashiReopenStream when the stream has to be
    opened again, and AzarashiStopReading at the end of the data.
    """
    # the call is checked in full before anything is read
    reader, reader_args = _select_reader(stream, msg_format)
    extractor = _EXTRACTORS[msg_format]
    check_callback(callback, callback_args, callback_kwargs)
    check_unique(unique)
    _check_stream_timestamp(timestamp, msg_format)
    chosen = select_message_types(message_types, msg_format, ignore_dcr, ignore_dcx, stacklevel=3)  # the caller of the decorated function
    callback_args = tuple(callback_args)  # an iterator would be empty at the second message
    if callback_kwargs is None:
        callback_kwargs = {}
    history = History(stream, unique) if unique else None
    keys: list[ReportKey] = []
    _check_carried(chosen, msg_format)
    if 'EWSS' in chosen and msg_format != 'hex':
        extractor = partial(extractor, ewss=True)

    lock = stream_lock(stream)
    reading_lock = _reader_lock(reader)
    with lock:
        _replace_undecodable(stream)
    while True:
        with lock:  # the state of a stream belongs to one thread at a time, message by message
            with reading_lock:  # shared buffers must yield one complete frame at a time
                msg = extractor(reader, reader_args=reader_args)
            report = _decode(msg, msg_format, timestamp or data_clocks.get(reader).now())

            if report.message_type not in chosen:
                continue

            received = report.timestamp  # the callback may change that of the report
            if history is not None:
                keys = history.begin(report, received)
                if not keys:
                    continue

        delivered = None
        try:  # the callback runs without the lock, so it cannot block or deadlock the other readers
            if callback is not None:
                callback(report, *callback_args, **callback_kwargs)
            delivered = received
        finally:
            if history is not None:
                history.end(keys, delivered)

        if callback is None:
            return report


def _log(error: AzarashiReadOn) -> None:
    logging.getLogger('azarashi').warning('[%s] %s', type(error).__name__, error)


#: seconds. A read that times out sooner did not wait, as on a port with timeout=0, so the loop waits in its place
_SHORTEST_WAIT = 0.01


class _Reports:
    """The reports of a stream, one after another. After an exception it goes on, which a generator does not."""

    def __init__(self, read: Callable[[], Report], on_error: Callable[[AzarashiReadOn], object]) -> None:
        self._read = read
        self._on_error = on_error
        self._has_ended = False

    def __iter__(self) -> Iterator[Report]:
        return self

    def __next__(self) -> Report:
        while not self._has_ended:
            began = time.monotonic()
            try:
                return self._read()
            except AzarashiTimeoutError:  # the rest of the message is still to come
                if time.monotonic() - began < _SHORTEST_WAIT:
                    time.sleep(_SHORTEST_WAIT)
            except AzarashiReadOn as e:
                self._on_error(e)
            except AzarashiStopReading:
                self._has_ended = True
        raise StopIteration


def iter_stream(stream: QzssDcrStream,
                msg_format: StreamFormat = 'nmea',
                *,
                unique: bool | float = False,
                timestamp: datetime | None = None,
                message_types: MessageTypes | None = None,
                on_error: Callable[[AzarashiReadOn], object] | None = None) -> Iterator[Report]:
    """Iterate over the reports of a stream until the data ends.

    A message that cannot be decoded is passed over. on_error is called with its exception, which is logged by default.
    AzarashiReopenStream is raised when the stream has to be opened again. The other arguments are those of decode_stream().
    """
    # the call is checked here, and not when the first report is asked for
    _select_reader(stream, msg_format)
    check_unique(unique)
    _check_stream_timestamp(timestamp, msg_format)
    chosen = select_message_types(message_types, msg_format, None, None, stacklevel=2)
    _check_carried(chosen, msg_format)
    _check_on_error(on_error)
    return _Reports(partial(decode_stream, stream, msg_format, unique=unique, timestamp=timestamp, message_types=chosen),
                    _log if on_error is None else on_error)
