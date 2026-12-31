"""The SAR/EWSS field of a Galileo E1-B I/NAV page, as u-blox receivers report the page.

A UBX-RXM-SFRBX frame holds the two parts of a page, each of 120 bits in four words. The even part
is 114 bits and the tail. The odd part has the field at bit 58, the CRC at bit 82, which is taken
over the 114 bits and the first 82 of the odd part, and the synchronisation pattern at bit 106.

A page takes two seconds, and a sub-frame is 15 pages, which begin at the same seconds of every half
minute. The navigation word of a page tells which of the 15 it is, by its time or by its kind.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta

from ...definitions.galileo.ubx import E1B_SIGNAL_ID, GNSS_ID, SVIDS
from ...definitions.gps import gps_seconds

PAGE_WORDS = 8
PAGES_OF_SUBFRAME = 15
PAGES_OF_WEEK = 7 * 24 * 3600 // 2
_DATA_OFFSET = 14  # header, length, and the fixed part of the payload
#: the kinds of word that give their time, and the bit its 20 bits begin at
_TIME_OF_WEEK = {0: 108, 5: 85, 6: 105}
#: the pages of a sub-frame, from 0, that a word of another kind is sent in
_PAGES_OF_WORD = {2: (0,), 4: (1,), 7: (3,), 9: (3,), 8: (4,), 10: (4,), 17: (5,), 18: (5,), 19: (6,), 20: (6,),
                  16: (7, 14), 22: (9,), 1: (10,), 3: (11,)}
#: the pages that end with SSP1, SSP2 and SSP3. Only for a word that leaves more than one page: the CRC does
#: not cover the pattern, and satellites not upgraded yet send none
_PAGES_OF_PATTERN = {0b00000100: (0, 3, 6, 9, 12), 0b00101011: (1, 4, 7, 10, 13), 0b00101111: (2, 5, 8, 11, 14)}


@dataclass(frozen=True)
class Part:
    """The 22 bits of a SAR/EWSS field: one part of a message, or a spare part."""

    starts: bool  # the start bit; a spare part has it too
    is_long: bool  # one of eight parts, as every EWSS message has, rather than of four
    data: int  # 20 bits
    page_of_week: int | None  # the page of the week it came in, from 0, when the word gives the time
    pages_of_subframe: tuple[int, ...]  # the pages of the sub-frame it can have come in; none when nothing tells


def are_in_a_row(parts: list[Part]) -> bool:
    """Whether the parts came in pages one after another, by what their words tell."""
    starts = {(part.page_of_week - i) % PAGES_OF_WEEK for i, part in enumerate(parts) if part.page_of_week is not None}
    return len(starts) <= 1 and any(
        all((first + i) % PAGES_OF_SUBFRAME in part.pages_of_subframe for i, part in enumerate(parts))
        for first in range(PAGES_OF_SUBFRAME))


def last_page(now: datetime) -> int:
    """The number, from the beginning of GPS time, of the last page that has ended by a time."""
    return int((gps_seconds(now) - 3) // 2)


def page_end(number: int, near: datetime) -> datetime:
    """The time at which a page ended, with the leap seconds of a time near it."""
    return near - timedelta(seconds=gps_seconds(near) - (number * 2 + 3))


def page_number(part: Part, since: datetime, until: datetime) -> int | None:
    """The number of the page that a part came in, or None when its word does not tell which of those between two times it is."""
    if len(part.pages_of_subframe) > 2:  # only the pattern tells them, and the same one comes again after 6 seconds
        return None
    found = [number for number in range(last_page(since) + 1, last_page(until) + 1)
             if (number % PAGES_OF_SUBFRAME in part.pages_of_subframe if part.page_of_week is None
                 else number % PAGES_OF_WEEK == part.page_of_week)]
    return found[0] if len(found) == 1 else None


def is_e1b(frame: bytes) -> bool:
    """Whether a UBX-RXM-SFRBX frame holds a page of the Galileo E1-B signal."""
    return (len(frame) >= _DATA_OFFSET + PAGE_WORDS * 4 + 2
            and frame[6] == GNSS_ID and frame[7] in SVIDS and frame[8] == E1B_SIGNAL_ID and frame[10] >= PAGE_WORDS)


def _crc24q(bits: int, size: int) -> int:
    crc = 0
    for i in range(size - 1, -1, -1):
        crc ^= (bits >> i & 1) << 23
        crc = crc << 1 ^ 0x1864cfb if crc & 0x800000 else crc << 1
    return crc


def _place(word: int, pattern: int) -> tuple[int | None, tuple[int, ...]]:
    """The page of the week and the pages of the sub-frame that a word of 128 bits tells, with the pattern's help."""
    kind = word >> 122
    if kind in _TIME_OF_WEEK and (kind != 0 or word >> 120 == 0b10):  # a spare word can come without a time
        page = (word >> 108 - _TIME_OF_WEEK[kind] & 0xfffff) // 2
        return page, (page % PAGES_OF_SUBFRAME,)
    with_pattern = _PAGES_OF_PATTERN.get(pattern, ())
    pages = _PAGES_OF_WORD.get(kind, with_pattern)
    return None, tuple(page for page in pages if page in with_pattern) or pages


def part_of(frame: bytes) -> Part | None:
    """The part an E1-B frame carries; None for an alert page, which has none, and a damaged page."""
    words = [int.from_bytes(frame[_DATA_OFFSET + i * 4:_DATA_OFFSET + i * 4 + 4], 'little') for i in range(PAGE_WORDS)]
    even = words[0] << 96 | words[1] << 64 | words[2] << 32 | words[3]
    odd = words[4] << 96 | words[5] << 64 | words[6] << 32 | words[7]
    if even >> 126 != 0b00 or odd >> 126 != 0b10:  # the even or odd bit, then the page type: 1 is an alert page
        return None
    if _crc24q(even >> 14 << 82 | odd >> 46, 114 + 82) != odd >> 22 & 0xffffff:
        return None
    field = odd >> 48 & 0x3fffff
    word = (even >> 14 & (1 << 112) - 1) << 16 | odd >> 110 & 0xffff
    page_of_week, pages_of_subframe = _place(word, odd >> 14 & 0xff)
    return Part(starts=bool(field >> 21), is_long=bool(field >> 20 & 1), data=field & 0xfffff,
                page_of_week=page_of_week, pages_of_subframe=pages_of_subframe)
