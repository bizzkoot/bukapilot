import os
import time

from opendbc.car.can_definitions import CanData

REQUEST_PATH = "/data/tmp/ka2_dtc_clear_request"
DTC_CLEAR_WINDOW_S = 2.0
DTC_CLEAR_FRAME = CanData(2015, b"\x01\x04\x00\x00\x00\x00\x00\x00", 0)


def request_dtc_clear(is_offroad: bool, is_disabled: bool, car_alive: bool, standstill: bool, v_ego: float) -> str:
  """Queue a DNGA DTC clear for card. Returns empty string on success, else an error message."""
  if is_offroad:
    return "Turn on the vehicle ignition and keep it parked."
  if not is_disabled:
    return "Disengage driving assistance before clearing error codes."
  if not car_alive:
    return "Waiting for vehicle data - try again."
  if not standstill or abs(v_ego) > 0.1:
    return "Bring the vehicle to a full stop first."
  os.makedirs(os.path.dirname(REQUEST_PATH), exist_ok=True)
  with open(REQUEST_PATH, "w") as f:
    f.write(f"{time.time():.3f}")
  return ""


def dtc_clear_active(now: float | None = None) -> bool:
  """True while a fresh DTC clear request should be broadcast by card."""
  try:
    mtime = os.path.getmtime(REQUEST_PATH)
  except OSError:
    return False
  now = time.time() if now is None else now
  if now - mtime <= DTC_CLEAR_WINDOW_S:
    return True
  try:
    os.remove(REQUEST_PATH)
  except OSError:
    pass
  return False
