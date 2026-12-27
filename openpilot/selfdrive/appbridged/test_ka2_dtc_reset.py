import os
import time

from openpilot.common import ka2_dtc_reset as dtc
from openpilot.selfdrive.appbridged.appbridged import extract_lead


def test_extract_lead_supports_present_field():
  assert extract_lead({}, 'leadOne') == {}
  assert extract_lead({'leadOne': {'present': True, 'dRel': 12.5, 'yRel': 0.2}}, 'leadOne') == {'s': True, 'd': 12.5, 'y': 0.2}
  assert extract_lead({'leadOne': {'present': False, 'dRel': 0.0, 'yRel': 0.0}}, 'leadOne') == {'s': False, 'd': 0.0, 'y': 0.0}


def test_request_dtc_clear_guards(tmp_path, monkeypatch):
  monkeypatch.setattr(dtc, 'REQUEST_PATH', str(tmp_path / 'request'))

  assert dtc.request_dtc_clear(True, True, True, True, 0.0)  # offroad
  assert dtc.request_dtc_clear(False, False, True, True, 0.0)  # engaged
  assert dtc.request_dtc_clear(False, True, False, True, 0.0)  # no carState
  assert dtc.request_dtc_clear(False, True, True, False, 0.0)  # not standstill
  assert dtc.request_dtc_clear(False, True, True, True, 1.0)  # moving
  assert not dtc.dtc_clear_active()

  assert dtc.request_dtc_clear(False, True, True, True, 0.0) == ''
  assert dtc.dtc_clear_active()
  os.utime(dtc.REQUEST_PATH, (time.time() - 10, time.time() - 10))
  assert not dtc.dtc_clear_active()
  assert not os.path.exists(dtc.REQUEST_PATH)
