"""CRC-24Q, which the L1S messages of QZSS and the I/NAV pages of Galileo both carry."""

POLYNOMIAL = 0x1864cfb


def _crc_of(byte: int) -> int:
    crc = byte << 16
    for _ in range(8):
        crc = crc << 1 ^ POLYNOMIAL if crc & 0x800000 else crc << 1
    return crc


_CRCS = tuple(map(_crc_of, range(256)))


def crc24q(bits: int, size: int) -> int:
    """The CRC of a number of that many bits, from the most significant one on."""
    crc = 0
    for byte in bits.to_bytes((size + 7) // 8, 'big'):  # zeros at the front do not change the CRC
        crc = (crc << 8 & 0xffffff) ^ _CRCS[crc >> 16 ^ byte]
    return crc
