RXM_SFRBX_HEADER: bytes = b'\xB5\x62\x02\x13'  # the two sync chars, the message class RXM and the message ID SFRBX


def checksum(frame: bytes) -> bytes:
    """The Fletcher checksum of a frame, over what is between its sync chars and its last two bytes."""
    ck_a = ck_b = 0
    for b in frame[2:-2]:
        ck_a = (ck_a + b) & 0xff
        ck_b = (ck_b + ck_a) & 0xff
    return bytes((ck_a, ck_b))


def is_checksum_valid(frame: bytes) -> bool:
    return checksum(frame) == frame[-2:]
