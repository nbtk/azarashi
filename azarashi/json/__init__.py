"""JSON output, its machine-readable contract and the code tables of its records."""

import json
from importlib.resources import files
from typing import cast

from .model import JsonValue as JsonValue
from .model import record as record
from .tables import code_tables as _code_tables
from ..reports import Report

SCHEMA = "schemas/report-v3.schema.json"


def ndjson(report: Report) -> str:
    """The record as one compact line with a trailing newline: what report.to_ndjson() returns."""
    return json.dumps(record(report), ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"


def json_schema() -> dict[str, JsonValue]:
    """Return the bundled JSON Schema of the records, a new dict at each call."""
    schema = json.loads(files("azarashi.json").joinpath(SCHEMA).read_text(encoding="utf-8"))
    return cast(dict[str, JsonValue], schema)


def json_code_tables() -> dict[str, JsonValue]:
    """Return the code tables of the named values in the records, a new dict at each call."""
    return _code_tables()
