"""The QZSS L1S archive: a byte of PRN, then for each second four bytes of GPS time and the message.

The time is the GPS week in its upper 12 bits and the second of the week in its lower 20. The
message is the 250-bit L1S message in 32 bytes. Records whose message is not a DCR or DCX message,
such as the augmentation messages, are passed over here.

Every message has a CRC, which shows where a record is. After a record with a wrong one, the next
sound record is looked for byte by byte, as bytes can be lost or added. The CRC does not cover the
time. A record whose time does not follow that of either of the two before it is not used: its
time is wrong, or theirs are.
"""
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .state import ReaderStore
from .state import fill
from .state import pop_bytes
from ..decoders.crc24q import crc24q
from ..definitions.gps import SECONDS_PER_WEEK
from ..definitions.qzss.l1s import message_types
from ..exceptions import AzarashiInvalidMessageError
from ..exceptions import AzarashiReopenStream

RECORD = 4 + 32  # GPS time + message
STEP = 24 * 3600  # the longest step from a record to the next: an archive holds a day


@dataclass
class _Archive:
    prn: int | None = None  # read from the head of the archive
    times: deque[int] = field(default_factory=lambda: deque(maxlen=2))  # GPS times, in seconds, of the last records
    passed_over: int = 0  # the bytes since the last sound record
    is_reported: bool = False  # whether the error for this damaged part has been raised

    def is_followed_by(self, time: int | None) -> bool:
        return time is not None and any(0 < time - last <= STEP for last in self.times)


buffers: ReaderStore[bytearray] = ReaderStore(bytearray)  # the bytes not read yet
archives: ReaderStore[_Archive] = ReaderStore(_Archive)  # what is read of the archive so far


def _time_of(record: bytes) -> int | None:
    """The GPS time of a record in seconds, or None for a second past the week."""
    week, second = divmod(int.from_bytes(record[:4], 'big'), 1 << 20)
    return week * SECONDS_PER_WEEK + second if second < SECONDS_PER_WEEK else None


def _is_sound(record: bytes) -> bool:
    message = int.from_bytes(record[4:], 'big') >> 6  # with its CRC, before 6 spare bits
    return message != 0 and crc24q(message, 250) == 0  # the CRC of zeros, as a damaged file can have, is 0 too


def _out_of_step(last: int | None) -> AzarashiInvalidMessageError:
    if last is None:
        return AzarashiInvalidMessageError('Record Out of Step at the Start of the Archive')
    week, second = divmod(last, SECONDS_PER_WEEK)
    return AzarashiInvalidMessageError(f'Record Out of Step After GPS Week {week} Second {second}')


def _next_record(archive: _Archive, buf: bytearray, reader: Callable[..., bytes | None],
                 reader_args: tuple[Any, ...]) -> bytes:
    """The next record with a DCR or DCX message. One that is damaged is given too, for the decoder to report."""
    while True:
        fill(RECORD, buf, reader, reader_args, 'l1s')
        record = bytes(buf[:RECORD])
        time = _time_of(record)
        last = archive.times[-1] if archive.times else None
        is_sound = _is_sound(record)
        # a whole number of records was passed over: the next begins here, unless bytes were lost or added
        is_in_place = archive.passed_over % RECORD == 0
        # the first record follows none, nor does the first sound one after a damaged start
        is_first = not archive.times and (is_sound or archive.passed_over == 0)
        is_in_step = is_first or archive.is_followed_by(time)
        if is_sound:
            if not is_in_place and not archive.is_reported:  # bytes were lost or added
                archive.is_reported = True
                raise _out_of_step(last)
            del buf[:RECORD]
            archive.passed_over = 0
            if time is not None:
                archive.times.append(time)
        else:
            # no record begins within zeros, and a damaged file can have many: go to where the next is due
            step = 1 if any(record) else RECORD - archive.passed_over % RECORD
            del buf[:step]
            archive.passed_over += step
            if not is_in_place:
                continue

        if not is_in_step:
            if archive.is_reported:
                continue
            archive.is_reported = True
            raise _out_of_step(last)
        if is_sound:
            archive.is_reported = False
        if record[5] >> 2 in message_types:  # the message type, after the 8-bit preamble
            return record


def l1s_qzss_dcr_message_extractor(reader: Callable[..., bytes | None],
                                   reader_args: tuple[Any, ...] = ()) -> bytes:
    """The next record that carries a DCR or DCX message, after the archive's PRN."""
    buf = buffers.get(reader)
    archive = archives.get(reader)
    try:
        if archive.prn is None:
            archive.prn = pop_bytes(1, buf, reader, reader_args, 'l1s')[0]
        return bytes((archive.prn,)) + _next_record(archive, buf, reader, reader_args)
    except AzarashiReopenStream:
        buffers.discard(reader)  # a stream that is opened again begins with the PRN
        archives.discard(reader)
        raise
