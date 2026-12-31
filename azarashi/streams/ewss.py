"""Gathers the eight pages of a Galileo EWSS message from the frames of a receiver."""
import threading
from collections import deque
from datetime import datetime, timedelta
from typing import TypeAlias

from .data_time import LONGEST_STEP, DataClock
from .state import ReaderStore
from ..decoders.galileo.inav import PAGES_OF_SUBFRAME, PAGES_OF_WEEK, Part, is_e1b, part_of
from ..definitions.galileo.ewss import MESSAGE_CODE, MESSAGE_CODE_PART, PART_BITS, PARTS
from ..definitions.gps import gps_seconds
from ..exceptions import AzarashiInvalidMessageError

#: seconds from the first page of a message to the last, by the time that the receiver reports. They are 14, and with a
#: loss that the decoder cannot see 28 or more. A receiver need not report the time every second, and so the limits are
#: halfway to 28 and to 0, which a clock that stands still gives
SHORTEST_MESSAGE, LONGEST_MESSAGE = 7, 21

#: seconds that the end of a page and the time that the receiver last reported can be apart. A word can have the same place
#: in the sub-frame again after 14 seconds, and so the page is known when they are nearer than half of that
LONGEST_LAG = LONGEST_STEP
#: pages that a stream waits for one that another stream receives later
LONGEST_WAIT = 2 * PARTS
#: pages that are kept for the other streams, those received last. A satellite sends 30 a minute
PAGES_KEPT = 2048

#: the svId of the satellite, and the number of the page from the beginning of GPS time
_Place: TypeAlias = tuple[int, int]

_shared_lock = threading.RLock()  # a signal handler can read a stream while its thread reads another
#: the pages that the streams of the process have received, or None for one that two of them received differently
_shared: dict[_Place, tuple[Part, bytes] | None] = {}


def _last_sent(now: datetime) -> int:
    """The number of the last page that has been sent by a time. A page ends 3 seconds after twice its number."""
    return int((gps_seconds(now) - 3) // 2)


def _number_of(part: Part, now: datetime) -> int | None:
    """The number of the page that a part came in, or None when the part and the time do not tell it."""
    last = _last_sent(now + timedelta(seconds=LONGEST_LAG))
    found = [number for number in range(last - LONGEST_LAG, last + 1)
             if (number % PAGES_OF_SUBFRAME in part.pages_of_subframe if part.page_of_week is None
                 else number % PAGES_OF_WEEK == part.page_of_week)]
    return found[0] if len(found) == 1 else None


def _has_message_code(part: Part) -> bool:
    return part.data >> (PART_BITS - 4) == MESSAGE_CODE


def _share(place: _Place, part: Part, frame: bytes) -> None:
    with _shared_lock:
        known = _shared.pop(place, (part, frame))
        _shared[place] = known if known is not None and known[0] == part else None
        while len(_shared) > PAGES_KEPT:
            del _shared[next(iter(_shared))]


def _message_around(place: _Place) -> tuple[_Place, bytes] | None:
    """The message that a page belongs to, by the place of its first page, or None while a page of it is missing."""
    svid, number = place
    with _shared_lock:
        for first in range(number, number - PARTS, -1):
            page = _shared.get((svid, first))
            if page is None:
                return None
            if page[0].starts:
                break
        else:
            return None
        pages = [_shared.get((svid, first + i)) for i in range(PARTS)]
    parts, frames = [page[0] for page in pages if page], [page[1] for page in pages if page]
    if len(parts) < PARTS or any(part.starts for part in parts[1:]) or not _has_message_code(parts[MESSAGE_CODE_PART]):
        return None
    return (svid, first), b''.join(frames)


class Gatherer:
    """Gathers the messages of one stream.

    A page that the stream has missed is taken from the other streams of the process. Every stream that
    has received a page of a message gives it once all its pages are there.
    """

    def __init__(self) -> None:
        self.messages: deque[bytes] = deque()  # the joined frames of those not handed out yet
        #: by the svId of the satellite, the time of the first page of its message and the frames so far
        self._pending: dict[int, tuple[datetime | None, list[bytes]]] = {}
        #: whether a word with a time has shown that the clock of the receiver is right since it was set. The others have the
        #: same place again after half a minute, and do not show a clock that is wrong by that
        self._is_clock_right = False
        self._times_set = 0
        self._unproven: deque[tuple[_Place, Part, bytes]] = deque(maxlen=PAGES_KEPT)  # the pages received before that
        self._latest = 0  # the number of the page received last
        self._own: set[_Place] = set()  # the pages that this stream has received lately
        self._waiting: set[_Place] = set()  # those of them whose messages it has not given
        self._given: set[_Place] = set()  # the first pages of the messages that it has given

    def add(self, clock: DataClock, frame: bytes) -> None:
        """Take a frame of any kind, and put the messages that are whole by then in messages."""
        now = clock.utc
        if clock.times_set != self._times_set:
            self._times_set = clock.times_set
            self._is_clock_right = False
            self._unproven.clear()
        if is_e1b(frame):
            part = part_of(frame)
            if part is not None and now is not None:
                self._add_to_shared(now, frame, part)
            whole = self._add_own(now, frame, part)
            if whole is not None:
                self._give(self._first_of(frame[7]), whole)
        if self._waiting and now is not None:
            self._give_completed(now)

    def _add_own(self, now: datetime | None, frame: bytes, part: Part | None) -> bytes | None:
        """The joined frames of a message that this stream has received whole.

        A part has no number: only the first has the start bit, and the rest follow it page by page from
        the same satellite. A page that is missed leaves too few parts before the next start bit, and
        the message is dropped. When the start of the next message is missed too, the eight frames are
        not one message; the decoder refuses them, because their pages are not in a row.

        The decoder cannot see a loss of just 15 pages, or a multiple of it, that falls where no word
        gives the time. The time that the receiver reports shows it, so there has to be one.
        """
        svid = frame[7]
        began, frames = self._pending.pop(svid, (None, []))
        if part is None or not part.is_long:
            return None
        if part.starts:
            began, frames = now, []  # a spare part looks like a start too, until the next part starts again
        elif not frames:
            return None
        frames.append(frame)
        if len(frames) == MESSAGE_CODE_PART + 1 and not _has_message_code(part):
            return None
        if len(frames) < PARTS:
            self._pending[svid] = began, frames
            return None
        if began is None and now is not None:
            return None  # the message began before the first time came, as where a stream begins
        took = 0.0 if began is None or now is None else abs((now - began).total_seconds())
        if took < SHORTEST_MESSAGE:
            raise AzarashiInvalidMessageError('No Time from the Receiver: EWSS needs the NMEA sentence RMC or UBX-NAV-PVT')
        return b''.join(frames) if took <= LONGEST_MESSAGE else None

    def _add_to_shared(self, now: datetime, frame: bytes, part: Part) -> None:
        """Give a page to the other streams, when its number is known."""
        number = _number_of(part, now)
        if part.page_of_week is not None:
            self._is_clock_right = number is not None
        if number is None:
            return
        self._unproven.append(((frame[7], number), part, frame))
        while self._is_clock_right and self._unproven:
            place, part, frame = self._unproven.popleft()
            if place[1] < self._latest - 1:  # the stream has gone back, as a file that is read again
                for places in (self._own, self._waiting, self._given):
                    places.clear()
            self._latest = place[1]
            if part.is_long:
                _share(place, part, frame)
                self._own.add(place)
                self._waiting.add(place)

    def _first_of(self, svid: int) -> _Place | None:
        """The first page of the message that has just come whole, or None when its eight pages are not in a row."""
        first = self._latest - PARTS + 1
        return (svid, first) if self._own.issuperset((svid, first + i) for i in range(PARTS)) else None

    def _give_completed(self, now: datetime) -> None:
        """Give the messages that this stream has a page of, once their last page has been sent."""
        latest = max(self._latest, _last_sent(now))
        for places in (self._own, self._waiting, self._given):
            places.difference_update([place for place in places if abs(latest - place[1]) > LONGEST_WAIT])
        for place in sorted(self._waiting):
            if place in self._waiting and (message := _message_around(place)) is not None:
                first, frames = message
                if first[1] + PARTS - 1 <= latest:
                    self._give(first, frames)

    def _give(self, first: _Place | None, frames: bytes) -> None:
        if first is not None:
            self._waiting.difference_update((first[0], first[1] + i) for i in range(PARTS))
            if first in self._given:  # a page of a message that has been given can come late
                return
            self._given.add(first)
        self.messages.append(frames)


gatherers: ReaderStore[Gatherer] = ReaderStore(Gatherer)
