import unittest
from types import SimpleNamespace
from unittest.mock import patch

from openpilot.cereal import log
from opendbc.car.dnga.values import CAR as DNGA
from opendbc.car.perodua_qve.values import CAR as PERODUA_QVE
from opendbc.car.proton.values import CAR as PROTON
from openpilot.system.hardware.ignition import IgnitionResolver


class TestParams:
  def __init__(self, values=None):
    self.values = values or {}

  def get(self, key):
    return self.values.get(key)


def panda(line, can):
  return SimpleNamespace(pandaType=log.PandaState.PandaType.uno, ignitionLine=line, ignitionCan=can)


def can_event(*addresses):
  return SimpleNamespace(which=lambda: "can", can=[
    SimpleNamespace(src=0, address=address, dat=bytes(8)) for address in addresses
  ])


class TestIgnitionResolver(unittest.TestCase):
  def test_unresolved_uses_line_or_can(self):
    resolver = IgnitionResolver(TestParams())
    self.assertTrue(resolver.ignition_onroad([panda(False, True)]))
    self.assertTrue(resolver.ignition_onroad([panda(True, False)]))
    self.assertFalse(resolver.ignition_onroad([panda(False, False)]))

  def test_selected_car_resolves_without_can_fingerprint(self):
    resolver = IgnitionResolver(TestParams({"CarName": str(DNGA.PERODUA_MYVI)}))
    self.assertEqual(DNGA.PERODUA_MYVI, resolver.car_fingerprint)
    self.assertTrue(resolver.ignition_onroad([panda(False, True)]))
    self.assertTrue(resolver.ignition_onroad([panda(True, False)]))

  def test_live_car_params_can_resolve_after_startup(self):
    resolver = IgnitionResolver(TestParams())
    cp = SimpleNamespace(carFingerprint=PROTON.PROTON_X50, fuzzyFingerprint=False)
    resolver.observe_car_params(cp)
    self.assertEqual(PROTON.PROTON_X50, resolver.car_fingerprint)
    self.assertFalse(resolver.ignition_onroad([panda(True, False)]))

  def test_fuzzy_car_params_do_not_override_line_fallback(self):
    resolver = IgnitionResolver(TestParams())
    cp = SimpleNamespace(carFingerprint=PROTON.PROTON_X50, fuzzyFingerprint=True)
    resolver.observe_car_params(cp)
    self.assertIsNone(resolver.car_fingerprint)
    self.assertTrue(resolver.ignition_onroad([panda(False, True)]))

  def test_carname_change_replaces_old_identity(self):
    params = TestParams({"CarName": str(PROTON.PROTON_X50)})
    resolver = IgnitionResolver(params)
    self.assertFalse(resolver.ignition_onroad([panda(True, False)]))
    params.values["CarName"] = str(DNGA.PERODUA_MYVI)
    resolver.observe_can([])
    self.assertTrue(resolver.ignition_onroad([panda(True, False)]))

  def test_x50_uses_can_not_always_high_line(self):
    resolver = IgnitionResolver(TestParams())
    resolver.car_fingerprint = PROTON.PROTON_X50
    self.assertFalse(resolver.ignition_onroad([panda(True, False)]))
    self.assertTrue(resolver.ignition_onroad([panda(True, True)]))

  def test_qve_uses_can(self):
    resolver = IgnitionResolver(TestParams())
    resolver.car_fingerprint = PERODUA_QVE.PERODUA_QVE
    self.assertFalse(resolver.ignition_onroad([panda(True, False)]))
    self.assertTrue(resolver.ignition_onroad([panda(True, True)]))

  def test_generic_model_uses_line_or_can(self):
    resolver = IgnitionResolver(TestParams())
    resolver.car_fingerprint = DNGA.PERODUA_MYVI
    self.assertTrue(resolver.ignition_onroad([panda(False, True)]))
    self.assertTrue(resolver.ignition_onroad([panda(True, False)]))
    self.assertFalse(resolver.ignition_onroad([panda(False, False)]))

  def test_auto_fingerprint_resets_after_disconnect(self):
    resolver = IgnitionResolver(TestParams())
    resolver.car_fingerprint = PROTON.PROTON_X50
    resolver.reset_auto_fingerprint()
    self.assertIsNone(resolver.car_fingerprint)
    self.assertTrue(resolver.ignition_onroad([panda(False, True)]))

  def test_fingerprint_filters_each_bus_address_length_once(self):
    resolver = IgnitionResolver(TestParams())
    with patch(
      "openpilot.system.hardware.ignition.eliminate_incompatible_cars",
      side_effect=lambda _msg, cars: cars,
    ) as matcher:
      resolver.observe_can([can_event(0x113), can_event(0x113), can_event(0x127)])
    self.assertEqual(2, matcher.call_count)

  def test_unset_fingerprint_resolves_x50_from_early_passive_can(self):
    resolver = IgnitionResolver(TestParams())
    resolver.observe_can([can_event(0x113), can_event(0x127), can_event(0x260)])
    self.assertEqual(PROTON.PROTON_X50, resolver.car_fingerprint)


if __name__ == "__main__":
  unittest.main()
