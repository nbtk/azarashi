"""The SAR/EWSS field of a Galileo E1-B I/NAV page, as u-blox receivers report the page.

A UBX-RXM-SFRBX frame holds the two parts of a page, each of 120 bits in four words. The even part
is 114 bits and the tail. The odd part has the field at bit 58 and the CRC at bit 82, which is
taken over the 114 bits and the first 82 of the odd part (OS SIS ICD 4.3.2.3 and 5.1.9.4).
"""
from dataclasses import dataclass

from ...definitions.galileo.ubx import E1B_SIGNAL_ID, GNSS_ID

PAGE_WORDS = 8
_DATA_OFFSET = 14  # header, length, and the fixed part of the payload


@dataclass(frozen=True)
class Part:
    """The 22 bits of a SAR/EWSS field: one part of a message, or a spare part."""

    starts: bool  # the start bit; a spare part has it too
    is_long: bool  # one of eight parts, as every EWSS message has, rather than of four
    data: int  # 20 bits


def is_e1b(frame: bytes) -> bool:
    """Whether a UBX-RXM-SFRBX frame holds a page of the Galileo E1-B signal."""
    return (len(frame) >= _DATA_OFFSET + PAGE_WORDS * 4 + 2
            and frame[6] == GNSS_ID and frame[8] == E1B_SIGNAL_ID and frame[10] >= PAGE_WORDS)


def _crc24q(bits: int, size: int) -> int:
    crc = 0
    for i in range(size - 1, -1, -1):
        crc ^= (bits >> i & 1) << 23
        crc = crc << 1 ^ 0x1864cfb if crc & 0x800000 else crc << 1
    return crc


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
    return Part(starts=bool(field >> 21), is_long=bool(field >> 20 & 1), data=field & 0xfffff)
