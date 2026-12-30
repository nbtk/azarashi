"""Build the UBX-RXM-SFRBX frames of a Galileo EWSS message field by field for tests.

Written from Galileo OS SIS ICD Issue 2.3 (Tables 38, 40, 46, 47, 54, 62, 66, 67, 68 and 88) and EWSS CAMF Issue 1.2,
apart from the decoder, as no message received so far has the layout of the ICD.
"""
import datetime
import functools
import operator
from collections.abc import Iterable

from qzqsm import ubx

A_SIZES = {'a1': 2, 'a2': 9, 'a3': 5, 'a4': 7, 'a5': 2, 'a6': 1, 'a7': 14, 'a8': 2, 'a9': 1, 'a10': 3, 'a11': 10,
           'a12': 16, 'a13': 17, 'a14': 5, 'a15': 5, 'a16': 6, 'a17': 2, 'a18': 15}
#: a heat wave in Italy: the fields of a test alert that Galileo broadcast on 2026-12-01, which had
#: them in another layout. It was received by GalileoSARlib (github.com/Algafix/GalileoSARlib).
ITALY = {'a1': 1, 'a2': 108, 'a3': 4, 'a4': 71, 'a5': 1, 'a6': 0, 'a7': 2101, 'a8': 2, 'a9': 0, 'a10': 0, 'a11': 140,
         'a12': 48935, 'a13': 68792, 'a14': 7, 'a15': 6, 'a16': 30, 'a17': 0, 'a18': 2432}
#: the 160 bits of that broadcast as they were sent
BROADCAST_2026_12_01 = '4d848e8835808c05bf27865c1ccf026000000000'


#: the Sunday that the seconds of the week are counted from here
WEEK_BEGAN = datetime.datetime(2026, 11, 29, tzinfo=datetime.UTC) - datetime.timedelta(seconds=18)  # leap seconds


def pvt(second: int, *, valid: int = 0b111) -> bytes:
    """A UBX-NAV-PVT frame with the date and time at a second of the week, and what tells whether they are valid."""
    utc = WEEK_BEGAN + datetime.timedelta(seconds=second)
    date = utc.year.to_bytes(2, 'little') + bytes((utc.month, utc.day, utc.hour, utc.minute, utc.second, valid))
    return ubx(b'\x01\x07', bytes(4) + date + bytes(80))


def rmc(second: int) -> bytes:
    """An NMEA sentence with the date and time at a second of the week."""
    utc = WEEK_BEGAN + datetime.timedelta(seconds=second)
    body = f'GNRMC,{utc:%H%M%S}.00,A,3539.51,N,13944.72,E,0.01,,{utc:%d%m%y},,,A'
    return f'${body}*{functools.reduce(operator.xor, body.encode()):02X}\r\n'.encode()


class Page(bytes):
    """The frame of a page, and the second of the week at which the page ends."""

    second: int


def timed(frames: Iterable[bytes]) -> bytes:
    """The frames as they come from a receiver that reports the time every second. Others than a Page come 2 s apart."""
    data, now, seen = b'', 0, set()
    for frame in frames:
        satellite = frame[6:8]
        if isinstance(frame, Page):
            now, seen = frame.second, seen if now == frame.second else set()
        elif satellite in seen:
            now, seen = now + 2, set()
        seen.add(satellite)
        data += rmc(now) + frame
    return data


def camf(**fields: int) -> str:
    assert fields.keys() <= A_SIZES.keys()
    return ''.join(f'{fields.get(name, 0):0{size}b}' for name, size in A_SIZES.items())


def message(camf_bits: str, *, code: str = '0101', lrc: str | None = None) -> str:
    """The 160 bits of a message, with the LRC of the ICD unless another is given."""
    assert len(camf_bits) == 122
    before = '0000' + camf_bits[:56] + code + camf_bits[56:112]
    after = camf_bits[112:] + '0' * 10
    columns = before + after
    if lrc is None:
        lrc = ''.join(str(columns[i::20].count('1') % 2) for i in range(20))
    return before + lrc + after


def crc24q(bits: str) -> str:
    crc = 0
    for bit in bits:
        crc ^= int(bit) << 23
        crc = (crc << 1) ^ 0x1864cfb if crc & 0x800000 else crc << 1
    return f'{crc:024b}'


#: SSP1, SSP2 and SSP3: a satellite ends its pages with them in turn
SYNC_PATTERNS = ('00000100', '00101011', '00101111')


def page(field: str, *, svid: int = 5, page_type: str = '0', sig: int = 1, num_words: int = 8, crc: str | None = None,
         word: str = '1' + '0' * 127, sync: str = SYNC_PATTERNS[0]) -> bytes:
    """The frame of one I/NAV page: its word, and the 22 bits of its SAR/EWSS field."""
    assert len(field) == 22 and len(word) == 128
    even = '0' + page_type + word[:112]
    odd = '1' + page_type + word[112:] + '01' * 20 + field + '00'  # the 40 bits are of OSNMA
    odd += (crc24q(even + odd) if crc is None else crc) + sync
    bits = (even + '0' * 6).ljust(128, '0') + (odd + '0' * 6).ljust(128, '0')
    words = b''.join(int(bits[i:i + 32], 2).to_bytes(4, 'little') for i in range(0, 256, 32)) + bytes(4 * (num_words - 8))
    return ubx(b'\x02\x13', bytes((2, svid, sig, 0, num_words, 0, 2, 0)) + words)


SPARE = '1' + '0' * 21


#: the words of the 15 pages of a sub-frame of 30 s, the first page from second 1 to 3 (Table 40)
WORDS = (2, 4, 6, 7, 8, 17, 19, 16, 0, 22, 1, 3, 5, 0, 16)


def word_of(number: int) -> str:
    """The word of a page, by the number of the page from the start of the week, with its time if it has one."""
    kind, time = WORDS[number % 15], f'{(number * 2 + 1) % 604800:020b}'
    bits = f'{kind:06b}' + {0: '10' + '0' * 100 + time, 5: '0' * 79 + time, 6: '0' * 99 + time}.get(kind, '')
    return bits.ljust(128, '0')


def pages(*messages: str, first: int = 3 * 15 * 1000, **options: int) -> list[bytes]:
    """The frames that carry messages sent one after another, eight for each, from a page of the week on."""
    fields = [('1' if i == 0 else '0') + '1' + bits[i * 20:i * 20 + 20] for bits in messages for i in range(8)]
    frames = [Page(page(field, word=word_of(first + i), sync=SYNC_PATTERNS[(first + i) % 3], **options))
              for i, field in enumerate(fields)]
    for i, frame in enumerate(frames):
        frame.second = (first + i) * 2 + 3
    return frames


def warning(*, copies: int = 1, svid: int = 5, first: int = 3 * 15 * 1000, **fields: int) -> list[bytes]:
    return pages(*[message(camf(**fields))] * copies, svid=svid, first=first)
