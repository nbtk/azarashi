RXM_SFRBX_HEADER: bytes = b'\xB5\x62\x02\x13'  # the two sync chars, the message class RXM and the message ID SFRBX
ENVELOPE = len(RXM_SFRBX_HEADER) + 2 + 2  # the header, the length and the checksum around a payload
#: where UBX-RXM-SFRBX has its fields, and the data words that follow its fixed part
GNSS_ID_AT, SV_ID_AT, SIG_ID_AT, NUM_WORDS_AT, DATA_AT = 6, 7, 8, 10, 14
FIXED_PART = 8  # bytes of the payload before the data words


def checksum(frame: bytes) -> bytes:
    """The Fletcher checksum of a frame, over what is between its sync chars and its last two bytes."""
    ck_a = ck_b = 0
    for b in frame[2:-2]:
        ck_a = (ck_a + b) & 0xff
        ck_b = (ck_b + ck_a) & 0xff
    return bytes((ck_a, ck_b))


def is_checksum_valid(frame: bytes) -> bool:
    return checksum(frame) == frame[-2:]
