"""Which library A11 indexes: A9 chooses between CAMF's own and a country's, and A10 its version."""
from typing import NamedTuple

from ..code_table import CodeTable
from . import a11_international_library as international
from . import a11_japanese_library as japanese
from .a10_library_version import READABLE_VERSION
from .a2_country_region_name import JAPAN


class InternationalLibrary(NamedTuple):
    """CAMF's own instructions: one of List A and one of List B, each with its IC-A-nn or IC-B-nn code."""

    list_a: CodeTable[int, str]
    list_a_codes: CodeTable[int, str]
    list_b: CodeTable[int, str]
    list_b_codes: CodeTable[int, str]


class JapaneseLibrary(NamedTuple):
    ja: CodeTable[int, str]
    en: CodeTable[int, str]


def a11_library(a9: int, a2: int, a10: int) -> InternationalLibrary | JapaneseLibrary | None:
    """The library the guidance instruction comes from, or None when azarashi cannot read it."""
    if a10 != READABLE_VERSION:
        return None
    if a9 == 0:
        return InternationalLibrary(international.a11_international_library,
                                    international.a11_international_library_code,
                                    international.a11_international_library_b,
                                    international.a11_international_library_b_code)
    if a2 == JAPAN:
        return JapaneseLibrary(japanese.a11_japanese_library_ja, japanese.a11_japanese_library_en)
    return None
