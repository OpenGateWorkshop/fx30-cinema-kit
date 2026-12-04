"""FX30: «Espelli» dal PC senza Windows: la camera esce dalla schermata USB e passa in MOVIE senza staccare il cavo.

  python fx30_espelli.py [--poi-dump] [--dry-run | --selftest]
  python fx30_espelli.py --solo          (l'app: solo l'espulsione, senza domande e senza la prova da un minuto)

Windows non offre «Espelli» per la camera, perché Zadig ha dato lo 054C:0E0E al driver libusb-win32. Questo comando lo fa via libusb sul
disco Mass Storage, con lo stesso trasporto bulk-only (PMCA-RE MscBbbDriver) che il kit usa già per l'INQUIRY prima del passaggio al modo
servizio:
  TEST UNIT READY (00 00 00 00 00 00)       PMCA-RE MscDevice.reset(), come oggi
  INQUIRY (12 00 00 00 nn 00), due volte    la camera deve dire Sony e un modello noto, come oggi (isSonyMscCamera)
  START STOP UNIT (1B 00 00 00 02 00)       LoEj 1, Start 0: «il computer ha lasciato il supporto»
Se la camera risponde a uno di questi con un errore (CSW con stato diverso da 0), PMCA-RE chiede da sé il motivo con REQUEST SENSE
(03 00 00 00 12 00, 18 byte in lettura), come fa già oggi in connect(): è una lettura, e il log lo segna (auto_request_sense).
Nient'altro: niente modo servizio, niente librerie, niente letture o scritture della scheda, niente comandi Sony. La guardia
(ct1_common.GuardedMscDriver) rifiuta ogni altro comando SCSI prima di mandarlo. Si rivolge solo allo 054C:0E0E (la FX30 in Mass Storage),
e solo se è l'unico disco Sony e non c'è un dispositivo in modo servizio. Non scrive la memoria della camera, le sue impostazioni o la scheda.

Poi la prova da un minuto: esce la camera dalla schermata USB? Si può passare in MOVIE col cavo attaccato?
Torna da sola in collegamento USB? Il comando registra risposte e stati USB (letti in questo processo, i tempi dall'espulsione).
Con --poi-dump fa il dump di sola lettura senza staccare il cavo, ma solo se la camera è tornata in collegamento USB da sola (si è
ri-presentata sul bus, o mostra di nuovo la schermata USB): una sessione di servizio parte solo dallo stato di oggi. Dopo il dump la
espelle di nuovo, così torna utilizzabile. Tutto finisce in una cartella CT6_..._espelli di camera_private.

--solo (per l'app): solo i tre comandi qui sopra e cinque secondi di stati USB, nessuna domanda e nessun dump; la cartella
CT6_..._espelli ha l'esito (results.espelli.eject_ok). La prova da un minuto (le domande, il dump col cavo) resta quella del launcher.

macOS: non serve ([S] «Espelli» del Finder dovrebbe fare lo stesso: non provato). Linux: prima `udisksctl unmount`, poi questo comando
(o `eject /dev/sdX`); NON `udisksctl power-off`, che spegne la porta (la camera non torna disco senza staccare il cavo).
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "CT1_usb_first_contact"))
sys.path.insert(0, str(HERE))
import ct1_common as c  # noqa: E402
import fx30_apply as A  # noqa: E402

say = A.say
FIRMWARE = A.FIRMWARE
FX30_MSC = (0x054C, 0x0E0E)
DRY_RUN = [
    "To the camera's mass-storage device 054C:0E0E only (bulk-only transport, as PMCA-RE's MscDevice sends it):",
    "  SCSI 00 00 00 00 00 00  (TEST UNIT READY)",
    "  SCSI 12 00 00 00 05 00  (INQUIRY, 5 bytes), then 12 00 00 00 nn 00 (INQUIRY, the whole standard data)",
    "  SCSI 1b 00 00 00 02 00  (START STOP UNIT: LoEj 1, Start 0 = eject)",
    "  (after an error status only: SCSI 03 00 00 00 12 00, REQUEST SENSE, sent by PMCA-RE itself, as connect() does today)",
    "Nothing else. No vendor request, no service mode, no library, nothing written to the camera's memory, settings or card.",
]


# ------------------------------------------------------------ USB

def libusb_devices():
    c.use_pmca()
    import ct1_stage2_service as service
    return service.libusb_devices()


def open_msc(session):
    """La FX30 in Mass Storage (054C:0E0E), unico disco Sony e nessun dispositivo di servizio: (driver PMCA, id USB). Il banco lo sostituisce."""
    if sys.platform == "darwin":
        raise c.StopTest("su macOS usa «Espelli» del Finder (non provato). Non è stata mandata l'espulsione")
    msc, senser = libusb_devices()
    if senser:
        raise c.StopTest("la camera è ancora nel modo servizio (054C:0336): non è stata mandata l'espulsione")
    if len(msc) != 1:
        raise c.StopTest("libusb vede %d dischi Sony: ne serve esattamente uno. Non è stata mandata l'espulsione" % len(msc))
    if (msc[0].idVendor, msc[0].idProduct) != FX30_MSC:
        raise c.StopTest("il disco Sony è %04x:%04x, non la FX30 in Mass Storage (054c:0e0e). Non è stata mandata l'espulsione"
                         % (msc[0].idVendor, msc[0].idProduct))
    from pmca.usb.driver.generic import libusb
    try:
        return libusb.MscContext().openDevice(msc[0]), "%04x:%04x" % FX30_MSC
    except Exception as exc:
        raise c.StopTest("il disco non si apre con libusb (%s: %s). Non è stata mandata l'espulsione" % (type(exc).__name__, exc))


def fast_state():
    """Come fx30_apply.usb_state, ma letto in questo processo (pochi millisecondi invece del lister in un sottoprocesso)."""
    try:
        msc, senser = libusb_devices()
    except Exception:
        return "other"
    return "service" if senser else "drive" if len(msc) == 1 else "other"


OPEN = open_msc                                    # il banco ci mette una camera finta
STATE = None                                       # None: fast_state; il banco ci mette il suo
CLOCK = time.monotonic
SLEEP = time.sleep


def usb_state():
    return (STATE or fast_state)()


def eject(session, label="eject"):
    """TEST UNIT READY, INQUIRY (deve essere la camera Sony), START STOP UNIT con LoEj. Ritorna i fatti: eject_ok True (accettata),
    False (rifiutata: sense), None (nessuna risposta: la camera ha forse lasciato il bus). StopTest se non è stata mandata."""
    from pmca.usb import MscDevice
    from pmca.usb.sony import isSonyMscCamera
    inner, usb_id = OPEN(session)
    g = c.GuardedMscDriver(inner, session)
    try:
        dev = MscDevice(g)                         # reset(): TEST UNIT READY (e su Linux il distacco di usb-storage, come oggi)
        info = dev.getDeviceInfo()
    except c.GuardRefusal:
        raise
    except Exception as exc:
        raise c.StopTest("il disco non ha risposto all'INQUIRY (%s: %s). Non è stata mandata l'espulsione" % (type(exc).__name__, exc))
    out = {"usb_id": usb_id, "inquiry": {"manufacturer": info.manufacturer, "model": info.model}}
    session.results.setdefault("espelli", {})[label] = out
    say("%s %s è una camera in Mass Storage (%s)" % (info.manufacturer, info.model, usb_id))
    if not isSonyMscCamera(info):
        raise c.StopTest("il disco non si presenta come una camera Sony (%s %s). Non è stata mandata l'espulsione" % (info.manufacturer, info.model))
    out["t"] = CLOCK()
    try:
        sense = g.sendCommand(c.SCSI_EJECT)
    except c.GuardRefusal:
        raise
    except Exception as exc:                       # la camera può lasciare il bus prima del CSW
        out.update(eject_ok=None, eject_error="%s: %s" % (type(exc).__name__, exc))
        say("Espulsione mandata, nessuna risposta (%s): la camera ha forse lasciato il bus." % out["eject_error"])
        return out
    csw_error = g.last_auto_request_sense            # il CSW aveva uno stato d'errore, anche se REQUEST SENSE ha detto NO SENSE
    out.update(eject_sense=list(sense), csw_error=csw_error, eject_ok=tuple(sense) == (0, 0, 0) and not csw_error)
    say("Espulsione (START STOP UNIT, LoEj 1): %s" % ("accettata" if out["eject_ok"] else "rifiutata, sense %s%s"
                                                       % (list(sense), " (stato d'errore nel CSW)" if csw_error else "")))
    return out


def watch(session, seconds, label, t_ref, until=None):
    """Lo stato USB ogni mezzo secondo per al più `seconds` secondi (o finché until(stato) è vero). Tempi dall'espulsione (t_ref)."""
    t0, last, changes = CLOCK(), None, []
    while True:
        st = usb_state()
        if st != last:
            changes.append({"t": round(CLOCK() - t_ref, 1), "state": st})
            say("  %5.1f s dall'espulsione  %s" % (CLOCK() - t_ref, {"drive": "disco (054C:0E0E)", "service": "modo servizio (054C:0336)",
                                                                     "other": "non c'è"}.get(st, st)))
            last = st
        if (until and until(st)) or CLOCK() - t0 >= seconds:
            break
        SLEEP(0.5)
    session.results.setdefault("usb_timeline", {})[label] = changes
    return last, changes


def ask(prompt):
    try:
        return input(prompt).strip().lower()
    except EOFError:
        return ""


def wait_drive_quietly(seconds):
    t0 = CLOCK()
    while usb_state() != "drive":
        if CLOCK() - t0 >= seconds:
            return False
        SLEEP(0.5)
    return True


def proven():
    """Una prova precedente (in questa camera_private) ha fatto il dump col cavo attaccato dopo l'espulsione: la cartella CT6_..._espelli."""
    for folder, man in A.sessions():
        esp = (man.get("results") or {}).get("espelli") or {}
        if esp.get("dump_ok"):
            return folder.name
    return None


# ------------------------------------------------------------ il giro: espulsione, MOVIE col cavo, dump

def giro(poi_dump=False, chi="espelli", firmware=None, dopo_apply=False):
    """Espulsione e prova da un minuto. Ritorna i fatti (dict): eject_ok, risposte, tempi, dump_tried, dump_ok. Con dopo_apply il dump col cavo
    parte solo se una prova precedente l'ha già fatto (proven()); altrimenti chi chiama fa la lettura come oggi."""
    if not wait_drive_quietly(30):                 # appena dopo una sessione la camera torna disco in circa 4 s
        say("La camera non è di nuovo disco (054C:0E0E) dopo 30 secondi: l'espulsione non è stata mandata.")
        return {}
    facts = {}
    with c.Session(chi, test="CT6") as session:
        session.results.update(which=chi, what="espulsione SCSI e prova MOVIE col cavo attaccato")
        c.print_pnp(session, "before the eject")
        say(">>> Prima dell'espulsione: col cavo attaccato, prova a passare in MOVIE (il kit dell'autore, senza lettura di chiusura, chiede")
        say("    MOVIE prima di staccare il cavo: forse la camera lo permette già).")
        facts["movie_before_eject"] = ask("    s = ci sono riuscito, n = la camera non lo permette. Se ci sei riuscito rimetti STILL, poi rispondi: ")
        first = eject(session)
        facts.update(eject_ok=first.get("eject_ok"), eject_error=first.get("eject_error"))
        t_ref = first["t"]
        say()
        say("Come si presenta la camera sull'USB nei 5 secondi dopo l'espulsione:")
        _, tl1 = watch(session, 5, "after the eject", t_ref)
        say()
        say(">>> Guarda la camera SENZA staccare il cavo. È uscita dalla schermata USB (si vede di nuovo l'immagine)?")
        facts["screen_left_usb"] = ask("    s = sì, n = no: ")
        facts["t_screen_answer"] = round(CLOCK() - t_ref, 1)
        say(">>> Passa in MOVIE (tasto MODE, Movie, centro della ghiera), sempre col cavo attaccato. Il File Format resta quello scelto prima.")
        if dopo_apply:
            say("    Guarda lo schermo posteriore per 5 secondi: con S16 l'immagine 3:2 intera, con bande nere sottili sopra e sotto.")
        facts["movie_with_cable"] = ask("    s = ci sono riuscito, n = la camera non lo permette: ")
        facts["t_movie_answer"] = round(CLOCK() - t_ref, 1)
        say()
        say("Come si presenta la camera sull'USB dopo il passaggio (fino a 120 s, si ferma appena è di nuovo disco):")
        state, tl2 = watch(session, 120, "after MOVIE", t_ref, until=lambda st: st == "drive")
        facts["drive_again"] = state == "drive"
        facts["t_drive_again"] = tl2[-1]["t"] if facts["drive_again"] else None
        facts["reenumerated"] = any(x["state"] != "drive" for x in tl1 + tl2)      # ha lasciato il bus ed è tornata
        if facts["drive_again"] and not facts["reenumerated"]:
            facts["usb_screen_again"] = ask(">>> La camera mostra di nuovo la schermata USB (collegamento al computer)? s = sì, n = no: ")
        back = facts["drive_again"] and (facts["reenumerated"] or facts.get("usb_screen_again", "").startswith("s"))
        facts["dump_allowed"] = bool(facts.get("eject_ok") and facts["movie_with_cable"].startswith("s") and back)
        session.results["espelli"].update(facts)
        if poi_dump and facts["dump_allowed"] and (not dopo_apply or proven()):
            facts["dump_tried"] = True
            f = dump_with_cable(firmware)
            facts["dump_ok"] = bool(f)
            session.results["espelli"].update(facts)          # le risposte restano anche se la seconda espulsione si ferma
            if f:
                say()
                say("Di nuovo «Espelli», così la camera esce dalla schermata USB e si può registrare col cavo attaccato:")
                facts["second_eject_ok"] = None
                if wait_drive_quietly(30):
                    try:
                        facts["second_eject_ok"] = eject(session, "eject after the dump").get("eject_ok")
                    except c.StopTest as exc:
                        say("La seconda espulsione non è partita (%s)." % exc)
        session.results["espelli"].update(facts)
        c.print_pnp(session, "at the end")
        facts["folder"] = str(session.dir) if session.dir else None
    say()
    if "eject_ok" not in facts:
        say("L'espulsione non è stata mandata (vedi sopra).")
        return facts
    say("Risposte: espulsione %s; schermata USB lasciata: %s; MOVIE col cavo attaccato: %s; di nuovo disco: %s%s; tornata da sola in"
        " collegamento USB: %s." % ({True: "accettata", False: "rifiutata", None: "senza risposta"}[facts["eject_ok"]],
                                     facts.get("screen_left_usb") or "?", facts.get("movie_with_cable") or "?",
                                     "sì" if facts.get("drive_again") else "NO",
                                     " (%s s dall'espulsione)" % facts["t_drive_again"] if facts.get("drive_again") else "",
                                     "sì" if facts.get("reenumerated") or facts.get("usb_screen_again", "").startswith("s") else "no"))
    if not poi_dump:
        pass
    elif not facts.get("movie_with_cable", "").startswith("s"):
        say("La camera non è passata in MOVIE col cavo attaccato: il dump col cavo non parte (in STILL non leggerebbe il sensore).")
    elif not facts["dump_allowed"]:
        say("La camera non è tornata da sola in collegamento USB (o l'espulsione non è stata accettata): il dump col cavo non parte.")
        say("Per la lettura il cavo va staccato e riattaccato. È comunque un risultato utile della prova.")
    elif dopo_apply and not facts.get("dump_tried"):
        say("Il dump col cavo attaccato non è ancora stato provato con prova_una_connessione + espelli_camera: dopo un apply si fa come oggi.")
    elif facts.get("dump_ok") and facts.get("second_eject_ok"):
        say("Dump col cavo attaccato riuscito, e la camera è di nuovo libera: puoi registrare senza staccare il cavo.")
    elif facts.get("dump_ok"):
        say(">>> Dump riuscito, ma la seconda espulsione no: la camera è di nuovo nella schermata USB. Stacca il cavo prima di registrare.")
    return facts


def solo(chi="espelli"):
    """--solo: l'espulsione e basta, per l'app (nessuna domanda: su stdin non arriva niente). Aspetta che la camera sia di nuovo disco,
    manda TEST UNIT READY, INQUIRY e START STOP UNIT con LoEj, guarda l'USB per 5 secondi. Ritorna i fatti (eject_ok, eject_error,
    left_bus, folder); {} se la camera non era disco."""
    if not wait_drive_quietly(30):                 # appena dopo una sessione la camera torna disco in circa 4 s
        say("La camera non è di nuovo disco (054C:0E0E) dopo 30 secondi: l'espulsione non è stata mandata.")
        return {}
    facts = {"solo": True}
    with c.Session(chi, test="CT6") as session:
        session.results.update(which=chi, what="espulsione SCSI (solo espelli, senza domande)")
        first = eject(session)
        facts.update(eject_ok=first.get("eject_ok"), eject_error=first.get("eject_error"))
        say()
        say("Come si presenta la camera sull'USB nei 5 secondi dopo l'espulsione:")
        _, tl = watch(session, 5, "after the eject", first["t"])
        facts["left_bus"] = any(x["state"] != "drive" for x in tl)
        session.results["espelli"].update(facts)
        facts["folder"] = str(session.dir) if session.dir else None
    say()
    say("Espulsione: %s." % {True: "accettata", False: "rifiutata", None: "senza risposta"}[facts["eject_ok"]])
    return facts


def dump_with_cable(firmware=None):
    """Il dump di sola lettura di sempre (fx30_run.py dump), col cavo rimasto attaccato. Ritorna il suo s3, o None."""
    say()
    say("Ora il dump di sola lettura, SENZA staccare il cavo (la camera in MOVIE).")
    shown = firmware or ask("Firmware version in the camera's menu: ")
    if shown != FIRMWARE:
        say("Non è %s: il dump non parte." % FIRMWARE)
        return None
    cmd = [sys.executable, "-I", "-B", str(A.RUNNER), "dump", "--go", "--firmware-shown", FIRMWARE]
    clear = A.last_result_sha()
    if clear:
        cmd += ["--clear-result", clear]
    t = CLOCK()
    rc = subprocess.run(cmd).returncode
    which, f = A.step_outcome()
    say()
    if rc or which != "dump" or not f:
        say("Il dump non è finito (codice %s): manda le cartelle più nuove di camera_private." % rc)
        return None
    say("Dump riuscito col cavo sempre attaccato (%.0f s per la sessione)." % (CLOCK() - t))
    report_dump(f)
    return f


def report_dump(f):
    """Le righe del dump di chiusura che contano (come fx30_apply.movie_session)."""
    decoded = (f or {}).get("decoded") or {}
    sn, sv = decoded.get("sensor_window"), decoded.get("sensor_vs_record") or {}
    if sn:
        say("Il SENSORE è programmato per %d righe dalla riga %d (%s)." % (sn["rows"], sn["window_row"], sn["state"]))
    if sv.get("agree") is True:
        say("Sensore e record memorizzati CONCORDANO (AGREE).")
    elif sv.get("agree") is False:
        say("!! SENSORE E RECORD NON CONCORDANO: %s / %s. Non registrare: manda la cartella." % (sv.get("sensor"), sv.get("record")))
    else:
        say("Sensore e record non confrontati: %s. La camera era in MOVIE?" % sv.get("why", "pagine non lette"))


# ------------------------------------------------------------ prove senza camera

class FakeMsc:
    """Un disco Mass Storage finto, a livello del driver PMCA (bulk-only): registra i CDB e risponde come la camera."""

    def __init__(self, model="DSC", eject_sense=(0, 0, 0), eject_raises=None):
        self.cdbs, self.model, self.eject_sense, self.resets, self.eject_raises = [], model, eject_sense, 0, eject_raises

    def getId(self):
        return FX30_MSC

    def reset(self):
        self.resets += 1

    def sendCommand(self, command, failOnError=False):
        self.cdbs.append(bytes(command))
        if bytes(command) == c.SCSI_EJECT and self.eject_raises:
            raise self.eject_raises
        return self.eject_sense if bytes(command) == c.SCSI_EJECT else (0, 0, 0)

    def sendReadCommand(self, command, size, failOnError=False):
        self.cdbs.append(bytes(command))
        data = bytes([0, 0x80, 0, 2, 31]) + bytes(3) + b"Sony    " + self.model.encode().ljust(16) + b"1.00"
        return (0, 0, 0), data[:size]

    def sendWriteCommand(self, command, data, failOnError=False):
        raise AssertionError("no write command may reach the device")


def selftest():
    """Il giro sulla camera finta: i CDB mandati, i rifiuti della guardia. Ritorna (passati, falliti)."""
    import contextlib
    import io
    good, bad = [], []

    def check(cond, text):
        (good if cond else bad).append(text)
    c.use_pmca()
    fake = FakeMsc()
    session = c.Session("simulated", write=False, test="CT6")
    keep = globals()["OPEN"]
    try:
        globals()["OPEN"] = lambda s: (fake, "054c:0e0e")
        with contextlib.redirect_stdout(io.StringIO()):
            out = eject(session)
        check(out["eject_ok"] and fake.cdbs[0] == c.SCSI_TEST_UNIT_READY and fake.cdbs[-1] == c.SCSI_EJECT
              and all(x[0] == 0x12 for x in fake.cdbs[1:-1]) and len(fake.cdbs) == 4,
              "espulsione: TEST UNIT READY, due INQUIRY, START STOP UNIT (1b 00 00 00 02 00), nient'altro")
        other = FakeMsc(model="USB Flash Disk")
        globals()["OPEN"] = lambda s: (other, "054c:0e0e")
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                eject(c.Session("simulated", write=False, test="CT6"))
            check(False, "un disco che non è una camera Sony: nessuna espulsione")
        except c.StopTest:
            check(c.SCSI_EJECT not in other.cdbs, "un disco che non è una camera Sony: nessuna espulsione")
    finally:
        globals()["OPEN"] = keep
    g = c.GuardedMscDriver(FakeMsc(), c.Session("simulated", write=False, test="CT6"))
    refused = 0
    tries = [("sendCommand", (bytes([0x1B, 0, 0, 0, 0x01, 0]),)),          # START (load) invece di eject
             ("sendCommand", (bytes([0x1B, 0, 0, 0, 0x03, 0]),)),          # load + start
             ("sendCommand", (bytes([0x35] + [0] * 9),)),                  # SYNCHRONIZE CACHE
             ("sendCommand", (bytes([0x7A] + [0] * 15),)),                 # il comando esteso Sony (MSC_OC_ExtCmd)
             ("sendReadCommand", (bytes([0x28] + [0] * 9), 512)),         # READ(10): la scheda
             ("sendReadCommand", (bytes([0x12, 1, 0x80, 0, 0xFF, 0]), 0xFF)),   # INQUIRY EVPD
             ("sendWriteCommand", (bytes([0x2A] + [0] * 9), b"x" * 512))]  # WRITE(10)
    for name, args in tries:
        try:
            getattr(g, name)(*args)
        except c.GuardRefusal:
            refused += 1
    check(refused == len(tries), "la guardia rifiuta %d comandi SCSI fuori elenco (load, sync, comando Sony, READ/WRITE della scheda, INQUIRY EVPD)"
          % len(tries))
    return good, bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--poi-dump", action="store_true", help="dopo la prova, il dump di sola lettura col cavo ancora attaccato (se la camera lo permette)")
    ap.add_argument("--dry-run", action="store_true", help="cosa manderebbe; niente va alla camera")
    ap.add_argument("--selftest", action="store_true", help="il giro su una camera finta; niente va alla camera")
    ap.add_argument("--solo", action="store_true", help="solo l'espulsione, senza domande e senza la prova da un minuto (l'app)")
    a = ap.parse_args()
    if a.solo and a.poi_dump:
        raise SystemExit("--solo e --poi-dump dicono cose opposte. Non è stato mandato niente.")
    if a.dry_run:
        say("\n".join(DRY_RUN))
        say("Then: the USB state every half second; with --poi-dump, if the camera came back to its USB screen by itself, the read-only")
        say("dump (fx30_run.py dump) with the cable still in, and the eject again.")
        say("Dry run only: nothing was sent to any device.")
        return
    if a.selftest:
        good, bad = selftest()
        for line in good:
            say("PASS  espelli: " + line)
        for line in bad:
            say("FAIL  espelli: " + line)
        if bad:
            raise SystemExit("STOP: il selftest non è passato. Non è stato mandato niente.")
        say("all checks passed; nothing was sent to any device")
        return
    good, bad = selftest()                          # anche il giorno vero, prima della camera
    if bad:
        raise SystemExit("STOP: il selftest non è passato (%s). Non è stato mandato niente." % "; ".join(bad))
    say("ESPELLI: tre comandi SCSI al disco della camera (TEST UNIT READY, INQUIRY, START STOP UNIT con LoEj). Nessun modo servizio,")
    say("nessuna libreria, niente scritto nella memoria della camera, nelle impostazioni o sulla scheda.")
    say("Prima: camera accesa, USB Connection Mode Mass Storage, cavo collegato. Se hai appena fatto una sessione, aspetta che sia di nuovo")
    say("disco (pochi secondi; lo script aspetta fino a 30 s).")
    try:
        if a.solo:
            solo()
            return
        giro(poi_dump=a.poi_dump)
    except KeyboardInterrupt:
        say()
        say("Interrotto. Nella memoria della camera questo comando non ha scritto nulla.")
        raise SystemExit(1)
    say()
    say("Manda la cartella più nuova di camera_private (CT6_..._espelli%s)." % (" e quella del dump, se c'è" if a.poi_dump else ""))


if __name__ == "__main__":
    main()
