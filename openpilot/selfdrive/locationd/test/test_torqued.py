import numpy as np

from opendbc.car.structs import car
from openpilot.common.test import OpenpilotTestCase
from openpilot.selfdrive.locationd.torqued import TorqueEstimator


def _alza(lateral_tuning: str):
  CP = car.CarParams.new_message()
  CP.brand = "dnga"
  CP.carFingerprint = "PERODUA_ALZA"
  CP.lateralTuning.init(lateral_tuning)
  if lateral_tuning == "torque":
    CP.lateralTuning.torque.latAccelFactor = 2.5
    CP.lateralTuning.torque.friction = 0.1
  return CP


class TestTorqued(OpenpilotTestCase):
  def test_sanity_bounds(self):
    # angle PID tuning: nothing applies the estimate, so it is published un-clipped
    est = TorqueEstimator(_alza("pid"))
    assert not est.use_params
    assert est.min_lataccel_factor == 0.0 and np.isinf(est.max_lataccel_factor)
    assert est.min_friction == 0.0 and np.isinf(est.max_friction)

    # torque tuning: the band stays +/- factor_sanity around the offline prior
    est = TorqueEstimator(_alza("torque"))
    assert est.use_params
    assert np.isclose(est.min_lataccel_factor, (1.0 - est.factor_sanity) * 2.5)
    assert np.isclose(est.max_lataccel_factor, (1.0 + est.factor_sanity) * 2.5)
    assert np.isclose(est.min_friction, (1.0 - est.friction_sanity) * 0.1)
    assert np.isclose(est.max_friction, (1.0 + est.friction_sanity) * 0.1)

  def test_cal_percent(self):
    est = TorqueEstimator(car.CarParams())
    msg = est.get_msg()
    assert msg.lateralTorqueParameters.calPerc == 0

    for (low, high), min_pts in zip(est.filtered_points.buckets.keys(),
                                    est.filtered_points.buckets_min_points.values(), strict=True):
      for _ in range(int(min_pts)):
        est.filtered_points.add_point((low + high) / 2.0, 0.0)

    # enough bucket points, but not enough total points
    msg = est.get_msg()
    assert msg.lateralTorqueParameters.calPerc == (len(est.filtered_points) / est.min_points_total * 100 + 100) / 2

    # add enough points to bucket with most capacity
    key = list(est.filtered_points.buckets)[0]
    for _ in range(est.min_points_total - len(est.filtered_points)):
      est.filtered_points.add_point((key[0] + key[1]) / 2.0, 0.0)

    msg = est.get_msg()
    assert msg.lateralTorqueParameters.calPerc == 100
