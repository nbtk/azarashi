"""All the fields of a report as JSON for a person to read, which --verbose writes."""

import datetime
import json
from typing import Any

from ..reports import Report
from ..reports.camf import CAMF


def _plain(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
    if isinstance(value, (list, tuple)):
        return [_plain(each) for each in value]  # pyright: ignore[reportUnknownVariableType]
    if isinstance(value, CAMF):
        return value.get_params()
    if isinstance(value, bytes):
        return value.hex().upper()
    if isinstance(value, datetime.datetime):
        time, utc, _ = value.isoformat().partition('+00:00')
        return (time.rstrip('0') if '.' in time else time) + 'Z' if utc else time
    if isinstance(value, float):
        return int(value) if value.is_integer() else value  # 45 and not 45.0, as in a record
    if value is None or isinstance(value, (str, int)):
        return value
    return str(value)  # an attribute that a program has added


def fields_as_json(report: Report) -> str:
    """The dictionary of get_params(), with bytes in hexadecimal digits and times in ISO 8601."""
    return json.dumps(_plain(report.get_params()), ensure_ascii=False, indent=2)
