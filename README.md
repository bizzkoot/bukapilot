<div align="center">
  <h1>bukapilot (Custom KA2 Fork)</h1>
  <p>Custom community fork of <strong><code>kommuai/bukapilot</code></strong> for <strong>KommuAssist 2 (KA2)</strong> (Rockchip RK3588, AGNOS <code>12.0.1</code>), tuned primarily for <strong>DNGA / Perodua Alza (2022–26)</strong>.</p>
  <p>
    <a href="https://github.com/kommuai/bukapilot">Upstream (<code>kommuai/bukapilot</code>)</a>
    <span> · </span>
    <a href="https://github.com/commaai/openpilot">openpilot</a>
    <span> · </span>
    <a href="AGENTS.md">Build &amp; Safety Guide (<code>AGENTS.md</code>)</a>
    <span> · </span>
    <a href="LICENSE">MIT License</a>
  </p>
</div>

> **Credits & Acknowledgements:** Huge thanks to **comma.ai** for `openpilot` and the **Kommu** team for KommuAssist 2 hardware, `bukapilot` firmware, and the official KommuAI companion app. This repository is an independent community fork — **not** an official Kommu product.

---

## Companion App Compatibility (`kommuai-app`)

This fork is designed to pair with the open-source Android companion app **[`kommuai-app`](https://github.com/bizzkoot/kommuai-app)** (Kotlin + Jetpack Compose + Material 3) over KA2's BLE Nordic UART + MessagePack bridge (`openpilot/selfdrive/appbridged/`).

* **Upstream firmware** (`kommuai/bukapilot`) works out of the box with `kommuai-app` for core features (BLE connect, Drive HUD, free Malaysia OSM navigation, local phone-GPS trip logging, SD card dashcam streaming).
* **This custom fork** (`bizzkoot/bukapilot`) exposes additional controls and BLE features (`CornerLookahead`, `DngaSteerDeltaUp`, local BLE `driveLogReq` summaries, parked update mode, and lightweight nav cues). `kommuai-app` auto-detects these keys over `CHANNEL_SETTINGS` and greys them out with a hint when connected to upstream firmware.
* **CEM toggles removed on this branch** — openpilot 1.0 "Autospeed" always runs the vision/e2e speed logic (curve slowing, stops, traffic-aware speed), so legacy `CemModelStop` / `CemLowSpeed` settings are ignored and no longer advertised over `CHANNEL_SETTINGS`.

---

## Branches

| Branch | Base | Status / Notes |
| --- | --- | --- |
| `op10_pre_release_2` | `upstream/bumpbump` (openpilot 1.0 integration) | **Active custom branch** — openpilot 1.0 layout (`openpilot/` package + pinned submodules) with all DNGA/Alza, nav, BLE, updater, lateral-tune, and power-management additions below. |
| `pre_release_2` | `upstream/pre_release_2` (`v10.1.2`) | Previous custom branch on the pre-openpilot-1.0 layout. |
| `release_2` | `upstream/release_2` (`v10.1.1`) | Stable baseline branch. |

---

## Custom features on `op10_pre_release_2`

Summary of custom features ported on top of `kommuai/bukapilot:upstream/bumpbump` (openpilot 1.0.1):

### 1. App Bridge, BLE & Dashcam (`openpilot/selfdrive/appbridged/`)
* **Hotspot keep-warm across clip switches** (`c78b54c48`) — keeps KA2's Wi-Fi hotspot active when switching dashcam MP4 clips in `kommuai-app`.
* **Lightweight navigation cues** (`a8b2c4522`) — streams compact maneuver cues over BLE for the Drive HUD banner.
* **BLE drive log summaries & device-GPS nav fallback** (`c1b5c4816`) — adds `driveLogReq` / `driveLogResp` `qlog` summary sync over BLE and falls back to device GPS when needed.
* **Updater remote & commit visibility** (`f8beb2160`, `7fa8526f7`) — allows `kommuai-app` to query the available commit on the target branch and repoint the updater `origin` remote.

### 2. Lateral Control & DNGA Tuning (`openpilot/common/ka2_lat_tune.py`, `opendbc_repo/opendbc/car/dnga/`)
* **Lateral feedforward clipping** (`01a6c7cb1`) — clips DNGA lateral feedforward in `openpilot/selfdrive/controls/lib/latcontrol_pid.py` to the normalized torque range.
* **`CornerLookahead` & `DngaSteerDeltaUp` parameters** (`548cd287f`, `206f23be0`, `6498aba15`) — registers both keys in `openpilot/common/params_keys.h`, clamps safe ranges, persists them in `ka2_lat_tune.json`, applies corner lookahead in `openpilot/selfdrive/modeld/modeld.py`, and overrides DNGA `STEER_DELTA_UP` in `opendbc_repo/opendbc/car/dnga/carcontroller.py`.

### 3. Longitudinal / CEM Toggles
* **Removed on openpilot 1.0** — the old `CemModelStop` / `CemLowSpeed` conditional-experimental-mode toggles are obsolete because openpilot 1.0 Autospeed always includes model stopping, curve slowing, and traffic-aware speed. Legacy settings from older app builds are safely ignored.

### 4. Navigation (`openpilot/selfdrive/nav/`)
* **Keep desire safety gating & cooldown** (`caf49f940`) — stricter blinker/blindspot/standstill gating, single-lane keepRight block, and keep-desire cooldown in `openpilot/selfdrive/nav/nav_desire.py`.
* **Device-GPS nav fallback** (`c1b5c4816`) — falls back to KA2 GPS when the phone match goes quiet, with policy/tests in `openpilot/selfdrive/nav/navigationd_policy.py`.

### 5. Parked Update Mode & Power Management (`openpilot/common/ka2_update_mode.py`, `openpilot/system/`)
* **Parked update mode** (`42cdfa6b0`) — adds standstill and TTL guards for safe updates while parked (`openpilot/system/manager/manager.py` forces offroad while active).
* **KA2 offroad shutdown tuning** (`9d8a41392`) — adjusts `openpilot/system/hardware/power_monitoring.py` / `hardwared.py` to a **12.2V** battery cutoff, **5-minute** timeout, and holds shutdown during active SSH sessions or uploads.

### 6. Device Documentation
* Local `AGENTS.md` keeps the KA2 build, safety, hardware, and Perodua Alza tuning notes (not tracked in Git).

> **Note:** openpilot 1.0 moved the core Python package under `openpilot/` and tracks `msgq_repo`, `opendbc_repo`, `panda`, `rednose_repo`, `teleoprtc_repo`, and `tinygrad_repo` as pinned submodules. Native/Cython artifacts are compiled on-device for `aarch64` AGNOS `12.0.1`.

---

## Building & Deploying on KA2

See **[`AGENTS.md`](AGENTS.md)** for full hardware specs, safety rules, and recovery procedures.

* **Python-only changes:** Sync to `/data/openpilot` on KA2 and restart the service (`sudo systemctl restart kommu`).
* **C/C++, Cython, or `cereal` changes:** Remove `/data/openpilot/prebuilt` and run `cd /data/openpilot/system/manager && ./build.py` (or reboot) to recompile natively on the KA2.
* **Safety:** Never modify `panda/` safety code or `opendbc_repo/` CAN limits without running safety tests and bench-testing first.

---

<details>
<summary><b>MIT License &amp; Disclaimer</b></summary>

openpilot and bukapilot are released under the [MIT License](LICENSE). Some parts of the software are released under other licenses as specified.

**THIS IS ALPHA QUALITY SOFTWARE FOR RESEARCH PURPOSES ONLY. THIS IS NOT A PRODUCT.
YOU ARE RESPONSIBLE FOR COMPLYING WITH LOCAL LAWS AND REGULATIONS.
NO WARRANTY EXPRESSED OR IMPLIED.**
</details>
