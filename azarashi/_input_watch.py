"""What the commands say when no message comes: what the input has instead, and what to check."""
import re
import threading
from collections.abc import Callable, Collection
from typing import Any

from .decoders.galileo.inav import is_e1b
from .definitions.nmea import GARLM_HEADER, QZQSM_HEADER, checksum
from .definitions.qzss.ubx import GNSS_ID, L1S_SIGNAL_ID
from .definitions.ubx import DATA_AT, ENVELOPE, GNSS_ID_AT, RXM_SFRBX_HEADER, SIG_ID_AT, is_checksum_valid
from .streams.data_time import DataClock
from .streams.nmea import is_ewss

SECONDS = 60
_BLOCK = 65536  # bytes that are looked through at a time
#: bytes of the longest frame that is looked at. As many of a block are looked through again, as a frame can end in the next one
_LONGEST = 1024

#: the signal that carries each kind of message
_SIGNALS = {'DCR': 'L1S of QZSS', 'DCX': 'L1S of QZSS', 'EWSS': 'E1-B of Galileo'}

#: the sentences that carry each kind of message. A GARLM sentence of SAR carries none
_SENTENCES = {'DCR': QZQSM_HEADER, 'DCX': QZQSM_HEADER, 'EWSS': f'{GARLM_HEADER} of EWSS'}

_SENTENCE = re.compile(rb'(\$[A-Z]{5}),[ -#%-)+-~]*\*([0-9A-Fa-f]{2})')
_FRAME = re.compile(rb'\xb5\x62')


def _sentences(data: bytes) -> set[str]:
    """What the NMEA sentences with a right checksum are, each kind once."""
    return {_SENTENCES['EWSS'] if is_ewss(match[0].decode()) else match[1].decode()
            for match in _SENTENCE.finditer(data) if checksum(match[0][1:-3]) == int(match[2], 16)}


def _signals(data: bytes) -> set[str]:
    """What the UBX frames with a right checksum are, each kind once."""
    found: set[str] = set()
    for match in _FRAME.finditer(data):
        start = match.start()
        length = ENVELOPE + int.from_bytes(data[start + 4:start + 6], 'little')
        if length > _LONGEST:
            continue
        frame = data[start:start + length]
        kind = 'UBX'
        if frame.startswith(RXM_SFRBX_HEADER) and len(frame) > DATA_AT:
            kind = 'SFRBX'
            if (frame[GNSS_ID_AT], frame[SIG_ID_AT]) == (GNSS_ID, L1S_SIGNAL_ID):
                kind = _SIGNALS['DCR']
            elif is_e1b(frame):
                kind = _SIGNALS['EWSS']
        if kind not in found and len(frame) >= ENVELOPE and is_checksum_valid(frame):
            found.add(kind)
    return found


class InputWatch:
    """Passes a binary stream through, and looks at the data until it has what the chosen messages need.

    When it has not after a while, or at the end, tell is called once. EWSS has no message while there is no warning,
    so its signal and the time are looked for. That is done when the user named the kinds of messages, as many
    receivers in Japan are not set up for it.
    """

    def __init__(self, stream: Any, msg_format: str, message_types: Collection[str], named: bool,
                 tell: Callable[[str], None]) -> None:
        self._stream = stream
        self._msg_format = msg_format
        self._sentences = {_SENTENCES[kind] for kind in message_types}
        self._needed = [kind for kind in message_types if named or kind != 'EWSS']
        self._is_named = named
        self._tell = tell
        self._is_serial = hasattr(stream, 'baudrate')
        self._data = bytearray()
        self._has_data = False
        self._found: set[str] = set()
        self._clock = DataClock()
        self._is_over = False
        self._lock = threading.Lock()  # the timer runs in a thread of its own, as the reader waits for data
        self._timer = threading.Timer(SECONDS, self._tell_once, (f'in {SECONDS} seconds',))
        self._timer.daemon = True
        self._timer.start()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._stream, name)

    def read(self, *args: Any) -> bytes:
        return self._see(self._stream.read(*args))

    def read1(self, *args: Any) -> bytes:
        read1: Callable[..., bytes] | None = getattr(self._stream, 'read1', None)
        return self._see(read1(*args) if callable(read1) else self._stream.read(1))

    def readline(self) -> bytes:
        if not self._is_serial:
            return self._see(self._stream.readline())
        line = bytearray()  # readline() of a serial port would keep what has come to itself until the line ends
        while not line.endswith(b'\n') and (byte := self.read(1)):
            line += byte
        return bytes(line)

    def close(self) -> None:
        self._end()
        self._stream.close()

    def has_given(self, message_type: str) -> None:
        """Take note of a message that came. Only the signals of the other kinds that the user named are still looked for."""
        if self._is_over:
            return
        with self._lock:
            self._needed = [kind for kind in self._needed if _SIGNALS[kind] != _SIGNALS[message_type]]
            if self._msg_format != 'ublox' or not self._is_named or not self._needed:
                self._end()

    def tell_at_end(self) -> None:
        if self._has_data:
            self._tell_once('in the input')

    def _see(self, data: bytes) -> bytes:
        if not self._is_over and data:
            with self._lock:
                self._has_data = True
                self._data += data
                if len(self._data) >= _BLOCK:
                    self._look()
        return data

    def _look(self) -> None:
        data = bytes(self._data)
        self._found |= _sentences(data) | _signals(data)
        self._clock.read(data)
        del self._data[:-_LONGEST]
        if self._is_enough():
            self._end()

    def _end(self) -> None:
        self._is_over = True
        self._timer.cancel()
        self._data.clear()

    def _is_enough(self) -> bool:
        if self._msg_format == 'nmea':
            return bool(self._found & self._sentences)
        return self._msg_format == 'ublox' and not self._without_signal() and not self._is_time_missing()

    def _without_signal(self) -> list[str]:
        return [kind for kind in self._needed if _SIGNALS[kind] not in self._found]

    def _is_time_missing(self) -> bool:
        return 'EWSS' in self._needed and self._clock.utc is None

    def _tell_once(self, when: str) -> None:
        with self._lock:
            if self._is_over:
                return
            self._look()
            reason = None if self._is_over else self._reason()
            self._end()
        if reason is not None:
            what, seen = reason
            self._tell(f'no {what} {when}: {seen}')

    def _reason(self) -> tuple[str, str] | None:
        """What is missing, and what was seen with what to check. None when nothing can be said."""
        found = self._found
        if not self._has_data:
            return 'data', 'check ' + ('the connection and the power of the receiver' if self._is_serial else 'what sends it')
        if self._msg_format != 'nmea' and found & self._sentences:
            return 'message', 'the data has QZQSM or GARLM sentences; give nmea as the format'
        has_frames = bool(found & {'SFRBX', *_SIGNALS.values()})
        if self._msg_format != 'ublox' and has_frames:
            return 'message', 'the data has UBX-RXM-SFRBX; give ublox as the format'
        if self._msg_format not in ('nmea', 'ublox'):
            return None
        if not found:
            return 'message', 'the data is neither NMEA nor UBX; check the ' + ('baud rate (-b)' if self._is_serial else 'format')
        if self._msg_format == 'nmea':
            if self._sentences == {_SENTENCES['EWSS']}:  # none comes while there is no warning
                return None
            return 'message', 'the data has no QZQSM or GARLM sentence; check the antenna and the settings of the receiver'
        if not has_frames:
            return 'message', 'the data has no UBX-RXM-SFRBX; turn on its output in the receiver'
        if missing := self._without_signal():
            signals = ' and no '.join(dict.fromkeys(_SIGNALS[kind] for kind in missing))
            return f'signal for {", ".join(missing)}', (
                f'UBX-RXM-SFRBX has no {signals}; check the antenna, and that the receiver has the signal turned on')
        return 'time for EWSS', 'the data has no date and time; turn on the output of RMC or UBX-NAV-PVT in the receiver'
