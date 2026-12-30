import datetime

from ...reports import dcx
from .base import ContextDecoder
from .context import Message
from ..camf.geometry import semi_axis, centre_latitude, centre_longitude
from ...definitions.camf.a10_library_version import READABLE_VERSION, a10_library_version
from ...definitions.camf.a11_library import a11_library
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
from ...definitions.camf.d_fields import d1_magnitude_on_richter_scale
from ...definitions.camf.d_fields import d2_seismic_coefficient
from ...definitions.camf.d_fields import d3_azimuth_from_centre_of_main_ellipse_to_epicentre_value
from ...definitions.camf.d_fields import d4_vector_length_between_centre_of_main_ellipse_and_epicentre_value
from ...definitions.camf.d_fields import d5_wave_height
from ...definitions.camf.d_fields import d6_temperature_range
from ...definitions.camf.d_fields import d7_hurricane_category
from ...definitions.camf.d_fields import d8_wind_speed
from ...definitions.camf.d_fields import d9_rainfall_amounts
from ...definitions.camf.d_fields import d10_damage_category
from ...definitions.camf.d_fields import d11_tornado_probability
from ...definitions.camf.d_fields import d12_hail_scale
from ...definitions.camf.d_fields import d13_visibility
from ...definitions.camf.d_fields import d14_snow_depth
from ...definitions.camf.d_fields import d15_flood_severity
from ...definitions.camf.d_fields import d16_lightning_intensity
from ...definitions.camf.d_fields import d17_fog_level
from ...definitions.camf.d_fields import d18_drought_level
from ...definitions.camf.d_fields import d19_avalanche_warning_level
from ...definitions.camf.d_fields import d20_ash_fall_amount_and_impact
from ...definitions.camf.d_fields import d21_geomagnetic_scale
from ...definitions.camf.d_fields import d22_terrorism_threat_level
from ...definitions.camf.d_fields import d23_fire_risk_level
from ...definitions.camf.d_fields import d24_water_quality
from ...definitions.camf.d_fields import d25_uv_index
from ...definitions.camf.d_fields import d26_number_of_cases_per_100000_inhabitants
from ...definitions.camf.d_fields import d27_noise_range
from ...definitions.camf.d_fields import d28_air_quality_index
from ...definitions.camf.d_fields import d29_outage_estimated_duration
from ...definitions.camf.d_fields import d30_nuclear_event_scale
from ...definitions.camf.d_fields import d31_chemical_hazard_type
from ...definitions.camf.d_fields import d32_biohazard_level
from ...definitions.camf.d_fields import d33_biohazard_type
from ...definitions.camf.d_fields import d34_explosive_hazard_type
from ...definitions.camf.d_fields import d35_infection_type
from ...definitions.camf.d_fields import d36_typhoon_category
from ...definitions.qzss.dcx.ex1_target_area_code import ex1_target_area_code_en
from ...definitions.qzss.dcx.ex1_target_area_code import ex1_target_area_code_ja
from ...definitions.qzss.dcx.ex2_evacuate_direction_type import ex2_evacuate_direction_type
from ...definitions.qzss.dcx.ex9_target_area_code import EX9_PREFECTURE_BITS
from ...definitions.qzss.dcx.ex9_target_area_code import ex9_target_area_code_en
from ...definitions.qzss.dcx.ex9_target_area_code import ex9_target_area_code_ja
from ...definitions.qzss.dcx.message_type import MessageType
from ...definitions.qzss.dcx.message_type import message_type

_WEEKDAYS = ('MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY')


# Fields that must all be zero for a message to be classified as a NULL message.
# (A2 country code is excluded: it stays "Japan" even in NULL messages.)
_NULL_MSG_FIELDS = (
    'a1', 'a3', 'a4', 'a5', 'a6', 'a7', 'a8', 'a9', 'a10', 'a11',
    'a12', 'a13', 'a14', 'a15', 'a16', 'a17', 'a18',
    'ex1', 'ex2', 'ex3', 'ex4', 'ex5', 'ex6', 'ex7', 'vn',
)


class Decoder(ContextDecoder[Message]):
    def decode(self) -> dcx.Base:
        self.camf = camf = dcx.CAMF()
        self._extract_camf_fields(camf)
        self._decode_satellite_designation(camf)

        dcx_message_type = self._detect_message_type(camf)
        self.dcx_message_type = message_type[dcx_message_type]
        self._set_field_flags(dcx_message_type, camf)
        if dcx_message_type == MessageType.NULL_MSG:
            return dcx.NullMsg(**self.get_params())

        self._decode_a1_to_a11(camf)
        if self.ignore_a12_to_a16 is False:
            self._decode_a12_to_a16(camf)
        if self.ignore_a17_to_a18 is False:
            self._decode_a17_to_a18(camf)
        if self.ignore_ex1 is False:
            self._decode_ex1(camf)
        if self.ignore_ex2_to_ex7 is False:
            self._decode_ex2_to_ex7(camf)
        if self.ignore_ex8_to_ex9 is False:
            self._decode_ex8_to_ex9(camf)

        self.dcx_version = camf.vn
        return self._build_report(dcx_message_type)

    def _extract_camf_fields(self, camf: dcx.CAMF) -> None:
        camf.sdmt = self.extract_field(14, 1)
        camf.sdm = self.extract_field(15, 9)
        camf.a1 = self.extract_field(24, 2)
        camf.a2 = self.extract_field(26, 9)
        camf.a3 = self.extract_field(35, 5)
        camf.a4 = self.extract_field(40, 7)
        camf.a5 = self.extract_field(47, 2)
        camf.a6 = self.extract_field(49, 1)
        camf.a7 = self.extract_field(50, 14)
        camf.a8 = self.extract_field(64, 2)
        camf.a9 = self.extract_field(66, 1)
        camf.a10 = self.extract_field(67, 3)
        camf.a11 = self.extract_field(70, 10)
        camf.a12 = self.extract_field(80, 16)
        camf.a13 = self.extract_field(96, 17)
        camf.a14 = self.extract_field(113, 5)
        camf.a15 = self.extract_field(118, 5)
        camf.a16 = self.extract_field(123, 6)
        camf.a17 = self.extract_field(129, 2)
        camf.a18 = self.extract_field(131, 15)
        camf.ex1 = self.extract_field(146, 16)
        camf.ex2 = self.extract_field(162, 1)
        camf.ex3 = self.extract_field(163, 17)
        camf.ex4 = self.extract_field(180, 17)
        camf.ex5 = self.extract_field(197, 5)
        camf.ex6 = self.extract_field(202, 5)
        camf.ex7 = self.extract_field(207, 7)
        camf.ex8 = self.extract_field(146, 1)
        camf.ex9 = self.extract_field(147, 64)
        camf.ex10 = self.extract_field(211, 3)
        camf.vn = self.extract_field(214, 6)

    def _decode_satellite_designation(self, camf: dcx.CAMF) -> None:
        if camf.sdmt == 0:
            self.satellite_designation_mask_type = 'MT44 is for Japan or for use outside Japan'
            sd_list = ['For Japan', 'For use outside Japan']
        else:  # sdmt should be 1.
            self.satellite_designation_mask_type = 'MT44 transmission status'
            sd_list = ['Transmission stopped', 'Transmission in progress']

        # Bit1, the most significant bit, is for the first satellite (PRN183)
        self.satellite_designation_mask: list[str] = [sd_list[camf.sdm >> (8 - i) & 1] for i in range(9)]

    def _detect_message_type(self, camf: dcx.CAMF) -> MessageType:
        if all(getattr(camf, field) == 0 for field in _NULL_MSG_FIELDS):
            return MessageType.NULL_MSG
        elif camf.a2 == 111:  # japan
            if camf.a3 == 1:  # fmmc
                return MessageType.L_ALERT
            elif camf.a3 == 2 or camf.a3 == 3:  # fdma or related ministries
                return MessageType.J_ALERT
            elif camf.a3 == 4:  # information from local government
                return MessageType.LOCAL_GOV
            else:
                return MessageType.UNKNOWN
        else:  # outside japan
            return MessageType.OUTSIDE_JAPAN

    def _set_field_flags(self, dcx_message_type: MessageType, camf: dcx.CAMF) -> None:
        # setting flags to ignore fields
        self.ignore_a12_to_a16 = False
        self.ignore_a17_to_a18 = False
        self.ignore_ex1 = False
        self.ignore_ex2_to_ex7 = False
        self.ignore_ex8_to_ex9 = False
        if dcx_message_type == MessageType.OUTSIDE_JAPAN:
            self.ignore_ex1 = True
            self.ignore_ex2_to_ex7 = True
            self.ignore_ex8_to_ex9 = True
        elif dcx_message_type == MessageType.L_ALERT:
            if camf.a12 == camf.a13 == camf.a14 == camf.a15 == camf.a16 == 0:
                self.ignore_a12_to_a16 = True
            else:
                self.ignore_ex1 = True
            self.ignore_ex2_to_ex7 = True
            self.ignore_ex8_to_ex9 = True
        elif dcx_message_type == MessageType.J_ALERT:
            self.ignore_a12_to_a16 = True
            self.ignore_a17_to_a18 = True
            self.ignore_ex1 = True
            self.ignore_ex2_to_ex7 = True
        elif dcx_message_type == MessageType.LOCAL_GOV:
            if camf.ex3 == camf.ex4 == camf.ex5 == camf.ex6 == camf.ex7 == 0:
                self.ignore_ex2_to_ex7 = True
            self.ignore_ex8_to_ex9 = True
        elif dcx_message_type == MessageType.NULL_MSG:
            self.ignore_a12_to_a16 = True
            self.ignore_a17_to_a18 = True
            self.ignore_ex1 = True
            self.ignore_ex2_to_ex7 = True
            self.ignore_ex8_to_ex9 = True
        else:  # has to be an unknown message
            self.ignore_ex1 = True
            self.ignore_ex2_to_ex7 = True
            self.ignore_ex8_to_ex9 = True

    def _decode_a1_to_a11(self, camf: dcx.CAMF) -> None:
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
        self.a6_hazard_onset_week = a6_hazard_onset_week[camf.a6]
        # the week (Monday 00:00 to Sunday 23:59 UTC) is the one in which the message was received
        today = self.context.timestamp.astimezone(datetime.UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        hazard_onset = today + datetime.timedelta(weeks=camf.a6, days=-today.weekday(), minutes=camf.a7 - 1)
        if 1 <= camf.a7 <= 10080:
            # hours are written 00-11 with AM/PM as in the spec, and in English whatever the locale
            self.a7_hazard_onset_time_of_week = '%s - %02d:%02d %s' % (_WEEKDAYS[hazard_onset.weekday()],
                                                                     hazard_onset.hour % 12,
                                                                     hazard_onset.minute,
                                                                     'AM' if hazard_onset.hour < 12 else 'PM')
            self.a6a7_hazard_onset_datetime: datetime.datetime | None = hazard_onset
        elif camf.a7 == 0:
            self.a7_hazard_onset_time_of_week = 'NOT USED'
            self.a6a7_hazard_onset_datetime = None
        else:
            self.a7_hazard_onset_time_of_week = 'RESERVED (Code: %d)' % camf.a7
            self.a6a7_hazard_onset_datetime = None
        self.a8_hazard_duration = a8_hazard_duration[camf.a8]
        self.a9_type_of_library = a9_type_of_library[camf.a9]
        self.a10_library_version = a10_library_version[camf.a10]
        library = a11_library(camf.a9, camf.a2, camf.a10)
        if (library.name == 'international' and library.en is not None and library.identifier is not None
                and library.en_b is not None and library.identifier_b is not None):
            # DCX-004 Table 4.2-16: bits 1-5 are List A, bits 6-10 are List B.
            list_a, list_b = camf.a11 >> 5, camf.a11 & 0x1f
            self.a11_international_library_a_code = library.identifier[list_a]
            self.a11_international_library_a = library.en[list_a]
            self.a11_international_library_b_code = library.identifier_b[list_b]
            self.a11_international_library_b = library.en_b[list_b]
            self.a11_international_library_code = '; '.join((self.a11_international_library_a_code,
                                                           self.a11_international_library_b_code))
            self.a11_international_library = ' '.join(text for text in (self.a11_international_library_a,
                                                                       self.a11_international_library_b) if text)
        elif library.name == 'japanese' and library.en is not None and library.ja is not None:
            self.a11_japanese_library = library.en[camf.a11]
            self.a11_japanese_library_ja = library.ja[camf.a11]

    def _decode_a12_to_a16(self, camf: dcx.CAMF) -> None:
        self.a12_ellipse_centre_latitude = round(centre_latitude(camf.a12), 6)
        self.a13_ellipse_centre_longitude = round(centre_longitude(camf.a13), 6)
        self.a14_ellipse_semi_major_axis = round(semi_axis(camf.a14), 3)
        self.a15_ellipse_semi_minor_axis = round(semi_axis(camf.a15), 3)
        self.a16_ellipse_azimuth = round(-90 + 180 / 0x40 * camf.a16, 5)

    def _decode_a17_to_a18(self, camf: dcx.CAMF) -> None:
        if camf.a17 == 0 and self.ignore_a12_to_a16 is False:  # B1 – improved resolution of main ellipse
            self.a17_type_of_specific_settings = \
                a17_type_of_specific_settings[camf.a17]
            camf.c1 = self.extract_field(131, 3)
            camf.c2 = self.extract_field(134, 3)
            camf.c3 = self.extract_field(137, 3)
            camf.c4 = self.extract_field(140, 3)
            self.c1_refined_latitude_of_centre_of_main_ellipse = round(
                centre_latitude(camf.a12) + (180 / 0xFFFF) / 8 * camf.c1, 6
            )
            self.c2_refined_longitude_of_centre_of_main_ellipse = round(
                centre_longitude(camf.a13) + (360 / 0x1FFFF) / 8 * camf.c2, 6  # an eighth of the A13 longitude step
            )
            major = semi_axis(camf.a14)
            delta = major if camf.a14 == 0 else major - semi_axis(camf.a14 - 1)
            self.c3_refined_length_of_semi_major_axis = round(major - delta * camf.c3 / 8, 3)
            minor = semi_axis(camf.a15)
            delta = minor if camf.a15 == 0 else minor - semi_axis(camf.a15 - 1)
            self.c4_refined_length_of_semi_minor_axis = round(minor - delta * camf.c4 / 8, 3)
        elif camf.a17 == 1 and self.ignore_a12_to_a16 is False:  # B2 – position of centre of hazard
            self.a17_type_of_specific_settings = \
                a17_type_of_specific_settings[camf.a17]
            camf.c5 = self.extract_field(131, 7)
            camf.c6 = self.extract_field(138, 7)
            if camf.c5 <= 63:
                delta = -10 + 20 / 0x80 * camf.c5
            else:
                delta = -10 + 20 / 0x80 * (camf.c5 + 1)
            self.c5_latitude_of_centre_of_hazard = round(centre_latitude(camf.a12) + delta, 6)
            if camf.c6 <= 63:
                delta = -10 + 20 / 0x80 * camf.c6
            else:
                delta = -10 + 20 / 0x80 * (camf.c6 + 1)
            self.c6_longitude_of_centre_of_hazard = round(centre_longitude(camf.a13) + delta, 6)
        elif camf.a17 == 2:  # B3 – second ellipse definition
            self.a17_type_of_specific_settings = \
                a17_type_of_specific_settings[camf.a17]
            camf.c7 = self.extract_field(131, 2)
            camf.c8 = self.extract_field(133, 3)
            camf.c9 = self.extract_field(136, 5)
            camf.c10 = self.extract_field(141, 5)
            self.c7_shift_of_second_ellipse_centre = c7_shift_of_second_ellipse_centre_value[camf.c7]
            self.c8_homothetic_factor_of_second_ellipse = c8_homothetic_factor_of_second_ellipse_value[camf.c8]
            self.c9_bearing_angle_of_second_ellipse = c9_bearing_angle_of_second_ellipse_value[camf.c9]
            if camf.a10 == READABLE_VERSION:
                self.c10_instruction_library_for_second_ellipse_code = \
                    c10_instruction_library_for_second_ellipse_code[camf.c10]
                self.c10_instruction_library_for_second_ellipse = \
                    c10_instruction_library_for_second_ellipse[camf.c10]
        elif camf.a17 == 3:  # B4 – quantitative and detailed information related to hazard category and type
            self.a17_type_of_specific_settings = \
                a17_type_of_specific_settings[camf.a17]
            self._decode_b4(camf)

    def _decode_b4(self, camf: dcx.CAMF) -> None:
        if camf.a4 == 36:  # earthquake
            camf.d1 = self.extract_field(131, 4)
            camf.d2 = self.extract_field(135, 3)
            camf.d3 = self.extract_field(138, 4)
            camf.d4 = self.extract_field(142, 4)
            self.d1_magnitude_on_richter_scale = d1_magnitude_on_richter_scale[camf.d1]
            self.d2_seismic_coefficient = d2_seismic_coefficient[camf.d2]
            self.d3_azimuth_from_centre_of_main_ellipse_to_epicentre = \
                d3_azimuth_from_centre_of_main_ellipse_to_epicentre_value[camf.d3]
            self.d4_vector_length_between_centre_of_main_ellipse_and_epicentre = \
                d4_vector_length_between_centre_of_main_ellipse_and_epicentre_value[camf.d4]
        elif camf.a4 == 44 or camf.a4 == 43:  # tsunami or tidal wave
            camf.d5 = self.extract_field(131, 3)
            self.d5_wave_height = d5_wave_height[camf.d5]
        elif camf.a4 == 63 or camf.a4 == 71:  # cold wave or heat wave
            camf.d6 = self.extract_field(131, 4)
            self.d6_temperature_range = d6_temperature_range[camf.d6]
        elif camf.a4 == 80:  # tropical cyclone (hurricane)
            camf.d7 = self.extract_field(131, 3)
            camf.d8 = self.extract_field(134, 4)
            camf.d9 = self.extract_field(138, 3)
            self.d7_hurricane_category = d7_hurricane_category[camf.d7]
            self.d8_wind_speed = d8_wind_speed[camf.d8]
            self.d9_rainfall_amounts = d9_rainfall_amounts[camf.d9]
        elif camf.a4 == 82:  # tropical cyclone (typhoon)
            camf.d36 = self.extract_field(131, 3)
            camf.d8 = self.extract_field(134, 4)
            camf.d9 = self.extract_field(138, 3)
            self.d36_typhoon_category = d36_typhoon_category[camf.d36]
            self.d8_wind_speed = d8_wind_speed[camf.d8]
            self.d9_rainfall_amounts = d9_rainfall_amounts[camf.d9]
        elif camf.a4 == 79:  # tornado
            camf.d8 = self.extract_field(131, 4)
            camf.d9 = self.extract_field(135, 3)
            camf.d11 = self.extract_field(138, 3)
            self.d8_wind_speed = d8_wind_speed[camf.d8]
            self.d9_rainfall_amounts = d9_rainfall_amounts[camf.d9]
            self.d11_tornado_probability = d11_tornado_probability[camf.d11]
        elif camf.a4 == 77:  # storm or thunderstorm
            camf.d8 = self.extract_field(131, 4)
            camf.d9 = self.extract_field(135, 3)
            camf.d10 = self.extract_field(138, 3)
            camf.d16 = self.extract_field(141, 3)
            self.d8_wind_speed = d8_wind_speed[camf.d8]
            self.d9_rainfall_amounts = d9_rainfall_amounts[camf.d9]
            self.d10_damage_category = d10_damage_category[camf.d10]
            self.d16_lightning_intensity = d16_lightning_intensity[camf.d16]
        elif camf.a4 == 70:  # hail
            camf.d12 = self.extract_field(131, 4)
            self.d12_hail_scale = d12_hail_scale[camf.d12]
        elif camf.a4 == 74:  # rainfall
            camf.d9 = self.extract_field(131, 3)
            camf.d13 = self.extract_field(134, 4)
            self.d9_rainfall_amounts = d9_rainfall_amounts[camf.d9]
            self.d13_visibility = d13_visibility[camf.d13]
        elif camf.a4 == 76:  # snowfall
            camf.d14 = self.extract_field(131, 5)
            camf.d13 = self.extract_field(136, 4)
            self.d14_snow_depth = d14_snow_depth[camf.d14]
            self.d13_visibility = d13_visibility[camf.d13]
        elif camf.a4 == 68:  # flood
            camf.d15 = self.extract_field(131, 2)
            self.d15_flood_severity = d15_flood_severity[camf.d15]
        elif camf.a4 == 72:  # lightning
            camf.d16 = self.extract_field(131, 3)
            self.d16_lightning_intensity = d16_lightning_intensity[camf.d16]
        elif camf.a4 == 81:  # wind chill / frost
            camf.d8 = self.extract_field(131, 4)
            camf.d6 = self.extract_field(135, 4)
            self.d8_wind_speed = d8_wind_speed[camf.d8]
            self.d6_temperature_range = d6_temperature_range[camf.d6]
        elif camf.a4 == 64:  # derecho
            camf.d8 = self.extract_field(131, 4)
            camf.d9 = self.extract_field(135, 3)
            camf.d16 = self.extract_field(138, 3)
            camf.d11 = self.extract_field(141, 3)
            self.d8_wind_speed = d8_wind_speed[camf.d8]
            self.d9_rainfall_amounts = d9_rainfall_amounts[camf.d9]
            self.d16_lightning_intensity = d16_lightning_intensity[camf.d16]
            self.d11_tornado_probability = d11_tornado_probability[camf.d11]
        elif camf.a4 == 69:  # fog
            camf.d17 = self.extract_field(131, 3)
            camf.d13 = self.extract_field(134, 4)
            self.d17_fog_level = d17_fog_level[camf.d17]
            self.d13_visibility = d13_visibility[camf.d13]
        elif camf.a4 == 75:  # snow storm / blizzard
            camf.d13 = self.extract_field(131, 4)
            camf.d8 = self.extract_field(135, 4)
            self.d13_visibility = d13_visibility[camf.d13]
            self.d8_wind_speed = d8_wind_speed[camf.d8]
        elif camf.a4 == 65:  # drought
            camf.d18 = self.extract_field(131, 2)
            self.d18_drought_level = d18_drought_level[camf.d18]
        elif camf.a4 == 33:  # avalanche risk
            camf.d19 = self.extract_field(131, 3)
            self.d19_avalanche_warning_level = d19_avalanche_warning_level[camf.d19]
        elif camf.a4 == 32:  # ash fall
            camf.d20 = self.extract_field(131, 3)
            self.d20_ash_fall_amount_and_impact = d20_ash_fall_amount_and_impact[camf.d20]
        elif camf.a4 == 47:  # wind / wave / storm surge
            camf.d8 = self.extract_field(131, 4)
            camf.d5 = self.extract_field(135, 3)
            self.d8_wind_speed = d8_wind_speed[camf.d8]
            self.d5_wave_height = d5_wave_height[camf.d5]
        elif camf.a4 == 37:  # geomagnetic or solar storm
            camf.d21 = self.extract_field(131, 3)
            self.d21_geomagnetic_scale = d21_geomagnetic_scale[camf.d21]
        elif camf.a4 == 103:  # terrorism
            camf.d22 = self.extract_field(131, 3)
            self.d22_terrorism_threat_level = d22_terrorism_threat_level[camf.d22]
        elif camf.a4 == 27 or camf.a4 == 30:  # forest fire or risk of fire
            camf.d23 = self.extract_field(131, 3)
            self.d23_fire_risk_level = d23_fire_risk_level[camf.d23]
        elif camf.a4 == 16 or camf.a4 == 18 or camf.a4 == 21:  # contaminated drinking water or marine pollution or river pollution
            camf.d24 = self.extract_field(131, 3)
            self.d24_water_quality = d24_water_quality[camf.d24]
        elif camf.a4 == 23:  # uv radiation
            camf.d25 = self.extract_field(131, 4)
            self.d25_uv_index = d25_uv_index[camf.d25]
        elif camf.a4 == 53 or camf.a4 == 51:  # risk of infection or pandemic
            camf.d26 = self.extract_field(131, 5)
            camf.d35 = self.extract_field(136, 6)
            self.d26_number_of_cases_per_100000_inhabitants = \
                d26_number_of_cases_per_100000_inhabitants[camf.d26]
            self.d35_infection_type = d35_infection_type[camf.d35]
        elif camf.a4 == 19:  # noise pollution
            camf.d27 = self.extract_field(131, 4)
            self.d27_noise_range = d27_noise_range[camf.d27]
        elif camf.a4 == 15:  # air pollution
            camf.d28 = self.extract_field(131, 3)
            self.d28_air_quality_index = d28_air_quality_index[camf.d28]
        elif camf.a4 == 56 or camf.a4 == 57 or camf.a4 == 58 or camf.a4 == 55 or camf.a4 == 60:  # gas supply outage or outage of it system or power outage or emergency number outage or telephone line outage
            camf.d29 = self.extract_field(131, 5)
            self.d29_outage_estimated_duration = d29_outage_estimated_duration[camf.d29]
        elif camf.a4 == 5:  # chemical hazard
            camf.d31 = self.extract_field(131, 4)
            self.d31_chemical_hazard_type = d31_chemical_hazard_type[camf.d31]
        elif camf.a4 == 11 or camf.a4 == 9 or camf.a4 == 10:  # radiological hazard or nuclear hazard or nuclear power station accident
            camf.d30 = self.extract_field(131, 4)
            self.d30_nuclear_event_scale = d30_nuclear_event_scale[camf.d30]
        elif camf.a4 == 4:  # biological hazard
            camf.d32 = self.extract_field(131, 2)
            camf.d33 = self.extract_field(133, 2)
            self.d32_biohazard_level = d32_biohazard_level[camf.d32]
            self.d33_biohazard_type = d33_biohazard_type[camf.d33]
        elif camf.a4 == 6:  # explosive hazard
            camf.d34 = self.extract_field(131, 2)
            self.d34_explosive_hazard_type = d34_explosive_hazard_type[camf.d34]

    def _decode_ex1(self, camf: dcx.CAMF) -> None:
        self.ex1_target_area = ex1_target_area_code_en[camf.ex1]
        self.ex1_target_area_ja = ex1_target_area_code_ja[camf.ex1]

    def _decode_ex2_to_ex7(self, camf: dcx.CAMF) -> None:
        self.ex2_evacuate_direction_type = ex2_evacuate_direction_type[camf.ex2]
        self.ex3_additional_ellipse_centre_latitude = round(-90 + 180 / 0x1FFFF * camf.ex3, 6)
        self.ex4_additional_ellipse_centre_longitude = round(45 + 180 / 0x1FFFF * camf.ex4, 6)
        self.ex5_additional_ellipse_semi_major_axis = round(semi_axis(camf.ex5), 3)
        self.ex6_additional_ellipse_semi_minor_axis = round(semi_axis(camf.ex6), 3)
        self.ex7_additional_ellipse_azimuth = round(-90 + 180 / 0x80 * camf.ex7, 5)

    def _decode_ex8_to_ex9(self, camf: dcx.CAMF) -> None:
        if camf.ex8 == 0:
            self.ex8_target_area_list_type = 'Prefecture code'
        else:
            self.ex8_target_area_list_type = 'Cities, towns and villages code'
        self.ex9_target_area_list: list[str] = []
        self.ex9_target_area_list_ja: list[str] = []
        if camf.ex8 == 0:  # prefecture code
            for bit in range(EX9_PREFECTURE_BITS):  # the bits' own order, not the order of the table
                key = 1 << bit
                if key & camf.ex9 >> 17:
                    self.ex9_target_area_list.append(ex9_target_area_code_en[key])
                    self.ex9_target_area_list_ja.append(ex9_target_area_code_ja[key])
        else:  # cities, towns and villages code
            for i in range(4):
                key = self.extract_field(147 + i * 16, 16)
                if key != 0:
                    self.ex9_target_area_list.append(ex1_target_area_code_en[key])
                    self.ex9_target_area_list_ja.append(ex1_target_area_code_ja[key])

    def _build_report(self, dcx_message_type: MessageType) -> dcx.Base:
        if dcx_message_type == MessageType.OUTSIDE_JAPAN:
            return dcx.OutsideJapan(**self.get_params())
        elif dcx_message_type == MessageType.L_ALERT:
            return dcx.LAlert(**self.get_params())
        elif dcx_message_type == MessageType.J_ALERT:
            return dcx.JAlert(**self.get_params())
        elif dcx_message_type == MessageType.LOCAL_GOV:
            return dcx.MTInfo(**self.get_params())
        else:  # has to be an unknown message
            return dcx.Unknown(**self.get_params())
