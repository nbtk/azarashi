import warnings
from collections.abc import Callable
from collections.abc import Mapping
from typing import TypeVar
from typing import cast

_K = TypeVar('_K')
_V = TypeVar('_V')


class CodeTable(dict[_K, _V]):
    """The names of codes. One that is not in the table is named after its group by prefix, or else by undefined."""

    def __init__(self,
                 default: Mapping[_K, _V],
                 prefix: dict[int, str] | None = None,
                 prefix_extractor: Callable[[_K], int] | None = None,
                 undefined: str | None = None) -> None:
        super().__init__(default)

        if (prefix is None) != (prefix_extractor is None):
            warnings.warn(
                "prefix and prefix_extractor should be both set or both None",
                RuntimeWarning,
                stacklevel=2
            )

        self.prefix = prefix
        self.prefix_extractor = prefix_extractor
        self.undefined = undefined

    def __missing__(self, key: _K) -> _V:
        name = self.undefined
        if self.prefix and self.prefix_extractor:
            name = self.prefix.get(self.prefix_extractor(key), name)
        if name is None:
            raise KeyError(key)
        return cast(_V, name % key)  # the tables that name undefined codes hold strings
