"""Gathers the eight pages of a Galileo EWSS message from the frames of a receiver."""
from .state import ReaderStore
from ..decoders.galileo.inav import is_e1b, part_of
from ..definitions.galileo.ewss import MESSAGE_CODE, MESSAGE_CODE_PART, PART_BITS, PARTS

Pending = dict[int, list[bytes]]  # the frames of a message not yet complete, by the svId of the satellite

pending_frames: ReaderStore[Pending] = ReaderStore(dict)


def add_frame(pending: Pending, frame: bytes) -> bytes | None:
    """Keep an E1-B frame, and return the frames of its message joined once there are eight.

    A part has no number: only the first has the start bit, and the rest follow it page by page from
    the same satellite. A page that is missed leaves too few parts before the next start bit, and
    the message is dropped. Satellites repeat a warning, so another copy follows. When the start of
    the next message is missed too, the eight frames are not one message; the decoder refuses them,
    because their pages are not in a row. It cannot see a loss of just 15 pages, or a multiple of it,
    that falls where no word gives the time.

    A SAR message of eight parts has another message code and is dropped here.
    """
    if not is_e1b(frame):
        return None
    svid = frame[7]
    part = part_of(frame)
    frames = pending.pop(svid, [])
    if part is None or not part.is_long:
        return None
    if part.starts:
        frames = []  # a spare part looks like a start too, until the next part starts again
    elif not frames:
        return None
    frames.append(frame)
    if len(frames) == MESSAGE_CODE_PART + 1 and part.data >> (PART_BITS - 4) != MESSAGE_CODE:
        return None
    if len(frames) < PARTS:
        pending[svid] = frames
        return None
    return b''.join(frames)
