"""KA2 runtime OSM state (speed limit + stop-sign distance).

navigationd writes it; longitudinal_planner reads it. Kept out of the Params
registry so no C++ rebuild is needed (same reason as ka2_lat_tune).
"""
import json
import os
import tempfile
import time

STATE_PATH = "/data/params/ka2_osm_state.json"
READ_TTL_S = 0.5
DEFAULT = {"speedLimitKph": 0, "stopSignDistance": -1.0, "appliedCapKph": 0, "active": False}

_cache: dict = {"t": 0.0, "data": dict(DEFAULT)}


def _parse(raw: dict) -> dict:
  try:
    limit = int(raw.get("speedLimitKph", 0) or 0)
  except (TypeError, ValueError):
    limit = 0
  try:
    stop = float(raw.get("stopSignDistance", -1.0))
  except (TypeError, ValueError):
    stop = -1.0
  try:
    cap = int(raw.get("appliedCapKph", 0) or 0)
  except (TypeError, ValueError):
    cap = 0
  return {
    "speedLimitKph": max(0, min(limit, 200)),
    "stopSignDistance": stop if stop >= 0 else -1.0,
    "appliedCapKph": max(0, min(cap, 200)),
    "active": bool(raw.get("active", False)),
  }


def read(now: float | None = None) -> dict:
  now = time.monotonic() if now is None else now
  if now - _cache["t"] < READ_TTL_S:
    return _cache["data"]
  try:
    with open(STATE_PATH, "r", encoding="utf-8") as f:
      data = _parse(json.load(f))
  except Exception:
    data = dict(DEFAULT)
  _cache["t"], _cache["data"] = now, data
  return data


def write(updates: dict) -> dict:
  current = dict(DEFAULT)
  try:
    with open(STATE_PATH, "r", encoding="utf-8") as f:
      current = _parse(json.load(f))
  except Exception:
    pass
  current = _parse({**current, **updates})
  parent = os.path.dirname(STATE_PATH)
  os.makedirs(parent, exist_ok=True)
  fd, tmp = tempfile.mkstemp(prefix=".ka2_osm_state_", dir=parent)
  try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
      json.dump(current, f)
    os.replace(tmp, STATE_PATH)
  except Exception:
    try:
      os.unlink(tmp)
    except OSError:
      pass
    raise
  _cache["t"], _cache["data"] = time.monotonic(), current
  return current


def clear() -> None:
  try:
    os.unlink(STATE_PATH)
  except OSError:
    pass
  _cache["t"], _cache["data"] = time.monotonic(), dict(DEFAULT)
