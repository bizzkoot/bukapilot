#!/usr/bin/env bash
# KA2 AGNOS slot rollback helper.
#
# The AGNOS updater always writes the *inactive* A/B slot, so the previous image
# stays intact on the other slot until the next AGNOS flash. This script inspects
# and switches slots, or re-flashes the pinned 12.0.1 manifest.
#
# NOTE: this branch tracks AGNOS 13. Booting it with /VERSION != 13 re-triggers the
# 13 flash, so restore the release firmware (op10_pre_release_2_release, AGNOS 12.0.1)
# before rebooting back to 12.0.1. See docs/ka2_agnos_rollback.md.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." >/dev/null && pwd)"
AGNOS_PY="$DIR/openpilot/common/hardware/ka2/agnos.py"
MANIFEST_12="$DIR/system/hardware/ka2/agnos-12.0.1.json"

current_suffix() {
  /boot/abctl | awk -F= '$1 == "current_slot" { print $2 }'
}

print_status() {
  echo "AGNOS version (/VERSION): $(cat /VERSION 2>/dev/null || echo unknown)"
  echo "launch_env AGNOS_VERSION: $(bash -c "source '$DIR/launch_env.sh' >/dev/null 2>&1; echo \"\$AGNOS_VERSION\"")"
  /boot/abctl
  echo "slot labels:"
  ls -l /dev/disk/by-partlabel/ | grep -E 'rootfs|boot|uboot|userdata' || true
}

cmd="${1:---status}"
case "$cmd" in
  --status)
    print_status
    ;;

  --swap-back)
    slot="$(current_suffix)"
    if [ "$slot" = "_a" ]; then
      other="b"; number=1
    elif [ "$slot" = "_b" ]; then
      other="a"; number=0
    else
      echo "ERROR: unexpected current_slot '${slot}' (expected _a or _b); aborting." >&2
      exit 1
    fi
    echo "active slot ${slot}, switching to _${other}"
    expected_agnos="$(bash -c "source '$DIR/launch_env.sh' >/dev/null 2>&1; echo \"\$AGNOS_VERSION\"")"
    if [ "$expected_agnos" != "12.0.1" ]; then
      echo "WARNING: this firmware expects AGNOS $expected_agnos, not 12.0.1." >&2
      echo "         Restore the op10_pre_release_2_release firmware first or it will" >&2
      echo "         flash AGNOS again on the next boot." >&2
      read -r -p "continue anyway? [y/N] " answer
      [ "$answer" = "y" ] || exit 1
    fi
    sudo /boot/abctl set-active "_${other}"
    sudo bash /usr/kommu/rename_labels.sh "$number"
    echo "slot switched; reboot to boot AGNOS 12.0.1"
    ;;

  --reflash-12)
    echo "flashing AGNOS 12.0.1 from $MANIFEST_12 (this downloads the image if the slot is empty)"
    sudo python3 "$AGNOS_PY" --swap "$MANIFEST_12"
    echo "AGNOS 12.0.1 flashed and slot swapped; reboot to boot it"
    ;;

  *)
    echo "usage: $0 [--status|--swap-back|--reflash-12]" >&2
    exit 2
    ;;
esac
