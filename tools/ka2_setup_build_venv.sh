#!/usr/bin/env bash
# KA2: /home is a small tmpfs; uv defaults fail with "No space left on device".
# Use project .venv (op.sh build) with cache and managed Python under /data.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export UV_CACHE_DIR="${UV_CACHE_DIR:-/data/uv-cache}"
export UV_PYTHON_INSTALL_DIR="${UV_PYTHON_INSTALL_DIR:-/data/uv-python}"
mkdir -p "$UV_CACHE_DIR" "$UV_PYTHON_INSTALL_DIR"

if [[ ! -f /KA2 ]]; then
  echo "warning: /KA2 not found; this script is intended for KA2 devices" >&2
fi

# Prefer a Python whose development headers (Python.h) are available for nanobind builds.
PYTHON="${KA2_BUILD_PYTHON:-}"
if [[ -z "$PYTHON" ]]; then
  for candidate in /usr/local/venv/bin/python /usr/local/uv/python/*/bin/python3.12 /usr/bin/python3.12 /usr/bin/python3; do
    [[ -x "$candidate" ]] || continue
    inc="$("$candidate" -c 'import sysconfig; print(sysconfig.get_config_var("INCLUDEPY"))' 2>/dev/null || true)"
    if [[ -n "$inc" && -f "$inc/Python.h" ]]; then
      PYTHON="$candidate"
      break
    fi
  done
fi
if [[ -z "${PYTHON:-}" ]]; then
  echo "No Python with development headers (Python.h) found" >&2
  exit 1
fi

if [[ -n "${UV_VENV_CLEAR:-}" ]]; then
  uv venv --python "$PYTHON" --clear
else
  uv venv --python "$PYTHON"
fi
uv sync --group standalone --python .venv/bin/python
# SConstruct imports ncurses; it is only in openpilot[tools], not standalone.
uv pip install --python .venv/bin/python comma-deps-ncurses

# casadi and comma-deps-acados both install casadi/libcasadi.so.3.7. If the older
# comma-deps-acados copy wins, `import casadi` fails with an undefined symbol and
# the acados JSON step breaks the build. Reinstall casadi so its own library wins.
if ! .venv/bin/python -c "import casadi" >/dev/null 2>&1; then
  echo "casadi import broken (libcasadi collision); reinstalling casadi"
  uv pip install --python .venv/bin/python --reinstall --no-deps casadi
fi
.venv/bin/python -c "import casadi" || { echo "casadi still unusable" >&2; exit 1; }

# cereal gen is Cap'n Proto 1.0.2; comma-deps-capnproto wheel ships 1.0.1.
# KA2 images usually have matching headers/tools/libs under /usr/local (1.0.x).
CAPNP_PKG="$ROOT/.venv/lib/python3.12/site-packages/capnproto/install"
INC="$CAPNP_PKG/include"
if [[ -d /usr/local/include/capnp ]] && [[ -d "$INC" ]] && ! [[ -L "$INC/capnp" ]]; then
  mv "$INC/capnp" "$INC/capnp.venv"
  mv "$INC/kj" "$INC/kj.venv"
  ln -sf /usr/local/include/capnp "$INC/capnp"
  ln -sf /usr/local/include/kj "$INC/kj"
fi
if [[ -d /usr/local/include/capnp ]] && [[ -x /usr/local/bin/capnpc ]]; then
  for f in capnp capnpc capnpc-c++; do
    [[ -x "/usr/local/bin/$f" ]] && ln -sf "/usr/local/bin/$f" "$CAPNP_PKG/bin/$f"
  done
  for f in libcapnp.a libkj.a; do
    [[ -f "/usr/local/lib/$f" ]] && ln -sf "/usr/local/lib/$f" "$CAPNP_PKG/lib/$f"
  done
fi

echo "OK: use $ROOT/.venv/bin/python or: source $ROOT/.venv/bin/activate"
.venv/bin/python -c "import nanobind, eigen, numpy; print('nanobind', nanobind.__version__)"