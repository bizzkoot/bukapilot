import unittest as ut

from openpilot.cereal import log
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import (A_CHANGE_COST, DANGER_ZONE_COST, J_EGO_COST,
                                                                          get_cost_weights, get_jerk_factor)

P = log.LongitudinalPersonality


class TestCostWeights(ut.TestCase):
  def test_defaults_are_stock(self):
    for pers in (P.relaxed, P.standard, P.aggressive):
      jf = get_jerk_factor(pers)
      for prev_accel_constraint in (True, False):
        cw, ccw = get_cost_weights(prev_accel_constraint, pers)
        self.assertEqual(cw[4], jf * (A_CHANGE_COST if prev_accel_constraint else 0))
        self.assertEqual(cw[5], jf * J_EGO_COST)
        self.assertEqual(ccw[3], DANGER_ZONE_COST)

  def test_jerk_scale(self):
    base, _ = get_cost_weights(True, P.standard)
    half, _ = get_cost_weights(True, P.standard, jerk_scale=0.5)
    self.assertAlmostEqual(half[5], base[5] * 0.5)
    self.assertAlmostEqual(half[4], base[4] * 0.5)

  def test_jerk_scale_off_standstill_keeps_zero_change_cost(self):
    _, _ = get_cost_weights(False, P.standard)
    cw, _ = get_cost_weights(False, P.standard, jerk_scale=0.5)
    self.assertEqual(cw[4], 0)   # prev_accel_constraint=False -> no change cost to scale

  def test_danger_scale(self):
    _, base = get_cost_weights(True, P.standard)
    _, scaled = get_cost_weights(True, P.standard, danger_scale=1.5)
    self.assertAlmostEqual(scaled[3], base[3] * 1.5)


if __name__ == "__main__":
  ut.main()
