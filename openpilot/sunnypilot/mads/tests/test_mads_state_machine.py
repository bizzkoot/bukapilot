"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
(adapted from sunnypilot test_mads_state_machine.py for the KA2 fork)
"""

import types
import unittest

from openpilot.cereal import custom
from openpilot.common.realtime import DT_CTRL
from openpilot.sunnypilot.mads.state import StateMachine, SOFT_DISABLE_TIME
from openpilot.selfdrive.selfdrived.events import ET, Events, EventsSP, EVENTS_SP, NormalPermanentAlert

State = custom.ModularAssistiveDrivingSystem.ModularAssistiveDrivingSystemState
EventNameSP = custom.OnroadEventSP.EventName
TEST_EVENT = 99  # far above the real enum values; used to inject synthetic event types


class MockSelfdrive:
  def __init__(self):
    self.state_machine = types.SimpleNamespace(current_alert_types=[], soft_disable_timer=int(SOFT_DISABLE_TIME / DT_CTRL))
    self.events = Events()
    self.events_sp = EventsSP()
    self.enabled = False


class TestMADSStateMachine(unittest.TestCase):
  def setUp(self):
    EVENTS_SP[TEST_EVENT] = {}
    self.selfdrive = MockSelfdrive()
    self.mads = types.SimpleNamespace(selfdrive=self.selfdrive)
    self.state_machine = StateMachine(self.mads)
    self.events = self.selfdrive.events
    self.events_sp = self.selfdrive.events_sp

  def tearDown(self):
    EVENTS_SP.pop(TEST_EVENT, None)

  def make_event(self, event_types):
    EVENTS_SP[TEST_EVENT] = {et: NormalPermanentAlert("alert") for et in event_types}
    return TEST_EVENT

  def clear_events(self):
    self.events.clear()
    self.events_sp.clear()

  def test_engage_from_disabled(self):
    self.events_sp.add(EventNameSP.lkasEnable)
    enabled, active = self.state_machine.update()
    self.assertEqual(self.state_machine.state, State.enabled)
    self.assertTrue(enabled and active)
    self.clear_events()

  def test_user_disable_disengages(self):
    self.state_machine.state = State.enabled
    self.events_sp.add(EventNameSP.lkasDisable)
    enabled, active = self.state_machine.update()
    self.assertEqual(self.state_machine.state, State.disabled)
    self.assertFalse(enabled or active)
    self.clear_events()

  def test_silent_disable_pauses(self):
    self.state_machine.state = State.enabled
    self.events_sp.add(EventNameSP.silentLkasDisable)
    enabled, active = self.state_machine.update()
    self.assertEqual(self.state_machine.state, State.paused)
    self.assertTrue(enabled)
    self.assertFalse(active)
    self.clear_events()

  def test_paused_reengages_on_silent_lkas_enable(self):
    self.state_machine.state = State.paused
    self.events_sp.add(EventNameSP.silentLkasEnable)
    enabled, active = self.state_machine.update()
    self.assertEqual(self.state_machine.state, State.enabled)
    self.assertTrue(enabled and active)
    self.clear_events()

  def test_immediate_disable_always_wins(self):
    self.state_machine.state = State.enabled
    self.events_sp.add(self.make_event([ET.IMMEDIATE_DISABLE]))
    enabled, active = self.state_machine.update()
    self.assertEqual(self.state_machine.state, State.disabled)
    self.assertFalse(enabled or active)
    self.clear_events()

  def test_override_lateral_state(self):
    self.state_machine.state = State.enabled
    self.events_sp.add(self.make_event([ET.OVERRIDE_LATERAL]))
    enabled, active = self.state_machine.update()
    self.assertEqual(self.state_machine.state, State.overriding)
    self.assertTrue(enabled and active)


if __name__ == '__main__':
  unittest.main()
