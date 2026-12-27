import json
import os
import tempfile
import unittest as ut

from openpilot.common import ka2_modeld_state as st


class TestKa2ModeldState(ut.TestCase):
  def setUp(self):
    self._tmp = tempfile.TemporaryDirectory()
    self._orig = st.STATE_PATH
    st.STATE_PATH = os.path.join(self._tmp.name, "ka2_modeld_state.json")

  def tearDown(self):
    st.STATE_PATH = self._orig
    self._tmp.cleanup()

  def test_defaults_when_missing(self):
    d = st.read()
    self.assertEqual(d["backend"], "")
    self.assertEqual(d["sha256"], "")
    self.assertEqual(d["loadSeconds"], 0.0)
    self.assertEqual(d["droppedFrames"], 0)

  def test_write_merges_and_roundtrips(self):
    st.write({"backend": "rknn", "model": "driving_supercombo.rknn.gz", "sha256": "e075747c", "loadSeconds": 1.23})
    d = st.read()
    self.assertEqual(d["backend"], "rknn")
    self.assertEqual(d["model"], "driving_supercombo.rknn.gz")
    self.assertEqual(d["sha256"], "e075747c")
    self.assertAlmostEqual(d["loadSeconds"], 1.23)
    st.write({"droppedFrames": 12})
    d = st.read()
    self.assertEqual(d["droppedFrames"], 12)
    self.assertEqual(d["model"], "driving_supercombo.rknn.gz")  # other fields are preserved
    st.write({"backend": "tinygrad_fallback"})
    d = st.read()
    self.assertEqual(d["backend"], "tinygrad_fallback")
    self.assertEqual(d["sha256"], "e075747c")
    with open(st.STATE_PATH, encoding="utf-8") as f:
      self.assertEqual(json.load(f)["backend"], "tinygrad_fallback")

  def test_parse_clamps_and_sanitizes(self):
    with open(st.STATE_PATH, "w", encoding="utf-8") as f:
      json.dump({"backend": 5, "model": ["x"], "sha256": "a" * 200, "loadSeconds": "bad", "droppedFrames": -3}, f)
    d = st.read()
    self.assertEqual(d["backend"], "")
    self.assertEqual(d["model"], "")
    self.assertEqual(d["sha256"], "a" * 64)  # long strings are truncated, not dropped
    self.assertEqual(d["loadSeconds"], 0.0)
    self.assertEqual(d["droppedFrames"], 0)  # negative counts clamp to 0

  def test_corrupt_file_falls_back_to_defaults(self):
    with open(st.STATE_PATH, "w", encoding="utf-8") as f:
      f.write("{not json")
    self.assertEqual(st.read(), dict(st.DEFAULT))


if __name__ == "__main__":
  ut.main()
