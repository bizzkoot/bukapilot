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

  def test_resets_when_sign_disappears(self):
    self.c.update(15.0, 50.0)
    self.assertIsNone(self.c.update(15.0, -1.0))
    self.assertEqual(self.c.state, 'idle')


if __name__ == '__main__':
  unittest.main()
