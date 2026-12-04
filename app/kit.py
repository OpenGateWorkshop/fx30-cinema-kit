"""Il kit visto dall'app: i comandi dei launcher, i sottoprocessi e le poche funzioni di sola lettura del kit.

UN SOLO KIT, la cartella windows/ di questo repository. L'app lo chiama con due nomi, secondo i comandi:
- «bench»: l'open gate 3840x2560 in una connessione (fx30_apply.py apply --con-u19: check, L5, L16, L19, S16, U19), le fasce cinema sul 3.8K
  (fx30_apply.py bandNNN ...), l'indicatore sullo schermo (mark-top, mark-bottom), il ritorno a stock del 4K (putback), l'espulsione
  (fx30_espelli.py), check e dump;
- «57»: il 5.7K, apply --57 --con-150 --con-422-70 (check57, K5, K16, K19, S16, R19, T19 in una connessione), le fasce sul 5.7K
  (band57-NNN ...), putback --57 e dump57.
Tutti e due leggono e scrivono la stessa camera_private.

REGOLE:
- Il kit si usa SOLO lanciando come sottoprocessi gli stessi comandi dei launcher (open_gate_apply_u19, open_gate_apply_57_tutto_senza_dump,
  cinema_band_*, screen_mark_57*, open_gate_putback, open_gate_putback_57, espelli_camera_solo, check_readonly, dump_info, dump_info_57),
  il lister ct1_stage2_service.py --list e, per la prova a vuoto, --dry-run e --selftest. Sempre con l'interprete di questo processo
  (sys.executable, cioè quello del venv) e con -I -B -X utf8. Su macOS i processi che parlano con la camera passano per sudo (con_sudo).
- Dal kit si importano SOLO funzioni pure e costanti di lettura: ct1_common.PRIVATE_ROOT, fx30_apply.sessions, last_check,
  fx30_run.FIRMWARE, WRITE_STEPS. Le fasce cinema vengono da windows/tools/cinema/fasce.json (fasce()): ogni loro azione deve essere
  la riga del suo launcher .cmd. Niente che apra la USB.
- Su stdin di un processo del kit si scrive SOLO in Processo.invia, solo dopo che il processo ha stampato un prompt riconosciuto, e
  solo il testo che l'utente ha scritto per QUESTO giro (la versione e YES nella schermata di conferma).
"""
import codecs
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

# L'app impacchettata (windows/tools/app_package/build_package.py, PyInstaller) sta dentro la cartella del repository: il
# repository è la prima cartella sopra l'eseguibile che ha windows/tools/camera_tests. Da sorgente: la cartella sopra app/.
CONGELATA = bool(getattr(sys, "frozen", False))


def _repo():
    if not CONGELATA:
        return Path(__file__).resolve().parent.parent
    start = Path(sys.executable).resolve().parent
    for base in [start] + list(start.parents)[:6]:
        if (base / "windows" / "tools" / "camera_tests").is_dir():
            return base
    return start


REPO = _repo()
APP = REPO / "app" if CONGELATA else Path(__file__).resolve().parent


@dataclass(frozen=True)
class Kit:
    """Una cartella del kit: «windows» contiene tools/ e camera_private/ (i launcher partono da lì)."""
    nome: str                      # "bench" o "57"
    windows: Path

    @property
    def ct6(self):
        return Path(self.windows) / "tools" / "camera_tests" / "CT6_memory_read_check"

    @property
    def ct1(self):
        return Path(self.windows) / "tools" / "camera_tests" / "CT1_usb_first_contact"

    @property
    def runner(self):
        return self.ct6 / "fx30_run.py"

    @property
    def apply(self):
        return self.ct6 / "fx30_apply.py"

    @property
    def espelli(self):
        return self.ct6 / "fx30_espelli.py"

    @property
    def lister(self):
        return self.ct1 / "ct1_stage2_service.py"


KIT_BENCH = Kit("bench", REPO / "windows")
QUALI = ("runner", "apply", "espelli", "lister")

# Le letture di fx30_run.py che l'app lancia (check_readonly.cmd, dump_info.cmd, dump_info_57.cmd).
LETTURE = {"bench": ("check", "dump"), "57": ("dump57",)}
# fx30_apply.py: il 5.7K in una connessione, senza dump57 (open_gate_apply_57_tutto_senza_dump.cmd), e il ritorno (open_gate_putback_57.cmd)
APPLY_57 = ("apply", "--57", "--con-150", "--con-422-70")      # il pacchetto 5.7K completo: open_gate_apply_57_tutto_senza_dump.cmd
PUTBACK_57 = ("putback", "--57")
# fx30_apply.py: il 3.8K in una connessione, senza dump (open_gate_apply_u19.cmd)
APPLY_4K = ("apply", "--con-u19")                              # il pacchetto 3.8K completo: open_gate_apply_u19.cmd
# fx30_apply.py: il ritorno a stock del 4K (open_gate_putback.cmd) e l'indicatore (screen_mark_57*.cmd)
APPLY_BENCH_FISSI = (("putback",), ("mark-top",), ("mark-bottom",), ("mark-top-putback",), ("mark-bottom-putback",))
# fx30_apply.py: le opzioni del giro e i loro ritorni (cardspeed_apply.cmd, cardspeed_putback.cmd, playback_fix_apply.cmd,
# playback_fix_putback.cmd)
APPLY_OPZIONI = (("cardspeed",), ("cardspeed-putback",), ("playback",), ("playback-putback",))
# il posto per l'NRT XML (nrt_xml_apply.cmd, nrt_xml_putback.cmd): l'app lo offre solo se fx30_apply.py ha i due comandi
APPLY_NRT = (("nrt-xml",), ("nrt-xml-putback",))


def ha_nrt(windows=None):
    """fx30_apply.py della cartella ha i comandi dell'NRT XML (nrt-xml, nrt-xml-putback)?"""
    try:
        testo = Kit("bench", Path(windows) if windows else KIT_BENCH.windows).apply.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return '"nrt-xml"' in testo and '"nrt-xml-putback"' in testo


def _e_kit57(windows):
    """Il fx30_apply.py della cartella ha il giro 5.7K in una connessione (--57, --con-150, --con-422-70)?"""
    f = Kit("57", Path(windows)).apply
    try:
        testo = f.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return all(x in testo for x in ('"--57"', '"--con-150"', '"--con-422-70"', "def one_session_apply"))


def cerca_kit57(ambiente=None):
    """Il 5.7K: la stessa cartella windows/ (Kit «57»), se il suo fx30_apply.py ha il giro in una connessione; altrimenti None (i profili
    5.7K restano spenti)."""
    return Kit("57", KIT_BENCH.windows) if _e_kit57(KIT_BENCH.windows) else None


# I prompt del kit (input() li stampa senza a capo). Firmware e YES sono uguali in tutti i comandi; l'espulsione dell'app
# (fx30_espelli.py --solo) non fa domande. Sono le SOLE risposte che l'app manda su stdin.
PROMPT_FIRMWARE = "Firmware version in the camera's menu: "
PROMPT_YES = "Type YES to write to the camera's memory: "
PROMPTS = (PROMPT_FIRMWARE, PROMPT_YES)
ESPELLI_SOLO = ("--solo",)                           # fx30_espelli.py --solo (espelli_camera_solo.cmd): l'espulsione e basta

# Lo stesso criterio di fx30_apply.usb_state (un test controlla che l'espressione sia ancora quella del kit).
RE_USB = r"libusb sees: (\d+) Sony mass-storage device\(s\).*?, (\d+) Sony service device\(s\)"
NO_LIBUSB = "pyusb found no libusb library"
RAM_DISK = "a result file is already on the RAM disk"


def prepara_percorsi():
    """Con -I la cartella dello script non è in sys.path: si aggiunge quella dell'app (i moduli del kit li carica moduli_kit)."""
    if str(APP) not in sys.path:
        sys.path.insert(0, str(APP))


# ------------------------------------------------------------ funzioni di sola lettura del kit

_MODULI = {}                    # (nome, cartella) -> (ct1_common, fx30_apply, fx30_run) di quel kit


def _del_kit(m):
    f = getattr(m, "__file__", None)
    return bool(f) and "camera_tests" in Path(f).parts


def moduli_kit(kt=None):
    """(ct1_common, fx30_apply, fx30_run) del kit `kt` (quello di integrazione se None): importati solo per le funzioni pure
    elencate sopra. Nessuno dei tre apre la USB all'import (un test controlla che dopo l'import 'usb' e 'pmca' non siano caricati).
    I moduli dei due kit hanno gli stessi nomi: ognuno si carica da solo (sys.path e sys.modules rimessi com'erano), così le
    funzioni di un kit leggono sempre la SUA camera_private."""
    kt = kt or KIT_BENCH
    chiave = (kt.nome, str(kt.windows))
    if chiave in _MODULI:
        return _MODULI[chiave]
    altri = {n: m for n, m in list(sys.modules.items()) if m is not None and _del_kit(m)}
    for n in altri:
        del sys.modules[n]
    percorso = list(sys.path)
    sys.path[:0] = [str(kt.ct1), str(kt.ct6)]
    try:
        import ct1_common
        import fx30_apply
        import fx30_run
        mod = (ct1_common, fx30_apply, fx30_run)
    finally:
        for n, m in list(sys.modules.items()):
            if m is not None and _del_kit(m):
                del sys.modules[n]
        sys.path[:] = percorso
        sys.modules.update(altri)
    _MODULI[chiave] = mod
    return mod


def radice_privata(kt=None):
    k_common, _, _ = moduli_kit(kt)
    return Path(k_common.PRIVATE_ROOT)


def sessioni(kt=None):
    """fx30_apply.sessions(): (cartella, manifest), la più recente per prima."""
    _, k_apply, _ = moduli_kit(kt)
    return k_apply.sessions()


def nomi_cartelle(kt=None):
    root = radice_privata(kt)
    if not root.is_dir():
        return set()
    return {p.name for p in root.iterdir() if p.is_dir() and p.name.startswith("CT6_")}


def espulsione_provata(kt=None):
    """La prova espelli_camera è riuscita? Lo stesso criterio di fx30_espelli.proven(): una cartella CT6_..._espelli di questo kit
    con il dump col cavo attaccato riuscito. Il nome della cartella, o None."""
    for folder, man in sessioni(kt):
        if (((man or {}).get("results") or {}).get("espelli") or {}).get("dump_ok"):
            return folder.name
    return None


def ultimo_check(kt=None):
    """fx30_apply.last_check(): la stessa guardia che usa l'apply di quel kit. (nome cartella, ready?) o None."""
    _, k_apply, _ = moduli_kit(kt)
    return k_apply.last_check()


# ------------------------------------------------------------ le fasce cinema: windows/tools/cinema/fasce.json

FASCE_JSON = KIT_BENCH.windows / "tools" / "cinema" / "fasce.json"
KIT_DEL_FILE = {"3.8K": "bench", "5.7K": "57"}                  # il campo "kit" di una voce: la base
SCRIPT_DEL_FILE = {"fx30_apply.py": "apply", "fx30_run.py": "runner"}
AZIONI_FASCIA = ("apply", "schermo", "putback", "putback_schermo")
SENZA_DUMP = "--no-movie-session"                  # l'opzione documentata del kit: niente lettura di chiusura (niente dump di default)
_FASCE = {}


# il nome che il comando di ogni azione deve avere (fx30_apply.py: bandNNN..., band57-NNN...; una voce di prova ratioNN, con il ritorno
# suo o quello dell'open gate)
COMANDO_DELLA_FASCIA = {"apply": r"band(?:57-)?\d{3}|ratio\d{2}", "schermo": r"band(?:57-)?\d{3}-screen",
                        "putback": r"band(?:57-)?\d{3}-putback|ratio\d{2}-putback|putback",
                        "putback_schermo": r"band(?:57-)?\d{3}-screen-putback"}
SEGNAPOSTO = ("{firmware}",)                       # nella verifica: la versione la mette l'app (la chiede come i launcher)
CARTELLA_SCRIPT = ("tools", "camera_tests", "CT6_memory_read_check")


def _filtra(argomenti):
    """Gli argomenti che contano per il confronto: niente variabili del .cmd (%*, %FWV%), --go / --firmware-shown e la versione."""
    return [x for x in argomenti if not x.startswith("%") and x not in ("--go", "--firmware-shown") + SEGNAPOSTO]


def riga_del_launcher(windows, cmd):
    """(script, argomenti) della riga di un launcher .cmd del kit che lancia uno script di CT6_memory_read_check, o None. Le variabili
    (%*, %FWV%) e --go / --firmware-shown delle letture non contano: l'app le mette da sé."""
    try:
        testo = (Path(windows) / cmd).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    for riga in reversed(testo.splitlines()):
        m = re.search(r'CT6_memory_read_check[\\/](fx30_\w+\.py)"\s*(.*)$', riga)
        if m:
            return m.group(1), _filtra(m.group(2).split())
    return None


def argv_della_voce(argv):
    """(script, argomenti) di un argv di fasce.json, o (None, perché no). Due forme: quella del manifest, con le opzioni del Python
    del launcher e il percorso dalla windows/ del kit (["-I", "-B", "tools\\camera_tests\\CT6_memory_read_check\\fx30_apply.py",
    "band166"]), e quella corta (["fx30_apply.py", "band166"])."""
    argv = [str(x) for x in argv]
    while argv and argv[0] in ("-I", "-B"):
        argv = argv[1:]
    if not argv:
        return None, "argv vuoto"
    parti = [x for x in re.split(r"[\\/]", argv[0]) if x]
    if len(parti) > 1 and tuple(parti[:-1]) != CARTELLA_SCRIPT:
        return None, "%s non è uno script di CT6_memory_read_check" % argv[0]
    if parti[-1] not in SCRIPT_DEL_FILE:
        return None, "%s non è uno script che l'app lancia" % parti[-1]
    return parti[-1], argv[1:]


def passi_del_comando(kt, comando):
    """I passi di scrittura che il comando `comando` di fx30_apply.py scrive nel kit `kt` (il suo STEPS), o None se il kit non lo ha
    (per esempio una fascia generata con i pin rifiutati da fx30_run.py: il kit non apre i suoi comandi)."""
    try:
        passi = moduli_kit(kt)[1].STEPS.get(comando)
    except Exception:                                  # un kit che non si importa: nessun comando
        return None
    return tuple(passi) if passi else None


def _controlla_azione(kt, azione, a):
    """(argomenti per lo script, passi, problema): problema è None se l'azione di una fascia è la riga del suo launcher (con
    --no-movie-session in più, facoltativo, per apply e schermo) e il comando c'è nel kit, altrimenti perché no."""
    if not isinstance(a, dict) or not isinstance(a.get("argv"), list) or not a.get("argv") or not isinstance(a.get("cmd"), str):
        return None, None, "%s: manca cmd o argv" % azione
    if "/" in a["cmd"] or "\\" in a["cmd"]:
        return None, None, "%s: il launcher %s non è un nome di file" % (azione, a["cmd"])
    script, argomenti = argv_della_voce(a["argv"])
    if script is None:
        return None, None, "%s: %s" % (azione, argomenti)
    argomenti = _filtra(argomenti)                     # --go, --firmware-shown e la versione li mette l'app (solo nelle letture)
    if set(argomenti) & VIETATI:
        return None, None, "%s: argomenti vietati %s" % (azione, sorted(set(argomenti) & VIETATI))
    riga = riga_del_launcher(kt.windows, a["cmd"])
    if riga is None:
        return None, None, "%s: il launcher %s non c'è nella cartella del kit" % (azione, a["cmd"])
    if azione in ("apply", "schermo") and argomenti[-1:] == [SENZA_DUMP]:
        argomenti = argomenti[:-1]
    if (script, argomenti) != riga:
        return None, None, "%s: argv %s non è la riga di %s (%s %s)" % (azione, a["argv"], a["cmd"], riga[0], " ".join(riga[1]))
    if script == "fx30_run.py":
        if len(argomenti) != 1 or argomenti[0] not in LETTURE.get(kt.nome, ()):
            return None, None, "%s: la lettura %s non è una di quelle che l'app lancia" % (azione, argomenti)
        return tuple(argomenti), (), None
    if not argomenti:
        return None, None, "%s: manca il comando di fx30_apply.py" % azione
    if azione in COMANDO_DELLA_FASCIA and not re.fullmatch(COMANDO_DELLA_FASCIA[azione], argomenti[0]):
        return None, None, "%s: %s non è un comando della fascia (%s)" % (azione, argomenti[0], COMANDO_DELLA_FASCIA[azione])
    passi = passi_del_comando(kt, argomenti[0])
    if passi is None:
        return None, None, "%s: il kit non ha il comando %s" % (azione, argomenti[0])
    # niente lettura di chiusura (niente dump di default): nel kit di questa cartella le fasce la fanno se non c'è l'opzione; in quello
    # del 5.7K è già spenta di suo (l'opzione resta accettata)
    return tuple(argomenti) + ((SENZA_DUMP,) if azione in ("apply", "schermo") else ()), passi, None


def fasce(path=None, kit57=None):
    """Le voci di fasce.json, ognuna con "_kit" ("bench" o "57"), "_windows" (la cartella da cui si lancia), "_argv" e "_passi"
    (per azione: gli argomenti che l'app dà a fx30_apply.py e i passi che il kit scrive), "_verifica" (gli argomenti della lettura) e
    "_problema" (None se ogni azione è la riga del suo launcher e il kit ha il comando; altrimenti perché la scheda resta spenta).
    Il file manca: lista vuota."""
    path = Path(path or FASCE_JSON)
    kit57 = kit57 if kit57 is not None else cerca_kit57()
    try:
        chiave = (str(path), path.stat().st_mtime_ns, str(kit57.windows) if kit57 else None)
    except OSError:
        return []
    if chiave in _FASCE:
        return _FASCE[chiave]
    try:
        dati = json.loads(path.read_text(encoding="utf-8"))
        voci = list(dati.get("fasce") or [])
    except (OSError, ValueError, AttributeError):
        return []
    out = []
    for v in voci:
        if not isinstance(v, dict):
            continue
        v = dict(v)
        nome_kit = KIT_DEL_FILE.get(v.get("kit"))
        kt = KIT_BENCH if nome_kit == "bench" else kit57 if nome_kit == "57" else None
        v["_kit"], v["_windows"] = nome_kit, kt.windows if kt else None
        v["_argv"], v["_passi"], v["_verifica"] = {}, {}, None
        if nome_kit is None:
            v["_problema"] = "kit sconosciuto: %s" % v.get("kit")
        elif kt is None:
            v["_problema"] = "il kit non ha il 5.7K"
        else:
            azioni = v.get("azioni") or {}
            problemi = ["manca l'azione %s" % k for k in ("apply", "putback") if k not in azioni]
            for k in AZIONI_FASCIA:
                if k not in azioni:
                    continue
                argomenti, passi, problema = _controlla_azione(kt, k, azioni[k])
                if problema:
                    problemi.append(problema)
                elif not passi:
                    problemi.append("%s: non è un comando di fx30_apply.py" % k)
                else:
                    v["_argv"][k], v["_passi"][k] = argomenti, passi
            argomenti, _, problema = _controlla_azione(kt, "verifica", v.get("verifica"))
            if problema:
                problemi.append(problema)
            elif argomenti and argomenti[0] in ("dump", "dump57"):
                v["_verifica"] = argomenti[0]
            else:
                problemi.append("verifica: deve essere il dump (la lettura in MOVIE), non %s" % (argomenti,))
            v["_problema"] = "; ".join(problemi) or None
        out.append(v)
    _FASCE.clear()
    _FASCE[chiave] = out
    return out


def firmware_del_kit(kt=None):
    _, _, k_run = moduli_kit(kt)
    return k_run.FIRMWARE


def descrizione_passo(k, kt=None):
    _, _, k_run = moduli_kit(kt)
    return k_run.WRITE_STEPS[k][2]


def fatti(man):
    """I fatti "s3" di un manifest (o None)."""
    res = (man or {}).get("results", {})
    return (res.get("ct6", {}).get("result") or {}).get("s3")


def ha_risultato(man):
    return bool((((man or {}).get("results") or {}).get("ct6") or {}).get("result"))


def ultima_con_risultato(kits):
    """Fra i kit dati: (kit, nome cartella) della sessione salvata più recente che ha preso un risultato (quello che può essere
    ancora sul disco RAM della camera), o (None, None). Le cartelle si chiamano CT6_<ora UTC>_...: il nome dice l'ordine."""
    meglio = (None, None)
    for kt in kits:
        for folder, man in sessioni(kt):
            if not ha_risultato(man):
                continue
            if meglio[1] is None or folder.name > meglio[1]:
                meglio = (kt, folder.name)
            break
    return meglio


def allinea(dest, kits):
    """Prima di una sessione dal kit `dest`: le cartelle CT6_ degli altri kit più nuove dell'ultima di `dest` si copiano nella sua
    camera_private, così il risultato che l'ultima sessione ha lasciato sul disco RAM è uno che `dest` riconosce e cancella. Copia solo
    cartelle di sessione con un risultato nel manifest.json, più nuove della sua più nuova CON un risultato; non sovrascrive niente.
    Restituisce i nomi copiati. Nessuna USB."""
    radice = radice_privata(dest)
    proprie = nomi_cartelle(dest)
    # il confronto è con la sua cartella più nuova CON un risultato (quella che il kit guarda per cancellare il disco RAM), non con la
    # più nuova in assoluto: una sessione fermata prima del risultato non dice cosa c'è sul disco RAM 
    ultima = next((f.name for f, man in sessioni(dest) if ha_risultato(man)), "")
    copiate = []
    for kt in kits:
        if kt is None or (kt.nome, str(kt.windows)) == (dest.nome, str(dest.windows)):
            continue
        sorgente = radice_privata(kt)
        if not sorgente.is_dir():
            continue
        for p in sorted(sorgente.iterdir()):
            if not (p.is_dir() and p.name.startswith("CT6_") and p.name > ultima and (p / "manifest.json").is_file()):
                continue
            if p.name in proprie or (radice / p.name).exists():
                continue
            try:                                        # solo le sessioni con un risultato: le altre non dicono cosa c'è sul disco RAM
                if not ha_risultato(json.loads((p / "manifest.json").read_text(encoding="utf-8"))):
                    continue
            except (OSError, ValueError):
                continue
            radice.mkdir(parents=True, exist_ok=True)
            shutil.copytree(p, radice / p.name)
            copiate.append(p.name)
    return sorted(copiate)


# ------------------------------------------------------------ i comandi

def ammessi(nome, quale):
    """Gli argomenti che l'app può dare a uno script del kit `nome` (gli stessi dei launcher). Le fasce vengono da fasce.json, solo le
    azioni che sono la riga del loro launcher."""
    if (nome, quale) == ("bench", "espelli"):
        return {ESPELLI_SOLO}
    out = set()
    if (nome, quale) == ("57", "apply"):
        out = {APPLY_57, PUTBACK_57}
    elif (nome, quale) == ("bench", "apply"):
        out = set(APPLY_BENCH_FISSI) | set(APPLY_OPZIONI) | {APPLY_4K} | (set(APPLY_NRT) if ha_nrt() else set())
    if quale == "apply":
        for v in fasce():
            if v["_kit"] == nome and not v["_problema"]:
                out |= set(v["_argv"].values())
    return out


@dataclass(frozen=True)
class Comandi:
    """Dove sono gli script che l'app lancia: quelli del kit (kit57 è None se il kit non ha il 5.7K)."""
    env: dict = field(default=None, hash=False, compare=False)
    kit57: Kit = None

    def __post_init__(self):
        if self.kit57 is not None and self.kit57.nome != "57":
            raise ValueError("il kit 5.7K deve chiamarsi 57")

    def kit(self, nome):
        """Il Kit da cui l'app legge sessioni e verdetti per quel nome (None se manca)."""
        return KIT_BENCH if nome == "bench" else self.kit57 if nome == "57" else None

    def kits(self):
        return [kt for kt in (KIT_BENCH, self.kit57) if kt is not None]

    def ha(self, nome):
        return self.kit(nome) is not None

    def script(self, nome, quale):
        if quale not in QUALI:
            raise ValueError(quale)
        kt = self.kit(nome)
        if kt is None:
            raise ValueError("kit %s non trovato" % nome)
        return getattr(kt, quale)

    def cartella(self, nome):
        """La cartella da cui partono i processi (come i launcher: windows/)."""
        return str(self.kit(nome).windows)

    def ambiente(self, nome):
        return self.env


def comandi_reali():
    return Comandi(env=None, kit57=cerca_kit57())


def _py(script, *args):
    """-I -B come i launcher; -X utf8 perché il kit scriva in UTF-8 anche in una pipe (su Windows sarebbe cp1252: le domande con
    «sì» dell'espulsione e le righe italiane arriverebbero storpiate); -u perché ogni riga arrivi subito, intera, e non a pezzi di
    8 KB (-I ignora PYTHONUNBUFFERED). Le opzioni dell'interprete non cambiano niente del kit."""
    return [interprete(), "-I", "-B", "-u", "-X", "utf8", str(script)] + list(args)


def interprete():
    """Il Python che lancia il kit: quello di questo processo (il venv del kit, come i launcher). Nell'app impacchettata: il venv del kit
    se c'è (lo stesso dei launcher), altrimenti l'eseguibile stesso, che con quegli argomenti fa da Python (fx30_app.come_python)."""
    if not CONGELATA:
        return sys.executable
    v = REPO / ("windows/.venv/Scripts/python.exe" if os.name == "nt" else "macos/.venv/bin/python" if sys.platform == "darwin"
                else "linux/.venv/bin/python")
    return str(v) if v.is_file() else sys.executable


def cmd_lettura(k, which, versione, nome="bench"):
    """check_readonly.cmd / dump_info.cmd / dump_info_57.cmd: fx30_run.py check|dump|dump57 --go --firmware-shown <testo scritto
    dall'utente>, dal kit `nome`."""
    if which not in LETTURE.get(nome, ()):
        raise ValueError("solo le letture dei launcher (%s): l'app non lancia passi di scrittura con fx30_run.py" % ", ".join(LETTURE.get(nome, ())))
    if not isinstance(versione, str):
        raise TypeError("la versione è il testo scritto dall'utente")
    return _py(k.script(nome, "runner"), which, "--go", "--firmware-shown", versione)


VIETATI = {"--writes-memory", "--variant-b", "--no-screen", "--no-meta", "--dry-run", "--selftest", "--poi-dump", "--espelli",
           "--420", "--replug", "--movie-check", "--go", "--clear-result", "--remove-library", "--remove-only"}


def cmd_kit(k, nome, quale, argomenti):
    """Un comando di scrittura (o l'espulsione) di un launcher: lo script `quale` del kit `nome` con gli argomenti, solo se sono
    quelli di un launcher (ammessi)."""
    argomenti = tuple(argomenti)
    if quale in ("runner", "lister") or set(argomenti) & VIETATI or argomenti not in ammessi(nome, quale):
        raise ValueError("comando non ammesso per il kit %s: %s %r" % (nome, quale, argomenti))
    return _py(k.script(nome, quale), *argomenti)


def cmd_lista(k, nome="bench"):
    return _py(k.script(nome, "lister"), "--list")


def cmd_dry_run(nome, quale, argomenti, kt):
    """Prova a vuoto, sempre con un kit VERO: --dry-run non manda niente a nessun dispositivo."""
    if tuple(argomenti) not in ammessi(nome, quale):
        raise ValueError("argomenti non ammessi: %r" % (argomenti,))
    return _py(getattr(kt, quale), *argomenti, "--dry-run")


def cmd_selftest(which, kt):
    if which not in LETTURE[kt.nome]:
        raise ValueError(which)
    return _py(kt.runner, which, "--selftest")


def stato_usb_da_testo(out):
    """Dall'uscita di ct1_stage2_service.py --list: disco, servizio, non_vista, libusb_mancante o sconosciuto."""
    if NO_LIBUSB in out:
        return "libusb_mancante"
    m = re.search(RE_USB, out)
    if not m:
        return "sconosciuto"
    msc, srv = int(m.group(1)), int(m.group(2))
    if msc == 1 and srv == 0:
        return "disco"
    if srv:
        return "servizio"
    return "non_vista" if msc == 0 else "troppe"


def leggi_stato_usb(k, timeout=60):
    """Lancia il lister (solo elenco, non manda niente) e dice lo stato. Da NON chiamare mentre un processo del kit è vivo."""
    try:
        r = subprocess.run(cmd_lista(k), capture_output=True, cwd=str(Path(k.script("bench", "lister")).parent), env=k.ambiente("bench"),
                           timeout=timeout, stdin=subprocess.DEVNULL, **_senza_console())
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "sconosciuto", str(exc)
    out = (r.stdout + r.stderr).decode("utf-8", "replace")
    return stato_usb_da_testo(out), out


# macOS keeps its own mass-storage driver on the camera and only root may take the camera over from it. As in desktop/open_gate_window.py,
# the app never runs as root: each kit process that talks to the camera runs in a root shell through sudo, with the password the user typed
# for this run on its standard input (-k: always asked, so the password never reaches the kit), and that shell gives the saved sessions
# back to the user at the end (also after Ctrl+C).
AS_ROOT = ('trap : INT; private=$1; shift; "$@"; status=$?\n'
           '[ -d "$private" ] && chown -R "$SUDO_UID:$SUDO_GID" "$private"; exit $status')
SUDO_RIFIUTA = ("Sorry, try again", "incorrect password", "a password is required")


def con_sudo(cmd, private):
    """Il comando in una shell di root con sudo (macOS): la password va su stdin per prima (Processo(password=...))."""
    return ["sudo", "-k", "-S", "-p", "", "--", "/bin/bash", "-c", AS_ROOT, "run", str(private)] + list(cmd)


def _senza_console():
    """Processo in un gruppo suo: un Ctrl+C nel terminale dell'app non arriva al kit (che potrebbe essere a metà di un passo).
    Su Windows anche senza finestra di console: lanciato dall'app impacchettata (programma a finestra) un python.exe ne aprirebbe una
    a ogni giro e a ogni controllo della camera. Il kit legge e scrive solo dalle pipe, la console non gli serve."""
    if os.name == "nt":
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW}
    return {"start_new_session": True}


# ------------------------------------------------------------ un processo del kit

class Processo:
    """Un sottoprocesso del kit. stdout (con stderr) letto da un thread a pezzi appena arrivano, decodificato utf-8 con
    errors="replace"; le righe e i prompt senza a capo arrivano come eventi."""

    def __init__(self, cmd, cwd=None, env=None, con_stdin=False, password=None):
        self.cmd = list(cmd)
        self.p = subprocess.Popen(self.cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  stdin=subprocess.PIPE if con_stdin or password is not None else subprocess.DEVNULL, bufsize=0,
                                  **_senza_console())
        self.sudo = password is not None
        self.sudo_rifiutata = False
        if password is not None:                         # sudo -S legge la prima riga di stdin; il resto va al kit
            self.p.stdin.write((password + "\n").encode("utf-8"))
            self.p.stdin.flush()
        self.coda = queue.Queue()
        self.parziale = ""
        self.testo = []              # tutto quello che il processo ha stampato
        self.prompt = None           # il prompt che il processo sta aspettando ora (None: nessuno)
        self.inviati = []            # (prompt, testo) mandati su stdin
        self.rc = None
        self.terminato_da_app = False
        self.ultimo_testo = time.monotonic()  # quando il processo ha stampato l'ultima volta
        self._t = threading.Thread(target=self._leggi, daemon=True)
        self._t.start()

    def _leggi(self):
        dec = codecs.getincrementaldecoder("utf-8")(errors="replace")
        fd = self.p.stdout.fileno()
        while True:
            try:
                b = os.read(fd, 4096)
            except OSError:
                b = b""
            if not b:
                break
            s = dec.decode(b)
            self.ultimo_testo = time.monotonic()         # a ogni pezzo: «da quanto non stampa» conta dall'ultimo, non dall'avvio
            if self.sudo and not self.sudo_rifiutata and any(x in s for x in SUDO_RIFIUTA):
                self.sudo_rifiutata = True                   # sudo non ha preso la password: non la richiede, si ferma
                try:
                    self.p.stdin.close()
                except OSError:
                    pass
            if s:
                self.coda.put(("testo", s))
        rest = dec.decode(b"", final=True)
        if rest:
            self.coda.put(("testo", rest))
        self.coda.put(("fine", self.p.wait()))

    def eventi(self):
        """Gli eventi arrivati finora: ("riga", testo), ("prompt", testo), ("fine", codice)."""
        out = []
        while True:
            try:
                kind, val = self.coda.get_nowait()
            except queue.Empty:
                return out
            if kind == "fine":
                if self.parziale:
                    out.append(("riga", self.parziale))
                    self.parziale = ""
                self.rc = val
                self.prompt = None
                out.append(("fine", val))
                continue
            self.testo.append(val)
            self.parziale += val.replace("\r\n", "\n")
            while "\n" in self.parziale:
                riga, self.parziale = self.parziale.split("\n", 1)
                out.append(("riga", riga.rstrip("\r")))
            for p in PROMPTS:
                if self.parziale.endswith(p):
                    self.prompt = p
                    out.append(("riga", self.parziale))
                    out.append(("prompt", p))
                    self.parziale = ""
                    break

    def vivo(self):
        return self.rc is None

    def sembra_una_domanda(self, secondi=20.0):
        """Il kit ha stampato una riga che finisce come una domanda di input() («: » o «? », con lo spazio) senza a capo, e da `secondi`
        non stampa altro: forse aspetta una risposta che l'app non conosce (nessuno dei PROMPTS). Un pezzo di riga senza lo spazio finale
        (per esempio «Passo 3 (L19):» di una riga ancora da finire) non lo è. L'app non risponde: lo dice e lascia interrompere."""
        return (self.vivo() and self.prompt is None and self.parziale.endswith((": ", "? ")) and self.parziale.strip()
                and time.monotonic() - self.ultimo_testo > secondi)

    def invia(self, testo):
        """Scrive su stdin il testo e un a capo. Solo se il processo sta aspettando un prompt; poi il prompt è consumato."""
        if self.prompt is None or self.p.stdin is None:
            raise RuntimeError("il kit non sta aspettando una risposta: niente è stato scritto")
        if not isinstance(testo, str) or "\n" in testo or "\r" in testo:
            raise ValueError("una riga sola, così come è stata scritta")
        prompt, self.prompt = self.prompt, None
        self.inviati.append((prompt, testo))
        self.p.stdin.write((testo + "\n").encode("utf-8"))
        self.p.stdin.flush()

    def termina(self):
        """Ferma il processo (solo quando il kit aspetta una risposta: nessun passo è a metà)."""
        self.terminato_da_app = True
        try:
            self.p.terminate()
        except OSError:
            pass

    def tutto(self):
        return "".join(self.testo)
