import unittest

from openpilot.selfdrive.controls.lib.standstill_alerts import StandstillAlerts

STOPPED = {"engaged": True, "v_ego": 0.0, "should_stop": True, "lead_prob": 0.0, "lead_v": 0.0}
GO = {"engaged": True, "v_ego": 0.0, "should_stop": False, "lead_prob": 0.0, "lead_v": 0.0}


class TestStandstillAlerts(unittest.TestCase):
  def setUp(self):
    self.t = 0.0
    self.sa = StandstillAlerts(clock=lambda: self.t)

  def step(self, frames=1, **kw):
    fired = set()
    for _ in range(frames):
      fired |= self.sa.update(**kw)
      self.t += 0.01
    return fired

  def test_silent_when_disengaged_or_moving(self):
    self.assertEqual(self.step(**{**STOPPED, "engaged": False}), set())
    self.assertEqual(self.step(**{**STOPPED, "engaged": False}), set())
    self.assertEqual(self.step(frames=100, **{**STOPPED, "v_ego": 5.0}), set())

  def test_green_light_chimes_once_when_stop_prediction_clears(self):
    self.assertEqual(self.step(frames=60, **STOPPED), set())  # held at the red
    fired = self.step(frames=3, **GO)
    self.assertIn("green_light", fired)
    self.assertEqual(self.step(frames=50, **GO), set())  # no repeat while stationary

  def test_no_chime_if_stop_prediction_never_held(self):
    self.assertEqual(self.step(**STOPPED), set())  # 10 ms only, below STOP_HOLD_S
    self.assertEqual(self.step(frames=3, **GO), set())

  def test_no_chime_when_driver_already_on_the_gas(self):
    self.step(frames=60, **STOPPED)
    self.assertEqual(self.step(frames=3, **{**GO, "gas_pressed": True}), set())

  def test_lead_departing(self):
    lead_stopped = {"lead_prob": 0.9, "lead_v": 0.0}
    self.step(frames=50, **{**STOPPED, **lead_stopped})
    self.assertEqual(self.step(**{**GO, **lead_stopped}), set())
    fired = self.step(**{**GO, "lead_prob": 0.9, "lead_v": 2.0})
    self.assertIn("lead_departing", fired)

  def test_no_lead_departing_without_a_tracked_lead(self):
    self.step(frames=50, **STOPPED)
    self.assertEqual(self.step(**{**GO, "lead_prob": 0.1, "lead_v": 3.0}), set())

  def test_single_chime_when_green_and_lead_move_together(self):
    self.step(frames=50, **{**STOPPED, "lead_prob": 0.9})
    self.step(**{**GO, "lead_prob": 0.9})
    fired = self.step(frames=2, **{**GO, "lead_prob": 0.9, "lead_v": 2.0})
    self.assertEqual(len(fired), 1)
    self.assertIn("lead_departing", fired)  # a lead in front is the concrete cue

  def test_reset_while_moving(self):
    self.step(frames=60, **STOPPED)
    self.step(**{**GO, "v_ego": 8.0})
    self.assertEqual(self.step(**GO), set())  # state was cleared, no late chime


if __name__ == '__main__':
  unittest.main()
