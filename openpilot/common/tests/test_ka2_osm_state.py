import json
import os
import tempfile
import time
import unittest as ut

from openpilot.common import ka2_osm_state as st


class TestKa2OsmState(ut.TestCase):
  def setUp(self):
    self._tmp = tempfile.TemporaryDirectory()
    self._orig = st.STATE_PATH
    st.STATE_PATH = os.path.join(self._tmp.name, "ka2_osm_state.json")
    st.clear()

  def tearDown(self):
    st.STATE_PATH = self._orig
    self._tmp.cleanup()
    st._cache["t"] = 0.0
    st._cache["data"] = dict(st.DEFAULT)

  def _fresh_read(self):
    return st.read(time.monotonic() + 10.0)

  def test_defaults(self):
    d = self._fresh_read()
    self.assertEqual(d["speedLimitKph"], 0)
    self.assertEqual(d["stopSignDistance"], -1.0)
    self.assertEqual(d["appliedCapKph"], 0)
    self.assertFalse(d["active"])

  def test_write_merges_and_roundtrips_cap_fields(self):
    st.write({"speedLimitKph": 90, "stopSignDistance": 12.5})
    st.write({"appliedCapKph": 90, "active": True})
    d = self._fresh_read()
    self.assertEqual(d["speedLimitKph"], 90)
    self.assertEqual(d["stopSignDistance"], 12.5)
    self.assertEqual(d["appliedCapKph"], 90)
    self.assertTrue(d["active"])
    st.write({"appliedCapKph": 0, "active": False})
    d = self._fresh_read()
    self.assertEqual(d["speedLimitKph"], 90)
    self.assertEqual(d["appliedCapKph"], 0)
    self.assertFalse(d["active"])

  def test_parse_clamps_and_sanitizes(self):
    with open(st.STATE_PATH, "w", encoding="utf-8") as f:
      json.dump({"speedLimitKph": 999, "appliedCapKph": -5, "active": "yes", "stopSignDistance": "bad"}, f)
    d = self._fresh_read()
    self.assertEqual(d["speedLimitKph"], 200)
    self.assertEqual(d["appliedCapKph"], 0)
    self.assertTrue(d["active"])
    self.assertEqual(d["stopSignDistance"], -1.0)

  def test_clear_resets(self):
    st.write({"speedLimitKph": 60, "appliedCapKph": 60, "active": True})
    st.clear()
    d = st.read(time.monotonic() + 10.0)
    self.assertEqual(d, dict(st.DEFAULT))


if __name__ == "__main__":
  ut.main()
