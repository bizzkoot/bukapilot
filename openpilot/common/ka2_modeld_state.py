"""KA2 modeld state (backend, model file, sha256, load time, dropped frames).

modeld writes it at startup and again whenever frames are dropped; appbridged
reads it for the companion app Test tab. Kept out of the Params registry so no
C++ rebuild is needed.
"""
import json
import os
import tempfile

STATE_PATH = "/data/params/ka2_modeld_state.json"
DEFAULT = {"backend": "", "model": "", "sha256": "", "loadSeconds": 0.0, "droppedFrames": 0,
           "visionMs": 0.0, "policyMs": 0.0}


def _parse(raw: dict) -> dict:
  def _text(key: str, limit: int) -> str:
    val = raw.get(key, "")
    return val[:limit] if isinstance(val, str) else ""
  try:
    load = float(raw.get("loadSeconds", 0.0) or 0.0)
  except (TypeError, ValueError, OverflowError):
    load = 0.0
  try:
    dropped = int(raw.get("droppedFrames", 0) or 0)
  except (TypeError, ValueError, OverflowError):
    dropped = 0
  def _ms(key: str) -> float:
    try:
      val = float(raw.get(key, 0.0) or 0.0)
    except (TypeError, ValueError, OverflowError):
      val = 0.0
    return round(max(0.0, val), 2)
  return {
    "backend": _text("backend", 32),
    "model": _text("model", 96),
    "sha256": _text("sha256", 64),
    "loadSeconds": round(max(0.0, load), 2),
    "droppedFrames": max(0, dropped),
    "visionMs": _ms("visionMs"),
    "policyMs": _ms("policyMs"),
  }


def read() -> dict:
  try:
    with open(STATE_PATH, "r", encoding="utf-8") as f:
      loaded = json.load(f)
      if isinstance(loaded, dict):
        return _parse(loaded)
  except Exception:
    pass
  return dict(DEFAULT)


def write(updates: dict) -> dict:
  out = _parse({**read(), **(updates or {})})
  parent = os.path.dirname(STATE_PATH)
  os.makedirs(parent, exist_ok=True)
  fd, tmp = tempfile.mkstemp(prefix=".ka2_modeld_state_", dir=parent)
  try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
      json.dump(out, f)
    os.replace(tmp, STATE_PATH)
  except Exception:
    try:
      os.unlink(tmp)
    except OSError:
      pass
    raise
  return out
