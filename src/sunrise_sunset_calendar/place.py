"""Where the sky is seen from."""

from __future__ import annotations

import math
from dataclasses import dataclass

# Sunrise and sunset: the sun's centre 0.8333° below a sea-level horizon (34′ of refraction plus its
# 16′ radius, as the US Naval Observatory defines them)
SUNRISE_ALTITUDE = -0.8333
# How far the horizon sinks below eye level, in degrees per square root of a metre of height: the
# geometric dip, less what refraction gives back (1.76′·√h)
DIP_PER_ROOT_METRE = 1.76 / 60
# The highest an observer can be: at 9,000 m the horizon is 2.8° down, so sunrise stays above -4°,
# where blue hour ends and golden hour starts
MAX_ELEVATION = 9000


@dataclass(frozen=True)
class Place:
    """A point on the Earth, in degrees (latitude north, longitude east), and the observer's height in
    metres above the horizon they see: a tenth floor or a sea cliff, not the altitude of a plain."""

    lat: float
    lon: float
    elev: int = 0

    @property
    def dip(self) -> float:
        """Degrees the horizon lies below eye level."""
        return DIP_PER_ROOT_METRE * math.sqrt(self.elev)

    @property
    def horizon(self) -> float:
        """The altitude of the sun's centre at sunrise and sunset, lowered by the dip."""
        return SUNRISE_ALTITUDE - self.dip
