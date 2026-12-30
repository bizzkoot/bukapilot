#!/usr/bin/env python3
import numpy as np

import openpilot.cereal.messaging as messaging
from opendbc.car.interfaces import ACCEL_MIN, ACCEL_MAX
from openpilot.common.constants import CV
from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.modeld.constants import ModelConstants
from openpilot.common.params import Params
from openpilot.selfdrive.controls.lib.accel_boost import AccelBoost
from openpilot.selfdrive.controls.lib.curve_speed import CurveSpeed, CurveSpeedController, LOOKAHEAD_TIME, clamp_max_lat_accel
from openpilot.selfdrive.controls.lib.longcontrol import LongCtrlState
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import LongitudinalMpc, LongitudinalPlanSource
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import T_IDXS as T_IDXS_MPC
from openpilot.selfdrive.controls.lib.drive_helpers import (CONTROL_N, Ka2StandstillGate, get_accel_from_plan,
                                                            should_stop, ka2_allow_cruise_resume)
from openpilot.selfdrive.car.cruise import V_CRUISE_MAX, V_CRUISE_UNSET
from openpilot.selfdrive.nav.nav_longitudinal import (nav_turn_speed_ceiling, nav_speed_limit_ceiling, nav_stop_sign_request,
                                                        publish_speed_limit_cap)
from openpilot.common.swaglog import cloudlog
from openpilot.common.ka2_lat_tune import long_follow_time, long_jerk_scale, read_lat_tune_cached

J_CRUISE_VALS = [1.6, 1.2, 0.8, 0.6]
J_CRUISE_BP = [0., 10.0, 25., 40.]
A_CRUISE_MIN = -0.5
A_FORCE_DECEL_MIN = -1.2  # unresponsive driver, soft disable
CONTROL_N_T_IDX = ModelConstants.T_IDXS[:CONTROL_N]


def get_cruise_accel(v_cruise, v_ego, a_cruise_prev, a_target_prev, dt, a_min=A_CRUISE_MIN):
  target_accel = np.clip(v_cruise - v_ego, a_min, ACCEL_MAX)
  j_cruise = np.interp(v_ego, J_CRUISE_BP, J_CRUISE_VALS)
  target_accel = float(np.clip(target_accel, min(a_cruise_prev, a_target_prev) - j_cruise * dt, a_cruise_prev + j_cruise * dt))

  return target_accel


class LongitudinalPlanner:
  def __init__(self, CP, init_v=0.0, init_a=0.0, dt=DT_MDL):
    self.CP = CP
    self.mpc = LongitudinalMpc(dt=dt)
    self.fcw = False
    self.dt = dt
    self.accel_boost = AccelBoost()
    self.curve_speed = CurveSpeed(dt)
    self.csc = CurveSpeedController(dt)
    self.ka2_standstill_gate = Ka2StandstillGate(dt=dt)
    self.params = Params()

    self.v_desired_filter = FirstOrderFilter(init_v, 2.0, self.dt)
    self.a_cruise = init_a
    self.output_a_target = init_a
    self.output_should_stop = False

    self.v_desired_trajectory = np.zeros(CONTROL_N)
    self.a_desired_trajectory = np.zeros(CONTROL_N)
    self.j_desired_trajectory = np.zeros(CONTROL_N)

  def update(self, sm):
    v_ego = sm['carState'].vEgo
    personality = sm['selfdriveState'].personality
    v_cruise_kph = min(sm['carState'].vCruise, V_CRUISE_MAX)
    v_cruise = v_cruise_kph * CV.KPH_TO_MS
    if self.CP.openpilotLongitudinalControl:
      v_cruise = nav_turn_speed_ceiling(v_cruise, float(getattr(self.CP, "minSteerSpeed", 0.0) or 0.0))
      v_cruise = nav_speed_limit_ceiling(v_cruise)
      publish_speed_limit_cap(v_cruise_kph)
    csc_enabled = self.params.get_bool('CurveSpeedControllerEnabled')
    if csc_enabled and self.CP.openpilotLongitudinalControl:
      model = sm['modelV2']
      peak_curv = 0.0
      for t, v, yaw_rate in zip(model.position.t, model.velocity.x, model.orientationRate.z, strict=False):
        if t < LOOKAHEAD_TIME and v > 1.0:
          peak_curv = max(peak_curv, abs(yaw_rate / v))
      meta = getattr(model, 'meta', None)
      desire = getattr(meta, 'desire', None)
      desire_active = desire is not None and str(desire) != 'none'
      cs = sm['carState']
      blinker_active = bool(cs.leftBlinker or cs.rightBlinker)
      v_cruise = self.csc.update(
        peak_curv,
        v_ego,
        v_cruise,
        desire_active=desire_active,
        blinker_active=blinker_active,
        enabled=True,
        max_lat_accel=clamp_max_lat_accel(self.params.get('CurveSpeedMaxLatAccel')),
      )
    else:
      self.csc.reset()

    a_cruise_min = A_CRUISE_MIN
    if sm['controlsState'].forceDecel:
      v_cruise = 0.0
      a_cruise_min = A_FORCE_DECEL_MIN

    long_control_off = sm['controlsState'].longControlState == LongCtrlState.off

    # Reset current state when not engaged, or user is controlling the speed
    reset_state = long_control_off if self.CP.openpilotLongitudinalControl else not sm['selfdriveState'].enabled
    # PCM cruise speed may be updated a few cycles later, check if initialized
    v_cruise_initialized = sm['carState'].vCruise != V_CRUISE_UNSET
    reset_state = reset_state or not v_cruise_initialized

    if reset_state:
      self.v_desired_filter.x = v_ego
      self.output_a_target = np.clip(sm['carState'].aEgo, ACCEL_MIN, ACCEL_MAX)
      self.a_cruise = self.output_a_target
      self.accel_boost.reset()
      self.curve_speed.reset()
      self.csc.reset()
      self.ka2_standstill_gate.reset()

    # Prevent divergence, smooth in current v_ego
    self.v_desired_filter.x = max(0.0, self.v_desired_filter.update(v_ego))

    # No change cost when user is controlling the speed, or when standstill
    prev_accel_constraint = not (reset_state or sm['carState'].standstill)

    tune = read_lat_tune_cached()   # 1 s TTL: this runs at 20 Hz
    self.mpc.set_weights(prev_accel_constraint, personality=personality, jerk_scale=long_jerk_scale(tune))
    if self.CP.openpilotLongitudinalControl:
      self.mpc.set_cur_state(self.v_desired_filter.x, self.output_a_target)
      self.mpc.update(sm['modelV2'], sm['radarState'], personality=personality, t_follow=long_follow_time(tune))
    else:
      self.mpc.set_cur_state(v_ego, sm['carState'].aEgo)
      self.mpc.update(None, sm['radarState'], personality=personality, t_follow=long_follow_time(tune))

    self.v_desired_trajectory = np.interp(CONTROL_N_T_IDX, T_IDXS_MPC, self.mpc.v_solution)
    self.a_desired_trajectory = np.interp(CONTROL_N_T_IDX, T_IDXS_MPC, self.mpc.a_solution)
    self.j_desired_trajectory = np.interp(CONTROL_N_T_IDX, T_IDXS_MPC[:-1], self.mpc.j_solution)

    # TODO counter is only needed because radar is glitchy, remove once radar is gone
    self.fcw = self.mpc.crash_cnt > 2 and not sm['carState'].standstill
    if self.fcw:
      cloudlog.info("FCW triggered")

    # Save starting point for next iteration
    a_prev = self.output_a_target

    action_t =  self.CP.longitudinalActuatorDelay + DT_MDL
    output_a_target_mpc = get_accel_from_plan(self.v_desired_trajectory, self.a_desired_trajectory, CONTROL_N_T_IDX,
                                              action_t=action_t)
    output_should_stop_mpc = should_stop(v_ego, output_a_target_mpc)
    curve_offset = self.curve_speed.update(sm['modelV2'], sm['vehicleParameters'].roll)
    output_a_target_e2e = sm['modelV2'].action.desiredAcceleration + curve_offset
    output_should_stop_e2e = sm['modelV2'].action.shouldStop

    self.a_cruise = get_cruise_accel(v_cruise, self.v_desired_filter.x, self.a_cruise, self.output_a_target, self.dt, a_cruise_min)
    cruise_should_stop = should_stop(v_ego, self.a_cruise)

    output_a_target_e2e = self.accel_boost.update(sm, output_a_target_e2e, curve_offset)

    candidates = [(output_a_target_mpc, self.mpc.source, output_should_stop_mpc),
                  (self.a_cruise, LongitudinalPlanSource.cruise, cruise_should_stop),
                  (output_a_target_e2e, LongitudinalPlanSource.e2e, output_should_stop_e2e)]
    stop_sign_request = nav_stop_sign_request(float(v_ego), bool(sm['carState'].gasPressed),
                                              bool(self.CP.openpilotLongitudinalControl))
    if stop_sign_request is not None:
      candidates.append((stop_sign_request[0], LongitudinalPlanSource.stopSign, stop_sign_request[1]))

    # KA2: hold at standstill unless driver presses gas or a lead departure is confirmed.
    # With no lead present (e.g. red light), require driver gas instead of trusting e2e alone.
    lead = sm['radarState'].leadOne
    cs = sm['carState']
    hold_standstill, lead_departing = self.ka2_standstill_gate.update(
      float(v_ego),
      bool(cs.brakePressed),
      bool(cs.gasPressed),
      bool(lead.present),
      float(lead.vLeadK),
      float(lead.dRel),
    )
    if lead_departing:
      candidates = [c for c in candidates if c[1] != LongitudinalPlanSource.e2e]
    elif ka2_allow_cruise_resume(self.a_cruise, output_a_target_e2e, self.params.get_bool('ExperimentalMode'),
                                 bool(output_should_stop_e2e), float(v_ego)):
      candidates = [c for c in candidates if c[1] != LongitudinalPlanSource.e2e]

    output_a_target, self.mpc.source, _ = min(candidates, key=lambda c: c[0])
    self.output_should_stop = any(should_stop for _, _, should_stop in candidates)
    if hold_standstill:
      self.output_should_stop = True
      output_a_target = min(output_a_target, 0.0)
    self.output_a_target = np.clip(output_a_target, ACCEL_MIN, ACCEL_MAX)

    self.v_desired_filter.x = self.v_desired_filter.x + self.dt * (self.output_a_target + a_prev) / 2.0

  def publish(self, sm, pm):
    plan_send = messaging.new_message('longitudinalPlan')

    plan_send.valid = sm.all_checks()

    longitudinalPlan = plan_send.longitudinalPlan
    longitudinalPlan.modelMonoTime = sm.logMonoTime['modelV2']
    longitudinalPlan.processingDelay = (plan_send.logMonoTime - sm.logMonoTime['modelV2']) / 1e9
    longitudinalPlan.solverExecutionTime = self.mpc.solve_time

    longitudinalPlan.speeds = self.v_desired_trajectory.tolist()
    longitudinalPlan.accels = self.a_desired_trajectory.tolist()
    longitudinalPlan.jerks = self.j_desired_trajectory.tolist()

    longitudinalPlan.hasLead = sm['radarState'].leadOne.present or sm['radarState'].leadTwo.present
    longitudinalPlan.longitudinalPlanSource = self.mpc.source
    longitudinalPlan.fcw = self.fcw

    longitudinalPlan.aTarget = float(self.output_a_target)
    longitudinalPlan.shouldStop = bool(self.output_should_stop)
    longitudinalPlan.allowBrake = True

    pm.send('longitudinalPlan', plan_send)
