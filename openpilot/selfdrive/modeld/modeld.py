#!/usr/bin/env python3
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, cast
import atexit
import base64
import ctypes
import gc
import hashlib
import json
from functools import cached_property
import os
os.environ['GMMU'] = '0' # for chestnut fast loading, noop for qcom
os.environ.setdefault('AM_POWER_LIMIT', '100')
from tinygrad.device import Buffer, Device
from tinygrad.dtype import DType, dtypes
from tinygrad.engine.jit import CapturedJit
from tinygrad.codegen.compile import lower_and_compile
from tinygrad.tensor import Tensor
from tinygrad.helpers import round_up
from tinygrad.uop.ops import UOp
if TYPE_CHECKING:
  from tinygrad.runtime.ops_amd import AMDDevice
import math
import pickle
import threading
import time
import numpy as np
import openpilot.cereal.messaging as messaging
from openpilot.cereal import log
from opendbc.car.structs import car
from openpilot.cereal.messaging import PubMaster, SubMaster
from openpilot.cereal.services import SERVICE_LIST
from openpilot.cereal.visionipc import VisionStreamType
from msgq.visionipc import VisionIpcClient, VisionBuf
from opendbc.car.car_helpers import get_demo_car_params
from openpilot.common.swaglog import cloudlog
from openpilot.common.params import Params
from openpilot.common.hardware import KA2
from openpilot.common.hardware.usb import cable_connected, usb_host_connected
from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.common.realtime import config_realtime_process, DT_MDL
from openpilot.common import ka2_lane_assist
from openpilot.common.transformations.camera import DEVICE_CAMERAS
from openpilot.system.camerad.cameras.nv12_info import get_nv12_info
from openpilot.common.transformations.model import get_warp_matrix, medmodel_fl, sbigmodel_fl
from openpilot.selfdrive.controls.lib.desire_helper import DesireHelper
from openpilot.selfdrive.controls.lib.drive_helpers import get_accel_from_plan, should_stop, smooth_value, get_curvature_from_plan
from openpilot.selfdrive.modeld.parse_model_outputs import Parser
from openpilot.selfdrive.modeld.fill_model_msg import fill_model_msg, fill_driving_model_data, fill_pose_msg, PublishState
from openpilot.selfdrive.modeld.constants import ModelConstants, Plan
from openpilot.selfdrive.modeld.helpers import MODELS_DIR, chestnut_present, chestnut_compiled, model_device, modeld_pkl_path, load_oob, wait_for_chestnut

SEND_RAW_PRED = os.getenv('SEND_RAW_PRED')

LAT_SMOOTH_SECONDS = 0.0
LONG_SMOOTH_SECONDS = 0.3
MIN_LAT_CONTROL_SPEED = 0.3
BIG_MODEL_TIMEOUT = 60


class RoadCameraPairer:
  """Pair free-running 20 Hz road cameras using a fixed offset per acquisition."""

  ACQUIRE_NS = 25_000_000
  PAIR_TOLERANCE_NS = 8_000_000
  MAX_MISSES = 3

  def __init__(self):
    self.reset()

  def reset(self):
    self.offset_ns = None
    self.misses = 0

  def compare(self, main_sof: int, extra_sof: int) -> int:
    """Return -1 to advance main, +1 to advance extra, or 0 for a pair."""
    offset = main_sof - extra_sof
    locked = self.offset_ns is not None
    residual = offset - self.offset_ns if locked else offset
    tolerance = self.PAIR_TOLERANCE_NS if locked else self.ACQUIRE_NS
    if abs(residual) <= tolerance:
      if not locked:
        self.offset_ns = offset
      self.misses = 0
      return 0

    if locked:
      self.misses += 1
      if self.misses >= self.MAX_MISSES:
        self.reset()
    return -1 if residual < 0 else 1

# Pre-1.0 KA2 camera crop-offset hack is disabled by default: it risks biasing
# calibrationd yaw. Keep the constant + warp plumbing so it can be A/B tested.
KA2_MODEL_X_OFFSET_PIX = 0.0
DRIVE_PATH_OFFSET_LIMIT_M = 0.25
DRIVE_PATH_OFFSET_STEP = 0.05
DRIVE_PATH_OFFSET_REF_X_M = 20.0


def drive_path_offset_pix(offset_m: float, model_fl: float) -> float:
  return 0.0 if not offset_m else model_fl * offset_m / DRIVE_PATH_OFFSET_REF_X_M


def build_model_transforms(device_from_calib_euler, main_intrinsics, extra_intrinsics, offset_m: float):
  # Positive DrivePathOffset (right hug) shifts the model warp so the lane target moves right.
  base_x_offset = KA2_MODEL_X_OFFSET_PIX if KA2 else 0.0
  main_pix = base_x_offset - drive_path_offset_pix(offset_m, medmodel_fl)
  extra_pix = base_x_offset - drive_path_offset_pix(offset_m, sbigmodel_fl)
  main_transform = get_warp_matrix(device_from_calib_euler, main_intrinsics, False, x_offset_pix=main_pix).astype(np.float32)
  extra_transform = get_warp_matrix(device_from_calib_euler, extra_intrinsics, True, x_offset_pix=extra_pix).astype(np.float32)
  return main_transform, extra_transform


def apply_parallel_output_shift(model_output: dict[str, np.ndarray], offset_m: float) -> None:
  if not offset_m or 'plan' not in model_output:
    return
  plan = model_output['plan'][0]
  yc = Plan.POSITION.start + 1
  if delta := offset_m - plan[0, yc]:
    plan[:, yc] += delta
    if 'lane_lines' in model_output:
      ll = model_output['lane_lines'][0]
      # lane_lines[..., 0] is lateral y (fill_model_msg); [..., 1] is height z.
      ll[1, :, 0] += delta
      ll[2, :, 0] += delta


def read_drive_path_offset(params: Params) -> float:
  raw = params.get("DrivePathOffset")
  if isinstance(raw, bytes):
    raw = raw.decode("utf-8", errors="replace")
  raw = str(raw or "").strip()
  try:
    val = float(raw or "0.0")
    if not -DRIVE_PATH_OFFSET_LIMIT_M <= val <= DRIVE_PATH_OFFSET_LIMIT_M:
      raise ValueError
    steps = int(round(2 * DRIVE_PATH_OFFSET_LIMIT_M / DRIVE_PATH_OFFSET_STEP))
    if not 0 <= (idx := int(round((val + DRIVE_PATH_OFFSET_LIMIT_M) / DRIVE_PATH_OFFSET_STEP))) <= steps:
      raise ValueError
    val = round(-DRIVE_PATH_OFFSET_LIMIT_M + idx * DRIVE_PATH_OFFSET_STEP, 2)
  except (TypeError, ValueError):
    if raw:
      cloudlog.warning("DrivePathOffset invalid (%r), resetting to 0.0", raw)
    val = 0.0

  if (stored := "0.0" if val == 0.0 else f"{val:.2f}") != raw:
    params.put("DrivePathOffset", stored, block=False)
  return val


def read_corner_lookahead() -> float:
  try:
    from openpilot.common.ka2_lat_tune import read_lat_tune
    return float(read_lat_tune()["CornerLookahead"])
  except Exception:
    return 0.0


def read_use_action_head() -> bool:
  try:
    from openpilot.common.ka2_lat_tune import read_lat_tune
    return read_lat_tune()["UseActionHeadCurvature"] == "1"
  except Exception:
    return False


def read_lane_assist() -> bool:
  try:
    from openpilot.common.ka2_lat_tune import read_lat_tune
    return read_lat_tune()["LaneCenteringAssist"] == "1"
  except Exception:
    return False


def lane_assist_curvature(model_output: dict[str, np.ndarray], sm, v_ego: float,
                          assist: ka2_lane_assist.LaneAssist, enabled: bool) -> float:
  """Gated plan-vs-lane-center nudge (see openpilot/common/ka2_lane_assist.py)."""
  if not enabled or not sm['carControl'].latActive or not ('lane_lines' in model_output and
                                                          'lane_lines_prob' in model_output and 'plan' in model_output):
    return assist.update(None, v_ego)
  cs = sm['carState']
  probs = model_output['lane_lines_prob'][0, 1::2]
  if cs.leftBlinker or cs.rightBlinker or cs.steeringPressed or len(probs) < 3 \
     or float(probs[1]) < ka2_lane_assist.PROB_MIN or float(probs[2]) < ka2_lane_assist.PROB_MIN:
    return assist.update(None, v_ego)
  lanes = model_output['lane_lines'][0]
  plan = model_output['plan'][0]
  # plan is time-indexed, so its own x must be the plan_x axis; lane lines are distance-indexed
  offset = ka2_lane_assist.offset_at(plan[:, Plan.POSITION.start], plan[:, Plan.POSITION.start + 1],
                                     ModelConstants.X_IDXS, lanes[1][:, 0], lanes[2][:, 0])
  return assist.update(offset, v_ego)


def get_action_from_model(model_output: dict[str, np.ndarray], prev_action: log.ModelDataV2.Action,
                          lat_action_t: float, long_action_t: float, v_ego: float,
                          use_action_head: bool = False, assist_curvature: float = 0.0) -> log.ModelDataV2.Action:
  if 'action' not in model_output:
    plan = model_output['plan'][0]
    desired_accel = get_accel_from_plan(plan[:,Plan.VELOCITY][:,0],
                                        plan[:,Plan.ACCELERATION][:,0],
                                        ModelConstants.T_IDXS,
                                        action_t=long_action_t)
    desired_curvature = get_curvature_from_plan(plan[:,Plan.T_FROM_CURRENT_EULER][:,2],
                                                plan[:,Plan.ORIENTATION_RATE][:,2],
                                                ModelConstants.T_IDXS,
                                                v_ego,
                                                lat_action_t)
  else:
    desired_accel = model_output['action'][0,1]
    if use_action_head or 'plan' not in model_output:
      desired_curvature = model_output['action'][0,0] / (max(2.5, v_ego))**2
    else:
      # KA2: keep pre_release_2 lateral semantics - derive curvature from the plan at lat_action_t
      plan = model_output['plan'][0]
      desired_curvature = get_curvature_from_plan(plan[:,Plan.T_FROM_CURRENT_EULER][:,2],
                                                  plan[:,Plan.ORIENTATION_RATE][:,2],
                                                  ModelConstants.T_IDXS,
                                                  v_ego,
                                                  lat_action_t)
  stop = should_stop(v_ego, desired_accel)
  desired_accel = smooth_value(desired_accel, prev_action.desiredAcceleration, LONG_SMOOTH_SECONDS)
  desired_curvature += assist_curvature
  if v_ego > MIN_LAT_CONTROL_SPEED:
    desired_curvature = smooth_value(desired_curvature, prev_action.desiredCurvature, LAT_SMOOTH_SECONDS)
  else:
    desired_curvature = prev_action.desiredCurvature

  return log.ModelDataV2.Action(desiredCurvature=float(desired_curvature),
                                desiredAcceleration=float(desired_accel),
                                shouldStop=bool(stop))


class ChestnutGpuState:
  # GPU metrics require modeld's GPU context
  def __init__(self, pm: PubMaster, big: bool):
    self.pm = pm
    self.big = big
    self.valid = True
    self.sends = 0
    self.metrics = {}

  @cached_property
  def power_limit(self) -> int:
    smu = cast("AMDDevice", Device["AMD"]).iface.dev_impl.smu
    return smu._send_msg(smu.smu_mod.PPSMC_MSG_GetPptLimit, 0, read_back_arg=True, timeout=100)

  def send(self) -> None:
    msg = messaging.new_message('chestnutGpuState')
    state = msg.chestnutGpuState
    self.sends += 1
    if self.big and "AMD" in Device._opened_devices and self.sends % 100 == 1:
      try:
        smu = cast("AMDDevice", Device["AMD"]).iface.dev_impl.smu
        metrics_t = smu.smu_mod.SmuMetricsExternal_t
        smu._send_msg(smu.smu_mod.PPSMC_MSG_TransferTableSmu2Dram, smu.smu_mod.TABLE_SMU_METRICS, timeout=100)
        metrics_buf = bytearray(smu.adev.vram.view(smu.driver_table_paddr, ctypes.sizeof(metrics_t))[:])
        metrics = metrics_t.from_buffer(metrics_buf).SmuMetrics
        self.metrics = {'tempC': metrics.AvgTemperature[smu.smu_mod.TEMP_HOTSPOT],
                        'memoryTempC': metrics.AvgTemperature[smu.smu_mod.TEMP_MEM],
                        'powerDrawW': metrics.AverageSocketPower,
                        'powerLimitW': self.power_limit,
                        'gpuUsagePercent': metrics.AverageGfxActivity,
                        'gpuClockMhz': metrics.AverageGfxclkFrequencyPostDs,
                        'fanSpeedRpm': metrics.AvgFanRpm}
        self.valid = True
      except Exception:
        if self.valid:
          cloudlog.exception("chestnut state read failed")
        self.valid = False
        self.metrics.clear()
    if self.big:
      for k, v in self.metrics.items():
        setattr(state, k, v)

    msg.valid = not self.big or (self.valid and bool(self.metrics))
    self.pm.send('chestnutGpuState', msg)


class FrameMeta:
  frame_id: int = 0
  timestamp_sof: int = 0
  timestamp_eof: int = 0

  def __init__(self, vipc=None):
    if vipc is not None:
      self.frame_id, self.timestamp_sof, self.timestamp_eof = vipc.frame_id, vipc.timestamp_sof, vipc.timestamp_eof


def input_view(buffer: Buffer, shape: tuple[int, ...], dtype: DType, offset: int) -> Tensor:
  view = buffer.view(math.prod(shape) * dtype.itemsize, offset).ensure_allocated()
  return Tensor(UOp.from_buffer(view, dtype)).reshape(shape)


def compile_copy(tensor: Tensor) -> Callable[[], Tensor]:
  fn, externs = Tensor.export(tensor)
  jit = CapturedJit(tensor, Tensor.compile(fn), externs, [], [], {})
  return lambda: jit([], {})


def ka2_image_cache():
  # Tinygrad resolves generated kernel calls in DLL insertion order. Override only
  # clCreateImage, before linking the JIT. The native cache is scoped to run_model.
  from types import SimpleNamespace
  from tinygrad.runtime.support.c import DLL
  cache = ctypes.CDLL(str(MODELS_DIR.parent / 'libka2_cl.so'))
  cache.ka2_cache_enable.argtypes = [ctypes.c_int]
  cache.ka2_cache_enable.restype = None
  cache.ka2_cache_clear.restype = None
  if 'ka2_views' not in DLL._loaded_:
    DLL._loaded_ = {'ka2_views': SimpleNamespace(clCreateImage=cache.ka2_create_image), **DLL._loaded_}
    atexit.register(cache.ka2_cache_clear)
  return cache


class ModelState:
  prev_desire: np.ndarray  # for tracking the rising edge of the pulse

  def __init__(self, cam_w: int, cam_h: int, chestnut: bool):
    self.image_cache = ka2_image_cache() if KA2 and not chestnut else None
    jits = load_oob(modeld_pkl_path(chestnut), chestnut)
    self.model_device = jits['input_specs']['new_img'][2]
    self.input_shapes = {name: (shape, np.dtype(dtype)) for name, (shape, dtype, _) in jits['input_specs'].items()}
    self.state_pairs = {name: f'next_{name}' for name in self.input_shapes if f'next_{name}' in jits['metadata']['output_shapes']}
    self.vision_input_names = ('img', 'big_img')
    self.output_slices = pickle.loads(base64.b64decode(jits['metadata']['metadata']['output_slices']))

    self.prev_desire = np.zeros(ModelConstants.DESIRE_LEN, dtype=np.float32)
    self.chestnut = chestnut

    stride, y_height, uv_height, _ = get_nv12_info(cam_w, cam_h)
    self.frame_copy_size = stride * (y_height + uv_height)
    self.pack_inputs()
    with open(MODELS_DIR / f'{"big_" if chestnut else ""}driving_warp_{cam_w}x{cam_h}_tinygrad.pkl', 'rb') as f:
      self.run_warp = pickle.load(f)['run']
    self.run_warp.captured._linear = lower_and_compile(self.run_warp.captured._linear)
    self.run_model = jits['run']
    self.run_model.captured._linear = lower_and_compile(self.run_model.captured._linear)
    self.outputs = {name: Tensor(np.zeros(shape, dtype=dtype), device=device).realize() for name, (shape, dtype, device) in jits['output_specs'].items()}
    self.copy_outputs = compile_copy(self.outputs['outputs'].to('CPU'))
    self.parser = Parser()

  def pack_inputs(self) -> None:
    # Pack host inputs into one upload to reduce USB transfer overhead for the eGPU.
    self.input_queues = {name: Tensor(np.zeros(shape, dtype=dtype), device=self.model_device).realize()
                         for name, (shape, dtype) in self.input_shapes.items() if name in self.state_pairs}
    shapes = {'tfm': (2, 3, 3)} | {name: shape for name, (shape, _) in self.input_shapes.items()
                                   if name not in self.state_pairs and name != 'new_img'}
    npy_size = sum(round_up(math.prod(shape) * 4, 128) for shape in shapes.values())
    self.packed_input = np.zeros(npy_size + 2 * self.frame_copy_size, dtype=np.uint8)
    self.input_host = Tensor(self.packed_input, device='NPY')
    self.input_device = self.input_host.to(self.model_device)
    self.copy_inputs = compile_copy(self.input_device)
    self.copy_inputs()
    self.npy = {}
    offset = 0
    for name, shape in shapes.items():
      self.npy[name] = np.ndarray(shape, dtype=np.float32, buffer=self.packed_input, offset=offset)
      self.input_queues[name] = input_view(self.input_device._buffer(), shape, dtypes.float32, offset)
      offset += round_up(self.npy[name].nbytes, 128)
    self.frames = self.packed_input[npy_size:].reshape(2, self.frame_copy_size)
    self.header = memoryview(self.packed_input[:npy_size])
    self.warp_inputs = {'input_frame': input_view(self.input_device._buffer(), self.frames.shape, dtypes.uint8, npy_size),
                        'M_inv': self.input_queues.pop('tfm')}

  def slice_outputs(self, model_outputs: np.ndarray, output_slices: dict[str, slice]) -> dict[str, np.ndarray]:
    return {k: model_outputs[np.newaxis, v] for k,v in output_slices.items()}

  def upload_frames(self, bufs: Mapping[str, VisionBuf | np.ndarray]) -> None:
    if self.model_device == 'CL' and KA2:
      from tinygrad.runtime.ops_cl import enqueue_write_buffer
      device = Device[self.model_device]
      dst = self.input_device._buffer()
      # Header, both NV12 frames and the warp use one in-order CL queue.
      enqueue_write_buffer(device, dst, 0, self.header)
      for i, key in enumerate(self.vision_input_names):
        frame = np.frombuffer(bufs[key].data, dtype=np.uint8, count=self.frame_copy_size)
        if not frame.flags.writeable:
          frame = frame.copy()
        enqueue_write_buffer(device, dst, self.header.nbytes + i * self.frame_copy_size, memoryview(frame))
    else:
      for i, key in enumerate(self.vision_input_names):
        np.copyto(self.frames[i], np.frombuffer(bufs[key].data, dtype=np.uint8, count=self.frame_copy_size))
      self.copy_inputs()

  def run(self, bufs: Mapping[str, VisionBuf | np.ndarray], transforms: dict[str, np.ndarray],
          inputs: dict[str, np.ndarray], after_enqueue: Callable[[], None] | None = None) -> dict[str, np.ndarray]:
    for i, key in enumerate(self.vision_input_names):
      self.npy['tfm'][i] = transforms[key]

    # Model decides when action is completed, so desire input is just a pulse triggered on rising edge
    inputs['desire_pulse'][0] = 0
    self.npy['desire'][:] = np.where(inputs['desire_pulse'] - self.prev_desire > .99, inputs['desire_pulse'], 0)
    self.prev_desire[:] = inputs['desire_pulse']
    self.npy['traffic_convention'][:] = inputs['traffic_convention']
    self.npy['action_t'][:] = inputs['action_t']

    self.upload_frames(bufs)
    self.input_queues['new_img'] = self.run_warp(**self.warp_inputs)
    if self.image_cache is not None:
      self.image_cache.ka2_cache_enable(1)
    try:
      self.run_model(output_buffers=self.outputs, **self.input_queues)
    finally:
      if self.image_cache is not None:
        self.image_cache.ka2_cache_enable(0)
    if self.chestnut and (err := Device[cast(str, self.outputs['outputs'].device)].error_state.host.view(fmt='q')[0]):
      raise RuntimeError(f"chestnut failed with {err}")
    if after_enqueue is not None:
      after_enqueue()
    model_output = self.copy_outputs().numpy()[0]
    if self.model_device == 'CL' and KA2:
      # Complete pending uploads and release their host views before the next recv.
      Device[self.model_device].synchronize()
    if self.chestnut and not np.all(np.isfinite(model_output)):
      raise RuntimeError("model output not finite")
    for name, next_name in self.state_pairs.items():
      self.input_queues[name], self.outputs[next_name] = self.outputs[next_name], self.input_queues[name]
    outputs_dict = self.parser.parse_outputs(self.slice_outputs(model_output, self.output_slices))

    if SEND_RAW_PRED:
      outputs_dict['raw_pred'] = model_output.copy()
    return outputs_dict

  def warmup(self) -> None:
    dummy_frames = {k: np.zeros(self.frame_copy_size, dtype=np.uint8) for k in self.vision_input_names}
    eye = np.eye(3, dtype=np.float32)
    dims = {'desire_pulse': ModelConstants.DESIRE_LEN, 'traffic_convention': 2, 'action_t': 2}
    self.run(dummy_frames, dict.fromkeys(self.vision_input_names, eye), {k: np.zeros(v, dtype=np.float32) for k, v in dims.items()})
    self.packed_input[:] = 0
    for key in self.state_pairs:
      self.input_queues[key].assign(0).realize()
    self.prev_desire[:] = 0


def _load_cpu_warp():
  """Load rkr_warp_nv12 (2-slot cached CPU LUT warp) from librknn_runner.so if available."""
  if not KA2 or os.getenv('KA2_CPU_WARP', '1').strip() == '0':
    return None
  lib_path = MODELS_DIR.parent / 'librknn_runner.so'  # same lib ka2_split.py loads
  if not lib_path.exists():
    return None
  try:
    lib = ctypes.CDLL(str(lib_path))
    fn = lib.rkr_warp_nv12
    fn.restype = None
    fn.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                   ctypes.c_void_p, ctypes.c_void_p]
    return fn
  except Exception:
    cloudlog.warning("modeld: rkr_warp_nv12 unavailable in %s; falling back to GPU CL warp", lib_path)
    return None


class ModelStateRKNN(ModelState):
  """Driving model state using the RKNN NPU runner (KA2 openpilot 1.0 supercombo)."""

  def __init__(self, cam_w: int, cam_h: int, rknn_path):
    from openpilot.selfdrive.modeld.ka2_driving import DrivingRKNN
    meta_path = MODELS_DIR / 'driving_rknn_metadata.json'
    if meta_path.exists():
      self.model_device = model_device(False)
      self.output_slices = {k: slice(v[0], v[1]) for k, v in json.loads(meta_path.read_text()).items()}
    else:
      jits = load_oob(modeld_pkl_path(False), False)
      self.model_device = jits['input_specs']['new_img'][2]
      self.output_slices = pickle.loads(base64.b64decode(jits['metadata']['metadata']['output_slices']))
    self.vision_input_names = ('img', 'big_img')
    self.prev_desire = np.zeros(ModelConstants.DESIRE_LEN, dtype=np.float32)
    self.chestnut = False
    self.cam_w, self.cam_h = cam_w, cam_h

    stride, y_height, uv_height, _ = get_nv12_info(cam_w, cam_h)
    self.frame_stride = stride
    self.frame_uv_offset = stride * y_height
    self.frame_copy_size = stride * (y_height + uv_height)
    self.packed_input = None
    self.image_cache = None
    self._cpu_warp = _load_cpu_warp()
    if self._cpu_warp is not None:
      self._cpu_warp_out = np.zeros((2, 6, 128, 256), dtype=np.uint8)
      self._cpu_warp_m = np.zeros((2, 3, 3), dtype=np.float32)
      cloudlog.warning("modeld: using KA2 CPU LUT warp (rkr_warp_nv12, 2-slot cache)")
    else:
      self.image_cache = ka2_image_cache() if KA2 else None
      self.pack_warp_inputs()
      with open(MODELS_DIR / f'driving_warp_{cam_w}x{cam_h}_tinygrad.pkl', 'rb') as f:
        self.run_warp = pickle.load(f)['run']
      self.run_warp.captured._linear = lower_and_compile(self.run_warp.captured._linear)
      cloudlog.warning("modeld: using KA2 GPU OpenCL tinygrad warp")
    self.parser = Parser()
    # Default to NPU cores 0+1 (3) so driving and driver monitoring (core 2) stay disjoint.
    core_mask = int(os.getenv('RKNN_DRIVING_CORE_MASK', '3'))
    split_dir = MODELS_DIR / 'ka2'
    split_models = (split_dir / 'vision_fp16.rknn.gz', split_dir / 'policy_additive_mask.rknn.gz')
    use_split = os.getenv('RKNN_DRIVING_SPLIT', '1') != '0' and all(p.exists() for p in split_models)
    self.rknn = None
    self.backend = 'rknn'
    if use_split:
      try:
        from openpilot.selfdrive.modeld.ka2_split import SplitDrivingRKNN
        self.rknn = SplitDrivingRKNN(split_dir, core_mask)
        self.backend = 'rknn_split'
      except Exception:
        cloudlog.exception("KA2 split RKNN runner failed, falling back to single supercombo")
    if self.rknn is None:
      self.rknn = DrivingRKNN(rknn_path, core_mask)
    self.desire_fp16 = np.zeros((ModelConstants.DESIRE_LEN,), dtype=np.float16)
    self.traffic_fp16 = np.zeros((1, 2), dtype=np.float16)
    self.action_fp16 = np.zeros((1, 2), dtype=np.float16)

  def pack_warp_inputs(self) -> None:
    npy_size = round_up(9 * 4, 128)
    self.packed_input = np.zeros(npy_size + 2 * self.frame_copy_size, dtype=np.uint8)
    self.input_host = Tensor(self.packed_input, device='NPY')
    self.input_device = self.input_host.to(self.model_device)
    self.copy_inputs = compile_copy(self.input_device)
    self.copy_inputs()
    self.npy = {'tfm': np.ndarray((2, 3, 3), dtype=np.float32, buffer=self.packed_input, offset=0)}
    self.frames = self.packed_input[npy_size:].reshape(2, self.frame_copy_size)
    self.header = memoryview(self.packed_input[:npy_size])
    self.warp_inputs = {
      'input_frame': input_view(self.input_device._buffer(), self.frames.shape, dtypes.uint8, npy_size),
      'M_inv': input_view(self.input_device._buffer(), (2, 3, 3), dtypes.float32, 0),
    }

  def run(self, bufs: Mapping[str, VisionBuf | np.ndarray], transforms: dict[str, np.ndarray],
          inputs: dict[str, np.ndarray], after_enqueue: Callable[[], None] | None = None) -> dict[str, np.ndarray]:
    inputs['desire_pulse'][0] = 0
    self.desire_fp16[:] = np.where(inputs['desire_pulse'] - self.prev_desire > .99, inputs['desire_pulse'], 0)
    self.prev_desire[:] = inputs['desire_pulse']
    self.traffic_fp16[:] = inputs['traffic_convention']
    self.action_fp16[:] = inputs['action_t']

    if self._cpu_warp is not None:
      for i, key in enumerate(self.vision_input_names):
        buf = bufs[key]
        if isinstance(buf, np.ndarray):
          data, w, h, stride, uv_offset = buf, self.cam_w, self.cam_h, self.frame_stride, self.frame_uv_offset
        else:
          data, w, h, stride, uv_offset = np.frombuffer(buf.data, dtype=np.uint8), buf.width, buf.height, buf.stride, buf.uv_offset
        self._cpu_warp_m[i] = transforms[key]
        self._cpu_warp(data.ctypes.data, w, h, stride, uv_offset, self._cpu_warp_m[i].ctypes.data, self._cpu_warp_out[i].ctypes.data)
      new_img_u8 = self._cpu_warp_out
    else:
      for i, key in enumerate(self.vision_input_names):
        self.npy['tfm'][i] = transforms[key]
      self.upload_frames(bufs)
      if self.image_cache is not None:
        self.image_cache.ka2_cache_enable(1)
      try:
        new_img = self.run_warp(**self.warp_inputs)
      finally:
        if self.image_cache is not None:
          self.image_cache.ka2_cache_enable(0)
      new_img_u8 = np.ascontiguousarray(new_img.numpy())
      if self.model_device == 'CL':
        # Complete pending uploads and release their host views (CLDevice.pending_copyin).
        Device[self.model_device].synchronize()
    if after_enqueue is not None:
      after_enqueue()

    model_output = self.rknn.run(new_img_u8, self.desire_fp16, self.traffic_fp16, self.action_fp16)
    outputs_dict = self.parser.parse_outputs(self.slice_outputs(model_output, self.output_slices))
    if SEND_RAW_PRED:
      outputs_dict['raw_pred'] = model_output.copy()
    return outputs_dict

  def warmup(self) -> None:
    dummy_frames = {k: np.zeros(self.frame_copy_size, dtype=np.uint8) for k in self.vision_input_names}
    eye = np.eye(3, dtype=np.float32)
    dims = {'desire_pulse': ModelConstants.DESIRE_LEN, 'traffic_convention': 2, 'action_t': 2}
    self.run(dummy_frames, dict.fromkeys(self.vision_input_names, eye), {k: np.zeros(v, dtype=np.float32) for k, v in dims.items()})
    if self.packed_input is not None:
      self.packed_input[:] = 0
    self.rknn.reset_state()
    self.prev_desire[:] = 0

  @property
  def timing_ms(self) -> dict:
    return {'vision': round(float(getattr(self.rknn, 'last_vision_ms', 0.0)), 2),
            'policy': round(float(getattr(self.rknn, 'last_policy_ms', 0.0)), 2)}


def _sha256_file(path) -> str:
  h = hashlib.sha256()
  with open(path, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""):
      h.update(chunk)
  return h.hexdigest()


def _sha256_files(*paths) -> str:
  h = hashlib.sha256()
  for path in paths:
    h.update(_sha256_file(path).encode())
  return h.hexdigest()


def main(demo=False):
  cloudlog.warning("modeld init")

  # a cable is a chestnut on its way, unless a USB host is on it
  CHESTNUT = chestnut_compiled() and (chestnut_present() or (cable_connected() and not usb_host_connected()))
  if CHESTNUT:
    from tinygrad.runtime.ops_amd import AMDDevice
    AMDDevice.wait_timeout_ms = 3000
  params = Params()
  params.put_bool("ChestnutLoading", CHESTNUT)
  params.remove("ChestnutActive")

  gc.disable()

  # visionipc clients
  while True:
    available_streams = VisionIpcClient.available_streams("camerad", block=False)
    if available_streams:
      use_extra_client = VisionStreamType.VISION_STREAM_WIDE_ROAD in available_streams and VisionStreamType.VISION_STREAM_NARROW_ROAD in available_streams
      main_wide_camera = VisionStreamType.VISION_STREAM_NARROW_ROAD not in available_streams
      break
    time.sleep(.1)

  vipc_client_main_stream = VisionStreamType.VISION_STREAM_WIDE_ROAD if main_wide_camera else VisionStreamType.VISION_STREAM_NARROW_ROAD
  vipc_client_main = VisionIpcClient("camerad", vipc_client_main_stream, True)
  vipc_client_extra = VisionIpcClient("camerad", VisionStreamType.VISION_STREAM_WIDE_ROAD, False)
  cloudlog.warning(f"vision stream set up, main_wide_camera: {main_wide_camera}, use_extra_client: {use_extra_client}")

  while not vipc_client_main.connect(False):
    time.sleep(0.1)
  while use_extra_client and not vipc_client_extra.connect(False):
    time.sleep(0.1)

  cam_w, cam_h = vipc_client_main.width, vipc_client_main.height
  assert cam_w is not None and cam_h is not None
  cloudlog.warning(f"connected main cam with buffer size: {vipc_client_main.buffer_len} ({cam_w} x {cam_h})")
  if use_extra_client:
    cloudlog.warning(f"connected extra cam with buffer size: {vipc_client_extra.buffer_len} ({vipc_client_extra.width} x {vipc_client_extra.height})")

  st = time.monotonic()
  cloudlog.warning("loading model")
  model = None
  if CHESTNUT:
    big_model = None
    def load_big():
      nonlocal big_model
      try:
        wait_for_chestnut()
        m = ModelState(cam_w, cam_h, True)
        m.warmup()
        big_model = m
      except Exception:
        cloudlog.exception("big model load failed")
    loader = threading.Thread(target=load_big, daemon=True)
    loader.start()
    loader.join(BIG_MODEL_TIMEOUT)
    model = big_model
    if model is None and not params.get_bool("ChestnutRetry"):
      # a crank can cut the chestnut power during the load, retry once with an onroad cycle
      cloudlog.error("big model load failed, cycling onroad to retry")
      params.put_bool("ChestnutRetry", True)
      params.put_bool("OnroadCycleRequested", True)
    else:
      params.put_bool("ChestnutActive", model is not None)

  small_model = None
  if model is None or CHESTNUT:
    rknn_base = MODELS_DIR / os.getenv("RKNN_DRIVING_MODEL", "driving_supercombo.rknn")
    rknn_path = next((p for p in (rknn_base, rknn_base.with_name(rknn_base.name + ".gz"),
                                  rknn_base.with_name(rknn_base.name + ".zst")) if p.exists()), None)
    backend = "tinygrad"
    model_name = ""
    model_sha = ""
    if KA2 and rknn_path is not None and os.getenv("USE_RKNN", "1") != "0":
      try:
        small_model = ModelStateRKNN(cam_w, cam_h, rknn_path)
        backend = small_model.backend
        model_name = rknn_path.name
        model_sha = _sha256_file(rknn_path)
        if backend == "rknn_split":
          split_dir = MODELS_DIR / "ka2"
          model_name = "ka2/vision_fp16.rknn.gz+policy_additive_mask.rknn.gz"
          model_sha = _sha256_files(split_dir / "vision_fp16.rknn.gz", split_dir / "policy_additive_mask.rknn.gz")
        cloudlog.warning("using RKNN driving backend (%s, %s) sha256=%s", backend, model_name, model_sha)
      except Exception:
        cloudlog.exception("RKNN driving backend failed, falling back to tinygrad")
        backend = "tinygrad_fallback"
        model_name, model_sha = "", ""
    if small_model is None:
      small_model = ModelState(cam_w, cam_h, False)
      if KA2 and not model_name:
        pkl = MODELS_DIR / "driving_tinygrad.pkl"
        model_name = pkl.name
        model_sha = _sha256_file(pkl) if pkl.exists() else "missing"
    if KA2:
      cloudlog.warning("KA2 driving backend=%s model=%s sha256=%s", backend, model_name, model_sha)
      try:
        from openpilot.common.ka2_modeld_state import write as write_modeld_state
        write_modeld_state({"backend": backend, "model": model_name, "sha256": model_sha,
                            "loadSeconds": round(time.monotonic() - st, 2), "droppedFrames": 0})
      except Exception:
        cloudlog.exception("ka2_modeld_state write failed")
  if model is None:
    model = small_model
  assert model is not None
  if KA2 and not model.chestnut:
    # Compile on dummy inputs before consuming a real frame. warmup resets recurrent state.
    model.warmup()
  params.put_bool("ChestnutLoading", False)
  cloudlog.warning(f"models loaded in {time.monotonic() - st:.1f}s, modeld starting")

  config_realtime_process(7, 54)

  # messaging
  pub_socks = ["modelV2", "drivingModelData", "cameraOdometry"] + (["chestnutGpuState"] if CHESTNUT else [])
  pm = PubMaster(pub_socks)
  sm = SubMaster(["deviceState", "carState", "narrowRoadCameraState", "extrinsicsCalibration", "driverMonitoringState",
                  "carControl", "controlsState", "lateralDelay"])

  publish_state = PublishState()
  params = Params()
  chestnut_state = ChestnutGpuState(pm, model.chestnut) if CHESTNUT else None

  # setup filter to track dropped frames
  frame_dropped_filter = FirstOrderFilter(0., 10., 1. / ModelConstants.MODEL_RUN_FREQ)
  frame_id = 0
  last_vipc_frame_id = 0
  run_count = 0
  dropped_total = 0

  model_transform_main = np.zeros((3, 3), dtype=np.float32)
  model_transform_extra = np.zeros((3, 3), dtype=np.float32)
  calib_euler = None
  calib_main_intrinsics = None
  calib_extra_intrinsics = None
  extrinsics_calibration_seen = False
  buf_main, buf_extra = None, None
  meta_main = FrameMeta()
  meta_extra = FrameMeta()
  out_of_sync_reported = False
  road_pairer = RoadCameraPairer() if KA2 and use_extra_client else None
  last_extra_frame_id = None

  if demo:
    CP = get_demo_car_params()
  else:
    CP = messaging.log_from_bytes(params.get("CarParams", block=True), car.CarParams)
  cloudlog.info("modeld got CarParams: %s", CP.brand)
  drive_path_offset = read_drive_path_offset(params)
  cloudlog.info("modeld DrivePathOffset: %.2f m (KA2 baseline %.1f px)", drive_path_offset, KA2_MODEL_X_OFFSET_PIX if KA2 else 0.0)
  corner_lookahead = read_corner_lookahead()
  cloudlog.info("modeld CornerLookahead: %.2f s", corner_lookahead)
  use_action_head = read_use_action_head()
  cloudlog.info("modeld UseActionHeadCurvature: %s", use_action_head)
  lane_assist_on = read_lane_assist()
  lane_assist = ka2_lane_assist.LaneAssist()
  cloudlog.info("modeld LaneCenteringAssist: %s", lane_assist_on)

  # TODO this needs more thought, use .2s extra for now to estimate other delays
  # TODO Move smooth seconds to action function
  long_delay = CP.longitudinalActuatorDelay + LONG_SMOOTH_SECONDS
  prev_action = log.ModelDataV2.Action()

  DH = DesireHelper()

  while True:
    if road_pairer is not None:
      if buf_main is None:
        buf_main = vipc_client_main.recv()
        meta_main = FrameMeta(vipc_client_main)
      if buf_extra is None:
        buf_extra = vipc_client_extra.recv()
        meta_extra = FrameMeta(vipc_client_extra)
      if buf_main is None or buf_extra is None:
        road_pairer.reset()
        buf_main = buf_extra = None
        continue
      order = road_pairer.compare(meta_main.timestamp_sof, meta_extra.timestamp_sof)
      if order < 0:
        buf_main = None
        continue
      if order > 0:
        buf_extra = None
        continue
    else:
      # Keep receiving frames until we are at least 1 frame ahead of previous extra frame
      while meta_main.timestamp_sof < meta_extra.timestamp_sof + 25000000:
        buf_main = vipc_client_main.recv()
        meta_main = FrameMeta(vipc_client_main)
        if buf_main is None:
          break

      if buf_main is None:
        cloudlog.debug("vipc_client_main no frame")
        continue

      if use_extra_client:
        # Keep receiving extra frames until frame id matches main camera
        while True:
          buf_extra = vipc_client_extra.recv()
          meta_extra = FrameMeta(vipc_client_extra)
          if buf_extra is None or meta_main.timestamp_sof < meta_extra.timestamp_sof + 25000000:
            break

        if buf_extra is None:
          cloudlog.debug("vipc_client_extra no frame")
          continue

        if abs(meta_main.timestamp_sof - meta_extra.timestamp_sof) > 10000000 and not out_of_sync_reported:
          cloudlog.error(f"frames out of sync! main: {meta_main.frame_id} ({meta_main.timestamp_sof / 1e9:.5f}),\
                           extra: {meta_extra.frame_id} ({meta_extra.timestamp_sof / 1e9:.5f})")
          out_of_sync_reported = True

      else:
        # Use single camera
        buf_extra = buf_main
        meta_extra = meta_main

    sm.update(0)
    desire = DH.desire
    is_rhd = sm["driverMonitoringState"].isRHD
    frame_id = sm["narrowRoadCameraState"].frameId
    v_ego = max(sm["carState"].vEgo, 0.)
    lat_delay = sm["lateralDelay"].lateralDelay + LAT_SMOOTH_SECONDS
    if sm.updated["extrinsicsCalibration"] and sm.seen['narrowRoadCameraState'] and sm.seen['deviceState']:
      calib_euler = np.array(sm["extrinsicsCalibration"].rpyCalib, dtype=np.float32)
      dc = DEVICE_CAMERAS[(str(sm['deviceState'].deviceType), str(sm['narrowRoadCameraState'].sensor))]
      calib_main_intrinsics = dc.wide_road.intrinsics if main_wide_camera else dc.narrow_road.intrinsics
      has_wide_camera = use_extra_client or main_wide_camera
      calib_extra_intrinsics = dc.wide_road.intrinsics if has_wide_camera else dc.narrow_road.intrinsics
      model_transform_main, model_transform_extra = build_model_transforms(
        calib_euler, calib_main_intrinsics, calib_extra_intrinsics, drive_path_offset)
      extrinsics_calibration_seen = True

    if run_count % 20 == 0:
      # Pick up DrivePathOffset changes from the companion app ~1 Hz without restarting modeld.
      new_offset = read_drive_path_offset(params)
      if new_offset != drive_path_offset:
        drive_path_offset = new_offset
        cloudlog.warning("modeld DrivePathOffset: %.2f m", drive_path_offset)
        if calib_euler is not None:
          model_transform_main, model_transform_extra = build_model_transforms(
            calib_euler, calib_main_intrinsics, calib_extra_intrinsics, drive_path_offset)
      new_action_head = read_use_action_head()
      if new_action_head != use_action_head:
        use_action_head = new_action_head
        cloudlog.warning("modeld UseActionHeadCurvature: %s", use_action_head)
      new_lane_assist = read_lane_assist()
      if new_lane_assist != lane_assist_on:
        lane_assist_on = new_lane_assist
        cloudlog.warning("modeld LaneCenteringAssist: %s", lane_assist_on)

    if run_count % 200 == 0:
      # ~10 s diagnostic snapshot for on-device A/B analysis (swaglog / logMessage).
      base_x = KA2_MODEL_X_OFFSET_PIX if KA2 else 0.0
      main_pix = base_x - drive_path_offset_pix(drive_path_offset, medmodel_fl)
      extra_pix = base_x - drive_path_offset_pix(drive_path_offset, sbigmodel_fl)
      calib = sm['extrinsicsCalibration'] if sm.seen['extrinsicsCalibration'] else None
      if calib is not None and len(calib.rpyCalib) >= 3:
        calib_roll_deg = math.degrees(float(calib.rpyCalib[0]))
        calib_pitch_deg = math.degrees(float(calib.rpyCalib[1]))
        calib_yaw_deg = math.degrees(float(calib.rpyCalib[2]))
        calib_status = str(calib.calStatus)
        calib_perc = float(calib.calPerc)
      else:
        calib_roll_deg = calib_pitch_deg = calib_yaw_deg = float('nan')
        calib_status = "unseen"
        calib_perc = -1.0
      timing = getattr(model, 'timing_ms', None) or {}
      cloudlog.warning(
        "modeld offset_diag drive_path_offset_m=%.2f baseline_pix=%.1f warp_main_pix=%.3f warp_extra_pix=%.3f "
        "calib_yaw_deg=%.3f calib_pitch_deg=%.3f calib_roll_deg=%.3f calib_status=%s calib_perc=%.0f "
        "main_wide=%d extra=%d vision_ms=%.2f policy_ms=%.2f",
        drive_path_offset, base_x, main_pix, extra_pix,
        calib_yaw_deg, calib_pitch_deg, calib_roll_deg, calib_status, calib_perc,
        int(main_wide_camera), int(use_extra_client),
        timing.get('vision', 0.0), timing.get('policy', 0.0),
      )
      if KA2 and timing:
        try:
          from openpilot.common.ka2_modeld_state import write as write_modeld_state
          write_modeld_state({"visionMs": timing.get('vision', 0.0), "policyMs": timing.get('policy', 0.0)})
        except Exception:
          cloudlog.exception("ka2_modeld_state timing write failed")

    traffic_convention = np.zeros(2)
    traffic_convention[int(is_rhd)] = 1

    vec_desire = np.zeros(ModelConstants.DESIRE_LEN, dtype=np.float32)
    if desire >= 0 and desire < ModelConstants.DESIRE_LEN:
      vec_desire[desire] = 1

    # tracked dropped frames
    vipc_dropped_frames = max(0, meta_main.frame_id - last_vipc_frame_id - 1)
    if road_pairer is not None and last_extra_frame_id is not None:
      extra_step = meta_extra.frame_id - last_extra_frame_id
      main_step = meta_main.frame_id - last_vipc_frame_id
      vipc_dropped_frames = max(vipc_dropped_frames, extra_step - 1, int(extra_step <= 0 or main_step <= 0))
    if vipc_dropped_frames and KA2:
      dropped_total += vipc_dropped_frames
      try:
        from openpilot.common.ka2_modeld_state import write as write_modeld_state
        write_modeld_state({"droppedFrames": dropped_total})
      except Exception:
        cloudlog.exception("ka2_modeld_state droppedFrames write failed")
    frames_dropped = frame_dropped_filter.update(min(vipc_dropped_frames, 10))
    if run_count < 10: # let frame drops warm up
      frame_dropped_filter.x = 0.
      frames_dropped = 0.
    run_count = run_count + 1

    frame_drop_ratio = frames_dropped / (1 + frames_dropped)

    bufs = {name: buf_extra if 'big' in name else buf_main for name in model.vision_input_names}
    transforms = {name: model_transform_extra if 'big' in name else model_transform_main for name in model.vision_input_names}
    frame_delay = DT_MDL # compensate for time passed since the frame was captured: current_time - timestamp_eof is 50ms on average
    action_delay = DT_MDL / 2 # middle of the interval between model output (current state) and next frame (expected state)
    lat_action_t = lat_delay + corner_lookahead + frame_delay + action_delay
    long_action_t = long_delay + frame_delay + action_delay
    inputs: dict[str, np.ndarray] = {
      'desire_pulse': vec_desire,
      'traffic_convention': traffic_convention,
      'action_t': np.array([lat_action_t, long_action_t], dtype=np.float32),
    }

    mt1 = time.perf_counter()
    try:
      send_chestnut = (chestnut_state is not None and
                       run_count % round(ModelConstants.MODEL_RUN_FREQ / SERVICE_LIST['chestnutGpuState'].frequency) == 0)
      model_output = model.run(bufs, transforms, inputs, chestnut_state.send if send_chestnut else None)
    except Exception:
      if not model.chestnut:
        raise
      # fallback to small model
      cloudlog.exception("big model failed, fall back to small")
      params.put_bool("ChestnutActive", False)
      model = small_model
      assert model is not None
      if chestnut_state is not None:
        chestnut_state.big = False
      run_count = 0
      model_output = None
    mt2 = time.perf_counter()
    model_execution_time = mt2 - mt1

    if model_output is not None:
      modelv2_send = messaging.new_message('modelV2')
      drivingdata_send = messaging.new_message('drivingModelData')
      posenet_send = messaging.new_message('cameraOdometry')

      if not sm['carControl'].latActive:
        prev_action.desiredCurvature = sm['controlsState'].curvature
      apply_parallel_output_shift(model_output, drive_path_offset)
      # never stack LCA on the action head: action[0,0] already carries ~2x the plan's lane-error gain
      lane_assist_enabled = lane_assist_on and not use_action_head
      action = get_action_from_model(model_output, prev_action, lat_action_t, long_action_t, v_ego, use_action_head,
                                     lane_assist_curvature(model_output, sm, v_ego, lane_assist, lane_assist_enabled))
      prev_action = action
      fill_model_msg(modelv2_send, model_output, action,
                     publish_state, meta_main.frame_id, meta_extra.frame_id, frame_id,
                     frame_drop_ratio, meta_main.timestamp_eof, model_execution_time, extrinsics_calibration_seen)
      modelv2_send.modelV2.big = model.chestnut

      desire_state = modelv2_send.modelV2.meta.desireState
      l_lane_change_prob = desire_state[log.Desire.laneChangeLeft]
      r_lane_change_prob = desire_state[log.Desire.laneChangeRight]
      lane_change_prob = l_lane_change_prob + r_lane_change_prob
      DH.update(sm['carState'], sm['carControl'].latActive, lane_change_prob)
      modelv2_send.modelV2.meta.laneChangeState = DH.lane_change_state
      modelv2_send.modelV2.meta.laneChangeDirection = DH.lane_change_direction

      fill_driving_model_data(drivingdata_send, modelv2_send)
      fill_pose_msg(posenet_send, model_output, meta_main.frame_id, vipc_dropped_frames, meta_main.timestamp_eof, extrinsics_calibration_seen)
      pm.send('modelV2', modelv2_send)
      pm.send('drivingModelData', drivingdata_send)
      pm.send('cameraOdometry', posenet_send)
    last_vipc_frame_id = meta_main.frame_id
    if road_pairer is not None:
      last_extra_frame_id = meta_extra.frame_id
      buf_main = buf_extra = None

if __name__ == "__main__":
  try:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--demo', action='store_true', help='A boolean for demo mode.')
    args = parser.parse_args()
    main(demo=args.demo)
  except KeyboardInterrupt:
    cloudlog.warning("got SIGINT")
