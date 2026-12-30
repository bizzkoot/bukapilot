import unittest

from openpilot.selfdrive.nav.stop_sign_control import StopSignController


class TestStopSignController(unittest.TestCase):
  def setUp(self):
    self.c = StopSignController()

  def test_idle_when_disabled_or_no_sign(self):
    self.assertIsNone(self.c.update(10.0, None))
    self.assertIsNone(self.c.update(10.0, 30.0, enabled=False))
    self.assertIsNone(self.c.update(10.0, 200.0))  # beyond approach distance

  def test_brakes_proportionally_to_distance(self):
    far = self.c.update(15.0, 60.0)
    near = self.c.update(15.0, 15.0)
    self.assertIsNotNone(far)
    self.assertIsNotNone(near)
    self.assertLess(near[0], far[0])            # closer -> harder braking
    self.assertGreaterEqual(near[0], -self.c.max_decel)
    self.assertFalse(near[1])                   # not yet a stop request

  def test_holds_stop_then_releases_on_gas(self):
    self.c.update(5.0, 20.0)
    hold = self.c.update(0.0, 0.5)
    self.assertIsNotNone(hold)
    self.assertTrue(hold[1])
    self.assertEqual(self.c.state, 'holding')
    self.assertTrue(self.c.update(0.0, 0.5)[1])          # keeps holding
    self.assertIsNone(self.c.update(0.0, 0.5, gas_pressed=True))
    self.assertEqual(self.c.state, 'done')

  def test_rearms_only_after_the_sign_is_behind(self):
    self.c.update(0.0, 0.5)
    self.c.update(0.0, 0.5, gas_pressed=True)
    self.assertIsNone(self.c.update(8.0, 40.0))          # still 'done'
    self.assertIsNone(self.c.update(8.0, 500.0))         # passed it -> idle
    self.assertIsNotNone(self.c.update(15.0, 50.0))      # next sign acts again

  def test_far_again_clears_a_latched_hold_and_the_ramp_state(self):
    self.c.update(0.0, 2.4)                     # latches 'holding'
    self.assertEqual(self.c.state, 'holding')
    self.assertIsNone(self.c.update(0.0, 200.0))   # out of range again
    self.assertEqual(self.c.state, 'idle')
    self.assertEqual(self.c.a_cmd, 0.0)
    # a sign that comes back inside approach restarts the approach, not a hold slam
    out = self.c.update(15.0, 60.0)
    self.assertFalse(out[1])
    self.assertGreater(out[0], -0.5)

  def test_resets_when_sign_disappears(self):
    self.c.update(15.0, 50.0)
    self.assertIsNone(self.c.update(15.0, -1.0))
    self.assertEqual(self.c.state, 'idle')

  def test_no_hold_slam_when_crawling_far_from_the_stop(self):
    # v <= 0.3 m/s used to latch 'holding' and command -max_decel up to approach_m away
    out = self.c.update(0.2, 50.0)
    self.assertIsNotNone(out)
    self.assertFalse(out[1])                     # no stop request yet
    self.assertNotEqual(self.c.state, 'holding')
    self.assertGreater(out[0], -0.5)             # not slammed to -2.5

  def test_command_is_jerk_limited(self):
    from openpilot.selfdrive.nav.stop_sign_control import COMMAND_JERK, DT_DEFAULT
    a1 = self.c.update(15.0, 20.0)[0]
    a2 = self.c.update(15.0, 10.0)[0]            # big step in required decel
    self.assertLessEqual(abs(a2 - a1), COMMAND_JERK * DT_DEFAULT + 1e-9)

  def test_hold_ramps_instead_of_stepping(self):
    from openpilot.selfdrive.nav.stop_sign_control import COMMAND_JERK, DT_DEFAULT
    first = self.c.update(0.0, 1.5)              # remaining <= HOLD_IN_M
    self.assertTrue(first[1])
    self.assertEqual(self.c.state, 'holding')
    self.assertLessEqual(abs(first[0]), COMMAND_JERK * DT_DEFAULT + 1e-9)
    for _ in range(60):
      a = self.c.update(0.0, 1.5)[0]
    self.assertAlmostEqual(a, -self.c.max_decel)

  def test_simulated_stop_does_not_overshoot(self):
    from openpilot.selfdrive.nav.stop_sign_control import COMMAND_JERK
    for v0, d0 in ((10.0, 40.0), (15.0, 60.0), (5.0, 20.0)):
      c = StopSignController()
      v, distance, dt, prev_a = v0, d0, 0.05, 0.0
      for _ in range(4000):
        a = c.update(v, distance, dt=dt)[0]
        self.assertGreaterEqual(a, -c.max_decel - 1e-9)
        self.assertLessEqual(abs(a - prev_a), COMMAND_JERK * dt + 1e-9)
        prev_a = a
        if v <= 0.0:
          break
        v = max(0.0, v + a * dt)
        distance -= v * dt
      self.assertLessEqual(v, 0.2)
      self.assertGreater(distance, 0.0)           # stopped before the node, no overshoot


if __name__ == '__main__':
  unittest.main()
