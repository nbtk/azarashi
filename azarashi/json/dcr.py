"""What a record says of a DCR message. Field selection is explicit; arbitrary instance attributes are not exported."""
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timedelta
from typing import Any

from .hazard_types import DCR_EVENT_TYPES
from .tables import TABLES, UNRECOGNIZED
from .values import compact, dcr_position, time, utc
from ..definitions.camf.a2_country_region_name import JAPAN
from ..definitions.qzss.dcr.day_hour_minute import expected_tsunami_arrival_time_kind, has_arrived, is_no_data
from ..reports.base import DayHourMinute

Part = dict[str, Any]


def _value(table: str, code: int, state: str | None = None) -> Part:
    return TABLES["qzss.dcr." + table].value(code, state)


def _areas(kind: str, table: str, codes: Iterable[int], **columns: list[Part]) -> list[Part]:
    """The areas a message names, each with what the columns say of it."""
    return [{"type": kind, **_value(table, code), **dict(zip(columns, row, strict=True))}
            for code, *row in zip(codes, *columns.values(), strict=True)]


def _notifications(report: Any) -> list[Part]:
    return [_value("notification_on_disaster_prevention", code)
            for code in report.notifications_on_disaster_prevention_raw]


def _epicenter(report: Any, state: str | None = None) -> Part:
    return {"type": "epicenter", **_value("epicenter_and_hypocenter", report.seismic_epicenter_raw, state)}


def _earthquake_early_warning(report: Any) -> Part:
    # fixed values stand in for the depth and the magnitude of an assumed hypocenter, and say nothing of it
    state = "assumed" if report.assumptive else None
    assumed = {"state": state} if report.assumptive else None
    intensity = report.seismic_intensity_lower_limit_raw, report.seismic_intensity_upper_limit_raw
    motion = report.long_period_ground_motion_lower_limit_raw, report.long_period_ground_motion_upper_limit_raw

    def limits(name: str, codes: tuple[int, int]) -> Part:
        return {"lower": _value(name + "_lower_limit", codes[0]), "upper": _value(name + "_upper_limit", codes[1])}

    return {
        "event": compact(
            time=time(report.occurrence_time_of_earthquake),
            place=_epicenter(report, state),
            depth=assumed or _value("depth_of_hypocenter", report.depth_of_hypocenter_raw),
            magnitude=assumed or _value("eew_magnitude", report.magnitude_raw),
            expected_intensity=limits("seismic_intensity", intensity),
            expected_long_period_motion=None if motion == (0, 0) else limits("long_period_ground_motion", motion),
        ),
        "areas": _areas("eew_forecast_region", "eew_forecast_region", report.eew_forecast_regions_raw),
        "instructions": _notifications(report),
    }


def _hypocenter(report: Any) -> Part:
    return {
        "event": {
            "time": time(report.occurrence_time_of_earthquake),
            "place": {**_epicenter(report), "position": dcr_position(report.coordinates_of_hypocenter_raw)},
            "depth": _value("depth_of_hypocenter", report.depth_of_hypocenter_raw),
            "magnitude": _value("hypocenter_magnitude", report.magnitude_raw),
        },
        "instructions": _notifications(report),
    }


def _seismic_intensity(report: Any) -> Part:
    return {
        "event": {"time": time(report.occurrence_time_of_earthquake)},
        "areas": _areas("prefecture", "prefecture", report.prefectures_raw,
                        intensity=[_value("seismic_intensity", code) for code in report.seismic_intensities_raw]),
    }


def _nankai_trough_earthquake(report: Any) -> Part:
    page: Part = {"number": report.page_number, "total": report.total_page, "data": report.text_information.hex()}
    if 1 <= report.page_number <= report.total_page:
        page["announcement"] = ".".join(str(part) for part in (
            f"{report.report_time:%Y-%m-%dT%H:%MZ}", report.report_classification_no, report.information_type_no,
            report.information_serial_code_raw, report.total_page))
    else:
        page["state"] = UNRECOGNIZED
    return compact(
        warning=_value("information_serial_code", report.information_serial_code_raw),
        page=page,
        text={"ja": report.extract_text_information()} if report.completed else None,
    )


def _arrival(at: datetime | None, raw: DayHourMinute) -> Part:
    """When a tsunami is expected, or one of the words that the table of DCR gives in place of a time."""
    if at is None and (has_arrived(raw) or is_no_data(raw)):
        ja, en = expected_tsunami_arrival_time_kind(raw, False)
        return {"state": "arrived" if has_arrived(raw) else "no_data", "ja": ja, "en": en}
    return time(at)


def _tsunami(report: Any) -> Part:
    times = zip(report.expected_tsunami_arrival_times, report.expected_tsunami_arrival_times_raw, strict=True)
    return {
        "warning": _value("tsunami_warning_code", report.tsunami_warning_code_raw),
        "areas": _areas("tsunami_forecast_region", "tsunami_forecast_region", report.tsunami_forecast_regions_raw,
                        wave_height=[_value("tsunami_height", code) for code in report.tsunami_heights_raw],
                        arrival=[_arrival(at, raw) for at, raw in times]),
        "instructions": _notifications(report),
    }


def _northwest_pacific_tsunami(report: Any) -> Part:
    times = zip(report.expected_tsunami_arrival_times, report.expected_tsunami_arrival_times_raw,
                report.expected_tsunami_arrival_time_types_en, strict=True)
    return {
        "warning": _value("tsunamigenic_potential", report.tsunamigenic_potential_raw),
        "areas": _areas("coastal_region", "coastal_region", report.coastal_regions_raw,
                        wave_height=[_value("northwest_pacific_tsunami_height", code)
                                     for code in report.tsunami_heights_raw],
                        arrival=[{"state": "arrived_or_unknown", "en": en} if at is None and has_arrived(raw) else time(at)
                                 for at, raw, en in times]),
    }


#: what Du says of the activity time of a volcano. With 6 and 7 the message has no day, hour and minute to give
_AMBIGUITY: dict[int, Part] = {
    0: {},
    1: {"approximate": True},
    2: {"approximate": True},
    3: {"approximate": True},
    4: {"approximate": True, "precision": "hour"},
    5: {"approximate": True, "precision": "day"},
    6: {"approximate": True, "precision": "month"},
    7: {"approximate": True, "precision": "year"},
}


def _volcano(report: Any) -> Part:
    ambiguity = report.ambiguity_of_activity_time_no
    more = _AMBIGUITY[ambiguity]
    return {
        "warning": _value("volcanic_warning_code", report.volcanic_warning_code_raw),
        "event": {
            "time": {"state": "unknown", **more} if ambiguity >= 6 else time(report.activity_time, **more),
            "place": {"type": "volcano", **_value("volcano_name", report.volcano_name_raw)},
        },
        "areas": _areas("municipality", "local_government", report.local_governments_raw),
    }


def _ash_fall(report: Any) -> Part:
    return {
        "event": {
            "time": time(report.activity_time),
            "place": {"type": "volcano", **_value("volcano_name", report.volcano_name_raw)},
            "basis": _value("ash_fall_warning_type", report.ash_fall_warning_type_raw),
        },
        "areas": _areas("municipality", "local_government", report.local_governments_raw,
                        warning=[_value("ash_fall_warning_code", code) for code in report.ash_fall_warning_codes_raw],
                        after=[_value("expected_ash_fall_time", code) for code in report.expected_ash_fall_times_raw]),
    }


def _weather(report: Any) -> Part:
    state = "lifted" if report.weather_warning_state_raw == 2 else None
    return {"areas": _areas("weather_forecast_region", "weather_forecast_region", report.weather_forecast_regions_raw,
                            warning=[_value("weather_related_disaster_sub_category", code, state)
                                     for code in report.weather_related_disaster_sub_categories_raw])}


def _flood(report: Any) -> Part:
    return {"areas": _areas("flood_forecast_region", "flood_forecast_region", report.flood_forecast_regions_raw,
                            warning=[_value("flood_warning_level", code) for code in report.flood_warning_levels_raw])}


def _typhoon(report: Any) -> Part:
    hours = report.elapsed_time_from_reference_time_raw
    at = None if report.reference_time is None else report.reference_time + timedelta(hours=hours)
    return {"event": {
        "number": _value("typhoon_number", report.typhoon_number_raw),
        "time": time(at),
        "basis": _value("typhoon_reference_time_type", report.reference_time_type_raw),
        "lead": _value("typhoon_elapsed_time_from_reference_time", hours),
        "place": {"type": "typhoon_center", "position": dcr_position(report.coordinates_of_typhoon_raw)},
        "size": _value("typhoon_scale_category", report.typhoon_scale_category_raw),
        "strength": _value("typhoon_intensity_category", report.typhoon_intensity_category_raw),
        "central_pressure": _value("typhoon_central_pressure", report.central_pressure_raw),
        "max_wind": _value("typhoon_maximum_wind_speed", report.maximum_wind_speed_raw),
        "max_gust": _value("typhoon_maximum_gust_wind_speed", report.maximum_gust_wind_speed_raw),
    }}


def _marine(report: Any) -> Part:
    return {"areas": _areas("marine_forecast_region", "marine_forecast_region", report.marine_forecast_regions_raw,
                            warning=[_value("marine_warning_code", code) for code in report.marine_warning_codes_raw])}


_PARTS: Mapping[str, Callable[[Any], Part]] = {
    "EarthquakeEarlyWarning": _earthquake_early_warning,
    "Hypocenter": _hypocenter,
    "SeismicIntensity": _seismic_intensity,
    "NankaiTroughEarthquake": _nankai_trough_earthquake,
    "Tsunami": _tsunami,
    "NorthwestPacificTsunami": _northwest_pacific_tsunami,
    "Volcano": _volcano,
    "AshFall": _ash_fall,
    "Weather": _weather,
    "Flood": _flood,
    "Typhoon": _typhoon,
    "Marine": _marine,
}

_ACTIONS = ("issue", "correction", "cancellation")


def _action(name: str, report: Any, parts: Part) -> str:
    """What the message does. An issue that says only that there is no warning, or no longer one, is an all clear."""
    information_type: int = report.information_type_no
    if information_type >= len(_ACTIONS) or name == "Weather" and report.weather_warning_state_raw not in (1, 2):
        return UNRECOGNIZED
    action = _ACTIONS[information_type]
    warnings = [part["warning"] for part in (parts, *parts.get("areas", [])) if "warning" in part]
    if action == "issue" and warnings and all(warning.get("state") in ("lifted", "none") for warning in warnings):
        return "all_clear"
    return action


def dcr_parts(name: str, report: Any) -> Part:
    """Everything a record of DCR has between its message_id and its reception."""
    parts = _PARTS[name](report)
    is_test = report.report_classification_no == 7
    return compact(
        is_test=is_test,
        action=_action(name, report, parts),
        title={"ja": report.disaster_category, "en": report.disaster_category_en},
        issuer={"ja": "気象庁", "en": "Japan Meteorological Agency",
                "country": TABLES["camf.a2_country_region_name"].value(JAPAN)},
        issued_at=utc(report.report_time),
        format_version=None if report.version == 1 else {"code": str(report.version), "state": UNRECOGNIZED},
        priority=None if is_test else _value("report_classification", report.report_classification_no),
        warning=parts.get("warning"),
        event={"type": DCR_EVENT_TYPES[name], **parts.get("event", {})},
        areas=parts.get("areas"),
        instructions=parts.get("instructions"),
        page=parts.get("page"),
        text=parts.get("text"),
    )
