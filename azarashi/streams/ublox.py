from collections.abc import Callable
from typing import Any

from .state import ReaderStore
from .state import pop_bytes
from .data_time import DataClock
from .data_time import data_clocks
from .ewss import add_frame
from .ewss import pending_frames
from ..exceptions import AzarashiReopenStream
from ..exceptions import AzarashiStopReading
from ..exceptions import AzarashiTimeoutError
from ..definitions.qzss.l1s import message_types
from ..definitions.qzss.ubx import GNSS_ID
from ..definitions.qzss.ubx import L1S_SIGNAL_ID
from ..definitions.ubx import DATA_AT, ENVELOPE, FIXED_PART, GNSS_ID_AT, SIG_ID_AT
from ..definitions.ubx import RXM_SFRBX_HEADER
from ..definitions.ubx import is_checksum_valid

buffers: ReaderStore[bytearray] = ReaderStore(bytearray)  # the bytes not read yet
#: a read that did not deliver: what was read is kept, so a later call resumes from it. When the stream
#: failed it is not, because it is half of a frame whose rest can never arrive.
INCOMPLETE = (AzarashiTimeoutError, AzarashiStopReading)
#: the failure of a stream that has whole frames left in its buffer. It is raised after them, and the stream is not
#: read again: a connection that was reset says so only once, and then looks like one that ended
failures: ReaderStore[list[AzarashiReopenStream]] = ReaderStore(list)


def _pop(size: int, buf: bytearray, reader: Callable[..., bytes | None], reader_args: tuple[Any, ...]) -> bytes:
    failure = failures.get(reader)
    if failure and size > len(buf):
        raise failure[0]
    return pop_bytes(size, buf, reader, reader_args, 'ublox')


def _is_sfrbx_payload_length(length: int) -> bool:
    return FIXED_PART <= length <= FIXED_PART + 4 * 255 and length % 4 == 0  # numWords is a U1


def _find_header(buf: bytearray, reader: Callable[..., bytes | None], reader_args: tuple[Any, ...],
                 clock: DataClock) -> None:
    """Read up to the end of the next header of an SFRBX frame, and pass what comes before it over to the clock."""
    header = RXM_SFRBX_HEADER
    matched = 0
    while matched < len(header):
        try:
            byte = _pop(1, buf, reader, reader_args)[0]
        except AzarashiReopenStream:
            raise
        except BaseException:  # also of the program, such as Ctrl-C while the stream is read
            buf[:0] = header[:matched]  # a later call resumes from the partial header
            raise
        if byte == header[matched]:
            matched += 1
            continue
        clock.pass_over(header[:matched])
        if byte == header[0]:  # the mismatched byte may start a new header
            matched = 1
        else:
            matched = 0
            clock.pass_over(bytes((byte,)))


def _read_frame(buf: bytearray, reader: Callable[..., bytes | None], reader_args: tuple[Any, ...]) -> bytes | None:
    """The frame that goes on after its header, or None after a false header: the bytes after it are then left in buf."""
    length = b''
    try:
        length = _pop(2, buf, reader, reader_args)
        payload_length = int.from_bytes(length, 'little')
        if not _is_sfrbx_payload_length(payload_length):
            buf[:0] = length
            return None
        payload = _pop(payload_length + 2, buf, reader, reader_args)  # with CK_A and CK_B
    except (*INCOMPLETE, AzarashiReopenStream) as e:
        if RXM_SFRBX_HEADER in buf:  # another header follows: this one was a false header
            buf[:0] = length
            if isinstance(e, AzarashiReopenStream):
                failures.get(reader)[:] = [e]
            return None
        buf[:0] = RXM_SFRBX_HEADER + length  # a later call resumes this frame
        raise
    except BaseException:
        buf[:0] = RXM_SFRBX_HEADER + length
        raise
    return RXM_SFRBX_HEADER + length + payload


def ublox_message_extractor(reader: Callable[..., bytes | None],
                                     reader_args: tuple[Any, ...] = (),
                                     ewss: bool = False) -> bytes:
    """The next frame that carries a DCR or DCX message, or with ewss the frames of a Galileo EWSS message, joined."""
    clock = data_clocks.get(reader)
    buf = buffers.get(reader)
    while True:
        try:
            _find_header(buf, reader, reader_args, clock)
            frame = _read_frame(buf, reader, reader_args)
        except AzarashiReopenStream:
            buf.clear()
            failures.discard(reader)
            pending_frames.discard(reader)  # pages are missed until the stream is open again
            raise
        if frame is None:
            clock.pass_over(RXM_SFRBX_HEADER)
            continue

        clock.read_passed_over()
        intact = is_checksum_valid(frame)
        if not intact:
            # the length itself may be corrupted: rescan these bytes rather than dropping what follows.
            # a frame that still looks like one of a DCR message is returned so that the decoder reports it.
            buf[:0] = frame[len(RXM_SFRBX_HEADER):]

        if len(frame) == ENVELOPE + FIXED_PART:  # no data word
            continue
        if frame[GNSS_ID_AT] == GNSS_ID:
            # the message type is in the second byte of the first data word, which is little-endian
            if frame[SIG_ID_AT] == L1S_SIGNAL_ID and frame[DATA_AT + 2] >> 2 in message_types:
                return frame
        # clock.utc and not clock.now(), which goes on while the program is busy with something else
        elif ewss and intact and (frames := add_frame(pending_frames.get(reader), clock.utc, frame)) is not None:
            return frames
