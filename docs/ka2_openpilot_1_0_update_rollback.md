# Updating KA2 to openpilot 1.0 (`op10_pre_release_2`) and reverting to `pre_release_2`

## Short answer

**Do not OTA-update the KA2 to the raw `op10_pre_release_2` dev branch as-is.** It is currently a
submodule/dev-layout branch, while the deployed `pre_release_2` is a vendored, prebuilt release branch.
Two things block a reliable OTA update:

1. **Submodule commits are not reachable from KA2.** `op10_pre_release_2` pins `opendbc_repo` at local
   commit `5371d3d`, but `git submodule update` fetches from `kommuai/opendbc`; `bizzkoot/opendbc` does
   not exist. The KA2 update would fail during `git submodule update` and stay safely on `pre_release_2`.
2. **No prebuilt release tree.** The dev branch has no tracked `prebuilt` marker or built aarch64
   binaries, and `launch_chffrplus.sh` runs `build.py` on every boot when `prebuilt` is absent. The
   updater's `git clean -xdff` also removes ignored build artifacts / `.venv`. A release branch should be
   produced with the release build flow (vendored files, no submodules, LFS models included, `prebuilt`
   + built artifacts committed) before OTA use.

`tools/release/build_release_ka2.sh` is still using pre-1.0 paths (`selfdrive/modeld/SConscript`,
`common/version.h`, `$SOURCE_DIR/release/release_files.py`) and needs updating for the openpilot 1.0
layout before it can create that release branch.

## Revert target status

- `origin/pre_release_2` exists on `bizzkoot/bukapilot` at `c9dc6986f` (same as local `pre_release_2`).
  **Do not force-push or delete it** — it is the rollback target.
- `pre_release_2` is vendored + prebuilt (tracked `prebuilt` + compiled artifacts), so once the device is
  back on that tree it boots without an on-device build.

## Updater fixes applied on `op10_pre_release_2`

`openpilot/system/updated/updated.py` now matches the old release updater for branch transitions:

- Added `get_submodule_paths()` / `clear_submodule_path_conflicts()` before `git submodule update`.
- `fetch_update()` now clears stale submodule-path dirs before cloning/updating submodules (same order
  as `pre_release_2`'s updater).
- `get_description()` falls back to `common/version.h` when evaluating a pre-1.0 checkout.
- `handle_agnos_update()` manifest fallback now handles the old KA2 path
  (`system/hardware/ka2/agnos.json`) as well as the old comma path.
  (Currently both branches use AGNOS `12.0.1`, so no AGNOS flash happens.)

Git checkout testing on this layout shows new(submodule) -> old(vendored) checkout works, but the release
branch path below is still strongly preferred because it removes submodule/LFS/build variables entirely.

## Recommended safe workflow

### A. Preferred: make a prebuilt release branch

1. Fix `tools/release/build_release_ka2.sh` paths for the openpilot 1.0 layout.
2. Build the release tree on KA2 (or matching ARM64 environment), with `prebuilt` and built artifacts
   committed, vendored submodule contents, LFS models included, and no `.gitmodules` in the release tree.
3. Push it to a new branch on `origin` (e.g. `op10_pre_release_2` release branch).
4. Update KA2 via companion app **Verify & Switch Branch** to the new branch.
5. Revert later by selecting `pre_release_2` in the app; both sides are vendored/prebuilt release trees,
   no submodule/LFS surprises.

### B. If testing the dev branch anyway

Before updating:

1. Back up params/calibration (CalibrationParams schema changed: old `liveCalibration` vs 1.0
   `extrinsicsCalibration`; reverting will otherwise reset calibration):
   ```bash
   ssh ka2 'sudo mkdir -p /data/media/0/backup && sudo tar -czf /data/media/0/backup/params_pre_op10.tgz -C /data/params d'
   ```
2. Check `/data` free space (`df -h /data`); `/data/safe_staging` needs room for overlay + finalized copy.
3. Push `op10_pre_release_2` and its submodule commits to remotes KA2 can fetch (or use a release branch).
4. Keep `pre_release_2` untouched at `origin`.

## Revert procedures

### App path (normal)

Once `op10_pre_release_2` is running with the patched updater: Device Settings → Software Updates/Branch →
select `pre_release_2` → Verify & Switch Branch → reboot when finalized. The updater fetches
`origin/pre_release_2`, checks it out, finalizes, and the launcher swaps on reboot.

### SSH fallback (if app/updater is broken)

Use this if the new branch does not bring up manager/appbridge:

```bash
ssh ka2
sudo systemctl stop kommu
cd /data/openpilot
git fetch origin pre_release_2
git checkout --force --no-recurse-submodules -B pre_release_2 FETCH_HEAD
git reset --hard
git clean -xdff
# verify old release tree is intact:
ls -l prebuilt system/manager/manager.py
# optional: restore pre-update params/calibration
sudo tar -xzf /data/media/0/backup/params_pre_op10.tgz -C /data/params/
sudo reboot
```

After reverting, restore the saved params/calibration backup or expect a fresh calibration drive.

## Notes

- A commit-bound calibration backup matters because openpilot 1.0 renamed/split the calibration message;
  going back without backup resets calibration (`liveCalibration` vs `extrinsicsCalibration`).
- `pre_release_2`'s `updated.py` already contains the vendored-dir → submodule cleanup helper, so the
  forward update from `pre_release_2` to a submodule branch was anticipated; the reverse fixes above are
  now on `op10_pre_release_2`.
- If the updater fails before finalizing, `pre_release_2` keeps booting; do not delete
  `/data/safe_staging/old_openpilot` manually during a swap.


## Live KA2 check (2026-12-24, no upgrade performed)

- Device: `kommu-1161057613bfdeb8`, AGNOS `12.0.1`, branch `pre_release_2` @ `c9dc6986f`, working tree clean.
- Created on-device backup: `/data/media/0/backup/pre_op10_pre_release_2_20261223/`
  (`params.tgz` incl. `CalibrationParams`, `boot_scripts.tgz`, `git-state.txt`, `pre_release_2.bundle` 199M).
- `origin` (`bizzkoot/bukapilot`) now exposes `op10_pre_release_2`; all six submodule commits are
  reachable from their configured remotes (verified by exact-SHA fetch).
- Disk: `/data` has only ~2.6G free because `/data/safe_staging/finalized` (~2.6G) is recreated by the
  updater; `/data/media` has ~5.9G free. Plan for this before any OTA/build.
- Toolchain: `/usr/local/venv/bin/scons` 4.11.1 and Python 3.12.3 exist in the kommu service PATH, but
  `/usr/local/venv` lacks `nanobind`, `eigen`, `jinja2` required by the openpilot 1.0 build. The raw dev
  branch still needs `tools/ka2_setup_build_venv.sh` (`uv`) or, preferably, a prebuilt release branch.
- Keep `UpdaterTargetBranch=pre_release_2`; do not modify the `pre_release_2` remote branch.
