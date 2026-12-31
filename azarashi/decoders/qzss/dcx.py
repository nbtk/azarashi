from ...reports import dcx
from .base import ContextDecoder
from .context import Message
from ..camf.alert import AlertDecoder
from ..camf.geometry import semi_axis
from ...definitions.camf.a2_country_region_name import JAPAN
from ...definitions.qzss.dcx.ex1_target_area_code import ex1_target_area_code_en
from ...definitions.qzss.dcx.ex1_target_area_code import ex1_target_area_code_ja
from ...definitions.qzss.dcx.ex2_evacuate_direction_type import ex2_evacuate_direction_type
from ...definitions.qzss.dcx.ex9_target_area_code import EX9_PREFECTURE_BITS
from ...definitions.qzss.dcx.ex9_target_area_code import ex9_target_area_code_en
from ...definitions.qzss.dcx.ex9_target_area_code import ex9_target_area_code_ja
from ...definitions.qzss.dcx.message_type import MessageType

CAMF_START = 24  # the bit of the L1S message at which the 122 bits of the CAMF begin

#: the fields that are 0 in a null message. A2 is not among them, as it is Japan there too. EX8 to EX10 are the same
#: bits as EX1 to EX7
_NULL_MSG_FIELDS = (
    'a1', 'a3', 'a4', 'a5', 'a6', 'a7', 'a8', 'a9', 'a10', 'a11',
    'a12', 'a13', 'a14', 'a15', 'a16', 'a17', 'a18',
    'ex1', 'ex2', 'ex3', 'ex4', 'ex5', 'ex6', 'ex7', 'vn',
)

#: by the provider (A3) of a message of Japan
_PROVIDERS = {
    1: MessageType.L_ALERT,  # the Foundation for MultiMedia Communications
    2: MessageType.J_ALERT,  # the Fire and Disaster Management Agency
    3: MessageType.J_ALERT,  # the related ministries
    4: MessageType.LOCAL_GOV,  # local governments
}

#: NULL_MSG is not here, as its report has no alert to decode
_REPORTS: dict[MessageType, type[dcx.Base]] = {
    MessageType.OUTSIDE_JAPAN: dcx.OutsideJapan,
    MessageType.L_ALERT: dcx.LAlert,
    MessageType.J_ALERT: dcx.JAlert,
    MessageType.LOCAL_GOV: dcx.MTInfo,
    MessageType.UNKNOWN: dcx.Unknown,
}


class Decoder(AlertDecoder, ContextDecoder[Message]):
    """Decodes the DCX part of an L1S message. The order in which attributes are set is their order in get_params()."""

    def extract_camf(self, position: int, size: int) -> int:
        return self.extract_field(CAMF_START + position, size)

    def decode(self) -> dcx.Base:
        self.camf = camf = dcx.CAMF()
        self._extract_camf_fields(camf)
        self._decode_satellite_designation(camf)

        message_type = self._detect_message_type(camf)
        self.dcx_message_type = message_type.value
        self._set_field_flags(message_type, camf)
        if message_type == MessageType.NULL_MSG:
            return dcx.NullMsg(**self.get_params())

        self.decode_a1_to_a11(camf, self.context.timestamp)
        if not self.ignore_a12_to_a16:
            self.decode_a12_to_a16(camf)
        if not self.ignore_a17_to_a18:
            self.decode_a17_to_a18(camf, has_ellipse=not self.ignore_a12_to_a16)
        if not self.ignore_ex1:
            self._decode_ex1(camf)
        if not self.ignore_ex2_to_ex7:
            self._decode_ex2_to_ex7(camf)
        if not self.ignore_ex8_to_ex9:
            self._decode_ex8_to_ex9(camf)

        self.dcx_version = camf.vn
        return _REPORTS[message_type](**self.get_params())

    def _extract_camf_fields(self, camf: dcx.CAMF) -> None:
        camf.sdmt = self.extract_field(14, 1)
        camf.sdm = self.extract_field(15, 9)
        self.extract_a_fields(camf)
        camf.ex1 = self.extract_field(146, 16)
        camf.ex2 = self.extract_field(162, 1)
        camf.ex3 = self.extract_field(163, 17)
        camf.ex4 = self.extract_field(180, 17)
        camf.ex5 = self.extract_field(197, 5)
        camf.ex6 = self.extract_field(202, 5)
        camf.ex7 = self.extract_field(207, 7)
        # a J-Alert has EX8 to EX10 in the place of EX1 to EX7
        camf.ex8 = self.extract_field(146, 1)
        camf.ex9 = self.extract_field(147, 64)
        camf.ex10 = self.extract_field(211, 3)
        camf.vn = self.extract_field(214, 6)

    def _decode_satellite_designation(self, camf: dcx.CAMF) -> None:
        if camf.sdmt == 0:
            self.satellite_designation_mask_type = 'MT44 is for Japan or for use outside Japan'
            sd_list = ['For Japan', 'For use outside Japan']
        else:
            self.satellite_designation_mask_type = 'MT44 transmission status'
            sd_list = ['Transmission stopped', 'Transmission in progress']

        # Bit1, the most significant bit, is for the first satellite (PRN183)
        self.satellite_designation_mask: list[str] = [sd_list[camf.sdm >> (8 - i) & 1] for i in range(9)]

    def _detect_message_type(self, camf: dcx.CAMF) -> MessageType:
        if all(getattr(camf, field) == 0 for field in _NULL_MSG_FIELDS):
            return MessageType.NULL_MSG
        if camf.a2 != JAPAN:
            return MessageType.OUTSIDE_JAPAN
        return _PROVIDERS.get(camf.a3, MessageType.UNKNOWN)

    def _set_field_flags(self, message_type: MessageType, camf: dcx.CAMF) -> None:
        no_ellipse = camf.a12 == camf.a13 == camf.a14 == camf.a15 == camf.a16 == 0
        no_evacuation = camf.ex3 == camf.ex4 == camf.ex5 == camf.ex6 == camf.ex7 == 0
        area_by_code = message_type in (MessageType.L_ALERT, MessageType.LOCAL_GOV)
        area_by_list = message_type == MessageType.J_ALERT
        null = message_type == MessageType.NULL_MSG

        self.ignore_a12_to_a16 = area_by_list or null or area_by_code and no_ellipse
        self.ignore_a17_to_a18 = area_by_list or null
        self.ignore_ex1 = not area_by_code
        self.ignore_ex2_to_ex7 = message_type != MessageType.LOCAL_GOV or no_evacuation
        self.ignore_ex8_to_ex9 = not area_by_list

    def _decode_ex1(self, camf: dcx.CAMF) -> None:
        if camf.ex1 == 0:
            self.ex1_target_area = 'Not specified'
            self.ex1_target_area_ja = '指定なし'
            return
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
            keys = [1 << bit for bit in range(EX9_PREFECTURE_BITS) if camf.ex9 >> 17 & 1 << bit]
            en, ja = ex9_target_area_code_en, ex9_target_area_code_ja
        else:
            self.ex8_target_area_list_type = 'Cities, towns and villages code'
            keys = [key for i in range(4) if (key := self.extract_field(147 + i * 16, 16)) != 0]
            en, ja = ex1_target_area_code_en, ex1_target_area_code_ja
        self.ex9_target_area_list = [en[key] for key in keys]
        self.ex9_target_area_list_ja = [ja[key] for key in keys]
