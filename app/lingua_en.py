"""English texts of the app: Italian text -> English text (lingua.py uses them). Same placeholders, in the same order."""
EN = {
    # ---------------------------------------------------------------- macOS: sudo per process
    "Su Mac serve la password del tuo utente: prendere la camera al driver USB del Mac richiede i permessi di amministratore (sudo). Niente è stato mandato alla camera.":
        "On a Mac the app needs your user's password: taking the camera over from the Mac's USB driver needs admin rights (sudo). Nothing was sent to the camera.",
    "Password del Mac non accettata": "Mac password not accepted",
    "sudo non ha accettato la password: questo comando non ha mandato niente alla camera. Rifai il giro e scrivi la password del tuo utente del Mac.":
        "sudo did not accept the password: this command sent nothing to the camera. Run it again and type your Mac user's password.",
    "Password del Mac": "Mac password",
    "La password del tuo utente del Mac (per sudo: prendere la camera al driver USB del Mac). Serve solo per questo giro.":
        "Your Mac user's password (for sudo: taking the camera over from the Mac's USB driver). It is used for this run only.",
    # ---------------------------------------------------------------- the window
    "Cosa giri oggi?": "What are you shooting today?",
    "Scegli base e rapporto, poi «Applica»: l'app ti dice cosa mettere in camera e carica il pacchetto in una connessione.":
        "Pick base and ratio, then “Apply”: the app tells you what to set on the camera and loads the package in one connection.",
    "Base": "Base",
    "Rapporto": "Ratio",
    "Qualità": "Quality",
    "Open gate": "Open gate",
    "ANTEPRIMA": "PREVIEW",
    "MENU DELLA CAMERA  →  FILE": "CAMERA MENU  →  FILE",
    "PESO DEL FILE, UGUALE IN OGNI FORMATO": "FILE SIZE, SAME IN EVERY FORMAT",
    "scheda minima dal conto (classe V = MB/s garantiti in scrittura): da provare in camera":
        "minimum card from the arithmetic (V class = guaranteed write speed in MB/s): not yet tried on a camera",
    "scheda": "card",
    "ora": "h",
    "  ·  da provare in camera": "  ·  not yet tried on a camera",
    "  Da provare in camera.": "  Not yet tried on a camera.",
    "da provare in camera": "not yet tried on a camera",
    "open gate  ·  5.7K  ·  fasce cinema": "open gate  ·  5.7K  ·  cinema bands",
    "  -  PROVA SENZA CAMERA": "  -  TEST WITHOUT A CAMERA",
    "PROVA SENZA CAMERA  ·  camera finta: niente va alla FX30  ·  scenario «%s»  ·  l'app vera si apre con windows\\avvia_app.cmd":
        "TEST WITHOUT A CAMERA  ·  fake camera: nothing goes to the FX30  ·  scenario “%s”  ·  the real app opens with windows\\avvia_app.cmd",
    "Prova senza camera: scegli uno scenario (la camera finta riparte da stock)":
        "Test without a camera: pick a scenario (the fake camera starts from stock)",
    "Prove in camera": "Camera tests",
    "MESSAGGI DEL KIT": "KIT MESSAGES",
    "Prima del clic, in camera": "Before the click, on the camera",
    "Esiti letti dai report del kit": "Results read from the kit's reports",
    "Formati della lista (formati.json): verde = registrato in camera, ambra = da provare in camera":
        "Formats of the list (formati.json): green = recorded on a camera, amber = not yet tried on a camera",
    "Fasce cinema su 5.7K: il clic applica prima il 5.7K (stesso giro: 50M = 150 Mbit/s, 30M = 4:2:2 70 Mbit/s)":
        "Cinema bands on 5.7K: the click applies the 5.7K first (same run: 50M = 150 Mbit/s, 30M = 4:2:2 70 Mbit/s)",
    "stesso giro: ": "same run: ",
    "Non ora": "Not now",
    "Interrompere?": "Stop it?",
    "Chiudere?": "Close?",
    "Un passo è in corso: non si può interrompere adesso.": "A step is running: it cannot be stopped now.",
    "Il kit aspetta una tua risposta: chiudere lo ferma senza mandare niente. Chiudere?":
        "The kit is waiting for your answer: closing stops it without sending anything. Close?",
    "Il kit sta lavorando": "The kit is working",
    "Il kit sta lavorando con la camera. Non lo interrompo.\n\nSe confermi, la finestra si nasconde e l'app si chiude appena il kit finisce. Nascondere la finestra?":
        "The kit is working with the camera. I won't stop it.\n\nIf you confirm, the window hides and the app closes as soon as the kit finishes. Hide the window?",
    "Il kit sembra aspettare una risposta che l'app non conosce. Se stava davvero aspettando non ha mandato niente; se stava ancora lavorando, il passo in corso può restare a metà (batteria fuori 10 secondi).":
        "The kit seems to wait for an answer the app does not know. If it really was waiting, it sent nothing; if it was still working, the running step may stay half done (battery out for 10 seconds).",
    "\n\nInterrompere?": "\n\nStop it?",

    # ---------------------------------------------------------------- the engine (motore.py)
    "  (la fascia va al posto dell'open gate 3.8K: il 30M resta quello della camera)":
        "  (the band replaces the 3.8K open gate: 30M stays the camera's own)",
    " (col cavo attaccato, se la camera lo permette; altrimenti stacca prima il cavo).":
        " (with the cable in, if the camera allows it; otherwise unplug the cable first).",
    ": stacca prima il cavo, poi MOVIE. Non riattaccarlo.": ": unplug the cable first, then MOVIE. Don't plug it back in.",
    "; lo schermo (%s) a parte, dopo una clip buona": "; the screen (%s) separately, after a good clip",
    "Applica": "Apply",
    "Applica lo schermo": "Apply the screen",
    "Aspetto che il cavo venga staccato...": "Waiting for the cable to be unplugged...",
    "Aspetto che la camera torni collegata...": "Waiting for the camera to come back...",
    "Aspetto che la camera torni disco (pochi secondi dopo ogni sessione)...":
        "Waiting for the camera to show up as a drive again (a few seconds after each session)...",
    "Avvia il giro": "Start the run",
    "Avvia il ritorno": "Start the put back",
    "Avvia": "Start",
    "CAMERA STOCK": "STOCK CAMERA",
    "Camera accesa in STILL, USB Connection Mode su Mass Storage, cavo collegato. Questo comando non ha mandato niente.":
        "Camera on, USB Connection Mode on Mass Storage, cable in. This command sent nothing.",
    "Camera collegata (Mass Storage)": "Camera connected (Mass Storage)",
    "Camera in STILL, cavo collegato. Il ritorno scrive nella memoria della camera, senza togliere la batteria.":
        "Camera on, cable in. The put back writes into the camera's memory, without taking the battery out.",
    "Camera in modo servizio: aspetta qualche secondo": "Camera in service mode: wait a few seconds",
    "Camera non collegata": "Camera not connected",
    "Collega la camera (in STILL, Mass Storage): il bottone si accende quando l'app la vede.":
        "Connect the camera (Mass Storage): the button lights up when the app sees it.",
    "Con l'indicatore sullo schermo: %s.": "With the on-screen marker: %s.",
    "Controllo la USB...": "Checking USB...",
    "Esci dalla prova": "Leave the test",
    "Espelli la camera dal PC alla fine (così passi in MOVIE senza staccare il cavo)":
        "Eject the camera from the PC at the end (so you can switch to MOVIE without unplugging)",
    "Fascia mai provata in camera. Lo schermo resta quello dell'open gate: la fascia sullo schermo arriva solo dopo, con «La clip è buona: applica lo schermo». Fai una clip di 10 s; se il REC non si ferma o la camera non risponde, batteria fuori 10 secondi.":
        "Band never tried on a camera. The screen stays the open gate's: the band on screen comes only later, with “The clip is good: apply the screen”. Shoot a 10 s clip; if REC does not stop or the camera does not respond, battery out for 10 seconds.",
    "Gira una clip breve e guardala sul computer: %s, senza righe nere, colori e cadenza giusti. Lo schermo della camera non mostra ancora la fascia: è il passo dopo.":
        "Shoot a short clip and look at it on the computer: %s, no black lines, right colours and cadence. The camera screen does not show the band yet: that is the next step.",
    "Guarda lo schermo: %s.": "Look at the screen: %s.",
    "Il comando «%s» non è partito. Guarda la camera: deve mostrare di nuovo la schermata USB.":
        "The command “%s” did not start. Look at the camera: it must show the USB screen again.",
    "Il giro scrive nella memoria della camera (non nel firmware, non nelle impostazioni). Tieni la camera accesa finché l'app non dice che ha finito.":
        "The run writes into the camera's memory (not the firmware, not the settings). Keep the camera on until the app says it has finished.",
    "Il giro si è fermato a metà": "The run stopped half way",
    "Il giro si è fermato prima di scrivere": "The run stopped before writing",
    "Il kit non ha mandato niente alla camera. Guarda di nuovo il menu (Setup > Version) e scrivila uguale.":
        "The kit sent nothing to the camera. Look at the menu again (Setup > Version) and type it exactly.",
    "Il kit non ha mandato niente. Serve YES in maiuscolo, così com'è.": "The kit sent nothing. It needs YES in capitals, exactly.",
    "Il kit non è partito: la sua lettura di controllo non lo permette (vedi i messaggi). Niente è stato mandato.":
        "The kit did not start: its check read does not allow it (see the messages). Nothing was sent.",
    "Il kit sembra aspettare una risposta che l'app non conosce (guarda i messaggi): l'app non risponde. Se interrompi, il kit si ferma lì: se stava davvero aspettando non ha mandato niente; se invece stava ancora lavorando, il passo in corso può restare a metà (batteria fuori 10 secondi).":
        "The kit seems to wait for an answer the app does not know (see the messages): the app does not answer. If you stop it, the kit stops there: if it really was waiting it sent nothing; if it was still working, the running step may stay half done (battery out for 10 seconds).",
    "Il kit sta lavorando: aspetta che finisca.": "The kit is working: wait for it to finish.",
    "Il pacchetto carica: ": "The package loads: ",
    "Il ritorno di un altro profilo (se l'ultimo giro scritto non è questo)": "The put back of another profile (if the last run written is not this one)",
    "In memoria c'è solo una parte di «%s»: %s. Togli la batteria 10 secondi (torna stock) prima di qualunque altra cosa.":
        "Only part of “%s” is in memory: %s. Take the battery out for 10 seconds (back to stock) before anything else.",
    "Indicatore sullo schermo: %s (un minuto in più)": "On-screen marker: %s (one more minute)",
    "L'espulsione dal PC non è mai stata provata su una camera: va provata la prima volta che si usa.":
        "Ejecting from the PC was never tried on a camera: it has to be tried the first time it is used.",
    "L'espulsione non è riuscita: stacca il cavo prima di passare in MOVIE.": "The eject did not work: unplug the cable before switching to MOVIE.",
    "LA SESSIONE SI E' INTERROTTA": "THE SESSION WAS CUT OFF",
    "La camera aveva solo una parte dello stato (dopo l'interruttore o il risparmio energetico): il giro l'ha completata.":
        "The camera had only part of the state (after the power switch or power save): the run completed it.",
    "La camera non ha eseguito la seconda libreria nella stessa connessione.": "The camera did not run the second library in the same connection.",
    "La camera non si è vista sulla USB": "The camera was not seen on USB",
    "La camera non è tornata disco dopo la sessione": "The camera did not come back as a drive after the session",
    "La clip è buona: applica lo schermo": "The clip is good: apply the screen",
    "La clip è buona: torna in STILL e ricollega il cavo, nella stessa accensione (non spegnere). Lo schermo mostra la fascia e sposta le cornici AF dentro.":
        "The clip is good: plug the cable back in, in the same power-on (don't switch off). The screen shows the band and moves the AF frames inside it.",
    "La lettura di controllo non dice READY": "The check read does not say READY",
    "La sessione si è interrotta a metà": "The session was cut off half way",
    "La verifica di un altro profilo": "The check of another profile",
    "La versione scritta non è 6.01": "The version typed is not 6.01",
    "Linux: il comando non è partito": "Linux: the command did not start",
    "Linux: la camera non è scrivibile da questo utente. Manca la regola udev: lancia linux/installa-regola-udev.sh, poi stacca e riattacca il cavo.":
        "Linux: this user cannot write to the camera. The udev rule is missing: run linux/installa-regola-udev.sh, then unplug and plug the cable back in.",
    "Linux: la scheda della camera è montata (%s). Smontala prima del giro.": "Linux: the camera's card is mounted (%s). Unmount it before the run.",
    "Lo schermo della fascia si applica dopo la fascia, nella stessa accensione.": "The band's screen is applied after the band, in the same power-on.",
    "Lo schermo della fascia: ": "The band's screen: ",
    "Lo stato della camera è incerto. Togli la batteria 10 secondi (torna stock), poi rifai il giro.":
        "The camera's state is uncertain. Take the battery out for 10 seconds (back to stock), then do the run again.",
    "MOVIE, poi riattacca il cavo.": "MOVIE, then plug the cable back in.",
    "Manca il driver libusb-win32 per la camera: fai il passo di Zadig (README.md), poi riprova.":
        "The libusb-win32 driver for the camera is missing: do the Zadig step (README.md), then try again.",
    "Il kit non ha il 5.7K: questo profilo non si può usare.":
        "The kit has no 5.7K: this profile cannot be used.",
    "Manca la cartella del kit 5.7K: il ritorno del 5.7K non si può fare.": "The 5.7K kit folder is missing: the 5.7K put back cannot be done.",
    "Manca la cartella del kit 5.7K: la verifica del 5.7K non si può fare.": "The 5.7K kit folder is missing: the 5.7K check cannot be done.",
    "NON carica una seconda libreria": "Does NOT load a second library",
    "Niente è stato scritto nella camera.": "Nothing was written to the camera.",
    "Niente è stato scritto. Di solito vuol dire che in camera c'è già un altro stato (un altro giro in questa accensione) o che la camera non è partita a freddo. Togli la batteria 10 secondi, rimettila, accendi in STILL e rifai il giro.":
        "Nothing was written. It usually means the camera already holds another state (another run in this power-on) or did not start cold. Take the battery out for 10 seconds, put it back, switch on and do the run again.",
    "Non hai scritto YES": "You did not type YES",
    "Non staccare il cavo e non spegnere la camera.": "Don't unplug the cable and don't switch the camera off.",
    "Non è 6.01": "Not 6.01",
    "Passa in MOVIE (il File Format resta quello di prima).": "Switch to MOVIE (File Format stays as before).",
    "Passa in MOVIE: la camera è stata espulsa dal PC, il cavo può restare attaccato (se la camera mostra ancora la schermata USB, stacca il cavo).":
        "Switch to MOVIE: the camera was ejected from the PC, the cable can stay in (if the camera still shows the USB screen, unplug the cable).",
    "Per tornare a stock: batteria fuori 10 secondi.": "Remove the battery for 10 seconds to go back to stock.",
    "Più di una camera Sony collegata: lasciane una sola": "More than one Sony camera connected: leave only one",
    "Prima %s: «%s» non è partito, niente è stato mandato.": "First %s: “%s” did not start, nothing was sent.",
    "Prima toglie l'indicatore dallo schermo: con l'indicatore acceso il ritorno si fermerebbe.":
        "First it removes the on-screen marker: with the marker on, the put back would stop.",
    "Prima è finito bene, ed è in memoria per intero: %s.": "First it finished well, and it is all in memory: %s.",
    "Prova senza camera": "Test without a camera",
    "Prova senza camera: 6.01 e YES sono già scritti (prova anche un errore: il kit finto rifiuta come quello vero).":
        "Test without a camera: 6.01 and YES are already typed (try a mistake too: the fake kit refuses like the real one).",
    "Questa fascia non si può usare: ": "This band cannot be used: ",
    "REC. Se non è attivo, o vedi righe o colori strani: batteria fuori 10 secondi e «Verifica».":
        "REC. If it is not active, or you see odd lines or colours: battery out for 10 seconds and “Check”.",
    "Riattacca il cavo finto": "Plug the fake cable back in",
    "Rifai la verifica": "Check again",
    "Ritorno in corso: ": "Put back running: ",
    "Scrivi YES per scrivere nella memoria": "Type YES to write to memory",
    "Scrivi YES: senza, il kit non scrive niente.": "Type YES: without it, the kit writes nothing.",
    "Scrivi la versione come la mostra la camera, senza spazi prima o dopo (per esempio 6.01).":
        "Type the version as the camera shows it, with no spaces before or after (for example 6.01).",
    "Scrivi la versione qui sotto e premi «Avvia», poi riattacca il cavo, sempre in MOVIE.":
        "Type the version below and press “Start”, then plug the cable back in, still in MOVIE.",
    "Se la camera è già stock (batteria tolta da allora) ogni passo dice «niente da fare»: va bene.":
        "If the camera is already stock (battery out since then), every step says “nothing to do”: that's fine.",
    "Se la clip è buona: torna in STILL, ricollega il cavo e premi «La clip è buona: applica lo schermo» (stessa accensione). Al primo segno strano (righe, colori, nero, stop, riavvio): batteria fuori 10 secondi, e la fascia si ferma lì.":
        "If the clip is good: plug the cable back in and press “The clip is good: apply the screen” (same power-on). At the first odd sign (lines, colours, black, stop, restart): battery out for 10 seconds, and the band stops there.",
    "Se vuoi esserne sicuro: «Verifica».": "To be sure: “Check”.",
    "Senza l'indicatore lo schermo mostra il 3:2 centrato. Puoi registrare lo stesso: stacca il cavo, MOVIE, la voce del menu del profilo.":
        "Without the marker the screen shows the 3:2 centred. You can record anyway: unplug the cable, MOVIE, the profile's menu setting.",
    "Si è fermato «%s»": "“%s” stopped",
    "Smonta la scheda": "Unmount the card",
    "Spunta tutte le voci: sono le condizioni che il kit chiede.": "Tick every item: they are the conditions the kit asks for.",
    "Stacca il cavo e registra: menu %s = %s.": "Unplug the cable and record: menu %s = %s.",
    "Stacca il cavo finto": "Unplug the fake cable",
    "Stacca il cavo, passa in MOVIE: la camera registra come di fabbrica (UHD 16:9).": "Unplug the cable, switch to MOVIE: the camera records as from the factory (UHD 16:9).",
    "Stacca il cavo, poi passa in MOVIE. Non riattaccarlo.": "Unplug the cable, then switch to MOVIE. Don't plug it back in.",
    "Stacca il cavo.": "Unplug the cable.",
    "Su Mac l'espulsione dal PC non c'è: espelli la camera dal Finder (non provato) oppure stacca il cavo.":
        "On a Mac there is no eject from the app: eject the camera from the Finder (not tried) or unplug the cable.",
    "Sul disco RAM c'è un risultato sconosciuto": "There is an unknown result on the RAM disk",
    "Sul disco RAM della camera c'è il risultato di una sessione che questo computer non riconosce (fatta da un altro computer o da una cartella del kit che l'app non conosce). Il kit non l'ha cancellato e non ha scritto niente. Togli la batteria 10 secondi (svuota il disco RAM e riporta la camera a stock) e rifai il giro.":
        "The camera's RAM disk holds the result of a session this computer does not recognise (made by another computer or by a kit folder the app does not know). The kit did not delete it and wrote nothing. Take the battery out for 10 seconds (it empties the RAM disk and brings the camera back to stock) and do the run again.",
    "Tutti i comandi sono finiti bene. La verifica (dump) non è stata fatta: si guarda lo schermo.":
        "All the commands finished well. The check (dump) was not done: look at the screen.",
    "Ultimo giro salvato: %s, %s. Se da allora hai tolto la batteria, la camera è di nuovo stock.":
        "Last run saved: %s, %s. If you have taken the battery out since, the camera is stock again.",
    "Una lettura in MOVIE, di sola lettura: dice se sensore e file sono davvero quelli del profilo.":
        "A read-only read in MOVIE: it tells whether sensor and file really are the profile's.",
    "Verifica": "Check",
    "Verifica in corso: ": "Check running: ",
    "Verifica: ": "Check: ",
    "Versione del firmware nel menu della camera": "Firmware version in the camera's menu",
    "Conferma: ": "Confirm: ",
    "In corso: ": "Running: ",
    "Di nuovo UHD": "UHD again",
    ": schermo fatto": ": screen done",
    ": fatto": ": done",
    "Torna a UHD": "Back to UHD",
    "Torna a UHD: ": "Back to UHD: ",
    "Indietro": "Back",
    "Ricomincia": "Start over",
    "Chiudi": "Close",
    "Esci": "Quit",
    "Sì": "Yes",
    "No": "No",
    "Fatto": "Done",
    "mai provata in camera: va provata": "never tried on a camera: it has to be tried",
    "il kit non ha il 5.7K": "the kit has no 5.7K",
    "non fatto": "not done",
    "non riuscito": "did not work",
    "ora non si può interrompere: un passo è in corso": "it cannot be stopped now: a step is running",
    "smonta la scheda": "unmount the card",
    "smonta la scheda (bottone «Smonta la scheda»)": "unmount the card (button “Unmount the card”)",
    "«%s» non ha scritto niente.": "“%s” wrote nothing.",
    "Il kit dice: %s.": "The kit says: %s.",
    "Verdetto del kit: %s": "Kit verdict: %s",
    "spenta: ": "off: ",

    # ---------------------------------------------------------------- the profiles (profili.py)
    " (%d sessioni, una per passo)": " (%d sessions, one per step)",
    " Lo stesso in ogni formato: il peso del file dipende solo da questa impostazione, non dalla fascia (misurato in camera, fermo e in movimento).":
        " The same in every format: the file size depends only on this setting, not on the band (measured on a camera on 3 Dec, static and moving).",
    " Scheda: almeno %s per il conto (la classe V è la velocità minima garantita in scrittura, in MB/s); da provare in camera.":
        " Card: at least %s by the arithmetic (the V class is the guaranteed minimum write speed, in MB/s); not yet tried on a camera.",
    " con l'indicatore (%s)": " with the on-screen marker (%s)",
    "%d sessioni USB, una dopo l'altra: %s. Il cavo resta attaccato: fra una sessione e l'altra la camera torna disco da sola.":
        "%d USB sessions, one after the other: %s. The cable stays in: between sessions the camera becomes a drive again by itself.",
    "%s non risulta": "%s is not there",
    "Batteria carica, cavo USB collegato": "Charged battery, USB cable connected",
    "Classic: il valore normale della camera in XAVC HS, %d Mbit/s ÷ 8 = %s MB/s. Con Best (il kit) lo stesso menu registra di più.":
        "Classic: the camera's normal value in XAVC HS, %d Mbit/s ÷ 8 = %s MB/s. With Best (the kit) the same menu records more.",
    "Diagnostica, non un formato: il pacchetto open gate 3.8K senza U19 più Z5, che porta a 3/2 il campionamento orizzontale dei record. Dice se la camera accetta il taglio laterale dei formati stretti; lo dice la clip sul computer.":
        "A diagnostic, not a format: the 3.8K open gate package without U19, plus Z5, which brings the records' horizontal sampling to 3/2. It tells whether the camera accepts the side crop of the narrow formats; the clip on the computer tells.",
    "FASCIA %s ATTIVA": "BAND %s ACTIVE",
    "FASCIA %s SUL 5.7K: SENSORE ATTIVO": "BAND %s ON THE 5.7K: SENSOR ACTIVE",
    "Fascia %s: schermo": "Band %s: screen",
    "Fascia %s: sensore, uscita, encoder": "Band %s: sensor, output, encoder",
    "Fra XAVC S e XAVC HS alla stessa frequenza (23.98p) si passa senza perdere niente. XAVC S-I, il DCI, lo spegnimento o la batteria fuori la cancellano.":
        "Switching between XAVC S and XAVC HS at the same frame rate (23.98p) loses nothing. XAVC S-I, DCI, switching off or taking the battery out clear it.",
    "HDMI Info. Display su Off, così resta acceso anche lo schermo della camera.": "HDMI Info. Display Off, so the camera screen stays on too.",
    "Il 5.7K": "The 5.7K",
    "Il clic applica prima il 5.7K, poi la fascia sopra, nella stessa accensione: si parte da camera a freddo":
        "The click applies the 5.7K first, then the band on top, in the same power-on: start from a cold camera",
    "Il dump non legge il rapporto orizzontale della prova: guarda la clip sul computer.":
        "The dump does not read the test's horizontal ratio: look at the clip on the computer.",
    "Il dump57 non riconosce il resto della fascia: guarda la clip sul computer (%s senza righe nere).":
        "dump57 does not recognise the rest of the band: look at the clip on the computer (%s with no black lines).",
    "Il menu della camera dice %dM, ma con il kit registra a %d Mbit/s: %d ÷ 8 = %s MB/s. Non è un errore di conto (%d ÷ 8 farebbe %s): il numero qui è già quello vero, quello che finisce sulla scheda.":
        "The camera menu says %dM, but with the kit it records at %d Mbit/s: %d ÷ 8 = %s MB/s. Not a mistake in the arithmetic (%d ÷ 8 would give %s): the number here is already the real one, the one that ends up on the card.",
    "%d Mbit/s ÷ 8 = %s MB/s.": "%d Mbit/s ÷ 8 = %s MB/s.",
    "Il sensore legge %s righe dalla riga %s.": "The sensor reads %s rows from row %s.",
    "L'encoder del 5.7K non è applicato del tutto": "The 5.7K encoder is not fully applied",
    "La %s su questa base è la fascia %s del kit.": "The %s on this base is the kit's band %s.",
    "La fascia %s": "The band %s",
    "La fascia %s non risulta": "The band %s is not there",
    "La fascia %s è applicata solo in parte": "The band %s is only partly applied",
    "La lettura del 5.7K non dice READY": "The 5.7K read does not say READY",
    "La lettura dice NOT READY solo per i siti dello schermo: è l'indicatore acceso (3:2 in basso), atteso.":
        "The read says NOT READY only for the screen sites: it is the on-screen marker (3:2 at the bottom), expected.",
    "La lettura non ha lasciato un risultato": "The read left no result",
    "La lettura non è quella del 5.7K": "The read is not the 5.7K's",
    "La sessione di sola lettura non ha salvato una cartella con il risultato.": "The read-only session did not save a folder with the result.",
    "Le clip non sarebbero giuste: non registrare. Batteria fuori 10 secondi.": "The clips would not be right: don't record. Battery out for 10 seconds.",
    "Lettura di controllo (sola lettura)": "Check read (read-only)",
    "Lettura di controllo dopo la fascia": "Check read after the band",
    "Mai riprodurre in camera le clip open gate": "Never play open gate clips back on the camera",
    "Pacchetto 3.8K in una connessione": "3.8K package in one connection",
    "Controllo della velocità della scheda spento (per un NVMe in un adattatore CFexpress A)":
        "Card-speed check off (for NVMe in a CFexpress A adapter)",
    "Playback fix: le clip open gate si riproducono in camera": "Playback fix: open gate clips play back on the camera",
    "Controllo della velocità della scheda spento": "Card-speed check off",
    "Rimette il controllo della velocità della scheda": "Card-speed check back on",
    "Toglie il playback fix": "Playback fix removed",
    "XML della clip con la misura vera del file (NRT XML)": "Clip XML with the file's real size (NRT XML)",
    "XML della clip con la misura vera": "Clip XML with the real size",
    "Rimette l'XML della clip di serie": "Clip XML back to stock",
    "T2 2560x2560 (stretti_t2_putback per toglierla)": "T2 2560x2560 (stretti_t2_putback takes it out)",
    "Opzionali (a parte dal pacchetto, a tuo rischio)": "Optional (separate from the package, at your own risk)",
    "applicato": "applied",
    "Togli": "Remove",
    "Opzionale: ": "Optional: ",
    "Quando vuoi, prima o dopo il pacchetto.": "Any time, before or after the package.",
    "Con la camera stock, prima del pacchetto: dopo l'open gate il kit non lo applica.":
        "With the camera at stock, before the package: after the open gate the kit does not apply it.",
    "Dopo il pacchetto (o la fascia), nella stessa accensione.": "After the package (or the band), in the same power-on.",
    "Camera in STILL, cavo collegato. Scrive nella memoria della camera (non nel firmware, non nelle impostazioni). Non tocca il pacchetto: è a parte, a tuo rischio.":
        "Camera in STILL, cable in. It writes into the camera's memory (not its firmware, not its settings). It does not touch the package: it is separate, at your own risk.",
    "Se non è applicato (o la batteria è stata tolta) il kit dice «niente da fare»: va bene.":
        "If it is not applied (or the battery was pulled since) the kit says \"nothing to do\": that is fine.",
    "Il resto della camera non cambia: il pacchetto si applica (o resta) come prima.":
        "Nothing else on the camera changes: the package applies (or stays) as before.",
    "Lo toglie «Togli» nella sezione «Opzionali», «Torna a UHD» o la batteria fuori 10 secondi.":
        "\"Remove\" in the Optional section takes it out, so do \"Back to UHD\" and the battery out for 10 seconds.",
    "Rimette anche quello che le opzioni applicate hanno cambiato: %s.": "Also puts back what the applied options changed: %s.",
    "Riproduzione in camera con il playback fix": "Playing clips back on the camera with the playback fix",
    "se una clip non si apre o la camera si blocca: batteria fuori 10 secondi, e guardale sul computer.":
        "if a clip does not open or the camera freezes: battery out for 10 seconds, and watch them on the computer.",
    "Pacchetto 5.7K in una connessione": "5.7K package in one connection",
    "Per tornare a stock": "Back to stock",
    "Prova di taglio laterale (1.33:1 / 1.43:1 / 1.00:1)": "Side crop test (1.33:1 / 1.43:1 / 1.00:1)",
    "Prova diagnostica, non un formato da usare.": "A diagnostic test, not a format to use.",
    "Prova: %s": "Test: %s",
    "Ritorno all'UHD (5.7K)": "Back to UHD (5.7K)",
    "Ritorno all'UHD (dopo la prova)": "Back to UHD (after the test)",
    "Ritorno all'UHD (open gate 3.8K)": "Back to UHD (3.8K open gate)",
    "Ritorno della fascia %s": "Put back of band %s",
    "Scheda V90 o CFexpress (fino a 300 Mbit/s)": "V90 or CFexpress card (up to 300 Mbit/s)",
    "Sensore e record NON sono d'accordo (DO NOT AGREE)": "Sensor and records do NOT agree (DO NOT AGREE)",
    "Sensore e record non confrontati": "Sensor and records not compared",
    "Sensore e record sono d'accordo (AGREE); encoder del 5.7K applicato.": "Sensor and records agree (AGREE); 5.7K encoder applied.",
    "Sensore e record sono d'accordo, ma non su %d righe dalla riga %d.": "Sensor and records agree, but not on %d rows from row %d.",
    "Succede se la camera non era in MOVIE quando hai riattaccato il cavo: rifai la verifica in MOVIE.":
        "It happens if the camera was not in MOVIE when you plugged the cable back in: check again in MOVIE.",
    "Togli la batteria 10 secondi, rimettila e accendi": "Take the battery out for 10 seconds, put it back and switch on",
    "Una sola sessione USB: %s.": "One USB session: %s.",
    "Verifica: lettura del 5.7K in MOVIE (sola lettura)": "Check: 5.7K read in MOVIE (read-only)",
    "Verifica: lettura in MOVIE (sola lettura)": "Check: read in MOVIE (read-only)",
    "altezza %d non multipla di 16: va rifatta prima di provarla (un'altezza non multipla di 16 blocca il REC)":
        "height %d not a multiple of 16: it must be rebuilt before trying it (the 2.66 on 5.7K, 2168 rows, stopped REC on 2 Dec)",
    "altezza %d non multipla di 64: sul 5.7K blocca il REC (registrano le altezze multiple di 64)":
        "height %d not a multiple of 64: on the 5.7K it stops REC (heights that are multiples of 64 record, 3 Dec)",
    "batteria fuori 10 secondi.": "battery out for 10 seconds.",
    "dice «Unable to display» e può bloccarsi: guardale sul computer.": "it says “Unable to display” and may freeze: watch them on the computer.",
    "fallita in camera (%s)": "failed on a camera (%s)",
    "l'immagine 3:2 dell'open gate (la prova cambia solo il campionamento orizzontale del file: lo dice la clip)":
        "the open gate's 3:2 picture (the test only changes the file's horizontal sampling: the clip tells)",
    "l'immagine 3:2 in ALTO con una banda nera sotto: è il segno del 5.7K": "the 3:2 picture at the TOP with a black band below: the 5.7K sign",
    "l'immagine 3:2 in BASSO con una banda nera sopra: è il segno del 5.7K": "the 3:2 picture at the BOTTOM with a black band above: the 5.7K sign",
    "l'immagine 3:2 intera con due bande nere sottili sopra e sotto (non attivo: il 16:9 con bande più alte)":
        "the whole 3:2 picture with two thin black bands above and below (not active: the 16:9 with taller bands)",
    "la fascia %s con le bande nere sopra e sotto; AF e tracking dentro la fascia": "the band %s with black bands above and below; AF and tracking inside the band",
    "lo schermo che si spegne da solo e l'interruttore riportano il coprocessore a stock: lo stato misto rovina i file. Se è successo, rifai il giro.":
        "a screen that switches itself off and the power switch bring the coprocessor back to stock: the mixed state spoils the files. If it happened, do the run again.",
    "non ancora": "not yet",
    "ora non nota": "time unknown",
    "Ritorno all'UHD": "Back to UHD",
    "ritorno all'UHD": "back to UHD",
    "una fascia (%s)": "a band (%s)",
    "Risparmio energetico su Off": "Power Save: Off",
    "Monitor HDMI: HDMI Info. Display su Off": "HDMI monitor: set HDMI Info. Display to Off",
    "così resta acceso anche lo schermo della camera.": "so the camera screen stays on too.",
    "Batteria fuori per tornare a stock": "Remove the battery to go back to stock",
    "10 secondi, poi rimettila.": "10 seconds, then put it back.",
    " Scheda: %s.": " Card: %s.",
    "Power Save Start Time su Off (MENU > Setup > Power Setting Option)": "Power Save Start Time Off (MENU > Setup > Power Setting Option)",
    "da provare": "to try",
    "riuscita": "worked",
    "fallita": "failed",
    "non provata": "not tried",

    # ---------------------------------------------------------------- the state (stato.py) and the text mode
    "Controllo 5.7K nella connessione": "5.7K check in the connection",
    "Controllo nella connessione": "Check in the connection",
    "Lettura 5.7K in MOVIE": "5.7K read in MOVIE",
    "Lettura di controllo": "Check read",
    "Lettura di controllo 5.7K": "5.7K check read",
    "Lettura in MOVIE": "Read in MOVIE",
    "NON CONFRONTATI": "NOT COMPARED",
    "NON ESEGUITO": "NOT RUN",
    "NON FATTO": "NOT DONE",
    "NOT READY · sensore a %s righe dalla %s (atteso con una fascia 5.7K)": "NOT READY · sensor at %s rows from %s (expected with a 5.7K band)",
    "NOT READY · solo i siti dello schermo (atteso con l'indicatore)": "NOT READY · only the screen sites (expected with the on-screen marker)",
    "Passo %s": "Step %s",
    "non mandata": "not sent",

    # ---------------------------------------------------------------- the test scenarios (simulatore/scenari.py) and more buttons
    "Tutto va bene con ogni profilo: giro unico, indicatore, espulsione, verifica in MOVIE, ritorno all'UHD.":
        "Everything goes well with every profile: one-click run, marker, eject, check in MOVIE, back to UHD.",
    "La lettura di controllo dice NOT READY: il giro si ferma e non scrive niente.": "The check read says NOT READY: the run stops and writes nothing.",
    "La camera accetta la seconda libreria ma non la esegue: si ferma prima di scrivere.":
        "The camera takes the second library but does not run it: it stops before writing.",
    "Il terzo passo non riesce: metà giro è in memoria, l'app dice di togliere la batteria.":
        "The third step fails: half the run is in memory, the app says to take the battery out.",
    "La USB si perde a metà della connessione: stato incerto, batteria fuori.": "USB drops half way through the connection: uncertain state, battery out.",
    "Dopo l'interruttore OFF/ON: l'encoder del 3.8K è rimasto, il resto no. Il giro 3.8K lo completa e lo dice.":
        "After the OFF/ON switch: the 3.8K encoder stayed, the rest did not. The 3.8K run completes it and says so.",
    "La camera non è collegata (o non è in Mass Storage): niente viene mandato.": "The camera is not connected (or not in Mass Storage): nothing is sent.",
    "Sul disco RAM c'è il risultato di un altro computer: la prima sessione si ferma senza scrivere.":
        "The RAM disk holds another computer's result: the first session stops without writing.",
    "5.7K con l'indicatore: la lettura non mostra lo schermo 3:2 e l'indicatore non parte (il 5.7K resta applicato).":
        "5.7K with the marker: the read does not show the 3:2 screen and the marker does not start (the 5.7K stays applied).",
    "La camera rifiuta l'espulsione: stacca il cavo come sempre.": "The camera refuses the eject: unplug the cable as usual.",
    "L'espulsione resta senza risposta (la camera lascia il bus prima di rispondere).": "The eject gets no answer (the camera leaves the bus before answering).",
    "La verifica dice DO NOT AGREE: non registrare.": "The check says DO NOT AGREE: don't record.",
    "La verifica è fatta fuori da MOVIE: sensore e record non confrontati.": "The check was done outside MOVIE: sensor and records not compared.",
    "Il lister non trova libusb (manca il driver di Zadig).": "The lister does not find libusb (the Zadig driver is missing).",
    "Il kit chiede una cosa che l'app non conosce: l'app non risponde, lo dice e lascia interrompere.":
        "The kit asks something the app does not know: the app does not answer, says so and lets you stop it.",
    "Interrompi": "Stop",
    "Fatto": "Done",
    "FATTO": "DONE",
    "Espulsione dal PC": "Eject from the PC",
    "Espulsione": "Eject",
    "NON RIUSCITO": "DID NOT WORK",
    "NON RIUSCITA": "DID NOT WORK",
    "RIUSCITO": "WORKED",
    "accettata": "accepted",
    "rifiutata": "refused",
    "senza risposta": "no answer",
    "Inizio": "Home",
    "Annulla": "Cancel",
    "fascia %s: sensore, uscita, encoder": "band %s: sensor, output, encoder",
    "fascia %s: schermo": "band %s: screen",
    "ritorno della fascia %s": "put back of band %s",
}

# Pieces translated wherever they appear, even short ones (lingua.py): command titles as they appear inside composed sentences.
PEZZI = {
    "pacchetto 5.7K in una connessione": "5.7K package in one connection",
    "pacchetto 3.8K in una connessione": "3.8K package in one connection",
    "controllo della velocità della scheda spento": "card-speed check off",
    "rimette il controllo della velocità della scheda": "card-speed check back on",
    "toglie il playback fix": "playback fix removed",
    "xML della clip con la misura vera": "clip XML with the real size",
    "rimette l'XML della clip di serie": "clip XML back to stock",
    "lettura di controllo (sola lettura)": "check read (read-only)",
    "lettura di controllo dopo la fascia": "check read after the band",
    "verifica: lettura del 5.7K in MOVIE (sola lettura)": "check: 5.7K read in MOVIE (read-only)",
    "verifica: lettura in MOVIE (sola lettura)": "check: read in MOVIE (read-only)",
    "indicatore sullo schermo": "on-screen marker",
    "3:2 in basso = 5.7K": "3:2 at the bottom = 5.7K",
    "3:2 in alto = 5.7K": "3:2 at the top = 5.7K",
    "ritorno all'UHD": "back to UHD",
    ": schermo fatto": ": screen done",
    ": fatto": ": done",
    "Verifica: ": "Check: ",
    "Conferma: ": "Confirm: ",
    "Opzionale: ": "Optional: ",
    "In corso: ": "Running: ",
    "fascia ": "band ",
    " alle ": " at ",
    " su 3.8K": " on 3.8K",
    " su 5.7K": " on 5.7K",
}
