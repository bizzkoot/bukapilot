#!/usr/bin/env python3
"""Build the compact KA2 OSM index (speed limits + stop signs) from a Geofabrik PBF.

  PYTHONPATH=<pyosmium> python3 tools/osm/build_ka2_osm_index.py malaysia-singapore-brunei-latest.osm.pbf ka2_osm_my.bin

Layout (little endian):
  header : magic b'KA2OSM01' | u32 version | u32 cell_u32 | u32 n_cells | u32 n_segs | u32 n_stops
  cells  : n_cells * (i64 key | u32 seg_off | u32 seg_cnt)      key = lat_cell * 100000 + lon_cell
  segs   : n_segs  * (i32 lat1, lon1, lat2, lon2 | u8 speed_kph | u8 pad | u16 pad)   (micro-degrees)
  stops  : n_stops * (i32 lat, lon)
"""
import re
import struct
import sys
from collections import defaultdict

import osmium

CELL_MICRODEG = 2000          # 0.002 deg ~ 222 m
MICRO = 1_000_000
MAX_SEG_M = 120.0             # split long ways so a cell only holds nearby segments
MIN_POINT_M = 15.0            # drop polyline points closer than this
MAX_SPEED_KPH = 200

MS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(mph|km/h|kph)?", re.IGNORECASE)


def parse_maxspeed(value: str | None) -> int | None:
  m = MS_RE.search(value or "")
  if not m:
    return None
  speed = float(m.group(1))
  if (m.group(2) or "").lower() == "mph":
    speed *= 1.60934
  speed = int(round(speed))
  return speed if 5 <= speed <= MAX_SPEED_KPH else None


def _metres(a: tuple[float, float], b: tuple[float, float]) -> float:
  import math
  dlat = math.radians(b[0] - a[0]) * 6371007.2
  dlon = math.radians(b[1] - a[1]) * 6371007.2 * math.cos(math.radians((a[0] + b[0]) / 2))
  return math.hypot(dlat, dlon)


def _cells_for_segment(a, b):
  la0, lo0 = int(a[0] * MICRO) // CELL_MICRODEG, int(a[1] * MICRO) // CELL_MICRODEG
  la1, lo1 = int(b[0] * MICRO) // CELL_MICRODEG, int(b[1] * MICRO) // CELL_MICRODEG
  for la in range(min(la0, la1), max(la0, la1) + 1):
    for lo in range(min(lo0, lo1), max(lo0, lo1) + 1):
      yield la * 100000 + lo


def build(pbf_path: str, out_path: str) -> None:
  cells: dict[int, list[tuple[int, int, int, int, int]]] = defaultdict(list)
  stops: list[tuple[int, int]] = []
  way_count = 0

  for obj in osmium.FileProcessor(pbf_path, osmium.osm.WAY | osmium.osm.NODE).with_locations():
    if obj.is_node():
      if obj.tags.get("highway") == "stop":
        stops.append((int(round(obj.location.lat * MICRO)), int(round(obj.location.lon * MICRO))))
      continue

    speed = parse_maxspeed(obj.tags.get("maxspeed"))
    if speed is None or obj.tags.get("highway") is None:
      continue
    pts = [(n.location.lat, n.location.lon) for n in obj.nodes if n.location.valid()]
    if len(pts) < 2:
      continue
    way_count += 1

    # thin the polyline, then split into <= MAX_SEG_M pieces
    kept = [pts[0]]
    for p in pts[1:-1]:
      if _metres(kept[-1], p) >= MIN_POINT_M:
        kept.append(p)
    if _metres(kept[-1], pts[-1]) > 1.0:
      kept.append(pts[-1])
    if len(kept) < 2:
      kept = pts[:2]

    seg_start = kept[0]
    for p in kept[1:]:
      if _metres(seg_start, p) > MAX_SEG_M:
        _add_segment(cells, seg_start, p, speed)
        seg_start = p
    _add_segment(cells, seg_start, kept[-1], speed)

  _write(out_path, cells, stops)
  print(f"ways={way_count} cells={len(cells)} segs={sum(len(v) for v in cells.values())} stops={len(stops)}")


def _add_segment(cells, a, b, speed) -> None:
  rec = (int(round(a[0] * MICRO)), int(round(a[1] * MICRO)), int(round(b[0] * MICRO)), int(round(b[1] * MICRO)), speed)
  for key in _cells_for_segment(a, b):
    cells[key].append(rec)


def _write(out_path: str, cells, stops) -> None:
  keys = sorted(cells)
  seg_off, seg_records = 0, []
  index = []
  for key in keys:
    recs = cells[key]
    index.append((key, seg_off, len(recs)))
    seg_records.extend(recs)
    seg_off += len(recs)

  with open(out_path, "wb") as f:
    f.write(b"KA2OSM01")
    f.write(struct.pack("<IIIII", 1, CELL_MICRODEG, len(index), len(seg_records), len(stops)))
    for key, off, cnt in index:
      f.write(struct.pack("<qII", key, off, cnt))
    for la1, lo1, la2, lo2, speed in seg_records:
      f.write(struct.pack("<iiiiBBH", la1, lo1, la2, lo2, speed, 0, 0))
    for la, lo in stops:
      f.write(struct.pack("<ii", la, lo))


if __name__ == "__main__":
  if len(sys.argv) != 3:
    print(__doc__)
    raise SystemExit(1)
  build(sys.argv[1], sys.argv[2])
