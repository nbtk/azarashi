"""The time that the data of a receiver gives. It is the same whenever the data is read."""
import re
import struct
import time
from datetime import UTC, datetime, timedelta

from .state import ReaderStore
from ..definitions.ubx import is_checksum_valid

#: the NMEA sentence RMC (time, status, position, speed, course, date) or a UBX-NAV-PVT frame
_REPORTED = re.compile(rb'\$[A-Z]{2}RMC,(\d\d)(\d\d)(\d\d)(?:\.\d*)?,(?:[^,*]*,){7}(\d\d)(\d\d)(\d\d),[^$*]*\*([0-9A-F]{2})'
                       rb'|\xb5\x62\x01\x07\x5c\x00.{94}', re.DOTALL)
#: seconds without a new time after which the clock of the computer goes on from the last one
LONGEST_SILENCE = 10
#: seconds from one time that a receiver reports to the next. After a longer step, or one back, its clock counts as set:
#: data can be missing in between too
LONGEST_STEP = 6
#: seconds that the times can fall behind the clock of the computer. When they fall behind by more, the program was slow to
#: read them, or the clock of the receiver was set back while data was missing
LONGEST_LAG = 15


class DataClock:
    """The time of a stream, by the date and time that the receiver reports in its data."""

    def __init__(self) -> None:
        self.passed_over = bytearray()  # what was read since the last frame: the time is there
        self.utc: datetime | None = None  # the last one
        self.times_set = 0
        self.times_behind = 0
        self.message_sent: datetime | None = None  # when the message handed out was sent, if it is one of an earlier time
        self._read = 0.0  # when the last time was read

    def now(self) -> datetime | None:
        if self.message_sent is not None:
            return self.message_sent
        if self.utc is None:
            return None
        silence = time.monotonic() - self._read
        return self.utc + timedelta(seconds=silence) if silence > LONGEST_SILENCE else self.utc

    def read(self, data: bytes | bytearray) -> None:
        """Take the last date and time in the data between two frames, or in a line."""
        before = self.utc
        for match in _REPORTED.finditer(data):
            utc = _sentence_time(match) if match[1] else _frame_time(match[0])
            if utc is not None and utc.year >= 2017:  # a receiver can begin with a date long past
                if self.utc is None or not 0 <= (utc - self.utc).total_seconds() <= LONGEST_STEP:
                    self.times_set += 1
                self.utc = utc
        if self.utc is not None and self.utc is not before:
            last_read, self._read = self._read, time.monotonic()
            if before is not None and self._read - last_read - (self.utc - before).total_seconds() > LONGEST_LAG:
                self.times_behind += 1


def _sentence_time(match: re.Match[bytes]) -> datetime | None:
    checksum = 0
    for byte in match[0][1:-3]:
        checksum ^= byte
    hour, minute, second, day, month, year = (int(match[i]) for i in range(1, 7))
    return _utc(2000 + year if year < 80 else 1900 + year, month, day, hour, minute, second) if checksum == int(match[7], 16) else None


def _frame_time(frame: bytes) -> datetime | None:
    year, month, day, hour, minute, second, valid = struct.unpack_from('<H6B', frame, 10)
    is_valid = valid & 0b11 == 0b11 and is_checksum_valid(frame)  # the date and the time
    return _utc(year, month, day, hour, minute, second) if is_valid else None


def _utc(year: int, month: int, day: int, hour: int, minute: int, second: int) -> datetime | None:
    try:
        return datetime(year, month, day, hour, minute, tzinfo=UTC) + timedelta(seconds=second)  # 60 in a leap second
    except ValueError:
        return None


data_clocks: ReaderStore[DataClock] = ReaderStore(DataClock)
