from ..reports import Report
from .galileo import ewss
from .qzss import l1s
from .qzss.base import InputDecoder
from ..exceptions import AzarashiInvalidMessageError

SENTENCE_LENGTH = 63  # the 250-bit message with 2 bits of padding, in hex digits


class Decoder(InputDecoder):
    sentence: str | bytes

    def decode(self) -> Report:
        sentence = self.sentence
        if isinstance(sentence, (bytes, bytearray)):  # a line read as bytes, as from pySerial
            sentence = sentence.decode(errors='replace')
        self.sentence = sentence.strip()
        if len(self.sentence) == ewss.HEX_DIGITS:  # a message of QZSS is longer
            return ewss.HexDecoder(self.sentence, timestamp=self.timestamp).decode()

        self.check_length(SENTENCE_LENGTH, 'characters', shorter=f', or {ewss.HEX_DIGITS} for EWSS')

        try:
            self.message = bytes.fromhex(self.sentence + '0')
        except ValueError as err:
            raise AzarashiInvalidMessageError(
                'Invalid Message',
                self) from err
        if len(self.message) != 32:  # bytes.fromhex() skips whitespace between the bytes
            raise AzarashiInvalidMessageError(
                'Invalid Message',
                self)

        return l1s.Decoder(
            sentence=self.sentence,
            message=self.message,
            timestamp=self.timestamp,
        ).decode()
