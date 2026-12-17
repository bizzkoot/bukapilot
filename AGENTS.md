# KommuAssist 2 (KA2) — Custom Build & Safety Guide (`release_2`)

This workspace tracks `kommuai/bukapilot` (`release_2` branch, `10.1.1-release`) for a **KommuAssist 2 (KA2)** device (Rockchip RK3588, Linux ARM64 / AGNOS).

> See also [AGENT.md](AGENT.md) for the repo's built-in KA2 runtime architecture map.

---

## 1. Key Facts About This Repo & Target Hardware

* **Target architecture:** Linux `aarch64` (ARM64) on RK3588, running AGNOS (`AGNOS_VERSION="12.0.1"` in `launch_env.sh`), detected at runtime by the presence of `/KA2`.
* **Development machine:** macOS (cannot natively produce Linux ARM64 binaries).
* **The `prebuilt` marker file:** The `release_2` branch includes an empty `prebuilt` file at the repo root. In `launch_chffrplus.sh`:
  ```bash
  if [ ! -f $DIR/prebuilt ]; then
    ./build.py
  fi
  ```
  * **Python-only edits:** Take effect on restart without recompiling.
  * **C/C++, Cython, or `cereal` schema edits:** You **must** delete `prebuilt` (or run `scons` / `./system/manager/build.py`) so compiled binaries are rebuilt.

---

## 2. The 3 Build & Deployment Options (From a MacBook)

### Option 1: Edit on MacBook, Compile on KA2 (Recommended)
Use your MacBook solely as the editor, and let the KA2 compile natively on-device.

1. Make your edits on your MacBook and commit to your own fork/branch (or sync via `rsync` over SSH/Wi-Fi to `/data/openpilot` on the KA2).
2. If you only edited `.py` files, restart the openpilot/kommu service (`sudo systemctl restart kommu` or reboot).
3. If you edited C/C++, Cython, or `cereal` files:
   * Remove `/data/openpilot/prebuilt` on the KA2 (or in your branch).
   * Reboot or run `cd /data/openpilot/system/manager && ./build.py` over SSH.
   * `build.py` runs `scons --minimal` and caches build artifacts in `/data/scons_cache`.
* **Pros:** Zero cross-compilation issues; binaries are guaranteed to match KA2's exact glibc, Python, and kernel/hardware headers.
* **Cons:** First full on-device build takes several minutes (subsequent incremental builds are fast).

### Option 2: Build on MacBook via `linux/arm64` Docker
If you want to compile on an Apple Silicon MacBook using Docker Desktop / OrbStack (`--platform linux/arm64`):

* **Important caveat:** `Dockerfile.openpilot_base` currently installs x86_64 Intel OpenCL packages (`x64/libintelocl.so`), so it **cannot** be built as-is for `linux/arm64` without modifying or skipping those x86_64 steps.
* **ABI risk:** Any container used for cross-building must match KA2's AGNOS `12.0.1` OS libraries (glibc, Python version, shared libs); otherwise binaries may fail to load on KA2 with `GLIBC_... not found` or segfaults.
* **Recommendation:** Prefer Option 1 for on-device binaries, and use Docker/macOS only for unit tests, linting, or simulation/replay tools.

### Option 3: Build in the Cloud with GitHub Actions
If you fork `kommuai/bukapilot` on GitHub:

* Configure a GitHub Actions workflow on an ARM64 runner (or matching ARM64 container) to run `scons` and push the compiled output + `prebuilt` marker to a dedicated branch on your fork.
* Your KA2 can then `git pull` that branch with zero compilation on-device or on your MacBook.

---

## 3. Critical Checks to Prevent Bricking or Crashing KA2

### A. Never Break the Boot / Recovery Chain (Anti-Brick)
1. **Do not modify system-level boot/OS files carelessly:**
   * Keep `/data/continue.sh`, `/usr/kommu/kommu.sh`, `kommu.service`, and `kommu-usb-recovery.service` intact.
   * `kommu-usb-recovery.service` is your USB recovery lifeline (`RNDIS+ACM` + loader trigger)—never disable or alter it.
2. **Do not touch AGNOS updater manifests unless intentional:**
   * `launch_chffrplus.sh` checks `/VERSION` against `AGNOS_VERSION` (`12.0.1`) and runs `system/hardware/ka2/agnos.py` + `agnos.json` (which can erase `/data/rootfs_overlay` and trigger a reboot). Keep `AGNOS_VERSION` and `system/hardware/ka2/agnos.*` untouched unless you are intentionally updating AGNOS.
3. **Keep a working fallback:**
   * Always keep a clean `release_2` branch/backup (e.g., `git branch backup-release_2` or a copy before major edits) and ensure SSH access works over Wi-Fi or USB (`kommu-usb-recovery.service`) **before** deploying experimental changes.
   * If `manager.py` or `build.py` crashes on boot, `launch_chffrplus.sh` enters `while true; do sleep 1; done`—you can still SSH in, `git checkout release_2` / `git reset --hard`, and reboot.

### B. Avoid Runtime & Process Crashes
1. **Sync `prebuilt` with code changes:**
   * If you change `cereal/` schemas (`.capnp`), C/C++ code, or Cython `.pyx` files **without** removing `prebuilt`, Python processes will mismatch the stale compiled `.so`/binaries and crash on startup.
2. **Test Python syntax & imports before deploying:**
   * Run `python3 -m py_compile <changed_files>` (or `pytest` / `ruff` locally) before pushing to KA2 so a typo doesn't crash `manager.py` or a daemon on boot.
3. **Respect `process_config.py` and `/KA2` gating:**
   * KA2-specific daemons (such as `system.hardware.ka2.status_led.indicatord`) and hardware hooks (`system/hardware/ka2/hardware.py`) are gated by `/KA2`. Do not assume comma 3/3X (`/TICI`) paths or hardware APIs exist on KA2.
4. **Watch disk space & `scons` cache:**
   * Building on-device uses `/data/scons_cache` (capped at `2e9` bytes / 2 GB in `system/manager/build.py`). Ensure `/data` has sufficient free space before removing `prebuilt` and triggering an on-device build.
5. **Respect `safe_staging` / `.overlay_init`:**
   * `launch_chffrplus.sh` skips overlay updates if `.git` has files newer than `.overlay_init`. When developing locally on `/data/openpilot`, avoid mixing manual edits with automatic overlay updates.

### C. Vehicle & Driving Safety (Mandatory Before Driving)
* **Never modify `panda/` safety code or `opendbc_repo/` CAN/safety limits** without running the `panda` safety tests and verifying on a bench/stationary test first.
* **Test off-road first:** After deploying any change to KA2, boot the device off-road (or parked), verify `manager.py` starts all expected processes cleanly with no crash loops in `/data/log` or `tmux`, and check that UI/controls/CAN communication behave normally before driving.

---

## 4. Physical Device History Tracking (`HISTORY.md`)

* **`HISTORY.md`** at the repo root is our local-only device log (excluded from Git via `.git/info/exclude`, never committed to `origin` or `upstream`).
* **Mandatory agent rule:** Whenever any action is performed on the **physical KA2 device** based on user interaction (e.g., OTA/app updates, `git pull`/branch switches, file syncs/deployments, `prebuilt` removal/rebuilds, OS/param/service changes), you **must** update `HISTORY.md` with a new timeline entry containing:
  1. Timestamp (with timezone) and short summary of the action
  2. Branch, software version, OS version (`/VERSION`), and git commit (before → after)
  3. Exact revert steps (e.g., commit hash, backup file, or command) so the device can be rolled back cleanly.

---

## 5. Verified Physical KA2 Specifications (Inspected via SSH)

* **SSH Access:** `ssh ka2` (`kommu@192.168.1.191`, hostname `kommu-1161057613bfdeb8`, `ed25519` key auth via `~/.ssh/config`)
  * **Passwordless `sudo`:** Enabled for `kommu` (restart service without rebooting via `ssh ka2 "sudo systemctl restart kommu"`).
  * **Safe bench power-off:** When a physical KA2 bench/SSH task is completed (not after every intermediate step), offer to run `ssh ka2 "sudo poweroff"` so the user can unplug USB-C power safely without risking filesystem corruption.
  * **Network interfaces:** `wlan0` (`192.168.1.191/24`), `usb0` (`192.168.55.1/24` USB recovery gadget).
* **Vehicle:** **Perodua Alza 2022-26** (`PERODUA_ALZA`, `dnga` platform — `opendbc_repo/opendbc/car/dnga/` & `opendbc_repo/opendbc/safety/modes/dnga.h`)
  * **Baseline toggles (`/data/params/d/`):** `OpenpilotEnabledToggle=1`, `ExperimentalMode=0`, `LongitudinalPersonality=0`, `DisengageOnAccelerator=0`, `IsLdwEnabled=1`.
  * **Longitudinal `danger_override` note (`10.1.2` / `pre_release_2`):** `selfdrive/controls/lib/longitudinal_planner.py` sets `DANGER_DECEL_VEGO_V = [-0.0, -0.0]` (disabling the extra closing-speed braking floor; `10.1.1` used `[-1.0, -1.2]` with `DANGER_VREL_ON_MPS = 4.5`, `DANGER_VREL_OFF_MPS = 3.5`). If braking feels too late when approaching slower/stopped traffic on the vision-only Alza, restore `DANGER_DECEL_VEGO_V = [-1.0, -1.2]` (Python-only edit; restart `kommu` to apply).
* **Hardware / Board:** `Firefly AIO-3588Q HDMI(Linux)` (RK3588, `aarch64`), `/KA2` marker present
* **Kernel:** `Linux 5.10.198 #27 SMP` (`aarch64`)
* **CPU & Memory:** `5` online cores (`nproc`), **3.6 GiB RAM**, **0B swap**
  * *Build note:* With 3.6 GiB RAM and no swap, heavy C++/Cython builds can hit memory limits; `system/manager/build.py` automatically retries `nproc -> nproc/2 -> 1` if needed.
* **Storage:**
  * **Internal eMMC (`mmcblk0`, `29.1G`):** A/B `10G` OS slots (`mmcblk0p10` `/root-ro`, `mmcblk0p11` inactive), `8.4G` `/data` (`mmcblk0p12`, ~`6.4G` available); `/` uses `overlayroot`.
  * **microSD (`mmcblk1p1`, `57.9G` `ext4`):** Mounted at `/data/media` (driving logs/video go here, keeping `/data` free).
* **OS & Toolchain ABI (for matching Docker/CI builds):**
  * **AGNOS (`/VERSION`):** `12.0.1` (Ubuntu 24.04 base)
  * **glibc:** `2.39` (`Ubuntu GLIBC 2.39-0ubuntu8.9`)
  * **Python:** `3.12.3`
  * **GCC:** `13.3.0` (`Ubuntu 13.3.0-6ubuntu2~24.04.1`)
  * **Package runner:** `/usr/bin/uv`
* **Active Systemd Services:** `kommu` (`active`), `kommu-usb-recovery` (`active`), `/data/continue.sh` present.
