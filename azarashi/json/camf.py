"""What a record says of a warning in the CAMF, which DCX and EWSS carry."""
from typing import Any

from .tables import DETAILS, DETAIL_TABLES, TABLES, UNRECOGNIZED, instructions, is_prefecture, provider
from .tables import second_ellipse_instruction
from .values import compact, ellipse, moved, position, time
from ..definitions.camf.a11_library import JapaneseLibrary, a11_library
from ..definitions.qzss.dcx.ex9_target_area_code import ex9_prefectures

Part = dict[str, Any]

_ACTIONS = ("test", "issue", "update", "all_clear")  # A1

#: the A11 instructions of the Japanese library that cancel the call for evacuation. A J-Alert that gives one has
#: the A1 of an alert
RELEASES = frozenset({129, 130, 131, 135})

#: those that say the message is a test, whatever its A1
TESTS = frozenset({126, 136})

#: the DCX types whose specification gives Vn. It is 1
_VERSIONED = ("LAlert", "JAlert", "MTInfo")


def _value(table: str, code: int) -> Part:
    return TABLES["camf." + table].value(code)


def _says(camf: Any, codes: frozenset[int]) -> bool:
    """Whether the instruction is one of these of the Japanese library."""
    return isinstance(a11_library(camf.a9, camf.a2, camf.a10), JapaneseLibrary) and camf.a11 in codes


def _action(name: str, camf: Any) -> str:
    if _says(camf, TESTS):
        return "test"
    if name == "JAlert" and camf.a1 in (1, 2) and _says(camf, RELEASES):
        return "all_clear"
    return _ACTIONS[camf.a1]


def _series(name: str, camf: Any) -> str | None:
    """The items by which the specification tells one warning from another. It has none for DCX from outside Japan."""
    if name in ("LAlert", "MTInfo"):
        fields = ["a2", "a3", "a4", "ex1"]
    elif name == "JAlert":
        fields = ["a2", "a3", "a4"]
    elif name == "EmergencyWarning":  # an update has the A6 and A7 of the alert, whenever it is sent
        fields = ["a2", "a3", "a4", "a6", "a7"]
    else:
        return None
    return ".".join(str(getattr(camf, field)) for field in fields)


def _place(report: Any) -> Part | None:
    """Where the hazard is."""
    if report.c5_latitude_of_centre_of_hazard is not None:
        return {"type": "hazard_center", "position": position(report.c5_latitude_of_centre_of_hazard,
                                                              report.c6_longitude_of_centre_of_hazard)}
    if report.camf.d3 is not None and report.a14_ellipse_semi_major_axis is not None:
        lengths = report.d4_vector_length_between_centre_of_main_ellipse_and_epicentre
        return {"type": "epicenter_offset", "offset": {
            "azimuth_deg": report.d3_azimuth_from_centre_of_main_ellipse_to_epicentre,
            "distance_km": round(lengths * report.a14_ellipse_semi_major_axis, 3),
        }}
    return None


def _areas(name: str, camf: Any) -> list[Part] | None:
    """The areas of a warning in Japan. None for the types that have ellipses alone."""
    dcx = TABLES["qzss.dcx.ex1_target_area_code"]
    if name in ("LAlert", "MTInfo"):
        codes = [camf.ex1]
    elif name == "JAlert" and camf.ex8 == 0:
        prefectures = TABLES["qzss.dcr.prefecture"]
        return [{"type": "prefecture", **prefectures.value(bit + 1)} for bit in ex9_prefectures(camf.ex9)]
    elif name == "JAlert":
        codes = [camf.ex9 >> shift & 0xFFFF for shift in (48, 32, 16, 0)]
    else:
        return None
    return [{"type": "prefecture" if is_prefecture(code) else "municipality", **dcx.value(code)}
            for code in codes if code != 0]


def _main_ellipse(report: Any) -> Part:
    if report.c1_refined_latitude_of_centre_of_main_ellipse is not None:
        return ellipse(
            report.c1_refined_latitude_of_centre_of_main_ellipse,
            report.c2_refined_longitude_of_centre_of_main_ellipse,
            report.c3_refined_length_of_semi_major_axis,
            report.c4_refined_length_of_semi_minor_axis,
            report.a16_ellipse_azimuth,
        )
    return ellipse(
        report.a12_ellipse_centre_latitude,
        report.a13_ellipse_centre_longitude,
        report.a14_ellipse_semi_major_axis,
        report.a15_ellipse_semi_minor_axis,
        report.a16_ellipse_azimuth,
    )


def _second_ellipse(report: Any) -> Part:
    """The main ellipse moved along its major axis turned by C9, and made larger or smaller by C8."""
    azimuth = report.a16_ellipse_azimuth + report.c9_bearing_angle_of_second_ellipse
    major = report.a14_ellipse_semi_major_axis
    factor = report.c8_homothetic_factor_of_second_ellipse
    centre = moved(report.a12_ellipse_centre_latitude, report.a13_ellipse_centre_longitude, 90 - azimuth,
                   report.c7_shift_of_second_ellipse_centre * major)
    return ellipse(*centre, round(major * factor, 3), round(report.a15_ellipse_semi_minor_axis * factor, 3), azimuth)


def _additional_ellipse(report: Any) -> Part:
    return ellipse(
        report.ex3_additional_ellipse_centre_latitude,
        report.ex4_additional_ellipse_centre_longitude,
        report.ex5_additional_ellipse_semi_major_axis,
        report.ex6_additional_ellipse_semi_minor_axis,
        report.ex7_additional_ellipse_azimuth,
    )


def _ellipses(report: Any) -> tuple[list[Part], list[Part], list[Part]]:
    """The ellipses a warning is for, those to evacuate to and those to evacuate from."""
    camf = report.camf
    found: list[Part] = []
    shelters: list[Part] = []
    dangers: list[Part] = []
    if report.a12_ellipse_centre_latitude is not None:
        found.append(_main_ellipse(report))
        if camf.c7 is not None:
            said = second_ellipse_instruction(camf.a10, camf.c10)
            if said is None:
                shelters.append(_second_ellipse(report))
            else:
                found.append({**_second_ellipse(report), "instructions": [said]})
    if getattr(report, "ex2_evacuate_direction_type", None) is not None:
        (shelters if camf.ex2 == 1 else dangers).append(_additional_ellipse(report))
    return found, shelters, dangers


def _format_version(name: str, report: Any) -> Part | None:
    if name not in _VERSIONED or report.dcx_version == 1:
        return None
    return {"code": str(report.dcx_version), "state": UNRECOGNIZED}


def camf_parts(name: str, report: Any) -> Part:
    """Everything a record of a warning in the CAMF has between its message_id and its reception."""
    camf = report.camf
    hazard = _value("a4_hazard_type", camf.a4)
    ellipses, shelters, dangers = _ellipses(report)
    action = _action(name, camf)
    details = {key: DETAIL_TABLES[field].value(code) for field, key in DETAILS.items()
               if (code := getattr(camf, field)) is not None}
    return compact(
        is_test=action == "test",
        action=action,
        series=_series(name, camf),
        title={"en": hazard["en"]} if "type" in hazard else None,
        issuer={**provider(camf.a2).value(camf.a3), "country": _value("a2_country_region_name", camf.a2)},
        format_version=_format_version(name, report),
        severity=_value("a5_severity", camf.a5),
        event=compact(
            type=hazard.get("type"),
            code=hazard["code"],
            state=hazard.get("state"),
            category=hazard.get("category"),
            time=None if camf.a7 == 0 else time(report.a6a7_hazard_onset_datetime),  # A7 is 0 where it is not used
            duration=_value("a8_hazard_duration", camf.a8),
            place=_place(report),
            **details,
        ),
        areas=_areas(name, camf),
        ellipses=None if name == "JAlert" else ellipses,
        evacuate_to=shelters or None,
        evacuate_from=dangers or None,
        instructions=[table.value(code) for table, code in instructions(camf.a9, camf.a2, camf.a10, camf.a11)],
    )
