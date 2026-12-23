#!/usr/bin/env bash
set -e
set -x

# Avoid inheriting release-signing env from parent shells/CI.
# Default behavior should be unsigned panda unless explicitly requested below.
unset RELEASE
unset CERT
unset PANDA_CERT

if [ -z "${RELEASE_BRANCH:-}" ]; then
  echo "RELEASE_BRANCH is not set"
  exit 1
fi

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null && pwd)"
SOURCE_DIR="$(cd "$DIR/../.." && pwd)"
BUILD_DIR="${BUILD_DIR:-/data/openpilot-release}"

if [ "$BUILD_DIR" = "$SOURCE_DIR" ]; then
  echo "Refusing to build: BUILD_DIR equals SOURCE_DIR ($BUILD_DIR)"
  echo "Set BUILD_DIR to a different path, e.g. BUILD_DIR=/data/openpilot-release"
  exit 1
fi

# Kommu identity (overrides identity.sh in upstream script)
export GIT_COMMITTER_NAME="${GIT_COMMITTER_NAME:-Penyelidik Kereta}"
export GIT_COMMITTER_EMAIL="${GIT_COMMITTER_EMAIL:-bot@kommu.ai}"
export GIT_AUTHOR_NAME="${GIT_AUTHOR_NAME:-Penyelidik Kereta}"
export GIT_AUTHOR_EMAIL="${GIT_AUTHOR_EMAIL:-bot@kommu.ai}"

REMOTE_URL="${REMOTE_URL:-$(git -C "$SOURCE_DIR" remote get-url origin 2>/dev/null || true)}"
if [ -z "$REMOTE_URL" ]; then
  echo "REMOTE_URL is not set and no origin remote found in SOURCE_DIR"
  exit 1
fi

PROJECT_NAME="${PROJECT_NAME:-bukapilot}"

SCONS_BIN="${SCONS_BIN:-}"
if [ -z "$SCONS_BIN" ] && [ -x "$SOURCE_DIR/.venv/bin/scons" ]; then
  SCONS_BIN="$SOURCE_DIR/.venv/bin/scons"
fi
if [ -z "$SCONS_BIN" ]; then
  SCONS_BIN="$(command -v scons || true)"
fi
if [ -z "$SCONS_BIN" ]; then
  echo "scons not found; run tools/ka2_setup_build_venv.sh or install scons"
  exit 1
fi
export PATH="$(dirname "$SCONS_BIN"):$PATH"

if [ -f /KA2 ]; then
  # KA2 modeld consumes tinygrad pkl artifacts; compile them from the materialized ONNX models.
  export COMPILE_TINYGRAD="${COMPILE_TINYGRAD:-1}"
  JOBS="${JOBS:-2}"
else
  JOBS="${JOBS:-$(nproc)}"
fi

echo "[-] Setting up repo T=${SECONDS:-0}"
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"
git init
git remote add origin "$REMOTE_URL"
git checkout --orphan "$RELEASE_BRANCH"

echo "[-] copying files T=${SECONDS:-0}"
RELEASE_FILES_SCRIPT="$SOURCE_DIR/tools/release/release_files.py"
if [ ! -f "$RELEASE_FILES_SCRIPT" ]; then
  echo "Missing $RELEASE_FILES_SCRIPT"
  exit 1
fi
cd "$SOURCE_DIR"
"$RELEASE_FILES_SCRIPT" | xargs -0 cp -pR --parents -t "$BUILD_DIR" --

cd "$BUILD_DIR"

rm -f panda/board/obj/panda.bin.signed
rm -f panda/board/obj/panda_h7.bin.signed

# KA2: compile_warp.py's synthetic JIT-change check uses random projective matrices *8,
# which clip every luma sample to the border fill on some hosts/backends. Use a small
# non-degenerate perturbation around identity so the check validates real input changes.
python3 - <<'WARP_PATCH'
from pathlib import Path
p = Path("tinygrad_repo/examples/openpilot/compile_warp.py")
s = p.read_text()
old = "views['M_inv'][:] = rng.standard_normal(views['M_inv'].shape)*8"
new = "views['M_inv'][:] = np.eye(3) + rng.standard_normal(views['M_inv'].shape)*0.001"
if old not in s:
  raise SystemExit("Failed to patch compile_warp.py synthetic M_inv")
p.write_text(s.replace(old, new, 1))
WARP_PATCH

VERSION=$(sed -n 's/^#define COMMA_VERSION "\(.*\)"/\1/p' openpilot/common/version.h | head -1)
if [ -z "$VERSION" ]; then
  echo "Failed to read version from openpilot/common/version.h"
  exit 1
fi
echo "[-] committing version $VERSION T=${SECONDS:-0}"
# Kommu convention: mark release builds in version string
echo "#define COMMA_VERSION \"$VERSION-release\"" > openpilot/common/version.h
git add -f .
git commit -a -m "$PROJECT_NAME v$VERSION release"

# Build
export PYTHONPATH="$BUILD_DIR"

if [ "${RELEASE_SCONS_MINIMAL:-0}" = "1" ]; then
  "$SCONS_BIN" -j"$JOBS" --minimal
else
  "$SCONS_BIN" -j"$JOBS"
fi

# Default: do NOT sign panda (debug/unsigned-style build).
# To build signed release panda firmware, set SIGN_PANDA_RELEASE=1 and provide CERT (or PANDA_CERT).
if [ "${SKIP_PANDA:-0}" != "1" ]; then
  if [ "${SIGN_PANDA_RELEASE:-0}" = "1" ]; then
    PANDA_CERT="${PANDA_CERT:-/data/pandaextra/certs/release}"
    CERT_PATH="${CERT:-}"
    if [ -z "$CERT_PATH" ] && [ -n "$PANDA_CERT" ]; then
      if [ -f "$PANDA_CERT" ]; then
        CERT_PATH="$PANDA_CERT"
      elif [ -d "$PANDA_CERT" ]; then
        for c in \
          "$PANDA_CERT/release" \
          "$PANDA_CERT/release.pem" \
          "$PANDA_CERT/release.key" \
          "$PANDA_CERT/cert.pem" \
          "$PANDA_CERT/certificate.pem" \
          "$PANDA_CERT/signing.pem" \
          "$PANDA_CERT/signing.key"
        do
          if [ -f "$c" ]; then
            CERT_PATH="$c"
            break
          fi
        done
        if [ -z "$CERT_PATH" ]; then
          for c in $(compgen -G "$PANDA_CERT/*.pem" || true); do
            if [ -f "$c" ]; then
              CERT_PATH="$c"
              break
            fi
          done
        fi
      fi
    fi
    if [ -z "$CERT_PATH" ] || [ ! -f "$CERT_PATH" ]; then
      echo "Missing panda signing certificate for RELEASE build."
      echo "Set CERT=/absolute/path/to/cert (file), or set PANDA_CERT to a cert file or directory."
      exit 1
    fi
    CERT="$CERT_PATH" RELEASE=1 "$SCONS_BIN" -j"$JOBS" panda/
  else
    "$SCONS_BIN" -j"$JOBS" panda/
  fi
fi

# Ensure no submodules in release
if test "$(git submodule--helper list | wc -l)" -gt "0"; then
  echo "submodules found:"
  git submodule--helper list
  exit 1
fi
git submodule status

if [ -f /KA2 ] && [ "${COMPILE_TINYGRAD:-1}" = "1" ]; then
  test -f openpilot/selfdrive/modeld/models/driving_tinygrad.pkl
  test -f openpilot/selfdrive/modeld/models/dmonitoring_model_tinygrad.pkl
fi

# Cleanup
find . -name '*.a' -delete
find . -name '*.o' -delete
find . -name '*.os' -delete
find . -name '*.pyc' -delete
find . -name 'moc_*' -delete
find . -name '__pycache__' -delete
rm -rf .sconsign.dblite Jenkinsfile tools/release alfred.toml
rm -rf panda/certs panda/crypto
rm -f openpilot/selfdrive/modeld/models/*.onnx*

if [ -d third_party ]; then
  find third_party/ -name '*x86*' -exec rm -r {} + 2>/dev/null || true
  find third_party/ -name '*Darwin*' -exec rm -r {} + 2>/dev/null || true
  # Restore tracked third_party files removed above
  git checkout -- third_party/ 2>/dev/null || true
fi

# Mark as prebuilt release
touch prebuilt

# Add built files to git
git add -A -f .

# Finalize commit message (same flow as upstream script)
git commit --amend -m "$PROJECT_NAME v$VERSION"

# Run tests (keep consistent with upstream script, can be skipped via SKIP_TESTS=1)
if [ "${SKIP_TESTS:-0}" != "1" ]; then
  cd "$BUILD_DIR"
  RELEASE=1 pytest -n0 -s openpilot/selfdrive/test/test_onroad.py
fi

echo "[-] done T=${SECONDS:-0} BUILD_DIR=$BUILD_DIR BRANCH=$RELEASE_BRANCH"
