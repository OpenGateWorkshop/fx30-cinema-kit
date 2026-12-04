"""La lingua dell'app: l'inglese è la lingua principale, l'italiano resta. t(testo) prende il testo italiano e
restituisce quello della lingua scelta; un testo senza traduzione resta com'è.

Come traduce (lingua_en.EN: testo italiano -> testo inglese, con gli stessi segnaposto %s/%d/...):
  1. il testo intero, se è una voce del dizionario;
  2. un testo nato da un modello con segnaposto («Ultimo giro salvato: %s, %s. ...»): il modello diventa un'espressione regolare, i valori
     presi dal testo si traducono a loro volta e vanno nel modello inglese;
  3. altrimenti, i pezzi conosciuti dentro il testo (i testi composti con +), dal più lungo.
La finestra passa da qui tutto quello che mostra (traduci(vista)); il motore e i test restano in italiano.

La lingua: FX30_LINGUA=it|en, altrimenti il file lingua.txt accanto a questo (lo scrive la scelta nell'app), altrimenti l'inglese."""
import os
import re
import sys
from pathlib import Path

FILE = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent) / "lingua.txt"
LINGUE = (("en", "English"), ("it", "Italiano"))


def _iniziale():
    e = os.environ.get("FX30_LINGUA", "")
    if e:
        return "it" if e.lower().startswith("it") else "en"
    try:
        return "it" if FILE.read_text(encoding="utf8").strip().lower().startswith("it") else "en"
    except OSError:
        return "en"


LINGUA = _iniziale()
try:
    from lingua_en import EN
except ImportError:                                   # senza il dizionario l'app resta in italiano
    EN = {}
try:
    from lingua_en import PEZZI as _PEZZI_FISSI       # pezzi brevi tradotti dovunque compaiano (titoli dei comandi dentro le frasi)
except ImportError:
    _PEZZI_FISSI = {}

_SEGNO = re.compile(r"%(?:\([^)]*\))?[-#0 +]*\d*(?:\.\d+)?[sdfrx]")
_MODELLI, _PEZZI, _DENTRO = [], [], []


def _prepara():
    if _MODELLI or _PEZZI:
        return
    for it, en in EN.items():
        if _SEGNO.search(it):
            parti = _SEGNO.split(it.replace("%%", "\0"))
            rx = "(.+?)".join(re.escape(p.replace("\0", "%")) for p in parti)
            modello = _SEGNO.sub("{}", en.replace("{", "{{").replace("}", "}}")).replace("%%", "%")
            _MODELLI.append((re.compile(rx + r"\Z", re.S), modello))
            if parti[-1] and len(it) >= 12:          # finisce con un testo fisso: si può cercare anche dentro un testo composto
                _DENTRO.append((re.compile(rx, re.S), modello))
        elif len(it) >= 12:                           # solo frasi: una parola sola dentro un testo italiano lo renderebbe misto
            _PEZZI.append((it, en))
    _PEZZI.extend(_PEZZI_FISSI.items())
    _MODELLI.sort(key=lambda m: -len(m[0].pattern))
    _PEZZI.sort(key=lambda p: -len(p[0]))


def imposta(lingua, salva=False):
    """Cambia la lingua; con salva=True la ricorda per le volte dopo (lingua.txt)."""
    global LINGUA
    LINGUA = "it" if str(lingua).lower().startswith("it") else "en"
    if salva:
        try:
            FILE.write_text(LINGUA + "\n", encoding="utf8")
        except OSError:
            pass


def t(testo):
    if LINGUA == "it" or not isinstance(testo, str) or not testo.strip():
        return testo
    if testo in EN:
        return EN[testo]
    _prepara()
    for rx, en in _MODELLI:
        m = rx.match(testo)
        if m:
            try:
                return en.format(*(t(g) for g in m.groups()))
            except (IndexError, KeyError, ValueError):
                break
    out = testo
    for rx, en in _DENTRO:                            # i modelli dentro un testo composto («...; lo schermo (%s) a parte, ...»)
        out = rx.sub(lambda m, en=en: en.format(*(t(g) for g in m.groups())), out)
    for it, en in _PEZZI:
        if it in out:
            out = out.replace(it, en)
    return out


def traduci(obj):
    """Ogni testo dentro una vista (dizionari, liste, tuple): le chiavi restano come sono."""
    if LINGUA == "it":
        return obj
    if isinstance(obj, str):
        return t(obj)
    if isinstance(obj, dict):
        return {k: traduci(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [traduci(x) for x in obj]
    if isinstance(obj, tuple):
        return tuple(traduci(x) for x in obj)
    return obj
