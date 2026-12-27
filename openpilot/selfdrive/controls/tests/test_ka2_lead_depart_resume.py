from openpilot.selfdrive.controls.lib.drive_helpers import ka2_lead_depart_resume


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
