"""The values of a record that are not codes: times and places. A record has no null: what it does not know it leaves out."""
import math
from datetime import UTC, datetime
from typing import Any

from .tables import UNRECOGNIZED
from ..definitions.qzss.dcr.latitude_and_longitude import is_position
from ..reports.base import Coordinates

EARTH_RADIUS_KM = 6371.0088


def compact(**items: Any) -> dict[str, Any]:
    """The items that are not None."""
    return {key: value for key, value in items.items() if value is not None}


def utc(value: datetime, timespec: str = "auto") -> str:
    if value.tzinfo is None:
        raise ValueError("Naive datetime")
    return value.astimezone(UTC).isoformat(timespec=timespec).replace("+00:00", "Z")


def time(at: datetime | None, **more: Any) -> dict[str, Any]:
    """A time the message gives. One whose fields are not a time is not recognized."""
    return {"state": UNRECOGNIZED} if at is None else {"at": utc(at), **more}


def _rounded(degrees: float) -> float:
    return round(degrees, 6) + 0.0  # which makes -0.0 into 0.0


def dcr_position(raw: Coordinates) -> dict[str, Any]:
    if not is_position(raw):
        return {"state": UNRECOGNIZED}

    def degrees(negative: int, d: int, m: int, s: int) -> float:
        return _rounded((-1 if negative else 1) * (d + m / 60 + s / 3600))
    return {"latitude": degrees(raw["lat_ns"], raw["lat_d"], raw["lat_m"], raw["lat_s"]),
            "longitude": degrees(raw["lon_ew"], raw["lon_d"], raw["lon_m"], raw["lon_s"])}


def position(latitude: float, longitude: float) -> dict[str, float]:
    """A position that an offset can have moved over a pole or the 180th meridian."""
    if abs(latitude) > 90:
        latitude, longitude = math.copysign(180, latitude) - latitude, longitude + 180
    if not -180 <= longitude <= 180:
        longitude = (longitude + 180) % 360 - 180
    return {"latitude": _rounded(latitude), "longitude": _rounded(longitude)}


def ellipse(latitude: float, longitude: float, semi_major_axis: float, semi_minor_axis: float,
            azimuth: float) -> dict[str, float]:
    """An ellipse whose azimuth is in degrees from east to north, as in the CAMF.

    Its bearing is that of the major axis, clockwise from north, from 0 up to 180.
    """
    return {
        **position(latitude, longitude),
        "semi_major_axis_km": semi_major_axis,
        "semi_minor_axis_km": semi_minor_axis,
        "bearing_deg": round(90 - azimuth, 5) % 180,
    }


def moved(latitude: float, longitude: float, bearing: float, distance_km: float) -> tuple[float, float]:
    """The position at a distance from another, in a direction in degrees clockwise from north, on a sphere."""
    arc, heading, lat = distance_km / EARTH_RADIUS_KM, math.radians(bearing), math.radians(latitude)
    sine = math.sin(lat) * math.cos(arc) + math.cos(lat) * math.sin(arc) * math.cos(heading)
    turned = math.atan2(math.sin(heading) * math.sin(arc),
                        math.cos(lat) * math.cos(arc) - math.sin(lat) * math.sin(arc) * math.cos(heading))
    return math.degrees(math.asin(max(-1.0, min(1.0, sine)))), longitude + math.degrees(turned)
