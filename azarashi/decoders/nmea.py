from ..reports import Report
from .galileo import ewss
from .qzss import l1s
from .base import InputDecoder
from ..definitions.nmea import GARLM_HEADER
from ..definitions.nmea import QZQSM_HEADER
from ..definitions.nmea import checksum
from ..definitions.qzss.l1s import UNKNOWN_SATELLITE_ID
from ..exceptions import AzarashiInvalidMessageError

SENTENCE_LENGTH = 76  # $QZQSM, the satellite id, 63 hex digits of the message and the checksum
CHECKSUM_LENGTH = 2


class Decoder(InputDecoder):
    sentence: str | bytes

    def decode(self) -> Report:
        sentence = self.sentence
        if isinstance(sentence, bytes):  # a line read as bytes, as from pySerial
            sentence = sentence.decode(errors='replace')
        words = sentence.split()
        self.sentence = words[0] if words else ''  # a blank line is too short
        if self.sentence.startswith(GARLM_HEADER):
            return ewss.SentenceDecoder(self.sentence, timestamp=self.timestamp).decode()

        self.check_length(SENTENCE_LENGTH, 'characters')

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
            transmitted = bytes.fromhex(csum)[0]
        except ValueError as err:
            raise AzarashiInvalidMessageError(
                'Invalid Checksum',
                self) from err

        expected = checksum(payload[1:])
        if transmitted != expected:
            raise AzarashiInvalidMessageError(
                f'Checksum Mismatch: expected {expected:02X}, but got {transmitted:02X}',
                self)

        try:
            self.message_header, sat_id, message_str = payload.split(',')
        except ValueError as err:
            raise AzarashiInvalidMessageError(
                'Invalid Sentence',
                self) from err

        if self.message_header != QZQSM_HEADER:
            raise AzarashiInvalidMessageError(
                f'Unknown Message Header: {self.message_header}',
                self)

        if len(sat_id) != 2 or not (sat_id.isascii() and sat_id.isdigit()):
            raise AzarashiInvalidMessageError(
                f'Invalid Satellite ID: {sat_id}',
                self)
        self.satellite_id = None if int(sat_id) == UNKNOWN_SATELLITE_ID else int(sat_id)
        self.satellite_prn = None if self.satellite_id is None else self.satellite_id | 0x80

        try:
            self.message = bytes.fromhex(message_str + '0')  # 252 bits, and four more of 0
        except ValueError as err:
            raise AzarashiInvalidMessageError(
                'Invalid Message',
                self) from err

        return l1s.Decoder(
            sentence=self.sentence,
            message=self.message,
            timestamp=self.timestamp,
            message_header=self.message_header,
            satellite_id=self.satellite_id,
            satellite_prn=self.satellite_prn,
        ).decode()
