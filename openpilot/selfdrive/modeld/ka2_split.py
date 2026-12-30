"""Hybrid KA2 split RKNN driving runner: upstream vision+policy NPU models with our GPU warp.

Uses the same librknn_runner.so (ka2/rknn_runner.cc) as the upstream split path, but receives
the warped uint8 frames from ModelStateRKNN's tinygrad CL warp instead of the CPU warp, and
manages the 5-frame image ring / desire / feature histories in Python.
"""
import ctypes as ct
import gzip
import json
import os
from pathlib import Path

import numpy as np

from openpilot.selfdrive.modeld.constants import ModelConstants

DESIRE_LEN = ModelConstants.DESIRE_LEN
IMG_HIST = 5      # model sees the oldest (4 frames ago) and the newest frame
DESIRE_HIST = 132
FEAT_HIST = 128
FEAT_STEP = 4     # policy sees every 4th feature history row (32 of 128)
FEAT_LEN = 512


def _load_model_bytes(path: Path) -> bytes:
  if path.suffix == '.gz':
    return gzip.decompress(path.read_bytes())
  return path.read_bytes()


def _load_lib() -> ct.CDLL:
  lib = ct.CDLL(str(Path(__file__).with_name('librknn_runner.so')))
  vp, i, cp = ct.c_void_p, ct.c_int, ct.c_char_p
  lib.rkr_open_buf.restype, lib.rkr_open_buf.argtypes = vp, [vp, ct.c_size_t, i]
  for name in ('rkr_num_inputs', 'rkr_num_outputs'):
    getattr(lib, name).restype, getattr(lib, name).argtypes = i, [vp]
  for name in ('rkr_input_elems', 'rkr_output_elems'):
    getattr(lib, name).restype, getattr(lib, name).argtypes = i, [vp, i]
  for name in ('rkr_input_name', 'rkr_output_name'):
    getattr(lib, name).restype, getattr(lib, name).argtypes = cp, [vp, i]
  lib.rkr_set_u8.restype, lib.rkr_set_u8.argtypes = None, [vp, i, vp]
  lib.rkr_set_f32.restype, lib.rkr_set_f32.argtypes = None, [vp, i, vp]
  lib.rkr_bind_output.restype, lib.rkr_bind_output.argtypes = None, [vp, i, vp]
  lib.rkr_run.restype, lib.rkr_run.argtypes = i, [vp]
  lib.rkr_last_run_us.restype, lib.rkr_last_run_us.argtypes = ct.c_int64, [vp]
  lib.rkr_driver_version.restype, lib.rkr_driver_version.argtypes = cp, [vp]
  lib.rkr_close.restype, lib.rkr_close.argtypes = None, [vp]
  lib.rkr_set_u8_lut.restype, lib.rkr_set_u8_lut.argtypes = None, [vp, i, vp, vp]
  lib.rkr_warp_dm.restype, lib.rkr_warp_dm.argtypes = None, [vp, i, i, i, vp, vp]
  return lib


def _ptr(a: np.ndarray) -> int:
  assert a.flags['C_CONTIGUOUS']
  return a.ctypes.data


class _NpuModel:
  """One opened .rknn model with inputs addressed by name and preallocated outputs."""
  def __init__(self, lib: ct.CDLL, path: Path, core_mask: int):
    self.lib = lib
    data = _load_model_bytes(path)
    self.h = lib.rkr_open_buf(data, len(data), core_mask)
    if not self.h:
      raise RuntimeError(f"failed to open {path} on the NPU")
    self.inputs = {lib.rkr_input_name(self.h, k).decode(): (k, lib.rkr_input_elems(self.h, k))
                   for k in range(lib.rkr_num_inputs(self.h))}
    self.outputs: dict[str, np.ndarray] = {}
    for k in range(lib.rkr_num_outputs(self.h)):
      buf = np.zeros(lib.rkr_output_elems(self.h, k), dtype=np.float32)
      lib.rkr_bind_output(self.h, k, _ptr(buf))
      self.outputs[lib.rkr_output_name(self.h, k).decode()] = buf

  def set_u8(self, name: str, a: np.ndarray) -> None:
    k, n = self.inputs[name]
    assert a.dtype == np.uint8 and a.size == n, (name, a.dtype, a.size, n)
    self.lib.rkr_set_u8(self.h, k, _ptr(a))

  def set_f32(self, name: str, a: np.ndarray) -> None:
    k, n = self.inputs[name]
    assert a.dtype == np.float32 and a.size == n, (name, a.dtype, a.size, n)
    self.lib.rkr_set_f32(self.h, k, _ptr(a))

  def run(self) -> None:
    if (ret := self.lib.rkr_run(self.h)) != 0:
      raise RuntimeError(f"NPU run failed ({ret})")

  @property
  def last_run_ms(self) -> float:
    return self.lib.rkr_last_run_us(self.h) / 1000.

  def close(self) -> None:
    if self.h:
      self.lib.rkr_close(self.h)
      self.h = None


class SplitDrivingRKNN:
  """Drops-in for DrivingRKNN: same run(new_img, desire, traffic, action) -> float32[2580]."""

  def __init__(self, models_dir: Path, core_mask: int = 3):
    vision_path = models_dir / 'vision_fp16.rknn.gz'
    policy_path = models_dir / 'policy_additive_mask.rknn.gz'
    meta = json.loads((models_dir / 'metadata.json').read_text())
    self.output_size = int(meta['output_size'])
    assert self.output_size == 2580, self.output_size
    assert max(v[1] for v in meta['output_slices'].values()) <= self.output_size
    self.lib = _load_lib()
    vision_mask = int(os.getenv('KA2_NPU_MASK_VISION', str(core_mask)))
    policy_mask = int(os.getenv('KA2_NPU_MASK_POLICY', str(core_mask)))
    self.vision = _NpuModel(self.lib, vision_path, vision_mask)
    self.policy = _NpuModel(self.lib, policy_path, policy_mask)
    self.driver_version = self.lib.rkr_driver_version(self.vision.h).decode()
    assert set(self.vision.inputs) == {'_unsafe_view', '_unsafe_view_1'}, self.vision.inputs
    assert set(self.policy.inputs) == {'mean_1', 'view_1', 'traffic_convention', 'action_t', 'view_2'}, self.policy.inputs
    assert self.vision.outputs['mean_1'].size == FEAT_LEN
    assert set(self.policy.outputs) == {'outputs', 'unsqueeze_8'}, self.policy.outputs
    assert self.policy.outputs['unsqueeze_8'].size == FEAT_LEN
    assert self.policy.outputs['outputs'].size == self.output_size

    self.img_ring = np.zeros((2, IMG_HIST, 6, 128, 256), dtype=np.uint8)
    self.img_pos = IMG_HIST - 1
    self.vision_in = np.zeros((2, 12, 128, 256), dtype=np.uint8)
    self.desire_hist = np.zeros((DESIRE_HIST, DESIRE_LEN), dtype=np.float32)
    self.feat_hist = np.zeros((FEAT_HIST, FEAT_LEN), dtype=np.float32)
    self.feat_view = np.zeros((FEAT_HIST // FEAT_STEP, FEAT_LEN), dtype=np.float32)
    self.traffic = np.zeros((1, 2), dtype=np.float32)
    self.action_t = np.zeros((1, 2), dtype=np.float32)
    self.last_vision_ms = 0.0
    self.last_policy_ms = 0.0

  def __del__(self):
    for m in (getattr(self, 'vision', None), getattr(self, 'policy', None)):
      if m is not None:
        m.close()

  def reset_state(self) -> None:
    self.img_ring[:] = 0
    self.desire_hist[:] = 0
    self.feat_hist[:] = 0
    self.img_pos = IMG_HIST - 1

  def run(self, new_img: np.ndarray, desire: np.ndarray,
          traffic_convention: np.ndarray, action_t: np.ndarray) -> np.ndarray:
    if not new_img.flags.c_contiguous or new_img.dtype != np.uint8:
      raise ValueError("new_img must be contiguous uint8")
    new_img = new_img.reshape((2, 6, 128, 256))

    # Image ring: the vision model sees the oldest frame (4 back) and the newest.
    self.img_pos = (self.img_pos + 1) % IMG_HIST
    self.img_ring[:, self.img_pos] = new_img
    oldest = (self.img_pos + 1) % IMG_HIST
    self.vision_in[:, :6] = self.img_ring[:, oldest]
    self.vision_in[:, 6:] = new_img

    self.desire_hist[:-1] = self.desire_hist[1:]
    self.desire_hist[-1] = desire.reshape(-1)
    self.traffic[0] = traffic_convention.reshape(2)
    self.action_t[0] = action_t.reshape(2)

    self.vision.set_u8('_unsafe_view', self.vision_in[0])
    self.vision.set_u8('_unsafe_view_1', self.vision_in[1])
    self.vision.run()
    self.policy.set_f32('mean_1', self.vision.outputs['mean_1'])
    self.policy.set_f32('view_1', self.desire_hist)
    self.policy.set_f32('traffic_convention', self.traffic)
    self.policy.set_f32('action_t', self.action_t)
    self.feat_view[:] = self.feat_hist[0::FEAT_STEP]
    self.policy.set_f32('view_2', self.feat_view)
    self.policy.run()

    self.last_vision_ms = self.vision.last_run_ms
    self.last_policy_ms = self.policy.last_run_ms
    raw = self.policy.outputs['outputs']
    if not np.all(np.isfinite(raw)):
      raise RuntimeError("model output not finite")
    self.feat_hist[:-1] = self.feat_hist[1:]
    self.feat_hist[-1] = self.policy.outputs['unsqueeze_8']
    return raw.copy()
