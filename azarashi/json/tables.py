"""The code tables behind the named values of a record, in one catalogue.

A table is named `<specification>.<table>`, and a table whose codes change with a country or a library
version goes on with `.<qualifier>`.
"""
import importlib
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from .hazard_types import CAMF_HAZARD_TYPES
from .quantities import PROFILES, number
from ..definitions.camf import c10_instruction_library_for_second_ellipse as c10
from ..definitions.camf.a10_library_version import READABLE_VERSION
from ..definitions.camf.a11_library import InternationalLibrary, JapaneseLibrary, a11_library
from ..definitions.camf.a2_country_region_name import JAPAN
from ..definitions.camf.a3_provider_identifier import a3_provider_identifier_map
from ..definitions.camf.a4_hazard_category_and_type import a4_hazard_category, a4_hazard_definition, a4_hazard_type
from ..definitions.camf.d_fields import D_FIELDS
from ..definitions.qzss.dcx.ex1_target_area_code import ex1_target_area_code_en, ex1_target_area_code_ja
from ..definitions.qzss.dcx.ex2_evacuate_direction_type import ex2_evacuate_direction_type

DCR = "IS-QZSS-DCR-017"
DCX = "IS-QZSS-DCX-004"
CAMF = "CAMF Issue 1.2"

SCHEMA_VERSION = 3  # of the records and the code tables alike

UNRECOGNIZED = "unrecognized"  # the state of a value that azarashi cannot read


@dataclass(frozen=True)
class Table:
    """One code table: what a record says of each code, and where a specification defines it."""

    name: str
    ja: Mapping[int, Any] | None
    en: Mapping[int, Any] | None
    source: str
    states: Mapping[int, str] = field(default_factory=dict[int, str])  # what a code says in place of an ordinary value
    more: Mapping[int, Mapping[str, str]] = field(default_factory=dict[int, Mapping[str, str]])  # other keys of a code
    spell: Callable[[int], str] = str
    codes: tuple[int, ...] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "codes", tuple(sorted(set(self.ja or {}) | set(self.en or {}))))

    def names(self, code: int) -> dict[str, str]:
        """The names of a code, leaving out a language that has none or an empty one."""
        found = {language: table.get(code) for language, table in (("ja", self.ja), ("en", self.en)) if table}
        return {language: text for language, text in found.items() if isinstance(text, str) and text}

    def value(self, code: int, state: str | None = None) -> dict[str, Any]:
        """What a record gives for a code: an exact number alone, or else the code with what it says.

        A given state stands in for that of the code.
        """
        if code not in self.codes:
            return {"code": self.spell(code), "state": UNRECOGNIZED}
        stands_for = number(self.name, code)
        if "value" in stands_for:
            return stands_for
        state = state or self.states.get(code)
        return {
            "code": self.spell(code),
            **({} if state is None else {"state": state}),
            **stands_for,
            **self.more.get(code, {}),
            **self.names(code),
        }


def _others(names: Mapping[int, Any] | None) -> dict[int, str]:
    """The codes a DCR table names その他, other: JMA sends one for a value its table has no code for."""
    return {code: "other" for code, text in (names or {}).items()
            if isinstance(text, str) and (text.startswith("その他") or "のその他の" in text)}


def _dcr(name: str, source: str, states: Mapping[int, str] | None = None,
         more: Mapping[int, Mapping[str, str]] | None = None, spell: Callable[[int], str] = str) -> Table:
    tables = importlib.import_module(f"..definitions.qzss.dcr.{name}", __package__)
    ja = getattr(tables, name, None)
    return Table("qzss.dcr." + name, ja, getattr(tables, name + "_en", None), f"{DCR} {source}",
                 {**_others(ja), **(states or {})}, more or {}, spell)


def _digits(width: int) -> Callable[[int], str]:
    return lambda code: f"{code:0{width}}"


def dcr_municipality_code(code: int) -> str:
    """The code of a municipality in DCR: that of JIS X 0402 in five digits, or seven where DCR divides or adds to it."""
    return f"{code // 100:05}" if code % 100 == 0 else f"{code:07}"


def dcx_area_code(code: int) -> str:
    """The code of an area in DCX, that of a municipality or, where it is a whole prefecture, of the prefecture."""
    return f"{code // 1000:02}" if is_prefecture(code) else f"{code:05}"


def is_prefecture(code: int) -> bool:
    """Whether a code of a DCX area is a whole prefecture."""
    return code % 1000 == 0 and 1 <= code // 1000 <= 47


_INTENSITIES = ("0", "1", "2", "3", "4", "5-", "5+", "6-", "6+", "7")
_INTENSITY_GRADES = {code: {"grade": grade} for code, grade in enumerate(_INTENSITIES, 1)}
_MOTION_GRADES = {code: {"grade": grade} for code, grade in enumerate(("<1", "1", "2", "3", "4"), 1)}

DCR_TABLES = [
    _dcr("report_classification", "Parameter Definitions (Rc)"),
    _dcr("depth_of_hypocenter", "Tables 4.1.2-5 and 4.1.2-12 (De)", {511: "unknown"}),
    _dcr("eew_magnitude", "Table 4.1.2-5 (Ma)", {127: "unknown"}),
    _dcr("hypocenter_magnitude", "Table 4.1.2-12 (Ma)", {127: "unknown"}),
    _dcr("epicenter_and_hypocenter", "Table 4.1.2-7", {0: "none"}),
    _dcr("seismic_intensity_lower_limit", "Table 4.1.2-8", {14: "none", 15: "unknown"}, _INTENSITY_GRADES),
    _dcr("seismic_intensity_upper_limit", "Table 4.1.2-9", {11: "or_greater", 14: "none", 15: "unknown"},
         _INTENSITY_GRADES),
    _dcr("long_period_ground_motion_lower_limit", "Table 4.1.2-11-1", {0: "no_data", 7: "unknown"}, _MOTION_GRADES),
    _dcr("long_period_ground_motion_upper_limit", "Table 4.1.2-11-2", {0: "no_data", 6: "or_greater", 7: "unknown"},
         _MOTION_GRADES),
    _dcr("notification_on_disaster_prevention", "Table 4.1.2-6", {0: "none"}),
    _dcr("eew_forecast_region", "Table 4.1.2-10"),
    _dcr("seismic_intensity", "Table 4.1.2-15",
         more={code: {"grade": grade} for code, grade in enumerate(("<4", *_INTENSITIES[4:]), 1)}),
    _dcr("prefecture", "Table 4.1.2-16", spell=_digits(2)),
    _dcr("information_serial_code", "Table 4.1.2-19"),
    _dcr("tsunami_warning_code", "Table 4.1.2-22", {1: "none", 2: "lifted"}),
    _dcr("tsunami_height", "Table 4.1.2-23", {13: "no_data", 14: "unknown"}),
    _dcr("tsunami_forecast_region", "Table 4.1.2-24"),
    _dcr("tsunamigenic_potential", "Table 4.1.2-27", {0: "none", 7: "other"}),
    _dcr("northwest_pacific_tsunami_height", "Table 4.1.2-27a", {511: "unknown"}),
    _dcr("coastal_region", "Table 4.1.2-28", {99: "unknown", 100: "other"}),
    _dcr("volcanic_warning_code", "Table 4.1.2-31"),
    _dcr("volcano_name", "Table 4.1.2-32"),
    _dcr("local_government", "Table 4.1.2-33", spell=dcr_municipality_code),
    _dcr("ash_fall_warning_type", "Table 4.1.2-35 (Dw1)"),
    _dcr("expected_ash_fall_time", "Table 4.1.2-35 (Ho)"),
    _dcr("ash_fall_warning_code", "Table 4.1.2-36"),
    _dcr("weather_related_disaster_sub_category", "Table 4.1.2-40"),
    _dcr("weather_forecast_region", "Table 4.1.2-41", spell=_digits(6)),
    _dcr("flood_warning_level", "Table 4.1.2-44", {1: "lifted"}),
    _dcr("flood_forecast_region", "Table 4.1.2-45", spell=_digits(12)),
    _dcr("typhoon_reference_time_type", "Table 4.1.2-47 (Dt)"),
    _dcr("typhoon_elapsed_time_from_reference_time", "Table 4.1.2-47 (Du)"),
    _dcr("typhoon_number", "Table 4.1.2-47 (Tn)"),
    _dcr("typhoon_scale_category", "Table 4.1.2-48", {0: "none"}),
    _dcr("typhoon_intensity_category", "Table 4.1.2-49", {0: "none"}),
    _dcr("typhoon_central_pressure", "Table 4.1.2-47 (Pr)"),
    _dcr("typhoon_maximum_wind_speed", "Table 4.1.2-47 (W1)", {0: "unknown"}),
    _dcr("typhoon_maximum_gust_wind_speed", "Table 4.1.2-47 (W2)", {0: "unknown"}),
    _dcr("marine_warning_code", "Table 4.1.2-52", {0: "lifted"}),
    _dcr("marine_forecast_region", "Table 4.1.2-53"),
]


def _camf(name: str, source: str, states: Mapping[int, str] | None = None,
          more: Mapping[int, Mapping[str, str]] | None = None, module: str | None = None) -> Table:
    tables = importlib.import_module(f"..definitions.camf.{module or name}", __package__)
    return Table("camf." + name, None, getattr(tables, name), f"{CAMF} {source}", states or {}, more or {})


#: the details of a hazard (B4) by the field of the CAMF: the key in event, and the code table.
#: D3 and D4 are not among them: together they give the place of the epicentre
DETAILS = {
    "d1": "magnitude",
    "d2": "intensity",
    "d5": "wave_height",
    "d6": "temperature",
    "d7": "hurricane_category",
    "d8": "wind_speed",
    "d9": "rainfall",
    "d10": "damage_category",
    "d11": "tornado_probability",
    "d12": "hail_scale",
    "d13": "visibility",
    "d14": "snow_depth",
    "d15": "flood_severity",
    "d16": "lightning_intensity",
    "d17": "fog_level",
    "d18": "drought_level",
    "d19": "avalanche_level",
    "d20": "ash_fall",
    "d21": "geomagnetic_scale",
    "d22": "terrorism_threat_level",
    "d23": "fire_risk_level",
    "d24": "water_quality",
    "d25": "uv_index",
    "d26": "cases_per_100000",
    "d27": "noise",
    "d28": "air_quality",
    "d29": "outage_duration",
    "d30": "nuclear_event_scale",
    "d31": "chemical_type",
    "d32": "biohazard_level",
    "d33": "biohazard_type",
    "d34": "explosive_type",
    "d35": "infection",
    "d36": "typhoon_category",
}
_DETAIL_STATES = {"d29": {13: "unknown"}, "d30": {0: "unknown"}}
_DETAIL_MORE = {"d2": {code: {"grade": grade} for code, grade in enumerate(_INTENSITIES[2:])}}
DETAIL_TABLES = {
    field_name: _camf(D_FIELDS[field_name][0], f"Annex C 18.4.35.{field_name[1:]}", _DETAIL_STATES.get(field_name),
                      _DETAIL_MORE.get(field_name), "d_fields")
    for field_name in DETAILS
}

CAMF_TABLES = [
    _camf("a2_country_region_name", "Annex C 2"),
    Table("camf.a4_hazard_type", None, a4_hazard_type, f"{CAMF} Annex C 4", {0: "none"},
          {code: {"type": word, "category": a4_hazard_category[code], "definition": a4_hazard_definition[code]}
           for code, word in CAMF_HAZARD_TYPES.items()}),
    _camf("a5_severity", "Annex C 5", {0: "unknown"},
          {code: {"level": level} for code, level in enumerate(("moderate", "severe", "extreme"), 1)}),
    _camf("a8_hazard_duration", "Annex C 8", {0: "unknown"}),
    Table("camf.c10_instruction_library_for_second_ellipse", None,
          {code: text for code, text in c10.c10_instruction_library_for_second_ellipse.items() if code != 0},
          f"{CAMF} Annex C 18.3.4", spell=lambda code: f"IC-C-{code + 1:02}"),
    *DETAIL_TABLES.values(),
]

DCX_TABLES = [
    Table("qzss.dcx.ex1_target_area_code", ex1_target_area_code_ja, ex1_target_area_code_en, f"{DCX} Table 4.2-21",
          spell=dcx_area_code),
    Table("qzss.dcx.ex2_evacuate_direction_type", None, ex2_evacuate_direction_type, f"{DCX} Table 4.2-22"),
]


def provider(country: int) -> Table:
    """The A3 providers a country assigns, empty for a country azarashi has none of."""
    return Table(f"camf.a3_provider_identifier.country_{country}", None, a3_provider_identifier_map.get(country),
                 f"{DCX} Table 4.2-6", {0: "none"})


def instructions(library: int, country: int, version: int, code: int) -> list[tuple[Table, int]]:
    """The A11 instructions of the library A9 chooses, in the version A10 gives: each with its code in its own table.

    A code that says there is no instruction gives none.
    """
    tables = a11_library(library, country, version)
    if isinstance(tables, InternationalLibrary):
        found = list(zip(_international(tables), (code >> 5, code & 0x1F), strict=True))
        return [(table, n) for table, n in found if n != 0]
    if isinstance(tables, JapaneseLibrary):
        return [(_japanese(tables), code)] if code != 0 else []
    return [(Table("camf.a11_instruction_library", None, None, ""), code)]


def _international(library: InternationalLibrary) -> tuple[Table, Table]:
    def table(letter: str, texts: Mapping[int, str]) -> Table:
        return Table(f"camf.a11_instruction_library.international.list_{letter.lower()}", None,
                     {code: text for code, text in texts.items() if code != 0}, f"{CAMF} Annex C 11",
                     spell=lambda code: f"IC-{letter}-{code + 1:02}")
    return table("A", library.list_a), table("B", library.list_b)


def _japanese(library: JapaneseLibrary) -> Table:
    ja, en = ({code: text for code, text in texts.items() if code != 0} for texts in library)
    return Table(f"camf.a11_instruction_library.country_{JAPAN}", ja, en, f"{DCX} Tables 4.2-14 and 4.2-15")


def second_ellipse_instruction(version: int, code: int) -> dict[str, Any] | None:
    """The C10 instruction in the version A10 gives, None where C10 says there is none."""
    if version != READABLE_VERSION:
        return {"code": str(code), "state": UNRECOGNIZED}
    return None if code == 0 else TABLES["camf.c10_instruction_library_for_second_ellipse"].value(code)


TABLES: dict[str, Table] = {t.name: t for t in DCR_TABLES + CAMF_TABLES + DCX_TABLES}


def every_table() -> Iterator[Table]:
    """Every table of the named values, the providers and the instruction libraries that azarashi has among them."""
    yield from TABLES.values()
    for country in sorted(a3_provider_identifier_map):
        yield provider(country)
    for library in (a11_library(0, JAPAN, READABLE_VERSION), a11_library(1, JAPAN, READABLE_VERSION)):
        if isinstance(library, InternationalLibrary):
            yield from _international(library)
        elif library is not None:
            yield _japanese(library)


def code_tables() -> dict[str, Any]:
    """The catalogue as the code tables file gives it: for each code, what a record says beside it.

    A table whose codes are all exact numbers is not in it, because a record gives such a number without its code.
    """
    tables: dict[str, Any] = {}
    for table in every_table():
        exact = PROFILES[table.name][0] if table.name in PROFILES else ()
        values = [table.value(code) for code in table.codes if code not in exact]
        if values:
            tables[table.name] = {"source": table.source, "codes": {value.pop("code"): value for value in values}}
    return {"schema_version": SCHEMA_VERSION, "tables": tables}
