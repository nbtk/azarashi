from ..reports import Report
from .galileo import ewss
from .qzss import l1s
from .qzss.base import InputDecoder
from ..definitions.nmea import GARLM_HEADER
from ..definitions.nmea import QZQSM_HEADER
from ..exceptions import AzarashiInvalidMessageError

SENTENCE_LENGTH = 76  # $QZQSM, the satellite id, 63 hex digits of the message and the checksum
CHECKSUM_LENGTH = 2  # hex digits


class Decoder(InputDecoder):
    sentence: str | bytes

    def decode(self) -> Report:
        if not self.sentence:
            raise AzarashiInvalidMessageError('Empty Message')

        sentence = self.sentence
        if isinstance(sentence, (bytes, bytearray)):  # a line read as bytes, as from pySerial
            sentence = sentence.decode(errors='replace')
        words = sentence.split()
        self.sentence = words[0] if words else ''  # a blank line is too short
        if self.sentence.startswith(GARLM_HEADER):
            return ewss.SentenceDecoder(self.sentence, timestamp=self.timestamp).decode()

        if len(self.sentence) < SENTENCE_LENGTH:
            raise AzarashiInvalidMessageError(
                f'Too Short Sentence: expected {SENTENCE_LENGTH} characters, but got {len(self.sentence)}',
                self)
        if len(self.sentence) > SENTENCE_LENGTH:
            raise AzarashiInvalidMessageError(
                f'Too Long Sentence: expected {SENTENCE_LENGTH} characters, but got {len(self.sentence)}',
                self)

        # checks the checksum
        try:
            payload, csum = self.sentence.split('*')
        except ValueError as err:
            raise AzarashiInvalidMessageError(
                'Checksum Not Found',
                self) from err

        if len(csum) != CHECKSUM_LENGTH:
            raise AzarashiInvalidMessageError(
                f'Invalid Checksum Length: expected {CHECKSUM_LENGTH} characters, but got {len(csum)}',
                self)

        try:
            checksum = int(csum, 16)
        except ValueError as err:
            raise AzarashiInvalidMessageError(
                'Invalid Checksum',
                self) from err

        summed = 0
        for c in payload[1:]:  # without the '$' at the beginning
            summed ^= ord(c)

        if summed != checksum:
            raise AzarashiInvalidMessageError(
                f'Checksum Mismatch: expected {summed:02X}, but got {checksum:02X}',
                self)

        # extracts a message header, satellite id, and message
        try:
            self.message_header, sat_id, message_str = payload.split(',')
        except ValueError as err:
            raise AzarashiInvalidMessageError(
                'Invalid Sentence',
                self) from err

        # checks the message header
        if self.message_header != QZQSM_HEADER:
            raise AzarashiInvalidMessageError(
                f'Unknown Message Header: {self.message_header}',
                self)

        # checks the satellite id
        if len(sat_id) != 2 or not (sat_id.isascii() and sat_id.isdigit()):
            raise AzarashiInvalidMessageError(
                f'Invalid Satellite ID: {sat_id}',
                self)
        self.satellite_id = int(sat_id)
        self.satellite_prn = self.satellite_id | 0x80

        # converts the message to bytes type
        try:
            self.message = bytes.fromhex(message_str + '0')  # padded with six 0s. the actual message size is 250 bits.
        except ValueError as err:
            raise AzarashiInvalidMessageError(
                'Invalid Message',
                self) from err

        # stacks the next decoder
        return l1s.Decoder(
            sentence=self.sentence,
            message=self.message,
            timestamp=self.timestamp,
            message_header=self.message_header,
            satellite_id=self.satellite_id,
            satellite_prn=self.satellite_prn,
        ).decode()
