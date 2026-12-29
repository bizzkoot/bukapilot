"""Green-light and lead-departing chimes.

Both come from outputs the openpilot 1.0 model already gives us: the end-to-end
stop prediction (longitudinalPlan.shouldStop) and the model lead track
(modelV2.leadsV3). No extra model head is involved.
"""
import time

STANDSTILL_V = 0.3       # m/s, treat as stopped
STOP_HOLD_S = 0.5        # stop prediction must hold at least this long before it counts
RELEASE_FRAMES = 2       # frames without the stop prediction before calling it released
LEAD_STOPPED_V = 0.3     # m/s
LEAD_MOVING_V = 1.0      # m/s
MIN_LEAD_PROB = 0.5
COOLDOWN_S = 4.0         # shared by both chimes: one event, one sound


class StandstillAlerts:
  def __init__(self, clock=time.monotonic):
    self._clock = clock
    self.reset()

  def reset(self):
    self._stop_since = None
    self._released = 0
    self._lead_stopped = False
    self._cooldown_until = 0.0

  def update(self, engaged: bool, v_ego: float, should_stop: bool, lead_prob: float, lead_v: float,
             gas_pressed: bool = False) -> set[str]:
    """Return the chime fired this frame: 'green_light' or 'lead_departing', else empty."""
    now = self._clock()

    if not (engaged and v_ego < STANDSTILL_V):
      self._stop_since = None
      self._released = 0
      self._lead_stopped = False
      return set()

    fired = None

    # green light: the model's stop prediction clears while we are still standing still
    if should_stop:
      if self._stop_since is None:
        self._stop_since = now
      self._released = 0
    elif self._stop_since is not None:
      self._released += 1
      if gas_pressed:
        self._stop_since = None  # driver already reacted, stay quiet
      elif self._released >= RELEASE_FRAMES and now - self._stop_since >= STOP_HOLD_S:
        fired = 'green_light'
        self._stop_since = None
        self._released = 0

    # lead departing: the tracked lead we were stopped behind starts moving.
    # Wins over green_light: when a lead is in front, that is the concrete cue.
    if lead_prob >= MIN_LEAD_PROB:
      if lead_v < LEAD_STOPPED_V:
        self._lead_stopped = True
      elif self._lead_stopped and lead_v > LEAD_MOVING_V:
        self._lead_stopped = False
        fired = 'lead_departing'
    else:
      self._lead_stopped = False

    if fired is None or now < self._cooldown_until:
      return set()
    self._cooldown_until = now + COOLDOWN_S
    return {fired}
