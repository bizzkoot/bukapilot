"""Non-persistent runtime helper for KA2 Parked Update Mode.

Stores state in /tmp (RAM-only tmpfs) so a reboot or power cycle ALWAYS clears
it and KA2 can never be stuck in forced-offroad mode.
"""

import json
import os
import tempfile
import time

UPDATE_MODE_PATH = "/tmp/ka2_update_mode.json"
DEFAULT_TTL_S = 1800.0  # 30 minutes (also caps the parked shutdown pause)
DISCONNECT_TIMEOUT_S = 120.0  # 2 minutes without companion app heartbeat
STANDSTILL_DEBOUNCE_S = 1.5
BUSY_KEYWORDS = ("download", "fetch", "check", "finaliz", "install")


def is_updater_busy(updater_state: str | None) -> bool:
  if not updater_state:
    return False
  low = str(updater_state).lower()
  return any(kw in low for kw in BUSY_KEYWORDS)


def read_update_mode() -> dict | None:
  try:
    with open(UPDATE_MODE_PATH, "r", encoding="utf-8") as f:
      data = json.load(f)
    if isinstance(data, dict):
      return data
  except Exception:
    pass
  return None


def _write_update_mode(payload: dict) -> None:
  parent = os.path.dirname(UPDATE_MODE_PATH) or "/tmp"
  os.makedirs(parent, exist_ok=True)
  fd, tmp_path = tempfile.mkstemp(prefix=".ka2_update_mode_", dir=parent)
  try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
      json.dump(payload, f)
    os.replace(tmp_path, UPDATE_MODE_PATH)
  except Exception:
    try:
      os.unlink(tmp_path)
    except OSError:
      pass
    raise


def enter_update_mode(now: float | None = None, ttl_s: float = DEFAULT_TTL_S, source: str = "kommuai-app") -> dict:
  ts = time.time() if now is None else float(now)
  payload = {
    "source": source,
    "enteredAt": ts,
    "lastSeenAt": ts,
    "expiresAt": ts + float(ttl_s),
  }
  _write_update_mode(payload)
  return payload


def touch_update_mode(now: float | None = None) -> bool:
  data = read_update_mode()
  if data is None:
    return False
  data["lastSeenAt"] = time.time() if now is None else float(now)
  try:
    _write_update_mode(data)
    return True
  except Exception:
    return False


def clear_update_mode() -> None:
  try:
    os.unlink(UPDATE_MODE_PATH)
  except FileNotFoundError:
    pass
  except OSError:
    pass


def is_update_mode_active(updater_state: str | None = None, now: float | None = None, auto_clear: bool = False) -> bool:
  data = read_update_mode()
  if data is None:
    return False

  # Never exit update mode while updated.py is actively checking/downloading/finalizing.
  if is_updater_busy(updater_state):
    return True

  ts = time.time() if now is None else float(now)
  try:
    expires_at = float(data.get("expiresAt", 0.0))
    last_seen_at = float(data.get("lastSeenAt", 0.0))
  except (TypeError, ValueError):
    if auto_clear:
      clear_update_mode()
    return False

  expired = ts > expires_at
  disconnected = (ts - last_seen_at) > DISCONNECT_TIMEOUT_S
  if expired or disconnected:
    if auto_clear:
      clear_update_mode()
    return False
  return True
