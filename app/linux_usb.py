"""Linux: controlli di sola lettura su /sys e /proc/self/mounts (radici passabili, per i test). Non apre la USB.

(a) trova la camera 054c:0e0e (Mass Storage) o 054c:0336 (servizio) in sysfs e dice se il suo nodo /dev/bus/usb/BBB/DDD è
    scrivibile da questo utente: serve perché PMCA-RE (UsbDevice.__init__ -> reset() -> detach_kernel_driver(0)) possa togliere il
    driver usb-storage e parlare con la camera. Se non lo è manca la regola udev (linux/installa-regola-udev.sh).
(b) dice se una partizione della scheda della camera è montata; l'app la smonta SOLO al clic, con udisksctl unmount.
"""
import os
from pathlib import Path

SONY = "054c"
PID_DISCO, PID_SERVIZIO = "0e0e", "0336"
NOME_REGOLA = "70-fx30-open-gate.rules"
CARTELLE_REGOLE = ("/etc/udev/rules.d", "/usr/lib/udev/rules.d", "/lib/udev/rules.d", "/run/udev/rules.d")


def _leggi(p):
    try:
        return Path(p).read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return None


def camere(sys_root="/sys", dev_root="/dev"):
    """Le camere Sony (disco o servizio) in sysfs: dict con pid, cartella, nodo, scrivibile."""
    base = Path(sys_root) / "bus" / "usb" / "devices"
    out = []
    if not base.is_dir():
        return out
    for d in sorted(base.iterdir()):
        if _leggi(d / "idVendor") != SONY:
            continue
        pid = _leggi(d / "idProduct")
        if pid not in (PID_DISCO, PID_SERVIZIO):
            continue
        bus, dev = _leggi(d / "busnum"), _leggi(d / "devnum")
        try:
            nodo = Path(dev_root) / "bus" / "usb" / ("%03d" % int(bus)) / ("%03d" % int(dev))
        except (TypeError, ValueError):
            nodo = None
        out.append({"pid": pid, "cartella": str(d), "nodo": str(nodo) if nodo else None,
                    "scrivibile": bool(nodo) and os.access(str(nodo), os.R_OK | os.W_OK)})
    return out


def dischi_della_camera(cartella_usb):
    """I nomi dei dispositivi a blocchi (sdb, sdb1, ...) sotto la camera in sysfs."""
    nomi = []
    radice = os.path.realpath(cartella_usb)
    for cur, dirs, _ in os.walk(radice):            # non segue i link simbolici (subsystem, driver, ...)
        if os.path.basename(cur) == "block":
            for disco in dirs:
                nomi.append(disco)
                for sub in os.listdir(os.path.join(cur, disco)):
                    if os.path.isfile(os.path.join(cur, disco, sub, "partition")):
                        nomi.append(sub)
    return sorted(set(nomi))


def _smaschera(s):
    """/proc/self/mounts scrive spazi e simili come \\040."""
    out, i = "", 0
    while i < len(s):
        if s[i] == "\\" and i + 3 < len(s) and s[i + 1:i + 4].isdigit():
            out += chr(int(s[i + 1:i + 4], 8))
            i += 4
        else:
            out += s[i]
            i += 1
    return out


def montate(nomi, mounts="/proc/self/mounts"):
    """(dispositivo, punto di montaggio) per ogni dispositivo in `nomi` che risulta montato."""
    out = []
    try:
        righe = Path(mounts).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    for r in righe:
        parti = r.split()
        if len(parti) >= 2 and parti[0].startswith("/dev/") and os.path.basename(parti[0]) in nomi:
            out.append((parti[0], _smaschera(parti[1])))
    return out


def regola_installata(cartelle=CARTELLE_REGOLE):
    return any(Path(c, NOME_REGOLA).is_file() for c in cartelle)


def controlla(sys_root="/sys", dev_root="/dev", mounts="/proc/self/mounts", cartelle_regole=CARTELLE_REGOLE):
    """Tutto insieme: {"camera", "pid", "nodo", "scrivibile", "montate", "regola"}."""
    cams = camere(sys_root, dev_root)
    cam = cams[0] if cams else None
    nomi = dischi_della_camera(cam["cartella"]) if cam and cam["pid"] == PID_DISCO else []
    return {"camera": bool(cam), "pid": cam and cam["pid"], "nodo": cam and cam["nodo"], "scrivibile": cam["scrivibile"] if cam else None,
            "quante": len(cams), "montate": montate(nomi, mounts) if nomi else [], "regola": regola_installata(cartelle_regole)}


def comando_smonta(dev):
    if not str(dev).startswith("/dev/"):
        raise ValueError(dev)
    return ["udisksctl", "unmount", "-b", str(dev)]
