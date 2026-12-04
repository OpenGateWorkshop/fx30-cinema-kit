#!/bin/bash
# Starts the FX30 app with the Python of linux/.venv (no sudo: the udev rule gives the USB access).
#   ./avvia-app.sh            window          ./avvia-app.sh --testo       text mode          ./avvia-app.sh --a-vuoto   dry run
cd "$(dirname "$0")" || exit 1
PY="$PWD/.venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "Python environment missing: run linux/setup.sh first."
  exit 1
fi
exec "$PY" -I -B "$PWD/../app/fx30_app.py" "$@"
