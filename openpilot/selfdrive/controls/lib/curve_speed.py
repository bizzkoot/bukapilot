import math
import numpy as np

from openpilot.common.constants import ACCELERATION_DUE_TO_GRAVITY

MAX_LAT_ACCEL = 2.8
MAX_ACCEL_OFFSET = 0.5
MAX_OFFSET_JERK = 0.5
LOOKAHEAD_TIME = 6.0

MIN_CURVATURE = 0.005
MIN_SPEED_MPS = 7.0
MAX_DECEL_MPS2 = 1.5
DEFAULT_MAX_LAT_ACCEL = 1.8
MIN_MAX_LAT_ACCEL = 1.2
MAX_MAX_LAT_ACCEL = 2.5
PERSISTENCE_TIME_S = 0.3
CURVATURE_LPF_ALPHA = 0.25


def clamp_max_lat_accel(value) -> float:
  try:
    parsed = float(value)
  except (TypeError, ValueError):
    return DEFAULT_MAX_LAT_ACCEL
  if not math.isfinite(parsed):
    return DEFAULT_MAX_LAT_ACCEL
  return float(np.clip(parsed, MIN_MAX_LAT_ACCEL, MAX_MAX_LAT_ACCEL))


class CurveSpeed:
  def __init__(self, dt):
    self.dt = dt
    self.accel_offset = 0.0

  def reset(self):
    self.accel_offset = 0.0

  def update(self, model, roll):
    target = 0.0
    for t, v, yaw_rate in zip(model.position.t, model.velocity.x, model.orientationRate.z, strict=False):
      # lat_accel = v * yaw_rate - ACCELERATION_DUE_TO_GRAVITY * (roll + predicted_roll)
      lat_accel = v * yaw_rate - ACCELERATION_DUE_TO_GRAVITY * roll
      if t < LOOKAHEAD_TIME and abs(lat_accel) >= MAX_LAT_ACCEL:
        target = -MAX_ACCEL_OFFSET
        break
    max_step = MAX_OFFSET_JERK * self.dt
    self.accel_offset = float(np.clip(target, self.accel_offset - max_step, self.accel_offset + max_step))
    return self.accel_offset


class CurveSpeedController:
  """Opt-in, vision-only curvature speed cap with LPF, persistence, and gentle decel ramp."""

  MIN_CURVATURE = MIN_CURVATURE
  MIN_SPEED_MPS = MIN_SPEED_MPS
  MAX_DECEL_MPS2 = MAX_DECEL_MPS2

  def __init__(self, dt: float, persistence_s: float = PERSISTENCE_TIME_S, alpha: float = CURVATURE_LPF_ALPHA):
    self.dt = dt
    self.persistence_s = persistence_s
    self.alpha = alpha
    self.filtered_curvature = 0.0
    self.curve_timer_s = 0.0
    self.v_target_prev = None
    self.active = False

  def reset(self):
    self.filtered_curvature = 0.0
    self.curve_timer_s = 0.0
    self.v_target_prev = None
    self.active = False

  def update(
    self,
    peak_curvature: float,
    v_ego: float,
    v_cruise: float,
    *,
    desire_active: bool = False,
    blinker_active: bool = False,
    enabled: bool = False,
    max_lat_accel: float = DEFAULT_MAX_LAT_ACCEL,
  ) -> float:
    if not enabled:
      self.reset()
      return float(v_cruise)

    if desire_active or blinker_active:
      self.filtered_curvature = 0.0
      self.curve_timer_s = 0.0
      self.active = False
      self.v_target_prev = float(v_cruise)
      return float(v_cruise)

    curv = abs(float(peak_curvature)) if math.isfinite(peak_curvature) else 0.0
    self.filtered_curvature = self.alpha * curv + (1.0 - self.alpha) * self.filtered_curvature

    if self.filtered_curvature >= self.MIN_CURVATURE:
      self.curve_timer_s += self.dt
    else:
      self.curve_timer_s = 0.0

    if self.curve_timer_s < self.persistence_s:
      self.active = False
      self.v_target_prev = float(v_cruise)
      return float(v_cruise)

    lat_accel = clamp_max_lat_accel(max_lat_accel)
    v_curve = math.sqrt(lat_accel / self.filtered_curvature)
    v_curve = max(self.MIN_SPEED_MPS, v_curve)
    v_raw = min(float(v_cruise), v_curve)

    # Apply gentle deceleration ramp so speed never step-drops into a bend.
    v_ref = float(v_ego) if self.v_target_prev is None else self.v_target_prev
    min_allowed = max(self.MIN_SPEED_MPS, v_ref - self.MAX_DECEL_MPS2 * self.dt)
    v_target = max(v_raw, min_allowed) if v_raw < v_ref else v_raw
    v_target = min(float(v_cruise), v_target)

    self.v_target_prev = v_target
    self.active = v_target < float(v_cruise) - 0.1
    return v_target

