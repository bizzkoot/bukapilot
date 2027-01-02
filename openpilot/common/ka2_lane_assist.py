"""KA2 lane-centering assist: a slow, bounded nudge added to plan-derived curvature (PDC).

The Scarab plan wanders ~+-0.45 m off lane center (worst at 45-60 km/h) and PDC follows it
faithfully; the model action head does correct it, but at ~2x the plan's lane-error gain and
with no deadband, which is what produced the 2026-12-28 8-10 s weave. This cancels the slow
(>10 s, ~half the offset variance) part of the offset and leaves the 0.1-0.3 Hz band alone:
the 2 s offset low-pass halves the loop gain by 0.15 Hz while keeping ~95 % at DC.

Sign convention: model frame, +y is right (inner left lane line y < 0) and +curvature is a right
turn. Checked against the re-inferred/live outputs: ldw.py puts the right line at +y, and
`get_curvature_from_plan`'s sign matches d2y/dx2 of the plan's own y(x) on
2027-01-02--03-20-35--1. Physics have the plant respond to accel, so the correction is computed
in m/s^2 and divided by v^2; a fixed accel clamp means the curvature authority falls as 1/v^2,
i.e. it fades out exactly where the loop has the least phase margin.
"""
import math

import numpy as np

DEFAULT_DT = 0.05        # modeld runs at 20 Hz

TAU_S = 2.0              # offset low-pass time constant
DEADBAND_M = 0.20        # no correction inside +-0.20 m of lane center
GAIN_ACC = 0.20          # m/s^2 per m of offset past the deadband
CLAMP_ACC = 0.13         # m/s^2; ~the 0.125 needed to cancel the 45-60 km/h drift in 2 s
X_LOOK_M = 15.0          # lookahead where path and lane center are compared
LANE_WIDTH_RANGE = (1.8, 5.5)
PROB_MIN = 0.7           # both inner lane lines must be at least this confident
V_MIN = 25.0 / 3.6       # no assist below 25 km/h (lanes unreliable, low-speed freeze)
TAPER_START = 60.0 / 3.6
TAPER_END = 80.0 / 3.6   # assist fully off at 80 km/h


def offset_at(plan_x, plan_y, lane_x, left_y, right_y, x=X_LOOK_M):
  """Planned-path lateral offset from lane center at `x` metres; None when unusable."""
  lane_x, left_y, right_y = np.asarray(lane_x, dtype=float), np.asarray(left_y, dtype=float), np.asarray(right_y, dtype=float)
  plan_x, plan_y = np.asarray(plan_x, dtype=float), np.asarray(plan_y, dtype=float)
  if len(lane_x) < 2 or len(plan_x) < 2 or x > float(lane_x[-1]) or x > float(plan_x[-1]):
    return None
  lo, hi = float(np.interp(x, lane_x, left_y)), float(np.interp(x, lane_x, right_y))
  if not (LANE_WIDTH_RANGE[0] <= hi - lo <= LANE_WIDTH_RANGE[1]):
    return None
  return float(np.interp(x, plan_x, plan_y)) - 0.5 * (lo + hi)


def taper(v_ego):
  if v_ego <= TAPER_START:
    return 1.0
  if v_ego >= TAPER_END:
    return 0.0
  return (TAPER_END - v_ego) / (TAPER_END - TAPER_START)


class LaneAssist:
  """Filtered offset -> curvature correction; 0.0 whenever it must not act."""

  def __init__(self):
    self.e = 0.0

  def update(self, offset_m, v_ego, dt=DEFAULT_DT):
    if offset_m is None or not (V_MIN <= v_ego) or not math.isfinite(offset_m):
      self.e = 0.0                      # no stale nudge when the gates close
      return 0.0
    self.e += (dt / (TAU_S + dt)) * (offset_m - self.e)
    excess = abs(self.e) - DEADBAND_M
    if excess <= 0.0:
      return 0.0
    acc = min(GAIN_ACC * excess, CLAMP_ACC) * taper(v_ego)
    # +e means the plan sits right of lane center -> steer left (negative curvature) -> curvature decreases
    return -math.copysign(acc, self.e) / (v_ego * v_ego)
