"""GPS time, by which the satellites send their signals."""
from datetime import UTC, datetime

GPS_EPOCH = datetime(1980, 1, 6, tzinfo=UTC)
SECONDS_PER_WEEK = 7 * 24 * 3600

#: how far GPS time runs ahead of UTC, from each instant on. A new leap second is added here
GPS_UTC_OFFSETS: tuple[tuple[datetime, int], ...] = (
    (datetime(2017, 1, 1, tzinfo=UTC), 18),
)


def gps_seconds(utc: datetime) -> float:
    """The seconds from the beginning of GPS time to a UTC instant. One before GPS_UTC_OFFSETS begins has its first offset."""
    offset = next((offset for since, offset in reversed(GPS_UTC_OFFSETS) if utc >= since), GPS_UTC_OFFSETS[0][1])
    return (utc - GPS_EPOCH).total_seconds() + offset
