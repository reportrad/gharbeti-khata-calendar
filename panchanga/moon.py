"""
Which tithi runs at sunrise in Kathmandu, by calculation.

The committee calculates its tithis with the Surya Siddhanta, so this does too: modern astronomy moves the moment
a tithi changes by up to five hours. The result only checks what is read from the Panchanga and never replaces it.
"""
import math
from datetime import date
from typing import Tuple

TITHIS = 30
DEGREES_IN_TITHI = 360 / TITHIS

# The text's own numbers: whole turns in an age of 1,577,917,828 days
_DAYS_IN_AGE = 1577917828
_SUN_TURNS = 4320000
_MOON_TURNS = 57753336
_MOON_APOGEE_TURNS = 488203
_MOON_APOGEE_AT_START = 90.0
_SUN_APOGEE = 77.28  # moves one degree in about 31,000 years
_AGE_START = 588465.5  # Julian day of midnight in Ujjain on 18 February 3102 BC
_UJJAIN_EAST = 75.768

_KATHMANDU_NORTH, _KATHMANDU_EAST = 27.7172, 85.3240
_MINUTES_IN_DAY = 1440
_SUNRISE = 90.0  # the sun's centre on a flat horizon, as the Surya Siddhanta counts it

# Against the printed end times the calculated moment is right to about 20 minutes. This far away it is certain
_SURE_MINUTES = 60

# The text's table of 24 sines, one for each 3 degrees 45 minutes, of a circle with radius 3438
_SINES = (0, 225, 449, 671, 890, 1105, 1315, 1520, 1719, 1910, 2093, 2267, 2431, 2585, 2728, 2859, 2978, 3084, 3177,
          3256, 3321, 3372, 3409, 3431, 3438)
_RADIUS = 3438
_SINE_STEP = 3.75


def _sine(degrees: float) -> float:
    degrees %= 360
    sign = -1 if degrees > 180 else 1
    degrees %= 180
    step = min(degrees, 180 - degrees) / _SINE_STEP
    below = min(int(step), len(_SINES) - 2)
    return sign * (_SINES[below] + (_SINES[below + 1] - _SINES[below]) * (step - below)) / _RADIUS


def _arc_of_sine(sine: float) -> float:
    if sine < 0:
        return -_arc_of_sine(-sine)
    length = sine * _RADIUS
    above = next(i for i, value in enumerate(_SINES) if value >= length and i > 0)
    below = above - 1
    return (below + (length - _SINES[below]) / (_SINES[above] - _SINES[below])) * _SINE_STEP


def _true_place(mean: float, apogee: float, widest: float) -> float:
    """The mean place corrected for the circle the text puts the sun or moon on, `widest` degrees around."""
    sine = _sine(mean - apogee)
    circle = (widest - abs(sine) / 3) / 360
    return mean - _arc_of_sine(sine * circle)


def _turned(days: float, turns: int) -> float:
    return 360 * ((days * turns / _DAYS_IN_AGE) % 1)


def moon_from_sun(julian_day: float) -> float:
    """How far the moon is ahead of the sun, 0 to 360 degrees: every 12 degrees is one tithi."""
    days = julian_day + _UJJAIN_EAST / 360 - _AGE_START
    sun = _true_place(_turned(days, _SUN_TURNS), _SUN_APOGEE, widest=14)
    apogee = _MOON_APOGEE_AT_START + _turned(days, _MOON_APOGEE_TURNS)
    moon = _true_place(_turned(days, _MOON_TURNS), apogee, widest=32)
    return (moon - sun) % 360


def sunrise(day: date) -> float:
    """Julian day (universal time) of sunrise in Kathmandu, to about a minute."""
    midnight = day.toordinal() + 1721424.5
    around = midnight - _KATHMANDU_EAST / 360 + 0.25
    for _ in range(3):
        around = midnight + _sunrise_minutes(around) / _MINUTES_IN_DAY
    return around


def _sunrise_minutes(julian_day: float) -> float:
    """Minutes after midnight, universal time: the usual short formula for the sun's place."""
    days = julian_day - 2451545.0
    mean = math.radians((280.460 + 0.9856474 * days) % 360)
    anomaly = math.radians((357.528 + 0.9856003 * days) % 360)
    longitude = mean + math.radians(1.915 * math.sin(anomaly) + 0.020 * math.sin(2 * anomaly))
    tilt = math.radians(23.439 - 0.0000004 * days)
    height = math.asin(math.sin(tilt) * math.sin(longitude))
    right_ascension = math.atan2(math.cos(tilt) * math.sin(longitude), math.cos(longitude))
    clock_ahead = math.degrees((mean - right_ascension + math.pi) % (2 * math.pi) - math.pi)
    north = math.radians(_KATHMANDU_NORTH)
    half_day = math.degrees(math.acos((math.cos(math.radians(_SUNRISE)) - math.sin(north) * math.sin(height))
                                      / (math.cos(north) * math.cos(height))))
    return 4 * (180 - _KATHMANDU_EAST - clock_ahead - half_day)


def possible_tithis(day: date) -> Tuple[int, ...]:
    """
    The tithi running at sunrise, 1 to 30, with 16 and later in the dark half. When it changes within an hour of
    sunrise the calculation can't be sure, so the tithi on the other side of that change comes second.
    """
    place = moon_from_sun(sunrise(day)) / DEGREES_IN_TITHI
    running, part = int(place), place % 1
    other = running - 1 if part < 0.5 else running + 1
    minutes = min(part, 1 - part) * _MINUTES_IN_DAY
    possible = (running, other) if minutes <= _SURE_MINUTES else (running,)
    return tuple(tithi % TITHIS + 1 for tithi in possible)
