"""Gathers the eight pages of a Galileo EWSS message from the frames of a receiver."""
import threading
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TypeAlias

from .data_time import LONGEST_STEP, DataClock
from .state import ReaderStore
from ..decoders.galileo.inav import PAGES_OF_SUBFRAME, PAGES_OF_WEEK, Part, are_in_a_row, is_e1b, part_of
from ..definitions.galileo.ewss import MESSAGE_CODE, MESSAGE_CODE_PART, PART_BITS, PARTS
from ..definitions.gps import gps_seconds
from ..exceptions import AzarashiInvalidMessageError

#: seconds from the first page of a message to the last, by the time that the receiver reports. They are 14, and with a
#: loss that the decoder cannot see 28 or more. A receiver need not report the time every second, and so the limits are
#: halfway to 28 and to 0, which a clock that stands still gives
SHORTEST_MESSAGE, LONGEST_MESSAGE = 7, 21

#: seconds from the end of a page to the time that the receiver reported last when it gives the page
LONGEST_DELAY = 2
#: pages that a stream waits for one that another stream receives later
LONGEST_WAIT = 2 * PARTS
#: pages that are kept for the other streams, those received last. A satellite sends 30 a minute
PAGES_KEPT = 2048

#: the svId of the satellite, and the number of the page from the beginning of GPS time
_Place: TypeAlias = tuple[int, int]


@dataclass(eq=False)
class _Page:
    """A page that a stream has received with a part of a message."""

    frame: bytes
    part: Part
    is_given: bool = False  # whether the stream has given the message


_shared_lock = threading.RLock()  # a signal handler can read a stream while its thread reads another
#: the pages that the streams of the process have received, or None for one that two of them received differently
_shared: dict[_Place, _Page | None] = {}


def _last_sent(now: datetime) -> int:
    """The number of the last page that has been sent by a time. A page ends 3 seconds after twice its number."""
    return int((gps_seconds(now) - 3) // 2)


def _number_of(part: Part, now: datetime) -> int | None:
    """The number of the page that a part came in, or None when the part and the time do not tell it.

    The time is the one reported last, and the page is looked for near it: its word can have the same place in the
    sub-frame again after 14 seconds.
    """
    if len(part.pages_of_subframe) > 2:  # only the pattern tells them, and the same one comes again after 6 seconds
        return None
    before = _last_sent(now - timedelta(seconds=LONGEST_DELAY + 1))
    last = _last_sent(now + timedelta(seconds=LONGEST_STEP))
    found = [number for number in range(before + 1, last + 1)
             if (number % PAGES_OF_SUBFRAME in part.pages_of_subframe if part.page_of_week is None
                 else number % PAGES_OF_WEEK == part.page_of_week)]
    return found[0] if len(found) == 1 else None


def _has_message_code(part: Part) -> bool:
    return part.data >> (PART_BITS - 4) == MESSAGE_CODE


def _share(place: _Place, page: _Page) -> None:
    with _shared_lock:
        known = _shared.pop(place, page)
        is_same = known is not None and (known.part.starts, known.part.data) == (page.part.starts, page.part.data)
        _shared[place] = known if is_same else None
        while len(_shared) > PAGES_KEPT:
            del _shared[next(iter(_shared))]


def _message_around(place: _Place) -> tuple[int, bytes] | None:
    """The message that a page belongs to, with the number of its first page, or None while a page of it is missing."""
    svid, number = place
    with _shared_lock:
        for first in range(number, number - PARTS, -1):
            page = _shared.get((svid, first))
            if page is None:
                return None
            if page.part.starts:
                break
        else:
            return None
        pages = [page for i in range(PARTS) if (page := _shared.get((svid, first + i))) is not None]
    if (len(pages) < PARTS or any(page.part.starts for page in pages[1:])
            or not _has_message_code(pages[MESSAGE_CODE_PART].part)):
        return None
    return first, b''.join(page.frame for page in pages)


class Gatherer:
    """Gathers the messages of one stream.

    A page that the stream has missed is taken from the other streams of the process. Every stream that
    has received a page of a message gives it once all its pages are there.
    """

    def __init__(self) -> None:
        self.messages: deque[bytes] = deque()  # the joined frames of those not handed out yet
        #: by the svId of the satellite, the time of the first page of its message and the pages so far
        self._pending: dict[int, tuple[datetime | None, list[_Page]]] = {}
        self._time: datetime | None = None
        self._times_set = 0
        #: whether a word with a time has shown that the clock of the receiver is right since it was set. The others have the
        #: same place again after half a minute, and do not show a clock that is wrong by that
        self._is_time_right = False
        #: the pages received since the last time, or since the clock was set when no word has shown yet that it is right. Their
        #: numbers are right only if the next time follows on the last: after a gap they were numbered by a time long past
        self._unproven: deque[tuple[_Place, _Page]] = deque(maxlen=PAGES_KEPT)
        self._waiting: dict[_Place, _Page] = {}  # the pages whose messages the stream has not given
        self._given: set[_Place] = set()  # the pages whose messages it has given

    def add(self, clock: DataClock, frame: bytes) -> None:
        """Take a frame of any kind, and put the messages that are whole by then in messages."""
        now = clock.utc
        if now is not None and now != self._time:
            self._go_on_to(now, clock.times_set)
        if not is_e1b(frame):
            return
        svid, part = frame[7], part_of(frame)
        if part is None:
            self._pending.pop(svid, None)
            return
        page = _Page(frame, part)
        if now is not None:
            self._number(svid, page, now)
        self._add_own(svid, page, now)

    def _add_own(self, svid: int, page: _Page, now: datetime | None) -> None:
        """Give a message when this stream has received it whole.

        A part has no number: only the first has the start bit, and the rest follow it page by page from
        the same satellite. A page that is missed leaves too few parts before the next start bit, and
        the message is dropped. When the start of the next message is missed too, the eight frames are
        not one message; the decoder refuses them, because their pages are not in a row.

        The decoder cannot see a loss of just 15 pages, or a multiple of it, that falls where no word
        gives the time. The time that the receiver reports shows it, so there has to be one.
        """
        began, pages = self._pending.pop(svid, (None, []))
        if not page.part.is_long:
            return
        if page.part.starts:
            began, pages = now, []  # a spare part looks like a start too, until the next part starts again
        elif not pages:
            return
        pages.append(page)
        if len(pages) == MESSAGE_CODE_PART + 1 and not _has_message_code(page.part):
            return
        if len(pages) < PARTS:
            self._pending[svid] = began, pages
            return
        if began is None and now is not None:
            return  # the message began before the first time came, as where a stream begins
        took = 0.0 if began is None or now is None else abs((now - began).total_seconds())
        if took < SHORTEST_MESSAGE:
            raise AzarashiInvalidMessageError('No Time from the Receiver: EWSS needs the NMEA sentence RMC or UBX-NAV-PVT')
        if took > LONGEST_MESSAGE:
            return
        if not any(page.is_given for page in pages):
            self.messages.append(b''.join(page.frame for page in pages))
        if are_in_a_row([page.part for page in pages]):  # or else the others can still complete the message of each
            for page in pages:
                page.is_given = True

    def _number(self, svid: int, page: _Page, now: datetime) -> None:
        number = _number_of(page.part, now)
        if page.part.page_of_week is not None:
            self._is_time_right = number is not None
            if number is None:
                self._unproven.clear()
        if number is not None and page.part.is_long:
            self._unproven.append(((svid, number), page))

    def _go_on_to(self, now: datetime, times_set: int) -> None:
        """Share the pages received since the last time, and give the messages whose last page had been sent by then."""
        last, self._time = self._time, now
        if times_set != self._times_set:
            self._times_set = times_set
            self._is_time_right = False
            self._unproven.clear()
        if last is not None and (last - now).total_seconds() > LONGEST_STEP:  # a file that is read again
            self._given.clear()
        if self._is_time_right:
            for place, page in self._unproven:
                _share(place, page)
                page.is_given |= place in self._given
                if page.is_given:
                    self._given.add(place)
                else:
                    self._waiting[place] = page
            self._unproven.clear()
        if last is not None:
            self._give_completed(_last_sent(last))

    def _give_completed(self, latest: int) -> None:
        self._given = {place for place in self._given if abs(latest - place[1]) <= LONGEST_WAIT}
        self._waiting = {place: page for place, page in self._waiting.items()
                         if not page.is_given and abs(latest - place[1]) <= LONGEST_WAIT}
        for place, page in sorted(self._waiting.items(), key=lambda item: item[0]):
            if page.is_given or (message := _message_around(place)) is None:
                continue
            first, frames = message
            if first + PARTS - 1 <= latest:
                self.messages.append(frames)
                places = {(place[0], first + i) for i in range(PARTS)}
                self._given |= places
                for given in places & self._waiting.keys():
                    self._waiting[given].is_given = True


gatherers: ReaderStore[Gatherer] = ReaderStore(Gatherer)
