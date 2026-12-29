RXM_SFRBX_HEADER: bytes = b'\xB5\x62\x02\x13'
# \xB5     -> ubx frame preamble sync char1
# \x62     -> ubx frame preamble sync char2
# \x02     -> message class: rxm
# \x13     -> message id: sfrbx


def is_checksum_valid(frame: bytes) -> bool:
    """Whether the last two bytes of a frame are the Fletcher checksum of what the sync chars precede."""
    ck_a = ck_b = 0
    for b in frame[2:-2]:
        ck_a = (ck_a + b) & 0xff
        ck_b = (ck_b + ck_a) & 0xff
    return ck_a == frame[-2] and ck_b == frame[-1]
