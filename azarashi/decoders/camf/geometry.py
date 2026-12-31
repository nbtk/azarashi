"""CAMF A12–A15 coordinates and semi-axis lengths (kilometres)."""
import math


#: CAMF Issue 1.2, 3.6.3. The documents print it as 0.216, which does not give the lengths of their tables
_MIN_SEMI_AXIS = math.sqrt(1 / 2) * 6378.137 * math.pi / 0xFFFF
_MAX_SEMI_AXIS = 2500


def semi_axis(factor: int) -> float:
    return math.exp(math.log(_MIN_SEMI_AXIS) + factor * math.log(_MAX_SEMI_AXIS / _MIN_SEMI_AXIS) / 31)


def centre_latitude(code: int) -> float:
    return -90 + 180 / 0xFFFF * code


def centre_longitude(code: int) -> float:
    return -180 + 360 / 0x1FFFF * code
