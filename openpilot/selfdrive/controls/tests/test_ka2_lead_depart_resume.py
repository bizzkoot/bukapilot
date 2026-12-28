from openpilot.selfdrive.controls.lib.drive_helpers import (
  KA2_LEAD_CRAWL_DREL_GROWTH_M,
  KA2_LEAD_DEPART_DREL_GROWTH_M,
  KA2_LEAD_DEPART_HOLD_S,
  Ka2StandstillGate,
  ka2_lead_depart_resume,
)


class TestKa2LeadDepartResume:
  def test_resumes_only_when_stopped_lead_departing_brake_released(self):
    # standstill, no brake, lead moving away
    assert ka2_lead_depart_resume(0.0, False, True, 2.0)
    # brake still held -> keep the hold
    assert not ka2_lead_depart_resume(0.0, True, True, 2.0)
    # lead still stopped -> keep the hold
    assert not ka2_lead_depart_resume(0.0, False, True, 0.0)
    # no lead -> keep the hold (model decides)
    assert not ka2_lead_depart_resume(0.0, False, False, 5.0)
    # not at standstill -> not our gate
    assert not ka2_lead_depart_resume(3.0, False, True, 5.0)


class TestKa2StandstillGate:
  def test_seg11_scenario_stays_held_until_gas_or_confirmed_depart(self):
    gate = Ka2StandstillGate(dt=0.05)

    # Stopped behind lead with foot on brake
    assert gate.update(0.0, True, False, True, 0.1, 3.04) == (True, False)
    assert gate.update(0.0, True, False, True, 0.26, 3.10) == (True, False)

    # Brake released; lead creeping slowly (0.46 -> 0.85) with flat dRel -> must hold
    for v_lead, d_rel in [(0.42, 3.10), (0.46, 2.96), (0.53, 2.96), (0.60, 3.19), (0.85, 3.11)]:
      assert gate.update(0.0, False, False, True, v_lead, d_rel) == (True, False)

    # Driver taps gas -> releases immediately (not marked as lead departure)
    assert gate.update(0.0, False, True, True, 0.85, 3.11) == (False, False)
    # Remains released while launching past 0.3 m/s
    assert gate.update(0.15, False, False, True, 1.33, 3.42) == (False, False)

  def test_no_lead_at_standstill_requires_driver_gas(self):
    gate = Ka2StandstillGate(dt=0.05)

    # Red light with no lead, brake released, even for a long time -> stays held
    for _ in range(40):
      assert gate.update(0.0, False, False, False, 0.0, 0.0) == (True, False)

    # Driver presses gas -> releases
    assert gate.update(0.0, False, True, False, 0.0, 0.0) == (False, False)
    assert gate.update(0.1, False, False, False, 0.0, 0.0) == (False, False)

  def test_confirmed_lead_departure_requires_sustained_speed_and_gap_growth(self):
    gate = Ka2StandstillGate(dt=0.05)

    # Establish stopped lead baseline at 3.0 m
    assert gate.update(0.0, False, False, True, 0.1, 3.0) == (True, False)

    # Fast vLeadK but gap has NOT opened -> stays held
    for _ in range(10):
      assert gate.update(0.0, False, False, True, 1.5, 3.0 + KA2_LEAD_DEPART_DREL_GROWTH_M - 0.1) == (True, False)

    # Gap opens, but speed timer resets whenever vLeadK dips below 1.0
    assert gate.update(0.0, False, False, True, 0.9, 3.6) == (True, False)

    # Sustained vLeadK > 1.0 with grown gap -> releases exactly at KA2_LEAD_DEPART_HOLD_S
    steps = int(round(KA2_LEAD_DEPART_HOLD_S / 0.05))
    for i in range(steps - 1):
      assert gate.update(0.0, False, False, True, 1.4, 3.6) == (True, False), f"released early at step {i}"
    assert gate.update(0.0, False, False, True, 1.4, 3.6) == (False, True)

    # Stays released (with lead_departing=True) while accelerating out of standstill
    assert gate.update(0.2, False, False, True, 1.8, 4.0) == (False, True)

    # Moving >= 0.3 m/s resets gate
    assert gate.update(0.5, False, False, True, 2.0, 4.5) == (False, False)
    # Coming to a stop again re-arms the hold
    assert gate.update(0.0, False, False, True, 0.1, 3.0) == (True, False)

  def test_brake_press_rearms_hold_after_release(self):
    gate = Ka2StandstillGate(dt=0.05)
    assert gate.update(0.0, False, True, False, 0.0, 0.0) == (False, False)
    # Brake pressed again -> re-arms hold
    assert gate.update(0.0, True, False, False, 0.0, 0.0) == (True, False)
    assert gate.update(0.0, False, False, False, 0.0, 0.0) == (True, False)

  def test_slow_crawl_releases_after_large_gap_growth(self):
    gate = Ka2StandstillGate(dt=0.05)

    # Establish stopped lead baseline at 3.0 m
    assert gate.update(0.0, False, False, True, 0.1, 3.0) == (True, False)

    # Slow queue (0.6 m/s) with gap < 2.0 m growth -> stays held
    for _ in range(10):
      assert gate.update(0.0, False, False, True, 0.6, 3.0 + KA2_LEAD_CRAWL_DREL_GROWTH_M - 0.5) == (True, False)

    # Lead speed too low (<= 0.3 m/s) even if gap jumps -> baseline updates, stays held
    assert gate.update(0.0, False, False, True, 0.1, 3.0) == (True, False)
    assert gate.update(0.0, False, False, True, 0.2, 5.5) == (True, False)

    # Reset baseline at 3.0 m, then slow crawl opens gap >= 2.0 m for KA2_LEAD_DEPART_HOLD_S
    assert gate.update(0.0, False, False, True, 0.1, 3.0) == (True, False)
    steps = int(round(KA2_LEAD_DEPART_HOLD_S / 0.05))
    for i in range(steps - 1):
      assert gate.update(0.0, False, False, True, 0.6, 3.0 + KA2_LEAD_CRAWL_DREL_GROWTH_M + 0.1) == (True, False), (
        f"released early at step {i}"
      )
    assert gate.update(0.0, False, False, True, 0.6, 3.0 + KA2_LEAD_CRAWL_DREL_GROWTH_M + 0.1) == (False, True)
    # Stays released while creeping out at 0.6 m/s lead speed
    assert gate.update(0.15, False, False, True, 0.6, 5.2) == (False, True)
