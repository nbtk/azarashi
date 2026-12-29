from datetime import datetime
from functools import reduce
from typing import Any

from ...definitions.galileo import ewss as layout
from ...definitions.ubx import RXM_SFRBX_HEADER, is_checksum_valid
from ...exceptions import AzarashiInvalidMessageError
from ...reports.camf import CAMF
from ...reports.ewss import EmergencyWarning
from ..camf.alert import AlertDecoder
from .inav import Part, are_in_a_row, is_e1b, part_of

_ENVELOPE = len(RXM_SFRBX_HEADER) + 2 + 2  # the header, the length and the checksum around a payload


class Decoder(AlertDecoder):
    """Decodes the eight UBX-RXM-SFRBX frames of one EWSS message, joined in the order they were received."""

    def __init__(self, sentence: bytes, *, timestamp: datetime) -> None:
        self.sentence = sentence
        self.timestamp = timestamp

    def decode(self) -> EmergencyWarning:
        frames = self._frames()
        parts = self._parts(frames)

        code = parts[layout.MESSAGE_CODE_PART].data >> (layout.PART_BITS - 4)
        if code != layout.MESSAGE_CODE:
            raise AzarashiInvalidMessageError(
                f'The Message is not EWSS: expected Message Code {layout.MESSAGE_CODE:04b}, but got {code:04b}',
                self)

        lrc = parts[layout.LRC_PART].data
        expected = reduce(lambda bits, part: bits ^ part.data, parts, lrc)  # lrc cancels itself out
        if lrc != expected:
            raise AzarashiInvalidMessageError(f'LRC Mismatch: expected {expected:05X}, but got {lrc:05X}', self)

        message = reduce(lambda bits, part: bits << layout.PART_BITS | part.data, parts, 0)
        self.message = message.to_bytes(layout.MESSAGE_BITS // 8, 'big')
        self._camf = int.from_bytes(layout.camf_of(self.message), 'big') >> 6
        self.camf = CAMF()
        self.extract_a_fields(self.camf)
        self.decode_a1_to_a11(self.camf, self.timestamp)
        self.decode_a12_to_a16(self.camf)
        self.decode_a17_to_a18(self.camf, has_ellipse=True)
        svid = frames[0][7]
        return EmergencyWarning(**self._params(), message_header=RXM_SFRBX_HEADER,
                                satellite_prn=svid, satellite_svid=svid)

    def _params(self) -> dict[str, Any]:
        return {name: value for name, value in self.__dict__.items() if not name.startswith('_')}

    def extract_camf(self, position: int, size: int) -> int:
        return self._camf >> (layout.CAMF_BITS - position - size) & ((1 << size) - 1)

    def _frames(self) -> list[bytes]:
        frames: list[bytes] = []
        start = 0
        while start < len(self.sentence):
            # the length is that of an empty payload when it is cut short
            end = start + _ENVELOPE + int.from_bytes(self.sentence[start + 4:start + 6], 'little')
            frames.append(self.sentence[start:end])
            start = end
        if len(frames) != layout.PARTS:
            raise AzarashiInvalidMessageError(
                f'An EWSS Message is {layout.PARTS} Galileo frames joined, but got {len(frames)}', self)
        for number, frame in enumerate(frames, 1):
            if (not frame.startswith(RXM_SFRBX_HEADER) or not is_e1b(frame) or frame[7] != frames[0][7]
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
