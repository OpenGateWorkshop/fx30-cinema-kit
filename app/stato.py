"""Gli esiti letti dai report del kit: READY / NOT READY, DONE / NOTHING TO DO, AGREE / DO NOT AGREE, la fascia, l'espulsione. Funzioni
PURE (nessun file, nessuna USB): ricevono il manifest di una cartella CT6_ e restituiscono cosa dice, in breve, per lo schermo.

Dove sta ogni informazione (fx30_run.check_result / decode_pages, one_session.py, fx30_espelli.py):
- verdetto di una lettura: s3 "verdict", "ready", "identity_differs"; la fascia: s3 "band" (fx30_fascia.py);
- finestra del SENSORE e AGREE: solo nel dump, s3 decoded.sensor_window e decoded.sensor_vs_record (agree None se non in MOVIE);
- esito di un passo: s3 "outcome" e "ok"; nella connessione unica ogni passo sta in results.one_session.steps;
- l'espulsione: results.espelli (eject_ok True, False o None).
"""
VERDE, ROSSO, ARANCIO, NEUTRO = "verde", "rosso", "arancio", "neutro"

LETTURE = ("check", "dump", "check57", "dump57")
NOMI_LETTURA = {"check": "Lettura di controllo", "dump": "Lettura in MOVIE", "check57": "Lettura di controllo 5.7K",
                "dump57": "Lettura 5.7K in MOVIE"}
NOMI_NELLA_CONNESSIONE = {"check": "Controllo nella connessione", "check57": "Controllo 5.7K nella connessione"}
ESPULSIONE = {True: ("accettata", VERDE), False: ("rifiutata", ROSSO), None: ("senza risposta", ARANCIO)}


def esito_report(which, f, stato=None):
    """(voce, esito, colore) di UNA lettura o UN passo, dai fatti s3 del suo risultato: READY / NOT READY per un check, AGREE / DO NOT
    AGREE / NON CONFRONTATI per un dump (con la fascia, se il kit la vede), DONE / NOTHING TO DO / ... per un passo. Funzione pura."""
    voce = NOMI_LETTURA.get(which, "Passo %s" % which)
    if not f:
        return voce, ("NESSUN RISULTATO (%s)" % stato if stato else "NESSUN RISULTATO"), ARANCIO
    if "outcome" in f:
        esito = str(f.get("outcome"))
        return voce, esito, VERDE if f.get("ok") else ROSSO
    ready = bool(f.get("ready")) and not f.get("identity_differs")
    pezzi = ["READY" if ready else "NOT READY"]
    colore = VERDE if ready else ROSSO
    if which in ("check57", "dump57") or "5.7K" in (f.get("header") or ""):
        lm = f.get("libmpr_sites") or []
        if (f.get("avcam_target"), f.get("avcam_stock"), f.get("avcam_other")) == (296, 0, 0) and len(lm) == 14 and all(
                ln.rstrip().endswith("TARGET") for ln in lm):
            pezzi.append("K19 APPLICATO")
    if not ready and "K19 APPLICATO" in pezzi and _solo_schermo(f):
        # il dump57 con l'indicatore acceso: solo i siti dello schermo non sono quelli di S16 (atteso)
        pezzi, colore = ["NOT READY · solo i siti dello schermo (atteso con l'indicatore)"], NEUTRO
    sn = (f.get("decoded") or {}).get("sensor_window") or {}
    if (not ready and "K19 APPLICATO" in pezzi and sn and (sn.get("rows"), sn.get("window_row")) != (3968, 94)):
        # il dump57 con una fascia sopra il 5.7K: i byte della fascia lo fanno NOT READY, e la fascia non la riconosce
        pezzi, colore = ["NOT READY · sensore a %s righe dalla %s (atteso con una fascia 5.7K)" % (sn.get("rows"), sn.get("window_row"))], NEUTRO
    b = f.get("band") or {}
    if not ready and b.get("open_gate_present") and not b.get("band_present") and which == "check":
        # il check di questa cartella con il 5.7K in memoria: i record del 5.7K non sono né stock né quelli del 3.8K
        pezzi, colore = ["NOT READY · open gate in memoria (atteso col 5.7K)"], NEUTRO
    if b.get("band_present"):                      # una fascia: il verdetto dell'open gate (NOT READY) non dice niente
        pezzi, colore = [str(b.get("summary") or "fascia")], VERDE if b.get("band_complete") else ARANCIO
    sv = (f.get("decoded") or {}).get("sensor_vs_record")
    if sv is not None:
        if sv.get("agree") is True:
            pezzi.append("AGREE")
        elif sv.get("agree") is False:
            pezzi, colore = ["DO NOT AGREE"], ROSSO
        else:
            pezzi.append("NON CONFRONTATI")
            colore = ARANCIO if colore == VERDE else colore
    return voce, " · ".join(pezzi), colore


def _solo_schermo(f):
    siti = f.get("coprocessor_sites") or []
    altri = [s for s in siti if not str(s.get("state", "")).upper().startswith(("TARGET", "STOCK"))
             and "not counted" not in str(s.get("state", ""))]          # i record riempiti a runtime il kit non li conta
    return bool(altri) and all(str(s.get("name", "")).startswith("screen") for s in altri) and not f.get("identity_differs")


def esiti_cartella(nome, man):
    """Gli esiti di UNA cartella del kit, letti dal suo manifest (non dai messaggi del kit): una voce per ogni passo della
    connessione unica (results.one_session.steps), oppure una voce sola (una lettura, un passo, un'espulsione). Ogni voce è un dict:
    voce, esito, colore, passo, ok, cartella. Funzione pura."""
    res = (man or {}).get("results") or {}
    out = []
    one = res.get("one_session")
    if one and one.get("steps") is not None:
        for e in one.get("steps") or []:
            passo = e.get("step")
            f = (((e.get("ct6") or {}).get("result")) or {}).get("s3")
            voce, esito, colore = esito_report(passo, f, None if f else "nessun risultato")
            voce = NOMI_NELLA_CONNESSIONE.get(passo, voce)
            if not f:
                esito = "NON ESEGUITO"
            out.append({"voce": voce, "esito": esito, "colore": colore if e.get("ok") or not f else ROSSO, "passo": passo,
                        "ok": bool(e.get("ok")), "cartella": nome})
        piano = list(one.get("plan") or res.get("plan") or [])
        fatti_n = len(one.get("steps") or [])
        if one.get("stopped_at") or (piano and fatti_n < len(piano)):
            for passo in piano[fatti_n:]:
                out.append({"voce": NOMI_LETTURA.get(passo, "Passo %s" % passo), "esito": "NON FATTO", "colore": NEUTRO, "passo": passo,
                            "ok": False, "cartella": nome})
        return out
    esp = res.get("espelli")
    if esp is not None:
        testo, colore = ESPULSIONE.get(esp.get("eject_ok"), ("non mandata", ARANCIO))
        if "eject_ok" not in esp:
            testo, colore = "non mandata", ARANCIO
        out.append({"voce": "Espulsione", "esito": testo, "colore": colore, "passo": "espelli", "ok": esp.get("eject_ok") is True,
                    "cartella": nome})
        return out
    which = res.get("which") or nome.split("_fx30_")[-1]
    f = ((res.get("ct6") or {}).get("result") or {}).get("s3")
    voce, esito, colore = esito_report(which, f, (man or {}).get("status"))
    out.append({"voce": voce, "esito": esito, "colore": colore, "passo": which, "ok": bool(f and (f.get("ok") or "outcome" not in f)),
                "cartella": nome})
    return out
