import json
import re
from datetime import UTC, datetime
from typing import Any

from ..reports import Report
from .galileo import ewss
from .qzss import l1s
from .base import InputDecoder
from ..definitions.galileo.ubx import SVIDS as GALILEO_SVIDS
from ..definitions.qzss.l1s import UNKNOWN_SATELLITE_ID
from ..exceptions import AzarashiInvalidMessageError
from ..streams.data_time import YEARS

#: the hexadecimal digits of a message, as in the format hex
DIGITS = {'DCR': 63, 'DCX': 63, 'EWSS': 40}
#: the PRN numbers that a report can have
_PRNS = {'DCR': range(129, 256), 'DCX': range(129, 256), 'EWSS': GALILEO_SVIDS}
_SVIDS = range(256)
EARLIER_LENGTH = 33  # a packet of azarashi 0.17: the satellite id and 32 bytes of the message


class Decoder(InputDecoder):
    """Decodes a UDP packet: a JSON object whose keys are names of fields of the report."""

    sentence: str | bytes

    def __init__(self, sentence: str | bytes, *, timestamp: datetime | None = None) -> None:
        super().__init__(sentence, timestamp=timestamp)
        self._is_time_given = timestamp is not None

    def decode(self) -> Report:
        if not isinstance(self.sentence, bytes):
            raise AzarashiInvalidMessageError('Invalid Packet: expected bytes', self)
        if not self.sentence.startswith(b'{'):
            return self._decode_earlier(self.sentence)
        self.sentence = self.sentence.decode(errors='replace')
        try:
            packet: dict[str, Any] = json.loads(self.sentence)
        except (ValueError, RecursionError) as err:
            raise AzarashiInvalidMessageError('Invalid Packet: not JSON', self) from err

        message_type = packet.get('message_type')
        if not isinstance(message_type, str) or message_type not in DIGITS:
            raise AzarashiInvalidMessageError(f'Unknown message_type: {message_type!r}', self)
        message = self._message(packet.get('message'), DIGITS[message_type])
        satellite_prn = self._number(packet, 'satellite_prn', _PRNS[message_type])
        satellite_svid = self._number(packet, 'satellite_svid', _SVIDS)
        if not self._is_time_given and 'timestamp' in packet:
            received = self._time(packet['timestamp'])
            if received.year in YEARS:  # the clock of the sender can be unset
                self.timestamp = received

        if message_type == 'EWSS':
            return ewss.PacketDecoder(self.sentence, timestamp=self.timestamp).decode(message, satellite_prn, satellite_svid)
        report = self._decode_l1s(message, satellite_prn, satellite_svid)
        if report.message_type != message_type:
            raise AzarashiInvalidMessageError(f'The message_type is {message_type}, but the Message is {report.message_type}', self)
        return report

    def _message(self, digits: object, expected: int) -> bytes:
        if not isinstance(digits, str) or re.fullmatch(f'[0-9A-Fa-f]{{{expected}}}', digits) is None:
            raise AzarashiInvalidMessageError(f'Invalid message: expected {expected} hexadecimal digits', self)
        return bytes.fromhex(digits + '0' * (expected % 2))

    def _number(self, packet: dict[str, Any], key: str, numbers: range) -> int | None:
        if key not in packet:
            return None
        number = packet[key]
        if type(number) is not int or number not in numbers:
            raise AzarashiInvalidMessageError(f'Invalid {key}: expected {numbers[0]} to {numbers[-1]}, but got {number!r}', self)
        return number

    def _time(self, text: object) -> datetime:
        try:
            time = datetime.fromisoformat(text)  # type: ignore[arg-type]
            if time.tzinfo is None:
                raise ValueError('no time zone')
            return time.astimezone(UTC)
        except (TypeError, ValueError, OverflowError) as err:
            raise AzarashiInvalidMessageError(f'Invalid timestamp: {text!r}', self) from err

    def _decode_l1s(self, message: bytes, satellite_prn: int | None, satellite_svid: int | None = None) -> Report:
        return l1s.Decoder(
            sentence=self.sentence,
            message=message,
            timestamp=self.timestamp,
            satellite_id=None if satellite_prn is None else satellite_prn & 0x3f,
            satellite_prn=satellite_prn,
            satellite_svid=satellite_svid,
        ).decode()

    def _decode_earlier(self, packet: bytes) -> Report:
        if len(packet) != EARLIER_LENGTH:
            raise AzarashiInvalidMessageError('Invalid Packet: not JSON', self)
        satellite_id = packet[0] & 0x3f  # some senders give the PRN, whose lower six bits are the ID
        return self._decode_l1s(packet[1:], None if satellite_id == UNKNOWN_SATELLITE_ID else satellite_id | 0x80)
