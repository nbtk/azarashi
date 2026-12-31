"""GPS time, which the L1S archive stamps each message with."""
from datetime import UTC, datetime

GPS_EPOCH = datetime(1980, 1, 6, tzinfo=UTC)
SECONDS_PER_WEEK = 7 * 24 * 3600

#: how far GPS time runs ahead of UTC, from each instant on. A new leap second is added here
GPS_UTC_OFFSETS: tuple[tuple[datetime, int], ...] = (
    (datetime(2017, 1, 1, tzinfo=UTC), 18),
)
