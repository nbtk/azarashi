from ...reports import dcx
from .base import ContextDecoder
from .context import Message
from ..camf.alert import AlertDecoder
from ..camf.geometry import semi_axis
from ...definitions.qzss.dcx.ex1_target_area_code import ex1_target_area_code_en
from ...definitions.qzss.dcx.ex1_target_area_code import ex1_target_area_code_ja
from ...definitions.qzss.dcx.ex2_evacuate_direction_type import ex2_evacuate_direction_type
from ...definitions.qzss.dcx.ex9_target_area_code import EX9_PREFECTURE_BITS
from ...definitions.qzss.dcx.ex9_target_area_code import ex9_target_area_code_en
from ...definitions.qzss.dcx.ex9_target_area_code import ex9_target_area_code_ja
from ...definitions.qzss.dcx.message_type import MessageType
from ...definitions.qzss.dcx.message_type import message_type

CAMF_START = 24  # the bit of the L1S message at which the 122 bits of the CAMF begin

# Fields that must all be zero for a message to be classified as a NULL message.
# (A2 country code is excluded: it stays "Japan" even in NULL messages.)
_NULL_MSG_FIELDS = (
    'a1', 'a3', 'a4', 'a5', 'a6', 'a7', 'a8', 'a9', 'a10', 'a11',
    'a12', 'a13', 'a14', 'a15', 'a16', 'a17', 'a18',
    'ex1', 'ex2', 'ex3', 'ex4', 'ex5', 'ex6', 'ex7', 'vn',
)


class Decoder(AlertDecoder, ContextDecoder[Message]):
    def extract_camf(self, position: int, size: int) -> int:
        return self.extract_field(CAMF_START + position, size)

    def decode(self) -> dcx.Base:
        self.camf = camf = dcx.CAMF()
        self._extract_camf_fields(camf)
        self._decode_satellite_designation(camf)

        dcx_message_type = self._detect_message_type(camf)
        self.dcx_message_type = message_type[dcx_message_type]
        self._set_field_flags(dcx_message_type, camf)
        if dcx_message_type == MessageType.NULL_MSG:
            return dcx.NullMsg(**self.get_params())

        self.decode_a1_to_a11(camf, self.context.timestamp)
        if self.ignore_a12_to_a16 is False:
            self.decode_a12_to_a16(camf)
        if self.ignore_a17_to_a18 is False:
            self.decode_a17_to_a18(camf, has_ellipse=self.ignore_a12_to_a16 is False)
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
        self.extract_a_fields(camf)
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
        no_ellipse = camf.a12 == camf.a13 == camf.a14 == camf.a15 == camf.a16 == 0  # then EX1 gives the area alone
        if dcx_message_type == MessageType.OUTSIDE_JAPAN:
            self.ignore_ex1 = True
            self.ignore_ex2_to_ex7 = True
            self.ignore_ex8_to_ex9 = True
        elif dcx_message_type == MessageType.L_ALERT:
            self.ignore_a12_to_a16 = no_ellipse
            self.ignore_ex1 = not no_ellipse
            self.ignore_ex2_to_ex7 = True
            self.ignore_ex8_to_ex9 = True
        elif dcx_message_type == MessageType.J_ALERT:
            self.ignore_a12_to_a16 = True
            self.ignore_a17_to_a18 = True
            self.ignore_ex1 = True
            self.ignore_ex2_to_ex7 = True
        elif dcx_message_type == MessageType.LOCAL_GOV:
            self.ignore_a12_to_a16 = no_ellipse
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
