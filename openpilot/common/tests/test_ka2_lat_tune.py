import unittest as ut

from openpilot.common import ka2_lat_tune as t


class TestKa2LatTune(ut.TestCase):
  def test_clamp_lookahead_range(self):
    self.assertEqual(t.clamp_lookahead("0.0"), "0.0")
    self.assertEqual(t.clamp_lookahead("0.10"), "0.10")
    self.assertEqual(t.clamp_lookahead("0.30"), "0.30")   # widened max
    self.assertEqual(t.clamp_lookahead("0.45"), "0.30")   # clamps to widened max
    self.assertEqual(t.clamp_lookahead("0.26"), "0.30")   # snaps to nearest allowed step
    self.assertEqual(t.clamp_lookahead("garbage"), "0.0")
    self.assertEqual(t.clamp_lookahead("-1"), "0.0")

  def test_clamp_delta_up_range(self):
    self.assertEqual(t.clamp_delta_up("3"), "3")
    self.assertEqual(t.clamp_delta_up("6"), "6")          # widened max
    self.assertEqual(t.clamp_delta_up("9"), "6")          # clamps to widened max
    self.assertEqual(t.clamp_delta_up("1"), "3")          # clamps to min
    self.assertEqual(t.clamp_delta_up("bad"), "3")

  def test_clamp_bool(self):
    self.assertEqual(t.clamp_bool("1"), "1")
    self.assertEqual(t.clamp_bool("0"), "0")
    self.assertEqual(t.clamp_bool(True), "1")
    self.assertEqual(t.clamp_bool("false"), "0")
    self.assertEqual(t.clamp_bool(""), "0")
    self.assertEqual(t.clamp_bool(None), "1")            # unset keeps the chime on


  def test_mads_enabled_defaults_off(self):
    self.assertEqual(t.clamp_bool(None), "1")
    self.assertEqual(t.BOOL_DEFAULTS.get("MadsEnabled"), "0")
    self.assertEqual(t.clamp_bool("1"), "1")
    self.assertEqual(t.clamp_bool("0"), "0")

  def test_clamp_highway_smoothing(self):
    self.assertEqual(t.clamp_highway_smoothing("0"), "0")      # off
    self.assertEqual(t.clamp_highway_smoothing("100"), "100")  # strongest
    self.assertEqual(t.clamp_highway_smoothing("150"), "0")    # out of range -> off (fail safe)
    self.assertEqual(t.clamp_highway_smoothing("-5"), "0")     # clamps to off
    self.assertEqual(t.clamp_highway_smoothing("garbage"), "0")
    self.assertEqual(t.clamp_highway_smoothing(None), "0")

  def test_cached_read_honours_ttl(self):
    calls = []
    original = t.read_lat_tune
    t.read_lat_tune = lambda: (calls.append(1) or {"HighwaySmoothingLevel": "0"})
    try:
      t._cache["t"], t._cache["v"] = 0.0, {}
      t.read_lat_tune_cached(10.0)
      t.read_lat_tune_cached(10.5)     # within TTL -> cached
      t.read_lat_tune_cached(12.0)     # past TTL -> re-read
      self.assertEqual(len(calls), 2)
    finally:
      t.read_lat_tune = original
      t._cache["t"], t._cache["v"] = 0.0, {}


if __name__ == "__main__":
  ut.main()
