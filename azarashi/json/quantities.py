"""The numbers that codes stand for."""
from collections.abc import Mapping
from itertools import pairwise
from typing import TypeAlias

Range: TypeAlias = tuple[float | None, float | None]  # (lower, upper), None where it is open


def _up_to(*edges: float, floor: float | None = None) -> dict[int, Range]:
    """Contiguous ranges up to each edge: the first from the floor, or from nothing, the last without end."""
    rows: list[Range] = [(floor, edges[0]), *pairwise(edges), (edges[-1], None)]
    return dict(enumerate(rows))


def _from(*edges: float, floor: float | None = None) -> dict[int, Range]:
    """Contiguous ranges from each edge, the last without end; a floor adds a first range below them."""
    rows: list[Range] = [] if floor is None else [(floor, edges[0])]
    rows += pairwise(edges)
    rows.append((edges[-1], None))
    return dict(enumerate(rows))


#: the codes of a table that are one number, those that are a range, and the UCUM unit, None for a number without one
Profile: TypeAlias = tuple[Mapping[int, float], Mapping[int, Range], str | None]

PROFILES: dict[str, Profile] = {
    "qzss.dcr.depth_of_hypocenter": ({i: i for i in range(501)}, {501: (500, None)}, "km"),
    "qzss.dcr.eew_magnitude": ({i: i / 10 for i in range(1, 101)}, {101: (10, None)}, None),
    "qzss.dcr.hypocenter_magnitude": ({i: i / 10 for i in range(1, 101)}, {101: (10, None), 126: (8, None)}, None),
    "qzss.dcr.tsunami_height": (
        {},
        {1: (None, 0.2), 2: (0.2, 1), 3: (1, 3), 4: (3, 5), 5: (5, 10), 6: (10, None)},
        "m",
    ),
    "qzss.dcr.northwest_pacific_tsunami_height": (
        {},
        {1: (0.3, 1), 2: (1, 3), 3: (3, 5), 4: (5, 10), 508: (10, None)},
        "m",
    ),
    "qzss.dcr.typhoon_central_pressure": ({i: i for i in range(1101)}, {}, "hPa"),
    "qzss.dcr.typhoon_maximum_wind_speed": ({i: i for i in range(15, 106)}, {}, "m/s"),
    "qzss.dcr.typhoon_maximum_gust_wind_speed": ({i: i for i in range(15, 106)}, {}, "m/s"),
    "qzss.dcr.expected_ash_fall_time": ({i: i for i in range(1, 7)}, {}, "h"),
    "qzss.dcr.typhoon_elapsed_time_from_reference_time": ({i: i for i in range(128)}, {}, "h"),
    "camf.a8_hazard_duration": ({}, {1: (None, 6), 2: (6, 12), 3: (12, 24)}, "h"),
    # the details of B4 that are ranges, by the numbers in their names
    "camf.d1_magnitude_on_richter_scale": ({}, _from(1, 2, 3, 4, 5, 6, 7, 8, 9), None),
    "camf.d5_wave_height": ({}, _up_to(0.5, 1, 1.5, 2, 3, 5, 10), "m"),
    "camf.d6_temperature_range": ({}, _up_to(*range(-30, 36, 5), 45), "Cel"),
    "camf.d8_wind_speed": ({}, _up_to(1, 6, 12, 20, 31, 40, 51, 62, 75, 89, 103, 118, floor=0), "km/h"),
    "camf.d9_rainfall_amounts": ({}, _up_to(2.5, 7.5, 10, 20, 30, 50, 80), "mm/h"),
    "camf.d13_visibility": ({}, _up_to(20, 200, 500, 1000, 2000, 4000, 10000, 20000, 50000), "m"),
    "camf.d14_snow_depth": ({}, _up_to(*range(20, 601, 20), floor=0), "cm"),
    "camf.d26_number_of_cases_per_100000_inhabitants": (
        {},
        {
            **dict(enumerate(((0, 9), (10, 20), (21, 50), (51, 70), (71, 100), (101, 125), (126, 150),
                             (151, 175), (176, 200), (201, 250), (251, 300), (301, 350), (351, 400),
                             (401, 450), (451, 500), (501, 750)))),
            16: (751, 1000),
            17: (1000, None),
            18: (2000, None),
            19: (3000, None),
            20: (5000, None),
        },
        None,
    ),
    "camf.d27_noise_range": ({}, _up_to(45, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, floor=40), "dB"),
    "camf.d29_outage_estimated_duration": (
        {},
        _from(30, 45, 60, 90, 120, 180, 240, 300, 600, 1440, 2880, 10080, floor=0),
        "min",
    ),
}


def number(table: str, code: int) -> dict[str, float | str]:
    """The number of a code: value, or min and max, each left out where the range is open, and the unit."""
    if table not in PROFILES:
        return {}
    scalars, ranges, unit = PROFILES[table]
    found: dict[str, float | str] = {}
    if code in scalars:
        found["value"] = scalars[code]
    elif code in ranges:
        found = {key: edge for key, edge in zip(("min", "max"), ranges[code], strict=True) if edge is not None}
    if found and unit is not None:
        found["unit"] = unit
    return found
