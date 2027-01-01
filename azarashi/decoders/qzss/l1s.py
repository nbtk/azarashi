from datetime import datetime

from ...reports import Report
from .base import ContextDecoder
from .context import Frame, Message
from . import dcr
from . import dcx
from ..crc24q import crc24q
from ...definitions.qzss.l1s import UNKNOWN_SATELLITE_ID
from ...definitions.qzss.l1s import message_types
from ...definitions.qzss.l1s import preambles
from ...definitions.nmea import QZQSM_HEADER, checksum
from ...exceptions import AzarashiInvalidMessageError


class Decoder(ContextDecoder[Frame]):
    def __init__(self, sentence: str | bytes, *, message: bytes,
                 timestamp: datetime, message_header: str | bytes | None = None,
                 satellite_id: int | None = None, satellite_prn: int | None = None,
                 satellite_svid: int | None = None) -> None:
        super().__init__(Frame(sentence=sentence, message=message, timestamp=timestamp,
                              message_header=message_header, satellite_id=satellite_id,
                              satellite_prn=satellite_prn, satellite_svid=satellite_svid))

    def decode(self) -> Report:
        self.preamble = preambles[self.extract_field(0, 8)]

        expected = crc24q(self.extract_field(0, 226), 226)
        transmitted = self.extract_field(226, 24)
        if transmitted != expected:
            raise AzarashiInvalidMessageError(
                f'CRC Mismatch: expected {expected:06X}, but got {transmitted:06X}',
                self)

        mt = self.extract_field(8, 6)
        try:
            self.message_type = message_types[mt]
        except KeyError as err:
            raise AzarashiInvalidMessageError(
                f'The Message is not {" or ".join(message_types.values())}: '
                f'expected Message Type {" or ".join(map(str, message_types))}, but got {mt}',
                self) from err

        next_decoder: type[ContextDecoder[Message]]
        if mt == 43:
            next_decoder = dcr.Decoder
        elif mt == 44:
            next_decoder = dcx.Decoder
        else:
            raise AzarashiInvalidMessageError(
                f'Unsupported Message Type: {mt}',
                self)

        return next_decoder(Message(**self.context.params(), nmea=self._nmea(),
                                    preamble=self.preamble, message_type=self.message_type)).decode()

    def _nmea(self) -> str:
        sat_id = self.context.satellite_id
        if sat_id is None:
            sat_id = UNKNOWN_SATELLITE_ID

        sentence = f'{QZQSM_HEADER},{sat_id:02d},{self.context.message.hex()[:-1].upper()}'
        return f'{sentence}*{checksum(sentence[1:]):02X}'
