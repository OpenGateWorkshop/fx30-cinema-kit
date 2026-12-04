"""Modalità testo (--testo): lo stesso motore della finestra, con print e input(). Per quando Tk manca.

Mentre input() aspetta, un filo a parte fa girare il motore (lo stato della USB, la camera che torna disco) e stampa una riga quando la
USB cambia; il motore lo tocca un filo alla volta (un lucchetto)."""
import threading
import time

INTERVALLO = 0.1


class _Battito:
    """Il motore che gira anche mentre input() aspetta. Uso: with b.fermo(): ... (il filo principale lavora); b.chiedi(prompt)."""

    def __init__(self, m):
        self.m, self.lucchetto, self.attivo = m, threading.Lock(), True
        self.usb = None
        self.filo = threading.Thread(target=self._gira, daemon=True)
        self.filo.start()

    def _gira(self):
        while self.attivo:
            time.sleep(0.5)
            with self.lucchetto:
                try:
                    self.m.tick()
                    usb = self.m.vista()["usb"][0]
                except Exception:                     # il filo principale se ne accorge da solo al prossimo giro
                    continue
            if self.usb is not None and usb != self.usb:
                print("\n  (USB: %s)" % usb)
            self.usb = usb

    def chiedi(self, prompt):
        self.lucchetto.release()
        try:
            return input(prompt)
        finally:
            self.lucchetto.acquire()


def mostra(v):
    """La vista del motore come righe di testo (anche i test la usano)."""
    out = ["", "=" * 70]
    out.append(v["titolo"])
    if v.get("sottotitolo"):
        out.append("  " + v["sottotitolo"])
    out.append("  USB: " + v["usb"][0])
    if v.get("grande"):
        out += ["", "    >>> %s <<<" % v["grande"][0]]
    for t, _ in (v.get("ambiente") or []) + v["righe"]:
        out.append("  " + t)
    for n, t in enumerate(v.get("passi") or [], 1):
        out.append("  %d. %s" % (n, t))
    gruppo = None
    for s in v.get("profili") or []:
        if s["gruppo"] != gruppo:
            gruppo = s["gruppo"]
            out.append("  [%s]" % gruppo)
        out.append("    %-22s %-12s menu %s = %s%s" % (s["titolo"], s["misure"], s["menu"], s["esce"], "" if s["attivo"] else "  (" + s["motivo"] + ")"))
    s = v.get("scelta")
    if s:
        for chiave, titolo, voci, scelto in s["menu"]:
            out.append("  %-9s %s" % (titolo + ":", "  ".join(("[%s]" if k == scelto else "%s") % e for k, e, ok in voci if ok)))
        out.append("  " + s["riga"])
        out += ["    menu %-28s -> %s" % r for r in s["tabella"]]
        out.append("  " + s["nota"])
        if s.get("indicatore"):
            out.append("  [%s] %s" % ("x" if s["indicatore"][1] else " ", s["indicatore"][0]))
    if v.get("formati"):
        out.append("  Formati: " + "  ".join("%s%s" % (f["nome"], "*" if f["stato"] in ("open gate", "in camera") else "") for f in v["formati"])
                   + "   (* = in camera)")
    for c in v.get("comandi") or []:
        out.append("    - %-55s %s" % (c["titolo"], c["stato"]))
    for e in v.get("esiti") or []:
        out.append("      %-34s %s" % (e["voce"], e["esito"]))
    for titolo, testo in v.get("avvisi") or ():
        out.append("  ! %s: %s" % (titolo, testo))
    out.append("  (" + v["piede"] + ")")
    return out


def _scegli(azioni, chiedi=input):
    attive = [(i, e) for i, e, ok in azioni if ok]
    for n, (_, e) in enumerate(attive, 1):
        print("  %d. %s" % (n, e))
    while True:
        r = chiedi("Scelta (numero): ").strip()
        if r.isdigit() and 1 <= int(r) <= len(attive):
            return attive[int(r) - 1][0]


def gira(m):
    if m.mac():                                       # la password per sudo, una volta per giro (motore._avvia_giro)
        import getpass
        m.chiedi_password = lambda: getpass.getpass("Password del Mac (per sudo, solo per questo giro): ")
    b = _Battito(m)
    b.lucchetto.acquire()
    try:
        return _gira(m, b)
    finally:
        b.attivo = False
        b.lucchetto.release()


def _gira(m, b):
    ultima, stampati = None, 0
    chiedi = b.chiedi
    while True:
        try:
            m.tick()
            while stampati < len(m.messaggi):
                print("  | " + m.messaggi[stampati])
                stampati += 1
            v = m.vista()
            chiave = repr((m.gen_schermata, v))
            if chiave != ultima:
                print("\n".join(mostra(v)))
                ultima = chiave
            if m.giro and m.giro.get("vivo") and m.attesa != "sconosciuta":
                b.lucchetto.release()
                time.sleep(INTERVALLO)
                b.lucchetto.acquire()
                continue
            if v["schermata"] == "verifica" and m.dati.get("fase") == "cavo":
                b.lucchetto.release()
                time.sleep(INTERVALLO)                        # aspetto il cavo: il motore lo vede da solo (Ctrl+C annulla)
                b.lucchetto.acquire()
                continue
            if v["schermata"] == "inizio":
                s = v["scelta"]
                azioni = [("%s:%s" % (chiave, k), "%s: %s" % (titolo, e), ok and k != scelto)
                          for chiave, titolo, voci, scelto in s["menu"] for k, e, ok in voci]
                azioni += ([("indicatore", "Indicatore sì/no", True)] if s.get("indicatore") else []) + v["azioni"]
                azioni += [("profilo:" + q["id"], "Prova in camera: " + q["titolo"], q["attivo"]) for q in v.get("prove") or []]
            else:
                azioni = v["azioni"] + list(v.get("altre") or [])
            azioni = azioni + [("aggiorna", "Aggiorna lo stato (USB)", True)]
            if v.get("spunte"):
                # già spuntate: Invio le lascia, «no» toglie la spunta
                spunte = {i: chiedi("  [%s] %s  Fatto? (Invio = sì, no per toglierla): " % ("x" if val else " ", t)).strip().lower()
                          not in ("no", "n") for i, t, val in v["spunte"]}
                opzioni = {o[0]: chiedi("  [ ] %s (%s)  Vuoi? (scrivi si): " % (o[1], o[3])).strip().lower() == "si" for o in v["opzioni"]}
                # «Avanti» la vista l'ha calcolato prima delle spunte (spento): si accende se adesso sono tutte fatte
                tutte = all(spunte.values())
                azioni = [(i, e, (ok or i == "avanti") and tutte if i in ("avanti", "avvia") else ok) for i, e, ok in azioni if i != "aggiorna"]
                scelta = _scegli(azioni, chiedi)
                if scelta == "avvia" and v.get("campi"):          # 6.01 e YES già scritti: Invio li tiene
                    valori = tuple(chiedi("  %s [%s]: " % (etichetta, base)) or base for _, etichetta, base in v["campi"])
                    m.azione("avvia", testo=valori if len(valori) > 1 else valori[0], spunte=spunte, opzioni=opzioni)
                    continue
                m.azione(scelta, spunte=spunte, opzioni=opzioni)
                continue
            scelta = _scegli(azioni + [("esci", "Esci", m.richiesta_chiusura() == "libera")], chiedi)
            if scelta == "aggiorna":
                ultima = None
                continue
            if scelta == "esci":
                return 0
            if scelta == "avvia" and v.get("campi"):
                valori = tuple(chiedi("  %s [%s]: " % (etichetta, base)) or base for _, etichetta, base in v["campi"])   # Invio tiene il già scritto
                m.azione("avvia", testo=valori if len(valori) > 1 else valori[0])
                continue
            m.azione(scelta)
        except KeyboardInterrupt:
            print()
            c = m.richiesta_chiusura()
            if c == "libera":
                if m.schermata == "verifica":
                    m.azione("inizio")
                    continue
                return 0
            if c == "passo":
                print("Il kit sta lavorando con la camera: non lo interrompo. Aspetta che finisca.")
                continue
            if chiedi("Il kit sembra aspettare una risposta che l'app non conosce: interrompere? (scrivi si): ").strip().lower() == "si":
                try:
                    m.interrompi()
                except RuntimeError as exc:
                    print(exc)
        except (RuntimeError, TypeError) as exc:
            print("! " + str(exc))
