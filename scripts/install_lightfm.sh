#!/usr/bin/env bash
# Install LightFM 1.17 portably, for hosting (Render).
#
# Two problems with a plain `pip install lightfm`:
#  1. its setup.py breaks under pip's isolated build
#     ('dict' object has no attribute '__LIGHTFM_SETUP__');
#  2. it compiles with -march=native, i.e. for the exact CPU of the build
#     machine. On a host whose runtime CPU differs, the app's worker then
#     dies with SIGILL (illegal instruction) as soon as LightFM runs.
# So: build from the source package with -march=native removed, against the
# numpy/scipy already installed.
set -euo pipefail
work="$(mktemp -d)"
pip install "setuptools<70" wheel cython
pip download --no-binary :all: --no-deps "lightfm==1.17" -d "$work"
tar -xzf "$work"/lightfm-1.17.tar.gz -C "$work"
sed -i 's/compile_args += \["-march=native"\]/compile_args += []/' "$work"/lightfm-1.17/setup.py
if grep -q "march=native" "$work"/lightfm-1.17/setup.py; then
  echo "could not remove -march=native" >&2; exit 1
fi
# --force-reinstall --no-cache-dir: hosts cache the virtualenv between builds,
# and an earlier -march=native build of the same version would otherwise be
# kept as "already satisfied".
pip uninstall -y lightfm || true
pip install --force-reinstall --no-deps --no-cache-dir --no-build-isolation "$work"/lightfm-1.17
python -c "import lightfm; print('LightFM OK', lightfm.__version__)"
