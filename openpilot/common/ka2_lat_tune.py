import json
import os
import tempfile

TUNE_PATH = "/data/params/ka2_lat_tune.json"
ALLOWED_LOOKAHEAD = (0.0, 0.1, 0.2)
ALLOWED_DELTA_UP = (3, 4, 5)


def clamp_flag(raw) -> str:
  return "1" if str(raw).strip().lower() in ("1", "true", "yes", "on") else "0"


def clamp_lookahead(raw) -> str:
  try:
    val = float(raw)
    best = min(ALLOWED_LOOKAHEAD, key=lambda x: abs(x - max(0.0, min(0.2, val))))
  except (TypeError, ValueError):
    best = 0.0
  return "0.0" if best == 0.0 else f"{best:.2f}"


def clamp_delta_up(raw) -> str:
  try:
    val = int(round(float(raw)))
    best = max(3, min(5, val))
  except (TypeError, ValueError):
    best = 3
  return str(best)


def read_lat_tune() -> dict[str, str]:
  data = {}
  try:
    with open(TUNE_PATH, "r", encoding="utf-8") as f:
      loaded = json.load(f)
      if isinstance(loaded, dict):
        data = loaded
  except Exception:
    pass
  return {
    "CornerLookahead": clamp_lookahead(data.get("CornerLookahead", "0.0")),
    "DngaSteerDeltaUp": clamp_delta_up(data.get("DngaSteerDeltaUp", "3")),
    "CemModelStop": clamp_flag(data.get("CemModelStop", "0")),
    "CemLowSpeed": clamp_flag(data.get("CemLowSpeed", "0")),
  }


def write_lat_tune(updates: dict) -> dict[str, str]:
  current = read_lat_tune()
  if "CornerLookahead" in updates and updates["CornerLookahead"] is not None:
    current["CornerLookahead"] = clamp_lookahead(updates["CornerLookahead"])
  if "DngaSteerDeltaUp" in updates and updates["DngaSteerDeltaUp"] is not None:
    current["DngaSteerDeltaUp"] = clamp_delta_up(updates["DngaSteerDeltaUp"])
  if "CemModelStop" in updates and updates["CemModelStop"] is not None:
    current["CemModelStop"] = clamp_flag(updates["CemModelStop"])
  if "CemLowSpeed" in updates and updates["CemLowSpeed"] is not None:
    current["CemLowSpeed"] = clamp_flag(updates["CemLowSpeed"])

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
  return current
