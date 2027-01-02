import json
import re
from datetime import UTC, datetime
from typing import Any

from ..reports import Report
from .galileo import ewss
from .qzss import l1s
from .base import InputDecoder
from ..definitions.qzss.l1s import UNKNOWN_SATELLITE_ID
from ..exceptions import AzarashiInvalidMessageError
from ..streams.data_time import YEARS

#: the hexadecimal digits of a message, as in the format hex
DIGITS = {'DCR': 63, 'DCX': 63, 'EWSS': 40}
_SATELLITE_NUMBERS = range(256)  # an input gives them in a byte
EARLIER_LENGTH = 33  # a packet of azarashi 0.17: the satellite id and 32 bytes of the message


def _satellite_number(value: object) -> int | None:
    return value if type(value) is int and value in _SATELLITE_NUMBERS else None


def _time(text: object) -> datetime | None:
    if not isinstance(text, str):
        return None
    try:
        time = datetime.fromisoformat(text)
        utc = None if time.tzinfo is None else time.astimezone(UTC)
    except (ValueError, OverflowError):
        return None
    return utc if utc is not None and utc.year in YEARS else None  # the clock of the sender can be unset


class Decoder(InputDecoder):
    """Decodes a UDP packet: a JSON object whose keys are names of fields of the report.

    A satellite or a time that cannot be used is taken as not known, so that the message is not lost for it.
    """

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
        satellite_prn = _satellite_number(packet.get('satellite_prn')) or None  # no satellite has 0
        satellite_svid = _satellite_number(packet.get('satellite_svid'))
        if not self._is_time_given:
            self.timestamp = _time(packet.get('timestamp')) or self.timestamp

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
