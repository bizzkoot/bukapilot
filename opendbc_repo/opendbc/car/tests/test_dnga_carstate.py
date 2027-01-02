import unittest

from opendbc.car import Bus, gen_empty_fingerprint, structs
from opendbc.car.dnga.carstate import CarState
from opendbc.car.dnga.interface import CarInterface
from opendbc.car.dnga.values import CAR

GEAR_P, GEAR_D, GEAR_N = 0, 2, 4


class FakeCANParser:
  can_valid = True
  vl_all: dict = {}

  def __init__(self, vl):
    self.vl = vl


def make_parsers(gear, res_plus=0):
  pt = {
    "WHEEL_SPEED": {"WHEELSPEED_F": 0.0},
    "TRANSMISSION": {"GEAR": gear},
    "METER_CLUSTER": {
      "MAIN_DOOR": 0, "LEFT_FRONT_DOOR": 0, "RIGHT_BACK_DOOR": 0, "LEFT_BACK_DOOR": 0,
      "SEAT_BELT_WARNING": 0, "SEAT_BELT_WARNING2": 0, "LEFT_SIGNAL": 0, "RIGHT_SIGNAL": 0,
    },
    "GAS_PEDAL_2": {"GAS_PEDAL_STEP": 1},
    "BRAKE": {"BRAKE_ENGAGED": 0},
    "STEERING_MODULE": {"STEER_ANGLE": 0.0, "MAIN_TORQUE": 0.0},
    "EPS_SHAFT_TORQUE": {"STEERING_TORQUE": 0.0},
    "BUTTONS": {"UI_SPEED": 0.0, "DISTANCE_BTN": 0, "LKC_BTN": 0},
    "PCM_BUTTONS": {"SET_MINUS": 0, "RES_PLUS": res_plus, "CANCEL": 0},
    "RIGHT_STALK": {"GENERIC_TOGGLE": 0},
    "BSM": {"BSM_CHIME": 0},
  }
  cam = {
    "LKAS_HUD": {
      "FRONT_DEPART": 0, "LDA_ALERT": 0, "AEB_BRAKE": 0, "AEB_ALARM": 0,
      "LDA_OFF": 0, "LKAS_SET": 1, "FCW_DISABLE": 0, "HOLD_WARNING": 0,
    },
    "STEERING_LKAS": {"STEER_CMD": 0},
    "ACC_BRAKE": {"AEB_1019": 0, "MAGNITUDE": 0},
    "ACC_CMD_HUD": {"SET_ME_1_2": 1, "FOLLOW_DISTANCE": 2, "ACC_CMD": 0, "SET_SPEED": 0},
  }
  return {Bus.pt: FakeCANParser(pt), Bus.cam: FakeCANParser(cam)}


class TestDngaCarState(unittest.TestCase):
  def setUp(self):
    cp = CarInterface.get_params(CAR.PERODUA_ALZA, gen_empty_fingerprint(), [], False, False, False)
    self.state = CarState(cp)
    self.state._params = None

  def update(self, gear, res_plus=0):
    return self.state.update(make_parsers(gear, res_plus))

  def test_latch_clears_out_of_drive_and_resume_reengages(self):
    # engage while in D: RES+ falling edge sets the latch (previous frame press -> release)
    self.update(GEAR_D, 1)
    enabled = self.update(GEAR_D, 0)
    self.assertTrue(enabled.cruiseState.enabled)

    # shift out of D: camera SET_ME_1_2 stays available, so the latch must clear on gear alone
    self.assertFalse(self.update(GEAR_N, 0).cruiseState.enabled)
    self.assertFalse(self.update(GEAR_P, 0).cruiseState.enabled)

    # back to D, RES+ press/release creates a fresh 0->1 edge for selfdrived's pcmEnable
    self.update(GEAR_D, 1)
    self.assertTrue(self.update(GEAR_D, 0).cruiseState.enabled)


if __name__ == "__main__":
  unittest.main()
