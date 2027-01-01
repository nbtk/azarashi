"""Which messages are tests: A1, A4 and A11 can each say so."""
from .a10_library_version import READABLE_VERSION
from .a11_library import InternationalLibrary, JapaneseLibrary, a11_library

#: the A11 instructions of the Japanese library that say the message is a test
JAPANESE_TESTS = frozenset({126, 136})

_INTERNATIONAL_TEST = 29  # IC-A-30 of List A
_TEST_ALERT = 113  # A4


def is_test(a1: int, a2: int, a4: int, a9: int, a10: int, a11: int) -> bool:
    if a1 == 0 or a4 == _TEST_ALERT and a10 == READABLE_VERSION:
        return True
    library = a11_library(a9, a2, a10)
    if isinstance(library, InternationalLibrary):
        return a11 >> 5 == _INTERNATIONAL_TEST  # the upper five bits are of List A
    return isinstance(library, JapaneseLibrary) and a11 in JAPANESE_TESTS
