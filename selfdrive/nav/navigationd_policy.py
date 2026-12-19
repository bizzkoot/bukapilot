from math import isfinite

from openpilot.selfdrive.nav.destination_store import read_stop_list

SAME_ROUTE_REROUTE_HOLD_SECONDS = 30.0
SAME_ROUTE_REROUTE_DISTANCE_M = 40.0
ROUTE_FAILURE_RETRY_LIMIT = 3
NAV_STATIONARY_SPEED_MPS = 0.5
PHONE_MATCH_STALE_SECONDS = 10.0


def nav_location_sources_match(request_source, current_source) -> bool:
  return request_source in ('device', 'phone', 'combined') and request_source == current_source


def device_gps_fallback_ready(source, seconds_since_match, has_device_fix) -> bool:
  """No phone match is coming: keep navigating on the device's own GPS.

  The phone is the only source of nav position matches. If it disconnects, dies, or the app is
  closed mid-drive, the loaded route would otherwise stall at waiting_for_gps until someone
  manually changes NavLocationSource (a PERSISTENT param). 'device' is included because
  appbridged only accepts phone-sourced matches, so that source never gets one either and
  would sit at waiting_for_gps forever instead of guiding on the device's GPS.
  """
  if source not in ('device', 'phone', 'combined') or not has_device_fix:
    return False
  return seconds_since_match is None or seconds_since_match >= PHONE_MATCH_STALE_SECONDS


def route_failure_retry_ready(now, cooldown_until, failures) -> bool:
  return failures >= ROUTE_FAILURE_RETRY_LIMIT and now >= cooldown_until


def has_persistent_nav_stops(params) -> bool:
  return bool(read_stop_list(params))


def same_route_reroute_blocked(now, hold_until, current_position, accepted_position) -> bool:
  if now >= hold_until or current_position is None or accepted_position is None:
    return False
  try:
    moved_m = float(current_position.distance_to(accepted_position))
  except (TypeError, ValueError):
    return False
  return isfinite(moved_m) and moved_m < SAME_ROUTE_REROUTE_DISTANCE_M
