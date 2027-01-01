"""CAMF A12–A15 coordinates and semi-axis lengths (kilometres)."""
import math


#: the semi-axis of code 0, in km. CAMF prints it rounded, as 0.216
_MIN_SEMI_AXIS = math.sqrt(1 / 2) * 6378.137 * math.pi / 0xFFFF
_MAX_SEMI_AXIS = 2500


def semi_axis(factor: int) -> float:
    """The length of one of the 32 codes, which grows by the same ratio from each to the next."""
    return math.exp(math.log(_MIN_SEMI_AXIS) + factor * math.log(_MAX_SEMI_AXIS / _MIN_SEMI_AXIS) / 31)


def refined_semi_axis(factor: int, eighths: int) -> float:
    """The length of a code, made shorter by so many eighths of its difference from that of the code before, or from 0."""
    length = semi_axis(factor)
    shorter = 0 if factor == 0 else semi_axis(factor - 1)
    return round(length - (length - shorter) * eighths / 8, 3)


def centre_latitude(code: float) -> float:
    return -90 + 180 / 0xFFFF * code


def centre_longitude(code: float) -> float:
    return -180 + 360 / 0x1FFFF * code
