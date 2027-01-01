"""Names that have another now. They give a DeprecationWarning."""
import warnings
from typing import Any

from . import qzss_dc_report
from .. import json
from ..exceptions import AzarashiInvalidMessageError
from ..exceptions import AzarashiNotImplementedError

#: the name as it is written, the object, and what to write now
_NAMES: dict[str, tuple[str, object, str]] = {
    'to_json_dict': ('to_json_dict()', json.record, 'report.to_json_dict()'),
    'to_ndjson': ('to_ndjson()', json.ndjson, 'report.to_ndjson()'),
    'code_tables': ('code_tables()', json.json_code_tables, 'azarashi.json_code_tables()'),
    'QzssDcrDecoderException': (
        'QzssDcrDecoderException', AzarashiInvalidMessageError, 'azarashi.AzarashiInvalidMessageError'),
    'QzssDcrDecoderNotImplementedError': (
        'QzssDcrDecoderNotImplementedError', AzarashiNotImplementedError, 'azarashi.AzarashiNotImplementedError'),
    **{name: (name, cls, replacement) for name, (cls, replacement) in qzss_dc_report.CLASSES.items()},
}


def earlier_name(name: str) -> Any:
    """The __getattr__ of the package."""
    if name == 'qzss_dc_report':  # which gives the warning itself, for the name taken from it
        return qzss_dc_report
    if name not in _NAMES:
        raise AttributeError(f"module 'azarashi' has no attribute {name!r}")
    written, value, replacement = _NAMES[name]
    warnings.warn(f'azarashi.{written} is deprecated and will be removed in 2.0.0; use {replacement}',
                  DeprecationWarning, stacklevel=2)
    return value
