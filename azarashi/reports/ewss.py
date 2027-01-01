"""The report of a Galileo Emergency Warning Satellite Service (EWSS) message, whose fields are the CAMF ones."""
from typing import Any

from ..definitions.galileo.ewss import camf_of
from .base import MessageBase
from .camf import CAMF, AlertFields, set_fields, test_line, texts_of


class EmergencyWarning(MessageBase, AlertFields):
    """One Emergency Warning Message, which eight I/NAV pages of a satellite carry together.

    sentence is what was read: the frames of the eight pages joined, a $GARLM sentence or hexadecimal digits.
    message is the 160 bits of the message, and raw the 122 bits of the CAMF, so that the reports of one warning
    from several satellites are equal.
    nmea is the $GARLM sentence that azarashi made of the message. satellite_id and preamble are of the L1S signal
    of QZSS, so they are None.
    """

    def __init__(self,
                 camf: CAMF,
                 **kwargs: Any) -> None:
        super().__init__(preamble=None, message_type='EWSS', **kwargs)
        self.camf = camf
        self.action = camf.action()
        self.is_test = self.action == 'test'
        set_fields(self, kwargs)

    def _content(self) -> bytes:
        return camf_of(self.message)

    def __str__(self) -> str:
        return self._text(japanese=True)

    def _texts(self) -> dict[str, str]:
        return texts_of(self._text(japanese=True), self._text(japanese=False))

    def _text(self, japanese: bool) -> str:
        """The report in English, with the Japanese of the fields that have it when japanese is set."""
        header = '### EWSS Message ###\n' + test_line(self.is_test)
        return (header + self._text_of_a1_to_a11(self.camf, japanese) + self._text_of_a12_to_a16()
                + self._text_of_a17_to_a18(self.camf)).removesuffix('\n')
