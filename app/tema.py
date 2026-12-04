"""L'aspetto della finestra: colori, spaziature, font.

Solo aspetto: nessuna logica del flusso. I font (Sofia Sans per i testi, Red Hat Mono per nomi, numeri e percorsi, licenza OFL in
app/font/OFL.txt) si registrano per il solo processo dell'app: su Windows con AddFontResourceExW(FR_PRIVATE), su Linux con
FcConfigAppFontAddFile di fontconfig (oppure sono già in ~/.local/share/fonts, copiati da linux/setup.sh). Se non si può, la
finestra usa i font di sistema: stessa disposizione, solo un altro disegno delle lettere.
"""
import re
import sys
from pathlib import Path
from lingua import t  # noqa: E402,F401  (la lingua: T.t nei testi della finestra)

FONT_DIR = Path(__file__).resolve().parent / "font"
FILE_FONT = ("SofiaSans-Regular.ttf", "SofiaSans-SemiBold.ttf", "RedHatMono-Regular.ttf", "RedHatMono-SemiBold.ttf")

# --- colori (theme.rs) -------------------------------------------------------------------------------------------
BG = "#121315"            # fondo della finestra
PANEL = "#17181B"         # schede
PANEL_2 = "#1C1D21"       # schede dentro le schede, finestre
HEAD = "#1B1C20"          # barra in alto e in basso
SELECTED = "#26282E"      # bottone secondario
HOVER = "#33363D"
PRESSED = "#3C4048"
FIELD = "#0C0D0F"         # campi di testo, registro
LINE = "#2B2D32"
LINE_STRONG = "#45484F"
TEXT = "#ECEBE7"
MUTED = "#A3A29C"
VALUE = "#C9C8C3"
DIM = "#8A8984"           # testo di un bottone spento
OFF_FILL = "#26282D"      # fondo di un bottone primario spento
LIGHT = "#E4DFD2"         # bottone primario
LIGHT_HOVER = "#F1ECDF"
ON_PRIMARY = "#15140F"
ON_LIGHT = "#0E1B14"      # testo sui chip pieni chiari (verde, ambra, blu)
GREEN = "#49B077"
GREEN_TEXT = "#4FB57E"
GREEN_BG = "#1B2E22"
RED = "#B9382E"
RED_TEXT = "#E87065"
RED_BG = "#2E1A18"
AMBER = "#D99A3A"
AMBER_BG = "#2E2416"
GOLD = "#E0B84A"
BLUE = "#7FA9CC"

# Le parole di colore del motore -> colore del testo, del riempimento pieno e del suo inchiostro, del fondo tenue.
TINTE = {
    "verde": {"testo": GREEN_TEXT, "pieno": GREEN, "inchiostro": ON_LIGHT, "tenue": GREEN_BG},
    "rosso": {"testo": RED_TEXT, "pieno": RED, "inchiostro": "#FFFFFF", "tenue": RED_BG},
    "arancio": {"testo": AMBER, "pieno": AMBER, "inchiostro": ON_LIGHT, "tenue": AMBER_BG},
    "neutro": {"testo": TEXT, "pieno": LINE_STRONG, "inchiostro": TEXT, "tenue": PANEL_2},
}


def tinta(colore):
    return TINTE.get(colore, TINTE["neutro"])


# --- misure ------------------------------------------------------------------------------------------------------
# Compatte: testo a 10 punti, bottoni alti 32.
SP_XS, SP_S, SP_M, SP_L, SP_XL, SP_XXL = 3, 6, 9, 12, 16, 22
MIN_TARGET = 32           # altezza di ciò che si clicca
RAGGIO = 5                # angoli dei bottoni
RAGGIO_SCHEDA = 7         # angoli delle schede
RAGGIO_CHIP = 4

PT_CORPO = 10
PT_PICCOLO = 9
PT_BADGE = 8
PT_SEZIONE = 8
PT_TITOLO = 15
PT_MARCHIO = 11
PT_SCHEDA = 12            # titolo di una scheda-profilo
PT_VOCE = 11              # la voce del menu sulla scheda
PT_GRANDE = 22
PT_CAMPO = 12
PT_LOG = 8
PT_TABELLA = 9             # le tabelle menu -> file e peso del file

_registrati = None


def registra_font():
    """Rende disponibili Sofia Sans e Red Hat Mono al solo processo dell'app. Va chiamata prima di creare Tk().
    Restituisce i file registrati (lista vuota se non si è potuto: si useranno i font di sistema). Mai un'eccezione."""
    global _registrati
    if _registrati is not None:
        return _registrati
    _registrati = []
    file = [FONT_DIR / n for n in FILE_FONT if (FONT_DIR / n).is_file()]
    try:
        if sys.platform == "win32":
            import ctypes
            gdi = ctypes.WinDLL("gdi32")
            FR_PRIVATE = 0x10                       # solo per questo processo: niente installato nel sistema
            for f in file:
                if gdi.AddFontResourceExW(ctypes.c_wchar_p(str(f)), FR_PRIVATE, None) > 0:
                    _registrati.append(f.name)
        elif sys.platform.startswith("linux"):
            import ctypes
            import ctypes.util
            nome = ctypes.util.find_library("fontconfig") or "libfontconfig.so.1"
            fc = ctypes.CDLL(nome)
            fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            for f in file:
                if fc.FcConfigAppFontAddFile(None, str(f).encode()):
                    _registrati.append(f.name)
    except Exception:                               # niente font nostri: si va avanti con quelli di sistema
        pass
    return _registrati


class Font:
    """I tkfont.Font della finestra, con il ripiego sui font di sistema se Sofia Sans o Red Hat Mono non ci sono."""

    def __init__(self, tkfont, root):
        famiglie = set(tkfont.families(root))
        testo = next((f for f in ("Sofia Sans", "Segoe UI", "Cantarell", "DejaVu Sans", "Helvetica") if f in famiglie), "TkDefaultFont")
        mono = next((f for f in ("Red Hat Mono", "Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Courier New") if f in famiglie),
                    "TkFixedFont")

        def semi(base):
            # Su Windows il semibold è una famiglia a sé («Sofia Sans SemiBold»); su Linux è uno stile: si chiede il grassetto.
            return (base + " SemiBold", "normal") if base + " SemiBold" in famiglie else (base, "bold")

        st, sw = semi(testo)
        mt, mw = semi(mono)
        self.nostri = testo == "Sofia Sans" and mono == "Red Hat Mono"
        F = lambda fam, pt, w="normal": tkfont.Font(root=root, family=fam, size=pt, weight=w)
        self.corpo = F(testo, PT_CORPO)
        self.corpo_semi = F(st, PT_CORPO, sw)
        self.piccolo = F(testo, PT_PICCOLO)
        self.sezione = F(st, PT_SEZIONE, sw)
        self.badge = F(st, PT_BADGE, sw)
        self.titolo = F(st, PT_TITOLO, sw)
        self.marchio = F(st, PT_MARCHIO, sw)
        self.scheda = F(st, PT_SCHEDA, sw)
        self.voce = F(mt, PT_VOCE, mw)
        self.grande = F(st, PT_GRANDE, sw)
        self.mono = F(mono, PT_CORPO)
        self.mono_semi = F(mt, PT_CORPO, mw)
        self.tabella = F(st, PT_TABELLA, sw)       # nel font del testo: il Red Hat Mono piccolo perde le ultime lettere con la scala di Windows. Le tabelle della schermata iniziale
        self.campo = F(mt, PT_CAMPO, mw)
        self.log = F(mono, PT_LOG)


def stile_ttk(ttk, root):
    """Le barre di scorrimento in tema scuro (il tema «clam» è l'unico che accetta i colori su tutti i sistemi)."""
    s = ttk.Style(root)
    try:
        s.theme_use("clam")
    except Exception:
        return s
    for nome in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        s.configure(nome, background=SELECTED, troughcolor=BG, bordercolor=BG, lightcolor=SELECTED, darkcolor=SELECTED,
                    arrowcolor=MUTED, gripcount=0, relief="flat")
        s.map(nome, background=[("active", HOVER), ("pressed", PRESSED)])
    return s


def rettangolo_tondo(canvas, x0, y0, x1, y1, r, **kw):
    """Un rettangolo con gli angoli arrotondati su un Canvas (poligono smussato, come CornerRadius di egui)."""
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    p = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r,
         x0, y0]
    return canvas.create_polygon(p, smooth=True, splinesteps=12, **kw)


# --- scelte di presentazione (senza Tk) --------------------------------------------------------------------------
SECONDARI = ("inizio", "indietro", "annulla", "smonta", "interrompi", "no", "ritorno")


def primario(azioni):
    """Il bottone chiaro della schermata (uno solo): la prima azione che manda avanti il
    flusso; tornare indietro, annullare, la prova e il ritorno restano bottoni con il bordo. Se la schermata ha un solo bottone, è quello."""
    avanti = [aid for aid, _, _ in azioni if aid not in SECONDARI and not aid.startswith(("verifica:", "ritorno:"))]
    if avanti:
        return avanti[0]
    return azioni[0][0] if len(azioni) == 1 and azioni[0][0] != "interrompi" else None


COLORE_FORMATO = {"open gate": "verde", "stock": "neutro", "in camera": "verde", "da provare": "arancio", "non ancora": "spento"}


def colonne(larghezza, minima=300):
    """Quante schede-profilo per riga, dalla larghezza disponibile (almeno una, al più tre)."""
    return max(1, min(3, int(larghezza) // minima))
