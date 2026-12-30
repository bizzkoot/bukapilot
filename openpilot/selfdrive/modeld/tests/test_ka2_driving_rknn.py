#!/usr/bin/env python3
import json
import unittest
from pathlib import Path

import numpy as np

from openpilot.common.hardware import KA2

MODELD_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = MODELD_DIR / "models"


def find_model() -> Path | None:
  base = MODELS_DIR / "driving_supercombo.rknn"
  for p in (base, base.with_name(base.name + ".gz"), base.with_name(base.name + ".zst")):
    if p.exists():
      return p
  return None


class TestKa2DrivingRknn(unittest.TestCase):
  @unittest.skipUnless(KA2, "KA2 only")
  def test_smoke_init_run_and_reset(self):
    model = find_model()
    if model is None:
      self.skipTest("driving_supercombo.rknn(.gz) not present")
    if not (MODELD_DIR / "libka2_driving.so").exists():
      self.skipTest("libka2_driving.so not built")

    from openpilot.selfdrive.modeld.ka2_driving import DrivingRKNN

    runner = DrivingRKNN(model)
    new_img = np.zeros((2, 6, 128, 256), dtype=np.uint8)
    desire = np.zeros((8,), dtype=np.float16)
    traffic = np.array([0, 1], dtype=np.float16).reshape(1, 2)
    action = np.array([0.1, 0.4], dtype=np.float16).reshape(1, 2)

    runner.reset_state()
    out1 = runner.run(new_img, desire, traffic, action)
    self.assertEqual(out1.shape, (2580,))
    self.assertTrue(np.isfinite(out1).all())
    self.assertGreater(np.abs(out1).max(), 0.0)

    runner.reset_state()
    out2 = runner.run(new_img, desire, traffic, action)
    np.testing.assert_allclose(out1, out2, rtol=0, atol=1e-6)


class TestKa2ModelMetadata(unittest.TestCase):
  def _check(self, name: str, expected_size: int) -> None:
    meta = json.loads((MODELS_DIR / "ka2" / name).read_text())
    self.assertEqual(meta["output_size"], expected_size)
    self.assertLessEqual(max(v[1] for v in meta["output_slices"].values()), expected_size)
    self.assertTrue(meta.get("model_checkpoint"))

  def test_driving_metadata_contract(self):
    self._check("metadata.json", 2580)

  def test_dm_metadata_contract(self):
    self._check("dm_metadata.json", 553)
    self.assertTrue((MODELS_DIR / "ka2" / "dmonitoring_fp16.rknn.gz").stat().st_size > 1024)

  @unittest.skipUnless(KA2, "KA2 only")
  def test_dm_rknn_smoke(self):
    if not (MODELD_DIR / "librknn_runner.so").exists():
      self.skipTest("librknn_runner.so not built")
    from openpilot.selfdrive.modeld.ka2_dm import DMonitoringRKNN

    dm = DMonitoringRKNN(1928, 1208)
    frame = np.zeros(1208 * dm.stride, dtype=np.uint8)
    out, elapsed = dm.run(frame, np.zeros(3, dtype=np.float32), np.eye(3, dtype=np.float32))
    self.assertEqual(out.shape, (553,))
    self.assertTrue(np.isfinite(out).all())
    self.assertGreaterEqual(elapsed, 0.0)


if __name__ == "__main__":
  unittest.main()
