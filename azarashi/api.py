import numbers
import warnings
from collections.abc import Callable, Collection, Hashable, Iterable
from decimal import Decimal
from datetime import datetime
from functools import partial
from typing import Any, Literal, Protocol, TypeAlias, cast

from .streams import hex_qzss_dcr_message_extractor
from .streams import nmea_qzss_dcr_message_extractor
from .streams import l1s_qzss_dcr_message_extractor
from .streams import ublox_qzss_dcr_message_extractor
from .streams.state import StreamKeyedDict
from .streams.state import reader_lock as _reader_lock
from .streams.state import reset_partial_lines
from .streams.state import stream_lock
from .streams.nmea import reset_pending_sentences
from .streams.ublox import buffers as _ublox_buffers
from .streams.data_time import data_clocks
from .streams.ewss import pending_frames as _ewss_frames
from .streams.l1s import archives as _l1s_archives
from .streams.l1s import buffers as _l1s_buffers
from .decoders import hex as hex_decoder
from .decoders import net as net_decoder
from .decoders import nmea as nmea_decoder
from .decoders import l1s as l1s_decoder
from .decoders import ubx as ublox_decoder
from .exceptions import AzarashiArgumentTypeError
from .exceptions import AzarashiInvalidMessageError
from .exceptions import AzarashiUnsupportedFormatError
from ._legacy.arguments import takes_msg_type
from .reports import Report

StreamFormat: TypeAlias = Literal['nmea', 'hex', 'ublox', 'l1s']
#: 'net' carries one datagram and not a stream, and a record of 'l1s' needs the PRN at the head of its archive
MessageFormat: TypeAlias = Literal['nmea', 'hex', 'ublox', 'net']
MessageName: TypeAlias = Literal['DCR', 'DCX', 'EWSS']
MESSAGES: tuple[MessageName, ...] = ('DCR', 'DCX', 'EWSS')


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

_ReportKey: TypeAlias = tuple[type[Report], Hashable]
caches: StreamKeyedDict[dict[_ReportKey, datetime]] = StreamKeyedDict()
deliveries: StreamKeyedDict[set[_ReportKey]] = StreamKeyedDict()
cache_size = 256
#: seconds for unique=True. A DCX message has a day of the week and no date, so the same warning a week later is the same message
UNIQUE_PERIOD = 24 * 60 * 60


def _cached(cache: dict[_ReportKey, datetime], keys: Collection[_ReportKey], received: datetime) -> dict[_ReportKey, datetime]:
    updated = {k: stamp for k, stamp in cache.items() if k not in keys}
    updated.update(dict.fromkeys(keys, received))
    return dict(list(updated.items())[-cache_size:])


class _History:
    """What a stream has delivered, for unique. Call the methods with the lock of the stream held."""

    def __init__(self, stream: QzssDcrStream, period: float) -> None:
        self._stream = stream
        self._period = period

    def begin(self, report: Report) -> list[_ReportKey]:
        """The keys of the news in a report that is to be delivered, or none when it brings no news."""
        cache = caches.get(self._stream) or {}
        in_delivery = deliveries.get(self._stream) or set()  # by another thread
        news = [(type(report), part) for part in report._news()]  # pyright: ignore[reportPrivateUsage]
        keys = [key for key in news if key not in in_delivery]
        if all(self._is_recent(cache.get(key), report.timestamp) for key in keys):
            caches[self._stream] = _cached(cache, keys, report.timestamp)
            return []
        deliveries[self._stream] = in_delivery | set(keys)
        return keys

    def _is_recent(self, seen: datetime | None, received: datetime) -> bool:
        # one that is far ahead is not recent: its time was wrong, and would hide every later one
        return seen is not None and abs((received - seen).total_seconds()) <= self._period

    def end(self, keys: list[_ReportKey], delivered: datetime | None) -> None:
        """Finish a delivery: of a report received at that time, or None when it failed, so that the next copy is delivered."""
        if delivered is not None:
            caches[self._stream] = _cached(caches.get(self._stream) or {}, keys, delivered)
        deliveries[self._stream] = (deliveries.get(self._stream) or set()) - set(keys)


def _check_format(msg_format: object, formats: tuple[str, ...]) -> None:
    if not isinstance(msg_format, str):
        raise AzarashiArgumentTypeError(f'msg_format must be a str, not {type(msg_format).__name__}')
    if msg_format not in formats:
        raise AzarashiUnsupportedFormatError(f'Unknown Message Format: {msg_format}')


def _check_message(msg: object) -> None:
    if not isinstance(msg, (str, bytes, bytearray)):
        raise AzarashiArgumentTypeError(f'msg must be str or bytes, not {type(msg).__name__}')


def _check_timestamp(timestamp: object) -> None:
    if timestamp is not None and not isinstance(timestamp, datetime):
        raise AzarashiArgumentTypeError(f'timestamp must be a datetime, not {type(timestamp).__name__}')


def _check_callback(callback: object, callback_args: object, callback_kwargs: object) -> None:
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


def _check_unique(unique: object) -> None:
    if unique is not None and not isinstance(unique, (numbers.Real, Decimal)):  # a bool is a number too
        raise AzarashiArgumentTypeError(
            f'unique must be a truth value or a number of seconds, not {type(unique).__name__}')


#: what messages= takes. A tuple is a Collection too, but mypy reads ('DCR',) as a tuple of str without it
Messages: TypeAlias = MessageName | tuple[MessageName, ...] | Collection[MessageName]


def carried_messages(msg_format: str) -> tuple[MessageName, ...]:
    """Give the kinds of messages that a format can carry."""
    return ('DCR', 'DCX') if msg_format == 'l1s' else MESSAGES


def select_messages(messages: Messages | None, msg_format: str,
                    ignore_dcr: bool | None, ignore_dcx: bool | None, stacklevel: int) -> tuple[MessageName, ...]:
    """Give the kinds of messages to pass on, all that the format carries unless the caller says otherwise."""
    if ignore_dcr is None and ignore_dcx is None:
        return carried_messages(msg_format) if messages is None else _check_messages(messages)
    if messages is not None:
        raise AzarashiArgumentTypeError('messages cannot be combined with ignore_dcr or ignore_dcx, which are deprecated')
    warnings.warn('ignore_dcr and ignore_dcx are deprecated and will be removed in 2.0.0; use messages',
                  DeprecationWarning, stacklevel=stacklevel + 1)
    # DCX only when it is asked for, and never EWSS
    ignored = {'DCR': bool(ignore_dcr), 'DCX': ignore_dcx is None or bool(ignore_dcx), 'EWSS': True}
    return tuple(name for name in MESSAGES if not ignored[name])


def _check_messages(messages: object) -> tuple[MessageName, ...]:
    names = (messages,) if isinstance(messages, str) else messages
    # an iterator is refused too: it would be empty at the next call
    if not isinstance(names, Collection) or not all(isinstance(name, str) for name in cast(Collection[object], names)):
        raise AzarashiArgumentTypeError(
            f'messages must be a name or a collection of names, not {type(messages).__name__}')
    given = cast(Collection[str], names)
    for name in given:
        if name not in MESSAGES:
            raise AzarashiUnsupportedFormatError(f'Unknown Message: {name}; give DCR, DCX or EWSS')
    if not given:
        raise AzarashiUnsupportedFormatError('messages is empty; give at least one of DCR, DCX and EWSS')
    return tuple(name for name in MESSAGES if name in given)


@takes_msg_type
def decode(msg: str | bytes, msg_format: MessageFormat = 'nmea', timestamp: datetime | None = None) -> Report:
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


def _select_reader(stream: QzssDcrStream, msg_format: str) -> tuple[
        Callable[..., str | bytes], Callable[..., Any], tuple[Any, ...]]:
    extractor: Callable[..., str | bytes]
    reader: Callable[..., Any]
    reader_args: tuple[Any, ...]
    if msg_format == 'net':
        raise AzarashiUnsupportedFormatError(
            "Message Format net is not a stream format; use decode(data, 'net') for each datagram")
    _check_format(msg_format, ('nmea', 'hex', 'ublox', 'l1s'))
    if msg_format in ('hex', 'nmea'):
        if not callable(readline := getattr(stream, 'readline', None)):
            raise AzarashiArgumentTypeError(f'readline() does not exist: {type(stream)}')
        extractor = hex_qzss_dcr_message_extractor if msg_format == 'hex' else nmea_qzss_dcr_message_extractor
        reader = readline
        reader_args = ()
    else:
        extractor = l1s_qzss_dcr_message_extractor if msg_format == 'l1s' else ublox_qzss_dcr_message_extractor
        if callable(read1 := getattr(stream, 'read1', None)):
            reader = read1
            reader_args = ()
        elif callable(buffer_read1 := getattr(getattr(stream, 'buffer', None), 'read1', None)):
            reader = buffer_read1
            reader_args = ()
        elif callable(read := getattr(stream, 'read', None)):
            reader = read
            reader_args = (1,)  # positional: raw streams (io.FileIO, SocketIO) reject read(size=1)
        else:
            raise AzarashiArgumentTypeError(f'Neither read() nor read1() exists: {type(stream)}')

    return extractor, reader, reader_args


def data_time(stream: QzssDcrStream, msg_format: str) -> datetime | None:
    """The last time that the data of a stream gave, or None."""
    return data_clocks.get(_select_reader(stream, msg_format)[1]).now()


@takes_msg_type
def reset_reading_state(stream: QzssDcrStream, msg_format: StreamFormat = 'nmea') -> None:
    """Throw away the data that has been received only in part. What unique remembers is kept.

    End every decode_stream() and callback that uses the stream before you call this.
    """
    _, reader, _ = _select_reader(stream, msg_format)
    with stream_lock(stream), _reader_lock(reader):
        reset_partial_lines(reader)
        reset_pending_sentences(reader)
        _ublox_buffers.discard(reader)
        _ewss_frames.discard(reader)
        data_clocks.discard(reader)
        _l1s_buffers.discard(reader)
        _l1s_archives.discard(reader)  # reading again starts from the archive's PRN


@takes_msg_type
def decode_stream(stream: QzssDcrStream,
                  msg_format: StreamFormat = 'nmea',
                  callback: Callable[..., object] | None = None,
                  callback_args: tuple[Any, ...] = (),
                  callback_kwargs: dict[str, Any] | None = None,
                  unique: bool | float = False,
                  ignore_dcr: bool | None = None,
                  ignore_dcx: bool | None = None,
                  timestamp: datetime | None = None,
                  messages: Messages | None = None) -> Report:
    # the call is checked in full before anything is read
    extractor, reader, reader_args = _select_reader(stream, msg_format)
    _check_callback(callback, callback_args, callback_kwargs)
    _check_unique(unique)
    _check_timestamp(timestamp)
    if msg_format == 'l1s' and timestamp is not None:
        raise AzarashiUnsupportedFormatError(
            'Message Format l1s gives the time of every message; do not give a timestamp')
    chosen = select_messages(messages, msg_format, ignore_dcr, ignore_dcx, stacklevel=3)  # the caller of the decorated function
    callback_args = tuple(callback_args)  # an iterator would be empty at the second message
    if callback_kwargs is None:
        callback_kwargs = {}
    history = _History(stream, UNIQUE_PERIOD if unique is True else unique) if unique else None
    keys: list[_ReportKey] = []
    if 'EWSS' in chosen:
        if 'EWSS' not in carried_messages(msg_format):
            raise AzarashiUnsupportedFormatError(f'Message Format {msg_format} carries no EWSS message')
        if msg_format != 'hex':
            extractor = partial(extractor, ewss=True)

    lock = stream_lock(stream)
    reading_lock = _reader_lock(reader)
    while True:
        with lock:  # the state of a stream belongs to one thread at a time, message by message
            with reading_lock:  # shared buffers must yield one complete frame at a time
                msg = extractor(reader, reader_args=reader_args)
            report = _decode(msg, msg_format, timestamp or data_clocks.get(reader).now())

            if report.message_type not in chosen:
                continue

            received = report.timestamp  # the callback may change that of the report
            if history is not None:
                keys = history.begin(report)
                if not keys:
                    continue

        delivered = None
        try:  # the callback runs without the lock, so it cannot block or deadlock the other readers
            if callback is not None:
                callback(report, *callback_args, **callback_kwargs)
            delivered = received
        finally:
            if history is not None:
                with lock:
                    history.end(keys, delivered)

        if callback is None:
            return report
