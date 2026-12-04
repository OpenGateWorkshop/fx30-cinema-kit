#!/bin/bash
# FX30: the app (window), with the Python of macos/.venv made by setup.command. It needs python.org's Python (Tk 8.6; Xcode's has an old Tk).
# libusb comes with libusb-package (macos/requirements.txt). The app runs as you, never as root: macOS keeps its own mass-storage driver
# on the camera and only root may take the camera over, so the app asks for your password at the start of each run and runs each kit
# step that talks to the camera through sudo (as desktop/open_gate_window.py does).
cd "$(dirname "$0")" || exit 1
PY="$PWD/.venv/bin/python"
close() { echo; read -r -p "Press Return to close. "; exit "$1"; }
if [ ! -x "$PY" ]; then
  echo "Python environment missing: run setup.command first."
  close 1
fi
if ! "$PY" -c 'import sys, tkinter; sys.exit(tkinter.TkVersion < 8.6)' 2>/dev/null; then
  echo "The Python of macos/.venv has no Tk 8.6. Install Python from python.org, delete macos/.venv and run setup.command again."
  echo "(Without Tk the app starts anyway, in text mode.)"
fi
"$PY" -I -B "$PWD/../app/fx30_app.py" "$@"
close $?
