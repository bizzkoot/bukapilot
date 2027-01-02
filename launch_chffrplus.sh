#!/usr/bin/env bash

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null && pwd )"

source "$DIR/launch_env.sh"

function agnos_init {
  # TODO: move this to agnos
  sudo rm -f /data/etc/NetworkManager/system-connections/*.nmmeta
  rm -f /data/scons_cache/config.lock

  if [ -f /TICI ]; then
    # set success flag for current boot slot
    sudo abctl --set_success

    # TODO: do this without udev in AGNOS
    # udev does this, but sometimes we startup faster
    sudo chgrp gpu /dev/adsprpc-smd /dev/ion /dev/kgsl-3d0
    sudo chmod 660 /dev/adsprpc-smd /dev/ion /dev/kgsl-3d0
  fi

  if [ -f /KA2 ]; then
    # mark the current boot slot successful so the bootloader does not fall back
    sudo /boot/abctl mark-successful || true

    # qcomgpsd waits for /dev/modem_at0 (modem AT port). ModemManager owns the EC25 primary AT
    # interface, so point modem_at0 at the secondary AT interface and keep MM off that port.
    KA2_MODEM_RULE=/etc/udev/rules.d/99-ka2-modem-at.rules
    if [ ! -f "$KA2_MODEM_RULE" ]; then
      echo 'ACTION=="add|change", SUBSYSTEM=="tty", ENV{ID_USB_VENDOR_ID}=="2c7c", ENV{ID_USB_INTERFACE_NUM}=="03", SYMLINK+="modem_at0", ENV{ID_MM_PORT_IGNORE}="1"' \
        | sudo tee "$KA2_MODEM_RULE" >/dev/null
      sudo udevadm control --reload-rules || true
      sudo udevadm trigger --subsystem-match=tty || true
    fi
    # udev can miss the device on a fast boot; link it directly as a fallback.
    if [ ! -e /dev/modem_at0 ]; then
      for tty in /sys/class/tty/ttyUSB*; do
        iface="$(dirname "$(readlink -f "$tty/device" 2>/dev/null)")"
        if [ "$(cat "$iface/bInterfaceNumber" 2>/dev/null)" = "03" ] && \
           [ "$(cat "$iface/../idVendor" 2>/dev/null)" = "2c7c" ]; then
          sudo ln -sfn "/dev/$(basename "$tty")" /dev/modem_at0
          break
        fi
      done
    fi
  fi

  # Check whether this device needs its platform's AGNOS image.
  if [ "$(< /VERSION)" != "$AGNOS_VERSION" ]; then
    if [ -f /KA2 ]; then
      AGNOS_PY="$DIR/openpilot/common/hardware/ka2/agnos.py"
      MANIFEST="$DIR/openpilot/common/hardware/ka2/agnos.json"
    else
      AGNOS_PY="$DIR/openpilot/common/hardware/comma/agnos.py"
      MANIFEST="$DIR/openpilot/system/hardware/comma/agnos.json"
    fi

    if "$AGNOS_PY" --verify "$MANIFEST"; then
      if [ -f /KA2 ]; then
        sudo rm -rf /data/rootfs_overlay
        python3 /usr/kommu/ws2812.py rainbow || true
      fi
      sudo reboot || true
      return 1
    fi

    if [ -f /KA2 ]; then
      "$AGNOS_PY" --swap "$MANIFEST" || return $?
      sudo reboot || true
      return 1
    fi

    while true; do
      "$DIR/openpilot/common/hardware/comma/updater" "$AGNOS_PY" "$MANIFEST"
    done
  fi
}

function launch {
  # Remove orphaned git lock if it exists on boot
  [ -f "$DIR/.git/index.lock" ] && rm -f "$DIR/.git/index.lock"

  # If a swap happened but the new install never started the updater, the previous
  # install is still in old_openpilot: restore it after a grace period so the device
  # does not stay stuck without openpilot (old_openpilot also blocks all updates).
  if [ -d /data/safe_staging/old_openpilot ] && [ -f /data/safe_staging/.swap_time ]; then
    SWAP_TIME="$(cat /data/safe_staging/.swap_time 2>/dev/null || echo 0)"
    if [ $(( $(date +%s) - ${SWAP_TIME:-0} )) -gt 120 ]; then
      echo "update did not start; restoring previous install from old_openpilot"
      git -C "$DIR" rev-parse HEAD > /data/safe_staging/rolled_back_commit 2>/dev/null || true
      mv "$DIR" /data/safe_staging/broken_openpilot
      mv /data/safe_staging/old_openpilot "$DIR"
      rm -rf /data/safe_staging/broken_openpilot
      rm -f /data/safe_staging/.swap_time
      cd "$DIR"
      exec "$DIR/launch_chffrplus.sh"
    fi
  fi

  # Check to see if there's a valid overlay-based update available. Conditions
  # are as follows:
  #
  # 1. The DIR init file has to exist, with a newer modtime than anything in
  #    the DIR Git repo. This checks for local development work or the user
  #    switching branches/forks, which should not be overwritten.
  # 2. The FINALIZED consistent file has to exist, indicating there's an update
  #    that completed successfully and synced to disk.
  if [ -f "${DIR}/.overlay_init" ]; then
    # Ignore benign .git/config rewrites (e.g. app setting the updater origin remote)
    find "${DIR}/.git" -newer "${DIR}/.overlay_init" -not -path "${DIR}/.git/config" -not -path "${DIR}/.git/config.lock" | grep -q '.' 2> /dev/null
    if [ $? -eq 0 ]; then
      echo "${DIR} has been modified, skipping overlay update installation"
    else
      if [ -f "${STAGING_ROOT}/finalized/.overlay_consistent" ]; then
        if [ ! -d /data/safe_staging/old_openpilot ]; then
          echo "Valid overlay update found, installing"
          LAUNCHER_LOCATION="${BASH_SOURCE[0]}"

          mv "$DIR" /data/safe_staging/old_openpilot
          mv "${STAGING_ROOT}/finalized" "$DIR"
          date +%s > /data/safe_staging/.swap_time
          cd "$DIR"

          # Releases before the nested openpilot/ move may need the new
          # platform manifest checked with the updater from the old checkout.
          if [ -f /KA2 ]; then
            OLD_AGNOS_PY="/data/safe_staging/old_openpilot/openpilot/common/hardware/ka2/agnos.py"
            if [ ! -x "$OLD_AGNOS_PY" ]; then
              OLD_AGNOS_PY="/data/safe_staging/old_openpilot/system/hardware/ka2/agnos.py"
            fi
            NEW_MANIFEST="$DIR/openpilot/common/hardware/ka2/agnos.json"
            if [ -x "$OLD_AGNOS_PY" ] && "$OLD_AGNOS_PY" --verify "$NEW_MANIFEST"; then
              sudo reboot || true
              exit 1
            fi
          elif [ ! -L system/hardware/tici/agnos.json ]; then
            OLD_AGNOS_PY="/data/safe_staging/old_openpilot/openpilot/common/hardware/comma/agnos.py"
            if [ -x "$OLD_AGNOS_PY" ] && "$OLD_AGNOS_PY" --verify system/hardware/tici/agnos.json; then
              sudo reboot || true
              exit 1
            fi
          fi

          echo "Restarting launch script ${LAUNCHER_LOCATION}"
          unset AGNOS_VERSION
          exec "${LAUNCHER_LOCATION}"
        else
          echo "openpilot backup found, not updating"
          # TODO: restore backup? This means the updater didn't start after swapping
        fi
      fi
    fi
  fi

  # handle pythonpath
  ln -sfn "$(pwd)" /data/pythonpath
  export PYTHONPATH="$PWD"

  # submodule package symlinks for PYTHONPATH imports on device.
  # on PC these come from editable installs via pyproject.toml / uv.
  ln -sfn msgq_repo/msgq msgq
  ln -sfn opendbc_repo/opendbc opendbc
  ln -sfn rednose_repo/rednose rednose
  ln -sfn teleoprtc_repo/teleoprtc teleoprtc
  ln -sfn tinygrad_repo/tinygrad tinygrad

  if [ -f /KA2 ]; then
    python3 "$DIR/system/hardware/ka2/repair_boot_flag.py" || echo "KA2 boot flag repair did not complete" >&2
  fi

  # hardware specific init
  if [ -f /AGNOS ] || [ -f /KA2 ]; then
    agnos_init || exit $?
  fi

  # write tmux scrollback to a file
  tmux capture-pane -pq -S-1000 > /tmp/launch_log

  # start manager
  cd openpilot/system/manager || exit $?
  if [ ! -f "$DIR/prebuilt" ]; then
    ./build.py
  fi
  ./manager.py

  # if broken, keep on screen error
  while true; do sleep 1; done
}

launch
