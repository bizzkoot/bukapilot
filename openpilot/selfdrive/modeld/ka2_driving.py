"""RKNN NPU runner for the KA2 openpilot 1.0 driving model."""
import ctypes as ct
import gzip
from pathlib import Path

import numpy as np


def _load_model_bytes(path: Path) -> bytes:
  if path.suffix == ".gz":
    return gzip.decompress(path.read_bytes())
  if path.suffix == ".zst":
    import zstandard
    return zstandard.ZstdDecompressor().decompress(path.read_bytes())
  return path.read_bytes()


class DrivingRKNN:
  def __init__(self, path: Path, core_mask: int = 4):
    self.lib = ct.CDLL(str(Path(__file__).with_name('libka2_driving.so')))
    self.lib.drv_open_buf.argtypes = [ct.c_char_p, ct.c_uint32, ct.c_int, ct.POINTER(ct.c_int)]
    self.lib.drv_open_buf.restype = ct.c_void_p
    self.lib.drv_close.argtypes = [ct.c_void_p]
    self.lib.drv_close.restype = None
    self.lib.drv_reset_state.argtypes = [ct.c_void_p]
    self.lib.drv_reset_state.restype = None
    self.lib.drv_run.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_void_p]
    self.lib.drv_run.restype = ct.c_int
    self.lib.drv_outputs.argtypes = [ct.c_void_p]
    self.lib.drv_outputs.restype = ct.c_void_p

    rc = ct.c_int(0)
    data = _load_model_bytes(Path(path))
    self.ctx = self.lib.drv_open_buf(ct.c_char_p(data), len(data), core_mask, ct.byref(rc))
    if not self.ctx or rc.value:
      raise RuntimeError(f"driving RKNN init failed ({rc.value})")

  def __del__(self):
    if getattr(self, 'ctx', None):
      self.lib.drv_close(self.ctx)
      self.ctx = None

  def reset_state(self) -> None:
    self.lib.drv_reset_state(self.ctx)

  def run(self, new_img: np.ndarray, desire: np.ndarray,
          traffic_convention: np.ndarray, action_t: np.ndarray) -> np.ndarray:
    if not new_img.flags.c_contiguous or new_img.dtype != np.uint8:
      raise ValueError("new_img must be contiguous uint8")
    for arr in (desire, traffic_convention, action_t):
      if not arr.flags.c_contiguous or arr.dtype != np.float16:
        raise ValueError("driving RKNN inputs must be contiguous float16")
    rc = self.lib.drv_run(self.ctx, new_img.ctypes.data, desire.ctypes.data,
                          traffic_convention.ctypes.data, action_t.ctypes.data)
    if rc:
      raise RuntimeError(f"driving RKNN inference failed ({rc})")
    ptr = self.lib.drv_outputs(self.ctx)
    arr = (ct.c_uint16 * 2580).from_address(ptr)
    out = np.ctypeslib.as_array(arr).view(np.float16)
    return out.astype(np.float32)
