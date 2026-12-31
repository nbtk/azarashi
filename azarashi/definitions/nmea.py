from functools import reduce

QZQSM_HEADER: str = '$QZQSM'
GARLM_HEADER: str = '$GARLM'  # a message of eight parts of Galileo: of SAR, or of EWSS by its message code


def checksum(content: str | bytes) -> int:
    """The checksum of an NMEA sentence, given what is between its $ and its *."""
    codes = map(ord, content) if isinstance(content, str) else content
    return reduce(lambda summed, code: summed ^ code, codes, 0)
