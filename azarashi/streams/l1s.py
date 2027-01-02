"""The QZSS L1S archive: a byte of PRN, then for each second four bytes of GPS time and the message.

The time is the GPS week in its upper 12 bits and the second of the week in its lower 20. The
message is the 250-bit L1S message in 32 bytes. Records whose message is not a DCR or DCX message,
such as the augmentation messages, are passed over here.

A byte that is lost or added puts all records after it out of step. The reading ends there with an
error: a record has a wrong CRC, and its time does not follow that of the record before it.
"""
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .state import ReaderStore
from .state import pop_bytes
from ..decoders.crc24q import crc24q
from ..definitions.gps import SECONDS_PER_WEEK
from ..definitions.qzss.l1s import message_types
from ..exceptions import AzarashiInvalidMessageError
from ..exceptions import AzarashiNoMoreData
from ..exceptions import AzarashiReopenStream

RECORD = 4 + 32  # GPS time + message
STEP = 24 * 3600  # the longest step from a record to the next: an archive holds a day


@dataclass
class _Archive:
    prn: int | None = None  # read from the head of the archive
    time: int | None = None  # the GPS time, in seconds, of the last record
    is_out_of_step: bool = False


buffers: ReaderStore[bytearray] = ReaderStore(bytearray)  # the bytes not read yet
archives: ReaderStore[_Archive] = ReaderStore(_Archive)  # what is read of the archive so far


def _is_in_step(record: bytes, time: int, last: int | None) -> bool:
    if last is None or 0 < time - last <= STEP:
        return True
    return crc24q(int.from_bytes(record[4:], 'big') >> 6, 250) == 0  # over the message and its CRC, before 6 spare bits


def _next_record(archive: _Archive, buf: bytearray, reader: Callable[..., bytes | None],
                 reader_args: tuple[Any, ...]) -> bytes:
    """The next record with a DCR or DCX message."""
    while True:
        if archive.is_out_of_step:
            raise AzarashiNoMoreData('The rest of the archive cannot be read')
        record = pop_bytes(RECORD, buf, reader, reader_args, 'l1s')
        week, second = divmod(int.from_bytes(record[:4], 'big'), 1 << 20)
        time = week * SECONDS_PER_WEEK + second
        if not _is_in_step(record, time, archive.time):
            archive.is_out_of_step = True
            raise AzarashiInvalidMessageError('Record Out of Step: the rest of the archive cannot be read')
        archive.time = time
        if record[5] >> 2 in message_types:  # the message type, after the 8-bit preamble
            return record


def l1s_message_extractor(reader: Callable[..., bytes | None],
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
