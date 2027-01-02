import json
import os
import tempfile
import time

TUNE_PATH = "/data/params/ka2_lat_tune.json"
ALLOWED_LOOKAHEAD = (0.0, 0.1, 0.2, 0.3)
ALLOWED_DELTA_UP = (3, 4, 5, 6)
ALLOWED_HIGHWAY_SMOOTHING = (0, 100)   # percent; 0 = off
ALLOWED_LONG_JERK_PCT = (25, 200)      # percent of stock jerk cost; 100 = stock
ALLOWED_LONG_FOLLOW_S = (0.5, 3.0)     # s; 0 = use the personality default

# KA2 fork settings that must not need a params registry rebuild live here too.
BOOL_KEYS = ("GreenLightAlert", "LeadDepartingAlert", "SharpCurveAlert", "SpeedLimitControllerEnabled", "StopSignStopsEnabled", "MadsEnabled",
             "UseActionHeadCurvature", "LaneCenteringAssist")
BOOL_DEFAULTS = {"MadsEnabled": "0", "UseActionHeadCurvature": "0", "LaneCenteringAssist": "0"}
OFFSET_RANGE_KPH = (-15, 15)

_CACHE_TTL_S = 1.0
_cache: dict = {"t": 0.0, "v": {}}



def clamp_bool(raw) -> str:
  return "0" if str(raw).strip().lower() in ("0", "false", "off", "") else "1"


def clamp_offset_kph(raw) -> str:
  try:
    value = int(round(float(raw)))
  except (TypeError, ValueError, OverflowError):   # inf/1e400 round() raises OverflowError
    value = 0
  lo, hi = OFFSET_RANGE_KPH
  return str(max(lo, min(hi, value)))

def clamp_lookahead(raw) -> str:
  try:
    val = float(raw)
    best = min(ALLOWED_LOOKAHEAD, key=lambda x: abs(x - max(ALLOWED_LOOKAHEAD[0], min(ALLOWED_LOOKAHEAD[-1], val))))
  except (TypeError, ValueError):
    best = ALLOWED_LOOKAHEAD[0]
  return "0.0" if best == 0.0 else f"{best:.2f}"


def clamp_delta_up(raw) -> str:
  try:
    val = int(round(float(raw)))
    best = max(ALLOWED_DELTA_UP[0], min(ALLOWED_DELTA_UP[-1], val))
  except (TypeError, ValueError, OverflowError):
    best = ALLOWED_DELTA_UP[0]
  return str(best)


def clamp_highway_smoothing(raw) -> str:
  # Out-of-range falls back to 0 (off), matching read_gain(): a junk value must not
  # silently enable the strongest smoothing.
  try:
    value = int(round(float(raw)))
  except (TypeError, ValueError, OverflowError):
    return "0"
  lo, hi = ALLOWED_HIGHWAY_SMOOTHING
  return str(value) if lo <= value <= hi else "0"


def clamp_long_jerk_pct(raw) -> str:
  # Out-of-range falls back to 100 (stock), so a junk value cannot change braking feel.
  try:
    value = int(round(float(raw)))
  except (TypeError, ValueError, OverflowError):
    return "100"
  lo, hi = ALLOWED_LONG_JERK_PCT
  return str(value) if lo <= value <= hi else "100"


def clamp_long_follow_s(raw) -> str:
  # "0" means unset (personality default); out-of-range also falls back to it.
  try:
    value = float(raw)
  except (TypeError, ValueError):
    return "0"
  lo, hi = ALLOWED_LONG_FOLLOW_S
  return f"{value:.2f}" if lo <= value <= hi else "0"


def long_jerk_scale(settings: dict[str, str]) -> float:
  try:
    pct = float(settings.get("LongJerkPct", "100"))
  except (TypeError, ValueError):
    return 1.0
  lo, hi = ALLOWED_LONG_JERK_PCT
  return pct / 100.0 if lo <= pct <= hi else 1.0


def long_follow_time(settings: dict[str, str]) -> float | None:
  try:
    value = float(settings.get("LongFollowTimeS", "0"))
  except (TypeError, ValueError):
    return None
  lo, hi = ALLOWED_LONG_FOLLOW_S
  return value if lo <= value <= hi else None


def clamp_lateral_controller(raw) -> str:
  # "pid" (stock angle PID) or "torque" (LatControlTorque prototype, TODO-099c4192 option G)
  return "torque" if str(raw).strip().lower() == "torque" else "pid"


def lateral_controller(settings: dict[str, str]) -> str:
  return clamp_lateral_controller(settings.get("LateralController", "pid"))


def read_lat_tune() -> dict[str, str]:
  data = {}
  try:
    with open(TUNE_PATH, "r", encoding="utf-8") as f:
      loaded = json.load(f)
      if isinstance(loaded, dict):
        data = loaded
  except Exception:
    pass
  out = {
    "CornerLookahead": clamp_lookahead(data.get("CornerLookahead", "0.0")),
    "DngaSteerDeltaUp": clamp_delta_up(data.get("DngaSteerDeltaUp", "3")),
  }
  for key in BOOL_KEYS:
    out[key] = clamp_bool(data.get(key, BOOL_DEFAULTS.get(key, "1")))
  out["SpeedLimitOffsetKph"] = clamp_offset_kph(data.get("SpeedLimitOffsetKph", "0"))
  out["HighwaySmoothingLevel"] = clamp_highway_smoothing(data.get("HighwaySmoothingLevel", "0"))
  out["LongJerkPct"] = clamp_long_jerk_pct(data.get("LongJerkPct", "100"))
  out["LongFollowTimeS"] = clamp_long_follow_s(data.get("LongFollowTimeS", "0"))
  out["LateralController"] = clamp_lateral_controller(data.get("LateralController", "pid"))
  return out


def read_lat_tune_cached(now: float | None = None) -> dict[str, str]:
  """1 s TTL wrapper around read_lat_tune() — controlsd runs at 100 Hz, never read the JSON per frame."""
  now = time.monotonic() if now is None else now
  if not _cache["v"] or now - _cache["t"] > _CACHE_TTL_S:
    _cache["v"] = read_lat_tune()
    _cache["t"] = now
  return _cache["v"]


def write_lat_tune(updates: dict) -> dict[str, str]:
  current = read_lat_tune()
  if "CornerLookahead" in updates and updates["CornerLookahead"] is not None:
    current["CornerLookahead"] = clamp_lookahead(updates["CornerLookahead"])
  if "DngaSteerDeltaUp" in updates and updates["DngaSteerDeltaUp"] is not None:
    current["DngaSteerDeltaUp"] = clamp_delta_up(updates["DngaSteerDeltaUp"])
  for key in BOOL_KEYS:
    if key in updates and updates[key] is not None:
      current[key] = clamp_bool(updates[key])
  if "SpeedLimitOffsetKph" in updates and updates["SpeedLimitOffsetKph"] is not None:
    current["SpeedLimitOffsetKph"] = clamp_offset_kph(updates["SpeedLimitOffsetKph"])
  if "HighwaySmoothingLevel" in updates and updates["HighwaySmoothingLevel"] is not None:
    current["HighwaySmoothingLevel"] = clamp_highway_smoothing(updates["HighwaySmoothingLevel"])
  if "LongJerkPct" in updates and updates["LongJerkPct"] is not None:
    current["LongJerkPct"] = clamp_long_jerk_pct(updates["LongJerkPct"])
  if "LongFollowTimeS" in updates and updates["LongFollowTimeS"] is not None:
    current["LongFollowTimeS"] = clamp_long_follow_s(updates["LongFollowTimeS"])
  if "LateralController" in updates and updates["LateralController"] is not None:
    current["LateralController"] = clamp_lateral_controller(updates["LateralController"])

  parent = os.path.dirname(TUNE_PATH)
  os.makedirs(parent, exist_ok=True)
  fd, tmp_path = tempfile.mkstemp(prefix=".ka2_lat_tune_", dir=parent)
  try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
      json.dump(current, f)
    os.replace(tmp_path, TUNE_PATH)
  except Exception:
    try:
      os.unlink(tmp_path)
    except OSError:
      pass
    raise
  _cache["t"] = 0.0   # invalidate the cached read so the change applies on the next frame
  return current
