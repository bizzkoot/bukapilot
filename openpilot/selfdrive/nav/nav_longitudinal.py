from __future__ import annotations
import json, math, time
from openpilot.common.constants import CV
from openpilot.common.params import Params
from openpilot.common.swaglog import cloudlog
from openpilot.common import ka2_osm_state
from openpilot.selfdrive.nav.stop_sign_control import StopSignController

_stop_sign = StopSignController()


def nav_stop_sign_request(v_ego: float, gas_pressed: bool, long_active: bool) -> tuple[float, bool] | None:
  """Accel candidate + stop request for an OSM stop sign on the active route."""
  enabled = long_active and _settings().get("StopSignStopsEnabled", "1") == "1"
  return _stop_sign.update(v_ego, ka2_osm_state.read().get("stopSignDistance"), gas_pressed, enabled)

_SETTINGS_TTL_S = 1.0
_settings_cache: dict = {"t": 0.0, "v": {}}


def _settings() -> dict:
  now = time.monotonic()
  if now - _settings_cache["t"] > _SETTINGS_TTL_S:
    try:
      from openpilot.common.ka2_lat_tune import read_lat_tune
      _settings_cache["v"] = read_lat_tune()
    except Exception as e:
      cloudlog.error(f"ka2 settings read error: {e}")
      _settings_cache["v"] = {}
    _settings_cache["t"] = now
  return _settings_cache["v"]


def nav_speed_limit_cap_kph() -> int:
  """Effective OSM speed cap in kph (0 when the controller is off or no limit is known)."""
  settings = _settings()
  if settings.get("SpeedLimitControllerEnabled", "1") != "1":
    return 0
  limit_kph = int(ka2_osm_state.read().get("speedLimitKph") or 0)
  if limit_kph <= 0:
    return 0
  try:
    offset_kph = int(settings.get("SpeedLimitOffsetKph", "0"))
  except (TypeError, ValueError):
    offset_kph = 0
  return max(limit_kph + offset_kph, 5)


def nav_speed_limit_ceiling(v_cruise: float) -> float:
  """Cap cruise to the OSM posted limit plus the configured offset."""
  cap_kph = nav_speed_limit_cap_kph()
  if cap_kph <= 0:
    return v_cruise
  return min(v_cruise, cap_kph * CV.KPH_TO_MS)


_last_published_cap: tuple[int, bool] = (0, False)


def publish_speed_limit_cap(v_cruise_kph: float) -> None:
  """Publish the applied OSM cap for the companion app (only writes when it changes)."""
  global _last_published_cap
  cap_kph = nav_speed_limit_cap_kph()
  applied_kph = cap_kph if (cap_kph > 0 and cap_kph < v_cruise_kph) else 0
  state = (applied_kph, applied_kph > 0)
  if state == _last_published_cap:
    return
  _last_published_cap = state
  try:
    ka2_osm_state.write({"appliedCapKph": applied_kph, "active": state[1]})
  except Exception as e:
    cloudlog.error(f"ka2_osm_state write error: {e}")


_last_logged_nav_ceiling: float | None = None

NAV_TURN_COMFORT_DECEL = 1.25
NAV_TURN_DISTANCE_BUFFER = 8.0
NAV_TURN_MIN_TARGET_DELTA = 0.25
NAV_TURN_TARGET_SPEEDS = {
  "uturn": 5.0 * CV.MPH_TO_MS,
  "sharpLeft": 10.0 * CV.MPH_TO_MS,
  "sharpRight": 10.0 * CV.MPH_TO_MS,
  "left": 14.0 * CV.MPH_TO_MS,
  "right": 14.0 * CV.MPH_TO_MS,
}
ROUNDABOUT_SPEED = 12.0 * CV.MPH_TO_MS


def _number(value, default: float = 0.0) -> float:
  try: parsed = float(value)
  except (TypeError, ValueError, OverflowError): return default
  return parsed if math.isfinite(parsed) else default


def _maneuver_target(maneuver_type: str, modifier: str) -> float | None:
  t, m = (maneuver_type or "").lower(), (modifier or "").lower()
  if m == "uturn" or "uturn" in t or "u-turn" in t: return NAV_TURN_TARGET_SPEEDS["uturn"]
  if "roundabout" in t or "rotary" in t: return ROUNDABOUT_SPEED
  if t == "turn": return NAV_TURN_TARGET_SPEEDS.get(modifier) or NAV_TURN_TARGET_SPEEDS.get(m)
  return None


def _target_for_distance(target_speed: float, maneuver_distance: float) -> float:
  remaining = max(maneuver_distance - NAV_TURN_DISTANCE_BUFFER, 0.0)
  return math.sqrt(target_speed * target_speed + 2.0 * NAV_TURN_COMFORT_DECEL * remaining)



def _log_nav_ceiling(v_cruise: float, ceiling: float, state: dict) -> float:
  global _last_logged_nav_ceiling
  if abs(ceiling - v_cruise) < 0.05:
    if _last_logged_nav_ceiling is not None:
      cloudlog.warning("nav_longitudinal cleared cruise_restored")
      _last_logged_nav_ceiling = None
    return ceiling
  if _last_logged_nav_ceiling is None or abs(_last_logged_nav_ceiling - ceiling) > 0.25:
    cloudlog.warning(
      f"nav_longitudinal ceiling_mps={ceiling:.2f} cruise_mps={v_cruise:.2f} "
      f"type={state.get('maneuverType')} mod={state.get('maneuverModifier')} "
      f"dist_m={_number(state.get('maneuverDistance')):.0f}"
    )
    _last_logged_nav_ceiling = ceiling
  return ceiling


def nav_turn_speed_ceiling(v_cruise: float, min_steer_speed: float = 0.0) -> float:
  """Return cruise ceiling (m/s); >= v_cruise means no change."""
  if not Params().get_bool("NavLongitudinalAllowed"): return v_cruise
  try: state = json.loads(Params().get("NavInstructionState") or "")
  except (TypeError, ValueError, json.JSONDecodeError): return v_cruise
  if not isinstance(state, dict) or not state.get("valid"): return v_cruise

  candidates = [
    (str(state.get("maneuverType") or ""), str(state.get("maneuverModifier") or ""), _number(state.get("maneuverDistance"))),
    (str(state.get("nextManeuverType") or ""), str(state.get("nextManeuverModifier") or ""), _number(state.get("nextManeuverDistance"))),
  ]
  best = None
  for mtype, mod, dist in candidates:
    if (target := _maneuver_target(mtype, mod)) is None: continue
    target = max(target, min_steer_speed)
    if target + NAV_TURN_MIN_TARGET_DELTA >= v_cruise: continue
    ceiling = max(target, _target_for_distance(target, dist))
    best = ceiling if best is None else min(best, ceiling)
  curve_target, curve_dist = _number(state.get("curveTargetSpeed")), _number(state.get("curveDistance"))
  if curve_target > 0.0 and curve_dist >= 0.0:
    target = max(curve_target, min_steer_speed)
    if target + NAV_TURN_MIN_TARGET_DELTA < v_cruise:
      ceiling = max(target, _target_for_distance(target, curve_dist))
      best = ceiling if best is None else min(best, ceiling)
  result = v_cruise if best is None else min(v_cruise, best)
  return _log_nav_ceiling(v_cruise, result, state)
