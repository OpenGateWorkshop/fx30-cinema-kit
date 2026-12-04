"""Le fasce cinema a 23.98p sulla FX30 6.01 (NTSC). SOLO PROGETTO E BANCO: nessuna libreria va alla camera, nessun file del firmware serve
o viene letto. Le fasce generate (tutti i formati più larghi del 3:2 della lista di windows/tools/cinema/formati.json) vengono da
una regola: geometria() con i passi F<codice> sulla base 3.8K, geometria57() con i passi Z<codice> sulla base 5.7K (sopra il 5.7K). Le
due fasce fatte a mano, ognuna con quattro design e quattro intestazioni, restano byte per byte:
  2.40: 5952 x 2480 dalla riga 838 del sensore, file 3840 x 1600; passi C5/C6, C16/C17, C19/C20, D16/D17
  1.90 DCI: 5952 x 3140 dalla riga 510 (la finestra del modo DCI 0x5c0 di Sony, colonna 9), file 3840 x 2032; passi X5/X6,
       X16/X17, X19/X20, Y16/Y17 (readcheck.c 405/406, 416/417, 419/420, 436/437)

  python -I -B windows/tools/fasce/costruisci_fasce.py [--fascia 240|190] [--dump-stock D] [--dump-og D] [--e36 D] [--controlla]

Per la 2.40 scrive in modding/designs/ e in camera_tests/CT6_memory_read_check/helper/ (la 1.90 allo stesso modo, con i suoi nomi):

  fascia240_fx30_v1.json        -> expected_sites_fascia240_fx30_v1.h       C5/C6   (readcheck.c 205/206 = codice di L5/L6)
  outsz1600_fx30_v1.json        -> expected_words_outsz1600_fx30_v1.h       C16/C17 (216/217 = codice di L16/L17)
  ogfile1600_hs_s_fx30_v1.json  -> expected_mp_ogfile1600_hs_s_fx30_v1.h    C19/C20 (219/220 = codice di L19/L20)
  lcd240_fx30_v1.json           -> expected_words_lcd240_fx30_v1.h          D16/D17 (316/317 = codice di S16/S17)

COME, SENZA IL FIRMWARE. Ogni byte di partenza viene dai design pubblicati dell'autore (campi «old», cioè i byte di cpapp-b.bin, av-cam.bin e
libmpr.so che il suo generatore ha confrontato con i file) e dalle intestazioni pubblicate; i record memorizzati stock dal JSON dell'open gate
(record emulati dall'autore, uguali ai dump veri). Ogni byte d'arrivo è calcolato con una regola, e ogni regola è prima provata sui casi noti:
  - tabelle del sensore e matrice dei registri: le regole che build_og_fx30.py asserisce sul firmware (R1-R9),
    rifatte in Python; prova: con la finestra dell'open gate (riga 94, 3968 righe) ridanno byte per byte i 7 siti tabella di ogsq_fx30_v2;
  - coppia di record d'immagine: ogni campo che cambia fra il record stock (3356 righe) e quello dell'open gate (3976) segue una delle regole
    del modello a righe dell'autore (righe, righe/2, righe/4, p, 2 f2, righe + 2 f2, riga d'inizio), tranne due campi del ridimensionatore
    verticale Lrc (passo e fase in Q12), per i quali la formula ridà i tre casi noti (stock, open gate, 5.7K og57n);
  - record memorizzati: 24 byte come l'open gate; i campi di tempo con una formula che ridà esatti 224 valori su 224 in 32 record (stock,
    open gate, DCI 0x5c0/0x5d0, 0x830, 0x28c0/0x28d0, NTSC e PAL); prova in più: la finestra DCI applicata al record 0x8c0 ridà il 0x5c0;
  - uscita, encoder, schermo: gli stessi siti dei design dell'open gate, con l'altezza 1600 (rapporto 5/12; per la 1.90: 2032, 127/240)
    scritta nella stessa forma; prova: riscritti con 2560 (2/3) ridanno i byte nuovi dei design pubblicati.
La 1.90 DCI: sensore = la colonna 9 di Sony (591/1576/11/32/39), record d'immagine a 3148 righe (dove l'autore ha provato il modello), ma il
rapporto verticale esatto 3348/3140 = 837/785 non sta nei due byte del record: si usa 161/151 (3140 x 161/151 = 3347,95), l'approssimazione
migliore con numeratore e denominatore sotto 256.
Con --dump-stock / --dump-og (cartelle di dump_info, facoltative) e --e36 controlla anche i byte di partenza su letture della camera: solo
controllo, l'esito si stampa e non entra nei design, che escono uguali con o senza.
"""
import argparse
import json
import math
import re
import struct
import sys
from fractions import Fraction as Fr
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
REPO = TOOLS.parents[1]
DES = TOOLS / "modding" / "designs"
CT6 = TOOLS / "camera_tests" / "CT6_memory_read_check"
HELPER = CT6 / "helper"
REFERENCE = CT6 / "helper_fx30" / "fx30_reference.json"

LIVELLI_NOTA_240 = ("Numeri di livello di readcheck.c per la fascia: 200 + il livello del kit che fa lo stesso lavoro (205/206 = L5/L6, 216/217 = "
                "L16/L17, 219/220 = L19/L20; lo schermo 316/317 = S16/S17, con un numero suo perché il risultato lo distingua dall'uscita). Restano fuori da 1-38 (kit e monte), 101-106 e 119-120 (S1+). Il codice è quello del "
                "livello del kit (readcheck.c lo rimappa in testa); il risultato dice il numero vero («readcheck 1 level 205»).")

# ------------------------------------------------------------------------------------------------ geometria
LIVELLI_NOTA_190 = ("Numeri di livello di readcheck.c per la fascia 1.90 DCI: 400 + il livello del kit che fa lo stesso lavoro (405/406 = "
                    "L5/L6, 416/417 = L16/L17, 419/420 = L19/L20; lo schermo 436/437 = S16/S17). Le intestazioni della 1.90 definiscono anche "
                    "FASCIA_DCI: readcheck.c non compila un livello 4xx senza, né un livello 2xx/3xx con. Il risultato dice il numero vero "
                    "(«readcheck 1 level 405»).")
FASCE_DEF = {
    "240": {"riga": 838, "h": 2480, "uscita": (3840, 1600), "etichetta": "2.40", "dci": False, "nota": "LIVELLI_NOTA_240",
            "nomi": {"sensore": "fascia240_fx30_v1", "uscita": "outsz1600_fx30_v1", "encoder": "ogfile1600_hs_s_fx30_v1", "schermo": "lcd240_fx30_v1"},
            "livelli": {"C5": 205, "C6": 206, "C16": 216, "C17": 217, "C19": 219, "C20": 220, "D16": 316, "D17": 317}},
    "190": {"riga": 510, "h": 3140, "uscita": (3840, 2032), "etichetta": "1.90", "dci": True, "nota": "LIVELLI_NOTA_190",
            "nomi": {"sensore": "fascia190_fx30_v1", "uscita": "outsz2032_fx30_v1", "encoder": "ogfile2032_hs_s_fx30_v1", "schermo": "lcd190_fx30_v1"},
            "livelli": {"X5": 405, "X6": 406, "X16": 416, "X17": 417, "X19": 419, "X20": 420, "Y16": 436, "Y17": 437}},
}


# ------------------------------------------------------------------------------------------------ il generatore
# I formati più larghi del 3:2 della lista (windows/tools/cinema/formati.json, squeeze 1), nell'ordine; l'indice k dà i livelli.
RAPPORTI = ("166", "185", "190", "200", "210", "220", "235", "239", "240", "266")
FORMATO_LISTA = {"166": "1.66", "185": "1.85", "190": "1.9", "200": "2", "210": "2.1", "220": "2.2", "235": "2.35", "239": "2.39", "240": "2.4",
                 "266": "2.66"}                    # il campo «formato» di formati.json
BASI = {"3.8K": {"larghezza": 3840, "prefisso": "F", "livello": 2000}, "5.7K": {"larghezza": 5760, "prefisso": "Z", "livello": 4000}}
# La 3.8K ha la 2.40 (C, D) e la 1.90 DCI (X, Y) fatte a mano: restano quelle (la regola ridà la 2.40 uguale).
# Formato della lista -> fascia fatta a mano che lo copre. La 2.39 sulla 3.8K non ha un'altezza multipla di 16 entro lo 0,3%
# (1600 dà +0,42%, 1616 -0,58%): usa la 2.40 (3840 x 1600), senza librerie sue (il manifest dell'app la nomina «2.39 su 3.8K»).
GIA_FATTE_38 = {"240": "240", "190": "190", "239": "240"}
# Le fasce la cui altezza multipla di 8 più vicina non è multipla di 16: i loro design del sensore e dello schermo, che hanno nel nome solo
# la fascia, si chiamano v2 (lo stesso nome non indica mai due contenuti; uscita ed encoder hanno l'altezza nel nome). genera_tabella()
# controlla che siano proprio queste.
RIFATTE_16 = {"3.8K": ("166", "185", "210"), "5.7K": ("185", "190", "210", "220", "239", "266")}
TOLLERANZE = {"file": Fr(3, 1000), "pixel": Fr(5, 1000), "verticale": Fr(1, 10), "centro": 30}
PASSO_ALTEZZA = 16                                 # l'altezza del file è multipla di 16
# L'UNICA eccezione alla regola di geometria(): la 2.39 sulla 5.7K. Con l'altezza multipla di 16 il file è 5760 x 2416 (-0,25%)
# e la sola finestra che il sensore legge è 2484 righe dalla riga 838, con i pixel fuori quadrato dello 0,505%, appena sopra lo 0,5%: per questa fascia, e solo per lei, il limite dei pixel è 0,51%. Il limite di tutte le altre resta TOLLERANZE["pixel"].
# genera_tabella() controlla che senza l'eccezione questa fascia non esista e che, data a qualunque altra fascia, l'eccezione non cambi nulla.
ECCEZIONE_PIXEL = {("239", 5760): Fr(51, 10000)}
LIVELLO_PARTE = (5, 6, 16, 17, 19, 20, 36, 37)    # codice del kit: L5/L6, L16/L17, L19/L20, S16/S17 (lo schermo 36/37 = codice 16/17)
SUFFISSO_PARTE = ("S5", "S6", "U16", "U17", "E19", "E20", "D16", "D17")
_RECS_TEMPO = []


def finestra_valida(row, h):
    """La finestra rispetta R1-R8 (finestra(): blocchi phase-detect interi e in numero pari) e nessun campo di tempo dei dieci record stock
    (cinque modi, NTSC e PAL) cade su un bordo d'arrotondamento che i dati non decidono (campi_tempo(stretto=True))."""
    if not _RECS_TEMPO:
        og = carica("ogsq_fx30_v2")
        _RECS_TEMPO.extend(bytes.fromhex(og["stored_records"][hex(m)][sy]["stock"]) for m in MODES for sy in ("ntsc", "pal"))
    try:
        f = finestra(row, h)
        for r in _RECS_TEMPO:
            campi_tempo(r, f, stretto=True)
    except AssertionError:
        return None
    return f


def geometria(codice, larghezza, pixel=None):
    """La regola unica di ogni fascia generata sulla 3.8K:
      1. il file: larghezza della base x l'altezza multipla di 16 più vicina a larghezza / rapporto (entro lo 0,3%); se per quella altezza
         nessuna finestra passa il punto 2, la seconda più vicina, e così via;
      2. il sensore: 5952 x H dalla riga R, con R e H che rispettano R1-R8 e i campi di tempo (finestra_valida), il rapporto verticale
         n/d (n, d < 256) entro 0,1 righe da 3348, il centro entro 30 righe dal centro stock (riga 2080), e i pixel del file fuori quadrato
         al massimo dello 0,5% (5952/H contro larghezza/altezza; solo per la 2.39 sulla 5.7K lo 0,51%, ECCEZIONE_PIXEL); fra queste la più
         vicina nell'aspetto, poi la più centrata, poi la più alta.
    pixel: il limite dei pixel, per le prove di genera_tabella (predefinito: ECCEZIONE_PIXEL per questa fascia, se c'è, o TOLLERANZE).
    Ritorna (riga, H, (larghezza, altezza)) e i numeri della scelta."""
    eccezione = pixel is None and (codice, larghezza) in ECCEZIONE_PIXEL
    lim_pixel = pixel if pixel is not None else ECCEZIONE_PIXEL.get((codice, larghezza), TOLLERANZE["pixel"])
    r = Fr(int(codice), 100)
    altezze = sorted(range(PASSO_ALTEZZA, 8000, PASSO_ALTEZZA), key=lambda h: (abs(Fr(larghezza, h) - r), h))
    for h in altezze:
        fe = (Fr(larghezza, h) - r) / r
        if abs(fe) > TOLLERANZE["file"]:
            break
        scelta = finestra_per_altezza(h, larghezza, lim_pixel)
        if scelta:
            row, H, numeri = scelta
            numeri = {"errore_file_pct": float(fe) * 100, **numeri}
            if eccezione:                         # solo la 2.39 sulla 5.7K: lo dice nei numeri della scelta (design e manifest)
                numeri["eccezione_pixel_pct"] = float(lim_pixel) * 100
            return row, H, (larghezza, h), numeri
    raise AssertionError("nessuna fascia %s per la larghezza %d nelle tolleranze" % (codice, larghezza))


def finestra_per_altezza(h, larghezza, lim_pixel):
    """Il punto 2 di geometria(): la finestra del sensore per un file larghezza x h, o None. Ritorna (riga, H, numeri della scelta)."""
    ideale = Fr(5952) * h / larghezza
    cand = []
    for H in range(4 * int(ideale / 4) - 48, 4 * int(ideale / 4) + 52, 4):
        an = Fr(5952, H) / Fr(larghezza, h) - 1
        n, d = rapporto_verticale(H)
        ve = H * Fr(n, d) - VERT_169
        if abs(an) > lim_pixel or abs(ve) > TOLLERANZE["verticale"]:
            continue
        for row in range(2080 - H // 2 - TOLLERANZE["centro"], 2080 - H // 2 + TOLLERANZE["centro"] + 1):
            if row % 4 == 2 and row >= OG_RIGA and row + H <= OG_RIGA + OG_H and finestra_valida(row, H):
                cand.append((abs(an), abs(row + H // 2 - 2080), row, H, an, ve, (n, d)))
    if not cand:
        return None
    cand.sort()
    _, off, row, H, an, ve, rap = cand[0]
    return row, H, {"pixel_fuori_quadrato_pct": float(an) * 100, "errore_verticale_righe": float(ve),
                    "scarto_dal_centro_righe": row + H // 2 - 2080, "rapporto_verticale": list(rap)}

# LE FASCE 5.7K. Sul 5.7K l'encoder registra solo file la cui altezza è multipla di 64. Regola:
#  1. il file: 5760 x l'altezza multipla di 64 arrotondata PER ECCESSO (la riga in più si toglie in post: il formato non diventa più stretto);
#  2. il sensore: la finestra di finestra_per_altezza (il punto 2 di geometria), pixel entro lo 0,5%; due eccezioni,
#     dove nessuna finestra sta nello 0,5%: 1.90 (17:9 DCI, 3072, 0,58%) e 2.39 (2432, 0,75%).
# Codice -> k (livelli 4000 + 100 k + n). Nomi dei design: sensore v4, uscita v2, encoder v3, schermo v3.
RAPPORTI57 = {"178": 1, "190": 2, "200": 3, "210": 4, "220": 5, "235": 6, "239": 7, "250": 8, "266": 9}
FORMATO57 = {"178": "1.78", "190": "1.9", "200": "2", "210": "2.1", "220": "2.2", "235": "2.35", "239": "2.39", "250": "2.5", "266": "2.66"}
PASSO57 = 64
ECCEZIONE57 = {"190": Fr(6, 1000), "239": Fr(76, 10000)}
REGOLA57 = "costruisci_fasce.geometria57 (height a multiple of 64 rounded up)"


def geometria57(codice):
    """La regola delle fasce 5.7K: (riga, H, (5760, h), numeri)."""
    r = Fr(int(codice), 100)
    h = PASSO57 * math.ceil(Fr(5760) / r / PASSO57)
    lim = ECCEZIONE57.get(codice, TOLLERANZE["pixel"])
    if codice in ECCEZIONE57:                     # l'eccezione serve davvero: entro lo 0,5% non c'è finestra
        assert finestra_per_altezza(h, 5760, TOLLERANZE["pixel"]) is None, codice
    scelta = finestra_per_altezza(h, 5760, lim)
    assert scelta, "nessuna finestra per la %s a 5760 x %d" % (codice, h)
    riga, H, numeri = scelta
    numeri = {"errore_file_pct": float((Fr(5760, h) - r) / r) * 100, **numeri}
    if codice in ECCEZIONE57:
        numeri["eccezione_pixel_pct"] = float(lim) * 100
    return riga, H, (5760, h), numeri


def fascia57(codice):
    """La voce di FASCE_DEF di una fascia 5.7K (RAPPORTI57)."""
    b = BASI["5.7K"]
    riga, h, usc, numeri = geometria57(codice)
    k = RAPPORTI57[codice]
    passi = [b["prefisso"] + codice + s for s in SUFFISSO_PARTE]
    return {"riga": riga, "h": h, "uscita": usc, "etichetta": "%.2f" % (int(codice) / 100), "dci": False,
            "nota": "LIVELLI_NOTA_GEN", "base": "5.7K", "codice": codice, "generata": True, "numeri": numeri, "regola64": True,
            "formato": FORMATO57[codice], "regola": REGOLA57, "id_gen": b["livello"] // 100 + k, "rifatta_16": False,
            "nomi": {"sensore": "fascia57_%s_fx30_v4" % codice, "uscita": "outsz57_%d_fx30_v2" % usc[1],
                     "encoder": "ogfile57_%d_hs_s_fx30_v3" % usc[1], "schermo": "lcd57_%s_fx30_v3" % codice},
            "livelli": {p: b["livello"] + 100 * k + n for p, n in zip(passi, LIVELLO_PARTE)}}


def fascia_generata(codice, base):
    """La voce di FASCE_DEF di una fascia generata: geometria, nomi dei design e dei passi, livelli."""
    b = BASI[base]
    riga, h, usc, numeri = geometria(codice, b["larghezza"])
    k = RAPPORTI.index(codice)
    pre = b["prefisso"] + codice
    tag = codice if base == "3.8K" else "57_" + codice
    hh = str(usc[1]) if base == "3.8K" else "57_%d" % usc[1]
    passi = [pre + s for s in SUFFISSO_PARTE]
    rifatta = codice in RIFATTE_16[base]
    v = "v2" if rifatta else "v1"
    return {"riga": riga, "h": h, "uscita": usc, "etichetta": "%.2f" % (int(codice) / 100),
            "dci": False, "nota": "LIVELLI_NOTA_GEN", "base": base, "codice": codice, "generata": True, "numeri": numeri,
            "id_gen": b["livello"] // 100 + k, "rifatta_16": rifatta,
            "nomi": {"sensore": "fascia%s_fx30_%s" % (tag, "v3" if base == "5.7K" else v), "uscita": "outsz%s_fx30_v1" % hh, "encoder": "ogfile%s_hs_s_fx30_%s" % (hh, "v2" if base == "5.7K" else "v1"),
                     "schermo": "lcd%s_fx30_%s" % (tag, v)},
            "livelli": {p: b["livello"] + 100 * k + n for p, n in zip(passi, LIVELLO_PARTE)}}


STATO_DESIGN = "generated by windows/tools/fasce/costruisci_fasce.py without the firmware files"
LIVELLI_NOTA_GEN = ("Livelli delle fasce generate: base 3.8K 2000 + 100 k + n, base 5.7K 4000 + 100 k + n, con k l'indice del "
                    "rapporto in RAPPORTI e n il numero del kit (5/6 sensore, 16/17 uscita, 19/20 encoder, 36/37 schermo = codice 16/17). Si "
                    "compilano con -DLEVEL=<livello del kit> -DSHOWN_LEVEL=<numero>: readcheck.c rifiuta un numero fuori da 2000-4999 o che non "
                    "corrisponde al codice, e chiede all'intestazione FASCIA_GEN = numero / 100 (una fascia non si compila con l'intestazione di "
                    "un'altra). Il risultato dice il numero vero («readcheck 1 level 2105»).")


def imposta(f):
    """Sceglie la fascia: le funzioni di questo file leggono questi nomi globali."""
    global FASCIA, RIGA, H, USCITA, ETI, DCI, NOMI, LIVELLI, LIVELLI_NOTA, PASSI, GEN, BASE
    d = FASCE_DEF[f]
    FASCIA, RIGA, H, USCITA, ETI, DCI, NOMI, LIVELLI = f, d["riga"], d["h"], d["uscita"], d["etichetta"], d["dci"], d["nomi"], d["livelli"]
    LIVELLI_NOTA = globals()[d["nota"]]
    GEN = d.get("id_gen")                 # None per la 2.40 e la 1.90 (fatte a mano, livelli 2xx/3xx e 4xx)
    BASE = d.get("base", "3.8K")
    PASSI = list(LIVELLI)                 # sensore, sensore indietro, uscita, uscita indietro, encoder, encoder indietro, schermo, schermo indietro
OG_RIGA, OG_H = 94, 3968                 # open gate (ogsq_fx30_v2): per le autoverifiche
ST_RIGA, ST_H = 406, 3348                # stock 16:9 (0x8c0)
DCI_RIGA, DCI_H = 510, 3140              # DCI 0x5c0 (colonna 9): stessa larghezza, per la verifica dei record
ROW_BIAS = 81
MODES = (0x820, 0x880, 0x890, 0x8C0, 0x8D0)
IDX = (2, 4, 5, 6, 7)                    # indici dei cinque modi (0x830 = indice 3, invariato)
CROP, S0, S1, LC, RO = (0xD10DE4, 20), (0xE0278A, 38), (0xE02C24, 38), (0xE030BE, 14), (0xE03270, 14)
GEO = 0xCB57A8
MATRIX = 0x1038D1C
WINDOW_REGS = (6, 7, 8, 9, 14, 16, 25)
FRONT = (4336, 2438)                     # primo stadio (front end) stock, invariato
VERT_169 = 3348                          # H * n/d = 3348: il rapporto verticale che fa «vedere» 16:9 al ridimensionatore (27/32 nell'open gate)
REC = 0x160
# byte dei record scritti dalla camera a run time: né siti né guardie
RUNTIME = {0x9, 0xA, 0xB, 0x15, 0x16, 0x17, 0x21, 0x22, 0x23, 0xA9, 0xAE, 0xC5, 0xD5, 0xDB, 0xE6, 0xE7, 0xFA, 0xFB, 0x111, 0x112, 0x113,
           0x129, 0x139, 0x13F, 0x14A, 0x14B, 0x15E}

DUMP_PROVE = []                          # controlli sui dump veri: stampati, non scritti nei design (che restano uguali con o senza dump)
u16 = lambda b, o: struct.unpack_from("<H", b, o)[0]
u32 = lambda b, o: struct.unpack_from("<I", b, o)[0]


def carica(nome):
    return json.loads((DES / f"{nome}.json").read_text(encoding="utf8"))


def pdaf_blocks(row, h, top=6, bottom=6):
    """build_og_fx30.pdaf_blocks: blocchi phase-detect (righe 25 + 48 j) dentro la finestra esterna (row - top .. row + h + bottom)."""
    lo, hi = row - top, row + h + bottom
    inside = [j for j in range(0, 100) if 25 + 48 * j - lo >= 31 and hi - (25 + 48 * j) > 51]
    unclear = [j for j in range(0, 100) if (9 < 25 + 48 * j - lo < 31) or (39 < hi - (25 + 48 * j) <= 51)]
    return inside, unclear


def finestra(row, h):
    """I numeri della finestra (regole R1-R8 dello studio, asserite da build_og_fx30.py sul firmware)."""
    assert row % 4 == 2 and h % 4 == 0, "R2/R3"
    inside, unclear = pdaf_blocks(row, h)
    assert not unclear and inside == list(range(inside[0], inside[-1] + 1)), (row, h, inside, unclear)
    p, k = len(inside), inside[0]
    assert p % 2 == 0, "R5: il registro 16 conta i blocchi a coppie"
    f2 = (p + 14) // 2                                           # R7 (riga 340)
    ro = (h + 12) // 2 + 24                                      # R8
    return {"row": row, "h": h, "p": p, "k": k, "f2": f2, "ro": ro, "lc": 25 + 48 * k, "start": row + ROW_BIAS, "pairs": (h + 12) // 2}


# ------------------------------------------------------------------------------------------------ tabelle e matrice (7 siti)
def siti_tabelle(og, f):
    """I siti S del design dell'open gate con i byte della finestra f. Ritorna {indirizzo: (old, new)}."""
    p = {int(s["addr"], 16): (bytes.fromhex(s["old"]), bytes.fromhex(s["new"])) for s in og["patches"] if s["kind"] == "S"}
    out = {}
    edits = {CROP: {3: f["row"], 9: f["k"]}, S0: {13: f["h"]}, S1: {13: f["p"]}, LC: {4: f["row"], 6: f["lc"]}, RO: {2: f["f2"], 6: f["ro"]}}
    for (base, n), ed in edits.items():
        lo = base + n * 2
        old = p[lo][0]
        assert len(old) == n * 6
        new = bytearray(old)
        for i in IDX:
            for fld, v in ed.items():
                struct.pack_into("<H", new, n * (i - 2) + 2 * fld, v)
        out[lo] = (old, bytes(new))
    # geometria: righe da 12 byte (u32 id, u16 x3, u16 riga d'inizio); 0x830 dentro la campata, invariato
    glo = min(a for a in p if GEO <= a < GEO + 12 * 40)
    old = p[glo][0]
    new = bytearray(old)
    n_geo = 0
    for r in range(len(old) // 12):
        mid = u32(old, 12 * r)
        if mid in MODES:
            assert u16(old, 12 * r + 10) == ST_RIGA
            struct.pack_into("<H", new, 12 * r + 10, f["row"])
            n_geo += 1
    assert n_geo == 5
    out[glo] = (old, bytes(new))
    # matrice dei registri, colonna 1 (righe da 20 byte: u32 puntatore all'ombra, 14 colonne, 2 di scorta)
    mlo = min(a for a in p if MATRIX <= a < MATRIX + 20 * 154)
    old = p[mlo][0]
    new = bytearray(old)
    reg = {6: f["start"] & 255, 7: f["start"] >> 8, 8: f["pairs"] & 255, 9: f["pairs"] >> 8, 14: f["k"], 16: f["p"] // 2, 25: f["f2"]}
    cells = {int(r): int(a, 16) for r, a in og["summary"]["sensor"]["cells"].items()}
    for r, v in reg.items():
        assert 0 <= v < 256
        new[cells[r] - mlo] = v
    out[mlo] = (old, bytes(new))
    return out, reg, cells


def controlla_regole_stock(og, siti):
    """Le regole della matrice sulle righe stock (come check_sensor_facts): i registri della colonna 1 seguono le righe dei cinque modi."""
    _, reg, cells = siti_tabelle(og, finestra(ST_RIGA, ST_H))
    mlo = min(a for a in siti if MATRIX <= a < MATRIX + 20 * 154)
    old = siti[mlo][0]
    for r, v in reg.items():
        assert old[cells[r] - mlo] == v, ("matrice stock", r, old[cells[r] - mlo], v)
    # le righe stock dei cinque modi sono uguali in ogni tabella, e la riga 3 (0x830) è un'altra
    for (base, n) in (CROP, S0, S1, LC, RO):
        o = siti[base + 2 * n][0]
        righe = [o[n * (i - 2):n * (i - 1)] for i in range(2, 8)]
        assert all(righe[i - 2] == righe[4] for i in IDX), hex(base)
    s0 = siti[S0[0] + 2 * S0[1]][0][S0[1] * 4:S0[1] * 5]
    marg = sum(struct.unpack_from("<5H", s0, 22)) - u16(s0, 26)            # campi 11, 12, 14, 15 (13 = altezza)
    assert marg == 12 and u16(s0, 26) == ST_H


# ------------------------------------------------------------------------------------------------ coppia di record d'immagine
def lrc_passo(crop, front):
    return -(-crop * 4096 // front)                              # ceil(crop * 4096 / front)


def lrc_fase(ingresso, uscita, passo):
    return ((ingresso - 1) * 4096 - (uscita - 1) * passo) >> 1   # floor


LRC_CASI = (  # (righe del primo stadio, righe del crop, uscita Lrc, front, passo, fase): i tre casi noti
    ("stock 0xc79440 (ogsq_fx30_v2 old)", 3356, 3348, 2442, 2438, 5625, 5727),
    ("open gate (ogsq_fx30_v2 new)", 3976, 3968, 2442, 2438, 6667, 3726),
    ("5.7K og57n_fx30_v1 (kit57-fx30, summary.lrc: input 3976, output 3844, step 4233, start 7090)", 3976, 3968, 3844, 3840, 4233, 7090),
)
LRC_PASSO, LRC_FASE = 0x784, 0x78C


def regole_record(old, new, g_old, g_new):
    """Per ogni u16 che cambia fra il record stock e quello dell'open gate: la regola del modello a righe che lo spiega."""
    d = {"H": g_new["h"] - g_old["h"], "H/2": Fr(g_new["h"] - g_old["h"], 2), "H/4": Fr(g_new["h"] - g_old["h"], 4),
         "p": g_new["p"] - g_old["p"], "2f2": 2 * (g_new["f2"] - g_old["f2"]), "H+2f2": g_new["h"] - g_old["h"] + 2 * (g_new["f2"] - g_old["f2"])}
    regole = {}
    for o in range(0, len(old), 2):
        a, b = u16(old, o), u16(new, o)
        if a == b:
            continue
        if o in (LRC_PASSO, LRC_FASE):
            regole[o] = "lrc"
        elif a == g_old["row"] and b == g_new["row"]:
            regole[o] = "row"
        else:
            k = [n for n, v in d.items() if b - a == v]
            assert k, ("campo non spiegato", hex(o), a, b)
            regole[o] = k[0] if k[0] != "2f2" else "p"          # 2 f2 = p + 14 sulla riga 340: i due delta coincidono sempre
    return regole


def costruisci_record(old, regole, g_old, g):
    d = {"H": g["h"] - g_old["h"], "H/2": Fr(g["h"] - g_old["h"], 2), "H/4": Fr(g["h"] - g_old["h"], 4), "p": g["p"] - g_old["p"],
         "H+2f2": g["h"] - g_old["h"] + 2 * (g["f2"] - g_old["f2"])}
    out = bytearray(old)
    passo = lrc_passo(g["h"], FRONT[1])
    for o, r in regole.items():
        if r == "row":
            v = g["row"]
        elif r == "lrc":
            v = passo if o == LRC_PASSO else lrc_fase(g["h"] + 8, FRONT[1] + 4, passo)
        else:
            v = u16(old, o) + d[r]
        assert Fr(v).denominator == 1 and 0 <= v < 0x10000, (hex(o), v)
        struct.pack_into("<H", out, o, int(v))
    return bytes(out)


# ------------------------------------------------------------------------------------------------ record memorizzati
def tau(rec):
    """Durata della riga in tick da 1/128 MHz: (L + den/num) * 128/36; L a +0x28, la parola +0x30 = {1, num, den, 0} (0: nessuna frazione)."""
    L, w = u16(rec, 0x28), rec[0x30:0x34]
    if w == bytes(4):
        return Fr(L) * 32 / 9
    assert w[0] == 1 and w[3] == 0 and w[1], w.hex()
    return (Fr(L) + Fr(w[2], w[1])) * 32 / 9


def rnd(x):
    return math.floor(x + Fr(1, 2))


def campi_tempo(rec, g, top=6, stretto=False):
    """I campi di tempo del calcolatore (tutti NON a run time). Ritorna {offset: (valore, byte)}. Con stretto=True asserisce che nessun valore
    cada su un bordo che i dati non decidono: x,5 per gli arrotondamenti; un intero esatto per il ceil, tranne con la parola +0x30 = 0 (il caso
    di 0x890 PAL, dove i record veri mostrano ceil(n) = n: 112 x 1280 = 143360)."""
    t = tau(rec)
    out = {}
    senza_frazione = rec[0x30:0x34] == bytes(4)

    def put(off, x, how, size):
        v = math.ceil(x) if how == "ceil" else rnd(x)
        fr = x - math.floor(x)
        if stretto:
            assert fr != Fr(1, 2) if how == "round" else (fr != 0 or senza_frazione), ("valore sul bordo dell'arrotondamento", hex(off), x)
        out[off] = (v, size)
    put(0xBC, (2 * g["f2"] + 30) * t, "ceil", 4)                 # u32
    for o in (0xEC, 0xF0):
        put(o, Fr(g["h"], 2) * t / 500, "round", 2)
    for o in (0xEA, 0xEE):
        put(o, (g["f2"] + 35 + Fr(top, 2)) * t / 500, "round", 2)
    for o in (0x150, 0x154):
        put(o, Fr(g["p"], 2) * t / 500, "round", 2)
    return out


def record_memorizzato(stock, g, rapporto, stretto=False):
    r = bytearray(stock)
    r[6], r[7] = rapporto
    for off, v in ((0x66, g["h"]), (0x8C, g["p"]), (0xF6, g["row"]), (0x102, g["row"]), (0x10E, g["k"]), (0x142, g["ro"]), (0x15A, g["lc"])):
        struct.pack_into("<H", r, off, v)
    for off, (v, size) in campi_tempo(stock, g, stretto=stretto).items():
        struct.pack_into("<I" if size == 4 else "<H", r, off, v)
    return bytes(r)


def rapporto_verticale(h):
    """n/d con h x n/d = 3348 (VERT_169), numeratore e denominatore in un byte. Esatto se sta in due byte (stock 1/1, open gate 27/32, 2.40
    27/20); altrimenti la frazione più vicina con n, d < 256 (1.90 DCI: 161/151)."""
    fr = Fr(VERT_169, h)
    if fr.numerator < 256 and fr.denominator < 256:
        return (fr.numerator, fr.denominator)
    if h not in _RAPPORTI_VERT:
        best = min(((abs(Fr(h * n, d) - VERT_169), d, n) for d, n in coppie_vicine(fr)))
        _RAPPORTI_VERT[h] = (best[2], best[1])
    return _RAPPORTI_VERT[h]


_RAPPORTI_VERT = {}


def coppie_vicine(fr):
    """Le coppie (d, n), n e d da 1 a 255, dove n è uno dei due interi più vicini a fr x d: le sole che possono essere la frazione più vicina
    a fr con quel denominatore (lo stesso minimo della ricerca su tutte le 255 x 255 coppie, ordinato per errore, poi d, poi n)."""
    for d in range(1, 256):
        lo = (fr * d).numerator // (fr * d).denominator
        for n in (lo, lo + 1):
            if 1 <= n < 256:
                yield d, n


def verifica_formule_tempo(ref, og):
    """I campi di tempo di 32 record (31 emulati stock + 5 modi x NTSC/PAL x stock/open gate) rifatti dalla formula: tutti esatti."""
    F2 = {3348: 41, 3968: 48, 3140: 39, 2616: 34, 3156: 40}
    TOP = {2616: 8}
    recs = [bytes.fromhex(h) for h in ref["emulated_stock_records"].values()]
    for v in og["stored_records"].values():
        for sy in ("ntsc", "pal"):
            recs += [bytes.fromhex(v[sy]["stock"]), bytes.fromhex(v[sy]["design"])]
    n_rec = n_val = 0
    for r in recs:
        hh = u16(r, 0x66)
        if hh not in F2:
            continue
        g = {"h": hh, "p": u16(r, 0x8C), "f2": F2[hh]}
        for off, (v, size) in campi_tempo(r, g, TOP.get(hh, 6)).items():
            got = u32(r, off) if size == 4 else u16(r, off)
            assert got == v, ("formula di tempo", hex(off), got, v)
            n_val += 1
        n_rec += 1
    return n_rec, n_val


# ------------------------------------------------------------------------------------------------ il design del sensore
def design_sensore(og, ref, dump_stock=None, dump_og=None):
    fb, fo, fs, fd = finestra(RIGA, H), finestra(OG_RIGA, OG_H), finestra(ST_RIGA, ST_H), finestra(DCI_RIGA, DCI_H)
    assert (fo["p"], fo["k"], fo["f2"], fo["ro"], fo["lc"]) == (82, 2, 48, 2014, 121) == tuple(og["summary"]["pdaf"][k] for k in
                                                                                                  ("p", "first_block", "f2", "readout_length", "first_pdaf_row"))
    assert (fs["p"], fs["k"], fs["f2"], fs["ro"], fs["lc"]) == (68, 9, 41, 1704, 457)
    assert (fd["p"], fd["k"], fd["f2"], fd["ro"], fd["lc"]) == (64, 11, 39, 1600, 553)
    if FASCIA == "240":
        assert (fb["p"], fb["k"], fb["f2"], fb["ro"], fb["lc"], fb["start"], fb["pairs"]) == (50, 18, 32, 1270, 889, 919, 1246)
    if FASCIA == "190":                                          # la finestra del modo DCI di Sony, valore per valore
        assert fb == fd
    prove = {}
    # 1. tabelle: la stessa funzione con la finestra dell'open gate ridà i 7 siti di ogsq_fx30_v2
    tab_og, _, _ = siti_tabelle(og, fo)
    pub = {int(s["addr"], 16): (bytes.fromhex(s["old"]), bytes.fromhex(s["new"])) for s in og["patches"] if s["kind"] == "S"}
    assert tab_og == pub, "le regole delle tabelle non ridanno l'open gate"
    controlla_regole_stock(og, pub)
    tab, reg, cells = siti_tabelle(og, fb)
    prove["tabelle"] = "le regole R1-R8 con la finestra dell'open gate ridanno byte per byte i 7 siti tabella di ogsq_fx30_v2; sulle righe stock danno la matrice stock"
    # 2. coppia di record d'immagine
    for nome, righe, crop, usc, front, passo, fase in LRC_CASI:
        assert lrc_passo(crop, front) == passo and lrc_fase(righe, usc, passo) == fase, nome
    pair = {}
    nregole = {}
    global LRC_NUOVO
    LRC_NUOVO = (lrc_passo(H, FRONT[1]), lrc_fase(H + 8, FRONT[1] + 4, lrc_passo(H, FRONT[1])))
    if FASCIA == "240":
        assert LRC_NUOVO == (4167, 7552)
    for p in og["patches"]:
        if p["kind"] != "R":
            continue
        old, new = bytes.fromhex(p["old"]), bytes.fromhex(p["new"])
        regole = regole_record(old, new, fs, fo)
        assert costruisci_record(old, regole, fs, fo) == new, "il modello non ridà il record dell'open gate"
        assert costruisci_record(old, regole, fs, fs) == old
        assert u16(old, LRC_PASSO) == 5625 and u16(old, LRC_FASE) == 5727
        nuovo = costruisci_record(old, regole, fs, fb)
        pair[int(p["addr"], 16)] = (old, nuovo)
        cont = {}
        for r in regole.values():
            cont[r] = cont.get(r, 0) + 1
        nregole[p["addr"]] = cont
        assert u16(nuovo, 0x95E) == RIGA and u16(nuovo, LRC_PASSO) == LRC_NUOVO[0] and u16(nuovo, LRC_FASE) == LRC_NUOVO[1]
    assert len(pair) == 2
    prove["record_immagine"] = ("ogni u16 che cambia fra il record stock (3356 righe) e quello dell'open gate (3976) segue una regola del modello "
                                "a righe di build_og_fx30.py (%s), tranne passo e fase del Lrc verticale (+0x784, +0x78c): la formula "
                                "passo = ceil(crop x 4096 / 2438), fase = floor(((righe - 1) x 4096 - (uscita - 1) x passo) / 2) ridà i tre casi noti "
                                "(stock 5625/5727, open gate 6667/3726, 5.7K 4233/7090)" % json.dumps(nregole))
    # 3. record memorizzati
    n_rec, n_val = verifica_formule_tempo(ref, og)
    prove["formule_tempo"] = "%d valori di tempo in %d record rifatti esatti dalla formula (stock emulati, open gate, DCI, 0x830, 28c0)" % (n_val, n_rec)
    emu = {int(m, 16): bytes.fromhex(h) for m, h in ref["emulated_stock_records"].items()}
    for st, dci in ((0x8C0, 0x5C0), (0x8D0, 0x5D0)):                # la finestra DCI sul record 0x8c0 ridà il 0x5c0 (tranne l'id del modo)
        fd2 = dict(fd)
        got = record_memorizzato(emu[st], fd2, (1, 1))
        diff = [o for o in range(REC) if got[o] != emu[dci][o]]
        assert diff == [0x0, 0x25], (hex(st), [hex(o) for o in diff])
    prove["dci"] = "la finestra DCI (3140 righe dalla riga 510) scritta nei record 0x8c0/0x8d0 ridà i record 0x5c0/0x5d0, tranne +0x0 e +0x25 (id e famiglia del modo)"
    stored, offs_all = {}, set()
    rap = rapporto_verticale(H)
    assert rapporto_verticale(OG_H) == (27, 32) and rapporto_verticale(ST_H) == (1, 1)
    if FASCIA == "240":
        assert rap == (27, 20)
    if FASCIA == "190":
        assert rap == (161, 151)
        prove["rapporto_verticale"] = ("3348/3140 = 837/785 non sta in due byte: 161/151 è l'approssimazione migliore con numeratore e "
                                       "denominatore sotto 256 (3140 x 161/151 = 3347,95; seconda 177/166 = 3348,07)")
    for m in MODES:
        sr = og["stored_records"][hex(m)]
        var = {}
        for sy in ("ntsc", "pal"):
            s = bytes.fromhex(sr[sy]["stock"])
            assert record_memorizzato(s, fo, (27, 32)) == bytes.fromhex(sr[sy]["design"]), (hex(m), sy, "open gate non rifatto")
            assert record_memorizzato(s, fs, (1, 1)) == s
            var[sy] = (s, record_memorizzato(s, fb, rap, stretto=True))
        offs = sorted({k for s, n in var.values() for k in range(REC) if s[k] != n[k]})
        offs_all |= set(offs)
        stored[m] = var
    offs = sorted(offs_all)
    assert offs[:2] == [6, 7] and not (set(offs) & RUNTIME), [hex(o) for o in offs]
    recs_json = {}
    for i, m in zip(IDX, MODES):
        var = stored[m]
        pick = lambda b: bytes(b[k] for k in offs)
        sets = [pick(var["ntsc"][0]), pick(var["ntsc"][1]), pick(var["pal"][0]), pick(var["pal"][1])]
        assert len(set(sets)) == 4, hex(m)
        recs_json[hex(m)] = {"index": i, "offsets_that_differ": [hex(k) for k in offs],
                             **{sy: {"stock": var[sy][0].hex(), "design": var[sy][1].hex(),
                                     "words": {hex(k): [u16(var[sy][0], k), u16(var[sy][1], k)] for k in range(0, REC, 2)
                                               if var[sy][0][k:k + 2] != var[sy][1][k:k + 2]}} for sy in var}}
    prove["record_memorizzati"] = "con la finestra dell'open gate e 27/32 i 10 record (5 modi x NTSC/PAL) di ogsq_fx30_v2 sono rifatti byte per byte"
    # 4. dump veri (facoltativi): byte di partenza
    if dump_stock or dump_og:
        DUMP_PROVE.extend(verifica_dump_sensore(og, ref, tab, dump_stock, dump_og, offs))
    patches = []
    for a, (old, new) in sorted(list(tab.items()) + list(pair.items())):
        kind = "R" if a in pair else "S"
        patches.append({"kind": kind, "addr": hex(a), "old": old.hex(), "new": new.hex(), "where": "file",
                        "note": nota_sito(a, kind, og)})
    assert [p["addr"] for p in patches] == [p["addr"] for p in og["patches"]], "gli stessi 9 siti dell'open gate"
    out = {
        "design": NOMI["sensore"], "build": "fx30_601",
        "title": "FX30 fascia cinema %s, sensor side: 5952 x %d (%s:1) window from row %d in modes 0x820/0x880/0x890/0x8c0/0x8d0 (matrix "
                 "column 1 and the tables that describe it), first stage 5976 x %d into the stock 4336 x 2438 front end, vertical sampling ratio %d/%d"
                 % (ETI + (" DCI" if DCI else ""), H, ETI, RIGA, H + 8, rap[0], rap[1]),
        "status": STATO_DESIGN,
        "artifact": "cpapp-b.bin", "artifact_sha256": og["artifact_sha256"],
        "generated_by": "windows/tools/fasce/costruisci_fasce.py",
        "derived_from": {"design": og["design"], "how": "same nine sites; every new byte from the author's rules and the formulas proved in `proofs`"},
        "modes": [hex(m) for m in MODES], "mode_indices": list(IDX), "levels": {"apply": LIVELLI[PASSI[0]], "put_back": LIVELLI[PASSI[1]], "step_names": PASSI[:2]},
        "levels_note": LIVELLI_NOTA,
        "summary": {"window": [5952, H], "window_row": RIGA, "window_centre": RIGA + H // 2, "stock_window": [5952, ST_H], "stock_window_row": ST_RIGA,
                    "first_stage": [5976, H + 8], "front_end": list(FRONT),
                    "pdaf": {"p": fb["p"], "first_block": fb["k"], "f2": fb["f2"], "readout_length": fb["ro"], "first_pdaf_row": fb["lc"]},
                    "sensor": {"registers": {str(r): [og["summary"]["sensor"]["registers"][str(r)][0], reg[r]] for r in WINDOW_REGS},
                               "start_row_register": [ST_RIGA + ROW_BIAS, fb["start"]], "line_pairs": [(ST_H + 12) // 2, fb["pairs"]],
                               "row_bias": ROW_BIAS, "margins": 12, "column": 1, "cells": {str(r): hex(cells[r]) for r in WINDOW_REGS},
                               "matrix": hex(MATRIX), "matrix_rows": 154},
                    "line_periods_per_frame_24p": 4410, "readout_line_periods": fb["ro"],
                    "readout_ms_23976": round(fb["ro"] * float(tau(bytes.fromhex(og["stored_records"]["0x8c0"]["ntsc"]["stock"]))) / 128000, 2),
                    "lrc_vertical": {"input": H + 8, "output": FRONT[1] + 4, "step_q12": LRC_NUOVO[0], "start": LRC_NUOVO[1]},
                    "vertical_sampling_ratio": list(rap), "sites": len(patches), "bytes": sum(len(p["old"]) // 2 for p in patches),
                    "expected_working_state": {"crop": [5952, H], "front_end": list(FRONT), "second_scaler_takes": "the whole front end",
                                               "file": list(USCITA)}},
        "patches": patches, "record_size": REC,
        "stored_records": {k: {"index": v["index"], "offsets_that_differ": v["offsets_that_differ"],
                               "ntsc": {"stock": v["ntsc"]["stock"], "design": v["ntsc"]["design"]},
                               "pal": {"stock": v["pal"]["stock"], "design": v["pal"]["design"]}} for k, v in recs_json.items()},
        "stored_record_words": {k: {sy: v[sy]["words"] for sy in ("ntsc", "pal")} for k, v in recs_json.items()},
        "stored_record_note": "RAM, filled by the camera at start-up; records base = drive-parameter object +0x10 + index x 0x160 (as ogsq_fx30_v2)",
        "stored_record_extra": [{"offset": "0x6", "old": "01", "new": "%02x" % rap[0], "note": "vertical sampling ratio, numerator"},
                                {"offset": "0x7", "old": "01", "new": "%02x" % rap[1], "note": "vertical sampling ratio, denominator"}],
        "time_fields": {"tau": "(L + den/num) x 128/36 ticks of 1/128 MHz per line; L = record +0x28, num/den = bytes +0x31/+0x32 (0 word: no fraction)",
                        "0xbc": "u32 ceil((2 f2 + 30) x tau)", "0xec, 0xf0": "u16 round(H/2 x tau / 500)",
                        "0xea, 0xee": "u16 round((f2 + 35 + top margin/2) x tau / 500)", "0x150, 0x154": "u16 round(p/2 x tau / 500)"},
        "proofs": prove,
        "not_shown": (["anything on a camera", "that the resize fit (0xa8c274) takes the whole front end with a vertical ratio above 1 (27/20); stock "
                       "modes have 3/1 and 6/1, the open gate 27/32", "that the picture-record row model holds at 2488 rows (proved between 3148 "
                       "and 3976 by the author; 2488 is below)", "phase-detect AF with 50 blocks and f2 = 32 (below every stock value of sensor "
                       "mode 15: 34-41)"] if FASCIA == "240" else
                      ["anything on a camera", "that the resize fit (0xa8c274) takes the whole front end with a vertical ratio above 1 (161/151) that "
                       "is not exact: 3140 x 161/151 = 3347.95 rows instead of 3348; stock modes have 3/1 and 6/1, the open gate 27/32 (exact)",
                       "that the 4K mode's line timing reads 3140 rows (Sony's DCI mode reads them with its own timing; read-out 1600 line periods)",
                       "a file 3840 x 2032: 0.3% taller pixels than square (5952/3140 = 1.896, 3840/2032 = 1.890)"] if FASCIA == "190" else
                      rischi_generata(fb, rap)),
    }
    if GEN:
        out["generated"] = {"rule": "costruisci_fasce.geometria", "base": BASE, "format": FORMATO_LISTA[FASCIA],
                            "choice": FASCE_DEF[FASCIA]["numeri"]}
    return out


# Casi già girati in camera: la 2.40 (2480 righe, 27/20, 50 blocchi, f2 32) e la 1.90 DCI (3140, 161/151,
# 64 blocchi, f2 39). Con l'open gate (3968, 27/32, 82, 48) e lo stock (3348, 1/1, 68, 41) sono i punti dove le regole hanno funzionato.
PROVATI_RIGHE = (2480, 3140, 3348, 3968)
PROVATI_F2 = (32, 39, 41, 48)


def rischi_generata(fb, rap):
    """Ciò che solo la camera può dire per una fascia generata, misurato contro i casi già provati in camera."""
    out = ["anything on a camera (this band is GENERATED by the rule of costruisci_fasce.geometria; the rule's 2.40 and the 1.90 DCI have "
           "run on a camera)"]
    ve = H * Fr(*rap) - VERT_169
    out.append("that the resize fit (0xa8c274) takes the whole front end with the vertical ratio %d/%d (%s; on a camera: 27/20 exact, "
               "161/151 off by 0.05 rows, 27/32 exact)" % (rap[0], rap[1], "exact" if ve == 0 else "off by %+.3f rows: %d x %d/%d = %.3f" % (
                   float(ve), H, rap[0], rap[1], float(H * Fr(*rap)))))
    if abs(ve) > Fr(53, 1000):
        out.append("a vertical ratio off by %+.3f rows, BEYOND the 0.053 rows of the one inexact ratio run on a camera (161/151, the 1.90 DCI)"
                   % float(ve))
    if USCITA[1] % 16:
        out.append("a file height of %d rows, a multiple of 8 but not of 16 (%d mod 32 = %d): every 4K or larger file the encoder wrote so far "
                   "is a multiple of 16 (1600, 2032, 2160, 2560, 3840); XAVC S (H.264) crops the last macroblock row, XAVC HS (HEVC) a partial "
                   "coding block" % (USCITA[1], USCITA[1], USCITA[1] % 32))
    if BASE == "3.8K" and tiene_a0():
        out.append("a %d x %d file above the 4K class (8 847 360 pixels): the unit-type row 3 of L19 (the open gate's) with %d rows, never used "
                   "with this height" % (USCITA[0], USCITA[1], USCITA[1]))
    if BASE == "3.8K" and USCITA[0] * USCITA[1] < 3840 * 1600:
        out.append("a %d x %d file (%.1f Mpx), below the 6.1 Mpx of the 2.40: the lower edge of the 4K class is not known"
                   % (USCITA[0], USCITA[1], USCITA[0] * USCITA[1] / 1e6))
    rs = rapporto_schermo(USCITA)
    if rs != Fr(USCITA[1], USCITA[0]):
        out.append("the rear screen at %d/%d instead of %d/%d (the ratio has to fit in a byte; the view only, not the file)"
                   % (rs.numerator, rs.denominator, Fr(USCITA[1], USCITA[0]).numerator, Fr(USCITA[1], USCITA[0]).denominator))
    if H < min(PROVATI_RIGHE):
        out.append("the picture-record row model at %d rows, below every window run on a camera (2480 rows, the 2.40)" % (H + 8))
    else:
        out.append("the picture-record row model at %d rows (between windows run on a camera: %s)" % (
            H + 8, ", ".join(str(x) for x in PROVATI_RIGHE)))
    passo = lrc_passo(H, FRONT[1])
    if passo < 4096:
        out.append("the vertical Lrc ENLARGING: %d first-stage rows into the %d-row front end, step %d < 4096 in Q12 (every case seen reduces: "
                   "5625 stock, 4167 the 2.40, 6667 the open gate, 4233 the 5.7K; the step 4096 and below were never seen)" % (H + 8, FRONT[1] + 4, passo))
    if fb["f2"] < min(PROVATI_F2):
        out.append("phase-detect AF with %d blocks and f2 = %d, below every value run on a camera (f2 32, the 2.40; stock 34-41)" % (fb["p"], fb["f2"]))
    an = FASCE_DEF[FASCIA]["numeri"]["pixel_fuori_quadrato_pct"]
    if abs(an) >= 0.1:
        out.append("a file %d x %d whose pixels are %.2f%% %s than square (5952/%d = %.4f, %d/%d = %.4f): the window this sensor can read "
                   "(phase-detect blocks in pairs) nearest the format" % (USCITA[0], USCITA[1], abs(an), "taller" if an > 0 else "wider", H,
                                                                         5952 / H, USCITA[0], USCITA[1], USCITA[0] / USCITA[1]))
    if "eccezione_pixel_pct" in FASCE_DEF[FASCIA]["numeri"] and FASCE_DEF[FASCIA].get("regola64"):
        out.append("pixels %.3f%% off square, ABOVE the 0.5%% limit: an exception of the rule (limit %.2f%%; the height a multiple "
                   "of 64 rounded up leaves no window of this sensor within 0.5%%; costruisci_fasce.ECCEZIONE57)"
                   % (abs(an), FASCE_DEF[FASCIA]["numeri"]["eccezione_pixel_pct"]))
    elif "eccezione_pixel_pct" in FASCE_DEF[FASCIA]["numeri"]:
        out.append("pixels %.3f%% off square, ABOVE the rule's 0.5%% limit: this band is the rule's one exception (limit %.2f%%: "
                   "with the height a multiple of 16 no window of this sensor is within 0.5%%; costruisci_fasce.ECCEZIONE_PIXEL)"
                   % (abs(an), FASCE_DEF[FASCIA]["numeri"]["eccezione_pixel_pct"]))
    return out


def nota_sito(a, kind, og):
    base = next(p["note"] for p in og["patches"] if int(p["addr"], 16) == a)
    if kind == "R":
        return ("%s picture record of modes 0x820/0x880/0x890/0x8c0/0x8d0: first stage %d rows (crop 5952 x %d), Lrc %d -> %d rows (step %d, "
                "start %d) into the stock 4336 x 2438 front end" % ("left" if "left" in base else "right", H + 8, H, H + 8, FRONT[1] + 4, *LRC_NUOVO))
    fb = finestra(RIGA, H)
    if a != min(int(p["addr"], 16) for p in og["patches"] if MATRIX <= int(p["addr"], 16) < MATRIX + 3080):
        return re.sub(r"window row 406 -> 94|406 -> 94|9 -> 2|3348 -> 3968|68 -> 82|457 -> 121|41 -> 48|1704 -> 2014", lambda m: {
            "window row 406 -> 94": "window row 406 -> %d" % RIGA, "406 -> 94": "406 -> %d" % RIGA, "9 -> 2": "9 -> %d" % fb["k"],
            "3348 -> 3968": "3348 -> %d" % H, "68 -> 82": "68 -> %d" % fb["p"], "457 -> 121": "457 -> %d" % fb["lc"], "41 -> 48": "41 -> %d" % fb["f2"],
            "1704 -> 2014": "1704 -> %d" % fb["ro"]}[m.group(0)], base)
    st = finestra(ST_RIGA, ST_H)
    reg = lambda f: {6: f["start"] & 255, 7: f["start"] >> 8, 8: f["pairs"] & 255, 9: f["pairs"] >> 8, 14: f["k"], 16: f["p"] // 2, 25: f["f2"]}
    rs, rb = reg(st), reg(fb)
    return ("register matrix 0x1038d1c, column 1 (modes 0x820, 0x880, 0x890, 0x8c0, 0x8d0), rows of registers 6..25: " +
            ", ".join("register %d %d -> %d" % (r, rs[r], rb[r]) for r in WINDOW_REGS) +
            " (start row %d -> %d, line pairs %d -> %d)" % (st["start"], fb["start"], st["pairs"], fb["pairs"]))


def leggi_pagine(cart, prefisso, pagine):
    mem = {}
    for p in pagine:
        f = Path(cart) / ("cp_%s_%08x.bin" % (prefisso, p))
        b = f.read_bytes()
        assert len(b) == 4096
        mem[p] = b
    return lambda a, n: b"".join(bytes([mem[(a + k) & ~0xFFF][(a + k) & 0xFFF]]) for k in range(n))


def verifica_dump_sensore(og, ref, tab, dump_stock, dump_og, offs_fascia):
    righe = []
    controllati = sorted(set(offs_fascia) | {int(x, 16) for x in og["stored_records"]["0x8c0"]["offsets_that_differ"]} | set(range(0x28, 0x40)))
    assert not set(controllati) & RUNTIME
    ids = [int(x, 16) if isinstance(x, str) else x for x in ref["mode_ids"]]
    for cart, stato in ((dump_stock, "stock"), (dump_og, "open gate")):
        if not cart:
            continue
        mat = leggi_pagine(cart, "matrix", (0x1038000, 0x1039000))
        rec = leggi_pagine(cart, "records", (0x20D9000, 0x20DA000, 0x20DB000))
        mlo = min(a for a in tab if MATRIX <= a < MATRIX + 3080)
        want = next(bytes.fromhex(p["old"] if stato == "stock" else p["new"]) for p in og["patches"] if int(p["addr"], 16) == mlo)
        assert mat(mlo, len(want)) == want, ("matrice", stato)
        for m in MODES:
            got = rec(int(ref["records_address"], 16) + ids.index(m) * REC, REC)
            want = bytes.fromhex(og["stored_records"][hex(m)]["ntsc"]["stock" if stato == "stock" else "design"])
            diff = [o for o in controllati if got[o] != want[o]]
            assert not diff, ("record", hex(m), stato, [hex(o) for o in diff])
        righe.append("%s (%s): matrice colonna 1 uguale al design; nei cinque record NTSC i %d byte controllati (siti della fascia e "
                     "dell'open gate, riga di tempo +0x28..+0x3f) uguali al design" % (Path(cart).name, stato, len(controllati)))
    return righe


# ------------------------------------------------------------------------------------------------ uscita (C16/C17)
def design_uscita(osz, dump_stock=None, dump_og=None):
    s = osz["sites"][0]
    assert s["ram_address"] == "0x155d444" and s["old"] == "000f7008" and s["new"] == "000f000a"
    enc = lambda w, h: struct.pack("<HH", w, h).hex()
    assert enc(3840, 2160) == s["old"] and enc(3840, 2560) == s["new"], "la forma della parola"
    prove = ["la parola (u16 larghezza, u16 altezza) riscritta con 3840 x 2560 ridà la parola di outsz2560_fx30_v1"]
    for cart, want in ((dump_stock, s["old"]), (dump_og, s["new"])):
        if cart:
            b = (Path(cart) / "cp_sizetable_0155d000.bin").read_bytes()
            assert b[0x444:0x448].hex() == want
            for g in osz["guards"]:
                a = int(g["ram_address"], 16) - 0x155D000
                assert b[a:a + len(g["bytes"]) // 2].hex() == g["bytes"], (Path(cart).name, g)
            DUMP_PROVE.append("%s: la parola %s e le due guardie come nel design" % (Path(cart).name, want))
    out = {k: osz[k] for k in ("build", "camera", "kind", "artifact", "emulated_image_sha256", "table", "precondition", "restore")}
    out.update({"design": NOMI["uscita"],
                "title": "Output size of the stock 4K size class: 3840x2160 to 3840x%d (%s:1), in the coprocessor's movie size table (RAM) (FX30 6.01)" % (USCITA[1], ETI),
                "generated_by": "windows/tools/fasce/costruisci_fasce.py", "derived_from": {"design": osz["design"]},
                "status": STATO_DESIGN,
                "levels": {"apply": LIVELLI[PASSI[2]], "put_back": LIVELLI[PASSI[3]], "step_names": PASSI[2:4]},
                "summary": {"sites": 1, "bytes": 4, "output_size": list(USCITA), "picture_bytes_3840x%d_at_1.5_bytes" % USCITA[1]: 3840 * USCITA[1] * 3 // 2,
                            "stock_output_unit_bytes": osz["summary"]["stock_output_unit_bytes"],
                            "goes_with": ["%s (the sensor side)" % NOMI["sensore"], ("no unit change: 3840 x %d is smaller than the stock 3840 x 2160" % USCITA[1]) if USCITA[1] <= 2160 else
                                          ("no unit change: 3840 x %d is larger than the stock 3840 x 2160 but smaller than the open gate's 3840 x 2560, "
                                           "whose output size step changes only this word too" % USCITA[1])]},
                "sites": [{"ram_address": s["ram_address"], "old": s["old"], "new": enc(*USCITA),
                           "note": "size class 3, second entry: output width and height 3840 x 2160 -> 3840 x %d [A7 IV 0x143c7bc]" % USCITA[1]}],
                "guards": osz["guards"], "proofs": prove})
    return out


# ------------------------------------------------------------------------------------------------ encoder (C19/C20)
def ricodifica(p, h):
    """I byte nuovi di un sito dell'encoder con l'altezza h, nella stessa forma del design dell'open gate."""
    k, old = p["kind"], bytes.fromhex(p["old"])
    if k in ("A1-desc", "L1-comb") or (k == "A2-profile" and len(old) == 2):
        assert old == struct.pack("<H", 2160)
        return struct.pack("<H", h)
    if k == "A2-profile":
        assert old == struct.pack("<I", 2160)
        return struct.pack("<I", h)
    if k == "A3-clip":
        assert old == struct.pack("<3I", 8192, 4320, 3)
        return struct.pack("<3I", 3840, h, 23)
    if k == "L4-mp4size":
        assert old == struct.pack("<I", 0x52800000 | (2160 << 5) | 6)          # movz w6, #0x870
        return struct.pack("<I", 0x52800000 | (h << 5) | 6)
    raise AssertionError(k)


SOGLIA_UNITA = 8847360                   # 4096 x 2160: sopra, la riga 3 dei tipi di unità (il sito A0-unit di L19)


def tiene_a0():
    """La fascia ha più pixel della soglia (la 1.66: 3840 x 2312): tiene il sito A0-unit di L19 com'è, come l'open gate 3840 x 2560."""
    return USCITA[0] * USCITA[1] > SOGLIA_UNITA


def design_encoder(ogf):
    prove = []
    tenuti, tolti = [], []
    for p in ogf["patches"]:
        if p["kind"] == "A0-unit":
            if tiene_a0():
                tenuti.append(dict(p, note=p["note"] + " (kept as in %s: 3840 x %d is above the 4K class too)" % (ogf["design"], USCITA[1])))
            else:
                tolti.append(p)
            continue
        assert ricodifica(p, 2560).hex() == p["new"], (p["kind"], p["file_off"])
        q = dict(p)
        q["new"] = ricodifica(p, USCITA[1]).hex()
        q["note"] = re.sub(r"2560", str(USCITA[1]), p["note"]).replace("#0xa00", "#%#x" % USCITA[1]).replace("3:2", ETI + ":1")
        tenuti.append(q)
    assert (len(tenuti), len(tolti)) == ((107, 0) if tiene_a0() else (106, 1))
    prove.append("i %s, riscritti con 2560, ridanno i byte nuovi di ogfile2560_hs_s_fx30_v2 (u16 / u32 / riga clip / movz w6)"
                 % ("106 siti dell'altezza" if tiene_a0() else "106 siti tenuti"))
    px = "{:,}".format(USCITA[0] * USCITA[1]).replace(",", " ")
    if tiene_a0():
        assert USCITA[0] * USCITA[1] <= 3840 * 2560
        prove.append("il sito A0-unit (riga 3 dei tipi di unità, sopra 8 847 360 pixel) resta quello di ogfile2560_hs_s_fx30_v2: 3840 x %d = %s "
                     "pixel sta sopra la soglia, come l'open gate 3840 x 2560 (9 830 400), che la usa in camera" % (USCITA[1], px))
    else:
        assert USCITA[0] * USCITA[1] <= SOGLIA_UNITA
        prove.append(("il sito A0-unit (riga 3 dei tipi di unità, sopra 8 847 360 pixel) NON serve: 3840 x %d = %s pixel resta nella classe "
                      % (USCITA[1], px)) + "4K come lo stock 3840 x 2160; la riga 3 diventa una guardia (deve essere stock)")
    out = {k: ogf[k] for k in ("family", "format", "build", "artifact_sha256", "level", "libmpr_code_guards")}
    out.update({"design": NOMI["encoder"],
                "title": ("A 3840 by %d file (%s:1) on XAVC HS 4K and on XAVC S 4K at 23.98p and 25p: ogfile2560_hs_s_fx30_v2's sites with the height "
                          "%d, %s; the MP4 headers (tkhd, stsd, Sony's PROF) say 3840x%d")
                         % (USCITA[1], ETI, USCITA[1], ("with the unit-type row of L19 (3840 x %d is above the 4K class, as the open gate)" if tiene_a0() else
                                                        "without the unit-type row (3840 x %d stays in the 4K class)") % USCITA[1], USCITA[1]),
                "generated_by": "windows/tools/fasce/costruisci_fasce.py", "derived_from": {"design": ogf["design"]},
                "status": STATO_DESIGN, "raster": list(USCITA), "rates": ogf["rates"],
                "levels": {"apply": LIVELLI[PASSI[4]], "put_back": LIVELLI[PASSI[5]], "step_names": PASSI[4:6]},
                "goes_with": "%s (sensor) and %s (output size), all in coprocessor RAM" % (NOMI["sensore"], NOMI["uscita"]),
                "summary": {"libmpr.so": ogf["summary"]["libmpr.so"], "av-cam.bin": {"sites": 101 if tiene_a0() else 100,
                            "bytes": ogf["summary"]["av-cam.bin"]["bytes"] - (0 if tiene_a0() else 16), "code_sites": 0}},
                "sites_by_kind": {k: v for k, v in ogf["sites_by_kind"].items() if k != "A0-unit" or tiene_a0()},
                **({} if tiene_a0() else {"unit_row_guard": {"file_off": tolti[0]["file_off"], "bytes": tolti[0]["old"],
                                          "note": "unit-type row 3 stays stock: checked as a guard (kind 0) by %s and %s" % tuple(PASSI[4:6])}}),
                "while_applied": ["the format's other frame rates find no descriptor: their recordings are refused at encoder open (as with the open gate)",
                                  "the MP4 headers say 3840 by %d; Sony's XML still says 3840x2160" % USCITA[1]],
                "descriptors": ogf["descriptors"], "patches": tenuti, "optional_sites": [],
                "mp4_meta": {"what": ogf["mp4_meta"]["what"].replace("3840x2560", "3840x%d" % USCITA[1]),
                             "sites": [{"file_off": s["file_off"], "stock": s["stock"], "note": s["note"].replace("2560", str(USCITA[1]))} for s in ogf["mp4_meta"]["sites"]]},
                "proofs": prove})
    return out


# ------------------------------------------------------------------------------------------------ schermo (D16/D17)
def thumb_mov_w(rd, imm):
    """MOV.W rd, #imm (T2, imm8 senza rotazione): 4f f0 imm rd."""
    assert 0 <= imm < 256
    return bytes((0x4F, 0xF0, imm, rd))


def rapporto_schermo(usc):
    """Altezza / larghezza del file, come n/d con n e d in un byte (mov.w lr, #n; movs r0, #d). Se non ci sta (la 1.85: 2072/3840 = 259/480),
    la frazione più vicina con n, d < 256: lo schermo mostra la fascia con un errore sotto lo 0,1% (solo la vista, non il file)."""
    rat = Fr(usc[1], usc[0])
    if rat.numerator < 256 and rat.denominator < 256:
        return rat
    best = min((abs(Fr(n, d) - rat), d, n) for d, n in coppie_vicine(rat))
    assert best[0] / rat < Fr(1, 1000), (usc, best)
    return Fr(best[2], best[1])


def design_schermo(lcd, dump=None):
    rat = rapporto_schermo(USCITA)
    if FASCIA == "240":
        assert rat == Fr(5, 12)
    ws = {s["ram_address"]: s for s in lcd["sites"]}
    a1, a2 = ws["0x1e3048"], ws["0x1e304c"]
    assert bytes.fromhex(a1["old"]) == thumb_mov_w(0x0E, 9) and bytes.fromhex(a1["new"]) == thumb_mov_w(0x0E, 2)
    assert a2["old"] == "102007e0" and a2["new"] == "032007e0"              # movs r0, #16 / #3; b ...
    siti = [{"ram_address": "0x1e3048", "old": a1["old"], "new": thumb_mov_w(0x0E, rat.numerator).hex(),
             "note": "picture-ratio function, 16:9 picture: numerator 9 -> %d (mov.w lr, #%d)" % (rat.numerator, rat.numerator)},
            {"ram_address": "0x1e304c", "old": a2["old"], "new": bytes((rat.denominator, 0x20, 0x07, 0xE0)).hex(),
             "note": "picture-ratio function, 16:9 picture: denominator 16 -> %d (movs r0, #%d)" % (rat.denominator, rat.denominator)}]
    # riquadri AF / tracking: colonna 16:9 delle tre tabelle; riga 0 e 2 (pannello 4:3, uscita 2) e riga 1 (pannello 3:2)
    stock_rect = {0: (0, 60, 640, 360), 1: (0, 38, 640, 404), 2: (0, 60, 640, 360)}

    def rect(r, ratio):
        h_169 = stock_rect[r][3]                                     # altezza della 16:9 nella griglia 640 x 480 di quella riga
        h = Fr(h_169) * ratio / Fr(9, 16)
        hq = 4 * rnd(h / 4)                                           # altezza a multiplo di 4 (stock 404 per 405; open gate 428 per 426,7)
        if h == 480 or hq > 480:
            hq = 480
        return (0, (480 - hq) // 2, 640, hq)
    og_rect = {0: (0, 26, 640, 428), 1: (0, 0, 640, 480), 2: (0, 26, 640, 428)}
    assert all(rect(r, Fr(2, 3)) == og_rect[r] for r in og_rect), "la regola delle cornici non ridà l'open gate"
    assert all(rect(r, Fr(9, 16)) == stock_rect[r] for r in stock_rect)
    band_rect = {r: rect(r, rat) for r in (0, 1, 2)}
    if FASCIA == "240":
        assert band_rect == {0: (0, 106, 640, 268), 1: (0, 90, 640, 300), 2: (0, 106, 640, 268)}
    n = 0
    for s in lcd["sites"]:
        a = int(s["ram_address"], 16)
        if not 0xDE78DC <= a < 0xDE7A44:
            continue
        r = ((a - 0xDE78DC) % 0x78) // 40                              # riga r alla tabella + 8 * (5 r + 3): la colonna 16:9
        half = ((a - 0xDE78DC) % 0x78 - 40 * r - 24) // 4              # 0: (x, y); 1: (w, h)
        assert half in (0, 1) and ((a - 0xDE78DC) % 0x78 - 40 * r - 24) % 4 == 0, s
        x, y, w, hh = band_rect[r]
        new = struct.pack("<HH", x, y) if half == 0 else struct.pack("<HH", w, hh)
        ox, oy, ow, oh = og_rect[r]
        assert s["new"] == (struct.pack("<HH", ox, oy) if half == 0 else struct.pack("<HH", ow, oh)).hex(), s
        siti.append({"ram_address": s["ram_address"], "old": s["old"], "new": new.hex(),
                     "note": s["note"].split(": (")[0] + ": %s to %s" % (stock_rect[r], band_rect[r])})
        n += 1
    assert n == 18
    # guardie: quelle di S16 e, come guardie, le 10 parole di S16 che la fascia lascia stock (De-Squeeze e ritaglio 2.0x)
    guardie = [dict(g) for g in lcd["guards"]]
    for s in lcd["sites"]:
        if s["ram_address"] not in {x["ram_address"] for x in siti}:
            guardie.append({"ram_address": s["ram_address"], "bytes": s["old"], "note": "stays stock with the band: " + s["note"]})
    assert len(guardie) == 42 and len(siti) == 20
    prove = ["le due parole del rapporto riscritte con 2/3 e le 18 cornici con la regola (altezza a multiplo di 4, centrata nella griglia 640 x 480) "
             "ridanno i byte nuovi di lcd32dsq_fx30_v1; con 9/16 ridanno lo stock"]
    if dump:
        pg = {0x1E2000: "cp_display0_001e2000.bin", 0x1E3000: "cp_display1_001e3000.bin", 0x663000: "cp_display2_00663000.bin", 0xDE7000: "cp_display3_00de7000.bin"}
        mem = {k: (Path(dump) / v).read_bytes() for k, v in pg.items()}
        rd = lambda a, n: mem[a & ~0xFFF][a & 0xFFF:(a & 0xFFF) + n]
        for s in siti:
            assert rd(int(s["ram_address"], 16), 4).hex() == s["old"], s
        for g in guardie:
            assert rd(int(g["ram_address"], 16), len(g["bytes"]) // 2).hex() == g["bytes"], g
        DUMP_PROVE.append("%s: i 20 siti e le 42 guardie hanno i byte stock" % Path(dump).name)
    out = {k: lcd[k] for k in ("build", "camera", "kind", "artifact", "artifact_sha256")}
    out.update({"design": NOMI["schermo"],
                "title": "FX30 6.01: rear screen shows the band's live view at %s:1 (16:9 ratio 9/16 -> %d/%d, focus and tracking frames' 16:9 entries "
                         % (ETI, rat.numerator, rat.denominator) +
                         "for both panel shapes); the De-Squeeze words stay stock (use De-Squeeze Off)",
                "generated_by": "windows/tools/fasce/costruisci_fasce.py", "derived_from": {"design": lcd["design"]},
                "status": STATO_DESIGN,
                "levels": {"apply": LIVELLI[PASSI[6]], "put_back": LIVELLI[PASSI[7]], "step_names": PASSI[6:8]},
                "summary": {"sites": len(siti), "bytes": 4 * len(siti), "guards": len(guardie), "ratio_stock": "9/16", "ratio_new": "%d/%d" % (rat.numerator, rat.denominator),
                            "frame_rectangles_new": {"rear output, 4:3 panel": list(band_rect[0]), "rear output, 3:2 panel": list(band_rect[1]),
                                                     "second output": list(band_rect[2])}},
                "sites": siti, "guards": guardie, "proofs": prove,
                "not_shown": ["anything on a camera", "whether the focus frames show with the open-gate screen step either"]})
    return out


# ------------------------------------------------------------------------------------------------ intestazioni
HEAD_T = "/* Generated by windows/tools/fasce/costruisci_fasce.py from modding/designs/%s.json (FX30 6.01, fascia cinema {eti}; bench only). Do not edit. */"


def head(name):
    return HEAD_T.replace("{eti}", ETI + (" DCI" if DCI else "") + (" (%s, generated)" % BASE if GEN else "")) % name


def dci_lines():
    """La 1.90 DCI: FASCIA_DCI, che readcheck.c chiede ai livelli 4xx e vieta ai 2xx/3xx (una fascia non si compila con l'altra). Una fascia
    generata: FASCIA_GEN = il suo numero (livello / 100), che readcheck.c confronta con -DSHOWN_LEVEL."""
    return (["#define FASCIA_DCI 1"] if DCI else []) + (["#define FASCIA_GEN %d" % GEN] if GEN else [])
hx = lambda b: ", ".join("0x%02x" % x for x in b)


def intestazione_sensore(d, h_l5_text, campo="old"):
    """campo = "new" per una fascia 5.7K: i suoi byte di partenza sono quelli che K5 lascia (site<k>_new dell'intestazione di og57n)."""
    name = d["design"]
    sites = [(int(p["addr"], 16), bytes.fromhex(p["old"]), bytes.fromhex(p["new"])) for p in d["patches"]]
    # i byte stock di ogni sito sono quelli dell'intestazione pubblicata di L5 (confrontati dall'autore con cpapp-b.bin)
    for k, (a, old, _) in enumerate(sites):
        m = re.search(r"static const u8 site%d_%s\[(\d+)\] = \{([^}]*)\};" % (k, campo), h_l5_text)
        assert m and bytes(int(x, 16) for x in m.group(2).split(",")) == old, k
        assert re.search(r"\{ 0x%x, %d, site%d_old, site%d_new, 0, 0 \}" % (a, len(old), k, k), h_l5_text)
        lo, hi = a & ~63, (a + len(old) + 63) & ~63
        assert hi - lo <= 4096 and 0xC00000 <= lo
    out = [head(name), "/* %d sites, %d bytes. Stock bytes = those of expected_sites_ogsq_fx30_v2.h (the author's, compared with cpapp-b.bin %s). */"
           % (len(sites), sum(len(o) for _, o, _ in sites), d["artifact_sha256"][:16]), '#define FASCIA_DESIGN "%s"' % name] + dci_lines()
    rows = []
    for k, (a, old, new) in enumerate(sites):
        for tag, data in (("old", old), ("new", new)):
            out.append("static const u8 site%d_%s[%d] = { %s };" % (k, tag, len(data), hx(data)))
        rows.append("    { 0x%x, %d, site%d_old, site%d_new, 0, 0 }," % (a, len(old), k, k))
    srs = d["stored_records"]
    offs = [int(x, 16) for x in srs["0x820"]["offsets_that_differ"]]
    stock, new = [], []
    for m in MODES:
        sr = srs[hex(m)]
        assert [int(x, 16) for x in sr["offsets_that_differ"]] == offs
        st_m, nw_m = [], []
        for v in ("ntsc", "pal"):
            s, n = bytes.fromhex(sr[v]["stock"]), bytes.fromhex(sr[v]["design"])
            assert all(s[k] == n[k] for k in range(REC) if k not in offs)
            st_m.append(bytes(s[k] for k in offs))
            nw_m.append(bytes(n[k] for k in offs))
        stock.append(st_m)
        new.append(nw_m)
    arr = lambda t: "{ " + ", ".join("{ " + ", ".join("{ %s }" % hx(v) for v in m) + " }" for m in t) + " }"
    out += ["#define MULTI_REC 1", "#define N_RECS %d" % len(MODES), "#define REC_VARIANTS 2", '#define REC_VARIANTS_TEXT "NTSC 60 Hz or PAL 50 Hz"',
            "#define REC_BYTES %d" % len(offs),
            "static const u32 rec_modes[N_RECS] = { %s };" % ", ".join("0x%x" % m for m in MODES),
            "static const char *const rec_mode_text[N_RECS] = { %s };" % ", ".join('"%#x"' % m for m in MODES),
            'static const char *const rec_variant_name[REC_VARIANTS] = { "NTSC (60 Hz)", "PAL (50 Hz)" };',
            "static const unsigned short rec_offs[REC_BYTES] = { %s };" % ", ".join("0x%x" % k for k in offs),
            "/* per mode (rec_modes order), per variant (NTSC, PAL): the bytes at rec_offs before and after */",
            "static const u8 rec_stock[N_RECS][REC_VARIANTS][REC_BYTES] = %s;" % arr(stock),
            "static const u8 rec_new[N_RECS][REC_VARIANTS][REC_BYTES] = %s;" % arr(new),
            '#define SITES_TEXT "%d"' % len(sites), '#define ALL_TEXT "%d"' % (len(sites) + len(MODES)),
            "/* offs: null for a site whose `length` bytes all change; else the offsets, inside `length` bytes, of the noffs bytes that change. */",
            "struct cp_site { u64 address; u32 length; const u8 *stock; const u8 *changed; const unsigned short *offs; u32 noffs; };",
            "static const struct cp_site cp_sites[] = {"] + rows + ["};"]
    # la struttura (righe #define, dichiarazioni) è quella dell'intestazione di L5: stesse righe, a parte i byte
    norm = lambda t: [re.sub(r"\{[^{}]*\}|\[\d+\]|\d+|\"[^\"]*\"", "#", x) for x in t.splitlines() if not x.startswith("/*")]
    ref = [x for x in norm(h_l5_text)]
    mine = [x for x in norm("\n".join(out)) if "FASCIA_DESIGN" not in x and "FASCIA_DCI" not in x and "FASCIA_GEN" not in x]
    assert mine == ref, "la forma dell'intestazione non è quella di L5"
    return "\n".join(out) + "\n"


def intestazione_parole(d, h_ref_text, anche_nuovi=False):
    """anche_nuovi = True per una fascia 5.7K: i byte di partenza possono essere quelli che il passo del kit 5.7K scrive (K16, S16)."""
    name = d["design"]
    sites = [(int(s["ram_address"], 16), bytes.fromhex(s["old"]), bytes.fromhex(s["new"])) for s in d["sites"]]
    guards = [(int(g["ram_address"], 16), bytes.fromhex(g["bytes"])) for g in d["guards"]]
    assert all(len(o) == len(n) == 4 and o != n and a % 4 == 0 for a, o, n in sites)
    assert all(0 < len(b) <= 16 for _, b in guards)
    assert not any(a < sa + 4 and sa < a + len(b) for a, b in guards for sa, _, _ in sites), "una guardia sopra un sito"
    # ogni byte stock (siti e guardie) è nell'intestazione pubblicata di riferimento, come sito stock o come guardia
    ref = {}
    for a, s, c in re.findall(r"\{ (0x[0-9a-f]+), \{ ([^}]*) \}, \{ ([^}]*) \} \},", h_ref_text):
        for k, x in enumerate(s.split(",")):
            ref.setdefault(int(a, 16) + k, set()).add(int(x, 16))
        for k, x in enumerate(c.split(",") if anche_nuovi else []):
            ref.setdefault(int(a, 16) + k, set()).add(int(x, 16))
    for a, n, b in re.findall(r"\{ (0x[0-9a-f]+), (\d+), \{ ([^}]*) \} \},", h_ref_text):
        for k, x in enumerate(b.split(",")[:int(n)]):
            ref.setdefault(int(a, 16) + k, set()).add(int(x, 16))
    for a, b in [(a, o) for a, o, _ in sites] + guards:
        assert all(b[k] in ref.get(a + k, ()) for k in range(len(b))), ("byte stock non pubblicato", hex(a))
    out = [head(name), "/* Words of the coprocessor's tables (cpapp-b.bin 6.01): %d site(s), %d guard(s). */" % (len(sites), len(guards)),
           '#define WORDS_DESIGN "%s"' % name, '#define FASCIA_DESIGN "%s"' % name] + dci_lines() + [
           "struct ram_word { u32 address; u8 stock[4]; u8 changed[4]; };", "static const struct ram_word ram_words[] = {"]
    out += ["    { 0x%x, { %s }, { %s } }," % (a, hx(o), hx(n)) for a, o, n in sites]
    out += ["};", "/* bytes beside the sites that must be as listed before anything is written */",
            "struct ram_guard { u32 address; u32 len; u8 bytes[16]; };", "static const struct ram_guard ram_guards[] = {"]
    out += ["    { 0x%x, %d, { %s } }," % (a, len(b), hx(b.ljust(16, b"\0"))) for a, b in guards]
    out += ["};"]
    return "\n".join(out) + "\n"


def intestazione_encoder(d, h2_text):
    """Dall'intestazione pubblicata di L19 (ogfile2560_hs_s_fx30_v2): stesse voci e stessi byte stock; kind 1 con i byte della fascia;
    la riga 3 dei tipi di unità diventa una guardia (kind 0)."""
    ent = re.compile(r"    \{ (0x[0-9a-f]+), (\d+), ([012]), \{ ([^}]*) \}, \{ ([^}]*) \} \},")
    by = lambda s, n: bytes(int(x, 16) for x in s.split(","))[:n]
    sites = {("av-cam.bin" if p["binary"] == "av-cam.bin" else "libmpr.so", int(p["file_off"], 16)): p for p in d["patches"]}
    unit = int(d["unit_row_guard"]["file_off"], 16) if "unit_row_guard" in d else None
    out_lines, tab, seen = [], None, set()
    for line in h2_text.splitlines():
        if line.startswith("/* Generated"):
            out_lines.append(head(d["design"]))
            continue
        if line.startswith("#define MP_DESIGN"):
            out_lines += ['#define MP_DESIGN "%s"' % d["design"], '#define FASCIA_DESIGN "%s"' % d["design"]] + dci_lines()
            continue
        m_tab = re.match(r"static const struct mp_site (mp_av|mp_lm)\[\]", line)
        if m_tab:
            tab = "av-cam.bin" if m_tab.group(1) == "mp_av" else "libmpr.so"
        m = ent.match(line)
        if m:
            off, n, kind = int(m.group(1), 16), int(m.group(2)), int(m.group(3))
            st, ch = by(m.group(4), n), by(m.group(5), n)
            if kind == 1:
                if tab == "av-cam.bin" and off == unit:
                    assert st.hex() == d["unit_row_guard"]["bytes"]
                    line = "    { 0x%x, %d, 0, { %s }, { %s } }," % (off, n, hx(st.ljust(16, b"\0")), hx(bytes(16)))
                else:
                    p = sites[(tab, off)]
                    assert bytes.fromhex(p["old"]) == st and len(st) == n
                    seen.add((tab, off))
                    line = "    { 0x%x, %d, 1, { %s }, { %s } }," % (off, n, hx(st.ljust(16, b"\0")), hx(bytes.fromhex(p["new"]).ljust(16, b"\0")))
        out_lines.append(line)
    assert seen == set(sites), "siti del design che l'intestazione di L19 non ha"
    return "\n".join(out_lines) + "\n"


def verifica_e36(d_enc, cart):
    """I byte stock dei siti e delle guardie dell'encoder sul dump E36 vero (zone avcam_tables, libmpr)."""
    c = Path(cart)
    av = (c / "avcam_tables_av-cam_bin_390000.bin").read_bytes()
    mp4 = (c / "libmpr_mp4writer_libmpr_so_21f000.bin").read_bytes()
    comb = (c / "libmpr_videoparamcomb_libmpr_so_2ca000.bin").read_bytes()
    n = 0
    for p in d_enc["patches"]:
        off, old = int(p["file_off"], 16), bytes.fromhex(p["old"])
        if p["binary"] == "av-cam.bin":
            got = av[off - 0x390000:off - 0x390000 + len(old)]
        elif 0x21F000 <= off < 0x21F000 + len(mp4):
            got = mp4[off - 0x21F000:off - 0x21F000 + len(old)]
        else:
            got = comb[off - 0x2CA000:off - 0x2CA000 + len(old)]
        assert got == old, (p["kind"], p["file_off"])
        n += 1
    if "unit_row_guard" in d_enc:
        u = int(d_enc["unit_row_guard"]["file_off"], 16)
        assert av[u - 0x390000:u - 0x390000 + 16].hex() == d_enc["unit_row_guard"]["bytes"]
    return "%s: i byte stock dei %d siti e della riga 3 dei tipi di unità sono quelli della camera" % (c.name, n)


# ------------------------------------------------------------------------------------------------ main
def scrivi(path, text):
    Path(path).write_text(text, encoding="utf8", newline="\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dump-stock", help="a dump_info folder of a stock camera, optional: a check only, the designs do not change")
    ap.add_argument("--dump-og", help="a dump_info folder with the open gate applied, optional: a check only")
    ap.add_argument("--e36", help="a read of the encoder tables, optional: a check only")
    ap.add_argument("--controlla", action="store_true", help="non scrive: confronta con i file già nel repo (esce con 1 se diversi)")
    ap.add_argument("--fascia", choices=sorted(FASCE_DEF), action="append", help="una fascia (si può ripetere); senza: tutte")
    a = ap.parse_args(argv)
    rc = 0
    mie = list(FASCE_DEF)
    for f in a.fascia or sorted(mie, reverse=True):
        imposta(f)
        DUMP_PROVE.clear()
        print("== fascia %s" % ETI)
        rc |= una_fascia(a)
    return rc


def una_fascia(a):
    if BASE == "5.7K":
        return una_fascia57(a)
    og, ref = carica("ogsq_fx30_v2"), json.loads(REFERENCE.read_text(encoding="utf8"))
    sen = design_sensore(og, ref, a.dump_stock, a.dump_og)
    usc = design_uscita(carica("outsz2560_fx30_v1"), a.dump_stock, a.dump_og)
    enc = design_encoder(carica("ogfile2560_hs_s_fx30_v2"))
    if a.e36:
        DUMP_PROVE.append(verifica_e36(enc, a.e36))
    scr = design_schermo(carica("lcd32dsq_fx30_v1"), a.dump_stock)
    files = {
        DES / f"{sen['design']}.json": json.dumps(sen, indent=1) + "\n",
        DES / f"{usc['design']}.json": json.dumps(usc, indent=1) + "\n",
        DES / f"{enc['design']}.json": json.dumps(enc, indent=1) + "\n",
        DES / f"{scr['design']}.json": json.dumps(scr, indent=1) + "\n",
        HELPER / f"expected_sites_{sen['design']}.h": intestazione_sensore(sen, (HELPER / "expected_sites_ogsq_fx30_v2.h").read_text(encoding="utf8")),
        HELPER / f"expected_words_{usc['design']}.h": intestazione_parole(usc, (HELPER / "expected_words_outsz2560_fx30_v1.h").read_text(encoding="utf8")),
        HELPER / f"expected_mp_{enc['design']}.h": intestazione_encoder(enc, (HELPER / "expected_mp_ogfile2560_hs_s_fx30_v2.h").read_text(encoding="utf8")),
        HELPER / f"expected_words_{scr['design']}.h": intestazione_parole(scr, (HELPER / "expected_words_lcd32dsq_fx30_v1.h").read_text(encoding="utf8")),
    }
    for x in DUMP_PROVE:
        print("  dump vero:", x)
    if a.controlla:
        bad = [str(p) for p, t in files.items() if not p.is_file() or p.read_text(encoding="utf8") != t]
        for b in bad:
            print("DIVERSO:", b)
        return 1 if bad else 0
    for p, t in files.items():
        scrivi(p, t)
        print("scritto", p.relative_to(REPO))
    for d in (sen, usc, enc, scr):
        for x in (d["proofs"].values() if isinstance(d["proofs"], dict) else d["proofs"]):
            print("  prova %s: %s" % (d["design"], x if isinstance(x, str) else "; ".join(x)))
    return 0


# ------------------------------------------------------------------------------------------------ base 5.7K
# Una fascia 5.7K va SOPRA il kit 5.7K già applicato (K5 og57n_fx30_v1, K16 og57cp_fx30_v1, K19 ogfile57r300m1_fx30_v4, S16 lcd32dsq_fx30_v1;
# R19/Q19/T19 facoltativi, PRIMA della fascia): i byte di partenza delle sue intestazioni sono quelli che il kit 5.7K lascia, quelli d'arrivo
# la fascia. Il front end è 5760 x h, l'altezza del file: il Lrc verticale
# RIDUCE le H + 8 righe del primo stadio a h + 4 (passo ceil(H x 4096 / h) >= 4096, come ogni modo Sony; per la 2.40 4233, quello di og57n)
# e il secondo stadio va 1:1, come nell'open gate 5.7K (un front end 5760 x 3840 con un Lrc che ingrandisce, passo < 4096, blocca l'encoder).
DES57 = ("og57n_fx30_v1", "og57cp_fx30_v1", "ogfile57r300m1_fx30_v4", "lcd32dsq_fx30_v1")
HELPER57 = HELPER
FRONT57 = (5760, 3840)                                          # il front end di og57n (K5)
# I campi del record d'immagine che seguono l'ALTEZZA del front end (dalle coppie di record di Sony: DCI, 1:1, 4K 16:9 e 3164 righe). Fra open gate 3.8K (front end 4336 x 2438) e og57n (5760 x 3840) cambiano 260
# campi; uguali nei due lati:
#  - FRONTE57_H: front_h + a pad_y + c, verificati su tre altezze (2438, 3840 e la 2160 del modo 1:1 Sony): 30 per lato;
#  - FRONTE57_Q: floor(front_h / 4) + c, verificati sulle stesse tre altezze: 13 per lato;
#  - FRONTE57_IPOTESI: (riga, colonna) che ricomincia la riga quando la colonna supera la metà dell'uscita: con il 5.7K la colonna (orizzontale)
#    ricomincia e la riga è front_h + 9 (nel 3.8K e nel 1:1 + 8); qui si tiene la forma di og57n (front_h + 9): IPOTESI, 2 per lato;
#  - tutti gli altri seguono la larghezza (uguali fra stock e open gate 3.8K, che hanno la stessa misura del front end, e uguali alla regola
#    orizzontale su open gate, DCI e og57n): restano quelli di og57n, perché la larghezza resta 5760. Fra questi, i 10 campi 10 -> 11
#    (+0x79e, +0x7a6, ...) e il bit 13 di R +0x934: sono SOLO nel 5.7K, che è insieme più largo e più alto; si tengono con la larghezza
#    (il limite di un ridimensionatore verticale è la memoria di riga, cioè la larghezza): IPOTESI anche questa, scritta in not_shown.
FRONTE57_H = (0x17A, 0x182, 0x18A, 0x196, 0x19E, 0x1A6, 0x780, 0x790, 0x798, 0x7A0, 0x7A8, 0x7B8, 0x7D4, 0x7D8, 0x7DC, 0x7F0, 0x81A, 0x83A,
              0x844, 0x84C, 0x854, 0x85C, 0x86C, 0x888, 0x88C, 0x890, 0x8A4, 0x8CE, 0x8EE, 0x932)
FRONTE57_Q = (0x1AE, 0x1B6, 0x1BE, 0x1C6, 0x1CE, 0x1D6, 0x8F8, 0x900, 0x908, 0x90C, 0x910, 0x91A, 0x92E)
FRONTE57_IPOTESI = (0x7CC, 0x880)
FRONTE57_LARGHEZZA = {"L": (0x79E, 0x7A6, 0x7B6, 0x852, 0x85A, 0x86A), "R": (0x7A6, 0x7B6, 0x85A, 0x86A, 0x934)}   # 10 -> 11, bit 13
RQT57 = ("bitrate57_150m_hs422_fx30_v1", "bitrate57_150m_hs420_fx30_v1", "chroma57_422_70m_fx30_v1")   # R19, Q19, T19
ALTEZZA16 = struct.pack("<HH", 5760, 3840)                     # (u16 larghezza, u16 altezza) del 5.7K nei siti di K19
ALTEZZA32 = struct.pack("<II", 5760, 3840)                     # (u32, u32)
MOVZ_ALTEZZA57 = (0x21FF68, 0x2200A0)                          # `mov w6, #0xf00`: altezza della traccia MP4 (AVC, HEVC) dopo K19


def base57_presente():
    """La base 5.7K si costruisce dove ci sono i design d'ingresso del 5.7K e la cartella delle intestazioni."""
    return all((DES / ("%s.json" % n)).is_file() for n in DES57) and HELPER57.is_dir()


def movz(rd, imm):
    assert 0 <= imm < 0x10000
    return struct.pack("<I", 0x52800000 | (imm << 5) | rd)


def lrc57(h, front_h):
    """Il Lrc verticale: H + 8 righe del primo stadio verso front_h + 4 (pad_y 2 come og57n)."""
    passo = lrc_passo(h, front_h)
    return passo, lrc_fase(h + 8, front_h + 4, passo)


def costruisci_record57(base, regole, g_old, g, front_h):
    """Il record d'immagine di og57n (finestra g_old = 3968 righe) con i campi della finestra spostati come fra lo stock e l'open gate 4K
    (regole_record), i campi dell'altezza del front end portati da 3840 a front_h (FRONTE57_*) e il Lrc verticale verso front_h + 4."""
    d = {"H": g["h"] - g_old["h"], "H/2": Fr(g["h"] - g_old["h"], 2), "H/4": Fr(g["h"] - g_old["h"], 4), "p": g["p"] - g_old["p"],
         "H+2f2": g["h"] - g_old["h"] + 2 * (g["f2"] - g_old["f2"])}
    out = bytearray(base)
    passo, fase = lrc57(g["h"], front_h)
    campi = {o: front_h - FRONT57[1] for o in FRONTE57_H + FRONTE57_IPOTESI}
    campi.update({o: front_h // 4 - FRONT57[1] // 4 for o in FRONTE57_Q})
    assert not set(campi) & set(regole), "un campo dell'altezza del front end segue anche la finestra"
    for o, dv in campi.items():
        struct.pack_into("<H", out, o, u16(base, o) + dv)
    for o, r in regole.items():
        if r == "row":
            v = g["row"]
        elif r == "lrc":
            v = passo if o == LRC_PASSO else fase
        else:
            v = u16(base, o) + d[r]
        assert Fr(v).denominator == 1 and 0 <= v < 0x10000, (hex(o), v)
        struct.pack_into("<H", out, o, int(v))
    return bytes(out)


def design_sensore57(og, o57):
    fb, fo, fs = finestra(RIGA, H), finestra(OG_RIGA, OG_H), finestra(ST_RIGA, ST_H)
    prove = {}
    pub = {int(s["addr"], 16): (bytes.fromhex(s["old"]), bytes.fromhex(s["new"])) for s in og["patches"] if s["kind"] == "S"}
    pub57 = {int(s["addr"], 16): (bytes.fromhex(s["old"]), bytes.fromhex(s["new"])) for s in o57["patches"] if s["kind"] == "S"}
    assert pub == pub57, "og57n e ogsq_fx30_v2 hanno gli stessi siti tabella"
    assert siti_tabelle(og, fo)[0] == pub
    tab, reg, cells = siti_tabelle(og, fb)
    prove["tabelle"] = ("i 7 siti tabella: da quelli che K5 lascia (= ogsq_fx30_v2, finestra 3968 dalla riga 94) a quelli della finestra %d dalla "
                        "riga %d, con le regole R1-R8 che con la finestra dell'open gate ridanno og57n" % (H, RIGA))
    FH = USCITA[1]                                      # il front end: 5760 x l'altezza del file (il secondo stadio va 1:1)
    LRC = lrc57(H, FH)
    assert lrc57(OG_H, FRONT57[1]) == (4233, 7090), "il Lrc verso 3844 righe non ridà og57n"
    assert LRC[0] >= 4096, ("il Lrc verticale ingrandirebbe", LRC)
    rec_og = {p["addr"]: p for p in og["patches"] if p["kind"] == "R"}
    pair = {}
    for p in o57["patches"]:
        if p["kind"] != "R":
            continue
        q = rec_og[p["addr"]]
        assert q["old"] == p["old"]
        st, ogn, n57 = bytes.fromhex(q["old"]), bytes.fromhex(q["new"]), bytes.fromhex(p["new"])
        regole = regole_record(st, ogn, fs, fo)
        assert costruisci_record57(n57, regole, fo, fo, FRONT57[1]) == n57, "con la finestra e il front end dell'open gate il record 5.7K non torna"
        assert u16(n57, LRC_PASSO) == 4233 and u16(n57, LRC_FASE) == 7090 and u16(n57, 0x95E) == OG_RIGA
        # i campi del front end: ogni campo che cambia fra open gate 3.8K (4336 x 2438) e og57n (5760 x 3840) è nelle liste dell'altezza, con
        # la differenza della sua regola, oppure non segue né la finestra né il passo (uguale fra stock e open gate 3.8K, stesso front end)
        dh, dq = FRONT57[1] - FRONT[1], FRONT57[1] // 4 - FRONT[1] // 4
        for o in range(0, len(st), 2):
            if u16(ogn, o) == u16(n57, o) or o in (LRC_PASSO, LRC_FASE):
                continue
            if o in FRONTE57_H:
                assert u16(n57, o) - u16(ogn, o) == dh, hex(o)
            elif o in FRONTE57_Q:
                assert u16(n57, o) - u16(ogn, o) == dq, hex(o)
            elif o in FRONTE57_IPOTESI:
                assert u16(n57, o) - u16(ogn, o) == dh + 1, hex(o)
            else:
                assert o not in regole and u16(st, o) == u16(ogn, o), ("campo del front end senza regola", hex(o))
        lato = "L" if p["addr"] == "0xc79440" else "R"
        assert all(u16(n57, o) != u16(ogn, o) for o in FRONTE57_LARGHEZZA[lato])
        nuovo = costruisci_record57(n57, regole, fo, fb, FH)
        assert u16(nuovo, 0x95E) == RIGA and (u16(nuovo, LRC_PASSO), u16(nuovo, LRC_FASE)) == LRC
        assert u16(nuovo, 0x18A) == FH and u16(nuovo, 0x780) == FH + 4 and u16(nuovo, 0x786) == 4233
        diff57 = [o for o in range(0, len(st), 2) if u16(ogn, o) != u16(n57, o) and o in regole and regole[o] != "lrc"]
        assert not diff57, ("un campo della finestra cambia anche col front end 5.7K", [hex(o) for o in diff57])
        pair[int(p["addr"], 16)] = (n57, nuovo)
    assert len(pair) == 2
    prove["record_immagine"] = ("i due record d'immagine di og57n con i campi che seguono la finestra (le regole fra stock e open gate 4K, nessuno "
                                "dei quali cambia fra open gate 4K e og57n) spostati da 3968 a %d righe; i 43 campi per lato dell'altezza del front "
                                "end (30 front_h + c, 13 front_h/4 + c, verificati su 2438, 3840 e la 2160 del modo 1:1 Sony letto con E39) e i 2 "
                                "dell'ipotesi portati da 3840 a %d; il Lrc verticale %d -> %d righe: passo ceil(%d x 4096 / %d) = %d (>= 4096: "
                                "riduce), fase %d; con 3968 righe e front end 3840 la stessa costruzione ridà og57n byte per byte; ogni altro campo "
                                "che cambia fra open gate 3.8K e og57n segue la larghezza (uguale fra stock e open gate 3.8K) e resta quello di og57n" % (
                                    H, FH, H + 8, FH + 4, H, FH, LRC[0], LRC[1]))
    rap = rapporto_verticale(H)
    stored, offs_all = {}, set()
    for m in MODES:
        sr = og["stored_records"][hex(m)]
        assert o57["stored_records"][hex(m)][ "ntsc"]["design"] == sr["ntsc"]["design"] and o57["stored_records"][hex(m)]["pal"]["design"] == sr["pal"]["design"]
        var = {}
        for sy in ("ntsc", "pal"):
            s, prima = bytes.fromhex(sr[sy]["stock"]), bytes.fromhex(sr[sy]["design"])
            assert record_memorizzato(s, fo, (27, 32)) == prima
            var[sy] = (prima, record_memorizzato(s, fb, rap, stretto=True))
        offs_all |= {k for a, b in var.values() for k in range(REC) if a[k] != b[k]}
        stored[m] = var
    offs = sorted(offs_all)
    assert set(offs) & {6, 7} and not (set(offs) & RUNTIME), [hex(o) for o in offs]
    recs_json = {}
    for i, m in zip(IDX, MODES):
        var = stored[m]
        pick = lambda b: bytes(b[k] for k in offs)
        assert len({pick(var["ntsc"][0]), pick(var["ntsc"][1]), pick(var["pal"][0]), pick(var["pal"][1])}) == 4, hex(m)
        recs_json[hex(m)] = {"index": i, "offsets_that_differ": [hex(k) for k in offs],
                             **{sy: {"stock": var[sy][0].hex(), "design": var[sy][1].hex()} for sy in var}}
    prove["record_memorizzati"] = ("i cinque record, NTSC e PAL: da quelli che K5 lascia (27/32, finestra 3968; rifatti dalla formula) a quelli della "
                                   "finestra %d con %d/%d" % (H, rap[0], rap[1]))
    patches = []
    for a in sorted(list(tab) + list(pair)):
        if a in pair:
            old, new = pair[a]
            kind = "R"
            note = ("%s picture record of modes 0x820/0x880/0x890/0x8c0/0x8d0 as K5 (og57n_fx30_v1) leaves it -> first stage %d rows (crop 5952 x %d), "
                    "Lrc %d -> %d rows (step %d >= 4096: it reduces; start %d) into a front end 5760 x %d, the file's size (front-end "
                    "height fields 3840 -> %d)" % ("left" if a == 0xC79440 else "right", H + 8, H, H + 8, FH + 4, *LRC, FH, FH))
        else:
            old, new = pub[a][1], tab[a][1]
            kind = "S"
            base_note = next(q["note"] for q in og["patches"] if int(q["addr"], 16) == a).split(",")[0].split(" (")[0]
            note = "%s: as K5 (og57n_fx30_v1) leaves it (the open gate's window, 3968 rows from row 94) -> the band's window, %d rows from row %d" % (
                base_note, H, RIGA)
        patches.append({"kind": kind, "addr": hex(a), "old": old.hex(), "new": new.hex(), "where": "file", "note": note})
    assert [p["addr"] for p in patches] == [p["addr"] for p in og["patches"]]
    return {
        "design": NOMI["sensore"], "build": "fx30_601",
        "title": ("FX30 fascia cinema %s on the 5.7K, sensor side, ON TOP OF K5 (og57n_fx30_v1): 5952 x %d window from row %d in modes "
                  "0x820/0x880/0x890/0x8c0/0x8d0, first stage 5976 x %d reduced (step %d, as og57n's 4233 across) to a front end 5760 x %d, "
                  "the file's size (the second scaler 1:1), vertical sampling ratio %d/%d" % (ETI, H, RIGA, H + 8, LRC[0], FH, rap[0], rap[1])),
        "status": STATO_DESIGN,
        "artifact": "cpapp-b.bin", "artifact_sha256": og["artifact_sha256"], "generated_by": "windows/tools/fasce/costruisci_fasce.py",
        "on_top_of": {"design": o57["design"], "step": "K5", "what": "every 'old' byte (sites and stored records) is what K5 leaves"},
        "derived_from": {"design": o57["design"], "rules": "the 3.8K bands' (costruisci_fasce.py) for the window; the front-end height fields "
                                                           "from Sony's own record pairs"},
        "modes": [hex(m) for m in MODES], "mode_indices": list(IDX),
        "levels": {"apply": LIVELLI[PASSI[0]], "put_back": LIVELLI[PASSI[1]], "step_names": PASSI[:2]}, "levels_note": LIVELLI_NOTA,
        "summary": {"window": [5952, H], "window_row": RIGA, "window_centre": RIGA + H // 2, "front_end": [FRONT57[0], FH], "first_stage": [5976, H + 8],
                    "pdaf": {"p": fb["p"], "first_block": fb["k"], "f2": fb["f2"], "readout_length": fb["ro"], "first_pdaf_row": fb["lc"]},
                    "sensor": {"registers": {str(r): [og["summary"]["sensor"]["registers"][str(r)][1], reg[r]] for r in WINDOW_REGS},
                               "cells": {str(r): hex(cells[r]) for r in WINDOW_REGS}},
                    "readout_line_periods": fb["ro"],
                    "lrc_vertical": {"input": H + 8, "output": FH + 4, "step_q12": LRC[0], "start": LRC[1], "enlarges": LRC[0] < 4096},
                    "front_end_height_fields": {"rule_h": len(FRONTE57_H), "rule_h_over_4": len(FRONTE57_Q), "hypothesis": len(FRONTE57_IPOTESI),
                                                "per_side": True, "from": FRONT57[1], "to": FH},
                    "vertical_sampling_ratio": list(rap), "sites": len(patches), "bytes": sum(len(p["old"]) // 2 for p in patches),
                    "expected_working_state": {"crop": [5952, H], "front_end": [FRONT57[0], FH], "second_scaler_takes": "the whole front end, 1:1",
                                               "file": list(USCITA)}},
        "patches": patches, "record_size": REC, "stored_records": recs_json,
        "stored_record_note": "as og57n_fx30_v1 / ogsq_fx30_v2: RAM, records base = drive-parameter object +0x10 + index x 0x160; 'stock' = what K5 leaves",
        "generated": {"rule": FASCE_DEF[FASCIA].get("regola", "costruisci_fasce.geometria"), "base": BASE,
                      "format": FASCE_DEF[FASCIA].get("formato") or FORMATO_LISTA[FASCE_DEF[FASCIA]["codice"]], "choice": FASCE_DEF[FASCIA]["numeri"]},
        "proofs": prove,
        "not_shown": rischi57(fb, rap),
    }


def rischi57(fb, rap):
    fh = USCITA[1]
    passo, fase = lrc57(H, fh)
    out = ["this band on a camera (the same construction records at heights that are multiples of 64; other heights stop the encoder)",
           "a first stage whose output is not 5760 x 3840 on the 5.7K: the front end is 5760 x %d. Front-end heights seen: 2438 (every 3.8K mode "
           "and band), 3840 (the 5.7K) and 2160 (Sony's 1:1 mode); the 43 height fields per side follow rules that hold on all three. "
           "Nothing but this record pair carries the front-end size in the kit's steps (K5 writes only the tables and this pair; K16's buffer "
           "holds 5760 x 3840, larger), but the firmware may keep it elsewhere too" % fh,
           "two fields per side by hypothesis (+0x7cc, +0x880, a row that is front_h + 8 in the 3.8K and the 1:1 and front_h + 9 in the 5.7K, "
           "where the paired column wraps): kept in og57n's form, front_h + 9 = %d" % (fh + 9),
           "fields seen only with the 5.7K, which is at once wider and taller (10 -> 11 at +0x79e, +0x7a6, +0x7b6, +0x852, +0x85a, +0x86a; bit 13 "
           "of R +0x934 cleared): kept as og57n, i.e. taken to follow the width (5760, unchanged); if they follow the height, the band needs "
           "the 3.8K values",
           "the vertical Lrc: step %d (>= 4096, it reduces, as every Lrc seen), start phase %d in Q12 (about %.1f rows; the 3.8K 2.40 that "
           "works on a camera has 7552)" % (passo, fase, fase / 4096),
           "that the second scaler takes the 5760 x %d front end 1:1 into the 5760 x %d file (as the 5.7K open gate does at 5760 x 3840)" % (fh, fh),
           "the two encoder cores split %d rows as %d + %d (K19's 'rows for the first core', +0x56 of its 29 profiles, "
           "1920 -> half the band's height rounded up to 16, Sony's own rule: 3240 -> 1632, 4320 -> 2160)" % (USCITA[1], righe_primo_core(USCITA[1]), USCITA[1] - righe_primo_core(USCITA[1])),
           "K16's four scaler units with a %d-row picture (%s rows each if they split by rows; 5760 / 4 = 1440 columns if by columns)" % (
               USCITA[1], ("%d" % (USCITA[1] // 4)) + ("" if USCITA[1] % 32 == 0 else ", not a multiple of 8" if (USCITA[1] // 4) % 8 else ""))]
    out += [x for x in rischi_generata(fb, rap)[1:] if not x.startswith("the vertical Lrc")]     # il Lrc del 5.7K è detto sopra
    out.append("the order with the 5.7K kit: K5, K16, K19, S16 (and R19/Q19/T19) first; the band's putback before theirs (they check every K19 "
               "site, the band's heights among them)")
    return out


def design_uscita57(cp):
    ws = {s["ram_address"]: s for s in cp["sites"]}
    s = ws["0x155d444"]
    assert s["old"] == "000f7008" and s["new"] == ALTEZZA16.hex()
    sito = {"ram_address": s["ram_address"], "old": s["new"], "new": struct.pack("<HH", *USCITA).hex(),
            "note": "size class 3, second entry: output width and height as K16 leaves them, 5760 x 3840 -> 5760 x %d" % USCITA[1]}
    guardie, visti = [], set()
    for x in cp["sites"]:
        if x["ram_address"] != "0x155d444":
            guardie.append({"ram_address": x["ram_address"], "bytes": x["new"], "note": "as K16 leaves it: " + x["note"]})
            visti.add(x["ram_address"])
    for g in cp["guards"]:
        if g["ram_address"] not in visti:
            guardie.append(dict(g))
    return {"build": cp["build"], "camera": cp["camera"], "kind": cp["kind"], "artifact": cp["artifact"], "design": NOMI["uscita"],
            "title": "On top of K16 (og57cp_fx30_v1): the output size 5760x3840 -> 5760x%d (%s:1) (FX30 6.01)" % (USCITA[1], ETI),
            "generated_by": "windows/tools/fasce/costruisci_fasce.py", "on_top_of": {"design": cp["design"], "step": "K16"},
            "status": STATO_DESIGN,
            "levels": {"apply": LIVELLI[PASSI[2]], "put_back": LIVELLI[PASSI[3]], "step_names": PASSI[2:4]},
            "summary": {"sites": 1, "bytes": 4, "guards": len(guardie), "output_size": list(USCITA),
                        "goes_with": ["%s (sensor)" % NOMI["sensore"], "K16's buffer (0x43f units of 30.8 MB) holds 5760 x 3840: the band's picture is smaller"]},
            "sites": [sito], "guards": guardie,
            "proofs": ["la parola (u16 larghezza, u16 altezza) di K16 riscritta con 5760 x 3840 ridà la parola di og57cp_fx30_v1; le altre quattro parole "
                       "di K16 sono guardie nello stato che K16 lascia"]}


def altezze_k19(k19):
    """I siti di K19 dove 3840 è l'altezza del 5.7K: (binario, offset del file, lunghezza, kind, offset del sito di K19, byte che K19 lascia)."""
    out = []
    for p in k19["patches"]:
        n, off = bytes.fromhex(p["new"]), int(p["file_off"], 16)
        for pat, dh, ln in ((ALTEZZA16, 2, 2), (ALTEZZA32, 4, 4)):
            i = n.find(pat)
            while i >= 0:
                out.append((p["binary"], off + i + dh, ln, p["kind"], off, n[i + dh:i + dh + ln]))
                i = n.find(pat, i + 1)
        if p["kind"] == "L4-mp4size" and off in MOVZ_ALTEZZA57:
            assert n == movz(6, 3840) and "height" in p["note"], p
            out.append((p["binary"], off, 4, p["kind"], off, n))
    return out


def righe_primo_core(h):
    """Le righe del primo core dell'encoder (+0x56 dei profili a due core): la metà dell'altezza arrotondata in su a 16, la regola dei profili
    Sony a due core (3240 -> 1632, 4320 -> 2160) che K19 segue per il 3840 (1920): con la fascia la metà di h."""
    return -(-h // 32) * 16


CORE_NOTA = "rows for the first core +0x56"
CORE_OFF = 10                                                    # +0x56 nel sito A2-profile di K19, che parte da +0x4c (12 byte)


def design_encoder57(k19, rqt):
    alt = altezze_k19(k19)
    sony = [(x["reference"], x["rows_for_first_core"]) for v in k19["rule_checked_against_sonys_own_two_core_profiles"].values()
            if isinstance(v, list) for x in v if x.get("reference")]
    for ref, r in sony:
        h = int(re.search(r"\d+x(\d+)", ref).group(1))
        assert righe_primo_core(h) == r, (ref, r)
    assert righe_primo_core(3840) == 1920 and len(sony) >= 4
    core = righe_primo_core(USCITA[1])
    assert sorted({k for _b, _o, _l, k, _s, _n in alt}) == ["A1-desc", "A2-profile", "A3-clip", "L1-comb", "L4-mp4size"], alt
    occupati = {}                                                                   # i siti di R19, Q19, T19
    for d in rqt:
        for p in d["patches"]:
            occupati.setdefault(p.get("binary", "av-cam.bin"), []).append((int(p["file_off"], 16), len(p["old"]) // 2, d["design"]))
    sovra = lambda b, o, ln: [x for x in occupati.get(b, []) if o < x[0] + x[1] and x[0] < o + ln]
    assert not any(sovra(b, o, ln) for b, o, ln, _k, _s, _n in alt), "un'altezza di K19 è anche un sito di R19/Q19/T19"
    siti = []
    for b, o, ln, k, so, n in alt:
        new = movz(6, USCITA[1]) if k == "L4-mp4size" else (struct.pack("<H", USCITA[1]) if ln == 2 else struct.pack("<I", USCITA[1]))
        siti.append({"binary": b, "kind": k, "file_off": hex(o), "old": n.hex(), "new": new.hex(),
                     "note": "height 3840 -> %d in K19's %s site at %#x" % (USCITA[1], k, so)})
    con_altezza = {so for _b, _o, _l, _k, so, _n in alt}
    guardie, n_core = [], 0
    for p in k19["patches"]:
        o = int(p["file_off"], 16)
        if CORE_NOTA in p["note"]:                                  # i 29 profili a due core: il primo core a metà di h
            assert o not in con_altezza and not sovra(p["binary"], o, len(p["old"]) // 2), p["file_off"]
            k = bytes.fromhex(p["new"])
            assert len(k) == 12 and struct.unpack_from("<H", k, CORE_OFF)[0] == 1920, p
            nuovo = k[:CORE_OFF] + struct.pack("<H", core)
            siti.append({"binary": p["binary"], "kind": "A2-core", "file_off": p["file_off"], "old": k.hex(), "new": nuovo.hex(),
                         "note": "rows for the first core +0x56 in K19's A2-profile site at %s: 1920 -> %d (half of %d rounded up to 16, Sony's "
                                 "two-core rule; the second core codes %d); the other ten bytes as K19 leaves them" % (
                                     p["file_off"], core, USCITA[1], USCITA[1] - core)})
            n_core += 1
            continue
        if o in con_altezza or sovra(p["binary"], o, len(p["old"]) // 2):
            continue
        guardie.append({"binary": p["binary"], "file_off": p["file_off"], "bytes": p["new"], "note": "as K19 leaves it: " + p["kind"]})
    assert n_core == 29, n_core
    return {"design": NOMI["encoder"], "family": k19["family"], "build": k19["build"], "format": k19["format"],
            "title": ("On top of K19 (ogfile57r300m1_fx30_v4): every 5.7K height 3840 -> %d (descriptors, profiles, the encoder request, the clip "
                      "row, the MP4 track height) and the first core's rows 1920 -> %d in the 29 two-core profiles: a 5760 by %d file (%s:1) on XAVC HS "
                      "4K and XAVC S 4K at 23.98p" % (USCITA[1], core, USCITA[1], ETI)),
            "generated_by": "windows/tools/fasce/costruisci_fasce.py", "on_top_of": {"design": k19["design"], "step": "K19"},
            "status": STATO_DESIGN, "raster": list(USCITA), "rates": k19["rates"],
            "levels": {"apply": LIVELLI[PASSI[4]], "put_back": LIVELLI[PASSI[5]], "step_names": PASSI[4:6]},
            "summary": {"sites": len(siti), "guards_from_k19_sites": len(guardie), "cores": [core, USCITA[1] - core],
                        "by_kind": {k: sum(1 for s in siti if s["kind"] == k) for k in sorted({s["kind"] for s in siti})}},
            "with_r19_q19_t19": ("no height is a site of R19, Q19 or T19 (%s); those steps check every K19 site as K19 leaves it (kind 2), the "
                                 "heights among them: run them BEFORE the band, and put the band back before them. K19 sites they write are not "
                                 "guards of the band" % ", ".join(d["design"] for d in rqt)),
            "patches": siti, "guards": guardie,
            "proofs": ["%d altezze 3840 nei siti di K19 (u16 dopo 5760 in %s, u32 dopo 5760, le due mov w6 dell'altezza MP4), nessuna sovrapposta "
                       "ai siti di R19/Q19/T19" % (len(siti), "L1-comb, A1-desc, A2-profile"),
                       "il primo core dei 29 profili a due core: ceil(h/2) a 16 = %d, la regola che ridà i profili Sony (%s) e il 1920 di K19" % (
                           core, ", ".join("%s -> %d" % (re.search(r"\d+x\d+", a).group(0), r) for a, r in sony)),
                       "le guardie: i siti di K19 senza altezza e senza core e non toccati da R19/Q19/T19, nello stato che K19 lascia, più le guardie di K19"]}


def intestazione_encoder57(d, h_k19_text):
    ent = re.compile(r"    \{ (0x[0-9a-f]+), (\d+), ([012]), \{ ([^}]*) \}, \{ ([^}]*) \} \},")
    by = lambda s, n: bytes(int(x, 16) for x in s.split(","))[:n]
    tabs, tab = {"mp_av": [], "mp_lm": []}, None
    pre = []
    for line in h_k19_text.splitlines():
        m_tab = re.match(r"static const struct mp_site (mp_av|mp_lm)\[\]", line)
        if m_tab:
            tab = m_tab.group(1)
            continue
        m = ent.match(line)
        if m:
            off, n, kind = int(m.group(1), 16), int(m.group(2)), int(m.group(3))
            if kind == 0:
                tabs[tab].append((off, by(m.group(4), n), None, "k19 guard"))
            continue
        if tab is None and line.startswith("#define") and "MP_MAX" not in line and "MP_DESIGN" not in line:
            pre.append(line)
    for s in d["patches"]:
        tabs["mp_av" if s["binary"] == "av-cam.bin" else "mp_lm"].append((int(s["file_off"], 16), bytes.fromhex(s["old"]), bytes.fromhex(s["new"]), "site"))
    for g in d["guards"]:
        tabs["mp_av" if g["binary"] == "av-cam.bin" else "mp_lm"].append((int(g["file_off"], 16), bytes.fromhex(g["bytes"]), None, "k19 site"))
    av_first = int(re.search(r"#define MP_AV_FIRST (0x[0-9a-f]+)UL", h_k19_text).group(1), 16)
    av_bytes = int(re.search(r"#define MP_AV_BYTES (0x[0-9a-f]+)UL", h_k19_text).group(1), 16)
    for t in tabs.values():
        t.sort(key=lambda e: e[0])
        for (a, b, *_), (c, *_r) in zip(t, t[1:]):
            assert a + len(b) <= c, ("due voci sovrapposte", hex(a), hex(c))
    assert all(av_first <= o and o + len(b) <= av_first + av_bytes for o, b, _c, _w in tabs["mp_av"])
    assert all(0 < len(b) <= 16 for t in tabs.values() for _o, b, _c, _w in t)
    out = [head(d["design"]),
           "/* On top of K19 (ogfile57r300m1_fx30_v4): kind 1 = a height of the band or the first core's rows, stock = the bytes K19 leaves; kind 0 = a guard: K19's own guards "
           "and K19's sites without a height that R19/Q19/T19 do not write, as K19 leaves them. */",
           '#define MP_DESIGN "%s"' % d["design"], '#define FASCIA_DESIGN "%s"' % d["design"]] + dci_lines() + pre + [
           "#define MP_MAX %d                          /* room for the entries of the longer table (levels 19 and 20) */" % max(len(t) for t in tabs.values()),
           "struct mp_site { u32 off; u8 len; u8 kind; u8 stock[16]; u8 changed[16]; };"]
    for name, what in (("mp_av", "av-cam.bin"), ("mp_lm", "libmpr.so")):
        out.append("static const struct mp_site %s[] = {      /* %s: file offsets */" % (name, what))
        for o, b, c, _w in tabs[name]:
            out.append("    { 0x%x, %d, %d, { %s }, { %s } }," % (o, len(b), 1 if c is not None else 0, hx(b.ljust(16, b"\0")), hx((c or bytes(16)).ljust(16, b"\0"))))
        out.append("};")
    return "\n".join(out) + "\n"


def design_schermo57(lcd):
    rat = rapporto_schermo(USCITA)
    ws = {s["ram_address"]: s for s in lcd["sites"]}
    a1, a2 = ws["0x1e3048"], ws["0x1e304c"]
    assert bytes.fromhex(a1["new"]) == thumb_mov_w(0x0E, 2) and a2["new"] == "032007e0"
    siti = [{"ram_address": "0x1e3048", "old": a1["new"], "new": thumb_mov_w(0x0E, rat.numerator).hex(),
             "note": "picture-ratio function as S16 leaves it (2/3): numerator 2 -> %d (mov.w lr, #%d)" % (rat.numerator, rat.numerator)},
            {"ram_address": "0x1e304c", "old": a2["new"], "new": bytes((rat.denominator, 0x20, 0x07, 0xE0)).hex(),
             "note": "picture-ratio function as S16 leaves it: denominator 3 -> %d (movs r0, #%d)" % (rat.denominator, rat.denominator)}]
    stock_rect = {0: (0, 60, 640, 360), 1: (0, 38, 640, 404), 2: (0, 60, 640, 360)}
    og_rect = {0: (0, 26, 640, 428), 1: (0, 0, 640, 480), 2: (0, 26, 640, 428)}

    def rect(r, ratio):
        hq = 4 * rnd(Fr(stock_rect[r][3]) * ratio / Fr(9, 16) / 4)
        if hq > 480:
            hq = 480
        return (0, (480 - hq) // 2, 640, hq)
    assert all(rect(r, Fr(2, 3)) == og_rect[r] for r in og_rect)
    band_rect = {r: rect(r, rat) for r in (0, 1, 2)}
    n = 0
    for s in lcd["sites"]:
        a = int(s["ram_address"], 16)
        if not 0xDE78DC <= a < 0xDE7A44:
            continue
        r = ((a - 0xDE78DC) % 0x78) // 40
        half = ((a - 0xDE78DC) % 0x78 - 40 * r - 24) // 4
        x, y, w, hh = band_rect[r]
        ox, oy, ow, oh = og_rect[r]
        assert s["new"] == (struct.pack("<HH", ox, oy) if half == 0 else struct.pack("<HH", ow, oh)).hex(), s
        siti.append({"ram_address": s["ram_address"], "old": s["new"], "new": (struct.pack("<HH", x, y) if half == 0 else struct.pack("<HH", w, hh)).hex(),
                     "note": s["note"].split(": (")[0] + ": as S16 leaves it %s to %s" % (og_rect[r], band_rect[r])})
        n += 1
    assert n == 18
    # un sito che la fascia lascia com'è (la 2.50: rapporto 2/5, il numeratore resta il 2 di S16) diventa una guardia, con il suo valore
    uguali = [x for x in siti if x["old"] == x["new"]]
    siti = [x for x in siti if x["old"] != x["new"]]
    guardie = [dict(g) for g in lcd["guards"]]
    for s in lcd["sites"]:
        if s["ram_address"] not in {x["ram_address"] for x in siti} | {x["ram_address"] for x in uguali}:
            guardie.append({"ram_address": s["ram_address"], "bytes": s["new"], "note": "as S16 leaves it (stays with the band): " + s["note"]})
    guardie += [{"ram_address": x["ram_address"], "bytes": x["old"], "note": "as S16 leaves it, the same for this band: " + x["note"]} for x in uguali]
    assert len(guardie) + len(siti) == 62 and len(siti) >= 19 and (len(uguali) == 0) == (len(siti) == 20)
    return {"build": lcd["build"], "camera": lcd["camera"], "kind": lcd["kind"], "artifact": lcd["artifact"], "artifact_sha256": lcd["artifact_sha256"],
            "design": NOMI["schermo"],
            "title": ("FX30 6.01, on top of S16 (lcd32dsq_fx30_v1): the rear screen shows the 5.7K band's live view at %s:1 (ratio 2/3 -> %d/%d) and "
                      "the focus and tracking frames in it; S16's De-Squeeze words stay as S16 leaves them" % (ETI, rat.numerator, rat.denominator)),
            "generated_by": "windows/tools/fasce/costruisci_fasce.py", "on_top_of": {"design": lcd["design"], "step": "S16"},
            "status": STATO_DESIGN,
            "levels": {"apply": LIVELLI[PASSI[6]], "put_back": LIVELLI[PASSI[7]], "step_names": PASSI[6:8]},
            "summary": {"sites": len(siti), "bytes": 4 * len(siti), "guards": len(guardie), "ratio_stock": "2/3 (S16)",
                        "ratio_new": "%d/%d" % (rat.numerator, rat.denominator),
                        "frame_rectangles_new": {"rear output, 4:3 panel": list(band_rect[0]), "rear output, 3:2 panel": list(band_rect[1]),
                                                 "second output": list(band_rect[2])}},
            "sites": siti, "guards": guardie,
            "proofs": ["le parole del rapporto e le 18 cornici con la regola delle fasce 3.8K, a partire dai byte che S16 lascia (2/3 e le cornici "
                       "dell'open gate, che la stessa regola ridà con 2/3)"],
            "not_shown": ["anything on a camera", "whether the focus frames show with S16 under the band"]}


def una_fascia57(a):
    og, o57 = carica("ogsq_fx30_v2"), carica("og57n_fx30_v1")
    sen = design_sensore57(og, o57)
    usc = design_uscita57(carica("og57cp_fx30_v1"))
    enc = design_encoder57(carica("ogfile57r300m1_fx30_v4"), [carica(n) for n in RQT57])
    scr = design_schermo57(carica("lcd32dsq_fx30_v1"))
    rd = lambda n: (HELPER57 / n).read_text(encoding="utf8")
    files = {
        DES / f"{sen['design']}.json": json.dumps(sen, indent=1) + "\n",
        DES / f"{usc['design']}.json": json.dumps(usc, indent=1) + "\n",
        DES / f"{enc['design']}.json": json.dumps(enc, indent=1) + "\n",
        DES / f"{scr['design']}.json": json.dumps(scr, indent=1) + "\n",
        HELPER57 / f"expected_sites_{sen['design']}.h": intestazione_sensore(sen, rd("expected_sites_og57n_fx30_v1.h"), campo="new"),
        HELPER57 / f"expected_words_{usc['design']}.h": intestazione_parole(usc, rd("expected_words_og57cp_fx30_v1.h"), anche_nuovi=True),
        HELPER57 / f"expected_mp_{enc['design']}.h": intestazione_encoder57(enc, rd("expected_mp_ogfile57r300m1_fx30_v4.h")),
        HELPER57 / f"expected_words_{scr['design']}.h": intestazione_parole(scr, rd("expected_words_lcd32dsq_fx30_v1.h"), anche_nuovi=True),
    }
    if a.controlla:
        bad = [str(p) for p, t in files.items() if not p.is_file() or p.read_text(encoding="utf8") != t]
        for b in bad:
            print("DIVERSO:", b)
        return 1 if bad else 0
    for p, t in files.items():
        scrivi(p, t)
        print("scritto", p.relative_to(REPO))
    return 0


def _esito(codice, larghezza, pixel):
    """geometria() con un limite dei pixel dato, o None se la fascia non c'è."""
    try:
        return geometria(codice, larghezza, pixel=pixel)
    except AssertionError:
        return None


def genera_tabella():
    """Le fasce generate della base di questo ramo, in FASCE_DEF. Prova della regola: per 2.40 sulla 3.8K ridà la 2.40 fatta a mano e provata in
    camera (5952 x 2480 dalla riga 838, file 3840 x 1600)."""
    assert geometria("240", 3840)[:3] == (FASCE_DEF["240"]["riga"], FASCE_DEF["240"]["h"], FASCE_DEF["240"]["uscita"])
    try:                                          # la 2.39 sulla 3.8K: nessuna altezza multipla di 16 entro lo 0,3% (usa la 2.40)
        geometria("239", 3840)
        raise RuntimeError("la regola ha una 2.39 sulla 3.8K: GIA_FATTE_38 va rivisto")
    except AssertionError:
        pass
    for base, b in BASI.items():                  # RIFATTE_16: le fasce la cui altezza multipla di 8 più vicina è 8 mod 16
        vecchie = {c for c in RAPPORTI if not (base == "3.8K" and c in GIA_FATTE_38)
                   and min(range(8, 8000, 8), key=lambda h: (abs(Fr(b["larghezza"], h) - Fr(int(c), 100)), h)) % 16}
        assert vecchie == set(RIFATTE_16[base]), (base, sorted(vecchie))
    for (c, w), lim in ECCEZIONE_PIXEL.items():   # l'eccezione: senza, la fascia non c'è; data a ogni altra fascia, non cambia nulla
        try:
            geometria(c, w, pixel=TOLLERANZE["pixel"])
            raise RuntimeError("la fascia %s su %d esiste anche senza l'eccezione: ECCEZIONE_PIXEL va tolta" % (c, w))
        except AssertionError:
            pass
        for base, b in BASI.items():
            for c2 in RAPPORTI:                   # tutte, anche quelle fatte a mano (per la 2.39 sulla 3.8K: nessuna fascia in tutti e due i casi)
                if (c2, b["larghezza"]) not in ECCEZIONE_PIXEL:
                    assert _esito(c2, b["larghezza"], lim) == _esito(c2, b["larghezza"], TOLLERANZE["pixel"]), \
                        "l'eccezione dei pixel di %s su %d cambierebbe la %s su %s" % (c, w, c2, base)
    for c in RAPPORTI:
        if c not in GIA_FATTE_38:
            FASCE_DEF[c] = fascia_generata(c, "3.8K")
    if base57_presente():                         # le fasce sopra il 5.7K
        for c in RAPPORTI57:                      # altezza multipla di 64 per eccesso (geometria57)
            FASCE_DEF["57_" + c] = fascia57(c)
    livelli = [n for d in FASCE_DEF.values() for n in d["livelli"].values()]
    passi = [p for d in FASCE_DEF.values() for p in d["livelli"]]
    nomi = [n for d in FASCE_DEF.values() for n in d["nomi"].values()]
    assert len(set(livelli)) == len(livelli) and len(set(passi)) == len(passi) and len(set(nomi)) == len(nomi)
    altezze = [d["uscita"] for d in FASCE_DEF.values()]
    assert len(set(altezze)) == len(altezze), "due fasce con lo stesso file"


genera_tabella()
imposta("240")

if __name__ == "__main__":
    sys.exit(main())
