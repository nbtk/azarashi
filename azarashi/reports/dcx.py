"""The reports of a DCX message (MT44), whose fields are the CAMF ones."""
from typing import Any

from .base import MessageBase
from .camf import CAMF as CommonCAMF
from .camf import AlertFields, set_fields


class CAMF(CommonCAMF):
    """The fields of a DCX message as transmitted: those of the CAMF, and those DCX adds to them.

    The C and D fields are None unless the specific settings (A17) and the hazard (A4) carry them.
    """
    sdmt: int
    sdm: int
    ex1: int
    ex2: int
    ex3: int
    ex4: int
    ex5: int
    ex6: int
    ex7: int
    ex8: int
    ex9: int
    ex10: int
    vn: int


class Base(MessageBase):
    """What every DCX message carries, a null message included.

    The alert itself is on AlertBase; a null message has none.
    """
    preamble: str  # pyright: ignore[reportIncompatibleVariableOverride]
    dcx_message_type: str
    satellite_designation_mask_type: str
    satellite_designation_mask: list[str]

    def __init__(self,
                 camf: CAMF,
                 ignore_a12_to_a16: bool,
                 ignore_a17_to_a18: bool,
                 ignore_ex1: bool,
                 ignore_ex2_to_ex7: bool,
                 ignore_ex8_to_ex9: bool,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.camf = camf
        self.ignore_a12_to_a16 = ignore_a12_to_a16
        self.ignore_a17_to_a18 = ignore_a17_to_a18
        self.ignore_ex1 = ignore_ex1
        self.ignore_ex2_to_ex7 = ignore_ex2_to_ex7
        self.ignore_ex8_to_ex9 = ignore_ex8_to_ex9

        set_fields(self, kwargs)

    def _texts(self) -> dict[str, str]:
        return {'en': str(self)}  # the report is written in English



class AlertBase(Base, AlertFields):
    """A DCX message that carries an alert: everything but a null message.

    The fields below the blank line are set only when the message and its A17 specific settings
    carry them, so they are None otherwise. The ignore_* flags say which groups were read.
    """
    dcx_version: int

    ex1_target_area: str | None = None
    ex1_target_area_ja: str | None = None
    ex2_evacuate_direction_type: str | None = None
    ex3_additional_ellipse_centre_latitude: float | None = None
    ex4_additional_ellipse_centre_longitude: float | None = None
    ex5_additional_ellipse_semi_major_axis: float | None = None
    ex6_additional_ellipse_semi_minor_axis: float | None = None
    ex7_additional_ellipse_azimuth: float | None = None
    ex8_target_area_list_type: str | None = None
    ex9_target_area_list: list[str] | None = None
    ex9_target_area_list_ja: list[str] | None = None

    def __str__(self) -> str:
        return self._text(japanese=True)

    def _texts(self) -> dict[str, str]:
        return {'en': self._text(japanese=False)}

    def _text(self, japanese: bool) -> str:
        """The report in English, with the Japanese of the fields that have it when japanese is set."""
        header = f"### DCX Message - {self.dcx_message_type} ###\n"
        if self.camf.a1 == 0:
                header += "*** This is a test message ***\n"

        report = header + self.text_of_a1_to_a11(self.camf, japanese)
        if self.ignore_a12_to_a16 is False:
            report += self.text_of_a12_to_a16()
        if self.ignore_a17_to_a18 is False:
            report += self.text_of_a17_to_a18(self.camf)

        if self.ignore_ex1 is False:
            report += f"EX1 - Target area: {self.ex1_target_area}\n"
            if japanese:
                report += f"EX1 - Target area (ja): {self.ex1_target_area_ja}\n"

        if self.ignore_ex2_to_ex7 is False:
            report += f"EX2 - Evacuate direction type: {self.ex2_evacuate_direction_type}\n" + \
                      f"EX3 - Additional ellipse centre latitude: {self.ex3_additional_ellipse_centre_latitude}\n" + \
                      f"EX4 - Additional ellipse centre longitude: {self.ex4_additional_ellipse_centre_longitude}\n" + \
                      f"EX5 - Additional ellipse semi major axis: {self.ex5_additional_ellipse_semi_major_axis}\n" + \
                      f"EX6 - Additional ellipse semi minor axis: {self.ex6_additional_ellipse_semi_minor_axis}\n" + \
                      f"EX7 - Additional ellipse azimuth: {self.ex7_additional_ellipse_azimuth}\n"

        if self.ignore_ex8_to_ex9 is False:
            report += f"EX8 - Target area list type: {self.ex8_target_area_list_type}\n" + \
                      f"EX9 - Target area list: {self.ex9_target_area_list}\n"
            if japanese:
                report += f"EX9 - Target area list (ja): {self.ex9_target_area_list_ja}\n"

        if report.endswith('\n'):
            report = report[:-1]

        return report


class NullMsg(Base):
    def __init__(self,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)

    def __str__(self) -> str:
        return f"### DCX Message - {self.dcx_message_type} ###"


class OutsideJapan(AlertBase):
    def __init__(self,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)


class LAlert(AlertBase):
    def __init__(self,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)


class JAlert(AlertBase):
    def __init__(self,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)


class MTInfo(AlertBase):
    def __init__(self,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)


class Unknown(AlertBase):
    def __init__(self,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
