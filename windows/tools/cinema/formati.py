"""Formati cinema sul fotogramma open gate della Sony FX30: calcolo dei ritagli. Modulo puro, nessuna dipendenza.

CONVENZIONI (valgono per tutto il kit cinema: tabelle, guide PNG, ritaglio dei clip, script di Resolve)
- Il fotogramma sorgente e' W x H pixel come registrato (SQUEEZATO se l'obiettivo e' anamorfico). Lo squeeze s allarga
  solo in orizzontale: il fotogramma desqueezato ha rapporto W*s/H.
- Il ritaglio e' espresso in PIXEL DEL SORGENTE (x, y, w, h): e' lo stesso rettangolo che si vede sul monitor senza
  desqueeze. Dopo il desqueeze la larghezza diventa w*s, l'altezza resta h.
- Il ritaglio e' il piu' grande possibile con il rapporto richiesto r: se r e' piu' largo del desqueezato si tiene tutta
  la larghezza e si taglia l'altezza (h = W*s/r), altrimenti si tiene tutta l'altezza e si taglia la larghezza
  (w = H*r/s).
- w e h sono arrotondati VERSO IL BASSO a un multiplo (predefinito 2): cosi' il ritaglio non esce mai dal fotogramma. Il
  rapporto ottenuto differisce un poco da quello richiesto: l'errore e' riportato (con segno, in %).
- Il ritaglio e' CENTRATO: x = (W-w)/2 e y = (H-h)/2 arrotondati verso il basso a un numero PARI (il 4:2:0 vuole
  offset pari). Il centro puo' quindi spostarsi di 1 pixel. Le guide PNG usano esattamente gli stessi x, y, w, h.
- Il formato si scrive col solo rapporto (2.39, 2, 1.78): la forma corta e' quella mostrata ovunque; in ingresso si accettano anche 2.39:1 e 16:9.
- I calcoli sono in aritmetica esatta (Fraction): niente errori di virgola mobile ai bordi dell'arrotondamento.
"""
from fractions import Fraction

# 3840x2560: open gate del kit; 5760x3840: modalita' 5.7K sperimentale; 5952x3968: finestra del sensore, SOLO riferimento
# (non e' un file registrabile).
SORGENTI = {"3840x2560": (3840, 2560), "5760x3840": (5760, 3840), "5952x3968": (5952, 3968)}
SORGENTE_PREDEFINITA = "3840x2560"
SORGENTE_RIFERIMENTO = "5952x3968"
SQUEEZE = (1.0, 1.3, 1.33, 1.5, 1.6, 1.8, 2.0)
# I 15 formati di serie, nell'ordine dei codici (0, 1, ..., 9, a, b, ...). Esatti (Fraction): 1.78 e' 16/9, 1.33 e' 4/3,
# 1.9 e' il DCI 256/135 (1.896, mostrato 1.9); gli altri sono i decimali con cui si chiamano (1.43 = 143/100).
FORMATI = (Fraction(1), Fraction(4, 3), Fraction(143, 100), Fraction(3, 2), Fraction(166, 100), Fraction(16, 9),
           Fraction(185, 100), Fraction(256, 135), Fraction(2), Fraction(21, 10), Fraction(22, 10), Fraction(235, 100),
           Fraction(239, 100), Fraction(24, 10), Fraction(266, 100))
CODICI = "0123456789abcdefghijklmnopqrstuvwxyz"
LARGHEZZE_CONSEGNA = (3840, 4096, 1920)
MULTIPLI = (2, 8, 16)


def frazione(x):
    """Numero esatto da float/str/int ('2.39' -> 239/100). Accetta '2.39', '2.39:1', '16:9', '4:3', '3:2', '256:135', '1:1'."""
    if isinstance(x, Fraction):
        return x
    s = str(x).strip().lower().replace(",", ".")
    if ":" in s:
        a, b = s.split(":", 1)
        return frazione(a) / frazione(b)
    return Fraction(s)


def etichetta(r):
    """Forma corta del rapporto, senza ':1', al massimo 2 decimali, senza zeri inutili:
    2.39 -> '2.39' ; 2.0 -> '2' ; 16/9 -> '1.78' ; 4/3 -> '1.33' ; 256/135 -> '1.9' ; 3/2 -> '1.5'."""
    t = "%.2f" % float(frazione(r))
    return t.rstrip("0").rstrip(".") if "." in t else t


def codice(i):
    """Codice di un solo carattere del formato i-esimo dell'elenco: 0-9 poi a-z (0 = primo, e = quindicesimo)."""
    if not 0 <= i < len(CODICI):
        raise ValueError("al massimo %d formati con codice" % len(CODICI))
    return CODICI[i]


def parse_sorgente(s):
    """'3840x2560' -> (3840, 2560); accetta anche una tupla."""
    if isinstance(s, (tuple, list)):
        return int(s[0]), int(s[1])
    a, b = str(s).lower().split("x")
    return int(a), int(b)


def _giu(v, m):
    """Floor di v (Fraction) al multiplo m."""
    return int(v // m) * m


def _pari_giu(n):
    return n - (n % 2)


def _pari_vicino(v):
    return 2 * int(round(float(v) / 2))


def consegna(w, h, squeeze, larghezza):
    """Dimensioni (L, A) pari di un ritaglio w x h (pixel sorgente) desqueezato e scalato alla larghezza data.
    larghezza=None: solo desqueezato (nessuna scala)."""
    s = frazione(squeeze)
    dw = w * s
    if larghezza is None:
        return _pari_vicino(dw), _pari_vicino(h)
    return int(larghezza), _pari_vicino(Fraction(larghezza) * h / dw)


def calcola(sorgente=SORGENTE_PREDEFINITA, squeeze=1.0, formato=2.39, multiplo=2):
    """Ritaglio centrato massimo per `formato` (rapporto L/A) su `sorgente` con `squeeze`. Restituisce un dict."""
    W, H = parse_sorgente(sorgente)
    s = frazione(squeeze)
    r = frazione(formato)
    if s <= 0 or r <= 0 or multiplo < 1:
        raise ValueError("squeeze, formato e multiplo devono essere positivi")
    rd = Fraction(W) * s / H
    if r > rd:
        taglio = "altezza"
        w, h = W, _giu(Fraction(W) * s / r, multiplo)
    elif r < rd:
        taglio = "larghezza"
        w, h = _giu(Fraction(H) * r / s, multiplo), H
    else:
        taglio = "nessuno"
        w, h = W, H
    # con multiplo grande e dimensioni minuscole potrebbe uscire 0: non e' un ritaglio valido
    if w < 1 or h < 1:
        raise ValueError("ritaglio vuoto: multiplo troppo grande per questo fotogramma")
    x = _pari_giu((W - w) // 2)
    y = _pari_giu((H - h) // 2)
    rr = Fraction(w) * s / h
    return {
        "sorgente": [W, H],
        "squeeze": float(s),
        "formato": etichetta(r),
        "rapporto": float(r),
        "multiplo": multiplo,
        "rapporto_desqueezato": float(rd),
        "taglio": taglio,
        "x": x, "y": y, "w": w, "h": h,
        "rapporto_ritaglio": float(rr),
        "errore_rapporto_pct": float((rr / r - 1) * 100),
        "area_pct": float(Fraction(w * h, W * H) * 100),
        "desqueezato": list(consegna(w, h, s, None)),
        "consegna": {str(L): list(consegna(w, h, s, L)) for L in LARGHEZZE_CONSEGNA},
    }


def tutti(sorgente=SORGENTE_PREDEFINITA, squeeze=1.0, multiplo=2, formati=FORMATI):
    return [calcola(sorgente, squeeze, f, multiplo) for f in formati]
