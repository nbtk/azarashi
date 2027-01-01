"""What a message does: A1 says it, but for a test and for a J-Alert that ends one before it."""
from .a11_library import JapaneseLibrary, a11_library
from .is_test import is_test

_ACTIONS = {0: 'test', 1: 'issue', 2: 'update', 3: 'all_clear'}  # A1

#: the A11 instructions of the Japanese library that cancel the call for evacuation. A J-Alert that gives one has
#: the A1 of an alert
RELEASES = frozenset({129, 130, 131, 135})


def action_of(a1: int, a2: int, a4: int, a9: int, a10: int, a11: int, *, is_j_alert: bool) -> str:
    if is_test(a1, a2, a4, a9, a10, a11):
        return 'test'
    if is_j_alert and a11 in RELEASES and isinstance(a11_library(a9, a2, a10), JapaneseLibrary):
        return 'all_clear'
    return _ACTIONS[a1]
