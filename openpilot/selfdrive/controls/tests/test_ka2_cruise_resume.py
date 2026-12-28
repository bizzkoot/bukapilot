from openpilot.cereal import log
from openpilot.selfdrive.controls.lib.drive_helpers import ka2_allow_cruise_resume

LongitudinalPlanSource = log.LongitudinalPlan.LongitudinalPlanSource


def _select_plan(candidates, a_cruise, a_e2e, experimental_mode, should_stop_e2e=False):
  if ka2_allow_cruise_resume(a_cruise, a_e2e, experimental_mode, should_stop_e2e):
    candidates = [c for c in candidates if c[1] != LongitudinalPlanSource.e2e]
  return min(candidates, key=lambda c: c[0]), any(stop for _, _, stop in candidates)


class TestKa2CruiseResume:
  def test_allows_cruise_resume_when_e2e_non_negative_and_exp_off(self):
    assert ka2_allow_cruise_resume(0.8, 0.2, False)
    assert ka2_allow_cruise_resume(0.8, 0.0, False)
    # e2e already >= cruise -> no need to drop
    assert not ka2_allow_cruise_resume(0.4, 0.6, False)
    # negative e2e -> model braking preserved
    assert not ka2_allow_cruise_resume(0.8, -0.1, False)
    # ExperimentalMode ON -> upstream op10 behavior
    assert not ka2_allow_cruise_resume(0.8, 0.2, True)
    # e2e requests stop (e.g. red light with no lead) -> keep hold
    assert not ka2_allow_cruise_resume(0.8, 0.0, False, True)
    # At standstill (v_ego < 0.3) -> disabled so tiny e2e release cannot jump to MPC
    assert not ka2_allow_cruise_resume(0.8, 0.03, False, False, 0.0)
    assert not ka2_allow_cruise_resume(0.8, 0.03, False, False, 0.29)
    # Moving (v_ego >= 0.3) -> enabled
    assert ka2_allow_cruise_resume(0.8, 0.03, False, False, 0.3)

  def test_candidate_selection_preserves_mpc_braking_and_stop_sign(self):
    # Clear road, timid e2e (0.15) vs cruise (0.8) with ExperimentalMode OFF -> cruise wins
    candidates = [
      (2.0, LongitudinalPlanSource.lead0, False),
      (0.8, LongitudinalPlanSource.cruise, False),
      (0.15, LongitudinalPlanSource.e2e, False),
    ]
    (a, src, _), should_stop = _select_plan(candidates, 0.8, 0.15, False)
    assert src == LongitudinalPlanSource.cruise
    assert a == 0.8
    assert not should_stop

    # ExperimentalMode ON -> e2e still caps cruise
    (a, src, _), _ = _select_plan(candidates, 0.8, 0.15, True)
    assert src == LongitudinalPlanSource.e2e
    assert a == 0.15

    # e2e requests shouldStop=True with non-negative accel (e.g. stopped at red light, no lead) -> keep e2e & hold
    hold_candidates = [
      (2.0, LongitudinalPlanSource.lead0, False),
      (0.8, LongitudinalPlanSource.cruise, False),
      (0.0, LongitudinalPlanSource.e2e, True),
    ]
    (a, src, _), should_stop = _select_plan(hold_candidates, 0.8, 0.0, False, True)
    assert src == LongitudinalPlanSource.e2e
    assert a == 0.0
    assert should_stop

    # Closer/slower lead -> MPC still wins
    lead_candidates = [
      (-0.4, LongitudinalPlanSource.lead0, False),
      (0.8, LongitudinalPlanSource.cruise, False),
      (0.2, LongitudinalPlanSource.e2e, False),
    ]
    (a, src, _), _ = _select_plan(lead_candidates, 0.8, 0.2, False)
    assert src == LongitudinalPlanSource.lead0
    assert a == -0.4

    # Negative e2e (e.g. curve_offset or obstacle braking) -> e2e wins
    brake_candidates = [
      (2.0, LongitudinalPlanSource.lead0, False),
      (0.8, LongitudinalPlanSource.cruise, False),
      (-0.3, LongitudinalPlanSource.e2e, False),
    ]
    (a, src, _), _ = _select_plan(brake_candidates, 0.8, -0.3, False)
    assert src == LongitudinalPlanSource.e2e
    assert a == -0.3

    # Stop sign candidate -> stopSign still wins
    stop_candidates = [
      (2.0, LongitudinalPlanSource.lead0, False),
      (0.8, LongitudinalPlanSource.cruise, False),
      (0.1, LongitudinalPlanSource.e2e, False),
      (-1.2, LongitudinalPlanSource.stopSign, False),
    ]
    (a, src, _), _ = _select_plan(stop_candidates, 0.8, 0.1, False)
    assert src == LongitudinalPlanSource.stopSign
    assert a == -1.2
