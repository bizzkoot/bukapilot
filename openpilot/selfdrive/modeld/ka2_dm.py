"""KA2 driver monitoring runners: legacy direct FP16 graph and RKNN v2 (dmonitoring_fp16.rknn.gz)."""
import ctypes as ct
import json
import os
from pathlib import Path

import numpy as np

from openpilot.common.transformations.model import DM_INPUT_SIZE
from openpilot.selfdrive.modeld.helpers import MODELS_DIR
from openpilot.system.camerad.cameras.nv12_info import get_nv12_info


class DirectMonitoring:
  def __init__(self, path: Path, input_shapes, output_size: int, width: int, height: int):
    self.lib = ct.CDLL(str(Path(__file__).with_name('libka2_dm.so')))
    self.lib.dm_open.argtypes = [ct.c_char_p, ct.c_uint32, ct.c_uint32, ct.c_uint32, ct.POINTER(ct.c_void_p)]
    self.lib.dm_close.argtypes = [ct.c_void_p]
    self.lib.dm_close.restype = None
    self.lib.dm_input.argtypes = [ct.c_void_p, ct.c_uint]
    self.lib.dm_input.restype = ct.POINTER(ct.c_uint16)
    self.lib.dm_run.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_uint32, ct.POINTER(ct.c_int64)]
    self.ctx = ct.c_void_p()
    image_size, calib_size = (int(np.prod(input_shapes[k])) for k in ('input_img', 'calib'))
    if image_size != np.prod(DM_INPUT_SIZE) or calib_size != 3:
      raise ValueError(f"Unexpected monitoring inputs {input_shapes}")
    rc = self.lib.dm_open(bytes(path), image_size, calib_size, output_size, ct.byref(self.ctx))
    if rc:
      reason = {-100: "image layout", -101: "calibration layout", -102: "I/O count",
                -103: f"expected {output_size} outputs"}.get(rc, "RKNN initialization")
      raise RuntimeError(f"Driver monitoring {reason} failed ({rc})")

    self.image = np.ctypeslib.as_array(self.lib.dm_input(self.ctx, 0), (image_size,)).view(np.float16).reshape(DM_INPUT_SIZE[::-1])
    self.calib = np.ctypeslib.as_array(self.lib.dm_input(self.ctx, 1), (calib_size,)).view(np.float16)
    self.output = np.empty(output_size, dtype=np.float32)
    self.width, self.height = width, height
    self.stride = get_nv12_info(width, height)[0]

  def __del__(self):
    if getattr(self, 'ctx', None):
      self.lib.dm_close(self.ctx)

  def crop(self, buf, transform: np.ndarray) -> bool:
    # KA2 cabin intrinsics give an integer translation. Keep the original warp for any other transform.
    dx, dy = transform[:2, 2]
    if not (float(dx).is_integer() and float(dy).is_integer() and
            np.array_equal(transform, [[1, 0, dx], [0, 1, dy], [0, 0, 1]])):
      return False
    x, y = int(dx), int(dy)
    w, h = DM_INPUT_SIZE
    left, top = max(0, -x), max(0, -y)
    right, bottom = min(w, self.width - x), min(h, self.height - y)
    luma = np.frombuffer(buf.data, np.uint8, count=self.height * self.stride).reshape(self.height, self.stride)
    if right <= left or bottom <= top:
      self.image.fill(16)
      return True
    self.image[:top].fill(16)
    self.image[bottom:].fill(16)
    self.image[top:bottom, :left].fill(16)
    self.image[top:bottom, right:].fill(16)
    self.image[top:bottom, left:right] = luma[y + top:y + bottom, x + left:x + right]
    return True

  def run(self, buf, calib, transform, warper):
    if not self.crop(buf, transform):
      self.image[:] = warper.run(buf, transform).numpy().reshape(self.image.shape)
    self.calib[:] = calib.reshape(-1)
    duration = ct.c_int64()
    rc = self.lib.dm_run(self.ctx, self.output.ctypes.data, self.output.nbytes, ct.byref(duration))
    if rc:
      raise RuntimeError(f"Driver monitoring RKNN inference failed ({rc})")
    return self.output, duration.value / 1e6


class DMonitoringRKNN:
  """KA2 driver monitoring on the NPU: dmonitoring_fp16.rknn.gz via librknn_runner.so.

  Integer-translation warps (KA2 cabin intrinsics) use a numpy fast path reproducing
  rkr_warp_dm's (16, 240, 360) reordered output; any other transform uses rkr_warp_dm.
  Frame uint8 -> fp16 through rkr_set_u8_lut, matching the model's input contract.
  """
  OUT_W, OUT_H = 1440, 960
  BORDER = 16

  def __init__(self, cam_w: int, cam_h: int):
    from openpilot.selfdrive.modeld.ka2_split import _NpuModel, _load_lib, _ptr
    self._ptr = _ptr
    meta = json.loads((MODELS_DIR / 'ka2' / 'dm_metadata.json').read_text())
    self.output_slices = {k: slice(v[0], v[1]) for k, v in meta['output_slices'].items()}
    self.output_size = int(meta['output_size'])
    assert self.output_size == 553, self.output_size
    assert max(v[1] for v in meta['output_slices'].values()) <= self.output_size
    self.lib = _load_lib()
    self.model = _NpuModel(self.lib, MODELS_DIR / 'ka2' / 'dmonitoring_fp16.rknn.gz',
                           int(os.getenv('KA2_NPU_MASK_DM', '4')))
    assert set(self.model.inputs) == {'permute_1', 'calib'}, self.model.inputs
    assert set(self.model.outputs) == {'outputs'}, self.model.outputs
    assert self.model.outputs['outputs'].size == self.output_size
    self.cam_w, self.cam_h = cam_w, cam_h
    self.stride = get_nv12_info(cam_w, cam_h)[0]
    self.img = np.zeros((16, 240, 360), dtype=np.uint8)
    self.img_flat = self.img.reshape(-1)
    self.lut = (np.arange(256).astype(np.float16) / np.float16(255)).view(np.uint16).copy()
    self.calib = np.zeros((1, 3), dtype=np.float32)
    self.numpy_inputs = {'calib': self.calib}
    self.m_inv = np.zeros((3, 3), dtype=np.float32)
    self._crop_key = None
    self._crop_src = None
    self._crop_valid = None
    self.warmup()

  def _prepare_crop(self, dx: int, dy: int, stride: int) -> None:
    qw, qh = self.OUT_W // 4, self.OUT_H // 4
    q = qw * qh
    ys = np.arange(self.OUT_H, dtype=np.int32)[:, None]
    xs = np.arange(self.OUT_W, dtype=np.int32)[None, :]
    sx, sy = xs + dx, ys + dy
    valid = (sx >= 0) & (sx <= self.cam_w - 1) & (sy >= 0) & (sy <= self.cam_h - 1)
    dst = (((ys & 3) * 4 + (xs & 3)) * q + (ys >> 2) * qw + (xs >> 2)).reshape(-1)
    src = np.zeros(self.OUT_W * self.OUT_H, dtype=np.int32)
    vld = np.zeros(self.OUT_W * self.OUT_H, dtype=bool)
    src[dst] = np.where(valid, sy * stride + sx, 0).reshape(-1)
    vld[dst] = valid.reshape(-1)
    self._crop_key = (dx, dy, stride)
    self._crop_src = src
    self._crop_valid = vld

  def _crop(self, luma: np.ndarray, transform: np.ndarray, stride: int) -> bool:
    dx, dy = transform[:2, 2]
    if not (float(dx).is_integer() and float(dy).is_integer() and
            np.array_equal(transform, [[1, 0, dx], [0, 1, dy], [0, 0, 1]])):
      return False
    key = (int(dx), int(dy), stride)
    if key != self._crop_key:
      self._prepare_crop(int(dx), int(dy), stride)
    vals = np.take(luma, self._crop_src)
    vals[~self._crop_valid] = self.BORDER
    self.img_flat[:] = vals
    return True

  def run(self, buf, calib: np.ndarray, transform: np.ndarray):
    if isinstance(buf, np.ndarray):
      luma, w, h, stride = buf.reshape(-1), self.cam_w, self.cam_h, self.stride
    else:
      luma, w, h, stride = np.frombuffer(buf.data, dtype=np.uint8), buf.width, buf.height, buf.stride
    if not self._crop(luma, transform, stride):
      self.m_inv[:] = transform
      self.lib.rkr_warp_dm(luma.ctypes.data, w, h, stride, self._ptr(self.m_inv), self._ptr(self.img))
    self.calib[0, :] = calib
    k, _ = self.model.inputs['permute_1']
    self.lib.rkr_set_u8_lut(self.model.h, k, self._ptr(self.img), self._ptr(self.lut))
    self.model.set_f32('calib', self.calib)
    self.model.run()
    return self.model.outputs['outputs'].copy(), self.model.last_run_ms / 1000.

  def warmup(self) -> None:
    frame = np.zeros(self.cam_h * self.stride, dtype=np.uint8)
    self.run(frame, np.zeros(3, dtype=np.float32), np.eye(3, dtype=np.float32))
