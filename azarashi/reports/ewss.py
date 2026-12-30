"""The report of a Galileo Emergency Warning Satellite Service (EWSS) message, whose fields are the CAMF ones."""
from typing import Any

from ..definitions.galileo.ewss import camf_of
from .base import MessageBase
from .camf import CAMF, AlertFields, set_fields


class EmergencyWarning(MessageBase, AlertFields):
    """One Emergency Warning Message, which eight I/NAV pages of a satellite carry together.

    sentence is the frames of the eight pages joined, message the 160 bits they carry, and raw the
    122 bits of the CAMF, so that the reports of one warning from several satellites are equal.
    Galileo has no NMEA sentence and no preamble for it, so nmea and preamble are empty.

    azarashi does not check the OSNMA authentication of the message.
    """

    def __init__(self,
                 camf: CAMF,
                 **kwargs: Any) -> None:
        super().__init__(nmea='', preamble='', message_type='EWSS', **kwargs)
        self.camf = camf
        set_fields(self, kwargs)

    def _content(self) -> bytes:
        return camf_of(self.message)

    def __str__(self) -> str:
        return self._text(japanese=True)

    def _texts(self) -> dict[str, str]:
        return {'en': self._text(japanese=False)}

    def _text(self, japanese: bool) -> str:
        """The report in English, with the Japanese of the fields that have it when japanese is set."""
        header = '### EWSS Message ###\n'
        if self.camf.a1 == 0:
            header += '*** This is a test message ***\n'
        return (header + self.text_of_a1_to_a11(self.camf, japanese) + self.text_of_a12_to_a16()
                + self.text_of_a17_to_a18(self.camf)).removesuffix('\n')
