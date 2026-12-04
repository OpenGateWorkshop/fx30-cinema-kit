"""FX30: the app (open gate 3.8K, 5.7K, cinema bands). Start.

  python -I -B app/fx30_app.py              the window (Tkinter); without Tk it falls back to the text mode
  python -I -B app/fx30_app.py --testo      text mode (the same engine)
  python -I -B app/fx30_app.py --a-vuoto    dry run: --dry-run of every command and --selftest of the reads, with the kit; nothing goes to
                                            the camera

Launchers (they use the kit's Python environment): windows/avvia_app.cmd, linux/avvia-app.sh, macos/avvia_app.command. On macOS the app
runs as the user and asks for the user's password at the start of each run: each kit process that talks to the camera goes through sudo
(kit.con_sudo), as the kit's own desktop window does.
"""
import argparse
import runpy
import subprocess
import sys
from pathlib import Path

# le opzioni dell'interprete che l'app e il kit danno a Python (-I -B -u -X utf8): l'app impacchettata le riconosce e fa da Python
OPZIONI_PYTHON = {"-I", "-B", "-u", "-E", "-s", "-S"}
OPZIONI_PYTHON_CON_VALORE = {"-X", "-W"}


def come_python(argv):
    """L'app impacchettata lanciata come Python (kit.interprete() senza il venv del kit, o il kit che lancia sys.executable): toglie le
    opzioni dell'interprete e gira lo script così com'è, come python -I -B -u -X utf8 script argomenti."""
    i = 0
    while i < len(argv) and argv[i].startswith("-"):
        i += 2 if argv[i] in OPZIONI_PYTHON_CON_VALORE else 1
    if i >= len(argv):
        print("usage: <app> [python options] <script> [arguments]")
        return 2
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="backslashreplace", line_buffering=True)
        except (AttributeError, ValueError):
            pass
    sys.argv = list(argv[i:])
    try:
        runpy.run_path(argv[i], run_name="__main__")
    except SystemExit as exc:
        if exc.code is None or isinstance(exc.code, int):
            return exc.code or 0
        print(exc.code, file=sys.stderr)
        return 1
    return 0


if getattr(sys, "frozen", False) and len(sys.argv) > 1 and (sys.argv[1] in OPZIONI_PYTHON | OPZIONI_PYTHON_CON_VALORE
                                                            or sys.argv[1].endswith(".py")):
    raise SystemExit(come_python(sys.argv[1:]))

APP = Path(__file__).resolve().parent
if str(APP) not in sys.path:                      # con -I la cartella dello script non è in sys.path
    sys.path.insert(0, str(APP))

import kit  # noqa: E402
from motore import Motore  # noqa: E402


def prova_a_vuoto():
    """Ogni comando dei profili con --dry-run (e le letture con --selftest), con il kit: niente va alla camera."""
    m = Motore(kit.comandi_reali())
    ok = True
    for titolo, cmd, cwd in m.comandi_a_vuoto():
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf8", errors="replace", cwd=cwd, stdin=subprocess.DEVNULL)
        coda = (r.stdout.strip().splitlines() or [""])[-1]
        print("%-4s %s\n     %s" % ("OK" if r.returncode == 0 else "NO", titolo, coda))
        ok = ok and r.returncode == 0
    if not m.k.ha("57"):
        print("     (il kit non ha il 5.7K: i suoi comandi non sono stati provati)")
    print("Prova a vuoto %s: niente è stato mandato a nessun dispositivo." % ("riuscita" if ok else "NON riuscita"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--testo", action="store_true", help="modalità testo")
    ap.add_argument("--a-vuoto", action="store_true", help="prova a vuoto con il kit; niente viene inviato")
    a = ap.parse_args(argv)
    kit.prepara_percorsi()
    if a.a_vuoto:
        return prova_a_vuoto()
    controlli = None
    if sys.platform.startswith("linux"):
        import linux_usb
        controlli = linux_usb.controlla
    m = Motore(kit.comandi_reali(), controlli_linux=controlli, intervallo_usb=1.0, intervallo_inizio=3.0, cartella_registri=kit.APP / "registri")
    if not a.testo:
        try:
            import tkinter
            import gui_tk
        except ImportError as exc:
            print("Tkinter manca (%s): uso la modalità testo. Linux: python3-tk (Debian/Ubuntu), python3-tkinter (Fedora), tk (Arch); "
                  "Mac: il Python di python.org." % exc)
        else:
            try:
                return gui_tk.avvia(m)
            except tkinter.TclError as exc:
                print("La finestra non si apre (%s): uso la modalità testo." % exc)
    import testo
    return testo.gira(m)


if __name__ == "__main__":
    sys.exit(main())
