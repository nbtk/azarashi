"""How an EWSS message is laid out: Galileo OS SIS ICD Issue 2.3 (December 2026), 4.3.8.1.2.

A message is eight parts of 20 bits, sent in eight I/NAV pages in a row. The parts joined are 160
bits: the CAMF in three pieces, the message code, the LRC, and spare bits. Positions count from 0
here and from 1 in the ICD.

The test broadcasts until 1 December 2026 were laid out otherwise and had no LRC. Read with this
layout, an Alert among them can become an All Clear, so a message without a right LRC is refused.
"""
PARTS = 8
PART_BITS = 20
MESSAGE_BITS = PARTS * PART_BITS

MESSAGE_CODE_PART = 3  # its first four bits; a SAR message has its own codes in the same place
MESSAGE_CODE = 0b0101

LRC_PART = 6  # each of its bits makes the ones of its column even over all eight parts (Table 68)

CAMF_PIECES = ((4, 56), (64, 56), (140, 10))  # (position, size), Table 67
CAMF_BITS = 122


def camf_of(message: bytes) -> bytes:
    """The 122 bits of the CAMF in the 160 bits of a message, followed by six zeros."""
    bits = int.from_bytes(message, 'big')
    camf = 0
    for position, size in CAMF_PIECES:
        camf = camf << size | bits >> (MESSAGE_BITS - position - size) & ((1 << size) - 1)
    return (camf << 6).to_bytes(16, 'big')
