from ..reports import Report
from . import nmea
from .qzss import l1s
from .base import InputDecoder
from ..definitions.nmea import GARLM_HEADER
from ..exceptions import AzarashiInvalidMessageError

SENTENCE_LENGTH = 33  # the satellite id and 32 bytes of the message


class Decoder(InputDecoder):
    sentence: str | bytes

    def decode(self) -> Report:
        if not isinstance(self.sentence, (bytes, bytearray)):
            raise AzarashiInvalidMessageError(
                'Invalid Sentence',
                self)
        if len(self.sentence) != SENTENCE_LENGTH:  # the bytes of a message can be those of white space
            self.sentence = self.sentence.strip()
        if self.sentence.startswith(GARLM_HEADER.encode()):  # an EWSS message is sent as its sentence
            return nmea.Decoder(self.sentence, timestamp=self.timestamp).decode()

        self.check_length(SENTENCE_LENGTH, 'bytes')

        self.message = bytes(self.sentence[1:])

        self.satellite_id = self.sentence[0] & 0x3f  # some senders may give the PRN, whose lower six bits are the ID
        self.satellite_prn = self.satellite_id | 0x80

        return l1s.Decoder(
            sentence=self.sentence,
            message=self.message,
            timestamp=self.timestamp,
            satellite_id=self.satellite_id,
            satellite_prn=self.satellite_prn,
        ).decode()
