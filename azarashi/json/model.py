"""The record of a report, whichever system sent it."""
import math
from typing import Any, TypeAlias, cast

from .camf import camf_parts
from .dcr import dcr_parts
from .tables import SCHEMA_VERSION
from .values import compact, utc
from .. import reports
from ..exceptions import AzarashiArgumentTypeError

JsonValue: TypeAlias = str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]

#: the class of a report, and the type of its record
TYPE_NAMES = {
    "EarthquakeEarlyWarning": "qzss.dcr.earthquake_early_warning",
    "Hypocenter": "qzss.dcr.hypocenter",
    "SeismicIntensity": "qzss.dcr.seismic_intensity",
    "NankaiTroughEarthquake": "qzss.dcr.nankai_trough_earthquake",
    "Tsunami": "qzss.dcr.tsunami",
    "NorthwestPacificTsunami": "qzss.dcr.northwest_pacific_tsunami",
    "Volcano": "qzss.dcr.volcano",
    "AshFall": "qzss.dcr.ash_fall",
    "Weather": "qzss.dcr.weather",
    "Flood": "qzss.dcr.flood",
    "Typhoon": "qzss.dcr.typhoon",
    "Marine": "qzss.dcr.marine",
    "NullMsg": "qzss.dcx.null",
    "OutsideJapan": "qzss.dcx.outside_japan",
    "LAlert": "qzss.dcx.l_alert",
    "JAlert": "qzss.dcx.j_alert",
    "MTInfo": "qzss.dcx.mt_info",
    "Unknown": "qzss.dcx.unknown",
    "EmergencyWarning": "galileo.ewss.emergency_warning",
}
DCR_TYPES = [name for name, type_name in TYPE_NAMES.items() if type_name.startswith("qzss.dcr.")]
DCX_TYPES = [name for name, type_name in TYPE_NAMES.items() if type_name.startswith("qzss.dcx.")]
EWSS_TYPES = [name for name, type_name in TYPE_NAMES.items() if type_name.startswith("galileo.ewss.")]
_REPORT_NAMES: dict[type, str] = {
    **{getattr(reports.dcr, name): name for name in DCR_TYPES},
    **{getattr(reports.dcx, name): name for name in DCX_TYPES},
    **{getattr(reports.ewss, name): name for name in EWSS_TYPES},
}


def report_name(report: reports.Report) -> str:
    for cls in type(report).__mro__:
        if cls in _REPORT_NAMES:
            return _REPORT_NAMES[cls]
    raise AzarashiArgumentTypeError(f"Unsupported report type: {type(report).__name__}")


def message_id(name: str, report: Any) -> str:
    """The same for every copy of one message: its system and format, and the content no satellite changes."""
    raw: bytes = report.raw
    return ".".join(TYPE_NAMES[name].split(".")[:2]) + ":" + raw.hex()


def copy_json(value: Any) -> JsonValue:
    """Detach mutable report values and reject values JSON cannot represent."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("JSON numbers must be finite")
        return value
    if isinstance(value, list):
        items = cast(list[object], value)
        return [copy_json(v) for v in items]
    if isinstance(value, dict):
        result: dict[str, JsonValue] = {}
        mapping = cast(dict[object, object], value)
        for key, v in mapping.items():
            if not isinstance(key, str):
                raise TypeError("JSON object keys must be strings")
            result[key] = copy_json(v)
        return result
    raise TypeError(f"Cannot serialize {type(value).__name__} as JSON")


def record(report: reports.Report) -> dict[str, JsonValue]:
    """The record of a report, a new dict at each call: what report.to_json_dict() returns."""
    name = report_name(report)
    if name in DCR_TYPES:
        parts = dcr_parts(name, report)
    elif name == "NullMsg":  # it has no warning
        parts = {"is_test": report.is_test}
    else:
        parts = camf_parts(name, report)
    result = {
        "schema_version": SCHEMA_VERSION,
        "type": TYPE_NAMES[name],
        "message_id": message_id(name, report),
        **parts,
        "reception": compact(
            at=utc(report.timestamp, "milliseconds"),
            satellite_prn=report.satellite_prn,
            nmea=report.nmea,
        ),
    }
    return cast(dict[str, JsonValue], copy_json(result))
