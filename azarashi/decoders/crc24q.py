"""CRC-24Q, which the L1S messages of QZSS and the I/NAV pages of Galileo both carry."""

POLYNOMIAL = 0x1864cfb


def crc24q(bits: int, size: int) -> int:
    """The CRC of a number of that many bits, from the most significant one on."""
    crc = 0
    for i in range(size - 1, -1, -1):
        crc ^= (bits >> i & 1) << 23
        crc = crc << 1 ^ POLYNOMIAL if crc & 0x800000 else crc << 1
    return crc
