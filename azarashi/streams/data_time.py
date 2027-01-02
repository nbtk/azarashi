"""The time that the data of a receiver gives. It is the same whenever the data is read."""
import re
import struct
import time
from datetime import UTC, datetime, timedelta

from .state import ReaderStore
from ..definitions.nmea import checksum
from ..definitions.ubx import is_checksum_valid

#: the NMEA sentence RMC (time, status, position, speed, course, date) or a UBX-NAV-PVT frame
_REPORTED = re.compile(rb'\$[A-Z]{2}RMC,(\d\d)(\d\d)(\d\d)(?:\.\d*)?,(?:[^,*]*,){7}(\d\d)(\d\d)(\d\d),[^$*]*\*([0-9A-F]{2})'
                       rb'|\xb5\x62\x01\x07\x5c\x00.{94}', re.DOTALL)
#: seconds without a new time after which the clock of the computer goes on from the last one
LONGEST_SILENCE = 10
#: a receiver can begin with a date long past, and one that is far ahead is a mistake
YEARS = range(2017, 2100)
#: bytes between two frames that are kept to look for the time in them
LONGEST_PASSED_OVER = 65536


class DataClock:
    """The time of a stream, by the date and time that the receiver reports in its data."""

    def __init__(self) -> None:
        self.utc: datetime | None = None  # the last one
        self._read_at = 0.0  # when it was read
        self._passed_over = bytearray()  # what was read since the last SFRBX frame: the time is there

    def now(self) -> datetime | None:
        if self.utc is None:
            return None
        silence = time.monotonic() - self._read_at
        return self.utc + timedelta(seconds=silence) if silence > LONGEST_SILENCE else self.utc

    def read(self, data: bytes | bytearray) -> None:
        """Take the last date and time in the data between two frames, or in a line."""
        position = 0
        while match := _REPORTED.search(data, position):
            utc = _sentence_time(match) if match[1] else _frame_time(match[0])
            if utc is not None and utc.year in YEARS:
                self.utc = utc
                self._read_at = time.monotonic()
                position = match.end()
            else:
                position = match.start() + 1  # it can be cut off, and the next one be in what was taken for its rest

    def pass_over(self, data: bytes) -> None:
        """Keep data that is not of an SFRBX frame until read_passed_over(), as a frame with the time comes in parts."""
        self._passed_over += data
        if len(self._passed_over) >= LONGEST_PASSED_OVER:
            self.read_passed_over()

    def read_passed_over(self) -> None:
        self.read(self._passed_over)
        self._passed_over.clear()


def _sentence_time(match: re.Match[bytes]) -> datetime | None:
    if checksum(match[0][1:-3]) != int(match[7], 16):
        return None
    hour, minute, second, day, month, year = (int(match[i]) for i in range(1, 7))
    return _utc(2000 + year if year < 80 else 1900 + year, month, day, hour, minute, second)


def _frame_time(frame: bytes) -> datetime | None:
    year, month, day, hour, minute, second, valid = struct.unpack_from('<H6B', frame, 10)
    is_valid = valid & 0b11 == 0b11 and is_checksum_valid(frame)  # the date and the time
    return _utc(year, month, day, hour, minute, second) if is_valid else None


def _utc(year: int, month: int, day: int, hour: int, minute: int, second: int) -> datetime | None:
    try:
        return datetime(year, month, day, hour, minute, tzinfo=UTC) + timedelta(seconds=second)  # 60 in a leap second
    except (ValueError, OverflowError):  # the latter for a leap second at the end of the year 9999
        return None


data_clocks: ReaderStore[DataClock] = ReaderStore(DataClock)
