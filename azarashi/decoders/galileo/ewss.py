import re
from datetime import datetime
from functools import reduce
from typing import Any

from ...definitions.galileo import ewss as layout
from ...definitions.nmea import GARLM_HEADER, checksum
from ...definitions.ubx import ENVELOPE, RXM_SFRBX_HEADER, SV_ID_AT, is_checksum_valid
from ...exceptions import AzarashiInvalidMessageError
from ...reports.camf import CAMF
from ...reports.ewss import EmergencyWarning
from ..camf.alert import AlertDecoder
from .inav import Part, are_in_a_row, is_e1b, part_of

#: the 160 bits of a message in a sentence: 60 in the field of the beacon, 4 in that of the code, and 96 in the body
_BEACON_DIGITS, _BODY_DIGITS = 15, 24
HEX_DIGITS = layout.MESSAGE_BITS // 4
_GARLM = re.compile(r'\$GARLM,([0-9A-Fa-f]*),([0-9]{6}(?:\.[0-9]+)?|),([0-9A-Fa-f]),([0-9A-Fa-f]*)\*([0-9A-Fa-f]{2})')


def _time_of_day(time: datetime) -> str:
    return f'{time:%H%M%S}.{time.microsecond // 10000:02}'


def _garlm(message: bytes, time: str) -> str:
    digits = message.hex().upper()
    code = digits[_BEACON_DIGITS]
    sentence = f'{GARLM_HEADER},{digits[:_BEACON_DIGITS]},{time},{code},{digits[_BEACON_DIGITS + 1:]}'
    return f'{sentence}*{checksum(sentence[1:]):02X}'


class _MessageDecoder(AlertDecoder):
    """Decodes the 160 bits of a message, wherever they come from."""

    def __init__(self, sentence: str | bytes, *, timestamp: datetime) -> None:
        self.sentence = sentence
        self.timestamp = timestamp

    def _report(self, message: int, time: str, **source: Any) -> EmergencyWarning:
        parts = [message >> layout.MESSAGE_BITS - layout.PART_BITS * number & (1 << layout.PART_BITS) - 1
                 for number in range(1, layout.PARTS + 1)]
        self._check_code(parts[layout.MESSAGE_CODE_PART] >> (layout.PART_BITS - 4))
        lrc = parts[layout.LRC_PART]
        expected = reduce(lambda bits, part: bits ^ part, parts, lrc)  # the parts have the LRC too, and it cancels itself out
        if lrc != expected:
            raise AzarashiInvalidMessageError(f'LRC Mismatch: expected {expected:05X}, but got {lrc:05X}', self)

        self.message = message.to_bytes(layout.MESSAGE_BITS // 8, 'big')
        self._camf = int.from_bytes(layout.camf_of(self.message), 'big') >> 6
        self.camf = CAMF()
        self.extract_a_fields(self.camf)
        self.decode_a1_to_a11(self.camf, self.timestamp)
        self.decode_a12_to_a16(self.camf)
        self.decode_a17_to_a18(self.camf, has_ellipse=True)
        return EmergencyWarning(**self._params(), nmea=_garlm(self.message, time), **source)

    def _check_code(self, code: int) -> None:
        if code != layout.MESSAGE_CODE:
            raise AzarashiInvalidMessageError(
                f'The Message is not EWSS: expected Message Code {layout.MESSAGE_CODE:04b}, but got {code:04b}', self)

    def _params(self) -> dict[str, Any]:
        return {name: value for name, value in self.__dict__.items() if not name.startswith('_')}

    def extract_camf(self, position: int, size: int) -> int:
        return self._camf >> (layout.CAMF_BITS - position - size) & ((1 << size) - 1)


class SentenceDecoder(_MessageDecoder):
    """Decodes a $GARLM sentence, which does not tell the satellite."""

    sentence: str

    def decode(self) -> EmergencyWarning:
        match = _GARLM.fullmatch(self.sentence)
        if match is None:
            raise AzarashiInvalidMessageError('Invalid Sentence', self)
        beacon, time, code, body, transmitted = match.groups()
        expected = checksum(self.sentence[1:-3])
        if int(transmitted, 16) != expected:
            raise AzarashiInvalidMessageError(f'Checksum Mismatch: expected {expected:02X}, but got {transmitted.upper()}', self)
        self._check_code(int(code, 16))  # before the lengths, which differ in the messages of SAR
        if len(beacon) != _BEACON_DIGITS or len(body) != _BODY_DIGITS:
            raise AzarashiInvalidMessageError(
                f'An EWSS Message is {_BEACON_DIGITS} and {_BODY_DIGITS} Hex Digits, but got {len(beacon)} and {len(body)}', self)
        return self._report(int(beacon + code + body, 16), time, message_header=GARLM_HEADER)


class HexDecoder(_MessageDecoder):
    """Decodes the 40 hexadecimal digits of a message, which do not tell the satellite either."""

    sentence: str

    def decode(self) -> EmergencyWarning:
        if re.fullmatch(f'[0-9A-Fa-f]{{{HEX_DIGITS}}}', self.sentence) is None:
            raise AzarashiInvalidMessageError('Invalid Message', self)
        return self._report(int(self.sentence, 16), _time_of_day(self.timestamp))


class PacketDecoder(_MessageDecoder):
    """Decodes the message of a UDP packet."""

    def decode(self, message: bytes, satellite_prn: int | None, satellite_svid: int | None) -> EmergencyWarning:
        return self._report(int.from_bytes(message, 'big'), _time_of_day(self.timestamp),
                            satellite_prn=satellite_prn, satellite_svid=satellite_svid)


class Decoder(_MessageDecoder):
    """Decodes the eight UBX-RXM-SFRBX frames of one EWSS message, joined in the order they were received."""

    sentence: bytes

    def decode(self) -> EmergencyWarning:
        frames = self._frames()
        message = reduce(lambda bits, part: bits << layout.PART_BITS | part.data, self._parts(frames), 0)
        svid = frames[0][SV_ID_AT]
        return self._report(message, _time_of_day(self.timestamp), message_header=RXM_SFRBX_HEADER, satellite_prn=svid, satellite_svid=svid)

    def _frames(self) -> list[bytes]:
        frames: list[bytes] = []
        start = 0
        while start < len(self.sentence):
            # the length is that of an empty payload when it is cut short
            end = start + ENVELOPE + int.from_bytes(self.sentence[start + 4:start + 6], 'little')
            frames.append(self.sentence[start:end])
            start = end
        if len(frames) != layout.PARTS:
            raise AzarashiInvalidMessageError(
                f'An EWSS Message is {layout.PARTS} Galileo frames joined, but got {len(frames)}', self)
        for number, frame in enumerate(frames, 1):
            if (not frame.startswith(RXM_SFRBX_HEADER) or not is_e1b(frame) or frame[SV_ID_AT] != frames[0][SV_ID_AT]
                    or not is_checksum_valid(frame)):
                raise AzarashiInvalidMessageError(
                    f'Frame {number} is not an E1-B Frame of the Same Satellite with a Right Checksum', self)
        return frames

    def _parts(self, frames: list[bytes]) -> list[Part]:
        parts: list[Part] = []
        for number, frame in enumerate(frames, 1):
            part = part_of(frame)
            if part is None or not part.is_long or part.starts is not (number == 1):
                raise AzarashiInvalidMessageError(f'Frame {number} does not carry Part {number} of an EWSS Message', self)
            parts.append(part)
        if not are_in_a_row(parts):  # the LRC does not show it, as it is the same in any order of the parts
            raise AzarashiInvalidMessageError('The Frames are not Eight Pages in a Row', self)
        return parts
