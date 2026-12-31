import struct
from collections.abc import Callable
from typing import Any

from .state import ReaderStore
from .state import never
from .state import pop_bytes
from .data_time import data_clocks
from .ewss import gatherers
from ..exceptions import AzarashiStopReading
from ..exceptions import AzarashiTimeoutError
from ..definitions.qzss.l1s import message_types
from ..definitions.qzss.ubx import GNSS_ID
from ..definitions.qzss.ubx import L1S_SIGNAL_ID
from ..definitions.ubx import RXM_SFRBX_HEADER
from ..definitions.ubx import is_checksum_valid

buffers: ReaderStore[bytearray] = ReaderStore(bytearray)  # unread bytes per reader; retention follows ReaderStore
#: a read that did not deliver: what was read is kept, so a later call resumes from it. A stream
#: that failed is not here, because the bytes it gave are half of a frame that can never arrive.
INCOMPLETE = (AzarashiTimeoutError, AzarashiStopReading)
#: bytes between two frames that are kept to look for the time in them
LONGEST_PASSED_OVER = 65536



def _is_sfrbx_payload_length(length: int) -> bool:
    return 8 <= length <= 8 + 4 * 255 and length % 4 == 0  # fixed part + numWords (U1) data words


def ublox_qzss_dcr_message_extractor(reader: Callable[..., bytes | None],
                                     reader_args: tuple[Any, ...] | None = None,
                                     ewss: bool = False,
                                     is_due: Callable[[], bool] = never) -> bytes | None:
    """The next frame that carries a DCR or DCX message, or with ewss the frames of a Galileo EWSS message, joined.

    It is None when is_due is true after another frame.
    """
    reader_args = reader_args or ()
    gatherer = gatherers.get(reader) if ewss else None
    if gatherer is None:
        gatherers.discard(reader)  # what an earlier call left would be out of date when EWSS is asked for again
    elif gatherer.messages:
        return gatherer.messages.popleft()
    clock = data_clocks.get(reader)
    passed_over = clock.passed_over
    header = RXM_SFRBX_HEADER
    buf = buffers.get(reader)
    match_count = 0
    while True:
        try:
            byte = pop_bytes(1, buf, reader, reader_args, 'ublox')[0]
        except INCOMPLETE:
            buf[:0] = header[:match_count]  # a later call resumes from the partial header
            raise
        passed_over.append(byte)
        if len(passed_over) == LONGEST_PASSED_OVER:
            clock.read(passed_over)
            passed_over.clear()
        if header[match_count] == byte:
            match_count += 1
        elif header[0] == byte:  # the mismatched byte may start a new header
            match_count = 1
        else:
            match_count = 0

        if match_count == len(header):
            match_count = 0
            try:
                message_length_bytes = pop_bytes(2, buf, reader, reader_args, 'ublox')
            except INCOMPLETE:
                buf[:0] = header
                raise
            message_length = struct.unpack('<H', message_length_bytes)[0]
            if not _is_sfrbx_payload_length(message_length):  # a false header: rescan the bytes after it
                buf[:0] = message_length_bytes
                continue

            try:
                payload = pop_bytes(message_length + 2,  # payload + CK_A + CK_B
                                    buf, reader, reader_args, 'ublox')
            except INCOMPLETE:
                if header in message_length_bytes + buf:  # another header follows: this one was a false header
                    buf[:0] = message_length_bytes
                    continue
                buf[:0] = header + message_length_bytes  # a later call resumes this message
                raise
            message = header + message_length_bytes + payload

            clock.read(passed_over)
            passed_over.clear()
            intact = is_checksum_valid(message)
            if not intact:
                # the length itself may be corrupted: rescan these bytes rather than dropping what follows.
                # a message that still looks like a DCR message is returned so that the decoder reports it.
                buf[:0] = message[len(header):]

            if message_length < 12:  # no data word
                continue

            if gatherer is not None and intact:
                gatherer.add(clock, message)

            if message[6] == GNSS_ID and message[8] == L1S_SIGNAL_ID and message[16] >> 2 in message_types.keys():
                return message

            if gatherer is not None and gatherer.messages:
                return gatherer.messages.popleft()

            if is_due():
                return None
