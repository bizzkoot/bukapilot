<div align="center">
  <h1>bukapilot — openpilot 1.0 (<code>op10</code>) for KommuAssist 2 (KA2)</h1>
  <p><strong>Branch: <code>op10_pre_release_2_release</code> (KA2 Device / Prebuilt Release Branch)</strong></p>
  <p>Community fork of <strong><code>kommuai/bukapilot</code></strong> bringing <strong>openpilot 1.0</strong> to <strong>KommuAssist 2 (KA2)</strong> (Rockchip RK3588, AGNOS <code>12.0.1</code>), developed and tested primarily on <strong>DNGA / Perodua Alza (2022–26)</strong>.</p>
  <p>
    <a href="https://github.com/kommuai/bukapilot">Upstream (<code>kommuai/bukapilot</code>)</a>
    <span> · </span>
    <a href="https://github.com/commaai/openpilot">openpilot</a>
    <span> · </span>
    <a href="https://github.com/bizzkoot/kommuai-app">Companion App (<code>kommuai-app</code>)</a>
    <span> · </span>
    <a href="LICENSE">MIT License</a>
  </p>
</div>

> **Disclaimer:** Independent community fork — **not** an official Kommu product. Alpha-quality research software; some features below are only bench-tested and still need on-road verification. Use at your own risk.

---

## Which `op10` Branch Should You Use?

This fork maintains **two** `op10` branches for different purposes:

| Branch | Purpose | Who Should Use It | Prebuilt Binaries? |
| --- | --- | --- | --- |
| **`op10_pre_release_2_release`** *(this branch)* | **KA2 Device / OTA Release** — flattened tree with compiled binaries, RKNN NPU model, and rebuilt Panda firmware (`1.0-release`). | **KA2 users** who want to install and experience openpilot 1.0 on their physical KA2 unit. | **Yes** (`prebuilt` included) |
| **`op10_pre_release_2`** | **Source / Development** — clean git history on the `openpilot/` layout with pinned submodules. | **Developers** reading commit history, editing code, or building from source. | **No** (requires on-device build) |

### Experiencing `op10` on Your KA2 (`op10_pre_release_2_release`)
* **Target this branch (`op10_pre_release_2_release`)** from `bizzkoot/bukapilot` in `kommuai-app` (or via SSH `git fetch origin op10_pre_release_2_release && git reset --hard origin/op10_pre_release_2_release` inside `/data/openpilot`).
* **Check free space first:** Ensure `/data` has **> 1.5 GB free** (`df -h /data`) before updating; an OTA update temporarily copies ~3.5 GB into `/data/safe_staging/finalized`.
* **Optional offline Malaysia/SG/BN speed-limit & stop-sign data:** Requires `/data/ka2_osm_my.bin` (7.8 MB, stored outside the git repo). Without it, OSM speed-limit and stop-sign features stay inactive.
* **Test parked/off-road first** after updating before driving.

---

## What We Added vs. Official KommuAI KA2 Firmware

Comparison against official `kommuai/bukapilot` KA2 firmware (`release_2` `v10.1.1` / `pre_release_2` `v10.1.2` / `upstream/bumpbump` openpilot 1.0 base):

| Area | Official KommuAI KA2 Firmware | This Fork (`op10_pre_release_2_release`) | Status & Honest Caveats |
| --- | --- | --- | --- |
| **openpilot Base & NPU Driving Model** | Official release is on `10.1.x`. Upstream `bumpbump` (op10) ships a split RKNN path (`3e7cd81d3`: `vision_fp16.rknn` + `policy_additive_mask.rknn`, C++ `librknn_runner.so`, CPU NV12 warp): ~54.8 ms/frame (**18.3 fps**, below the 20 Hz model rate) with tinygrad-level fidelity. | **Hybrid split RKNN**: upstream's split models + our GPU CL warp + NEON u8→fp16 vision packing (`rkr_set_u8`) → **44.9 ms/frame (22.2 fps)** — 2.9 ms faster than our old single-supercombo runner (`driving_supercombo.rknn.gz`, 47.8 ms) and ~100× closer to tinygrad (plan 0.017 vs 2.73, lead 0.10 vs 20.4, action 0.010 vs 1.45). `RKNN_DRIVING_SPLIT=0` forces the old single runner; `driving_tinygrad.pkl` kept as last-resort fallback. | **Bench-verified only (off-road).** In-car run of the hybrid modeld still pending. The old single runner had real numerical drift vs the 1.0 reference on plan/lead/action heads. |
| **Driver Monitoring (DM)** | Upstream `dmonitoring_fp16.rknn` (CPU warp + NPU): **36.2 ms** on a synthetic frame. | Keeps `dmonitoring_model.rknn` on NPU core 2 with the crop fast path: **57.0 ms**. | **Not adopted yet.** Upstream DM is ~21 ms faster, but no real cabin recordings exist on device so quality is unverified (synthetic output diff mean 0.008 / max 0.078). |
| **Speed Control ("Autospeed")** | `10.1.x` uses `ExperimentalMode` / `CemModelStop` / `CemLowSpeed` toggles. | openpilot 1.0 **Autospeed** always runs vision/e2e curve slowing, stops, and traffic-aware speed. Legacy CEM toggles are removed. Adds **lead-departing standstill resume** (`ka2_lead_depart_resume`). | **Autospeed works on-road**; lead-depart resume is unit/self-checked only (in-car check pending). |
| **MADS (Keep Steering on Pedal Press)** | Pressing brake disengages both steering and longitudinal (`pcmCruise`). | Optional **`MadsEnabled`** mode (vendored sunnypilot MADS Python state machine). Brake/gas pauses longitudinal while keeping steering active, then resumes on release. | **Experimental, Default OFF (`0`).** DNGA-only. Not wired to LKC lateral-only button yet; latest state-machine integration needs in-car verification. |
| **Navigation, Curve Alert & OSM Limits** | Phone Mapbox/OSM `NavRoadMatch` only; no offline speed-limit/stop-sign index or route curve alert. | Adds **device-GPS fallback**, **keep-desire safety gating**, **sharp-curve alert & speed ceiling** from route geometry, and offline **OSM Speed-Limit Controller (SLC)** + **Stop-Sign Stops** (default ON). | **Bench/unit-tested only — not yet verified on-road.** OSM index covers **MY/SG/BN only**; stop signs are sparse (1,000 nodes, needs active route); 0 speed-bump nodes in MY OSM. |
| **Standstill Driver Chimes** | No green-light or lead-departing chime. | Adds **Green Light** and **Lead Vehicle Moving** chimes (`GreenLightAlert`, `LeadDepartingAlert`, default ON) inferred from e2e `shouldStop` and `leadsV3` (4s cooldown). | **Unit-tested only — not yet verified on-road.** The 1.0 RKNN model has no traffic-light camera head; chimes infer from model stop state. |
| **Companion App BLE & Diagnostics** | Standard KommuAI BLE protocol. | Adds hotspot keep-warm across dashcam clip switches, BLE nav cues, BLE `driveLogReq` trip summaries, parked DNGA DTC reset, updater remote/commit query, live `diag` health, and `runStopAnalysis` / `readOsmState`. | **Core features work on upstream too**; fork-only toggles are auto-detected by [`kommuai-app`](https://github.com/bizzkoot/kommuai-app) and greyed out on official FW. |
| **Upstream Sync (2026-12-27)** | Upstream ships `es8388` audio auto-detect (`aca6888b9`), smarter KA2 status-LED states (`a75df0249`), camerad duplicate thumbnail removal (`4ccb12d54`), restored `casync` updater package (`3c641776e`), opendbc platform bumps, and **AGNOS 12.0.1 → 13** (`7d587247e`, rootfs 4.17 → 2.59 GB). | Took audio auto-detect, LED states, camerad cleanup, `casync` restore (dropped our import guard) and the opendbc bump; kept our DNGA safety/checksum work and **stayed on AGNOS 12.0.1**. | Deployed and rebuilt on KA2 (`DEV-ed21576f-DEBUG`), tests pass; no in-car check since. **Do not flash AGNOS 13** without an intentional backup/rollback plan — pulling `AGNOS_VERSION=13` triggers an automatic OS flash that erases `/data/rootfs_overlay`. |
| **DNGA / Perodua Alza Fixes & Tuning** | Upstream opendbc does not carry our DNGA CAN-checksum mapping or hardened `dnga.h`; fixed `STEER_DELTA_UP = 3`; `InitialCruiseSpeedKph` ignored on `pcmCruise`. Upstream's Dec 27 opendbc bump (`b906e914`) adds the Alza golden test route, Chery fingerprints, BYD distance personality, Proton control test. | Dec 27 merge took upstream's BYD/Chery/Proton/Geely/QVE platform code and tests, kept our `dbc.py` checksum mapping (`dnga_`/`proton_`/`chery_`/`perodua_qve_`), `dnga.h`, `test_dnga.py` and `steer_saturation_threshold`; honors `InitialCruiseSpeedKph` (30–140 kph); clips DNGA lateral feedforward; adds **`CornerLookahead`** (`0.0–0.3s`) & **`DngaSteerDeltaUp`** (`3–6`). | **Checksums & cruise init verified on-road.** On-device pytest `test_dnga/test_byd/test_chery/test_proton/test_perodua_qve/test_kommu_platforms`: 148 passed, 4 skipped, 306 subtests. Tuning knobs optional (`CornerLookahead` shifts action head ~2–4% per 0.1 s in replay). |
| **DNGA Panda Safety Hardening** | Upstream `dnga.h` allowed controls on every RX/init without enforcing CAN checksums, rolling counters, or pedal-override gating. | Enforces Toyota checksums + `ACC_BRAKE` rolling counter, drops `controls_allowed` on brake/gas press, and requires neutral `ACC_BRAKE` TX when disallowed. Rebuilt Panda FW **`DEV-ed21576f-DEBUG`**. | **148 safety/car tests pass on device** plus stored-route replay (24 465 RX frames, 0 checksum/counter failures), but **physical pedal bench check in the car is still pending**. Steering torque and accel/brake rate limits not yet added. |
| **OTA Updater, Storage & Power** | `updated.py` runs `git gc` (can fill 8.2 GB `/data` to 100%) and re-finalizes every 1.5 h; standard offroad shutdown. | Removes `git gc`, skips no-op fetches/finalizes, cleans `old_openpilot`, adds **120s boot auto-rollback**; **12.2V / 5-min** shutdown with SSH/upload hold; **Parked Update Mode** (30-min hold, 11.8V floor); `pandad` resets temp faults only. | **Storage fix & Parked Update Mode verified on KA2.** Auto-rollback tested in sandboxed shell only. `.git` is still ~3.1 GB, so real updates peak at ~7.2 GB on `/data`. |
---

## Companion App (`kommuai-app`)

To configure and use all of the forked features exposed over BLE, pair your KA2 with the open-source Android companion app:

* **Repository:** **[`github.com/bizzkoot/kommuai-app`](https://github.com/bizzkoot/kommuai-app)** (Native Kotlin + Jetpack Compose)
* **What it controls over BLE (`CHANNEL_SETTINGS` / `CHANNEL_VISUALISATION`):**
  * **Tuning & Experimental:** `CornerLookahead` (`0.0–0.3s`), `DngaSteerDeltaUp` (`3–6`), and experimental `MadsEnabled` (default OFF).
  * **Alerts & Speed Limits:** `GreenLightAlert`, `LeadDepartingAlert`, `SharpCurveAlert`, `SpeedLimitControllerEnabled`, `SpeedLimitOffsetKph` (`-15..+15`), and `StopSignStopsEnabled`.
  * **Device, Updates & Diagnostics:** **Parked Update Mode**, branch/remote switching (`bizzkoot/bukapilot`), BLE `driveLogReq` trip summaries, parked DNGA DTC reset (`0x7DF`), live Panda/modeld `diag` health, and `runStopAnalysis` / `readOsmState` self-tests.
* **Upstream compatibility:** `kommuai-app` also works with official `kommuai/bukapilot` firmware for core features (Drive HUD, OSM navigation, dashcam streaming) — fork-only toggles are auto-detected and greyed out when connected to stock firmware.

---

## All Branches Overview

| Branch | Base | Role |
| --- | --- | --- |
| **`op10_pre_release_2_release`** *(this branch)* | Flattened from `op10_pre_release_2` | **Active KA2 device branch** — prebuilt `1.0-release` for physical KA2 units & OTA. |
| `op10_pre_release_2` | `upstream/bumpbump` (openpilot 1.0) | **Active source branch** — clean commit history & submodules for developers. |
| `pre_release_2` | `upstream/pre_release_2` (`v10.1.2`) | Previous custom branch on the pre-1.0 layout. |
| `release_2` | `upstream/release_2` (`v10.1.1`) | Stable baseline branch. |

---

## Updating & Deploying on KA2

* **Python-only edits:** Sync to `/data/openpilot` and run `sudo systemctl restart kommu`.
* **C/C++, Cython, `cereal`, or Panda edits:** Remove `/data/openpilot/prebuilt` and run `cd /data/openpilot/system/manager && ./build.py` (or reboot) to compile natively on KA2 (`aarch64` AGNOS `12.0.1`).
* **Safety:** Never modify `panda/` safety code or `opendbc_repo/` CAN limits without running safety tests and bench-testing in the car first.

---

<details>
<summary><b>MIT License &amp; Disclaimer</b></summary>

openpilot and bukapilot are released under the [MIT License](LICENSE). Some parts of the software are released under other licenses as specified.

**THIS IS ALPHA QUALITY SOFTWARE FOR RESEARCH PURPOSES ONLY. THIS IS NOT A PRODUCT.
YOU ARE RESPONSIBLE FOR COMPLYING WITH LOCAL LAWS AND REGULATIONS.
NO WARRANTY EXPRESSED OR IMPLIED.**
</details>
