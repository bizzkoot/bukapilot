# KA2 `DrivePathOffset` / `KA2_MODEL_X_OFFSET_PIX` deep dive (openpilot 1.0)

Read-only investigation (no runtime code changed) of why the pre-1.0 KA2 camera-warp offset is absent from `upstream/bumpbump` and whether it should be restored.

## History

- `6e57264ce` (2026-04-13, "Camera crop offset hack for calibration") added `get_warp_matrix(..., x_offset_pix=...)` and `KA2_MODEL_X_OFFSET_PIX = -30.0` in pre-1.0 `modeld`. The commit itself calls it a "hack" for camera crop offset.
- `9f2de6e32` (2026-06-22, "Add DrivePathOffset path skew for KA2 modeld.") layered user `DrivePathOffset` on top:
  - positive metres → more negative warp `x_offset_pix` (right hug),
  - `apply_parallel_output_shift` shifts the published plan/lane lines.
- `582c5dde0` (2026-10-13, "Add back pathskewoffset") restored only the appbridge `DrivePathOffset` allowlist after a snapshot overwrite — this feature had already been dropped/restored once.
- All pre-1.0 Kommu branches (`pre_release_2`, `camera`, `2026-dec-nav`, `new_camera_pipeline`, `staging`) kept both the `-30 px` warp baseline and `DrivePathOffset`.
- `6a495d800` ("Merge upstream openpilot master into KA2 baseline") adopted upstream 1.0's `openpilot/selfdrive/modeld/modeld.py` wholesale. `openpilot/common/params_keys.h`, `openpilot/common/transformations/model.py` (`x_offset_pix`), and appbridge `DrivePathOffset` all survived, but the modeld caller did not.
- **No commit documents an intentional removal**; it looks like a merge drop. Later 1.0 Kommu modeld work (`bb695d3a2`) did not restore the caller.
- Branch `267982446` restored the `-30` baseline and `DrivePathOffset` on `op10_pre_release_2`.

## Why restoring `-30` is risky (verified findings)

1. **Calibration feedback loop:** `calibrationd.py` estimates yaw from model pose translation (`observed_rpy[2] = atan2(trans[1], trans[0])`) and publishes `extrinsicsCalibration`, which modeld feeds back into `get_warp_matrix`. A constant `-30 px` warp offset is approximately a camera yaw pan (`atan(30/910) ≈ 1.89°` for main `medmodel_fl`; `atan(30/455) ≈ 3.78°` for extra `sbigmodel_fl`), so calibrationd can absorb it into a biased `rpyCalib` yaw instead of being a free lane trim.
2. **Inconsistent between model inputs:** the same pixel constant produces ~1.89° on the main warp and ~3.78° on the extra warp because the two model frames use different `fl` (`910` vs `455`). `DrivePathOffset` scales pixels by `fl`, so it is angularly consistent; the `-30` constant is not.
3. **Crop math does not support `-30`:** KA2 camerad publishes 1920×1200 NV12 (`rk.cc`) while `DEVICE_CAMERAS[("ka2","ox03c10")]` uses `_ar_ox_config` 1928×1208 intrinsics. That principal-point mismatch is 4 source px (~1.4 medmodel px), not 30 px. The value looks like an empirical old-model/mount trim, not a crop fix.
4. **Lane-line shift bug:** `apply_parallel_output_shift` does `lane_lines[...,1] += delta`, but `fill_model_msg.py` maps lane-line `[...,0] → y` (lateral) and `[...,1] → z` (height). The lane-line shift currently moves height, not lateral position. The plan-y shift is correct but only affects published path/UI; steering uses `modelV2.action.desiredCurvature` computed from plan orientation/rate, so the warp pan is what actually steers.
5. **Unrelated base-only issue:** `openpilot/system/camerad/sensors/ox03c10.cc:3-8` contains literal merge-conflict markers (non-KA2 build path only; inherited from `upstream/bumpbump`).

## Recommendation

- **Do not restore `KA2_MODEL_X_OFFSET_PIX = -30.0` as a default baseline** without an on-device A/B test; setting it to `0.0` keeps the plumbing and avoids poisoning calibrationd yaw.
- Keep the explicit user **`DrivePathOffset`** knob (default `0.0`) as the only intentional hug trim, and validate it on a straight road.
- Fix `apply_parallel_output_shift` lane-line axis (`[...,0]`, not `[...,1]`) if the published lane-line shift is kept; optionally treat it as UI-only since the warp pan controls steering.
- Longer term, correct KA2 `DEVICE_CAMERAS` intrinsics for 1920×1200 output instead of using a pixel hack.
- Validate on device by logging `extrinsicsCalibration.rpyCalib[2]` and straight-road lane-centering with offset 0 vs -30 before trusting any restoration.

## Sources checked

- `openpilot/selfdrive/locationd/calibrationd.py` yaw estimation + `extrinsicsCalibration` publish
- `openpilot/selfdrive/modeld/modeld.py` warp build / param refresh / output shift
- `openpilot/common/transformations/model.py`, `openpilot/common/transformations/camera.py`
- `openpilot/system/camerad/camera/rk.cc`, `openpilot/system/camerad/isp/camera_backend.cc`
- `openpilot/selfdrive/modeld/fill_model_msg.py`, `openpilot/selfdrive/controls/controlsd.py`
- `upstream/pre_release_2`, `upstream/camera`, `upstream/2026-dec-nav`, `upstream/new_camera_pipeline`, `upstream/*` history

## Applied changes (next test firmware)

- `KA2_MODEL_X_OFFSET_PIX = 0.0` (old `-30` hack disabled by default; warp plumbing kept for A/B).
- `apply_parallel_output_shift` now shifts lane-line lateral y (`[...,0]`), not height z.
- modeld logs a ~10 s `modeld offset_diag` snapshot with `drive_path_offset_m`, `baseline_pix`,
  `warp_main_pix`, `warp_extra_pix`, `calib_yaw_deg`/`pitch`/`roll`, `calib_status`, `calib_perc`,
  `main_wide`, and `extra`.

## Logs to collect after the test drive

- Swaglog: `/data/log/swaglog.*` (grep `offset_diag` / `modeld DrivePathOffset`).
- Latest route segment(s): `/data/media/0/realdata/<timestamp>--*/qlog.zst` and `rlog.zst`
  (contain `extrinsicsCalibration.rpyCalib`, `modelV2.action.desiredCurvature`, `modelV2.position`,
  lane lines, and `controlsState`/`carState` for lane-centering analysis).
- Note which `DrivePathOffset` values were used and for roughly how long, and whether the road was straight.
