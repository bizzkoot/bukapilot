import math
import unittest as ut

from openpilot.selfdrive.controls.lib.highway_correction_gain import (HighwayCorrectionGain, MAX_SETTING, MIN_SETTING,
                                                                     read_gain)

VEL = 30.0   # m/s, above SPEED_ON


class TestReadGain(ut.TestCase):
  def test_mapping(self):
    self.assertEqual(read_gain({"HighwaySmoothingLevel": "0"}), 1.0)          # off
    self.assertAlmostEqual(read_gain({"HighwaySmoothingLevel": "50"}), 0.55)
    self.assertAlmostEqual(read_gain({"HighwaySmoothingLevel": "100"}), MIN_SETTING / MAX_SETTING)
    self.assertEqual(read_gain({}), 1.0)                                      # unset = off
    self.assertEqual(read_gain({"HighwaySmoothingLevel": "garbage"}), 1.0)
    self.assertEqual(read_gain({"HighwaySmoothingLevel": "150"}), 1.0)        # out of range = off


class TestHighwayCorrectionGain(ut.TestCase):
  def test_off_is_strict_pass_through(self):
    for c in (0.0, 1e-4, -3e-3):
      self.assertEqual(HighwayCorrectionGain().update(c, VEL, True, 1.0, False, None), c)

  def test_bypass_fades_to_pass_through(self):
    h = HighwayCorrectionGain()
    for _ in range(60):
      out = h.update(2e-3, VEL, True, 0.1, True, None)
    self.assertEqual(out, 2e-3)
    self.assertEqual(h.bypass_weight, 0.0)

  def test_steering_limited_blocks_blend(self):
    h = HighwayCorrectionGain()
    for _ in range(120):
      out = h.update(2e-3, VEL, True, 0.1, False, None, steering_limited=True)
    self.assertEqual(out, 2e-3)
    self.assertEqual(h.limit_recovery, 0.0)

  def test_inactive_resets(self):
    h = HighwayCorrectionGain()
    h.update(1e-3, VEL, True, 0.1, False, None)
    self.assertEqual(h.update(5e-3, VEL, False, 0.1, False, None), 5e-3)
    self.assertEqual(h.weight, 0.0)

  def test_below_speed_threshold_does_nothing(self):
    h = HighwayCorrectionGain()
    for _ in range(120):
      out = h.update(2e-3, 5.0, True, 0.1, False, None)
    self.assertEqual(out, 2e-3)

  def test_small_weave_is_damped(self):
    # A real weave sits well inside the deviation gate: amplitude picked so the
    # lateral-accel deviation (~0.02 m/s^2) stays under LAT_ACCEL_ON (0.25).
    # 3000 ticks lets curve_level settle — its startup offset alone trips the gate.
    h = HighwayCorrectionGain()
    inputs, outputs = [], []
    for i in range(3000):
      c = 1e-3 + 2e-5 * math.sin(i * math.pi / 30)
      inputs.append(c)
      outputs.append(h.update(c, VEL, True, 0.1, False, None))
    in_amp = (max(inputs[-300:]) - min(inputs[-300:])) / 2
    out_amp = (max(outputs[-300:]) - min(outputs[-300:])) / 2
    self.assertLess(out_amp, 0.5 * in_amp)


if __name__ == "__main__":
  ut.main()
