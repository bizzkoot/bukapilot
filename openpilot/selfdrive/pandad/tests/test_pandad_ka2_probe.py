#!/usr/bin/env python3
import unittest
from unittest import mock

from openpilot.selfdrive.pandad import pandad

ARTIFACTS = {
  "app_path": "/tmp/app.bin",
  "app_version": "DEV-test-DEBUG",
  "bootstub_version": "DEV-boot-DEBUG",
}

CLEAN = {"faults": 0, "fault_status": 0, "heartbeat_lost": False, "safety_rx_checks_invalid": False}


class FakePanda:
  serial = "490000000000000000000000"
  initial_health = CLEAN
  health_after_reset = CLEAN
  reset_raises = False
  resets = 0

  def __init__(self, serial, cli=False):
    self.health_now = dict(type(self).initial_health)

  @classmethod
  def list(cls, usb_only=False):
    return [cls.serial]

  def is_connected_usb(self):
    return True

  def is_internal(self):
    return True

  def get_version(self):
    return ARTIFACTS["app_version"]

  @property
  def bootstub(self):
    return False

  def up_to_date(self, fn=None):
    return True

  def health(self):
    return dict(self.health_now)

  def reset(self, reconnect=True):
    cls = type(self)
    cls.resets += 1
    if cls.reset_raises:
      raise RuntimeError("reconnect failed")
    self.health_now = dict(cls.health_after_reset)

  def close(self):
    pass


def fake_panda(health, after_reset=CLEAN, reset_raises=False):
  return type("FakePandaCase", (FakePanda,), {
    "initial_health": health,
    "health_after_reset": after_reset,
    "reset_raises": reset_raises,
    "resets": 0,
  })


class TestKa2Probe(unittest.TestCase):
  def probe(self, PandaCls):
    with mock.patch.object(pandad, "Panda", PandaCls), \
         mock.patch.object(pandad, "_bootstub_marker_matches", return_value=True):
      return pandad._probe_ka2(ARTIFACTS)

  def test_temporary_faults_reset_then_ready(self):
    P = fake_panda({**CLEAN, "faults": 28, "fault_status": 1, "rx_buffer_overflow": 100})
    state = self.probe(P)
    self.assertEqual(state["kind"], "ready")
    self.assertEqual(P.resets, 1)

  def test_persistent_faults_still_unhealthy(self):
    P = fake_panda({**CLEAN, "faults": 28, "fault_status": 1},
                   after_reset={**CLEAN, "faults": 28, "fault_status": 1})
    state = self.probe(P)
    self.assertEqual(state["kind"], "unhealthy")
    self.assertEqual(P.resets, 1)

  def test_heartbeat_lost_not_reset(self):
    P = fake_panda({**CLEAN, "heartbeat_lost": True})
    state = self.probe(P)
    self.assertEqual(state["kind"], "unhealthy")
    self.assertEqual(P.resets, 0)

  def test_permanent_fault_not_reset(self):
    P = fake_panda({**CLEAN, "faults": 28, "fault_status": 2})
    state = self.probe(P)
    self.assertEqual(state["kind"], "unhealthy")
    self.assertEqual(P.resets, 0)

  def test_reset_failure_is_retryable_unknown(self):
    P = fake_panda({**CLEAN, "faults": 4, "fault_status": 1}, reset_raises=True)
    state = self.probe(P)
    self.assertEqual(state["kind"], "unknown")

  def test_clean_panda_ready_without_reset(self):
    P = fake_panda(CLEAN)
    state = self.probe(P)
    self.assertEqual(state["kind"], "ready")
    self.assertEqual(P.resets, 0)


if __name__ == "__main__":
  unittest.main()
