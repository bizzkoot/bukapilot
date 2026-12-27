#!/usr/bin/env python3
"""Convert the prepared KA2 openpilot 1.0 driving ONNX graph to an RKNN model.

Run with rknn-toolkit2 (tested 2.5.0 on aarch64/Ubuntu, all CPUs online, onnxruntime <1.22).
The resulting file is compressed with gzip for git distribution; ka2_driving.py decompresses it.
"""
import subprocess
import sys
from pathlib import Path

from rknn.api import RKNN


def main() -> None:
  if len(sys.argv) != 3:
    raise SystemExit(f"usage: {sys.argv[0]} <prepared.onnx> <out.rknn.gz>")
  onnx_path, out_gz = Path(sys.argv[1]), Path(sys.argv[2])
  rknn = RKNN(verbose=False)
  assert rknn.config(mean_values=None, std_values=None, target_platform="rk3588",
                     optimization_level=3, enable_flash_attention=True) == 0
  assert rknn.load_onnx(model=str(onnx_path)) == 0
  assert rknn.build(do_quantization=False) == 0
  rknn_path = out_gz.with_suffix("")
  assert rknn.export_rknn(str(rknn_path)) == 0
  with open(out_gz, "wb") as f:
    subprocess.run(["gzip", "-1", "-c", str(rknn_path)], stdout=f, check=True)
  rknn_path.unlink()
  print(f"wrote {out_gz}")


if __name__ == "__main__":
  main()
