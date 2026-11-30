"""Where the sky is seen from."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Place:
    """A point on the Earth, in degrees: latitude north, longitude east."""

    lat: float
    lon: float
