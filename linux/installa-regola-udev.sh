#!/bin/bash
# Installa (o toglie, con --rimuovi) la regola udev per la FX30: /etc/udev/rules.d/70-fx30-open-gate.rules.
# Mostra il file, spiega cosa fa e chiede conferma prima di usare sudo. Non cambia nient'altro.
#   ./installa-regola-udev.sh            installa
#   ./installa-regola-udev.sh --rimuovi  toglie
cd "$(dirname "$0")" || exit 1
REGOLA="70-fx30-open-gate.rules"
DEST="/etc/udev/rules.d/$REGOLA"

ricarica() {
  sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=usb --attr-match=idVendor=054c
}

chiedi() {
  local r
  read -r -p "$1 (scrivi si e premi Invio): " r
  [ "$r" = "si" ]
}

case "${1:-}" in
  "")
    if [ -f "$DEST" ] && cmp -s "$REGOLA" "$DEST"; then
      echo "La regola è già installata ed è uguale ($DEST): non faccio nulla."
      exit 0
    fi
    echo "=== $REGOLA"
    cat "$REGOLA"
    echo "==="
    echo "Cosa fa: dà all'utente seduto al computer l'accesso USB alla FX30 (054c:0e0e e 054c:0336), così il kit"
    echo "può parlarle senza sudo; e dice al desktop di non montare la scheda della camera. Nient'altro."
    [ -f "$DEST" ] && echo "Attenzione: in $DEST c'è già un file diverso; verrà sostituito."
    if ! chiedi "La installo in $DEST con sudo?"; then
      echo "Non installata."
      exit 1
    fi
    sudo install -m 644 "$REGOLA" "$DEST" || exit 1
    ricarica || exit 1
    echo "Fatto. Stacca e riattacca la camera."
    ;;
  --rimuovi)
    if [ ! -f "$DEST" ]; then
      echo "La regola non c'è ($DEST): non faccio nulla."
      exit 0
    fi
    if ! chiedi "Tolgo $DEST con sudo?"; then
      echo "Lasciata com'è."
      exit 1
    fi
    sudo rm -f "$DEST" || exit 1
    ricarica || exit 1
    echo "Tolta."
    ;;
  *)
    echo "Uso: $0 [--rimuovi]"
    exit 2
    ;;
esac
