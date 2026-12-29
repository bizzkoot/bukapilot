import numpy as np
from openpilot.common.constants import ACCELERATION_DUE_TO_GRAVITY
from openpilot.common.realtime import DT_CTRL, DT_MDL

MIN_SPEED = 1.0
CONTROL_N = 17
# This is a turn radius smaller than most cars can achieve
MAX_CURVATURE = 0.2
MIN_STABLE_DELAY = 0.3

# EU guidelines
MAX_LATERAL_JERK = 5.0  # m/s^3
MAX_LATERAL_ACCEL_NO_ROLL = 3.0  # m/s^2


KA2_STANDSTILL_V = 0.3                # m/s, treat ego as stopped
KA2_LEAD_STOPPED_V = 0.3              # m/s, update dRel baseline while lead is stopped
KA2_LEAD_DEPART_V = 1.0               # m/s, lead must exceed this to confirm departure
KA2_LEAD_DEPART_HOLD_S = 0.3          # s, lead speed must stay above threshold continuously
KA2_LEAD_DEPART_DREL_GROWTH_M = 0.4   # m, lead gap must open from standstill baseline
KA2_LEAD_CRAWL_DREL_GROWTH_M = 2.0    # m, slow-queue release when vLeadK is 0.3-1.0 m/s


def should_stop(v_ego: float, a_target: float) -> bool:
  return bool(v_ego < 0.3 and a_target < 0.1)


class Ka2StandstillGate:
  """KA2 standstill hold gate.

  While stopped (v_ego < KA2_STANDSTILL_V), keeps the car held unless:
  - the driver presses gas, OR
  - a lead vehicle is present and departure is confirmed:
      * fast departure: vLeadK > 1.0 m/s sustained >= 0.3 s AND dRel grown >= 0.4 m, OR
      * slow crawl:     vLeadK > 0.3 m/s AND dRel grown >= 2.0 m sustained >= 0.3 s.

  With no lead present at a standstill (e.g. red light), auto-release is
  disabled and driver gas is required to move.
  """

  def __init__(self, dt: float = DT_MDL):
    self.dt = float(dt)
    self.reset()

  def reset(self):
    self._d_rel_baseline: float | None = None
    self._lead_depart_s: float = 0.0
    self._lead_crawl_s: float = 0.0
    self._released: bool = False
    self._released_by_lead: bool = False

  def update(self, v_ego: float, brake_pressed: bool, gas_pressed: bool,
             lead_present: bool, lead_v_lead_k: float, lead_d_rel: float,
             dt: float | None = None) -> tuple[bool, bool]:
    """Return (hold_standstill, lead_departing)."""
    step_dt = self.dt if dt is None else float(dt)

    if v_ego >= KA2_STANDSTILL_V:
      self.reset()
      return False, False

    if brake_pressed:
      self._released = False
      self._released_by_lead = False
      self._lead_depart_s = 0.0
      self._lead_crawl_s = 0.0
      self._d_rel_baseline = float(lead_d_rel) if lead_present else None
      return True, False

    if gas_pressed:
      self._released = True
      self._released_by_lead = False
      self._lead_depart_s = 0.0
      self._lead_crawl_s = 0.0
      return False, False

    if lead_present:
      if self._d_rel_baseline is None or lead_v_lead_k <= KA2_LEAD_STOPPED_V:
        self._d_rel_baseline = float(lead_d_rel)
      if lead_v_lead_k > KA2_LEAD_DEPART_V:
        self._lead_depart_s += step_dt
      else:
        self._lead_depart_s = 0.0
      d_rel_delta = float(lead_d_rel) - self._d_rel_baseline
      if lead_v_lead_k > KA2_LEAD_STOPPED_V and d_rel_delta >= KA2_LEAD_CRAWL_DREL_GROWTH_M:
        self._lead_crawl_s += step_dt
      else:
        self._lead_crawl_s = 0.0
    else:
      self._d_rel_baseline = None
      self._lead_depart_s = 0.0
      self._lead_crawl_s = 0.0
      d_rel_delta = 0.0

    if self._released:
      lead_departing = self._released_by_lead and lead_present and lead_v_lead_k > KA2_LEAD_STOPPED_V
      return False, lead_departing

    fast_depart = (
      lead_present and
      self._lead_depart_s >= KA2_LEAD_DEPART_HOLD_S and
      d_rel_delta >= KA2_LEAD_DEPART_DREL_GROWTH_M
    )
    slow_crawl = (
      lead_present and
      self._lead_crawl_s >= KA2_LEAD_DEPART_HOLD_S
    )
    if fast_depart or slow_crawl:
      self._released = True
      self._released_by_lead = True
      return False, True

    return True, False


def ka2_lead_depart_resume(v_ego: float, brake_pressed: bool, lead_present: bool, lead_v_lead: float) -> bool:
  # KA2: legacy stateless check kept for compatibility; planner uses Ka2StandstillGate.
  return bool(v_ego < KA2_STANDSTILL_V and not brake_pressed and lead_present and lead_v_lead > KA2_LEAD_DEPART_V)


def ka2_allow_cruise_resume(a_cruise: float, a_e2e: float, experimental_mode: bool,
                            should_stop_e2e: bool = False, v_ego: float = KA2_STANDSTILL_V) -> bool:
  # KA2: when moving (v_ego >= 0.3), ExperimentalMode is OFF, and the e2e model is not
  # requesting braking or a stop (a_e2e >= 0.0 after curve_offset/accel_boost and not
  # should_stop_e2e), let cruise resume to set speed instead of being capped by a timid e2e
  # candidate. Disabled at standstill so it never amplifies a tiny e2e release into an MPC jump.
  return bool(v_ego >= KA2_STANDSTILL_V and not experimental_mode and not should_stop_e2e and a_e2e >= 0.0 and a_cruise >= a_e2e)

def clamp(val, min_val, max_val):
  clamped_val = float(np.clip(val, min_val, max_val))
  return clamped_val, clamped_val != val

def smooth_value(val, prev_val, tau, dt=DT_MDL):
  alpha = 1 - np.exp(-dt/tau) if tau > 0 else 1
  return alpha * val + (1 - alpha) * prev_val

def clip_curvature(v_ego, prev_curvature, new_curvature, roll) -> tuple[float, bool]:
  # This function respects ISO lateral jerk and acceleration limits + a max curvature
  v_ego = max(v_ego, MIN_SPEED)
  max_curvature_rate = MAX_LATERAL_JERK / (v_ego ** 2)  # inexact calculation, check https://github.com/commaai/openpilot/pull/24755
  new_curvature = np.clip(new_curvature,
                          prev_curvature - max_curvature_rate * DT_CTRL,
                          prev_curvature + max_curvature_rate * DT_CTRL)

  roll_compensation = roll * ACCELERATION_DUE_TO_GRAVITY
  max_lat_accel = MAX_LATERAL_ACCEL_NO_ROLL + roll_compensation
  min_lat_accel = -MAX_LATERAL_ACCEL_NO_ROLL + roll_compensation
  new_curvature, limited_accel = clamp(new_curvature, min_lat_accel / v_ego ** 2, max_lat_accel / v_ego ** 2)

  new_curvature, limited_max_curv = clamp(new_curvature, -MAX_CURVATURE, MAX_CURVATURE)
  return float(new_curvature), limited_accel or limited_max_curv


def get_accel_from_plan(speeds, accels, t_idxs, action_t=DT_MDL):
  if len(speeds) == len(t_idxs):
    v_now = speeds[0]
    a_now = accels[0]
    if action_t < MIN_STABLE_DELAY:
      v_target = v_now + (action_t / MIN_STABLE_DELAY) * (np.interp(MIN_STABLE_DELAY, t_idxs, speeds) - v_now)
    else:
      v_target = np.interp(action_t, t_idxs, speeds)
    a_target = 2 * (v_target - v_now) / (action_t) - a_now
  else:
    a_target = 0.0
  return a_target

def curv_from_psis(psi_target, psi_rate, vego, action_t):
  vego = np.clip(vego, MIN_SPEED, np.inf)
  curv_from_psi = psi_target / (vego * action_t)
  return 2*curv_from_psi - psi_rate / vego

def get_curvature_from_plan(yaws, yaw_rates, t_idxs, vego, action_t):
  if action_t < MIN_STABLE_DELAY:
    psi_target = (action_t / MIN_STABLE_DELAY) * np.interp(MIN_STABLE_DELAY, t_idxs, yaws)
  else:
    psi_target = np.interp(action_t, t_idxs, yaws)
  psi_rate = yaw_rates[0]
  return curv_from_psis(psi_target, psi_rate, vego, action_t)
