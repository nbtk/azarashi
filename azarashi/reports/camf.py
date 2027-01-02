"""The fields of a CAMF alert, whichever system sent it: QZSS in a DCX message, or Galileo in an EWSS one."""
import re
from datetime import datetime
from typing import Any

from .base import Base, as_utc
from ..definitions.camf.action import action_of


def set_fields(report: Base, fields: dict[str, Any]) -> None:
    """Give a report the fields its decoder set, but for those its constructor has set already."""
    for key, value in fields.items():
        if key not in report.__dict__:
            report.__dict__[key] = as_utc(value) if isinstance(value, datetime) else value


def texts_of(text: str, english: str) -> dict[str, str]:
    """The text in each language: of the whole text, and of the one without the lines in Japanese."""
    return {'en': english} if text == english else {'ja': text, 'en': english}


def test_line(is_test: bool) -> str:
    """The line that begins the text of a test."""
    return '*** This is a test message ***\n' if is_test else ''


class CAMF:
    """The fields every CAMF message has, as transmitted.

    The C and D fields are None unless the specific settings (A17) and the hazard (A4) carry them.
    """
    a1: int
    a2: int
    a3: int
    a4: int
    a5: int
    a6: int
    a7: int
    a8: int
    a9: int
    a10: int
    a11: int
    a12: int
    a13: int
    a14: int
    a15: int
    a16: int
    a17: int
    a18: int
    c1: int | None = None
    c2: int | None = None
    c3: int | None = None
    c4: int | None = None
    c5: int | None = None
    c6: int | None = None
    c7: int | None = None
    c8: int | None = None
    c9: int | None = None
    c10: int | None = None
    d1: int | None = None
    d2: int | None = None
    d3: int | None = None
    d4: int | None = None
    d5: int | None = None
    d6: int | None = None
    d7: int | None = None
    d8: int | None = None
    d9: int | None = None
    d10: int | None = None
    d11: int | None = None
    d12: int | None = None
    d13: int | None = None
    d14: int | None = None
    d15: int | None = None
    d16: int | None = None
    d17: int | None = None
    d18: int | None = None
    d19: int | None = None
    d20: int | None = None
    d21: int | None = None
    d22: int | None = None
    d23: int | None = None
    d24: int | None = None
    d25: int | None = None
    d26: int | None = None
    d27: int | None = None
    d28: int | None = None
    d29: int | None = None
    d30: int | None = None
    d31: int | None = None
    d32: int | None = None
    d33: int | None = None
    d34: int | None = None
    d35: int | None = None
    d36: int | None = None

    def __eq__(self, other: object) -> bool:
        return type(self) is type(other) and self.__dict__ == other.__dict__

    def __hash__(self) -> int:
        return hash(frozenset(self.__dict__.items()))

    def __str__(self) -> str:
        return str(self.__dict__)

    def __repr__(self) -> str:
        return f'{type(self).__name__}({", ".join(f"{k}={v}" for k, v in self.__dict__.items())})'

    def get_params(self) -> dict[str, int]:
        return dict(self.__dict__)

    def action(self, *, is_j_alert: bool = False) -> str:
        return action_of(self.a1, self.a2, self.a4, self.a9, self.a10, self.a11, is_j_alert=is_j_alert)


class AlertFields:
    """The fields of an alert, and the lines of text they make.

    A field with None as its default is set only when the message carries it.
    """
    a1_message_type: str
    a2_country_region_name: str
    a3_provider_identifier: str
    a4_hazard_category: str
    a4_hazard_type: str
    a4_hazard_definition: str
    a5_severity: str
    a6_hazard_onset_week: str
    a7_hazard_onset_time_of_week: str
    a6a7_hazard_onset_datetime: datetime | None
    a8_hazard_duration: str
    a9_type_of_library: str
    a10_library_version: str

    a11_international_library_code: str | None = None
    a11_international_library: str | None = None
    a11_international_library_a_code: str | None = None
    a11_international_library_a: str | None = None
    a11_international_library_b_code: str | None = None
    a11_international_library_b: str | None = None
    a11_japanese_library: str | None = None
    a11_japanese_library_ja: str | None = None
    a12_ellipse_centre_latitude: float | None = None
    a13_ellipse_centre_longitude: float | None = None
    a14_ellipse_semi_major_axis: float | None = None
    a15_ellipse_semi_minor_axis: float | None = None
    a16_ellipse_azimuth: float | None = None
    a17_type_of_specific_settings: str | None = None
    c1_refined_latitude_of_centre_of_main_ellipse: float | None = None
    c2_refined_longitude_of_centre_of_main_ellipse: float | None = None
    c3_refined_length_of_semi_major_axis: float | None = None
    c4_refined_length_of_semi_minor_axis: float | None = None
    c5_latitude_of_centre_of_hazard: float | None = None
    c6_longitude_of_centre_of_hazard: float | None = None
    c7_shift_of_second_ellipse_centre: int | None = None
    c8_homothetic_factor_of_second_ellipse: float | None = None
    c9_bearing_angle_of_second_ellipse: float | None = None
    c10_instruction_library_for_second_ellipse_code: str | None = None
    c10_instruction_library_for_second_ellipse: str | None = None
    d1_magnitude_on_richter_scale: str | None = None
    d2_seismic_coefficient: str | None = None
    d3_azimuth_from_centre_of_main_ellipse_to_epicentre: float | None = None
    d4_vector_length_between_centre_of_main_ellipse_and_epicentre: float | None = None
    d5_wave_height: str | None = None
    d6_temperature_range: str | None = None
    d7_hurricane_category: str | None = None
    d8_wind_speed: str | None = None
    d9_rainfall_amounts: str | None = None
    d10_damage_category: str | None = None
    d11_tornado_probability: str | None = None
    d12_hail_scale: str | None = None
    d13_visibility: str | None = None
    d14_snow_depth: str | None = None
    d15_flood_severity: str | None = None
    d16_lightning_intensity: str | None = None
    d17_fog_level: str | None = None
    d18_drought_level: str | None = None
    d19_avalanche_warning_level: str | None = None
    d20_ash_fall_amount_and_impact: str | None = None
    d21_geomagnetic_scale: str | None = None
    d22_terrorism_threat_level: str | None = None
    d23_fire_risk_level: str | None = None
    d24_water_quality: str | None = None
    d25_uv_index: str | None = None
    d26_number_of_cases_per_100000_inhabitants: str | None = None
    d27_noise_range: str | None = None
    d28_air_quality_index: str | None = None
    d29_outage_estimated_duration: str | None = None
    d30_nuclear_event_scale: str | None = None
    d31_chemical_hazard_type: str | None = None
    d32_biohazard_level: str | None = None
    d33_biohazard_type: str | None = None
    d34_explosive_hazard_type: str | None = None
    d35_infection_type: str | None = None
    d36_typhoon_category: str | None = None

    def get_hazard_onset_str(self) -> str | None:
        onset = self.a6a7_hazard_onset_datetime
        return None if onset is None else onset.isoformat().replace('+00:00', 'Z')

    def _text_of_a1_to_a11(self, camf: CAMF, japanese: bool) -> str:
        text = (f"A1 - Message type: {self.a1_message_type}\n"
                f"A2 - Country/region name: {self.a2_country_region_name}\n"
                f"A3 - Provider identifier: {self.a3_provider_identifier}\n"
                f"A4 - Hazard category and type: {self.a4_hazard_category} - {self.a4_hazard_type}\n"
                f"A4 - Hazard definition: {self.a4_hazard_definition}\n"
                f"A5 - Severity: {self.a5_severity}\n"
                f"A6A7 - Hazard onset: {self.get_hazard_onset_str()}\n"
                f"A8 - Hazard duration: {self.a8_hazard_duration}\n")
        # the user is told when the instruction is of a library that azarashi does not have
        if self.a11_international_library_code is None and self.a11_japanese_library is None:
            text += ("A11 - Instruction: Unsupported library "
                     f"(A9: {camf.a9}, A10: {camf.a10}, A11: {camf.a11})\n")
        if self.a11_international_library_code:
            text += f"A11 - Instruction code: {self.a11_international_library_code}\n"
        if self.a11_international_library:
            text += f"A11 - Instruction: {self.a11_international_library}\n"
        if self.a11_japanese_library:
            text += f"A11 - Instruction: {self.a11_japanese_library}\n"
        if japanese and self.a11_japanese_library_ja:
            text += f"A11 - Instruction (ja): {self.a11_japanese_library_ja}\n"
        return text

    def _text_of_a12_to_a16(self) -> str:
        return (f"A12 - Ellipse centre latitude: {self.a12_ellipse_centre_latitude}\n"
                f"A13 - Ellipse centre longitude: {self.a13_ellipse_centre_longitude}\n"
                f"A14 - Ellipse semi - major axis: {self.a14_ellipse_semi_major_axis}\n"
                f"A15 - Ellipse semi - minor axis: {self.a15_ellipse_semi_minor_axis}\n"
                f"A16 - Ellipse azimuth: {self.a16_ellipse_azimuth}\n")

    def _text_of_a17_to_a18(self, camf: CAMF) -> str:
        """The specific settings, and the C and D fields they carry, in the order they were set."""
        if self.a17_type_of_specific_settings is None:
            return ''
        text = f"A17 - Type of specific settings: {self.a17_type_of_specific_settings}\n"
        for name, value in self.__dict__.items():
            if re.match(r'[cd]\d+_', name):
                ident, title = name.split('_', 1)
                text += f"{ident.upper()} - {title.replace('_', ' ').capitalize()}: {value}\n"
        if camf.c10 is not None and self.c10_instruction_library_for_second_ellipse_code is None:
            text += ("C10 - Instruction library for second ellipse: Unsupported library "
                     f"(A10: {camf.a10}, C10: {camf.c10})\n")
        return text
