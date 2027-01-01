"""Keyword arguments of earlier versions, taken under their earlier names."""
import functools
import inspect
import warnings
from collections.abc import Callable
from typing import Any, ParamSpec, TypeVar, cast

from ..exceptions import AzarashiArgumentTypeError

P = ParamSpec('P')
R = TypeVar('R')


def takes_msg_type(function: Callable[P, R]) -> Callable[P, R]:
    """Let the function take msg_format under its earlier name, msg_type, with a DeprecationWarning."""
    signature = inspect.signature(function)

    @functools.wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        given = cast(dict[str, Any], kwargs)
        if 'msg_type' in given:
            msg_type = given.pop('msg_type')
            if 'msg_format' in signature.bind_partial(*args, **given).arguments:
                raise AzarashiArgumentTypeError(
                    f'{function.__name__}() takes msg_format or its earlier name msg_type, not both')
            warnings.warn('msg_type is deprecated and will be removed in 2.0.0; use msg_format',
                          DeprecationWarning, stacklevel=2)
            given['msg_format'] = msg_type
        return function(*args, **kwargs)

    return wrapper
