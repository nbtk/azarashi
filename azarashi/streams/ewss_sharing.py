"""Completes the EWSS messages of a stream with the pages that the other streams of the process have received."""
import threading
from collections import deque
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import TypeAlias

from .data_time import LONGEST_STEP, DataClock
from .ewss import PendingFrames, add_frame, has_message_code
from .state import ReaderStore
from ..decoders.galileo.inav import Part, are_in_a_row, is_e1b, last_page, page_end, page_number, part_of
from ..definitions.galileo.ewss import MESSAGE_CODE_PART, PARTS

#: seconds from the end of a page to the time that the receiver reported last when it gives the page
LONGEST_DELAY = 2
#: pages for which a stream, while its data comes, waits for one that another stream receives later
LONGEST_WAIT = 2 * PARTS
#: pages after which a message is too old to be given to a stream whose data comes again
OLDEST_MESSAGE = 300
#: seconds that a stream remembers a message that it has given, which is longer than it waits for the pages
MESSAGE_KEPT = 60
#: pages that are kept for the other streams, those received last. A satellite sends 30 a minute
PAGES_KEPT = 2048

#: the svId of the satellite, and the number of the page from the beginning of GPS time
_Place: TypeAlias = tuple[int, int]
_Page: TypeAlias = tuple[Part, bytes]  # the part of a message that a page has, and its frame
#: the svId of the satellite, and the data and the time in the word of each page
_Message: TypeAlias = tuple[int, tuple[tuple[int, int | None], ...]]


class _SharedPages:
    """The pages that the streams of the process have received."""

    def __init__(self) -> None:
        self._lock = threading.RLock()  # a signal handler can read a stream while its thread reads another
        self._pages: dict[_Place, _Page | None] = {}  # None for one that two streams received differently

    def add(self, place: _Place, page: _Page) -> None:
        with self._lock:
            known = self._pages.pop(place, page)
            is_same = known is not None and (known[0].starts, known[0].data) == (page[0].starts, page[0].data)
            self._pages[place] = known if is_same else None
            while len(self._pages) > PAGES_KEPT:
                del self._pages[next(iter(self._pages))]

    def message_around(self, place: _Place) -> tuple[int, list[_Page]] | None:
        """The pages of the message that a page belongs to, with the number of the first, or None while one is missing."""
        svid, number = place
        with self._lock:
            for first in range(number, number - PARTS, -1):
                page = self._pages.get((svid, first))
                if page is None:
                    return None
                if page[0].starts:
                    break
            else:
                return None
            pages = [page for i in range(PARTS) if (page := self._pages.get((svid, first + i))) is not None]
        if (len(pages) < PARTS or any(part.starts for part, _ in pages[1:])
                or not has_message_code(pages[MESSAGE_CODE_PART][0])):
            return None
        return first, pages


class _NumberedPages:
    """Numbers the pages of a stream, and hands them out once the numbers are certain.

    A number comes from the word of the page and the time that the receiver reported last. A word with a time has to show
    that this time is right, as the others have the same place again after half a minute. The next time has to follow on
    the last, as pages that come after a gap were numbered by a time long past.
    """

    def __init__(self) -> None:
        self._times_set = self._times_behind = 0
        self._is_time_right = False
        self._pages: deque[tuple[_Place, _Page]] = deque(maxlen=PAGES_KEPT)

    def add(self, now: datetime, svid: int, page: _Page) -> None:
        part, _ = page
        number = page_number(part, now - timedelta(seconds=LONGEST_DELAY + 1), now + timedelta(seconds=LONGEST_STEP))
        if part.page_of_week is not None:
            self._is_time_right = number is not None
            if number is None:
                self._pages.clear()
        if number is not None and part.is_long:
            self._pages.append(((svid, number), page))

    def take_certain(self, clock: DataClock) -> Iterator[tuple[_Place, _Page]]:
        """Hand out the pages whose numbers are certain, now that the receiver has reported the next time."""
        is_set, is_behind = clock.times_set != self._times_set, clock.times_behind != self._times_behind
        if is_set or is_behind and not self._is_time_right:
            self._pages.clear()
        if is_set or is_behind:  # a word has to show anew that the time is right, for the pages kept as well
            self._times_set, self._times_behind = clock.times_set, clock.times_behind
            self._is_time_right = False
        while self._is_time_right and self._pages:
            yield self._pages.popleft()


class Gatherer:
    """Gathers the messages of one stream. It gives every message of which the stream has received a page, once it is whole."""

    def __init__(self) -> None:
        #: the joined frames of the messages not handed out yet, and when one was sent that others have completed
        self.messages: deque[tuple[bytes, datetime | None]] = deque()
        self._pending: PendingFrames = {}
        self._numbered = _NumberedPages()
        self._time: datetime | None = None
        self._waiting: set[_Place] = set()  # the pages received that can belong to a message not given yet
        self._given: dict[_Message, datetime] = {}  # the messages given lately, and when

    def add(self, clock: DataClock, frame: bytes) -> None:
        """Take a frame of any kind, and put the messages that are whole by then in messages."""
        now = clock.utc
        if now is not None and now != self._time:
            self._go_on_to(now, clock)
        if not is_e1b(frame):
            return
        svid, part = frame[7], part_of(frame)
        if part is not None and now is not None:
            self._numbered.add(now, svid, (part, frame))
        frames = add_frame(self._pending, now, frame, part)
        if frames is not None and now is not None:
            self._give(svid, frames, now, None)

    def _go_on_to(self, now: datetime, clock: DataClock) -> None:
        """Share the pages received since the last time, and give the messages whose last page had been sent by then."""
        last, self._time = self._time, now
        for place, page in self._numbered.take_certain(clock):
            shared.add(place, page)
            self._waiting.add(place)
        if last is not None:
            self._give_completed(last_page(last), now)
            if (last - now).total_seconds() > LONGEST_STEP:  # a file is read again, or the time was wrong
                self._waiting.clear()
                self._given.clear()
            self._given = {message: given for message, given in self._given.items()
                           if abs((last - given).total_seconds()) <= MESSAGE_KEPT}

    def _give_completed(self, latest: int, now: datetime) -> None:
        for svid, number in sorted(self._waiting):
            if (svid, number) not in self._waiting or (found := shared.message_around((svid, number))) is None:
                continue
            first, pages = found
            age = latest - (first + PARTS - 1)
            if age >= 0:
                self._waiting.difference_update((svid, first + i) for i in range(PARTS))
            if 0 <= age <= OLDEST_MESSAGE:
                self._give(svid, [frame for _, frame in pages], now, page_end(first + PARTS - 1, now))
        self._waiting = {place for place in self._waiting if abs(latest - place[1]) <= LONGEST_WAIT}

    def _give(self, svid: int, frames: list[bytes], now: datetime, sent: datetime | None) -> None:
        parts = [part for frame in frames if (part := part_of(frame)) is not None]
        message = svid, tuple((part.data, part.page_of_week) for part in parts)
        if message not in self._given:
            self.messages.append((b''.join(frames), sent))
        # not one that the decoder refuses, nor one that is the same when it is sent again
        if are_in_a_row(parts) and any(part.page_of_week is not None for part in parts):
            self._given[message] = now


shared = _SharedPages()
gatherers: ReaderStore[Gatherer] = ReaderStore(Gatherer)
