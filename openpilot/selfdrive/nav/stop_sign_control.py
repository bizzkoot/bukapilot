"""Stop-sign braking for an OSM stop node lying on the active route.

Approach -> hold stopped until the driver resumes -> done (re-arms only when the
sign is behind us). Feeds the longitudinal planner as an accel candidate.
"""

DEFAULT_MAX_DECEL = 2.5     # m/s^2
DEFAULT_OFFSET_M = 2.0      # aim to stop this far before the node
DEFAULT_APPROACH_M = 80.0   # start braking inside this distance
HOLD_IN_M = 0.5             # declare "holding" only this close to the stop point
COMMAND_JERK = 2.5          # m/s^3, rate limit on the commanded decel
RAMP_LEAD_S = 0.5           # s of extra distance to compensate the ramp lag
DT_DEFAULT = 0.05           # planner (longitudinal_planner) runs at 20 Hz


class StopSignController:
  def __init__(self, max_decel: float = DEFAULT_MAX_DECEL, offset_m: float = DEFAULT_OFFSET_M,
               approach_m: float = DEFAULT_APPROACH_M):
    self.max_decel = max_decel
    self.offset_m = offset_m
    self.approach_m = approach_m
    self.state = 'idle'
    self.a_cmd = 0.0

  def reset(self) -> None:
    self.state = 'idle'
    self.a_cmd = 0.0

  def update(self, v_ego: float, distance: float | None, gas_pressed: bool = False,
             enabled: bool = True, dt: float = DT_DEFAULT) -> tuple[float, bool] | None:
    """Return (accel_candidate, should_stop) or None when not acting."""
    if not enabled or distance is None or distance < 0.0:
      self.reset()
      return None

    if self.state == 'done':
      if distance > self.approach_m:   # sign is behind us / a new one ahead
        self.reset()
      return None

    if distance > self.approach_m:
      # Sign out of range again (jitter, route change, a different sign ahead): drop the
      # command and any latched hold, or re-entry would resume _hold (-max_decel) from
      # up to approach_m away.
      self.reset()
      return None

    remaining = distance - self.offset_m

    if self.state == 'holding':
      if gas_pressed:
        self.state = 'done'
        self.a_cmd = 0.0
        return None
      return self._hold(dt)

    # Hold only at the stop point. Previously any speed <= 0.3 m/s latched the hold and
    # commanded -max_decel from up to approach_m away (e.g. crawling in traffic).
    if remaining <= HOLD_IN_M:
      self.state = 'holding'
      if gas_pressed:
        self.state = 'done'
        self.a_cmd = 0.0
        return None
      return self._hold(dt)

    # Required decel to stop in the remaining distance, started a lead distance early so
    # the ramp lag below does not make the stop late.
    rem_eff = max(remaining - v_ego * RAMP_LEAD_S, 0.1)
    a_req = max(-(v_ego * v_ego) / (2.0 * rem_eff), -self.max_decel)

    step = COMMAND_JERK * dt
    self.a_cmd = min(max(a_req, self.a_cmd - step), self.a_cmd + step)
    return self.a_cmd, False

  def _hold(self, dt: float) -> tuple[float, bool]:
    # Ramp into the hold at the same jerk limit instead of stepping straight to -max_decel.
    self.a_cmd = max(-self.max_decel, self.a_cmd - COMMAND_JERK * dt)
    return self.a_cmd, True
