#!/bin/bash
# Prepara linux/.venv per l'app FX30 open gate (l'equivalente di windows/setup.cmd). Non usa sudo.
# Poi controlla: tkinter (la finestra), libusb-1.0 (la USB), la regola udev. Per ciò che manca dice il pacchetto da installare.
cd "$(dirname "$0")" || exit 1
PY="${PYTHON:-python3}"

famiglia="altro"
if [ -r /etc/os-release ]; then
  # shellcheck source=/dev/null
  . /etc/os-release
  case " ${ID:-} ${ID_LIKE:-} " in
    *" debian "*|*" ubuntu "*) famiglia="debian" ;;
    *" fedora "*|*" rhel "*) famiglia="fedora" ;;
    *" arch "*) famiglia="arch" ;;
  esac
fi
pacchetto() {   # $1 = debian, $2 = fedora, $3 = arch
  case "$famiglia" in
    debian) echo "sudo apt install $1" ;;
    fedora) echo "sudo dnf install $2" ;;
    arch) echo "sudo pacman -S $3" ;;
    *) echo "Debian/Ubuntu: sudo apt install $1   Fedora: sudo dnf install $2   Arch: sudo pacman -S $3" ;;
  esac
}

if ! command -v "$PY" >/dev/null 2>&1; then
  echo "python3 non trovato. Installalo: $(pacchetto python3 python3 python)"
  exit 1
fi
if ! "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
  echo "Serve Python 3.10 o più recente (c'è $("$PY" -V 2>&1))."
  exit 1
fi
if ! "$PY" -m venv .venv; then
  echo "Il venv non si crea: manca il modulo venv. Installalo: $(pacchetto python3-venv python3 python)"
  exit 1
fi
.venv/bin/python -m pip install --upgrade pip || exit 1
.venv/bin/python -m pip install -r requirements.txt || exit 1

echo
echo "=== Controlli"
problemi=0
if .venv/bin/python -c 'import tkinter; tkinter.Tcl()' >/dev/null 2>&1; then
  echo "tkinter (la finestra): sì"
else
  echo "tkinter (la finestra): NO. Installa: $(pacchetto python3-tk python3-tkinter tk)"
  echo "  (senza, l'app parte in modalità testo)"
  problemi=1
fi
if .venv/bin/python -c 'import usb.core; usb.core.find()' >/dev/null 2>&1; then
  echo "libusb-1.0 (la USB): sì"
else
  echo "libusb-1.0 (la USB): NO (pyusb: NoBackendError). Installa: $(pacchetto libusb-1.0-0 libusb1 libusb)"
  problemi=1
fi
if [ -f /etc/udev/rules.d/70-fx30-open-gate.rules ]; then
  if cmp -s 70-fx30-open-gate.rules /etc/udev/rules.d/70-fx30-open-gate.rules; then
    echo "Regola udev: installata."
  else
    echo "Regola udev: c'è, ma diversa da linux/70-fx30-open-gate.rules. Rilancia ./installa-regola-udev.sh"
    problemi=1
  fi
else
  echo "Regola udev: NON installata. Lanciala tu (chiede conferma e sudo): ./installa-regola-udev.sh"
  problemi=1
fi

# I font della finestra (Sofia Sans e Red Hat Mono, licenza OFL in app/font/OFL.txt). L'app li carica comunque da sola, per il
# suo solo processo; copiarli in ~/.local/share/fonts serve se quel caricamento non riesce. Solo con il tuo sì.
FONT_SRC="../app/font"
FONT_DEST="${XDG_DATA_HOME:-$HOME/.local/share}/fonts/fx30-open-gate"
ci_sono=1
for f in "$FONT_SRC"/*.ttf; do
  cmp -s "$f" "$FONT_DEST/$(basename "$f")" || ci_sono=0
done
if [ "$ci_sono" = 1 ]; then
  echo "Font della finestra: già in $FONT_DEST"
elif [ -t 0 ]; then
  echo "Font della finestra: Sofia Sans e Red Hat Mono (licenza OFL). Posso copiarli in $FONT_DEST"
  echo "  (solo per il tuo utente, niente sudo; senza, l'app li carica da sola o usa i font di sistema)."
  read -r -p "Li copio? (scrivi si e premi Invio): " r
  if [ "$r" = "si" ]; then
    mkdir -p "$FONT_DEST" && cp "$FONT_SRC"/*.ttf "$FONT_SRC"/OFL.txt "$FONT_DEST"/ && echo "  copiati."
    command -v fc-cache >/dev/null 2>&1 && fc-cache -f "$FONT_DEST" >/dev/null 2>&1
  else
    echo "  non copiati."
  fi
else
  echo "Font della finestra: non copiati (nessun terminale per chiedere). Rilancia ./setup.sh da un terminale per copiarli."
fi

echo
if [ "$problemi" = 0 ]; then
  echo "Pronto. Avvio: ./avvia-app.sh"
else
  echo "Ambiente creato; sistema quello che manca sopra, poi avvio: ./avvia-app.sh (prova senza camera: ./avvia-app.sh --a-vuoto)"
fi
exit 0
