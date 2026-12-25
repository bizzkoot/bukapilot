"""Sharp-curve lookahead from the route polyline.

No map data needed: the route geometry the app already ships has bearings, so a
sharp bend can be found by walking the polyline ahead of the current position.
"""
from __future__ import annotations

import math
from bisect import bisect_left
from dataclasses import dataclass

DEFAULT_LOOKAHEAD_M = 140.0
WINDOW_M = 12.0          # arc length used to measure a heading change
MIN_RADIUS_M = 60.0      # tighter than this counts as a sharp bend
MAX_LAT_ACCEL = 1.6      # comfortable lateral accel budget, m/s^2
MIN_TARGET_MPS = 6.0
MAX_TARGET_MPS = 30.0


@dataclass(frozen=True)
class SharpCurve:
  distance: float      # m from the current position to the start of the bend
  target_speed: float  # m/s
  radius: float        # m


def _angle_diff_deg(deg: float) -> float:
  return (deg + 180.0) % 360.0 - 180.0


def _heading_at(bearings: list[float], cumulative: list[float], s: float) -> float | None:
  if not bearings:
    return None
  index = bisect_left(cumulative, s)
  return bearings[min(max(index - 1, 0), len(bearings) - 1)]


def upcoming_sharp_curve(bearings: list[float], cumulative: list[float], start_distance: float,
                         lookahead_m: float = DEFAULT_LOOKAHEAD_M, window_m: float = WINDOW_M,
                         min_radius: float = MIN_RADIUS_M, max_lat_accel: float = MAX_LAT_ACCEL
                         ) -> SharpCurve | None:
  """Return the tightest sharp bend within lookahead_m ahead of start_distance."""
  if not bearings or len(cumulative) < 2:
    return None

  total = cumulative[-1]
  end = min(start_distance + lookahead_m, total)
  best: SharpCurve | None = None
  s = max(start_distance, 0.0)

  while s + window_m <= end:
    h0 = _heading_at(bearings, cumulative, s)
    h1 = _heading_at(bearings, cumulative, s + window_m)
    if h0 is None or h1 is None:
      break
    curvature = math.radians(abs(_angle_diff_deg(h1 - h0))) / window_m
    if curvature > 0.0:
      radius = 1.0 / curvature
      if radius < min_radius:
        target = min(MAX_TARGET_MPS, max(MIN_TARGET_MPS, math.sqrt(max_lat_accel / curvature)))
        candidate = SharpCurve(distance=max(s - start_distance, 0.0), target_speed=target, radius=radius)
        if best is None or candidate.target_speed < best.target_speed:
          best = candidate
    s += window_m

  return best
