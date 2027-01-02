import json
import math
import os
import re
from pathlib import Path

import zstandard as zstd
from openpilot.cereal import log as capnp_log
from openpilot.selfdrive.appbridged.video_constants import CACHE_ROOT, REALDATA_ROOT, SEGMENT_RE

LOG_CACHE_DIR = f"{CACHE_ROOT}/logs"
MAX_SUMMARY_POINTS = 160
# Mirrors SEGMENT_RE group 1; the drive id is used as a cache filename so it must be validated.
DRIVE_ID_RE = re.compile(r"^\d{4}-\d{2}-\d{2}--\d{2}-\d{2}-\d{2}$")


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
  rad = math.pi / 180.0
  dlat = (lat2 - lat1) * rad
  dlon = (lon2 - lon1) * rad
  a = math.sin(dlat / 2.0) ** 2 + math.cos(lat1 * rad) * math.cos(lat2 * rad) * math.sin(dlon / 2.0) ** 2
  return 6371000.0 * 2.0 * math.asin(min(1.0, math.sqrt(max(0.0, a))))


def _read_log_bytes(path: Path) -> bytes:
  with path.open("rb") as f:
    raw = f.read()
  if path.suffix == ".zst":
    dctx = zstd.ZstdDecompressor()
    with dctx.stream_reader(raw) as reader:
      return reader.read()
  return raw


def _find_segment_log(seg_dir: Path) -> Path | None:
  for name in ("qlog.zst", "qlog", "rlog.zst", "rlog"):
    p = seg_dir / name
    if p.is_file():
      return p
  return None


def summarize_drive_log(drive_id: str) -> dict:
  if not DRIVE_ID_RE.match(drive_id):
    return {"driveId": drive_id, "ok": False, "error": "drive_not_found"}

  root = Path(REALDATA_ROOT)
  segs: list[tuple[int, Path]] = []
  try:
    for name in os.listdir(root):
      if not (m := SEGMENT_RE.match(name)):
        continue
      if m.group(1) != drive_id:
        continue
      seg_dir = root / name
      if seg_dir.is_dir():
        segs.append((int(m.group(2)), seg_dir))
  except OSError:
    return {"driveId": drive_id, "ok": False, "error": "realdata_unavailable"}

  segs.sort(key=lambda item: item[0])
  seg_logs = [(num, p) for num, seg_dir in segs if (p := _find_segment_log(seg_dir)) is not None]
  log_paths = [p for _, p in seg_logs]
  if not log_paths:
    return {"driveId": drive_id, "ok": False, "error": "drive_not_found"}

  # Only reuse the cache while no log has been written since it was stored; a drive still being
  # recorded keeps touching its newest log, so it is re-summarised instead of cached half-way.
  cache_path = Path(LOG_CACHE_DIR) / f"{drive_id}.v2.json"
  if cache_path.is_file() and cache_path.stat().st_mtime > max(p.stat().st_mtime for p in log_paths):
    try:
      return json.loads(cache_path.read_text())
    except Exception:
      pass

  engaged = False
  points: list[list] = []
  total_dist_m = 0.0
  assisted_dist_m = 0.0
  total_dur_ms = 0
  assisted_dur_ms = 0
  start_ts_ms = 0
  end_ts_ms = 0
  # First GPS timestamp per realdata segment so the app can align dashcam playback to the drive log.
  segment_starts_ms: dict[str, int] = {}
  last_lat = None
  last_lon = None
  last_ts_ms = 0
  last_sample_ts_ms = 0

  for seg_num, log_path in seg_logs:
    try:
      raw = _read_log_bytes(log_path)
      for evt in capnp_log.Event.read_multiple_bytes(raw):
        w = evt.which()
        if w == "selfdriveState":
          engaged = bool(evt.selfdriveState.enabled)
        elif w in ("gpsLocation", "gpsLocationExternal"):
          g = getattr(evt, w)
          lat = float(getattr(g, "latitude", 0.0) or 0.0)
          lon = float(getattr(g, "longitude", 0.0) or 0.0)
          has_fix = bool(getattr(g, "hasFix", True))
          if not has_fix or (abs(lat) < 0.001 and abs(lon) < 0.001):
            continue
          ts_ms = int(getattr(g, "unixTimestampMillis", 0) or 0)
          if ts_ms <= 0:
            ts_ms = int(evt.logMonoTime // 1_000_000)
          if start_ts_ms == 0:
            start_ts_ms = ts_ms
          end_ts_ms = ts_ms
          if str(seg_num) not in segment_starts_ms:
            segment_starts_ms[str(seg_num)] = ts_ms

          if last_lat is not None and last_lon is not None:
            dist = _haversine_m(last_lat, last_lon, lat, lon)
            dt = max(0, ts_ms - last_ts_ms)
            if 0.0 <= dist <= 500.0:
              total_dist_m += dist
              if engaged:
                assisted_dist_m += dist
            if dt <= 30_000:
              total_dur_ms += dt
              if engaged:
                assisted_dur_ms += dt

          last_lat = lat
          last_lon = lon
          last_ts_ms = ts_ms

          if not points or (ts_ms - last_sample_ts_ms >= 3000):
            # [lat, lon, engaged, timestampMs, speedKph] — the app replays speed/engagement over video.
            speed_mps = float(getattr(g, "speed", 0.0) or 0.0)
            points.append([round(lat, 5), round(lon, 5), 1 if engaged else 0, ts_ms, round(speed_mps * 3.6, 1)])
            last_sample_ts_ms = ts_ms
    except Exception:
      continue

  if len(points) > MAX_SUMMARY_POINTS:
    step = len(points) / MAX_SUMMARY_POINTS
    sampled = [points[int(i * step)] for i in range(MAX_SUMMARY_POINTS - 1)]
    sampled.append(points[-1])
    points = sampled

  summary = {
    "driveId": drive_id,
    "ok": len(points) >= 2,
    "startTimeMs": start_ts_ms,
    "endTimeMs": end_ts_ms,
    "totalDistanceM": round(total_dist_m, 1),
    "assistedDistanceM": round(assisted_dist_m, 1),
    "totalDurationMs": total_dur_ms,
    "assistedDurationMs": assisted_dur_ms,
    "points": points,
    "segmentStartsMs": segment_starts_ms,
  }
  if summary["ok"]:
    try:
      os.makedirs(LOG_CACHE_DIR, exist_ok=True)
      cache_path.write_text(json.dumps(summary, separators=(",", ":")))
    except OSError:
      pass
  return summary
