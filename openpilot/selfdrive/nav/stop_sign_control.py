"""Stop-sign braking for an OSM stop node lying on the active route.

Approach -> hold stopped until the driver resumes -> done (re-arms only when the
sign is behind us). Feeds the longitudinal planner as an accel candidate.
"""

DEFAULT_MAX_DECEL = 2.5     # m/s^2
DEFAULT_OFFSET_M = 2.0      # aim to stop this far before the node
DEFAULT_APPROACH_M = 80.0   # start braking inside this distance
HOLD_SPEED_MPS = 0.3
ARRIVED_M = 1.0


class StopSignController:
  def __init__(self, max_decel: float = DEFAULT_MAX_DECEL, offset_m: float = DEFAULT_OFFSET_M,
               approach_m: float = DEFAULT_APPROACH_M):
    self.max_decel = max_decel
    self.offset_m = offset_m
    self.approach_m = approach_m
    self.state = 'idle'

  def reset(self) -> None:
    self.state = 'idle'

  def update(self, v_ego: float, distance: float | None, gas_pressed: bool = False,
             enabled: bool = True) -> tuple[float, bool] | None:
    """Return (accel_candidate, should_stop) or None when not acting."""
    if not enabled or distance is None or distance < 0.0:
      self.reset()
      return None

    if self.state == 'done':
      if distance > self.approach_m:   # sign is behind us / a new one ahead
        self.state = 'idle'
      return None

    if distance > self.approach_m:
      return None

    remaining = distance - self.offset_m

    if self.state == 'holding':
      if gas_pressed:
        self.state = 'done'
        return None
      return -self.max_decel, True

    if remaining <= ARRIVED_M or v_ego <= HOLD_SPEED_MPS:
      self.state = 'holding'
      if gas_pressed:
        self.state = 'done'
        return None
      return -self.max_decel, True

    accel = -(v_ego * v_ego) / (2.0 * remaining)
    return max(accel, -self.max_decel), False
