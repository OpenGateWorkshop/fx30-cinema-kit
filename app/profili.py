"""I profili dell'app finale: cosa si gira (le schede-bottone), con quali comandi del kit, come si verifica e come si torna all'UHD.

Ogni scheda dice quello che serve a chi gira: un titolo corto, le misure del file, il formato da scegliere in
camera e soprattutto la VOCE DEL MENU da usare con il bitrate che esce davvero (misurato sulle clip). Le righe tecniche (passi,
cartelle, kit) non ci sono.

La scelta è Base (3.8K / 5.7K) x Rapporto (open gate o una fascia di fasce.json). Il pacchetto si carica
SEMPRE completo, in una connessione:
- 3.8K: lettura di controllo, poi fx30_apply.py apply --con-u19 (check, L5, L16, L19, S16, U19);
- 5.7K: fx30_apply.py apply --57 --con-150 --con-422-70 (check57, K5, K16, K19, S16, R19, T19);
- una fascia su 3.8K: check, bandNNN, check, bandNNN-screen (kit di questa cartella; la fascia va AL POSTO dell'open gate 3.8K, il kit
  non la mette sopra); su 5.7K il pacchetto 5.7K completo, poi band57-NNN e band57-NNN-screen. Una sessione per passo, ma la camera
  torna disco da sola dopo ogni sessione: nessuno stacco. Le fasce vengono da windows/tools/cinema/fasce.json (kit.fasce: ogni azione è la riga
del suo launcher, nella cartella del kit che la voce dice); l'elenco dei formati da formati.json.

I nomi dei passi del kit stanno SOLO qui (un test lo controlla): motore e interfaccia li prendono dai profili.
"""
import json
import re
from dataclasses import dataclass, field

import kit

PASSI_4K = ("check", "L5", "L16", "L19", "S16", "U19")
PASSI_57 = ("check57", "K5", "K16", "K19", "S16", "R19", "T19")
PASSI_RITORNO_4K = ("S17", "U20", "L20", "L17", "L6")
PASSI_RITORNO_57 = ("S17", "R20", "Q20", "T20", "K20", "K17", "K6")
INDICATORI = {"mark-top": "H16", "mark-bottom": "G16"}
RITORNO_INDICATORE = {"mark-top": ("mark-top-putback", "H17"), "mark-bottom": ("mark-bottom-putback", "G17")}
# le opzioni (sezione «Opzionali», fuori dal giro): id -> (passo, passo del ritorno); l'NRT XML ha il posto, l'app lo offre se il kit
# ce l'ha
PASSI_OPZIONI = {"cardspeed": ("V19", "V20"), "playback": ("P29", "P30"), "nrt": ("A19", "A20")}
# la T2 (1:1 a 2560x2560, square2560 del kit): non è nell'app, ma lo stato la riconosce se è stata lanciata dal suo lanciatore
PASSI_T2 = ("SQ16", "SQ19", "J5")
PASSI_RITORNO_T2 = ("SQ17", "SQ20", "J6")
PASSI_DI_SCRITTURA_NOTI = set(PASSI_4K[1:] + PASSI_57[1:] + PASSI_RITORNO_4K + PASSI_RITORNO_57) | set(INDICATORI.values()) | {
    v[1] for v in RITORNO_INDICATORE.values()} | {k for v in PASSI_OPZIONI.values() for k in v} | set(PASSI_T2 + PASSI_RITORNO_T2)

ATTIVO, NON_APPLICATO, DISACCORDO, NON_CONFRONTATO, MANCANTE = "attivo", "non_applicato", "disaccordo", "non_confrontato", "mancante"


@dataclass(frozen=True)
class Comando:
    """Un comando del kit come lo lancia un launcher. quale: "apply", "lettura" (fx30_run.py) o "espelli"."""
    kit: str
    quale: str
    argomenti: tuple
    titolo: str
    passi: tuple = ()
    scrive: bool = True
    deve_dire_ready: bool = False  # una lettura che deve dire READY: se no il giro si ferma lì (il comando dopo rifiuterebbe comunque)


def lettura(nome_kit, which, titolo, deve_dire_ready=False):
    return Comando(nome_kit, "lettura", (which,), titolo, (which,), scrive=False, deve_dire_ready=deve_dire_ready)


ESPELLI = Comando("bench", "espelli", kit.ESPELLI_SOLO, "Espulsione dal PC", (), scrive=False)
CHECK_4K = lettura("bench", "check", "Lettura di controllo (sola lettura)")
CHECK_PRIMA = lettura("bench", "check", "Lettura di controllo (sola lettura)", deve_dire_ready=True)


@dataclass(frozen=True)
class Voce:
    """Una voce del menu della camera e quello che registra davvero."""
    menu: str
    esce: str


@dataclass(frozen=True)
class Verifica:
    esito: str
    titolo: str
    righe: tuple = ()


@dataclass(frozen=True)
class Profilo:
    id: str
    titolo: str
    misure: str
    formato: str
    voce: Voce                     # la voce del menu da usare per questo profilo
    anche: tuple                   # le altre voci che lo stesso giro cambia
    gruppo: str                    # "3.8K", "5.7K", "fasce"
    kit: str                       # da quale cartella parte il giro: "bench" o "57"
    comandi: tuple                 # il giro (senza indicatore ed espulsione)
    verifica: Comando              # la lettura in MOVIE del bottone «Verifica»
    tipo_verifica: str             # "open_gate", "57", "fascia" (dump del kit di questa cartella), "fascia57" (dump57) o "prova"
    ritorno: tuple                 # il ritorno all'UHD senza batteria (senza l'indicatore)
    schermo: str                   # cosa si vede sullo schermo quando è attivo
    prima: tuple                   # (id, testo): cosa fare in camera prima del clic
    indicatore: str = None         # "mark-top" o "mark-bottom" (solo 5.7K)
    base: str = "3.8K"             # la scelta che lo dà: Base e Rapporto ("og" o l'id della fascia)
    rapporto: str = "og"
    banda: dict = field(default=None, hash=False, compare=False)
    da_provare: bool = False       # una fascia di fasce.json non ancora riuscita in camera: si mostra, con la scritta
    problema: str = None           # perché la scheda è spenta (una fascia la cui riga non è quella del suo launcher)
    dopo_la_clip: tuple = ()       # una fascia non ancora riuscita: lo schermo, a parte, dopo una clip buona (i comandi del secondo clic)


# ------------------------------------------------------------ cosa fare prima, cosa guardare dopo

def _prima(formato, scheda=None):
    # l'ordine: prima la batteria fuori, poi batteria carica e cavo, poi il resto. Niente STILL: staccando e
    # ricollegando il cavo la camera esce e rientra in MOVIE da sola (le clip partite da MOVIE sono buone)
    righe = [("freddo", "Togli la batteria 10 secondi, rimettila e accendi"),
             ("cavo", "Batteria carica, cavo USB collegato"),
             ("formato", "File Format: %s" % formato),
             ("risparmio", "Power Save Start Time su Off (MENU > Setup > Power Setting Option)"),
             ("usb", "USB Connection Mode: Mass Storage")]
    if scheda:
        righe.insert(3, ("scheda", scheda))
    return tuple(righe)


SCHERMO_OPEN_GATE = "l'immagine 3:2 intera con due bande nere sottili sopra e sotto (non attivo: il 16:9 con bande più alte)"
SCHERMO_INDICATORE = {"mark-top": "l'immagine 3:2 in ALTO con una banda nera sotto: è il segno del 5.7K",
                      "mark-bottom": "l'immagine 3:2 in BASSO con una banda nera sopra: è il segno del 5.7K"}
NOTA_INDICATORE = {"mark-top": "3:2 in alto = 5.7K", "mark-bottom": "3:2 in basso = 5.7K"}

AVVISI = (
    ("Risparmio energetico su Off", "lo schermo che si spegne da solo e l'interruttore riportano il coprocessore a stock: lo stato misto "
                                    "rovina i file. Se è successo, rifai il giro."),
    ("Mai riprodurre in camera le clip open gate", "dice «Unable to display» e può bloccarsi: guardale sul computer."),
    ("Monitor HDMI: HDMI Info. Display su Off", "così resta acceso anche lo schermo della camera."),
    ("Batteria fuori per tornare a stock", "10 secondi, poi rimettila."),
)

def avvisi(opzioni=()):
    """Gli avvisi della schermata iniziale e del «fatto»: con il playback fix applicato la riga della riproduzione cambia."""
    if "playback" not in opzioni:
        return AVVISI
    return tuple(AVVISO_PLAYBACK_FIX if a[0].startswith("Mai riprodurre") else a for a in AVVISI)


COSA_LA_CANCELLA = ("Fra XAVC S e XAVC HS alla stessa frequenza (23.98p) si passa senza perdere niente. XAVC S-I, il DCI, lo spegnimento "
                    "o la batteria fuori la cancellano.")


# ------------------------------------------------------------ i giri

# la lettura di controllo prima del giro 3.8K: fx30_apply.py rifiuta di partire (band_conflict) se l'ultima lettura salvata mostra
# una fascia, anche se la batteria è stata tolta dopo; una lettura nuova la rimette in pari (un passaggio di 15 secondi, sola lettura)
GIRO_38 = (CHECK_PRIMA, Comando("bench", "apply", kit.APPLY_4K, "Pacchetto 3.8K in una connessione", PASSI_4K))
GIRO_57 = (Comando("57", "apply", kit.APPLY_57, "Pacchetto 5.7K in una connessione", PASSI_57),)
RITORNO_38 = (Comando("bench", "apply", ("putback",), "Ritorno all'UHD (open gate 3.8K)", PASSI_RITORNO_4K),)
RITORNO_57 = (Comando("57", "apply", kit.PUTBACK_57, "Ritorno all'UHD (5.7K)", PASSI_RITORNO_57),)
VERIFICA_38 = lettura("bench", "dump", "Verifica: lettura in MOVIE (sola lettura)")

@dataclass(frozen=True)
class Opzione:
    """Un'opzione del giro, spenta di serie: il testo della casella, il comando che la applica, quello che la toglie."""
    testo: str
    applica: Comando
    ritorno: Comando
    quando: str = ""               # una riga su quando si applica (il kit controlla il resto e rifiuta senza scrivere)


# Le opzioni: passi del kit che non toccano l'open gate né le fasce, ognuno con il suo «Applica» e il suo «Togli» nella sezione
# «Opzionali» della schermata iniziale, una sessione ciascuno con la sua lettura. Sono FUORI dal giro: il pacchetto parte e funziona
# senza. Il playback fix (P29) vuole una lettura che dica READY, cioè la camera ancora stock: dopo l'open gate il kit lo rifiuta senza
# scrivere. Il card speed (V19) vuole solo l'identità del 6.01. L'NRT XML (A19) va dopo il pacchetto: scrive nell'XML la misura che il
# pacchetto ha messo. «Torna a UHD» toglie per prime quelle che risultano applicate (su una camera già stock dicono «niente da fare»).
OPZIONI = {
    "cardspeed": Opzione("Controllo della velocità della scheda spento (per un NVMe in un adattatore CFexpress A)",
                         Comando("bench", "apply", ("cardspeed",), "Controllo della velocità della scheda spento", ("V19",)),
                         Comando("bench", "apply", ("cardspeed-putback",), "Rimette il controllo della velocità della scheda", ("V20",)),
                         "Quando vuoi, prima o dopo il pacchetto."),
    "playback": Opzione("Playback fix: le clip open gate si riproducono in camera",
                        Comando("bench", "apply", ("playback",), "Playback fix", ("P29",)),
                        Comando("bench", "apply", ("playback-putback",), "Toglie il playback fix", ("P30",)),
                        "Con la camera stock, prima del pacchetto: dopo l'open gate il kit non lo applica."),
    "nrt": Opzione("XML della clip con la misura vera del file (NRT XML)",
                   Comando("bench", "apply", ("nrt-xml",), "XML della clip con la misura vera", ("A19",)),
                   Comando("bench", "apply", ("nrt-xml-putback",), "Rimette l'XML della clip di serie", ("A20",)),
                   "Dopo il pacchetto (o la fascia), nella stessa accensione."),
}


def opzioni_del_kit():
    """Le opzioni che il kit di questa cartella sa fare (l'NRT XML solo se fx30_apply.py ha i suoi comandi)."""
    return tuple(o for o in OPZIONI if o != "nrt" or kit.ha_nrt())
AVVISO_PLAYBACK_FIX = ("Riproduzione in camera con il playback fix", "se una clip non si apre o la camera si blocca: batteria fuori "
                                                                      "10 secondi, e guardale sul computer.")
VERIFICA_57 = lettura("57", "dump57", "Verifica: lettura del 5.7K in MOVIE (sola lettura)")

_V100_38 = Voce("4:2:2 100M", "4:2:2 100 Mbit/s")
_V70_38 = Voce("4:2:0 30M", "4:2:2 70 Mbit/s")
_V300 = Voce("4:2:2 100M", "4:2:2 300 Mbit/s")
_V150 = Voce("4:2:2 50M", "4:2:2 150 Mbit/s")
_V70_57 = Voce("4:2:0 30M", "4:2:2 70 Mbit/s")



def _num_it(x, dec):
    """Il numero con la virgola in italiano, con il punto in inglese (lingua.py)."""
    import lingua
    n = "%.*f" % (dec, x)
    return n if lingua.LINGUA == "en" else n.replace(".", ",")


# La tendina «Qualità» della schermata iniziale: Best (la scelta predefinita) = i valori top che il kit fa registrare
# (100M -> 300 ...), Classic = i valori normali della camera, XAVC HS (100M = 100 Mbit/s ...). Cambia le tabelle, non quello che si applica.
QUALITA = (("best", "Best"), ("classic", "Classic"))


def peso(voce, classic=False):
    """Il peso del file di una voce del menu, dai Mbit/s veri (il numero in «esce», non quello del menu della camera): MB/s, GB al minuto
    e GB all'ora (GB = 1000 MB). Misurato in camera: il bitrate è risultato quello impostato in ogni formato e in ogni
    scena, ferma o in movimento: il peso dipende solo dall'impostazione, non dalla fascia. None se «esce» non dice i Mbit/s.
    classic: i valori normali della camera (XAVC HS, il numero del menu), per la tendina «Qualità».
    Ritorna un dict: esce (il campionamento), mbit, nominale, classic, mb_s, gb_min, gb_ora (testi con la virgola), scheda e info."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*Mbit/s", voce.esce)
    if not m:
        return None
    mbit = float(m.group(1))
    n = re.search(r"(\d+)M\b", voce.menu)
    nominale = float(n.group(1)) if n else None
    esce = voce.esce.split()[0]
    classic = bool(classic and nominale)
    if classic:                                   # i valori della camera senza il kit: XAVC HS, il numero del menu
        mbit, esce = nominale, voce.menu.split()[0]
    mbs = mbit / 8
    if classic:
        info = ("Classic: il valore normale della camera in XAVC HS, %d Mbit/s ÷ 8 = %s MB/s. Con Best (il kit) lo stesso menu registra "
                "di più." % (mbit, _num_it(mbs, 2 if mbs * 10 % 1 else 1)))
    elif nominale and nominale != mbit:
        info = ("Il menu della camera dice %dM, ma con il kit registra a %d Mbit/s: %d ÷ 8 = %s MB/s. Non è un errore di conto "
                "(%d ÷ 8 farebbe %s): il numero qui è già quello vero, quello che finisce sulla scheda."
                % (nominale, mbit, mbit, _num_it(mbs, 2 if mbs * 10 % 1 else 1), nominale, _num_it(nominale / 8, 2 if nominale * 10 / 8 % 1 else 1)))
    else:
        info = "%d Mbit/s ÷ 8 = %s MB/s." % (mbit, _num_it(mbs, 2 if mbs * 10 % 1 else 1))
    info += (" Lo stesso in ogni formato: il peso del file dipende solo da questa impostazione, non dalla fascia (misurato in camera, "
             "fermo e in movimento).")
    # la scheda minima dalla classe di velocità (V30 = 30 MB/s garantiti in scrittura, V60 = 60, V90 = 90): solo il conto, DA PROVARE in camera
    # la scheda: la classe V con almeno il doppio dei MB/s, per avere margine
    scheda = next((n for lim, n in ((30, "V30"), (60, "V60"), (90, "V90")) if 2 * mbs <= lim), "V90")
    info += " Scheda: %s." % scheda
    return {"esce": esce, "mbit": mbit, "nominale": nominale, "classic": classic, "mb_s": _num_it(mbs, 1), "gb_min": _num_it(mbs * 60 / 1000, 2),
            "gb_ora": _num_it(mbs * 3600 / 1000, 0), "scheda": scheda, "info": info}


_F38 = "XAVC S 4K o XAVC HS 4K, 23.98p"
_F57 = "XAVC HS 4K, 23.98p"
_SCHEDA57 = ("scheda", "Scheda V90 o CFexpress (fino a 300 Mbit/s)")


BASI = (("3.8K", 3840), ("5.7K", 5760))
OPEN_GATE = ("og", "Open gate")
STRETTI = ("1.00", "1.33", "1.43")    # i formati stretti: entrano nel menu quando fasce.json li ha
# cosa dà ogni voce del menu della camera con il pacchetto completo (misurato sulle clip)
VOCI = {"3.8K": (_V100_38, (_V70_38,)), "5.7K": (_V300, (_V150, _V70_57))}
INDICATORE_57 = "mark-bottom"          # G16: l'immagine 3:2 in basso = il 5.7K è attivo


def id_profilo(base, rapporto):
    """L'id del profilo di una scelta: og38, og57 o fascia_<id della voce di fasce.json>."""
    return ("og38" if base == "3.8K" else "og57") if rapporto == OPEN_GATE[0] else "fascia_" + rapporto


def _og(base):
    voce, anche = VOCI[base]
    if base == "3.8K":
        return Profilo(id_profilo(base, "og"), "Open gate 3.8K", "3840 x 2560", _F38, voce, anche, "3.8K", "bench", GIRO_38, VERIFICA_38,
                       "open_gate", RITORNO_38, SCHERMO_OPEN_GATE, _prima(_F38), base=base, rapporto="og")
    return Profilo(id_profilo(base, "og"), "Open gate 5.7K", "5760 x 3840", _F57, voce, anche, "5.7K", "57", GIRO_57, VERIFICA_57, "57",
                   RITORNO_57, SCHERMO_OPEN_GATE, _prima(_F57, _SCHEDA57[1]), indicatore=INDICATORE_57, base=base, rapporto="og")


PROFILI_FISSI = (_og("3.8K"), _og("5.7K"))


def _misure(file):
    try:
        w, h = (int(x) for x in file)
    except (TypeError, ValueError):
        return str(file)
    return "%d x %d" % (w, h)


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def _azione(v, chiave, titolo):
    """Un'azione di una voce di fasce.json come comando: gli argomenti e i passi che kit.fasce() ha controllato sul launcher e sul kit."""
    if chiave not in (v.get("_argv") or {}):
        return None
    return Comando(v.get("_kit") or "bench", "apply", tuple(v["_argv"][chiave]), titolo, tuple(v["_passi"][chiave]))


def _formato_della_voce(testo):
    """Il File Format da mettere in camera, dal formato_menu della voce: senza le note fra parentesi e senza «sopra il 5.7K» (il giro
    di una fascia 5.7K applica il 5.7K da sé)."""
    return re.split(r",\s*sopra\b|\s+\(", str(testo or ""))[0].strip() or _F38


# Sul 5.7K registrano solo le altezze multiple di 64: una fascia 5.7K con un'altezza diversa resta spenta.
ALTEZZA_57 = 64
# le voci di prova di fasce.json (un comando che non è una fascia): come si chiamano nel menu «Rapporto»
# le voci di prova di fasce.json (un comando che non è una fascia) NON sono formati: non vanno nel menu «Rapporto» ma nella sezione
# «Prove in camera» della schermata iniziale, con un titolo e una riga di spiegazione
PROVE = {"t1-": ("Prova di taglio laterale (1.33:1 / 1.43:1 / 1.00:1)",
                 "Diagnostica, non un formato: il pacchetto open gate 3.8K senza U19 più Z5, che porta a 3/2 il campionamento orizzontale "
                 "dei record. Dice se la camera accetta il taglio laterale dei formati stretti; lo dice la clip sul computer.")}


def etichetta_rapporto(x):
    """Il rapporto con due decimali e «:1» (2.00:1 e 2.10:1 non si confondono)."""
    return "%.2f:1" % _num(x)


def etichetta_del_kit(v):
    """Come il kit chiama la fascia della voce: dal comando dell'apply (band240 -> "2.40", band57-266 -> "2.66"), None se non è una fascia.
    Di solito è il rapporto della voce; la 2.39 su 3.8K è la fascia 2.40 del kit, e la lettura dice «band 2.40»."""
    m = re.fullmatch(r"band(?:57-)?(\d{3})", str(((v.get("_argv") or {}).get("apply") or ("",))[0]))
    return "%.2f" % (int(m.group(1)) / 100) if m else None


def blocco_prova(v, nome_kit, rapporto, stato, cancello_riuscito):
    """Perché una fascia non ancora riuscita in camera resta spenta (None se si può provare): le fallite, le altezze non multiple di 16
    e, sul 5.7K, le altezze non multiple di 64 (solo quelle registrano)."""
    if stato.startswith("riuscita"):
        return None
    if stato.startswith("fallita"):
        return "fallita in camera (%s)" % stato
    try:
        h = int((v.get("file") or (0, 0))[1])
    except (TypeError, ValueError, IndexError):
        h = 0
    if h % 16:
        return ("altezza %d non multipla di 16: va rifatta prima di provarla (un'altezza non multipla di 16 blocca "
                "il REC)" % h)
    if nome_kit == "57" and h % ALTEZZA_57:
        return ("altezza %d non multipla di 64: sul 5.7K blocca il REC (registrano le altezze multiple di 64)" % h)
    return None


def profilo_fascia(v, cancello_riuscito=False):
    """Una voce di fasce.json (kit.fasce) come scheda: titolo e misure dal file, i comandi dalle sue azioni, dalla windows/ del suo kit.
    - Base 3840 (kit di questa cartella): lettura (READY), apply, lettura, schermo: le letture servono alle guardie di fx30_apply.py
      (bandNNN vuole un check READY, bandNNN-screen una lettura con la fascia e lo schermo stock).
    - Base 5760 (kit 5.7K): la fascia va SOPRA il 5.7K, nella stessa accensione: il giro unico 5.7K, poi apply e schermo della fascia
      (ognuno una connessione che parte da check57: la guardia è dentro). Il ritorno: il putback della fascia, poi quello del 5.7K."""
    nome_kit = v.get("_kit") or "bench"
    rapporto = "%.2f" % _num(v.get("rapporto"))
    if not str(((v.get("_argv") or {}).get("apply") or ("band",))[0]).startswith("band"):
        return _profilo_prova(v)
    nome = "%s su %s" % (etichetta_rapporto(v.get("rapporto")), "5.7K" if nome_kit == "57" else "3.8K")
    apply_ = _azione(v, "apply", "Fascia %s: sensore, uscita, encoder" % nome)
    schermo = _azione(v, "schermo", "Fascia %s: schermo" % nome)
    ritorno = _azione(v, "putback", "Ritorno della fascia %s" % nome)
    sensore = v.get("sensore") or {}
    banda = {"label": rapporto, "window": (sensore.get("righe"), sensore.get("dalla")), "ratio": "%s:1" % rapporto, "id": v.get("id"),
             "passi": dict(v.get("_passi") or {}), "kit": nome_kit, "file": _misure(v.get("file")),
             "kit_label": etichetta_del_kit(v) or rapporto}
    base = int(_num(v.get("base")) or 3840)
    formato = _formato_della_voce(v.get("formato_menu"))
    stato = str((v.get("stato") or {}).get("camera") or "")
    da_provare = not stato.startswith("riuscita")
    # lo schermo nello stesso clic della fascia, sempre.
    if nome_kit == "57":
        giro = GIRO_57 + (apply_,) + ((schermo,) if schermo else ())
        dopo = ()
        ritorni = (ritorno, RITORNO_57[0]) if ritorno else ()
        voce, anche = VOCI["5.7K"]
        tipo = "fascia57"
        prima = list(_prima(formato, _SCHEDA57[1]))
        prima.insert(0, ("sopra57", "Il clic applica prima il 5.7K, poi la fascia sopra, nella stessa accensione: si parte da camera a freddo"))
        prima = tuple(prima)
        lettura_v = lettura(nome_kit, v.get("_verifica") or "dump57", "Verifica: lettura del 5.7K in MOVIE (sola lettura)")
    else:
        controllo = lettura(nome_kit, "check", "Lettura di controllo dopo la fascia")    # bandNNN-screen la vuole (fascia, schermo stock)
        giro = (lettura(nome_kit, "check", "Lettura di controllo (sola lettura)", deve_dire_ready=True), apply_) + (
            (controllo, schermo) if schermo else ())
        dopo = ()
        ritorni = (ritorno,) if ritorno else ()
        (voce, anche), tipo = (_V100_38, ()), "fascia"         # al posto dell'open gate: niente U19 sotto
        prima = _prima(formato)
        lettura_v = lettura(nome_kit, v.get("_verifica") or "dump", "Verifica: lettura in MOVIE (sola lettura)")
    base_s = "5.7K" if nome_kit == "57" else "3.8K"
    problema = v.get("_problema") or blocco_prova(v, nome_kit, rapporto, stato, cancello_riuscito)
    return Profilo(id_profilo(base_s, str(v.get("id"))), nome, _misure(v.get("file")), formato, voce, anche, "fasce", nome_kit,
                   tuple(c for c in giro if c), lettura_v, tipo, ritorni,
                   "la fascia %s con le bande nere sopra e sotto; AF e tracking dentro la fascia" % banda["ratio"], prima,
                   banda=banda, da_provare=da_provare, problema=problema,
                   base=base_s, rapporto=str(v.get("id")), dopo_la_clip=tuple(c for c in dopo if c))


def _profilo_prova(v):
    """Una voce di prova (un comando di fasce.json che non è una fascia): lettura (READY), poi il suo apply (ratio32 = il pacchetto open gate
    3.8K senza U19, più Z5) in una connessione; il ritorno è il suo putback (quello dell'open gate toglie anche Z5). Nel menu ha il nome
    di PROVE; la verifica è quella dell'open gate (il dump non legge il rapporto orizzontale: lo dice la clip)."""
    nome_kit = v.get("_kit") or "bench"
    etichetta, spiegazione = next((e for k, e in PROVE.items() if str(v.get("id")).startswith(k)),
                                  (str(v.get("nome") or v.get("id")), "Prova diagnostica, non un formato da usare."))
    sensore = v.get("sensore") or {}
    banda = {"label": "%.2f" % _num(v.get("rapporto")), "window": (sensore.get("righe"), sensore.get("dalla")), "id": v.get("id"),
             "ratio": "%.2f:1" % _num(v.get("rapporto")), "passi": dict(v.get("_passi") or {}), "kit": nome_kit,
             "file": _misure(v.get("file")), "prova": True, "spiegazione": spiegazione}
    formato = _formato_della_voce(v.get("formato_menu"))
    giro = (lettura(nome_kit, "check", "Lettura di controllo (sola lettura)", deve_dire_ready=True),
            _azione(v, "apply", "Prova: %s" % etichetta))
    ritorno = _azione(v, "putback", "Ritorno all'UHD (dopo la prova)")
    base_s = "5.7K" if nome_kit == "57" else "3.8K"
    return Profilo(id_profilo(base_s, str(v.get("id"))), etichetta, _misure(v.get("file")), formato, _V100_38, (), "fasce", nome_kit,
                   tuple(c for c in giro if c), lettura(nome_kit, v.get("_verifica") or "dump", "Verifica: lettura in MOVIE (sola lettura)"),
                   "prova", (ritorno,) if ritorno else (),
                   "l'immagine 3:2 dell'open gate (la prova cambia solo il campionamento orizzontale del file: lo dice la clip)",
                   _prima(formato), banda=banda, da_provare=not str((v.get("stato") or {}).get("camera") or "").startswith("riuscita"),
                   problema=v.get("_problema"), base=base_s, rapporto=str(v.get("id")))


def fasce():
    """Le schede delle fasce di windows/tools/cinema/fasce.json, ordinate per base e poi per rapporto."""
    voci = kit.fasce()
    cancello = False                                     # nessun cancello sul 5.7K (ALTEZZA_57)
    out = [(int(_num(v.get("base")) or 3840), _num(v.get("rapporto")), profilo_fascia(v, cancello)) for v in voci]
    return tuple(p for _, _, p in sorted(out, key=lambda x: (x[0], x[1])))


def rapporti(base):
    """Le voci del menu «Rapporto» per una base: «Open gate» in cima (la scelta di default), poi dal più stretto al più
    largo le fasce di fasce.json di quella base, con due decimali e «:1». Un formato stretto entra quando fasce.json lo ha. (chiave, etichetta, accesa)."""
    voci, visti = {}, set()
    for p in fasce():
        if p.base == base and p.rapporto not in visti and not p.banda.get("prova"):
            visti.add(p.rapporto)
            voci.setdefault("%.2f" % _num(p.banda["label"]), (p.rapporto, etichetta_rapporto(p.banda["label"]), True))
    # i formati stretti (STRETTI) entrano nel menu quando fasce.json li ha
    return [OPEN_GATE + (True,)] + [voci[k] for k in sorted(voci, key=_num)]


def prove():
    """Le voci di prova di fasce.json (la sezione «Prove in camera»: non sono nel menu «Rapporto»)."""
    return tuple(p for p in fasce() if p.banda.get("prova"))


def scelta(base, rapporto):
    """Il profilo di una scelta, o None se non c'è."""
    try:
        return per_id(id_profilo(base, rapporto))
    except KeyError:
        return None


def sessioni(comandi):
    """Quante sessioni USB fanno dei comandi, e come: [(titolo, n)]. Una lettura è una sessione; il pacchetto 3.8K (apply --con-u19) e
    un comando del 5.7K (che parte da check57) sono UNA connessione; le fasce sul 3.8K, l'indicatore e i ritorni fanno una sessione per
    passo; l'espulsione non è una sessione del kit (zero)."""
    out = []
    for c in comandi:
        if c.quale == "espelli":
            continue
        if c.quale == "lettura" or tuple(c.argomenti) == kit.APPLY_4K or (c.kit == "57" and c.argomenti[:1] != ("putback",)):
            n = 1
        else:
            n = max(1, len([k for k in c.passi if k not in ("check", "check57")]))
        out.append((c.titolo, n))
    return out


def descrivi_sessioni(comandi):
    """La riga per chi gira: quante sessioni USB, quali. «Una connessione» solo se è davvero una."""
    s = sessioni(comandi)
    tot = sum(n for _, n in s)
    pezzi = ["%s%s" % (t[0].lower() + t[1:], "" if n == 1 else " (%d sessioni, una per passo)" % n) for t, n in s]
    if tot == 1:
        return "Una sola sessione USB: %s." % pezzi[0]
    return ("%d sessioni USB, una dopo l'altra: %s. Il cavo resta attaccato: fra una sessione e l'altra la camera torna disco da sola."
            % (tot, "; ".join(pezzi)))


def pacchetto(p):
    """I passi di scrittura che il clic di un profilo carica, nell'ordine (senza le letture di controllo)."""
    return [k for c in p.comandi if c.scrive for k in c.passi if k not in ("check", "check57")]


def profili():
    return PROFILI_FISSI + fasce()


def per_id(pid):
    for p in profili():
        if p.id == pid:
            return p
    raise KeyError(pid)


def giro(p, indicatore=False, espelli=True):
    """I comandi del clic: il giro del profilo, poi (5.7K, se scelto) l'indicatore dal kit di questa cartella, poi l'espulsione. Le
    opzioni (OPZIONI) non ci sono mai: si applicano a parte."""
    out = list(p.comandi)
    if indicatore and p.indicatore:
        out += [CHECK_4K, Comando("bench", "apply", (p.indicatore,), "Indicatore sullo schermo (%s)" % NOTA_INDICATORE[p.indicatore],
                                  (INDICATORI[p.indicatore],))]
    if espelli:
        out.append(ESPELLI)
    return tuple(out)


def ritorno(p, indicatore=None, opzioni=()):
    """Il ritorno all'UHD: le opzioni che risultano applicate, poi l'indicatore, se è acceso (S17 si rifiuta con l'indicatore
    acceso), poi il putback del profilo."""
    out = [OPZIONI[o].ritorno for o in OPZIONI if o in opzioni]
    if indicatore in RITORNO_INDICATORE:
        cmd, passo = RITORNO_INDICATORE[indicatore]
        out.append(Comando("bench", "apply", (cmd,), "Toglie l'indicatore dallo schermo", (passo,)))
    return tuple(out) + tuple(p.ritorno)


# ------------------------------------------------------------ l'elenco dei formati (formati.json)

FORMATI_JSON = kit.KIT_BENCH.windows / "tools" / "cinema" / "formati.json"


def formati_ufficiali(fasce_presenti=(), path=None, da_provare=()):
    """I formati della lista (windows/tools/cinema/formati.json, generata da tabella_formati.py), nell'ordine del file,
    ognuno con il suo stato in camera: «open gate» (1.5), «stock» (1.78), «in camera» (una fascia del kit con quel rapporto) o
    «non ancora». Una fascia nuova nel kit cambia lo stato senza toccare l'app."""
    try:
        dati = json.loads((path or FORMATI_JSON).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    visti, out = set(), []
    for r in dati:
        nome = str(r.get("formato"))
        if nome in visti:
            continue
        visti.add(nome)
        rap = float(r.get("rapporto") or 0)
        if abs(rap - 1.5) < 0.006:
            stato = "open gate"
        elif abs(rap - 16 / 9) < 0.006:
            stato = "stock"
        elif any(abs(rap - _num(b)) < 0.006 for b in fasce_presenti):
            stato = "in camera"
        elif any(abs(rap - _num(b)) < 0.006 for b in da_provare):
            stato = "da provare"
        else:
            stato = "non ancora"
        out.append({"nome": nome, "rapporto": rap, "stato": stato})
    return out


# ------------------------------------------------------------ verifiche (funzioni pure)

def _finestra(f, righe_attese, riga_attesa, cosa):
    """Il cuore delle verifiche: il SENSORE programmato per `righe_attese` righe dalla riga `riga_attesa` e sensor_vs_record.agree is
    True. Restituisce (Verifica o None se tutto bene fin qui, righe)."""
    if not f:
        return Verifica(MANCANTE, "La lettura non ha lasciato un risultato",
                        ("La sessione di sola lettura non ha salvato una cartella con il risultato.",)), []
    d = f.get("decoded") or {}
    sn = d.get("sensor_window") or {}
    sv = d.get("sensor_vs_record") or {}
    righe = []
    if sn:
        righe.append("Il sensore legge %s righe dalla riga %s." % (sn.get("rows"), sn.get("window_row")))
    if sv.get("agree") is False:
        return Verifica(DISACCORDO, "Sensore e record NON sono d'accordo (DO NOT AGREE)",
                        tuple(righe) + ("Le clip non sarebbero giuste: non registrare. Batteria fuori 10 secondi.",)), righe
    if sv.get("agree") is not True or not sn:
        return Verifica(NON_CONFRONTATO, "Sensore e record non confrontati",
                        tuple(righe) + ("Succede se la camera non era in MOVIE quando hai riattaccato il cavo: rifai la verifica in MOVIE.",)), righe
    if (sn.get("rows"), sn.get("window_row")) != (righe_attese, riga_attesa):
        return Verifica(NON_APPLICATO, "%s non risulta" % cosa,
                        tuple(righe) + ("Sensore e record sono d'accordo, ma non su %d righe dalla riga %d." % (righe_attese, riga_attesa),)), righe
    return None, righe


def verifica_open_gate(f):
    """OPEN GATE ATTIVO solo con il sensore a 3968 righe dalla riga 94 e AGREE (il dump del kit 4K)."""
    v, righe = _finestra(f, 3968, 94, "L'open gate")
    return v or Verifica(ATTIVO, "OPEN GATE ATTIVO", tuple(righe) + ("Sensore e record sono d'accordo (AGREE).",))


INTESTAZIONE_DUMP57 = "fx30read fx30read_v2 5.7K dump for ILME-FX30 6.01"


def k19_applicato(f):
    """Il passo encoder del 5.7K (K19): tutti i 296 siti di av-cam.bin e i 14 di libmpr.so TARGET (check_k19 del kit 5.7K)."""
    lm = f.get("libmpr_sites") or []
    return ((f.get("avcam_target"), f.get("avcam_stock"), f.get("avcam_other")) == (296, 0, 0) and len(lm) == 14
            and all(ln.rstrip().endswith("TARGET") for ln in lm))


def solo_lo_schermo_diverso(f):
    """La lettura dice NOT READY solo perché dei siti dello SCHERMO (screenNN) non sono né stock né quelli di S16: è l'indicatore
    (G16/H16 spostano sei parole dello schermo di S16). Nessuna lettura vera ha il dump57 con l'indicatore acceso: la regola
    viene dai siti che l'indicatore tocca, non da un dump."""
    siti = f.get("coprocessor_sites") or []
    altri = [s for s in siti if not str(s.get("state", "")).upper().startswith(("TARGET", "STOCK"))
             and "not counted" not in str(s.get("state", ""))]          # i record riempiti a runtime il kit non li conta
    return bool(altri) and all(str(s.get("name", "")).startswith("screen") for s in altri) and not f.get("identity_differs")


def verifica_57(f):
    """5.7K ATTIVO solo con il dump57 di questo software, il sensore a 3968 righe dalla 94 con AGREE, READY e K19 in tutti i siti."""
    v, righe = _finestra(f, 3968, 94, "Il 5.7K")
    if v:
        return v
    if not (f.get("header") or "").startswith(INTESTAZIONE_DUMP57):
        return Verifica(NON_APPLICATO, "La lettura non è quella del 5.7K", tuple(righe))
    con_indicatore = not f.get("ready") and solo_lo_schermo_diverso(f)
    if (not f.get("ready") and not con_indicatore) or f.get("identity_differs"):
        return Verifica(NON_APPLICATO, "La lettura del 5.7K non dice READY", tuple(righe) + ("Verdetto del kit: %s" % f.get("verdict"),))
    if not k19_applicato(f):
        return Verifica(NON_APPLICATO, "L'encoder del 5.7K non è applicato del tutto",
                        tuple(righe) + ("Siti di av-cam.bin: %s target su 296." % f.get("avcam_target"),))
    return Verifica(ATTIVO, "5.7K ATTIVO", tuple(righe) + ("Sensore e record sono d'accordo (AGREE); encoder del 5.7K applicato.",) + (
        ("La lettura dice NOT READY solo per i siti dello schermo: è l'indicatore acceso (3:2 in basso), atteso.",) if con_indicatore else ()))


def verifica_fascia(f, banda):
    """FASCIA ATTIVA solo se il dump dice quella fascia in tutte e quattro le parti (fx30_fascia.py: band_complete, schermo compreso),
    con il sensore sulla finestra della fascia (BANDS[...]["window"]) e AGREE."""
    label = banda.get("label")
    righe_attese, riga_attesa = tuple(banda.get("window") or (0, 0))
    v, righe = _finestra(f, righe_attese, riga_attesa, "La fascia %s" % label)
    if v:
        return v
    b = f.get("band") or {}
    righe = list(righe) + (["Il kit dice: %s." % b["summary"]] if b.get("summary") else [])
    del_kit = banda.get("kit_label") or label              # la 2.39 su 3.8K è la fascia 2.40 del kit: la lettura dice «band 2.40»
    if _num(del_kit) != _num(label):
        righe.append("La %s su questa base è la fascia %s del kit." % (label, del_kit))
    def stessa(x):
        return abs(_num(str(x).replace("band ", "")) - _num(del_kit)) < 0.006
    if len(b.get("bands") or []) != 1 or not stessa(b["bands"][0]) or not b.get("band_present"):
        return Verifica(NON_APPLICATO, "La fascia %s non risulta" % label, tuple(righe))
    parti = b.get("parts") or {}
    if not b.get("band_complete") or not parti or not all(str(v).startswith("band ") and stessa(v) for v in parti.values()):
        return Verifica(NON_APPLICATO, "La fascia %s è applicata solo in parte" % label, tuple(righe) + (
            "Parti: %s." % ", ".join("%s %s" % kv for kv in sorted((b.get("parts") or {}).items())),))
    return Verifica(ATTIVO, "FASCIA %s ATTIVA" % label, tuple(righe) + ("Sensore e record sono d'accordo (AGREE).",))


def verifica_fascia57(f, banda):
    """Una fascia 5.7K: il dump57 di questo software con il sensore sulla finestra della fascia e AGREE. Il dump57 non riconosce la
    fascia: encoder, uscita e schermo li controlla ogni libreria scrivendo, e il file lo dice la clip."""
    label = banda.get("label")
    righe_attese, riga_attesa = tuple(banda.get("window") or (0, 0))
    v, righe = _finestra(f, righe_attese, riga_attesa, "La fascia %s" % label)
    if v:
        return v
    if not (f.get("header") or "").startswith(INTESTAZIONE_DUMP57):
        return Verifica(NON_APPLICATO, "La lettura non è quella del 5.7K", tuple(righe))
    return Verifica(ATTIVO, "FASCIA %s SUL 5.7K: SENSORE ATTIVO" % label, tuple(righe) + (
        "Sensore e record sono d'accordo (AGREE).",
        "Il dump57 non riconosce il resto della fascia: guarda la clip sul computer (%s senza righe nere)." % banda.get("file", "il file")))


def verifica(p, f):
    if p.tipo_verifica == "prova":
        v = verifica_open_gate(f)
        return Verifica(v.esito, v.titolo, tuple(v.righe) + (
            ("Il dump non legge il rapporto orizzontale della prova: guarda la clip sul computer.",) if v.esito == ATTIVO else ()))
    if p.tipo_verifica == "fascia57":
        return verifica_fascia57(f, p.banda)
    if p.tipo_verifica == "57":
        return verifica_57(f)
    if p.tipo_verifica == "fascia":
        return verifica_fascia(f, p.banda)
    return verifica_open_gate(f)


# ------------------------------------------------------------ l'ultimo stato che le cartelle salvate dicono

def passi_fasce():
    """I passi di scrittura delle fasce che fasce.json elenca (il campo «passi» è facoltativo)."""
    out = set()
    for p in fasce():
        for x in (p.banda.get("passi") or {}).values():
            out |= set(x)
    return {x for x in out if x}


def _passi_riusciti(man):
    """I passi di scrittura che una cartella ha portato a DONE o NOTHING TO DO (una connessione: ognuno dei suoi passi)."""
    res = (man or {}).get("results") or {}
    one = res.get("one_session")
    if one and one.get("steps") is not None:
        out = []
        for e in one.get("steps") or []:
            f = (((e.get("ct6") or {}).get("result")) or {}).get("s3") or {}
            if e.get("ok") and "outcome" in f:
                out.append(e.get("step"))
        return out
    f = kit.fatti(man) or {}
    return [res.get("which")] if f.get("ok") and "outcome" in f else []


def _ora(nome):
    from datetime import datetime, timezone
    try:
        t = datetime.strptime(nome.split("_")[1], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).astimezone()
    except (IndexError, ValueError):
        return "ora non nota"
    return t.strftime("%d/%m alle %H:%M")


def stato_da_sessioni(items):
    """Da (nome cartella, manifest), la più nuova per prima (tutti i kit insieme): l'ultimo profilo applicato e se l'indicatore è
    acceso, o None. Dice solo cosa è stato SCRITTO l'ultima volta: una batteria tolta dopo non lascia traccia. Le opzioni non contano
    qui: opzioni_da_sessioni."""
    return _stato_del_profilo(list(items))


def opzioni_da_sessioni(items):
    """Le opzioni applicate secondo le cartelle salvate (la più nuova per prima): per ognuna decide la sessione più nuova che ha il suo
    passo o il suo ritorno. Come lo stato, non sa di una batteria tolta dopo."""
    items = list(items)
    out = []
    for o, (su, giu) in PASSI_OPZIONI.items():
        for _, man in items:
            passi = set(_passi_riusciti(man))
            if su in passi or giu in passi:
                if su in passi:
                    out.append(o)
                break
    return out


def _stato_del_profilo(items):
    indicatore, deciso = None, False
    delle_opzioni = {k for v in PASSI_OPZIONI.values() for k in v}
    ritorni = set(PASSI_RITORNO_4K + PASSI_RITORNO_57)
    schede = fasce()
    for q in schede:
        ps = q.banda.get("passi") or {}
        ritorni |= set(ps.get("putback") or ()) | set(ps.get("putback_schermo") or ())
    for nome, man in items:
        passi = set(_passi_riusciti(man)) - delle_opzioni
        if not passi:
            continue
        if passi & set(INDICATORI.values()) and not deciso:
            indicatore, deciso = ("mark-top" if "H16" in passi else "mark-bottom"), True
            continue
        if passi & {v[1] for v in RITORNO_INDICATORE.values()} and not deciso:
            deciso = True
            continue
        if passi & (ritorni | set(PASSI_RITORNO_T2)):
            return {"gruppo": "stock", "profilo": None, "indicatore": None, "testo": "ritorno all'UHD", "ora": _ora(nome), "cartella": nome}
        if passi & set(PASSI_T2):                        # la T2, dal suo lanciatore: si toglie con stretti_t2_putback o la batteria
            return {"gruppo": "stretti", "profilo": None, "indicatore": None, "testo": "T2 2560x2560 (stretti_t2_putback per toglierla)",
                    "ora": _ora(nome), "cartella": nome}
        if passi & (set(PASSI_57[1:]) - set(PASSI_4K)):         # S16 è di tutti e due: conta solo quello che è del 5.7K
            pid = "og57"
            testo = "5.7K" + (" con l'indicatore (%s)" % NOTA_INDICATORE[indicatore] if indicatore else "")
            return {"gruppo": "5.7K", "profilo": pid, "indicatore": indicatore, "testo": testo, "ora": _ora(nome), "cartella": nome}
        if passi & (set(PASSI_4K[1:]) - set(PASSI_57)):
            pid = "og38"
            return {"gruppo": "3.8K", "profilo": pid, "indicatore": None, "testo": "open gate 3.8K", "ora": _ora(nome), "cartella": nome}
        for q in schede:
            ps = q.banda.get("passi") or {}
            if passi & (set(ps.get("apply") or ()) | set(ps.get("schermo") or ())):
                return {"gruppo": "fasce", "profilo": q.id, "indicatore": None, "testo": "fascia " + q.titolo, "ora": _ora(nome),
                        "cartella": nome}
        if passi - PASSI_DI_SCRITTURA_NOTI:              # passi che nessuna voce elenca: una fascia senza «passi» in fasce.json
            return {"gruppo": "fasce", "profilo": None, "indicatore": None, "testo": "una fascia (%s)" % ", ".join(sorted(passi)),
                    "ora": _ora(nome), "cartella": nome}
    return None


def obiettivi_verifica(tutti):
    """Le letture possibili del bottone «Verifica»: una per il 3.8K, una per il 5.7K, una per ogni fascia."""
    out, gruppi = [], set()
    for p in tutti:
        if p.gruppo == "fasce":
            out.append(p)
        elif p.gruppo not in gruppi:
            gruppi.add(p.gruppo)
            out.append(p)
    return out
