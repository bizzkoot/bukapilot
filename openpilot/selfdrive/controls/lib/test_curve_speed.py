import math
import unittest

from openpilot.selfdrive.controls.lib.curve_speed import CurveSpeedController, clamp_max_lat_accel


class TestCurveSpeedController(unittest.TestCase):
  def setUp(self):
    self.dt = 0.05  # 20 Hz model rate
    self.csc = CurveSpeedController(self.dt)

  def _run(self, steps, curvature, v_ego=20.0, v_cruise=20.0, **kwargs):
    out = v_cruise
    for _ in range(steps):
      out = self.csc.update(curvature, v_ego, v_cruise, **kwargs)
      v_ego = out
    return out

  def test_disabled_is_noop(self):
    out = self._run(40, 1.0 / 65.0, v_ego=22.0, v_cruise=22.0, enabled=False)
    self.assertEqual(out, 22.0)
    self.assertFalse(self.csc.active)

  def test_straight_road_no_slowdown(self):
    out = self._run(40, 0.001, v_ego=25.0, v_cruise=25.0, enabled=True)
    self.assertEqual(out, 25.0)
    self.assertFalse(self.csc.active)

  def test_sharp_r65m_bend_slows_down(self):
    curvature = 1.0 / 65.0
    max_lat = 1.8
    expected = math.sqrt(max_lat / curvature)  # ~10.8 m/s (~39 km/h)
    out = self._run(200, curvature, v_ego=18.0, v_cruise=18.0, enabled=True, max_lat_accel=max_lat)
    self.assertTrue(self.csc.active)
    self.assertAlmostEqual(out, expected, delta=0.3)

  def test_single_frame_spike_rejected(self):
    out = self.csc.update(0.05, 20.0, 20.0, enabled=True)
    self.assertEqual(out, 20.0)
    self.assertFalse(self.csc.active)

  def test_desire_and_blinker_suppression(self):
    out_desire = self._run(40, 1.0 / 65.0, v_ego=20.0, v_cruise=20.0, enabled=True, desire_active=True)
    self.assertEqual(out_desire, 20.0)
    self.assertFalse(self.csc.active)

    out_blinker = self._run(40, 1.0 / 65.0, v_ego=20.0, v_cruise=20.0, enabled=True, blinker_active=True)
    self.assertEqual(out_blinker, 20.0)
    self.assertFalse(self.csc.active)

  def test_min_speed_floor(self):
    out = self._run(200, 1.0 / 10.0, v_ego=15.0, v_cruise=15.0, enabled=True, max_lat_accel=1.2)
    self.assertGreaterEqual(out, CurveSpeedController.MIN_SPEED_MPS)
    self.assertAlmostEqual(out, CurveSpeedController.MIN_SPEED_MPS, delta=0.01)

  def test_gentle_decel_ramp(self):
    # Drive past persistence window, then verify single-step speed drop <= MAX_DECEL_MPS2 * dt.
    curvature = 1.0 / 65.0
    prev = 20.0
    for _ in range(30):
      cur = self.csc.update(curvature, prev, 20.0, enabled=True, max_lat_accel=1.8)
      self.assertLessEqual(prev - cur, CurveSpeedController.MAX_DECEL_MPS2 * self.dt + 1e-9)
      prev = cur

  def test_clamp_max_lat_accel(self):
    self.assertEqual(clamp_max_lat_accel(0.5), 1.2)
    self.assertEqual(clamp_max_lat_accel(5.0), 2.5)
    self.assertEqual(clamp_max_lat_accel("bad"), 1.8)
    self.assertEqual(clamp_max_lat_accel("2.1"), 2.1)


if __name__ == '__main__':
  unittest.main()
