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

This fork is designed to pair with the open-source Android companion app **[`kommuai-app`](https://github.com/bizzkoot/kommuai-app)** (Kotlin + Jetpack Compose + Material 3) over KA2's BLE Nordic UART + MessagePack bridge (`selfdrive/appbridged/`).

* **Upstream firmware** (`kommuai/bukapilot`) works out of the box with `kommuai-app` for core features (BLE connect, Drive HUD, free Malaysia OSM navigation, local phone-GPS trip logging, SD card dashcam streaming).
* **This custom fork** (`bizzkoot/bukapilot`) exposes additional controls and BLE features (`CemModelStop`, `CemLowSpeed`, `CornerLookahead`, `DngaSteerDeltaUp`, local BLE `driveLogReq` summaries, parked update mode, and lightweight nav cues). `kommuai-app` auto-detects these keys over `CHANNEL_SETTINGS` and greys them out with a hint when connected to upstream firmware.

---

## Branches

| Branch | Base | Status / Notes |
| --- | --- | --- |
| `pre_release_2` | `upstream/pre_release_2` (`v10.1.2`) | **Active custom branch** — includes all DNGA/Alza, CEM, nav, BLE, updater, and power-management additions listed below. |
| `release_2` | `upstream/release_2` (`v10.1.1`) | Stable baseline branch. |

---

## Diff vs. Upstream (`pre_release_2` vs. `upstream/pre_release_2`)

Summary of custom commits on `bizzkoot/bukapilot:pre_release_2` compared to `kommuai/bukapilot:pre_release_2`:

### 1. App Bridge, BLE & Dashcam (`selfdrive/appbridged/`)
* **Hotspot keep-warm across clip switches** (`c78b54c48`) — keeps KA2's Wi-Fi hotspot active when switching dashcam MP4 clips in `kommuai-app`.
* **Lightweight navigation cues** (`a8b2c4522`) — streams compact maneuver cues over BLE for the Drive HUD banner.
* **BLE drive log summaries & device-GPS nav fallback** (`c1b5c4816`) — adds `driveLogReq` / `driveLogResp` `qlog` summary sync over BLE and falls back to device GPS when needed.
* **Updater remote & commit visibility** (`f8beb2160`, `7fa8526f7`) — allows `kommuai-app` to query the available commit on the target branch and repoint the updater `origin` remote.

### 2. Lateral Control & DNGA Tuning (`common/ka2_lat_tune.py`, `opendbc_repo/opendbc/car/dnga/`)
* **Lateral feedforward clipping** (`01a6c7cb1`) — clips DNGA lateral feedforward in `carcontroller.py` to the normalized torque range.
* **`CornerLookahead` & `DngaSteerDeltaUp` parameters** (`548cd287f`, `206f23be0`, `6498aba15`) — registers both keys in `common/params_keys.h`, clamps safe ranges, and persists them in `ka2_lat_tune.json`.

### 3. Longitudinal / CEM Toggles (`selfdrive/modeld/`, `common/params_keys.h`)
* **Independent `CemModelStop` & `CemLowSpeed` toggles** (`a229baa97`) — lets you independently toggle model-based stop and low-speed behavior from the companion app.

### 4. Navigation (`selfdrive/nav/`)
* **Keep desire safety gating & cooldown** (`caf49f940`) — adds safety gating and cooldown logic to `nav_desire.py` / `navigationd.py` / `navigationd_policy.py` with tests in `navigationd_test.py`.

### 5. Parked Update Mode & Power Management (`common/ka2_update_mode.py`, `system/hardware/`)
* **Parked update mode** (`42cdfa6b0`) — adds standstill and TTL guards for safe updates while parked.
* **KA2 offroad shutdown tuning** (`9d8a41392`) — adjusts `power_monitoring.py` / `hardwared.py` to a **12.2V** battery cutoff, **5-minute** timeout, and holds shutdown during active SSH sessions or uploads.

### 6. Device Documentation (`AGENTS.md`)
* Adds KA2 build, safety, and hardware reference notes (`f5b21c13f`), safe bench power-off rule (`e2f133946`), and the `10.1.2` `danger_override` braking note for Perodua Alza (`cf070e2e2`).

> **Note:** Native C/C++/Cython artifacts (`msgq_repo/`, `selfdrive/locationd/`, `selfdrive/modeld/`, `panda/board/obj/`) are also compiled on-device for `aarch64` AGNOS `12.0.1` alongside the `prebuilt` marker.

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
