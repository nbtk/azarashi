"""Build the UBX-RXM-SFRBX frames of a Galileo EWSS message field by field for tests.

Written from Galileo OS SIS ICD Issue 2.3 (Tables 36, 62, 66, 67 and 68) and EWSS CAMF Issue 1.2,
apart from the decoder, as no message received so far has the layout of the ICD.
"""
from qzqsm import ubx

A_SIZES = {'a1': 2, 'a2': 9, 'a3': 5, 'a4': 7, 'a5': 2, 'a6': 1, 'a7': 14, 'a8': 2, 'a9': 1, 'a10': 3, 'a11': 10,
           'a12': 16, 'a13': 17, 'a14': 5, 'a15': 5, 'a16': 6, 'a17': 2, 'a18': 15}
#: a heat wave in Italy: the fields of a test alert that Galileo broadcast on 2026-12-01, which had
#: them in another layout. It was received by GalileoSARlib (github.com/Algafix/GalileoSARlib).
ITALY = {'a1': 1, 'a2': 108, 'a3': 4, 'a4': 71, 'a5': 1, 'a6': 0, 'a7': 2101, 'a8': 2, 'a9': 0, 'a10': 0, 'a11': 140,
         'a12': 48935, 'a13': 68792, 'a14': 7, 'a15': 6, 'a16': 30, 'a17': 0, 'a18': 2432}
#: the 160 bits of that broadcast as they were sent
BROADCAST_2026_12_01 = '4d848e8835808c05bf27865c1ccf026000000000'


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


def page(field: str, *, svid: int = 5, page_type: str = '0', sig: int = 1, num_words: int = 8, crc: str | None = None,
         word: str = '1' + '0' * 127) -> bytes:
    """The frame of one I/NAV page: its word, and the 22 bits of its SAR/EWSS field."""
    assert len(field) == 22 and len(word) == 128
    even = '0' + page_type + word[:112]
    odd = '1' + page_type + word[112:] + '01' * 20 + field + '00'  # OSNMA fills the 40 bits of Reserved 1
    odd += (crc24q(even + odd) if crc is None else crc) + '10101010'  # the CRC, then the SSP
    bits = (even + '0' * 6).ljust(128, '0') + (odd + '0' * 6).ljust(128, '0')
    words = b''.join(int(bits[i:i + 32], 2).to_bytes(4, 'little') for i in range(0, 256, 32)) + bytes(4 * (num_words - 8))
    return ubx(b'\x02\x13', bytes((2, svid, sig, 0, num_words, 0, 2, 0)) + words)


SPARE = '1' + '0' * 21


def pages(message_bits: str, **options: int) -> list[bytes]:
    """The eight frames that carry a message."""
    return [page(('1' if i == 0 else '0') + '1' + message_bits[i * 20:i * 20 + 20], **options) for i in range(8)]


def warning(*, svid: int = 5, **fields: int) -> list[bytes]:
    return pages(message(camf(**fields)), svid=svid)
