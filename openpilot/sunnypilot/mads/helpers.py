"""
Copyright (c) 2021-, Haibin Wen, sunnypilot, and a number of other contributors.

This file is part of sunnypilot and is licensed under the MIT License.
See the LICENSE.md file in the root directory for more details.
(vendored into the KA2 fork from sunnypilot; keep the license header)
"""


class MadsSteeringModeOnBrake:
  REMAIN_ACTIVE = 0
  PAUSE = 1
  DISENGAGE = 2


def read_steering_mode_param() -> int:
  # KA2: only REMAIN_ACTIVE is supported. PAUSE reintroduces the ACC_BRAKE-blocked-at-standstill
  # PCM fault fixed in 42abac411, and DNGA has no lateral-only engagement button yet.
  return MadsSteeringModeOnBrake.REMAIN_ACTIVE
