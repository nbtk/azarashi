"""The CAMF fields A1 to A18, for the decoder of whatever message carries them.

Where the 122 bits are in the message is the carrier's, so its decoder gives extract_camf().
"""
import datetime

from ...reports.camf import CAMF
from .geometry import centre_latitude, centre_longitude, refined_semi_axis, semi_axis
from ...definitions.camf.a10_library_version import READABLE_VERSION, a10_library_version
from ...definitions.camf.a11_library import InternationalLibrary, a11_library
from ...definitions.camf.a17_type_of_specific_settings import a17_type_of_specific_settings
from ...definitions.camf.a1_message_type import a1_message_type
from ...definitions.camf.a2_country_region_name import a2_country_region_name
from ...definitions.camf.a3_provider_identifier import a3_provider_identifier_map
from ...definitions.camf.a3_provider_identifier import a3_provider_identifier_undefined
from ...definitions.camf.a4_hazard_category_and_type import a4_hazard_category
from ...definitions.camf.a4_hazard_category_and_type import a4_hazard_definition
from ...definitions.camf.a4_hazard_category_and_type import a4_hazard_type
from ...definitions.camf.a5_severity import a5_severity
from ...definitions.camf.a6_hazard_onset_week import a6_hazard_onset_week
from ...definitions.camf.a8_hazard_duration import a8_hazard_duration
from ...definitions.camf.a9_type_of_library import a9_type_of_library
from ...definitions.camf.c7_shift_of_second_ellipse_centre import c7_shift_of_second_ellipse_centre_value
from ...definitions.camf.c8_homothetic_factor_of_second_ellipse import c8_homothetic_factor_of_second_ellipse_value
from ...definitions.camf.c9_bearing_angle_of_second_ellipse import c9_bearing_angle_of_second_ellipse_value
from ...definitions.camf.c10_instruction_library_for_second_ellipse import c10_instruction_library_for_second_ellipse
from ...definitions.camf.c10_instruction_library_for_second_ellipse import c10_instruction_library_for_second_ellipse_code
from ...definitions.camf.d_fields import D_FIELDS

_WEEKDAYS = ('MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY')

#: (name, bits) of the A fields, in the order they are sent
_A_FIELDS = (
    ('a1', 2), ('a2', 9), ('a3', 5), ('a4', 7), ('a5', 2), ('a6', 1), ('a7', 14), ('a8', 2), ('a9', 1),
    ('a10', 3), ('a11', 10), ('a12', 16), ('a13', 17), ('a14', 5), ('a15', 5), ('a16', 6), ('a17', 2), ('a18', 15),
)
_A18_START = 107

#: by the hazard (A4), the D fields that B4 has from the start of A18, one after another
_B4_FIELDS: dict[int, tuple[str, ...]] = {
    4: ('d32', 'd33'),  # biological hazard
    5: ('d31',),  # chemical hazard
    6: ('d34',),  # explosive hazard
    9: ('d30',),  # nuclear hazard
    10: ('d30',),  # nuclear power station accident
    11: ('d30',),  # radiological hazard
    15: ('d28',),  # air pollution
    16: ('d24',),  # contaminated drinking water
    18: ('d24',),  # marine pollution
    19: ('d27',),  # noise pollution
    21: ('d24',),  # river pollution
    23: ('d25',),  # UV radiation
    27: ('d23',),  # forest fire
    30: ('d23',),  # risk of fire
    32: ('d20',),  # ash fall
    33: ('d19',),  # avalanche risk
    36: ('d1', 'd2', 'd3', 'd4'),  # earthquake
    37: ('d21',),  # geomagnetic or solar storm
    43: ('d5',),  # tidal wave
    44: ('d5',),  # tsunami
    47: ('d8', 'd5'),  # wind, wave or storm surge
    51: ('d26', 'd35'),  # pandemic
    53: ('d26', 'd35'),  # risk of infection
    55: ('d29',),  # emergency number outage
    56: ('d29',),  # gas supply outage
    57: ('d29',),  # outage of IT system
    58: ('d29',),  # power outage
    60: ('d29',),  # telephone line outage
    63: ('d6',),  # cold wave
    64: ('d8', 'd9', 'd16', 'd11'),  # derecho
    65: ('d18',),  # drought
    68: ('d15',),  # flood
    69: ('d17', 'd13'),  # fog
    70: ('d12',),  # hail
    71: ('d6',),  # heat wave
    72: ('d16',),  # lightning
    74: ('d9', 'd13'),  # rainfall
    75: ('d13', 'd8'),  # snow storm or blizzard
    76: ('d14', 'd13'),  # snowfall
    77: ('d8', 'd9', 'd10', 'd16'),  # storm or thunderstorm
    79: ('d8', 'd9', 'd11'),  # tornado
    80: ('d7', 'd8', 'd9'),  # tropical cyclone (hurricane)
    81: ('d8', 'd6'),  # wind chill or frost
    82: ('d36', 'd8', 'd9'),  # tropical cyclone (typhoon)
    103: ('d22',),  # terrorism
}


def _hazard_centre_offset(code: int) -> float:
    """Degrees from the centre of the main ellipse. The codes skip 0, which would be no offset."""
    return -10 + 20 / 0x80 * (code if code <= 63 else code + 1)


class AlertDecoder:
    """Sets the fields of an alert as attributes of the decoder, which passes them to its report.

    The order in which they are set is their order in get_params(), and that of the C and D fields in the text.
    """

    def extract_camf(self, position: int, size: int) -> int:
        """size bits from a position in the 122 bits of the CAMF, counted from 0."""
        raise NotImplementedError

    def _extract_a18(self, position: int, size: int) -> int:
        return self.extract_camf(_A18_START + position, size)

    def extract_a_fields(self, camf: CAMF) -> None:
        position = 0
        for name, size in _A_FIELDS:
            setattr(camf, name, self.extract_camf(position, size))
            position += size

    def decode_a1_to_a11(self, camf: CAMF, received: datetime.datetime) -> None:
        self.a1_message_type = a1_message_type[camf.a1]
        self.a2_country_region_name = a2_country_region_name[camf.a2]
        self.a3_provider_identifier = (
            a3_provider_identifier_map.get(
                camf.a2,
                a3_provider_identifier_undefined))[camf.a3]
        self.a4_hazard_category = a4_hazard_category[camf.a4]
        self.a4_hazard_type = a4_hazard_type[camf.a4]
        self.a4_hazard_definition = a4_hazard_definition[camf.a4]
        self.a5_severity = a5_severity[camf.a5]
        self._decode_onset(camf, received)
        self.a8_hazard_duration = a8_hazard_duration[camf.a8]
        self._decode_instruction(camf)

    def _decode_onset(self, camf: CAMF, received: datetime.datetime) -> None:
        self.a6_hazard_onset_week = a6_hazard_onset_week[camf.a6]
        onset = None
        # A7 is the minute of the week, counted from 1 at Monday 00:00 UTC
        if camf.a7 == 0:
            self.a7_hazard_onset_time_of_week = 'NOT USED'
        elif camf.a7 > 7 * 24 * 60:
            self.a7_hazard_onset_time_of_week = 'RESERVED (Code: %d)' % camf.a7
        else:
            # the week (Monday 00:00 to Sunday 23:59 UTC) is the one in which the message was received
            today = received.astimezone(datetime.UTC).replace(hour=0, minute=0, second=0, microsecond=0)
            onset = today + datetime.timedelta(weeks=camf.a6, days=-today.weekday(), minutes=camf.a7 - 1)
            # hours are written 00-11 with AM/PM as in the spec, and in English whatever the locale
            self.a7_hazard_onset_time_of_week = '%s - %02d:%02d %s' % (
                _WEEKDAYS[onset.weekday()], onset.hour % 12, onset.minute, 'AM' if onset.hour < 12 else 'PM')
        self.a6a7_hazard_onset_datetime = onset

    def _decode_instruction(self, camf: CAMF) -> None:
        self.a9_type_of_library = a9_type_of_library[camf.a9]
        self.a10_library_version = a10_library_version[camf.a10]
        library = a11_library(camf.a9, camf.a2, camf.a10)
        if isinstance(library, InternationalLibrary):
            # bits 1-5 are List A, bits 6-10 are List B
            list_a, list_b = camf.a11 >> 5, camf.a11 & 0x1f
            self.a11_international_library_a_code = library.list_a_codes[list_a]
            self.a11_international_library_a = library.list_a[list_a]
            self.a11_international_library_b_code = library.list_b_codes[list_b]
            self.a11_international_library_b = library.list_b[list_b]
            self.a11_international_library_code = '; '.join((self.a11_international_library_a_code,
                                                           self.a11_international_library_b_code))
            self.a11_international_library = ' '.join(text for text in (self.a11_international_library_a,
                                                                       self.a11_international_library_b) if text)
        elif library is not None:
            self.a11_japanese_library = library.en[camf.a11]
            self.a11_japanese_library_ja = library.ja[camf.a11]

    def decode_a12_to_a16(self, camf: CAMF) -> None:
        self.a12_ellipse_centre_latitude = round(centre_latitude(camf.a12), 6)
        self.a13_ellipse_centre_longitude = round(centre_longitude(camf.a13), 6)
        self.a14_ellipse_semi_major_axis = round(semi_axis(camf.a14), 3)
        self.a15_ellipse_semi_minor_axis = round(semi_axis(camf.a15), 3)
        self.a16_ellipse_azimuth = round(-90 + 180 / 0x40 * camf.a16, 5)

    def decode_a17_to_a18(self, camf: CAMF, *, has_ellipse: bool) -> None:
        if camf.a17 in (0, 1) and not has_ellipse:  # these say more about the main ellipse
            return
        self.a17_type_of_specific_settings = a17_type_of_specific_settings[camf.a17]
        if camf.a17 == 0:
            self._decode_b1(camf)
        elif camf.a17 == 1:
            self._decode_b2(camf)
        elif camf.a17 == 2:
            self._decode_b3(camf)
        else:
            self._decode_b4(camf)

    def _decode_b1(self, camf: CAMF) -> None:
        """Improved resolution of the main ellipse."""
        camf.c1 = self._extract_a18(0, 3)
        camf.c2 = self._extract_a18(3, 3)
        camf.c3 = self._extract_a18(6, 3)
        camf.c4 = self._extract_a18(9, 3)
        self.c1_refined_latitude_of_centre_of_main_ellipse = round(centre_latitude(camf.a12 + camf.c1 / 8), 6)
        self.c2_refined_longitude_of_centre_of_main_ellipse = round(centre_longitude(camf.a13 + camf.c2 / 8), 6)
        self.c3_refined_length_of_semi_major_axis = refined_semi_axis(camf.a14, camf.c3)
        self.c4_refined_length_of_semi_minor_axis = refined_semi_axis(camf.a15, camf.c4)

    def _decode_b2(self, camf: CAMF) -> None:
        """Position of the centre of the hazard."""
        camf.c5 = self._extract_a18(0, 7)
        camf.c6 = self._extract_a18(7, 7)
        self.c5_latitude_of_centre_of_hazard = round(centre_latitude(camf.a12) + _hazard_centre_offset(camf.c5), 6)
        self.c6_longitude_of_centre_of_hazard = round(centre_longitude(camf.a13) + _hazard_centre_offset(camf.c6), 6)

    def _decode_b3(self, camf: CAMF) -> None:
        """Definition of the second ellipse."""
        camf.c7 = self._extract_a18(0, 2)
        camf.c8 = self._extract_a18(2, 3)
        camf.c9 = self._extract_a18(5, 5)
        camf.c10 = self._extract_a18(10, 5)
        self.c7_shift_of_second_ellipse_centre = c7_shift_of_second_ellipse_centre_value[camf.c7]
        self.c8_homothetic_factor_of_second_ellipse = c8_homothetic_factor_of_second_ellipse_value[camf.c8]
        self.c9_bearing_angle_of_second_ellipse = c9_bearing_angle_of_second_ellipse_value[camf.c9]
        if camf.a10 == READABLE_VERSION:
            self.c10_instruction_library_for_second_ellipse_code = \
                c10_instruction_library_for_second_ellipse_code[camf.c10]
            self.c10_instruction_library_for_second_ellipse = \
                c10_instruction_library_for_second_ellipse[camf.c10]

    def _decode_b4(self, camf: CAMF) -> None:
        """Details of the hazard."""
        position = 0
        for field in _B4_FIELDS.get(camf.a4, ()):
            attribute, size, table = D_FIELDS[field]
            code = self._extract_a18(position, size)
            setattr(camf, field, code)
            setattr(self, attribute, table[code])
            position += size
