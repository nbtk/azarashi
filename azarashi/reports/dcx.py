"""The reports of a DCX message (MT44), whose fields are the CAMF ones."""
from typing import Any

from .base import MessageBase
from .camf import CAMF as CommonCAMF
from .camf import AlertFields, set_fields, test_line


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
        self.action = self._action()
        self.is_test = self.action == 'test'
        self.ignore_a12_to_a16 = ignore_a12_to_a16
        self.ignore_a17_to_a18 = ignore_a17_to_a18
        self.ignore_ex1 = ignore_ex1
        self.ignore_ex2_to_ex7 = ignore_ex2_to_ex7
        self.ignore_ex8_to_ex9 = ignore_ex8_to_ex9

        set_fields(self, kwargs)

    def _action(self) -> str | None:
        return self.camf.action()


class AlertBase(Base, AlertFields):
    """A DCX message that carries an alert: everything but a null message.

    A field with None as its default is set only when the message carries it. The ignore_* flags say
    which groups were not read; that of A17 and A18 can be False without specific settings.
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
        text, english = self._text(japanese=True), self._text(japanese=False)
        return {'en': english} if text == english else {'ja': text, 'en': english}

    def _text(self, japanese: bool) -> str:
        """The report in English, with the Japanese of the fields that have it when japanese is set."""
        report = f"### DCX Message - {self.dcx_message_type} ###\n" + test_line(self.is_test) + self._text_of_a1_to_a11(self.camf, japanese)
        if not self.ignore_a12_to_a16:
            report += self._text_of_a12_to_a16()
        if not self.ignore_a17_to_a18:
            report += self._text_of_a17_to_a18(self.camf)

        if not self.ignore_ex1:
            report += f"EX1 - Target area: {self.ex1_target_area or 'Not specified'}\n"
            if japanese:
                report += f"EX1 - Target area (ja): {self.ex1_target_area_ja or '指定なし'}\n"

        if not self.ignore_ex2_to_ex7:
            report += f"EX2 - Evacuate direction type: {self.ex2_evacuate_direction_type}\n" + \
                      f"EX3 - Additional ellipse centre latitude: {self.ex3_additional_ellipse_centre_latitude}\n" + \
                      f"EX4 - Additional ellipse centre longitude: {self.ex4_additional_ellipse_centre_longitude}\n" + \
                      f"EX5 - Additional ellipse semi major axis: {self.ex5_additional_ellipse_semi_major_axis}\n" + \
                      f"EX6 - Additional ellipse semi minor axis: {self.ex6_additional_ellipse_semi_minor_axis}\n" + \
                      f"EX7 - Additional ellipse azimuth: {self.ex7_additional_ellipse_azimuth}\n"

        if not self.ignore_ex8_to_ex9:
            report += f"EX8 - Target area list type: {self.ex8_target_area_list_type}\n" + \
                      f"EX9 - Target area list: {self.ex9_target_area_list}\n"
            if japanese:
                report += f"EX9 - Target area list (ja): {self.ex9_target_area_list_ja}\n"

        return report.removesuffix('\n')


class NullMsg(Base):
    def _action(self) -> None:
        return None

    def __str__(self) -> str:
        return f"### DCX Message - {self.dcx_message_type} ###"

    def _texts(self) -> dict[str, str]:
        return {'en': str(self)}


class OutsideJapan(AlertBase):
    """Information from an organization outside Japan."""


class LAlert(AlertBase):
    """An L-Alert."""


class JAlert(AlertBase):
    """A J-Alert."""

    def _action(self) -> str:
        return self.camf.action(is_j_alert=True)


class MTInfo(AlertBase):
    """Information from a local government."""


class Unknown(AlertBase):
    """A message of Japan from a provider that azarashi does not know."""
