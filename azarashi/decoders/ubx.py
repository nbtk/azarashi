from ..reports import Report
from .galileo import ewss
from .qzss import l1s
from .qzss.base import InputDecoder
from ..definitions.ubx import RXM_SFRBX_HEADER
from ..definitions.ubx import checksum
from ..definitions.galileo.ubx import GNSS_ID as GALILEO_GNSS_ID
from ..definitions.qzss.ubx import GNSS_ID
from ..definitions.qzss.ubx import L1S_SIGNAL_ID
from ..definitions.qzss.ubx import svid_to_prn
from ..exceptions import AzarashiInvalidMessageError

SHORTEST_SENTENCE = len(RXM_SFRBX_HEADER) + 2 + 8 + 2  # SFRBX + Length + fixed part + CHK
DATA_OFFSET = len(RXM_SFRBX_HEADER) + 2 + 8  # the data words follow the fixed part
MESSAGE_WORDS = 8  # the 250-bit message takes 8 data words


class Decoder(InputDecoder):
    sentence: bytes

    def decode(self) -> Report:
        self.message_header = self.sentence[:len(RXM_SFRBX_HEADER)]

        if self.message_header != RXM_SFRBX_HEADER:
            raise AzarashiInvalidMessageError(
                f'Unknown Message Header: {self.message_header!r}',
                self)

        if len(self.sentence) < SHORTEST_SENTENCE:
            raise AzarashiInvalidMessageError(
                f'Too Short Sentence: expected at least {SHORTEST_SENTENCE} bytes, but got {len(self.sentence)}',
                self)

        if self.sentence[6] == GALILEO_GNSS_ID:  # the frames of a whole message, joined
            return ewss.Decoder(self.sentence, timestamp=self.timestamp).decode()

        expected, transmitted = checksum(self.sentence), self.sentence[-2:]
        if transmitted != expected:
            raise AzarashiInvalidMessageError(
                f'Checksum Mismatch: expected {expected.hex().upper()}, but got {transmitted.hex().upper()}',
                self)

        gnss_id = self.sentence[6]
        if gnss_id != GNSS_ID:
            raise AzarashiInvalidMessageError(
                f'This Sentence is not from QZSS: expected GNSS ID {GNSS_ID}, but got {gnss_id}',
                self)

        self.satellite_svid = self.sentence[7]
        self.satellite_prn = svid_to_prn.get(self.satellite_svid)  # None while it has no PRN number
        self.satellite_id = None if self.satellite_prn is None else self.satellite_prn & 0x3f  # the lower 6 bits

        sig_id = self.sentence[8]
        if sig_id != L1S_SIGNAL_ID:
            raise AzarashiInvalidMessageError(
                f'The Sentence is not an L1S Signal: expected Signal ID {L1S_SIGNAL_ID}, but got {sig_id}',
                self)

        payload_length = len(self.sentence) - (len(RXM_SFRBX_HEADER) + 2 + 2)  # SFRBX + Length + CHK
        declared_length = int.from_bytes(self.sentence[4:6], 'little')
        if declared_length != payload_length:
            raise AzarashiInvalidMessageError(
                f'Payload Length Mismatch: declared {declared_length} bytes, but got {payload_length}',
                self)
        num_data_word = self.sentence[10]
        expected_length = 8 + num_data_word * 4  # fixed part + data words
        if expected_length != payload_length:
            raise AzarashiInvalidMessageError(
                f'Invalid Message Length: expected {expected_length} bytes for {num_data_word} data words, '
                f'but got {payload_length}',
                self)
        if num_data_word < MESSAGE_WORDS:
            raise AzarashiInvalidMessageError(
                f'Invalid Message Length: expected at least {MESSAGE_WORDS} data words, but got {num_data_word}',
                self)

        words = (self.sentence[i:i + 4] for i in range(DATA_OFFSET, DATA_OFFSET + MESSAGE_WORDS * 4, 4))
        data = b''.join(word[::-1] for word in words)  # a word is little-endian
        self.message = data[:31] + bytes((data[31] & 0xC0,))  # 250 bits

        return l1s.Decoder(
            sentence=self.sentence,
            message=self.message,
            timestamp=self.timestamp,
            message_header=self.message_header,
            satellite_id=self.satellite_id,
            satellite_prn=self.satellite_prn,
            satellite_svid=self.satellite_svid,
        ).decode()
