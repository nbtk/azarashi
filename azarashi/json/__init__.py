"""JSON v2 output, its machine-readable contract and the code tables its records name."""

import json
from importlib.resources import files
from typing import cast

from .model import JsonValue as JsonValue
from .model import TYPE_NAMES, copy_json, dcr_model, dcx_model, ewss_model, is_test, message_id, report_name, series
from .model import DCR_TYPES, EWSS_TYPES, utc
from .tables import code_tables as _code_tables
from ..reports import Report

SCHEMA = "schemas/report-v2.schema.json"


def record(report: Report) -> dict[str, JsonValue]:
    """The JSON v2 record of the report, a new dict at each call: what report.to_json_dict() returns."""
    name = report_name(report)
    if name in DCR_TYPES:
        data = dcr_model(name, report)
    elif name in EWSS_TYPES:
        data = ewss_model(report)
    else:
        data = dcx_model(name, report)
    result: dict[str, object] = {
        "schema_version": 2,
        "type": TYPE_NAMES[name],
        "is_test": is_test(name, report),
        "message_id": message_id(name, report),
    }
    if links := series(name, report):
        result["series"] = links
    system = TYPE_NAMES[name].split(".")[0]
    reception: dict[str, object] = {
        "at": utc(report.timestamp, "milliseconds"),
        "satellite": None if report.satellite_prn is None else {"system": system, "prn": report.satellite_prn},
        "nmea": report.nmea,
    }
    result["reception"] = reception
    result["texts"] = report.get_texts()
    result["data"] = data
    return cast(dict[str, JsonValue], copy_json(result))


def ndjson(report: Report) -> str:
    """The JSON v2 record as one compact line with a trailing newline: what report.to_ndjson() returns."""
    return json.dumps(record(report), ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"


def json_schema() -> dict[str, JsonValue]:
    """Return the bundled JSON v2 schema, a new dict at each call."""
    schema = json.loads(files("azarashi.json").joinpath(SCHEMA).read_text(encoding="utf-8"))
    return cast(dict[str, JsonValue], schema)


def json_code_tables() -> dict[str, JsonValue]:
    """Return the code tables that the JSON v2 records name, a new dict at each call."""
    return _code_tables()
