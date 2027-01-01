"""Gathers the eight pages of a Galileo EWSS message from the frames of a receiver."""
from datetime import datetime
from typing import TypeAlias

from .state import ReaderStore
from ..decoders.galileo.inav import is_e1b, part_of
from ..definitions.galileo.ewss import MESSAGE_CODE, MESSAGE_CODE_PART, PART_BITS, PARTS
from ..definitions.ubx import DATA_AT, SV_ID_AT
from ..exceptions import AzarashiInvalidMessageError

#: seconds from the first page of a message to the last, by the time that the receiver reports. They are 14, and with a
#: loss that the decoder cannot see (add_frame) 28 or more. A receiver need not report the time every second, and so the
#: limits are halfway to 28 and to 0, which a clock that stands still gives
SHORTEST_MESSAGE, LONGEST_MESSAGE = 7, 21
_NO_TIME = 'No Time from the Receiver: EWSS needs the NMEA sentence RMC or UBX-NAV-PVT'

#: by the svId of the satellite, the time of the first page of its message and the frames so far
Pending: TypeAlias = dict[int, tuple[datetime | None, list[bytes]]]
pending_frames: ReaderStore[Pending] = ReaderStore(dict)


def add_frame(pending: Pending, now: datetime | None, frame: bytes) -> bytes | None:
    """Keep an E1-B frame, and return the frames of its message joined once there are eight.

    A part has no number: only the first has the start bit, and the rest follow it page by page from
    the same satellite. A page that is missed leaves too few parts before the next start bit, and
    the message is dropped. Satellites repeat a warning, so another copy follows. When the start of
    the next message is missed too, the eight frames are not one message; the decoder refuses them,
    because their pages are not in a row.

    The decoder cannot see a loss of just 15 pages, or a multiple of it, that falls where no word
    gives the time. Nor can it see one of 7 pages after a page with word 16 and no synchronisation
    pattern, as that word is sent in two pages of a sub-frame, 7 apart. The time that the receiver
    reports shows both, so there has to be one.

    A SAR message of eight parts has another message code and is dropped here.
    """
    if not is_e1b(frame):
        return None
    part = part_of(frame)
    if part is None:  # no more than a page that was missed: a sound copy of it can follow
        return None
    svid = frame[SV_ID_AT]
    began, frames = pending.pop(svid, (None, []))
    # the same page again, as when two receivers are read as one. A first page begins the message anew all the same: it can
    # be that of a later copy, after a loss
    if frames and not part.starts and frame[DATA_AT:-2] == frames[-1][DATA_AT:-2]:
        pending[svid] = began, frames
        return None
    if not part.is_long:
        return None
    if part.starts:
        began, frames = now, []  # a spare part can look like a start too; the start of the next message throws it away
    elif not frames:
        return None
    frames.append(frame)
    if len(frames) == MESSAGE_CODE_PART + 1 and part.data >> (PART_BITS - 4) != MESSAGE_CODE:
        return None
    if len(frames) < PARTS:
        pending[svid] = began, frames
        return None
    if now is None:
        raise AzarashiInvalidMessageError(_NO_TIME)
    if began is None:
        return None  # the message began before the first time came, as where a stream begins
    took = abs((now - began).total_seconds())
    if took < SHORTEST_MESSAGE:
        raise AzarashiInvalidMessageError(_NO_TIME)
    return b''.join(frames) if took <= LONGEST_MESSAGE else None
