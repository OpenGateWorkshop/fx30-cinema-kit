"""Il MOTORE dell'app: una macchina a stati senza interfaccia. La finestra (gui_tk.py) e la modalità testo (testo.py) mostrano
vista() e chiamano azione(); tick() va chiamato spesso (ogni 100 ms circa): legge l'uscita dei processi del kit e la USB.

Tre flussi, tutti fatti della stessa cosa (un GIRO: una lista di comandi del kit, profili.Comando, uno dopo l'altro):
- il clic su un profilo: cosa fare in camera, poi la conferma (la versione e YES scritti UNA volta per tutto il giro), poi il giro
  unico (e, se scelti, l'indicatore e l'espulsione), poi cosa fare per registrare;
- «Verifica»: stacca, MOVIE, riattacca, poi la lettura (dump) in MOVIE e il suo esito;
- «Torna a UHD»: il putback del profilo (prima l'indicatore, se è acceso), senza togliere la batteria.

Regole che il motore rispetta:
- un solo processo del kit alla volta; mentre è vivo il motore NON interroga la USB (niente lister, niente /sys);
- su stdin va SOLO quello che l'utente ha scritto nella conferma di QUESTO giro (versione e YES, così come li ha scritti); niente viene
  completato o corretto dall'app (l'espulsione, fx30_espelli.py --solo, non fa domande);
- interrompere si può solo mentre il kit sembra aspettare una risposta che l'app non conosce, mai durante un passo;
- prima di ogni comando le cartelle più nuove degli altri kit si copiano in quello che parte (kit.allinea): il risultato sul disco
  RAM della camera è così sempre uno che quel kit sa cancellare;
- gli esiti (READY, DONE, AGREE) si leggono dai manifest delle cartelle NUOVE del giro, non dai messaggi del kit.
"""
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import kit
import profili as P
import stato as ST

# righe del kit che il motore riconosce (un test le cerca nel sorgente del kit)
NON_FIRMWARE = ("Not 6.01", "Non è 6.01")
# i due campi della conferma, già scritti: si possono cambiare o cancellare
CAMPI_GIRO = (("firmware", "Versione del firmware nel menu della camera", "6.01"), ("yes", "Scrivi YES per scrivere nella memoria", "YES"))
NON_CONFERMATO = ("Not confirmed.",)


def anteprima(misure, base):
    """L'anteprima accanto ai menu: il file dentro il 3:2 pieno della base, le misure e il rapporto vero a tre decimali.
    None se le misure non si leggono."""
    try:
        w, h = (int(x) for x in str(misure).lower().replace(" ", "").split("x"))
    except ValueError:
        return None
    if w <= 0 or h <= 0:
        return None
    larga = dict(P.BASI).get(base, w)
    return {"file": (w, h), "pieno": (larga, larga * 2 // 3), "misure": "%d x %d" % (w, h), "rapporto": "%.3f:1" % (w / h)}
NON_VISTA = ("did not show up as a USB drive", "did not come back as a USB drive",
             "exactly one camera is")
INTERROTTA = ("THE SESSION WAS CUT OFF",)
GUARDIA = "The newest saved read-only check of this kit"
STATO_MISTO = "MIXED STATE found and completed"                 # fx30_cinema.STATO_MISTO
SERVE_VERSIONE = "A live run needs --go and --firmware-shown"
SECONDA_LIBRERIA = ("does not load a second library",)

TESTO_USB = {
    "disco": ("Camera collegata (Mass Storage)", "verde"),
    "servizio": ("Camera in modo servizio: aspetta qualche secondo", "arancio"),
    "non_vista": ("Camera non collegata", "neutro"),
    "troppe": ("Più di una camera Sony collegata: lasciane una sola", "arancio"),
    "libusb_mancante": ("Manca libusb (vedi sotto)", "rosso"),
    "sconosciuto": ("Stato USB sconosciuto", "arancio"),
    None: ("Controllo la USB...", "neutro"),
}
LIBUSB = {"linux": "Manca libusb-1.0: installa libusb-1.0-0 (Debian/Ubuntu), libusb1 (Fedora) o libusb (Arch), poi rilancia linux/setup.sh.",
          "win32": "Manca il driver libusb-win32 per la camera: fai il passo di Zadig (README.md), poi riprova.",
          "darwin": "Manca libusb: rilancia macos/setup.command (installa libusb-package; in alternativa: brew install libusb)."}
RAM_DISK = ("Sul disco RAM della camera c'è il risultato di una sessione che questo computer non riconosce (fatta da un altro computer "
            "o da una cartella del kit che l'app non conosce). Il kit non l'ha cancellato e non ha scritto niente. Togli la batteria "
            "10 secondi (svuota il disco RAM e riporta la camera a stock) e rifai il giro.")
ESPELLI_MAC = "Su Mac l'espulsione dal PC non c'è: espelli la camera dal Finder (non provato) oppure stacca il cavo."
ESPELLI_NON_PROVATA = "L'espulsione dal PC non è mai stata provata su una camera: va provata la prima volta che si usa."
STATI_COMANDO = {"in_attesa": ("in attesa", "neutro"), "in_corso": ("in corso", "arancio"), "fatto": ("fatto", "verde"),
                 "fermo": ("fermato", "rosso"), "saltato": ("non fatto", "neutro"), "non_riuscito": ("non riuscito", "arancio")}


class Motore:
    def __init__(self, comandi, piattaforma=None, controlli_linux=None, intervallo_usb=1.0, intervallo_inizio=3.0,
                 cartella_registri=None):
        self.k = comandi
        # la scelta della schermata iniziale: Base, Rapporto e l'indicatore del 5.7K
        self.scelta = {"base": "3.8K", "rapporto": P.OPEN_GATE[0], "qualita": "best", "indicatore": False}
        self._stato_cache = None                         # (impronta delle cartelle, stato salvato)
        self.piattaforma = piattaforma or sys.platform
        self.controlli_linux = controlli_linux          # funzione () -> dict (linux_usb.controlla), solo su Linux reale
        self.intervallo_usb, self.intervallo_inizio = intervallo_usb, intervallo_inizio
        self.schermata, self.dati = "inizio", {}
        self.gen = 0                                     # cresce a ogni cambiamento (per l'interfaccia)
        self.gen_schermata = 0
        self.messaggi = []                               # righe del kit (riquadro «Messaggi del kit»)
        self.proc, self.cmd_corrente = None, None
        self.profilo = None
        self.usb, self.usb_testo, self.linux = None, "", None
        self._usb_thread, self._usb_ris, self._usb_quando = None, None, 0.0
        self.chiudi_appena_sicuro, self.chiuso = False, False
        self.attesa = None                               # "sconosciuta": il kit sembra aspettare una risposta che l'app non conosce
        self.secondi_domanda = 20.0                      # dopo quanto un prompt ignoto si mostra come tale
        self.secondi_disco = 90.0                        # quanto si aspetta la camera di nuovo disco fra un comando e l'altro
        self.secondi_primo_disco = 12.0                  # prima del primo comando (dopo una sessione torna disco in ~4 s)
        self._disco_thread, self._disco_ris = None, None
        self._risposte = None                            # {"firmware": testo, "yes": testo} del giro in corso, poi None
        # macOS: la password per sudo, chiesta una volta all'inizio di ogni giro (chiedi_password: la mette l'interfaccia) e tenuta solo
        # per quel giro; ogni processo del kit che parla con la camera passa per sudo (kit.con_sudo). L'app non gira mai come root.
        self.chiedi_password = None
        self._password = None
        self.giro = None                                 # dict del giro in corso o appena finito
        self._esiti_quando = 0.0
        self._registro = None
        if cartella_registri:
            Path(cartella_registri).mkdir(parents=True, exist_ok=True)
            self._registro = Path(cartella_registri) / ("fx30_app_%s.txt" % datetime.now().strftime("%Y%m%d_%H%M%S"))

    # ------------------------------------------------------------ stato e notifiche

    def _vai(self, schermata, **dati):
        self.schermata, self.dati = schermata, dati
        self.gen_schermata += 1
        self.gen += 1

    def _agg(self, **dati):
        self.dati.update(dati)
        self.gen += 1

    def _log(self, riga):
        self.messaggi.append(riga)
        self.gen += 1
        if self._registro:
            try:
                with self._registro.open("a", encoding="utf-8") as out:
                    out.write(riga + "\n")
            except OSError:
                pass

    def kit_vivo(self):
        return self.proc is not None and self.proc.vivo()

    def mac(self):
        return self.piattaforma == "darwin"

    def linux_reale(self):
        return self.piattaforma.startswith("linux") and self.controlli_linux is not None

    def profili(self):
        return P.profili()

    def tick(self):
        self.tick_processo()
        self._aspetta_disco()
        if self.kit_vivo() and self.attesa is None and self.proc.sembra_una_domanda(self.secondi_domanda):
            self.attesa = "sconosciuta"
            self._log("[app] il kit sembra aspettare una risposta che l'app non conosce: non rispondo")
            self.gen += 1
        if self.chiudi_appena_sicuro and (not (self.giro and self.giro.get("vivo")) or self.puo_interrompere()):
            if self.kit_vivo():
                self.proc.termina()
            self.chiuso = True
        self._usb_giro()
        if self.giro and self.giro.get("vivo") and time.monotonic() - self._esiti_quando > 0.5:
            self.aggiorna_esiti()

    # ------------------------------------------------------------ USB (solo quando nessun processo del kit è vivo)

    def _serve_usb(self):
        if self.schermata in ("inizio", "prima", "conferma", "ritorno", "verifica"):
            return self.intervallo_usb if self.dati.get("fase") == "cavo" else self.intervallo_inizio
        return None

    def _usb_giro(self):
        if self._usb_ris is not None:
            (st, out), lin = self._usb_ris
            self._usb_ris = None
            if not self.kit_vivo():
                self._usb_arrivato(st, out, lin)
        if self.kit_vivo() or (self.giro and self.giro.get("vivo")) or (self._usb_thread and self._usb_thread.is_alive()):
            return
        iv = self._serve_usb()
        if iv is None or time.monotonic() - self._usb_quando < iv:
            return
        self._usb_quando = time.monotonic()

        def lavoro():
            r = kit.leggi_stato_usb(self.k)
            lin = self.controlli_linux() if self.linux_reale() else None
            self._usb_ris = (r, lin)

        self._usb_thread = threading.Thread(target=lavoro, daemon=True)
        self._usb_thread.start()

    def _usb_arrivato(self, st, out, lin):
        self.usb, self.usb_testo, self.linux = st, out, lin
        self.gen += 1
        if self.schermata == "verifica" and self.dati.get("fase") == "cavo":
            if st != "disco":
                self._agg(staccato=True)
            elif self.dati.get("staccato") and not self._blocco_linux():
                self._avvia_giro("verifica", [self.profilo.verifica], {"firmware": self.dati["versione"]})

    def _blocco_linux(self):
        """Su Linux: il nodo USB della camera non scrivibile (manca la regola udev) o la scheda montata. None se va bene."""
        lin = self.linux
        if not self.linux_reale() or not lin:
            return None
        if lin.get("camera") and lin.get("scrivibile") is False:
            return "udev"
        if lin.get("montate"):
            return "montata"
        return None

    def _azione_smonta(self):
        """Linux, scheda montata: il bottone «Smonta la scheda» (inizio, conferma, verifica)."""
        return [("smonta", "Smonta la scheda", not self.kit_vivo())] if self.linux_reale() and (self.linux or {}).get("montate") else []

    def smonta(self):
        """Solo al clic: udisksctl unmount per ogni partizione della scheda montata (non scrive niente sulla scheda)."""
        import linux_usb
        esiti = []
        for dev, _ in (self.linux or {}).get("montate", []):
            try:
                r = subprocess.run(linux_usb.comando_smonta(dev), capture_output=True, text=True, timeout=60)
                esiti.append("%s: %s" % (dev, (r.stdout + r.stderr).strip() or ("fatto" if r.returncode == 0 else "errore %d" % r.returncode)))
            except (OSError, subprocess.TimeoutExpired) as exc:
                esiti.append("%s: %s" % (dev, exc))
        for e in esiti:
            self._log("[app] smonta " + e)
        self._usb_quando = 0.0
        self.gen += 1

    # ------------------------------------------------------------ quello che le cartelle dicono dell'ultimo giro

    def _impronta_cartelle(self):
        """Cosa c'è nelle camera_private (nomi delle cartelle, e il manifest della più nuova): cambia solo quando una sessione scrive."""
        out = []
        for kt in self.k.kits():
            radice = kit.radice_privata(kt)
            nomi = kit.nomi_cartelle(kt)
            try:
                ultimo = (radice / max(nomi) / "manifest.json").stat().st_mtime_ns if nomi else None
            except OSError:
                ultimo = None
            out.append((kt.nome, str(radice), frozenset(nomi), ultimo))
        return tuple(out)

    def stato_salvato(self):
        """L'ultimo stato che le cartelle salvate dicono (profili.stato_da_sessioni): None se non dicono niente. In cache: si rilegge
        solo se le cartelle sono cambiate (la schermata iniziale lo chiede a ogni ridisegno)."""
        impronta = self._impronta_cartelle()
        if self._stato_cache is not None and self._stato_cache[0] == impronta:
            return self._stato_cache[1]
        nomi = {}
        for kt in self.k.kits():
            for folder, man in kit.sessioni(kt):
                nomi.setdefault(folder.name, man)
        items = sorted(nomi.items(), reverse=True)
        st = P.stato_da_sessioni(items)
        self._stato_cache = (impronta, st, tuple(P.opzioni_da_sessioni(items)))
        return st

    def opzioni_applicate(self):
        """Le opzioni (profili.OPZIONI) che le cartelle salvate danno per applicate (l'ultimo «Applica» non seguito da «Togli» o da un
        ritorno)."""
        self.stato_salvato()
        return self._stato_cache[2] if self._stato_cache else ()

    def _profilo_di_stato(self, st):
        if not st:
            return None
        try:
            return P.per_id(st["profilo"])
        except KeyError:
            return None

    # ------------------------------------------------------------ azioni (dall'interfaccia)

    def profilo_scelto(self):
        """Il profilo della scelta della schermata iniziale (sempre una combinazione che c'è: _scegli la tiene in pari)."""
        s = self.scelta
        return P.scelta(s["base"], s["rapporto"])

    def _scegli(self, **cambi):
        """Cambia la scelta e la tiene valida: un rapporto che la base nuova non ha (o spento) torna all'open gate, l'indicatore c'è solo
        con l'open gate 5.7K."""
        s = dict(self.scelta, **cambi)
        if s["base"] not in dict(P.BASI):
            raise ValueError("base sconosciuta: %s" % s["base"])
        if s.get("qualita") not in dict(P.QUALITA):
            s["qualita"] = "best"
        if s["rapporto"] not in {k for k, _, accesa in P.rapporti(s["base"]) if accesa}:
            s["rapporto"] = P.OPEN_GATE[0]
        s["indicatore"] = bool(s["indicatore"]) and bool(P.scelta(s["base"], s["rapporto"]).indicatore)
        self.scelta = s
        self.gen += 1

    def azione(self, aid, testo=None, spunte=None, opzioni=None):
        for chiave in ("base", "rapporto", "qualita"):
            if aid.startswith(chiave + ":"):
                self._libero()
                return self._scegli(**{chiave: aid.split(":", 1)[1]})
        if aid == "indicatore":
            return self._scegli(indicatore=not self.scelta["indicatore"] if testo is None else bool(testo))
        if aid == "applica":
            self._libero()
            p = self.profilo_scelto()
            return self.azione("profilo:" + p.id, opzioni={"indicatore": self.scelta["indicatore"]})
        if aid.startswith("profilo:"):
            self._libero()
            p = P.per_id(aid.split(":", 1)[1])
            if not self.k.ha(p.kit):
                raise RuntimeError("Il kit non ha il 5.7K: questo profilo non si può usare.")
            if p.problema:
                raise RuntimeError("Questa fascia non si può usare: " + p.problema)
            self.profilo = p
            ind = bool((opzioni or {}).get("indicatore")) and bool(p.indicatore)
            # l'espulsione parte spuntata; su Mac non c'è
            provata = True
            # le condizioni arrivano già spuntate e 6.01 / YES già scritti: chi vuole ricontrollare toglie la spunta
            return self._vai("prima", spunte={i: True for i, _ in p.prima},
                             opzioni={"indicatore": ind, "espelli": provata and not self.mac()})
        if aid.startswith("opzione:"):
            _, o, verso = aid.split(":", 2)
            return self._az_opzione(o, verso)
        if aid.startswith("verifica:") or aid.startswith("ritorno:"):
            quale, pid = aid.split(":", 1)
            scelto = P.per_id(pid)
            return self._az_verifica(scelto=scelto) if quale == "verifica" else self._az_ritorno(scelto=scelto)
        f = getattr(self, "_az_" + aid, None)
        if f is None:
            raise ValueError("azione sconosciuta: %s" % aid)
        return f(testo=testo, spunte=spunte, opzioni=opzioni)

    def _libero(self):
        if self.kit_vivo() or (self.giro and self.giro.get("vivo")):
            raise RuntimeError("Il kit sta lavorando: aspetta che finisca.")

    def _az_inizio(self, **_):
        self._libero()
        self._risposte = None
        self._vai("inizio")

    def _az_avanti(self, spunte=None, opzioni=None, **_):
        if self.schermata == "prima":
            sp = dict(self.dati["spunte"], **(spunte or {}))
            op = dict(self.dati["opzioni"], **(opzioni or {}))
            self._agg(spunte=sp, opzioni=op)
            if not all(sp.values()):
                raise RuntimeError("Spunta tutte le voci: sono le condizioni che il kit chiede.")
            cmds = P.giro(self.profilo, indicatore=bool(op.get("indicatore")), espelli=bool(op.get("espelli")) and not self.mac())
            return self._vai("conferma", comandi=cmds, opzioni=op, scopo="giro")
        raise RuntimeError("niente da fare qui")

    def _az_indietro(self, **_):
        self._libero()
        if self.schermata == "conferma" and self.dati.get("scopo") == "giro":
            return self._vai("prima", spunte={i: True for i, _ in self.profilo.prima}, opzioni=self.dati.get("opzioni") or {})
        if self.schermata == "conferma" and self.dati.get("scopo") == "schermo" and self.giro:
            return self._vai("fatto")                    # di nuovo al «fatto» della fascia, con il bottone dello schermo
        return self._az_inizio()

    def _az_avvia(self, testo=None, spunte=None, opzioni=None, **_):
        """Dalla conferma, o dalla schermata delle condizioni (un clic solo): testo = (versione, yes) così come sono nei campi."""
        self._libero()
        versione, yes = testo if isinstance(testo, (tuple, list)) else (testo, None)
        if not isinstance(versione, str) or (yes is not None and not isinstance(yes, str)):
            raise TypeError("la versione e YES sono il testo scritto dall'utente")
        if not versione or versione != versione.strip():
            raise RuntimeError("Scrivi la versione come la mostra la camera, senza spazi prima o dopo (per esempio 6.01).")
        if self.schermata in ("conferma", "prima") and not yes:
            raise RuntimeError("Scrivi YES: senza, il kit non scrive niente.")
        if self.schermata == "prima":
            sp = dict(self.dati["spunte"], **(spunte or {}))
            op = dict(self.dati["opzioni"], **(opzioni or {}))
            self._agg(spunte=sp, opzioni=op)
            if not all(sp.values()):
                raise RuntimeError("Spunta tutte le voci: sono le condizioni che il kit chiede.")
            cmds = P.giro(self.profilo, indicatore=bool(op.get("indicatore")), espelli=bool(op.get("espelli")) and not self.mac())
            self._agg(comandi=cmds, scopo="giro")
            return self._avvia_giro("giro", cmds, {"firmware": versione, "yes": yes or ""})
        if self.schermata == "conferma":
            return self._avvia_giro(self.dati.get("scopo", "giro"), list(self.dati["comandi"]), {"firmware": versione, "yes": yes or ""})
        if self.schermata == "verifica" and self.dati.get("fase") == "istruzioni":
            self._usb_quando = 0.0
            return self._agg(fase="cavo", versione=versione, staccato=False)
        raise RuntimeError("niente da avviare qui")

    def _di_chi(self, scelto):
        """Il profilo per «Verifica» e «Torna a UHD»: quello scelto con il suo bottone; altrimenti quello dell'ultimo giro SCRITTO (le
        cartelle salvate), non l'ultima scheda aperta (aprirne una e tornare indietro non cambia cosa c'è in camera)."""
        if scelto is not None:
            return scelto
        if self.schermata in ("fatto", "fermo", "verifica_esito") and self.profilo is not None:
            return self.profilo
        return self._profilo_di_stato(self.stato_salvato()) or P.PROFILI_FISSI[0]

    def _az_verifica(self, scelto=None, **_):
        self._libero()
        self.profilo = self._di_chi(scelto)
        if not self.k.ha(self.profilo.verifica.kit):
            raise RuntimeError("Manca la cartella del kit 5.7K: la verifica del 5.7K non si può fare.")
        self._vai("verifica", fase="istruzioni")

    def _az_schermo_fascia(self, **_):
        """«La clip è buona: applica lo schermo»: il secondo clic di una fascia non ancora riuscita (lo schermo per ultimo e da solo)."""
        self._libero()
        p = self.profilo
        if not (p and p.dopo_la_clip and self.giro and self.giro.get("scopo") == "giro" and self.schermata == "fatto"):
            raise RuntimeError("Lo schermo della fascia si applica dopo la fascia, nella stessa accensione.")
        self._vai("conferma", comandi=p.dopo_la_clip, scopo="schermo")

    def _az_ritorno(self, scelto=None, **_):
        self._libero()
        st = self.stato_salvato()
        self.profilo = self._di_chi(scelto)
        if not self.k.ha(self.profilo.kit):
            raise RuntimeError("Manca la cartella del kit 5.7K: il ritorno del 5.7K non si può fare.")
        ind = st.get("indicatore") if st and st.get("gruppo") == self.profilo.gruppo else None
        opz = self.opzioni_applicate()
        self._vai("conferma", comandi=P.ritorno(self.profilo, ind, opz), scopo="ritorno", indicatore=ind, opzioni_su=opz)

    def _az_opzione(self, o, verso):
        """«Applica» / «Togli» di un'opzione della sezione «Opzionali»: un comando a sé, con la sua conferma, fuori dal giro."""
        self._libero()
        if o not in P.opzioni_del_kit() or verso not in ("applica", "togli"):
            raise ValueError("opzione sconosciuta: %s %s" % (o, verso))
        self.profilo = self.profilo_scelto()             # il profilo non cambia niente del comando: serve solo alle altre schermate
        op = P.OPZIONI[o]
        self._vai("conferma", comandi=(op.applica if verso == "applica" else op.ritorno,), scopo="opzione", opzione=o, verso=verso)

    def _az_smonta(self, **_):
        self.smonta()

    def _az_interrompi(self, **_):
        self.interrompi()

    def _az_annulla(self, **_):
        """Dalla verifica, mentre si aspetta il cavo: nessun processo è partito."""
        if self.schermata == "verifica" and not self.kit_vivo():
            return self._az_inizio()
        raise RuntimeError("niente da annullare")

    # ------------------------------------------------------------ il giro: i comandi uno dopo l'altro

    def _avvia_giro(self, scopo, comandi, risposte):
        if self.mac():
            pw = self.chiedi_password() if self.chiedi_password else None
            if not pw:
                raise RuntimeError("Su Mac serve la password del tuo utente: prendere la camera al driver USB del Mac richiede i permessi "
                                   "di amministratore (sudo). Niente è stato mandato alla camera.")
            self._password = pw
        self._risposte = dict(risposte)
        self.giro = {"scopo": scopo, "comandi": list(comandi), "stati": ["in_attesa"] * len(comandi), "i": -1, "vivo": True,
                     "prima": {kt.nome: kit.nomi_cartelle(kt) for kt in self.k.kits()}, "esiti": [], "copiate": [],
                     "testi": [""] * len(comandi), "note": [], "fermo": None, "profilo": self.profilo, "inizio": datetime.now()}
        self._log("[app] inizio: %s (%s)" % (self.profilo.titolo if self.profilo else "", scopo))
        self._vai("giro")
        self._prossimo()

    def _prossimo(self):
        g = self.giro
        g["i"] += 1
        if g["i"] >= len(g["comandi"]):
            return self._fine_giro()
        c = g["comandi"][g["i"]]
        g["stati"][g["i"]] = "in_corso"
        g["esiti_prima_del_comando"] = len(g["esiti"])
        # dopo una sessione la camera torna disco da sola in qualche secondo: fx30_run.py (le letture) non la aspetta, e fx30_apply.py
        # sì; l'app la aspetta prima di OGNI comando (anche del primo: un secondo clic subito dopo un giro la trova ancora in servizio),
        # con il lister, quando nessun processo del kit è vivo
        g["aspetta_disco"] = time.monotonic() + (self.secondi_disco if g["i"] > 0 else self.secondi_primo_disco)
        self._usb_quando = 0.0
        self.gen += 1

    def _ferma_i_lister(self):
        """Un comando del kit non parte mentre un lister della USB è ancora in volo (due programmi sulla stessa USB): li aspetta."""
        for filo in (self._usb_thread, self._disco_thread):
            if filo is not None and filo.is_alive():
                filo.join(timeout=30)

    def _lancia(self, c):
        g = self.giro
        g.pop("aspetta_disco", None)
        self._ferma_i_lister()
        blocco = self._blocco_linux()                    # None fuori da Linux
        if blocco:                                       # Linux: senza la regola udev o con la scheda montata il comando non parte
            g["stati"][g["i"]] = "fermo"
            for j in range(g["i"] + 1, len(g["stati"])):
                g["stati"][j] = "saltato"
            finiti = [x.titolo for x, s in zip(g["comandi"], g["stati"]) if s == "fatto" and x.scrive]
            g["fermo"] = ("Linux: il comando non è partito", [
                "Prima %s: «%s» non è partito, niente è stato mandato." % (
                    "la regola udev (linux/installa-regola-udev.sh)" if blocco == "udev" else "smonta la scheda (bottone «Smonta la scheda»)",
                    c.titolo)] + (["Prima è finito bene, ed è in memoria per intero: %s." % "; ".join(finiti)] if finiti else []))
            return self._fine_giro()
        dest = self.k.kit(c.kit)
        copiate = kit.allinea(dest, self.k.kits())
        if copiate:
            g["prima"].setdefault(dest.nome, set()).update(copiate)
            g["copiate"] += copiate
            self._log("[app] copiate nella cartella del kit %s le sessioni più nuove dell'altro kit (disco RAM): %s" % (dest.nome, ", ".join(copiate)))
        if c.quale == "lettura":
            cmd = kit.cmd_lettura(self.k, c.argomenti[0], self._risposte["firmware"], c.kit)
            con_stdin = False
        else:
            cmd = kit.cmd_kit(self.k, c.kit, c.quale, c.argomenti)
            con_stdin = True
        self._log("[app] %s: %s" % (c.titolo, " ".join(Path(x).name if i < 3 else x for i, x in enumerate(cmd[1:], 1))))
        self.cmd_corrente = c
        if self._password is not None:                 # macOS: il processo in una shell di root (sudo), la password su stdin
            cmd = kit.con_sudo(cmd, kit.radice_privata(dest))
        self.proc = kit.Processo(cmd, cwd=self.k.cartella(c.kit), env=self.k.ambiente(c.kit), con_stdin=con_stdin, password=self._password)
        self.gen += 1

    def _aspetta_disco(self):
        """Fra un comando e l'altro: il lister ogni intervallo_usb, finché la camera è disco (allora parte il comando) o scade il tempo."""
        g = self.giro
        if not (g and g.get("vivo") and g.get("aspetta_disco")) or self.kit_vivo():
            return
        if self._disco_ris is not None:
            st, self._disco_ris = self._disco_ris, None
            self.usb = st
            if st == "disco":
                return self._lancia(g["comandi"][g["i"]])
        if time.monotonic() > g["aspetta_disco"] and g["i"] == 0:
            return self._lancia(g["comandi"][0])          # il primo comando parte lo stesso: se la camera non c'è, lo dice il kit
        if time.monotonic() > g["aspetta_disco"]:
            g.pop("aspetta_disco", None)
            g["stati"][g["i"]] = "fermo"
            for j in range(g["i"] + 1, len(g["stati"])):
                g["stati"][j] = "saltato"
            finiti = [x.titolo for x, s in zip(g["comandi"], g["stati"]) if s == "fatto" and x.scrive]
            g["fermo"] = ("La camera non è tornata disco dopo la sessione",
                          ["Il comando «%s» non è partito. Guarda la camera: deve mostrare di nuovo la schermata USB." % g["comandi"][g["i"]].titolo]
                          + (["Prima è finito bene, ed è in memoria per intero: %s." % "; ".join(finiti)] if finiti else []))
            return self._fine_giro()
        if (self._disco_thread and self._disco_thread.is_alive()) or time.monotonic() - self._usb_quando < self.intervallo_usb:
            return
        self._usb_quando = time.monotonic()

        def lavoro():
            if self.linux_reale():                       # la regola udev e la scheda montata: prima di ogni comando 
                self.linux = self.controlli_linux()
            self._disco_ris = kit.leggi_stato_usb(self.k)[0]

        self._disco_thread = threading.Thread(target=lavoro, daemon=True)
        self._disco_thread.start()

    def tick_processo(self):
        if self.proc is not None:
            for kind, val in self.proc.eventi():
                if self.attesa == "sconosciuta" and kind in ("riga", "prompt"):
                    self.attesa = None                   # il kit è andato avanti da solo
                if kind == "riga":
                    self._log(val)
                    if self.giro is not None and 0 <= self.giro["i"] < len(self.giro["testi"]):
                        self.giro["testi"][self.giro["i"]] += val + "\n"
                elif kind == "prompt":
                    self._prompt(val)
                elif kind == "fine":
                    self._fine_comando(val)

    def _prompt(self, p):
        """Il kit chiede: versione e YES vanno con il testo della conferma di questo giro. Nient'altro va su stdin."""
        if p == kit.PROMPT_FIRMWARE and self._risposte is not None:
            self.proc.invia(self._risposte["firmware"])
            self._log("[app] risposto con la versione scritta nella conferma")
        elif p == kit.PROMPT_YES and self._risposte is not None and self._risposte.get("yes") is not None:
            self.proc.invia(self._risposte["yes"])
            self._log("[app] risposto con il YES scritto nella conferma")
        else:                                            # un prompt che l'app non sa riempire: niente su stdin, si ferma
            self._log("[app] il kit chiede qualcosa che l'app non sa: lo fermo senza rispondere")
            self.proc.termina()

    def aggiorna_esiti(self):
        """Gli esiti delle cartelle nate durante il giro, in ordine (READY, DONE, AGREE ...), letti dai manifest. Solo file."""
        self._esiti_quando = time.monotonic()
        g = self.giro
        if g is None:
            return
        nuovi, visti = [], set()
        for kt in self.k.kits():
            prima = g["prima"].get(kt.nome, set())
            for folder, man in kit.sessioni(kt):
                if folder.name in prima or folder.name in visti:
                    continue
                visti.add(folder.name)
                nuovi.append((folder.name, man))
        esiti = []
        for nome, man in sorted(nuovi):
            esiti += ST.esiti_cartella(nome, man)
        if esiti != g["esiti"]:
            g["esiti"] = esiti
            self.gen += 1

    def _fine_comando(self, rc):
        g, c = self.giro, self.cmd_corrente
        self.attesa = None
        self._log("[app] il kit è uscito con codice %s" % rc)
        self.aggiorna_esiti()
        testo = g["testi"][g["i"]]
        if STATO_MISTO in testo:
            g["note"].append("misto")
        if c.quale == "espelli":                         # riuscita solo se la cartella dell'espulsione dice «accettata»
            if rc == 0 and any(e["passo"] == "espelli" and e["ok"] for e in g["esiti"]):
                g["stati"][g["i"]] = "fatto"
            else:
                g["stati"][g["i"]] = "non_riuscito"
                g["note"].append("espelli_no")
            return self._prossimo()
        if rc == 0 and not (self.proc and self.proc.terminato_da_app):
            if c.deve_dire_ready and not self._lettura_ready(g):
                g["stati"][g["i"]] = "fermo"
                for j in range(g["i"] + 1, len(g["stati"])):
                    g["stati"][j] = "saltato"
                g["fermo"] = ("La lettura di controllo non dice READY",
                              ["Niente è stato scritto. Di solito vuol dire che in camera c'è già un altro stato (un altro giro in questa "
                               "accensione) o che la camera non è partita a freddo. Togli la batteria 10 secondi, rimettila, accendi in STILL "
                               "e rifai il giro."])
                return self._fine_giro()
            g["stati"][g["i"]] = "fatto"
            return self._prossimo()
        g["stati"][g["i"]] = "fermo"
        for j in range(g["i"] + 1, len(g["stati"])):
            g["stati"][j] = "saltato"
        g["fermo"] = self._motivo(testo, c)
        self._fine_giro()

    def _lettura_ready(self, g):
        """La lettura appena finita (le cartelle nuove di questo comando) dice READY?"""
        nuove = g["esiti"][g.get("esiti_prima_del_comando", 0):]
        return any(e["passo"] in ("check", "dump") and e["esito"].startswith("READY") for e in nuove)

    def _scritti(self, solo_ultimo=False):
        """I passi di scrittura che questo giro (o solo il comando che si è fermato) ha portato a DONE (dai manifest)."""
        esiti = self.giro["esiti"][self.giro.get("esiti_prima_del_comando", 0):] if solo_ultimo else self.giro["esiti"]
        letture = {"check", "dump", "dump57", "check57", "espelli"}
        return [e["passo"] for e in esiti if e["esito"] == "DONE" and e["passo"] not in letture]

    def _motivo(self, testo, c):
        """Perché il comando si è fermato, in italiano: (titolo, righe). Se prima, nello stesso giro, un comando che scrive è finito
        bene, lo dice sempre: quello è in memoria per intero."""
        g = self.giro
        finiti = [x.titolo for x, st in zip(g["comandi"], g["stati"]) if st == "fatto" and x.scrive]
        nota_finiti = (["Prima è finito bene, ed è in memoria per intero: %s." % "; ".join(finiti)] if finiti else [])
        if self.proc is not None and getattr(self.proc, "sudo_rifiutata", False):
            return ("Password del Mac non accettata", ["sudo non ha accettato la password: questo comando non ha mandato niente alla camera. "
                                                       "Rifai il giro e scrivi la password del tuo utente del Mac."] + nota_finiti)
        if any(x in testo for x in NON_FIRMWARE) or SERVE_VERSIONE in testo:
            return ("La versione scritta non è 6.01", ["Il kit non ha mandato niente alla camera. Guarda di nuovo il menu (Setup > Version) "
                                                     "e scrivila uguale."] + nota_finiti)
        if any(x in testo for x in NON_CONFERMATO):
            return ("Non hai scritto YES", ["Il kit non ha mandato niente. Serve YES in maiuscolo, così com'è."] + nota_finiti)
        if kit.RAM_DISK in testo:
            return ("Sul disco RAM c'è un risultato sconosciuto", [RAM_DISK] + nota_finiti)
        if kit.NO_LIBUSB in testo:
            return ("Manca libusb", [LIBUSB.get("linux" if self.piattaforma.startswith("linux") else self.piattaforma, LIBUSB["win32"])])
        if any(x in testo for x in NON_VISTA):
            return ("La camera non si è vista sulla USB", ["Camera accesa in STILL, USB Connection Mode su Mass Storage, cavo collegato. "
                                                          "Questo comando non ha mandato niente."] + nota_finiti)
        if any(x in testo for x in INTERROTTA):
            return ("La sessione si è interrotta a metà", ["Lo stato della camera è incerto. Togli la batteria 10 secondi (torna stock), poi "
                                                          "rifai il giro."])
        righe = []
        if GUARDIA in testo:
            righe.append("Il kit non è partito: la sua lettura di controllo non lo permette (vedi i messaggi). Niente è stato mandato.")
        if any(x in testo for x in SECONDA_LIBRERIA):
            righe.append("La camera non ha eseguito la seconda libreria nella stessa connessione.")
        scritti = self._scritti(solo_ultimo=True)
        if scritti and g["scopo"] != "verifica":
            righe.append("In memoria c'è solo una parte di «%s»: %s. Togli la batteria 10 secondi (torna stock) prima di qualunque altra "
                         "cosa." % (c.titolo, ", ".join(scritti)))
            return ("Il giro si è fermato a metà", righe)
        if finiti:
            righe.append("«%s» non ha scritto niente." % c.titolo)
            righe += nota_finiti
            if c.argomenti and c.argomenti[0] in P.INDICATORI:
                righe.append("Senza l'indicatore lo schermo mostra il 3:2 centrato. Puoi registrare lo stesso: stacca il cavo, MOVIE, la voce del "
                             "menu del profilo.")
            return ("Si è fermato «%s»" % c.titolo, righe)
        righe.append("Niente è stato scritto nella camera.")
        return ("Il giro si è fermato prima di scrivere", righe)

    def _fine_giro(self):
        g = self.giro
        g["vivo"] = False
        self.proc, self.cmd_corrente = None, None
        self._risposte = None                            # la versione e YES valgono solo per questo giro
        self._password = None                            # e la password del Mac
        self.aggiorna_esiti()
        self._usb_quando = 0.0
        if g["fermo"]:
            return self._vai("fermo")
        if g["scopo"] == "verifica":
            f = None
            for e in reversed(g["esiti"]):
                if e["passo"] == self.profilo.verifica.argomenti[0]:
                    f = self._fatti_di(e["cartella"])
                    break
            return self._vai("verifica_esito", verifica=P.verifica(self.profilo, f))
        self._vai("fatto")

    def _fatti_di(self, nome):
        for kt in self.k.kits():
            for folder, man in kit.sessioni(kt):
                if folder.name == nome:
                    return kit.fatti(man)
        return None

    # ------------------------------------------------------------ interrompere e chiudere

    def puo_interrompere(self):
        """Solo mentre il kit sembra aspettare una risposta che l'app non conosce: mai durante un passo."""
        return self.kit_vivo() and self.attesa == "sconosciuta"

    def interrompi(self):
        self.tick_processo()
        if not self.puo_interrompere():
            raise RuntimeError("ora non si può interrompere: un passo è in corso")
        self.proc.termina()
        self._log("[app] interrotto dall'utente mentre il kit aspettava una risposta")

    def richiesta_chiusura(self):
        """'libera' se si può chiudere subito, 'aspetta' se il kit aspetta una risposta (si può interrompere), 'passo' se un passo è
        in corso (si chiude appena finisce)."""
        if not self.kit_vivo() and not (self.giro and self.giro.get("vivo")):
            return "libera"
        return "aspetta" if self.puo_interrompere() else "passo"

    # ------------------------------------------------------------ la prova a vuoto (kit veri, niente alla camera)

    def comandi_a_vuoto(self):
        """I --dry-run di ogni comando dei profili e i --selftest delle letture, con i kit VERI (lista di (titolo, cmd, cartella))."""
        out = []
        visti = set()
        for p in self.profili():
            if not self.k.ha(p.kit):
                continue
            tutte = P.opzioni_del_kit()                  # con le opzioni e i loro ritorni
            for c in (P.giro(p, indicatore=bool(p.indicatore), espelli=True) + P.ritorno(p, p.indicatore, tutte) + (p.verifica,)
                      + tuple(P.OPZIONI[o].applica for o in tutte)):
                kt = self.k.kit(c.kit)
                chiave = (c.kit, c.quale, c.argomenti)
                if chiave in visti:
                    continue
                visti.add(chiave)
                if c.quale == "lettura":
                    out.append((c.titolo, kit.cmd_selftest(c.argomenti[0], kt), str(kt.windows)))
                else:
                    out.append((c.titolo, kit.cmd_dry_run(c.kit, c.quale, c.argomenti, kt), str(kt.windows)))
        return out

    # ------------------------------------------------------------ la vista

    def _riga_usb(self):
        return TESTO_USB.get(self.usb, TESTO_USB["sconosciuto"])

    def _righe_ambiente(self):
        out = []
        if self.usb == "libusb_mancante":
            out.append((LIBUSB.get("linux" if self.piattaforma.startswith("linux") else self.piattaforma, LIBUSB["win32"]), "rosso"))
        lin = self.linux
        if self.linux_reale() and lin:
            if lin.get("camera") and lin.get("scrivibile") is False:
                out.append(("Linux: la camera non è scrivibile da questo utente. Manca la regola udev: lancia linux/installa-regola-udev.sh, "
                            "poi stacca e riattacca il cavo.", "rosso"))
            if lin.get("montate"):
                out.append(("Linux: la scheda della camera è montata (%s). Smontala prima del giro." % ", ".join(d for d, _ in lin["montate"]),
                            "arancio"))
        return out

    def _comandi_vista(self, cmds, stati=None):
        out = []
        for n, c in enumerate(cmds):
            st = (stati or ["in_attesa"] * len(cmds))[n]
            testo, colore = STATI_COMANDO[st]
            out.append({"titolo": c.titolo, "stato": testo, "colore": colore})
        return out

    def _scheda(self, p):
        attivo = self.k.ha(p.kit) and not p.problema
        motivo = None if self.k.ha(p.kit) else "il kit non ha il 5.7K"
        if p.problema:
            motivo = "spenta: " + p.problema
        return {"id": p.id, "titolo": p.titolo, "misure": p.misure, "formato": p.formato, "menu": p.voce.menu, "esce": p.voce.esce,
                "anche": [(v.menu, v.esce) for v in p.anche], "gruppo": p.gruppo, "attivo": attivo, "motivo": motivo,
                "da_provare": p.da_provare, "sezione": (("fasce57" if p.kit == "57" else "fasce38") if p.banda else p.gruppo)}

    def vista(self):
        v = {"schermata": self.schermata, "usb": self._riga_usb(),
             "ambiente": self._righe_ambiente(), "azioni": [], "righe": [], "esiti": [], "comandi": [], "campi": [],
             "grande": None, "sottotitolo": None, "avvisi": (), "spunte": [], "opzioni": [], "profili": [], "formati": [], "passi": [],
             "altre": [], "altre_titolo": None,
             "piede": "Per tornare a stock: batteria fuori 10 secondi."}
        getattr(self, "_vista_" + self.schermata)(v)
        return v

    def _vista_inizio(self, v):
        v["titolo"] = "Cosa giri oggi?"
        v["sottotitolo"] = "Scegli base e rapporto, poi «Applica»: l'app ti dice cosa mettere in camera e carica il pacchetto in una connessione."
        s, p = self.scelta, self.profilo_scelto()
        rapporti = P.rapporti(s["base"])
        voce, anche = p.voce, p.anche
        attivo = self.k.ha(p.kit) and not p.problema
        riga = [p.misure, p.formato]              # niente «provata» / «da provare» nell'app
        v["scelta"] = {
            "menu": [("base", "Base", [(k, "%s (%d)" % (k, n), True) for k, n in P.BASI], s["base"]),
                     ("rapporto", "Rapporto", rapporti, s["rapporto"]),
                     ("qualita", "Qualità", [(k, e, True) for k, e in P.QUALITA], s.get("qualita", "best"))],
            "classic": s.get("qualita") == "classic",
            "riga": "  ·  ".join(riga), "da_provare": p.da_provare,
            "tabella": [(x.menu, x.esce) for x in (voce,) + anche],
            "peso": [(x.menu, P.peso(x, classic=s.get("qualita") == "classic")) for x in (voce,) + anche],
            "nota": "Il pacchetto carica: " + " ".join(P.pacchetto(p)) + (
                "; lo schermo (%s) a parte, dopo una clip buona" % " ".join(k for c in p.dopo_la_clip if c.scrive for k in c.passi)
                if p.dopo_la_clip else "") + (
                "  (la fascia va al posto dell'open gate 3.8K: il 30M resta quello della camera)" if p.banda and p.kit == "bench" else ""),
            "indicatore": (("Indicatore sullo schermo: %s (un minuto in più)" % P.NOTA_INDICATORE[p.indicatore], s["indicatore"])
                           if p.indicatore else None),
            "motivo": None if attivo else ("il kit non ha il 5.7K" if not self.k.ha(p.kit) else "spenta: " + p.problema),
            "anteprima": anteprima(p.misure, s["base"]),
        }
        v["prove"] = [{"id": q.id, "titolo": "%s  ·  %s" % (q.titolo, q.base), "spiegazione": q.banda.get("spiegazione"),
                       "attivo": self.k.ha(q.kit) and not q.problema, "da_provare": q.da_provare,
                       "motivo": ("spenta: " + q.problema) if q.problema else None} for q in P.prove()]
        v["avvisi"] = P.avvisi(self.opzioni_applicate())
        v["avvisi_riga"] = True
        st = self.stato_salvato()
        if st:
            v["righe"].append(("Ultimo giro salvato: %s, %s. Se da allora hai tolto la batteria, la camera è di nuovo stock."
                               % (st["testo"], st["ora"]), "neutro"))
        v["azioni"] = [("applica", "Applica", attivo), ("verifica", "Verifica", True), ("ritorno", "Torna a UHD", True)]
        v["azioni"] += self._azione_smonta()
        su = self.opzioni_applicate()
        v["opzionali"] = [{"id": o, "testo": P.OPZIONI[o].testo, "nota": P.OPZIONI[o].quando, "su": o in su,
                           "azioni": [("opzione:%s:applica" % o, "Applica", True), ("opzione:%s:togli" % o, "Togli", True)]}
                          for o in P.opzioni_del_kit()]

    def _vista_prima(self, v):
        p = self.profilo
        v["titolo"] = p.titolo
        v["sottotitolo"] = "%s  ·  %s  ·  menu %s = %s" % (p.misure, p.formato, p.voce.menu, p.voce.esce)
        v["spunte"] = [(i, t, self.dati["spunte"].get(i, False)) for i, t in p.prima]
        op = self.dati["opzioni"]
        v["righe"].append((P.descrivi_sessioni(P.giro(p, indicatore=bool(op.get("indicatore")), espelli=False)), "neutro"))
        if p.indicatore and op.get("indicatore"):          # scelto nella schermata iniziale
            v["righe"].append(("Con l'indicatore sullo schermo: %s." % P.NOTA_INDICATORE[p.indicatore], "neutro"))
        if self.mac():
            v["righe"].append((ESPELLI_MAC, "neutro"))
        else:
            v["opzioni"].append(("espelli", "Espelli la camera dal PC alla fine (così passi in MOVIE senza staccare il cavo)",
                                 bool(op.get("espelli")), "mai provata in camera: va provata"))
        v["avvisi"] = P.AVVISI[:1]
        v["campi"] = list(CAMPI_GIRO)
        pronta = self.usb == "disco" and not self._blocco_linux()
        v["azioni"] = [("avvia", "Avvia il giro", pronta and all(self.dati["spunte"].values())),
                       ("indietro", "Indietro", True)] + self._azione_smonta()
        if self.usb != "disco":
            v["righe"].append(("Collega la camera (in STILL, Mass Storage): il bottone si accende quando l'app la vede.", "arancio"))

    def _vista_conferma(self, v):
        p = self.profilo
        if self.dati.get("scopo") == "opzione":
            return self._vista_conferma_opzione(v)
        ritorno = self.dati.get("scopo") == "ritorno"
        schermo = self.dati.get("scopo") == "schermo"
        v["titolo"] = ("Torna a UHD: " if ritorno else "Lo schermo della fascia: " if schermo else "Conferma: ") + p.titolo
        v["sottotitolo"] = ("Camera in STILL, cavo collegato. Il ritorno scrive nella memoria della camera, senza togliere la batteria."
                            if ritorno else "La clip è buona: torna in STILL e ricollega il cavo, nella stessa accensione (non spegnere). "
                                            "Lo schermo mostra la fascia e sposta le cornici AF dentro." if schermo else
                            "Il giro scrive nella memoria della camera (non nel firmware, non nelle impostazioni). "
                            "Tieni la camera accesa finché l'app non dice che ha finito.")
        v["comandi"] = self._comandi_vista(self.dati["comandi"])
        v["righe"].append((P.descrivi_sessioni(self.dati["comandi"]), "neutro"))
        v["campi"] = list(CAMPI_GIRO)
        if ritorno:
            v["altre_titolo"] = "Il ritorno di un altro profilo (se l'ultimo giro scritto non è questo)"
            v["altre"] = [("ritorno:" + q.id, q.titolo if q.banda else q.gruppo, self.k.ha(q.kit))
                          for q in P.obiettivi_verifica(self.profili()) if q.ritorno != p.ritorno]
        if ritorno and self.dati.get("opzioni_su"):
            v["righe"].append(("Rimette anche quello che le opzioni applicate hanno cambiato: %s."
                               % ", ".join(P.OPZIONI[o].ritorno.titolo.lower() for o in self.dati["opzioni_su"]), "neutro"))
        if ritorno and self.dati.get("indicatore"):
            v["righe"].append(("Prima toglie l'indicatore dallo schermo: con l'indicatore acceso il ritorno si fermerebbe.", "neutro"))
        if ritorno:
            v["righe"].append(("Se la camera è già stock (batteria tolta da allora) ogni passo dice «niente da fare»: va bene.", "neutro"))
        if any(c.quale == "espelli" for c in self.dati["comandi"]):
            v["righe"].append((ESPELLI_NON_PROVATA, "arancio"))
        pronta = self.usb == "disco" and not self._blocco_linux()
        v["azioni"] = [("avvia", "Avvia il ritorno" if ritorno else "Applica lo schermo" if schermo else "Avvia il giro", pronta),
                       ("indietro", "Indietro", True)] + self._azione_smonta()
        if self.usb != "disco":
            v["righe"].append(("Collega la camera (in STILL, Mass Storage): il bottone si accende quando l'app la vede.", "arancio"))

    def _vista_conferma_opzione(self, v):
        o, verso = self.dati["opzione"], self.dati["verso"]
        c = self.dati["comandi"][0]
        v["titolo"] = "Opzionale: " + c.titolo
        v["sottotitolo"] = ("Camera in STILL, cavo collegato. Scrive nella memoria della camera (non nel firmware, non nelle impostazioni). "
                            "Non tocca il pacchetto: è a parte, a tuo rischio.")
        v["comandi"] = self._comandi_vista(self.dati["comandi"])
        v["righe"].append((P.descrivi_sessioni(self.dati["comandi"]), "neutro"))
        if verso == "applica" and P.OPZIONI[o].quando:
            v["righe"].append((P.OPZIONI[o].quando, "neutro"))
        if verso == "togli":
            v["righe"].append(("Se non è applicato (o la batteria è stata tolta) il kit dice «niente da fare»: va bene.", "neutro"))
        v["campi"] = list(CAMPI_GIRO)
        pronta = self.usb == "disco" and not self._blocco_linux()
        v["azioni"] = [("avvia", "Applica" if verso == "applica" else "Togli", pronta), ("indietro", "Indietro", True)] + self._azione_smonta()
        if self.usb != "disco":
            v["righe"].append(("Collega la camera (in STILL, Mass Storage): il bottone si accende quando l'app la vede.", "arancio"))

    def _vista_giro(self, v):
        g = self.giro
        v["titolo"] = ("In corso: " + g["comandi"][0].titolo if g["scopo"] == "opzione" else
                       {"giro": "In corso: ", "ritorno": "Ritorno in corso: ", "verifica": "Verifica in corso: ",
                        "schermo": "Schermo in corso: "}[g["scopo"]] + self.profilo.titolo)
        v["sottotitolo"] = "Non staccare il cavo e non spegnere la camera."
        v["comandi"] = self._comandi_vista(g["comandi"], g["stati"])
        v["esiti"] = g["esiti"]
        if g.get("aspetta_disco"):
            v["righe"].append(("Aspetto che la camera torni disco (pochi secondi dopo ogni sessione)...", "neutro"))
        if self.attesa == "sconosciuta":
            v["righe"].append(("Il kit sembra aspettare una risposta che l'app non conosce (guarda i messaggi): l'app non risponde. Se "
                               "interrompi, il kit si ferma lì: se stava davvero aspettando non ha mandato niente; se invece stava ancora "
                               "lavorando, il passo in corso può restare a metà (batteria fuori 10 secondi).", "arancio"))
            v["azioni"] = [("interrompi", "Interrompi", True)]

    def _vista_fatto(self, v):
        g, p = self.giro, self.profilo
        v["comandi"] = self._comandi_vista(g["comandi"], g["stati"])
        v["esiti"] = g["esiti"]
        if g["scopo"] == "opzione":
            v["titolo"] = g["comandi"][0].titolo + ": fatto"
            v["grande"] = ("FATTO", "verde")
            v["passi"] = ["Il resto della camera non cambia: il pacchetto si applica (o resta) come prima.",
                          "Lo toglie «Togli» nella sezione «Opzionali», «Torna a UHD» o la batteria fuori 10 secondi."]
            v["avvisi"] = P.avvisi(self.opzioni_applicate())
            v["azioni"] = [("inizio", "Inizio", True)]
            return
        if g["scopo"] == "ritorno":
            v["titolo"] = "Di nuovo UHD"
            v["grande"] = ("CAMERA STOCK", "verde")
            v["passi"] = ["Stacca il cavo, passa in MOVIE: la camera registra come di fabbrica (UHD 16:9).",
                          "Se vuoi esserne sicuro: «Verifica»."]
        else:
            con_ind = any(c.quale == "apply" and c.argomenti[0] in P.INDICATORI for c in g["comandi"])
            espulsa = any(c.quale == "espelli" for c in g["comandi"]) and "espelli_no" not in g["note"]
            v["titolo"] = p.titolo + (": schermo fatto" if g["scopo"] == "schermo" else ": fatto")
            v["grande"] = ("APPLICATO", "verde")
            v["sottotitolo"] = "Tutti i comandi sono finiti bene. La verifica (dump) non è stata fatta: si guarda lo schermo."
            prima_la_clip = g["scopo"] == "giro" and bool(p.dopo_la_clip)
            movie = ("Passa in MOVIE: la camera è stata espulsa dal PC, il cavo può restare attaccato (se la camera mostra ancora la "
                     "schermata USB, stacca il cavo)." if espulsa else "Stacca il cavo, poi passa in MOVIE. Non riattaccarlo.")
            v["passi"] = [
                movie,
                "Menu: %s = %s." % (p.voce.menu, p.voce.esce),
                "Gira una clip breve e guardala sul computer: %s, senza righe nere, colori e cadenza giusti. Lo schermo della camera "
                "non mostra ancora la fascia: è il passo dopo." % p.misure,
                "Se la clip è buona: torna in STILL, ricollega il cavo e premi «La clip è buona: applica lo schermo» (stessa accensione). "
                "Al primo segno strano (righe, colori, nero, stop, riavvio): batteria fuori 10 secondi, e la fascia si ferma lì.",
            ] if prima_la_clip else [
                "Passa in MOVIE" + (" (col cavo attaccato, se la camera lo permette; altrimenti stacca prima il cavo)." if espulsa else
                                    ": stacca prima il cavo, poi MOVIE. Non riattaccarlo."),
                "Menu: %s = %s." % (p.voce.menu, p.voce.esce),
                "Guarda lo schermo: %s." % (P.SCHERMO_INDICATORE[p.indicatore] if con_ind else p.schermo),
                "REC. Se non è attivo, o vedi righe o colori strani: batteria fuori 10 secondi e «Verifica».",
            ]
            if "misto" in g["note"]:
                v["righe"].append(("La camera aveva solo una parte dello stato (dopo l'interruttore o il risparmio energetico): il giro l'ha "
                                   "completata.", "arancio"))
            if "espelli_no" in g["note"]:
                v["righe"].append(("L'espulsione non è riuscita: stacca il cavo prima di passare in MOVIE.", "arancio"))
            v["righe"].append((P.COSA_LA_CANCELLA, "neutro"))
        v["avvisi"] = P.avvisi(self.opzioni_applicate())
        v["azioni"] = ([("schermo_fascia", "La clip è buona: applica lo schermo", True)]
                       if g["scopo"] == "giro" and p is not None and p.dopo_la_clip else []) + [
            ("inizio", "Inizio", True), ("verifica", "Verifica", True)] + ([] if g["scopo"] == "ritorno" else [("ritorno", "Torna a UHD", True)])

    def _vista_fermo(self, v):
        g = self.giro
        titolo, righe = g["fermo"]
        v["titolo"] = titolo
        v["grande"] = ("FERMATO", "rosso")
        v["righe"] = [(r, "neutro") for r in righe]
        v["comandi"] = self._comandi_vista(g["comandi"], g["stati"])
        v["esiti"] = g["esiti"]
        v["azioni"] = [("inizio", "Inizio", True), ("verifica", "Verifica", True), ("ritorno", "Torna a UHD", True)]

    def _vista_verifica(self, v):
        p = self.profilo
        v["titolo"] = "Verifica: " + p.titolo
        v["sottotitolo"] = "Una lettura in MOVIE, di sola lettura: dice se sensore e file sono davvero quelli del profilo."
        altri = [("verifica:" + q.id, q.titolo if q.banda else q.gruppo, self.k.ha(q.verifica.kit))
                 for q in P.obiettivi_verifica(self.profili()) if (q.verifica, q.tipo_verifica, q.id if q.banda else None)
                 != (p.verifica, p.tipo_verifica, p.id if p.banda else None)]
        if self.dati.get("fase") == "istruzioni":
            v["passi"] = ["Stacca il cavo.", "Passa in MOVIE (il File Format resta quello di prima).",
                          "Scrivi la versione qui sotto e premi «Avvia», poi riattacca il cavo, sempre in MOVIE."]
            v["campi"] = [("firmware", "Versione del firmware nel menu della camera", "")]
            v["azioni"] = [("avvia", "Avvia", True), ("inizio", "Indietro", True)] + self._azione_smonta()
            v["altre_titolo"], v["altre"] = "La verifica di un altro profilo", altri
        else:
            fatto = self.dati.get("staccato")
            v["passi"] = ["Stacca il cavo." + ("  (fatto)" if fatto else ""), "MOVIE, poi riattacca il cavo."]
            v["righe"].append(("Aspetto che la camera torni collegata..." if fatto else "Aspetto che il cavo venga staccato...", "neutro"))
            blocco = self._blocco_linux()
            if blocco:
                v["righe"].append(("Linux: prima %s." % ("la regola udev" if blocco == "udev" else "smonta la scheda"), "arancio"))
            v["azioni"] = [("annulla", "Annulla", True)] + self._azione_smonta()

    def _vista_verifica_esito(self, v):
        ver = self.dati["verifica"]
        v["titolo"] = "Verifica: " + self.profilo.titolo
        col = {P.ATTIVO: "verde", P.NON_CONFRONTATO: "arancio", P.MANCANTE: "arancio"}.get(ver.esito, "rosso")
        v["grande"] = (ver.titolo, col)
        v["righe"] = [(r, "neutro") for r in ver.righe]
        v["esiti"] = self.giro["esiti"]
        if ver.esito == P.ATTIVO:
            v["passi"] = ["Stacca il cavo e registra: menu %s = %s." % (self.profilo.voce.menu, self.profilo.voce.esce)]
        v["avvisi"] = P.avvisi(self.opzioni_applicate())[1:2]
        v["azioni"] = [("inizio", "Inizio", True), ("verifica", "Rifai la verifica", True)]
