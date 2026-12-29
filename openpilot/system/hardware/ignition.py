from __future__ import annotations

from openpilot.cereal import log
from opendbc.car.can_definitions import CanData
from opendbc.car.fingerprints import all_legacy_fingerprint_cars, eliminate_incompatible_cars
from opendbc.car.car_helpers import resolve_forced_car
from opendbc.car.values import PLATFORMS
from opendbc.car.proton.values import CAR as PROTON
from opendbc.car.perodua_qve.values import CAR as PERODUA_QVE


class IgnitionResolver:
  # Diagnostic responses may appear only after startup and are not vehicle fingerprints.
  DIAGNOSTIC_ID_RANGE = range(0x700, 0x800)

  def __init__(self, params):
    self.params = params
    self.car_name = params.get("CarName")
    self.forced_car = resolve_forced_car(self.car_name)
    self.car_fingerprint = self.forced_car
    self.candidates = self._new_candidates() if self.car_fingerprint is None else {}
    self.seen_addrs: dict[int, set[int]] = {0: set(), 1: set()}
    self.seen_frames: dict[int, set[tuple[int, int]]] = {0: set(), 1: set()}

  @staticmethod
  def _new_candidates():
    cars = all_legacy_fingerprint_cars()
    return {0: cars, 1: cars.copy()}

  def observe_can(self, events) -> None:
    if (car_name := self.params.get("CarName")) != self.car_name:
      self.car_name = car_name
      forced_car = resolve_forced_car(car_name)
      if forced_car != self.forced_car:
        self.forced_car = forced_car
        self.car_fingerprint = forced_car
        self.candidates = self._new_candidates() if forced_car is None else {}
        self.seen_addrs = {0: set(), 1: set()}
        self.seen_frames = {0: set(), 1: set()}

    if self.car_fingerprint is not None:
      return

    for event in events:
      if event.which() != "can":
        continue
      for msg in event.can:
        if (bus := msg.src) not in self.candidates or msg.address in self.DIAGNOSTIC_ID_RANGE or msg.address >= 0x800:
          continue

        candidate_cars = self.candidates[bus]
        if not candidate_cars:
          continue

        signature = (msg.address, len(msg.dat))
        seen_frames = self.seen_frames[bus]
        if signature in seen_frames:
          continue
        seen_frames.add(signature)
        seen_addrs = self.seen_addrs[bus]
        seen_addrs.add(msg.address)
        candidate_cars = eliminate_incompatible_cars(CanData(msg.address, bytes(msg.dat), bus), candidate_cars)
        self.candidates[bus] = candidate_cars
        if len(candidate_cars) == 1 and len(seen_addrs) >= 3:
          self.car_fingerprint = candidate_cars[0]
          self.candidates.clear()
          return

  def observe_car_params(self, car_params) -> None:
    if (self.forced_car is None and not car_params.fuzzyFingerprint and
        (fingerprint := car_params.carFingerprint) in PLATFORMS):
      self.car_fingerprint = fingerprint
      self.candidates.clear()

  def reset_auto_fingerprint(self) -> None:
    if self.forced_car is None:
      self.car_fingerprint = None
      self.candidates = self._new_candidates()
      self.seen_addrs = {0: set(), 1: set()}
      self.seen_frames = {0: set(), 1: set()}

  def ignition_onroad(self, panda_states) -> bool:
    if self.car_fingerprint in (PROTON.PROTON_X50, PERODUA_QVE.PERODUA_QVE):
      return any(state.ignitionCan for state in panda_states if state.pandaType != log.PandaState.PandaType.unknown)
    return any(state.ignitionLine or state.ignitionCan for state in panda_states
               if state.pandaType != log.PandaState.PandaType.unknown)
