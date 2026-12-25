import math
import os
import struct
import tempfile
import unittest

from openpilot.selfdrive.nav.osm_speed import OsmIndex, next_stop_distance

CELL = 2000
MICRO = 1_000_000


def _write_index(path, segs, stops):
  cells = {}
  for la1, lo1, la2, lo2, speed in segs:
    la_lo, la_hi = sorted((int(la1 * MICRO) // CELL, int(la2 * MICRO) // CELL))
    lo_lo, lo_hi = sorted((int(lo1 * MICRO) // CELL, int(lo2 * MICRO) // CELL))
    for la in range(la_lo, la_hi + 1):
      for lo in range(lo_lo, lo_hi + 1):
        cells.setdefault(la * 100000 + lo, []).append((la1, lo1, la2, lo2, speed))
  keys = sorted(cells)
  index, records, off = [], [], 0
  for key in keys:
    recs = cells[key]
    index.append((key, off, len(recs)))
    records.extend(recs)
    off += len(recs)
  with open(path, "wb") as f:
    f.write(b"KA2OSM01")
    f.write(struct.pack("<IIIII", 1, CELL, len(index), len(records), len(stops)))
    for key, o, c in index:
      f.write(struct.pack("<qII", key, o, c))
    for la1, lo1, la2, lo2, speed in records:
      f.write(struct.pack("<iiiiBBH", int(la1 * MICRO), int(lo1 * MICRO), int(la2 * MICRO), int(lo2 * MICRO), speed, 0, 0))
    for la, lo in stops:
      f.write(struct.pack("<ii", int(la * MICRO), int(lo * MICRO)))


class TestOsmIndex(unittest.TestCase):
  def setUp(self):
    self.dir = tempfile.mkdtemp()
    self.path = os.path.join(self.dir, "idx.bin")
    # a north-south road at lon 101.7000 with 60 kph, plus an east-west 40 kph road crossing it
    _write_index(self.path, [
      (3.1000, 101.7000, 3.1100, 101.7000, 60),
      (3.1050, 101.6950, 3.1050, 101.7050, 40),
    ], [(3.1045, 101.7000), (3.5000, 101.7000)])
    self.idx = OsmIndex(self.path)

  def tearDown(self):
    self.idx.close()
    for f in os.listdir(self.dir):
      os.unlink(os.path.join(self.dir, f))
    os.rmdir(self.dir)

  def test_index_is_available(self):
    self.assertTrue(self.idx.available)

  def test_match_north_south_road(self):
    self.assertEqual(self.idx.speed_limit_kph(3.1010, 101.70005, heading_deg=0.0), 60)

  def test_heading_picks_the_perpendicular_road(self):
    self.assertEqual(self.idx.speed_limit_kph(3.10505, 101.7000, heading_deg=90.0), 40)

  def test_no_match_off_road(self):
    self.assertIsNone(self.idx.speed_limit_kph(3.2000, 101.8000))

  def test_heading_filter_rejects_crossing_road(self):
    # sitting at the crossing, travelling north: the 40 kph east-west way must not win
    self.assertEqual(self.idx.speed_limit_kph(3.1050, 101.70002, heading_deg=0.0), 60)

  def test_stop_signs_near(self):
    near = self.idx.stop_signs_near(3.1045, 101.7000, radius_m=200.0)
    self.assertEqual(len(near), 1)
    self.assertEqual(self.idx.stop_signs_near(3.4000, 101.7000, radius_m=200.0), [])

  def test_missing_file_is_unavailable(self):
    idx = OsmIndex(os.path.join(self.dir, "nope.bin"))
    self.assertFalse(idx.available)
    self.assertIsNone(idx.speed_limit_kph(3.1, 101.7))
    self.assertEqual(idx.stop_signs_near(3.1, 101.7), [])

  def test_next_stop_distance_follows_the_route(self):
    route = [(3.1000, 101.7000), (3.1020, 101.7000), (3.1100, 101.7000)]
    cum = [0.0, 222.4, 1112.0]
    stops = [(3.1015, 101.7000)]
    ahead = next_stop_distance(stops, route, cum, start_distance=0.0)
    self.assertIsNotNone(ahead)
    self.assertAlmostEqual(ahead, 166.8, delta=25.0)

  def test_next_stop_distance_ignores_off_route_and_behind(self):
    route = [(3.1000, 101.7000), (3.1100, 101.7000)]
    cum = [0.0, 1112.0]
    off_route = [(3.1050, 101.7100)]           # ~1100 m east
    self.assertIsNone(next_stop_distance(off_route, route, cum, start_distance=0.0))
    behind = [(3.1010, 101.7000)]
    self.assertIsNone(next_stop_distance(behind, route, cum, start_distance=600.0))
    self.assertIsNotNone(next_stop_distance(behind, route, cum, start_distance=0.0))


if __name__ == '__main__':
  unittest.main()
