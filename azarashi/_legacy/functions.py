"""Functions of 0.17.1 that have another place now. They give a warning, and will be removed in 2.0.0."""
import warnings
from collections.abc import Callable
from typing import Any

from .. import json

_FUNCTIONS: dict[str, tuple[Callable[..., Any], str]] = {
    'to_json_dict': (json.record, 'report.to_json_dict()'),
    'to_ndjson': (json.ndjson, 'report.to_ndjson()'),
    'code_tables': (json.json_code_tables, 'azarashi.json_code_tables()'),
}


def earlier_function(name: str) -> Callable[..., Any]:
    """The __getattr__ of the package."""
    if name not in _FUNCTIONS:
        raise AttributeError(f"module 'azarashi' has no attribute {name!r}")
    function, replacement = _FUNCTIONS[name]
    warnings.warn(f'azarashi.{name}() is deprecated and will be removed in 2.0.0; use {replacement}',
                  DeprecationWarning, stacklevel=2)
    return function
