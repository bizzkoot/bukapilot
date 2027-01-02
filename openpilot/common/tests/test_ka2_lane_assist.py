import math
import unittest as ut

import numpy as np

from openpilot.common import ka2_lane_assist as A
from openpilot.common import ka2_lat_tune as T

V50 = 50.0 / 3.6


def settle(assist, offset, v_ego, seconds=20.0):
  k = 0.0
  for _ in range(int(seconds / A.DEFAULT_DT)):
    k = assist.update(offset, v_ego)
  return k


class TestOffsetAt(ut.TestCase):
  X = np.array([0.0, 10.0, 20.0, 40.0])

  def test_centered_lane_is_zero(self):
    left, right = np.array([-1.5, -1.5, -1.5, -1.5]), np.array([1.5, 1.5, 1.5, 1.5])
    plan_x = np.linspace(0.0, 40.0, len(self.X))
    self.assertAlmostEqual(A.offset_at(plan_x, np.zeros(len(self.X)), self.X, left, right), 0.0)

  def test_path_left_of_center_is_negative(self):
    left, right = np.array([-1.5] * 4), np.array([1.5] * 4)   # +y is right, so left line is negative
    plan_x = np.linspace(0.0, 40.0, len(self.X))
    off = A.offset_at(plan_x, np.full(len(self.X), -0.4), self.X, left, right)
    self.assertAlmostEqual(off, -0.4)          # +y is right, so a left-hand path is negative

  def test_rejects_implausible_width_and_short_input(self):
    plan_x = np.array([0.0, 10.0, 20.0])
    self.assertIsNone(A.offset_at(plan_x, np.zeros(3), self.X, np.array([-9.0] * 4), np.array([-3.0] * 4)))
    self.assertIsNone(A.offset_at(np.array([0.0]), np.zeros(1), self.X, np.array([-1.5] * 4), np.array([1.5] * 4)))


class TestLaneAssist(ut.TestCase):
  def test_deadband_inside_center(self):
    self.assertEqual(settle(A.LaneAssist(), 0.15, V50), 0.0)

  def test_sign_steers_back(self):
    # +y is right and +curvature is a right turn: plan right of center -> turn left -> curvature < 0
    self.assertLess(settle(A.LaneAssist(), 0.6, V50), 0.0)
    self.assertGreater(settle(A.LaneAssist(), -0.6, V50), 0.0)

  def test_clamp_and_speed_taper(self):
    v70, v85 = 70.0 / 3.6, 85.0 / 3.6
    self.assertAlmostEqual(settle(A.LaneAssist(), 3.0, V50), -A.CLAMP_ACC / V50 ** 2, places=9)
    self.assertAlmostEqual(settle(A.LaneAssist(), 3.0, v70), -0.5 * A.CLAMP_ACC / v70 ** 2, places=9)
    self.assertEqual(settle(A.LaneAssist(), 3.0, v85), 0.0)

  def test_no_assist_below_vmin_or_without_offset(self):
    self.assertEqual(settle(A.LaneAssist(), 1.0, 20.0 / 3.6), 0.0)
    self.assertEqual(settle(A.LaneAssist(), None, V50), 0.0)

  def test_lowpass_keeps_weave_band_out(self):
    # 0.15 Hz (the 2026-12-28 weave band) must get <15 % of the authority a static offset gets
    assist = A.LaneAssist()
    peak = 0.0
    for i in range(int(60 / A.DEFAULT_DT)):
      k = assist.update(0.5 * math.sin(2 * math.pi * 0.15 * i * A.DEFAULT_DT), V50)
      if i > int(40 / A.DEFAULT_DT):
        peak = max(peak, abs(k))
    k_static = abs(settle(A.LaneAssist(), 0.5, V50))
    self.assertGreater(k_static, 0.0)
    self.assertLess(peak, 0.15 * k_static)

  def test_gates_closed_resets_state(self):
    assist = A.LaneAssist()
    settle(assist, 1.0, V50)
    self.assertEqual(assist.update(None, V50), 0.0)
    self.assertEqual(assist.e, 0.0)
    self.assertAlmostEqual(assist.update(1.0, V50), 0.0)   # no instant jump from stale state


class TestKeyWiring(ut.TestCase):
  def test_lane_centering_assist_defaults_off(self):
    self.assertIn("LaneCenteringAssist", T.BOOL_KEYS)
    self.assertEqual(T.BOOL_DEFAULTS.get("LaneCenteringAssist"), "0")   # PDC baseline unless opted in
