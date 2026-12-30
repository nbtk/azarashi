"""Gathers the eight pages of a Galileo EWSS message from the frames of a receiver."""
import time
from collections.abc import Callable, Generator
from contextlib import contextmanager
from typing import Any

from .state import ReaderStore, read_stream
from ..decoders.galileo.inav import is_e1b, part_of
from ..definitions.galileo.ewss import MESSAGE_CODE, MESSAGE_CODE_PART, PART_BITS, PARTS
from ..exceptions import AzarashiReopenStream

#: seconds to wait for the next page of a message. It is sent 2 s after the last, but a damaged frame before it can
#: hold it back for some seconds more. The shortest loss that the decoder cannot see makes the wait 32 s, or 18 s
#: from a satellite that sends no synchronisation pattern
LONGEST_WAIT = 16
#: seconds that a single read takes only when it waits for data. One that finds some takes far less on any computer
SHORTEST_READ = 0.05


class Pending:
    """The messages of a stream that are not yet complete, and what tells that the next page of one is late.

    A page that comes while nobody reads, as while a callback runs, waits in a buffer. So the time it is read
    does not tell that it was late. The time spent reading since the page before does, and so does a read
    since then that had to wait or found nothing: whatever is read after it had not come yet.
    """

    def __init__(self) -> None:
        #: by the svId of the satellite: when the last page was read, by the clock and by the time spent reading, and the frames
        self._messages: dict[int, tuple[float, float, list[bytes]]] = {}
        self._away = 0.0  # seconds in which nobody read
        self._left: float | None = None

    @contextmanager
    def reading(self) -> Generator[None, None, None]:
        # not time.monotonic(), which stands still while the computer sleeps
        if self._left is not None:
            self._away += time.time() - self._left
        try:
            yield
        except AzarashiReopenStream:
            self._messages.clear()  # what comes until the stream is opened again waits in no buffer
            raise
        finally:
            self._left = time.time()

    def read(self, reader: Callable[..., bytes | None], reader_args: tuple[Any, ...]) -> bytes | None:
        """Read from the stream once, and drop the messages whose next page is late if nothing was waiting there."""
        began, data = time.time(), None
        try:
            data = read_stream(reader, reader_args)
            return data
        finally:
            now = time.time()
            if not data or now - began > SHORTEST_READ:
                self._messages = {svid: message for svid, message in self._messages.items()
                                  if now - message[0] <= LONGEST_WAIT}

    def take(self, svid: int) -> list[bytes]:
        """The frames of the satellite so far; none when the page just read is too late to be the next one."""
        _, spent, frames = self._messages.pop(svid, (0.0, 0.0, []))
        return frames if time.time() - self._away - spent <= LONGEST_WAIT else []

    def keep(self, svid: int, frames: list[bytes]) -> None:
        now = time.time()
        self._messages[svid] = now, now - self._away, frames


pending_frames: ReaderStore[Pending] = ReaderStore(Pending)


def add_frame(pending: Pending, frame: bytes) -> bytes | None:
    """Keep an E1-B frame, and return the frames of its message joined once there are eight.

    A part has no number: only the first has the start bit, and the rest follow it page by page from
    the same satellite. A page that is missed leaves too few parts before the next start bit, and
    the message is dropped. Satellites repeat a warning, so another copy follows. When the start of
    the next message is missed too, the eight frames are not one message; the decoder refuses them,
    because their pages are not in a row.

    The decoder cannot see a loss of just 15 pages, or a multiple of it, that falls where no word
    gives the time. So a message is dropped here when a page comes too late to be the next one. The
    clock shows that on a receiver, but not in a recording, which is read faster than it was made.

    A SAR message of eight parts has another message code and is dropped here.
    """
    if not is_e1b(frame):
        return None
    svid = frame[7]
    part = part_of(frame)
    frames = pending.take(svid)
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
        pending.keep(svid, frames)
        return None
    return b''.join(frames)
