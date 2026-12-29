# KA2 AGNOS 13 — rollback to AGNOS 12.0.1

`op10_upstream` carries `AGNOS_VERSION="13"` (`launch_env.sh`), so the first boot
on a KA2 running AGNOS `12.0.1` offers/flashes AGNOS 13 into the inactive A/B slot.

## Why it is reversible

- The AGNOS updater only writes the **inactive** slot
  (`openpilot/common/hardware/ka2/agnos.py`: `get_partition_path` resolves to
  `<part>_b`, and `_assert_safe_target_path` refuses to write the mounted root).
  The running `12.0.1` image stays on the other slot.
- `/data` is a separate partition (`/dev/mmcblk0p12`): `/data/openpilot`,
  `/data/params`, `/data/media` (SD) and `/data/etc` (NetworkManager Wi-Fi, SSH)
  are untouched by an AGNOS flash.
- The swap is `/boot/abctl set-active <suffix>` plus
  `bash /usr/kommu/rename_labels.sh <slot_number>` — no data is written besides
  the inactive slot.
- `system/hardware/ka2/agnos-12.0.1.json` (the pinned 12.0.1 manifest) ships in
  this branch so the OS can be re-flashed without the old branch.

## What is lost on the swap boot

`launch_chffrplus.sh` runs `sudo rm -rf /data/rootfs_overlay` before rebooting
into a new AGNOS. On a healthy KA2 that directory holds the overlay-rootfs
extras: netplan yamls, the on-device build venv (`usr/local/venv`, ~78 MB), uv,
`usr/kommu/format_ext4_partition.sh`, `root/.cache`, `etc/machine-id`.

Back it up to the microSD before testing (already done once on
`2026-12-29`, see `/data/media/ka2-backups/`):

```bash
B=/data/media/ka2-backups
sudo mkdir -p $B
sudo tar -czf $B/rootfs_overlay-$(date +%Y%m%d-%H%M).tar.gz -C /data rootfs_overlay
/boot/abctl | sudo tee $B/abctl.txt
sudo cp /data/openpilot/openpilot/common/hardware/ka2/agnos.json $B/agnos-12.0.1.json
```

## Full revert to the current release firmware

1. Restore the firmware that expects AGNOS 12.0.1:

   ```bash
   cd /data/openpilot
   git fetch origin
   git checkout -f op10_pre_release_2_release
   ```

   (or trigger an OTA to that branch from the companion app.)

2. `sudo reboot`. On boot `launch_chffrplus.sh` sees `/VERSION` = `13` !=
   `AGNOS_VERSION` = `12.0.1` and runs the 12.0.1 manifest: if the old slot still
   holds the 12.0.1 image with its hash trailer intact, `agnos.py --verify`
   passes and the device **swaps straight back without downloading**.

3. If the automatic path fails (slot overwritten by a later flash):

   ```bash
   /data/openpilot/tools/ka2_agnos_rollback.sh --reflash-12
   sudo reboot
   ```

4. Optional: restore the overlay extras

   ```bash
   sudo tar -xzf /data/media/ka2-backups/rootfs_overlay-<timestamp>.tar.gz -C /data
   ```

## Manual slot helpers

```bash
tools/ka2_agnos_rollback.sh --status      # /VERSION, abctl slot state, labels
tools/ka2_agnos_rollback.sh --swap-back   # switch to the other boot slot (no download)
tools/ka2_agnos_rollback.sh --reflash-12  # flash 12.0.1 from the pinned manifest
```

`--swap-back` warns if the running firmware still expects AGNOS 13: booting it
would just flash 13 again, so restore the release firmware first (step 1).

## Unverified

- `abctl --set_success` is now called on `/KA2` (previously only `/TICI`), so the
  bootloader should not silently fall back after a good boot. The A/B retry
  semantics on KA2 are not documented in the repo — verify `/boot/abctl` output
  (`slot_*_tries`, `slot_*_successful`) after the first 13 boot.
- The 12.0.1 manifest hash footers live in the inactive slot; a *second* AGNOS
  flash (into the 12.0.1 slot) would overwrite them. Do not flash AGNOS again
  before reverting.
