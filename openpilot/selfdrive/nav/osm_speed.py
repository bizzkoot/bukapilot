"""Local OSM speed-limit and stop-sign lookups for KA2.

Data comes from a compact index built on a laptop (`tools/osm/build_ka2_osm_index.py`)
and shipped to the device once — no network lookup at drive time.
"""
from __future__ import annotations

import bisect
import math
import mmap
import os
import struct

MAGIC = b"KA2OSM01"
HEADER_SIZE = 8 + 20
CELL_ENTRY = 16
SEG_ENTRY = 20
STOP_ENTRY = 8
MICRO = 1_000_000.0
EARTH_DEG_M = 111194.9

DEFAULT_INDEX_PATH = "/data/ka2_osm_my.bin"
MAX_MATCH_DIST_M = 18.0
MAX_HEADING_DIFF_DEG = 55.0


def _angle_diff(a: float, b: float) -> float:
  return abs((a - b + 180.0) % 360.0 - 180.0)


def _seg_metrics(lat: float, lon: float, la1: float, lo1: float, la2: float, lo2: float) -> tuple[float, float]:
  """Distance (m) from the point to the segment, plus the segment bearing (deg)."""
  cos_lat = math.cos(math.radians(lat))
  ax, ay = (la1 - lat) * EARTH_DEG_M, (lo1 - lon) * EARTH_DEG_M * cos_lat
  bx, by = (la2 - lat) * EARTH_DEG_M, (lo2 - lon) * EARTH_DEG_M * cos_lat
  dx, dy = bx - ax, by - ay
  length_sq = dx * dx + dy * dy
  t = 0.0 if length_sq <= 1e-9 else max(0.0, min(1.0, -(ax * dx + ay * dy) / length_sq))
  px, py = ax + t * dx, ay + t * dy
  bearing = (math.degrees(math.atan2(dy, dx)) + 360.0) % 360.0
  return math.hypot(px, py), bearing


class OsmIndex:
  """Memory-mapped speed-limit index + in-memory stop-sign nodes."""

  def __init__(self, path: str = DEFAULT_INDEX_PATH):
    self.available = False
    self._mm = None
    self._file = None
    self._keys: list[int] = []
    self._cells: list[tuple[int, int]] = []
    self._seg_base = 0
    self._stops: list[tuple[float, float]] = []
    self.cell_deg = 0.002
    self._load(path)

  def _load(self, path: str) -> None:
    try:
      self._file = open(path, "rb")  # noqa: SIM115 - kept open for the mmap lifetime
      self._mm = mmap.mmap(self._file.fileno(), 0, access=mmap.ACCESS_READ)
    except OSError:
      return
    if self._mm[:8] != MAGIC:
      self.close()
      return
    _version, cell_u, n_cells, n_segs, n_stops = struct.unpack_from("<IIIII", self._mm, 8)
    self.cell_deg = cell_u / MICRO
    self._seg_base = HEADER_SIZE + n_cells * CELL_ENTRY
    stops_base = self._seg_base + n_segs * SEG_ENTRY

    for i in range(n_cells):
      key, off, cnt = struct.unpack_from("<qII", self._mm, HEADER_SIZE + i * CELL_ENTRY)
      self._keys.append(key)
      self._cells.append((off, cnt))

    for i in range(n_stops):
      la, lo = struct.unpack_from("<ii", self._mm, stops_base + i * STOP_ENTRY)
      self._stops.append((la / MICRO, lo / MICRO))

    self.available = True

  def close(self) -> None:
    if self._mm is not None:
      self._mm.close()
      self._mm = None
    if self._file is not None:
      self._file.close()
      self._file = None
    self.available = False

  def speed_limit_kph(self, lat: float, lon: float, heading_deg: float | None = None,
                      max_dist_m: float = MAX_MATCH_DIST_M) -> int | None:
    """Posted limit of the way the car is on, or None when nothing matches."""
    if not self.available:
      return None
    lat_c, lon_c = int(lat / self.cell_deg), int(lon / self.cell_deg)
    best: tuple[float, int] | None = None
    for dlat in (-1, 0, 1):
      for dlon in (-1, 0, 1):
        key = (lat_c + dlat) * 100000 + (lon_c + dlon)
        idx = bisect.bisect_left(self._keys, key)
        if idx >= len(self._keys) or self._keys[idx] != key:
          continue
        off, cnt = self._cells[idx]
        base = self._seg_base + off * SEG_ENTRY
        for i in range(cnt):
          la1, lo1, la2, lo2, speed, _pad, _pad2 = struct.unpack_from("<iiiiBBH", self._mm, base + i * SEG_ENTRY)
          dist, bearing = _seg_metrics(lat, lon, la1 / MICRO, lo1 / MICRO, la2 / MICRO, lo2 / MICRO)
          if dist > max_dist_m:
            continue
          if heading_deg is not None:
            if min(_angle_diff(bearing, heading_deg), _angle_diff(bearing + 180.0, heading_deg)) > MAX_HEADING_DIFF_DEG:
              continue
          if best is None or dist < best[0]:
            best = (dist, speed)
    return best[1] if best is not None else None

  def stop_signs_near(self, lat: float, lon: float, radius_m: float = 250.0) -> list[tuple[float, float]]:
    if not self.available:
      return []
    cos_lat = math.cos(math.radians(lat))
    out = []
    for sla, slo in self._stops:
      dx = (sla - lat) * EARTH_DEG_M
      dy = (slo - lon) * EARTH_DEG_M * cos_lat
      if dx * dx + dy * dy <= radius_m * radius_m:
        out.append((sla, slo))
    return out


def next_stop_distance(stops: list[tuple[float, float]], route_points: list[tuple[float, float]],
                       route_cum: list[float], start_distance: float,
                       max_ahead_m: float = 250.0, max_offset_m: float = 15.0) -> float | None:
  """Distance along the route to the next stop node that actually lies on it."""
  if not stops or len(route_points) < 2:
    return None
  best: float | None = None
  for index in range(len(route_points) - 1):
    seg_start, seg_end = route_cum[index], route_cum[index + 1]
    if seg_end < start_distance or seg_start > start_distance + max_ahead_m:
      continue
    la1, lo1 = route_points[index]
    la2, lo2 = route_points[index + 1]
    cos_lat = math.cos(math.radians(la1))
    ax, ay = (la1 - 0) * EARTH_DEG_M, (lo1 - 0) * EARTH_DEG_M * cos_lat
    bx, by = (la2 - 0) * EARTH_DEG_M, (lo2 - 0) * EARTH_DEG_M * cos_lat
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    for sla, slo in stops:
      sx, sy = sla * EARTH_DEG_M, slo * EARTH_DEG_M * cos_lat
      t = 0.0 if length_sq <= 1e-9 else max(0.0, min(1.0, ((sx - ax) * dx + (sy - ay) * dy) / length_sq))
      off = math.hypot(sx - (ax + t * dx), sy - (ay + t * dy))
      if off > max_offset_m:
        continue
      along = seg_start + (seg_end - seg_start) * t
      if along < start_distance - 1.0:
        continue
      dist = max(along - start_distance, 0.0)
      if best is None or dist < best:
        best = dist
  return best
