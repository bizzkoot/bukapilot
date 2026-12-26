#!/usr/bin/env python3
"""KA2 stop-event measurement (Step 4 of docs/op10_openpilot_1_0_audit.md).

Reads stored rlogs and reports every standstill episode with the model/planner
signals that led into it, so the `should_stop` thresholds and the OSM stop-sign
candidate can be judged from real drives.

  usage: python3 tools/ka2_stop_analysis.py [/data/media/0/realdata/<route>]
"""
import glob
import os
import sys
from collections import Counter

import capnp
import zstandard as zstd

BASEDIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVENT_SCHEMA = os.path.join(BASEDIR, "openpilot", "cereal", "log.capnp")
_car_capnp_dirs = [os.path.join(BASEDIR, d) for d in ("opendbc/car", "opendbc_repo/opendbc/car", "opendbc_repo/opendbc")]
imports = [
  os.path.join(BASEDIR, "openpilot", "cereal"),
  os.path.join(BASEDIR, "openpilot", "cereal", "include"),
  *[d for d in _car_capnp_dirs if os.path.isdir(d)],
  BASEDIR,
]

STANDSTILL_V = 0.3
STANDSTILL_MIN_S = 0.8
LOOKBACK_S = 6.0


def _events(segment_rlog: str):
  capnp.remove_import_hook()
  schema = capnp.load(EVENT_SCHEMA, imports=imports)
  Event = schema.Event
  tmp = "/tmp/ka2_stop_analysis.rlog"
  with open(segment_rlog, "rb") as f, open(tmp, "wb") as out:
    out.write(zstd.ZstdDecompressor().stream_reader(f).read())
  try:
    with open(tmp, "rb") as f:
      while True:
        try:
          yield Event.read(f)
        except Exception:
          break
  finally:
    try:
      os.unlink(tmp)
    except OSError:
      pass


def analyze_segment(segment_rlog: str, seg_id: int):
  t0 = None
  samples = []  # [t, vEgo, enabled, vCruise, gas, brake, model_acc, model_stop, lp_source, lp_aTarget, lp_shouldStop]
  for ev in _events(segment_rlog):
    kind = ev.which()
    t = ev.logMonoTime
    if t0 is None:
      t0 = t
    if kind == "carState" and samples is not None:
      cs = ev.carState
      samples.append([t, float(cs.vEgo), None, float(cs.vCruise), bool(cs.gasPressed), bool(cs.brakePressed),
                      None, None, None, None, None])
    elif kind == "selfdriveState" and samples:
      samples[-1][2] = bool(ev.selfdriveState.enabled)
    elif kind == "modelV2" and samples:
      action = ev.modelV2.action
      samples[-1][6] = float(action.desiredAcceleration)
      samples[-1][7] = bool(action.shouldStop)
    elif kind == "longitudinalPlan" and samples:
      lp = ev.longitudinalPlan
      samples[-1][8] = str(lp.longitudinalPlanSource)
      samples[-1][9] = float(lp.aTarget)
      samples[-1][10] = bool(lp.shouldStop)

  last = {2: False, 6: 0.0, 7: False, 8: "none", 9: 0.0, 10: False}
  for s in samples:
    for j in last:
      if s[j] is None:
        s[j] = last[j]
      else:
        last[j] = s[j]

  episodes = []
  i, n = 0, len(samples)
  while i < n:
    if samples[i][1] < STANDSTILL_V:
      j = i
      while j + 1 < n and samples[j + 1][1] < STANDSTILL_V:
        j += 1
      dur = (samples[j][0] - samples[i][0]) / 1e9
      if dur >= STANDSTILL_MIN_S:
        k0 = i
        while k0 > 0 and (samples[i][0] - samples[k0][0]) / 1e9 < LOOKBACK_S:
          k0 -= 1
        back = samples[k0:i + 1]
        stop_window = samples[i:j + 1]
        episodes.append({
          "seg": seg_id,
          "t": round((samples[i][0] - t0) / 1e9, 1),
          "dur_s": round(dur, 1),
          "engaged": int(any(s[2] for s in stop_window)),
          "min_model_accel": round(min((s[6] for s in back), default=0.0), 2),
          "should_stop_seen": int(any(s[7] for s in back) or any(s[10] for s in back)),
          "plan_source": Counter(s[8] for s in stop_window).most_common(1)[0][0],
          "v_cruise_kph": round(samples[i][3]),
          "gas": int(any(s[4] for s in stop_window)),
          "brake": int(any(s[5] for s in stop_window)),
        })
      i = j + 1
    else:
      i += 1
  return episodes


def analyze_route(route_prefix: str):
  segs = sorted(glob.glob(route_prefix + "--*/rlog.zst"),
                key=lambda p: int(p.split("--")[-1].split("/")[0]))
  segs = [s for s in segs if os.path.isfile(s)]
  episodes = []
  for p in segs:
    episodes += analyze_segment(p, int(p.split("--")[-1].split("/")[0]))
  engaged = [e for e in episodes if e["engaged"]]
  print(f"route {os.path.basename(route_prefix)}  segments={len(segs)}  standstills={len(episodes)}  engaged={len(engaged)}")
  print("plan source at standstill:", dict(Counter(e["plan_source"] for e in episodes)))
  print("shouldStop seen in the 6s before a standstill:", sum(e["should_stop_seen"] for e in episodes), "/", len(episodes))
  for e in engaged:
    print(" engaged stop:", e)
  if not engaged:
    print(" no engaged stop events -> not enough evidence to tune should_stop / OSM stop candidate")
  return episodes


def main():
  if len(sys.argv) > 1:
    routes = [sys.argv[1].rstrip("/")]
  else:
    realdata = "/data/media/0/realdata"
    prefixes = sorted({os.path.dirname(d + "/x").rsplit("/", 1)[0] for d in glob.glob(realdata + "/*--*")})
    routes = sorted(prefixes)
  for r in routes:
    analyze_route(r)


if __name__ == "__main__":
  main()
