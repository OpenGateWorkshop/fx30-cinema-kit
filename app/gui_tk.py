"""La finestra (Tkinter, libreria standard): mostra motore.vista() e chiama motore.azione(). Nessuna logica del flusso qui.

I campi di testo nascono vuoti a ogni schermata; il testo scritto va al motore così com'è (Entry.get()).
L'aspetto (colori, font, angoli) viene da tema.py, compatto.

I widget disegnati (Bottone, Scheda, Spunta, Chip, SchedaProfilo) contengono un Canvas invece di esserlo: così il test con il Tk finto
(MagicMock) li può costruire quante volte vuole.
"""
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox
from tkinter import ttk

import lingua
import tema as T

_t = lingua.t                    # ogni scritta della finestra passa di qui: inglese (lingua principale) o italiano (lingua.py)


def _mb(tipo, titolo, testo, **kw):
    """messagebox con titolo e testo nella lingua scelta (cercato al momento: i test lo sostituiscono)."""
    return getattr(messagebox, tipo)(_t(titolo), _t(testo), **kw)


def _L(padre, **kw):
    """tk.Label con il testo nella lingua scelta."""
    if "text" in kw:
        kw["text"] = _t(kw["text"])
    return tk.Label(padre, **kw)

LARGO = 960                      # a capo dei testi nel corpo


class Scorrevole(tk.Frame):
    """Un riquadro con barra di scorrimento verticale (per gli schermi piccoli)."""

    def __init__(self, padre, **kw):
        super().__init__(padre, **kw)
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0, bg=T.BG, height=460)
        self.barra = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.dentro = tk.Frame(self.canvas, bg=T.BG)
        self._id = self.canvas.create_window((0, 0), window=self.dentro, anchor="nw")
        self.canvas.configure(yscrollcommand=self.barra.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.barra.pack(side="right", fill="y")
        self.dentro.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._id, width=e.width))
        self.canvas.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units"))
        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-2, "units"))
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(2, "units"))


class Bottone:
    """Un bottone con gli angoli arrotondati (theme.rs: primary_button, outline_button, danger_button).
    Come tk.Button per chi lo usa: b["state"], b.configure(state=...), b.invoke()."""

    def __init__(self, padre, testo, comando, tipo, font, fondo):
        testo = _t(testo)
        self.testo, self.comando, self.tipo, self.font, self.fondo = testo, comando, tipo, font, fondo
        self.sopra = self.premuto = self.fuoco = False
        larg = int(font.measure(testo)) + 2 * T.SP_L + 4
        larg = larg if larg > 90 else 90
        self.c = tk.Canvas(padre, width=larg, height=T.MIN_TARGET, bg=fondo, highlightthickness=0, bd=0, cursor="hand2", takefocus=1)
        self.larg = larg
        for ev, f in (("<Enter>", self._dentro), ("<Leave>", self._fuori), ("<ButtonPress-1>", self._giu), ("<ButtonRelease-1>", self._su),
                      ("<FocusIn>", self._fuoco_si), ("<FocusOut>", self._fuoco_no), ("<KeyPress-space>", lambda e: self.invoke()),
                      ("<KeyPress-Return>", lambda e: self.invoke())):
            self.c.bind(ev, f)
        self._disegna()

    def __getitem__(self, chiave):
        return self.c.cget(chiave)

    def cget(self, chiave):
        return self.c.cget(chiave)

    def configure(self, **kw):
        self.c.configure(**kw)
        self._disegna()

    config = configure

    def pack(self, **kw):
        self.c.pack(**kw)

    def grid(self, **kw):
        self.c.grid(**kw)

    def invoke(self):
        if str(self.c.cget("state")) == "normal" and self.comando:
            return self.comando()

    def _colori(self):
        attivo = str(self.c.cget("state")) == "normal"
        if self.tipo == "primario":
            if not attivo:
                return T.OFF_FILL, T.OFF_FILL, T.DIM
            return (T.LIGHT_HOVER if self.sopra else T.LIGHT), None, T.ON_PRIMARY
        if self.tipo == "pericolo":
            if not attivo:
                return T.OFF_FILL, T.OFF_FILL, T.DIM
            return ("#C9463B" if self.sopra else T.RED), None, "#FFFFFF"
        if not attivo:
            return self.fondo, T.LINE, T.DIM
        return (T.HOVER if self.premuto else T.SELECTED if self.sopra else self.fondo), (T.MUTED if self.sopra else T.LINE_STRONG), T.TEXT

    def _disegna(self):
        c = self.c
        c.delete("all")
        pieno, bordo, inchiostro = self._colori()
        T.rettangolo_tondo(c, 1, 1, self.larg - 1, T.MIN_TARGET - 1, T.RAGGIO, fill=pieno, outline=bordo or pieno, width=1)
        if self.fuoco:
            T.rettangolo_tondo(c, 1, 1, self.larg - 1, T.MIN_TARGET - 1, T.RAGGIO, fill="", outline=T.BLUE, width=2)
        c.create_text(self.larg // 2, T.MIN_TARGET // 2, text=self.testo, font=self.font, fill=inchiostro)
        c.configure(cursor="hand2" if str(c.cget("state")) == "normal" else "arrow")

    def _dentro(self, e):
        self.sopra = True
        self._disegna()

    def _fuori(self, e):
        self.sopra = self.premuto = False
        self._disegna()

    def _giu(self, e):
        if str(self.c.cget("state")) == "normal":
            self.premuto = True
            self.c.focus_set()
            self._disegna()

    def _su(self, e):
        era = self.premuto
        self.premuto = False
        self._disegna()
        if era and self.sopra:
            self.invoke()

    def _fuoco_si(self, e):
        self.fuoco = True
        self._disegna()

    def _fuoco_no(self, e):
        self.fuoco = False
        self._disegna()


def nitida_su_windows():
    """Testi nitidi su Windows con lo schermo in scala (125%, 150%) SENZA toccare l'impaginazione. Senza niente,
    Windows ingrandisce la finestra come un'immagine e i testi escono sfocati. Dichiarare la scala (SetProcessDpiAwareness) li rende nitidi
    ma ingrandisce i font e non margini, bottoni e riquadri, che sono in pixel: equilibri rotti (provato e tolto lo stesso giorno).
    «GDI scaling» (Windows 10 1703 e successivi): Windows continua a ingrandire la finestra intera, ma disegna testi e linee GDI (quelli di
    Tk) alla risoluzione vera. Se non c'è, resta tutto come prima. Fuori da Windows non fa niente."""
    import sys
    if sys.platform != "win32":
        return
    import ctypes
    global NITIDA
    try:
        f = ctypes.windll.user32.SetProcessDpiAwarenessContext
        f.argtypes = [ctypes.c_void_p]
        NITIDA = bool(f(ctypes.c_void_p(-5)))                    # DPI_AWARENESS_CONTEXT_UNAWARE_GDISCALED
    except (AttributeError, OSError):
        pass


NITIDA = False                    # True se nitida_su_windows() ha acceso il GDI scaling: allora le scritte vogliono un margine (_margine_testi)
MARGINE_GDI = (2, 0.03)           # pixel per lato: 2 + il 3% della riga. Tk misura il testo a 96 dpi, Windows lo disegna alla risoluzione
COLONNE_TAB = (180, 115)          # la schermata iniziale: le colonne della tabella menu -> file e di quella del peso (pixel), così hanno la stessa larghezza
MARGINE_GDI_MONO = 0.08          # per i font monospaziati
MARGINE_GDI_Y = 2                 # e in alto e in basso: senza, le lettere con la gamba sotto (p, g) uscivano tagliate («23.98p»)
                                  # vera, un filo più largo, e lo scarto cresce con la lunghezza della riga (ogni lettera arrotonda in su)


class Suggerimento:
    """Un testo che compare passando sopra un widget (la «i» accanto ai MB/s): una finestrella senza bordi sotto il widget."""

    def __init__(self, w, testo, font):
        self.w, self.testo, self.font, self.tip = w, _t(testo), font, None
        w.bind("<Enter>", self._mostra)
        w.bind("<Leave>", self._nascondi)

    def _mostra(self, e=None):
        if self.tip is not None:
            return
        self.tip = tk.Toplevel(self.w)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry("+%d+%d" % (self.w.winfo_rootx() + 16, self.w.winfo_rooty() + self.w.winfo_height() + 4))
        _L(self.tip, text=self.testo, font=self.font, fg=T.TEXT, bg=T.HEAD, justify="left", wraplength=420, padx=10, pady=8,
                 bd=1, relief="solid").pack()

    def _nascondi(self, e=None):
        if self.tip is not None:
            self.tip.destroy()
            self.tip = None


class Scheda:
    """Una scheda con gli angoli arrotondati (theme.rs: framed): dentro un Frame, `dentro`."""

    def __init__(self, padre, riempi=T.PANEL, bordo=T.LINE, margine=T.SP_M, raggio=T.RAGGIO_SCHEDA, fondo=T.BG, adatta=False):
        self.riempi, self.bordo, self.margine, self.raggio, self.adatta = riempi, bordo, margine, raggio, adatta
        self.c = tk.Canvas(padre, bg=fondo, highlightthickness=0, bd=0, height=2 * margine)
        self.dentro = tk.Frame(self.c, bg=riempi)
        self._win = self.c.create_window(margine, margine, window=self.dentro, anchor="nw")
        self.c.bind("<Configure>", self._misura)
        self.dentro.bind("<Configure>", self._misura)

    def pack(self, **kw):
        self.c.pack(**kw)

    def grid(self, **kw):
        self.c.grid(**kw)

    def adegua(self):
        """Prende subito le misure del contenuto (senza aspettare che la finestra la disegni): serve a chi ne vuole l'altezza."""
        self.c.configure(height=self.dentro.winfo_reqheight() + 2 * self.margine)
        if self.adatta:
            self.c.configure(width=self.dentro.winfo_reqwidth() + 2 * self.margine)

    def _misura(self, e=None):
        if self.adatta:                                   # larga quanto il contenuto (le tabelline accanto all'anteprima)
            lw = self.dentro.winfo_reqwidth() + 2 * self.margine
            if int(self.c.cget("width")) != lw:
                self.c.configure(width=lw)
        w = self.c.winfo_width()
        if w < 4:
            return
        self.c.itemconfigure(self._win, width=w - 2 * self.margine)
        h = self.dentro.winfo_reqheight() + 2 * self.margine
        if int(self.c.cget("height")) != h:
            self.c.configure(height=h)
        self.c.delete("fondo")
        T.rettangolo_tondo(self.c, 1, 1, w - 1, h - 1, self.raggio, fill=self.riempi, outline=self.bordo, width=1, tags="fondo")
        self.c.tag_lower("fondo")


class SchedaProfilo(Scheda):
    """Una scheda che è anche il bottone del profilo: tutta la
    scheda risponde al clic, al passaggio del mouse il bordo si schiarisce. invoke() come un bottone."""

    def __init__(self, padre, comando, attiva=True, **kw):
        super().__init__(padre, margine=T.SP_M, **kw)
        self.comando, self.attiva = comando, attiva
        for w in (self.c, self.dentro):
            self.lega(w)

    def lega(self, w):
        w.bind("<Button-1>", lambda e: self.invoke())
        w.bind("<Enter>", lambda e: self._bordo(T.MUTED if self.attiva else T.LINE))
        w.bind("<Leave>", lambda e: self._bordo(T.LINE))
        try:
            w.configure(cursor="hand2" if self.attiva else "arrow")
        except tk.TclError:
            pass

    def _bordo(self, colore):
        self.bordo = colore
        self._misura()

    def invoke(self):
        if self.attiva and self.comando:
            return self.comando()


class Spunta:
    """Una casella da spuntare con il testo a destra; tutta la riga risponde al clic. invoke() la gira e chiama il comando."""

    LATO = 16

    def __init__(self, padre, testo, variabile, comando, fonts, fondo, nota=None):
        testo, nota = _t(testo), _t(nota)
        self.var, self.comando, self.fondo = variabile, comando, fondo
        self.sopra = False
        self.riga = tk.Frame(padre, bg=fondo, cursor="hand2")
        self.c = tk.Canvas(self.riga, width=self.LATO + 2, height=self.LATO + 2, bg=fondo, highlightthickness=0, bd=0, takefocus=1)
        self.c.pack(side="left", anchor="n", pady=(2, 0))
        testi = tk.Frame(self.riga, bg=fondo)
        testi.pack(side="left", fill="x", expand=True, padx=(T.SP_M, 0))
        self.etichetta = _L(testi, text=testo, font=fonts.corpo, fg=T.TEXT, bg=fondo, justify="left", anchor="w", wraplength=LARGO - 80)
        self.etichetta.pack(fill="x")
        cliccabili = [self.riga, self.c, self.etichetta, testi]
        if nota:
            n = _L(testi, text=nota, font=fonts.piccolo, fg=T.AMBER, bg=fondo, justify="left", anchor="w")
            n.pack(fill="x")
            cliccabili.append(n)
        for w in cliccabili:
            w.bind("<Button-1>", lambda e: self.invoke())
            w.bind("<Enter>", lambda e: self._sopra(True))
            w.bind("<Leave>", lambda e: self._sopra(False))
        self.c.bind("<KeyPress-space>", lambda e: self.invoke())
        self._disegna()

    def pack(self, **kw):
        self.riga.pack(**kw)

    def invoke(self):
        self.var.set(not self.var.get())
        self._disegna()
        if self.comando:
            self.comando()

    def _sopra(self, si):
        self.sopra = si
        self._disegna()

    def _disegna(self):
        c, L = self.c, self.LATO
        c.delete("all")
        if self.var.get():
            T.rettangolo_tondo(c, 1, 1, L, L, 3, fill=T.GREEN, outline=T.GREEN)
            c.create_line(4, L // 2 + 1, L // 2 - 1, L - 4, L - 3, 4, fill=T.ON_PRIMARY, width=2, capstyle="round", joinstyle="round")
        else:
            T.rettangolo_tondo(c, 1, 1, L, L, 3, fill=T.FIELD, outline=T.TEXT if self.sopra else T.LINE_STRONG, width=1.5)


class Chip:
    """Un'etichetta di stato piena e arrotondata (theme.rs: chip). colore "spento": solo il bordo, testo grigio."""

    def __init__(self, padre, testo, colore, font, fondo):
        testo = _t(testo)
        larg = int(font.measure(testo)) + 2 * T.SP_S + 2
        alto = int(font.metrics("linespace")) + T.SP_XS + 2
        self.c = tk.Canvas(padre, width=larg, height=alto, bg=fondo, highlightthickness=0, bd=0)
        if colore == "spento":
            T.rettangolo_tondo(self.c, 1, 1, larg - 1, alto - 1, T.RAGGIO_CHIP, fill=fondo, outline=T.LINE_STRONG)
            inchiostro = T.DIM
        else:
            t = T.tinta(colore)
            T.rettangolo_tondo(self.c, 0, 0, larg, alto, T.RAGGIO_CHIP, fill=t["pieno"], outline=t["pieno"])
            inchiostro = t["inchiostro"]
        self.c.create_text(larg // 2, alto // 2, text=testo, font=font, fill=inchiostro)
        self.testo = testo

    def grid(self, **kw):
        self.c.grid(**kw)

    def pack(self, **kw):
        self.c.pack(**kw)

    def __getitem__(self, chiave):
        return self.testo if chiave == "text" else self.c.cget(chiave)


TITOLI_GRUPPO = {"3.8K": "Open gate 3.8K", "5.7K": "5.7K", "fasce": "Fasce cinema", "fasce38": "Fasce cinema su 3.8K",
                 "fasce57": "Fasce cinema su 5.7K: il clic applica prima il 5.7K (stesso giro: 50M = 150 Mbit/s, 30M = 4:2:2 70 Mbit/s)"}


class App:
    def __init__(self, motore, root=None):
        self.m = motore
        T.registra_font()                             # prima di Tk(): i font dell'app, per il solo processo
        if root is None:
            nitida_su_windows()
        self.root = root or tk.Tk()
        self.root.title("FX30")
        if root is None:                              # grande da subito: massimizzata; tolta dal massimo, il 90% dello schermo
            try:
                sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
                self.root.geometry("%dx%d+%d+%d" % (int(sw * 0.9), int(sh * 0.88), int(sw * 0.05), int(sh * 0.03)))
                self.root.state("zoomed")
            except (tk.TclError, TypeError, ValueError):
                self.root.geometry("1120x780")
        else:
            self.root.geometry("1120x780")
        self.root.minsize(1000, 640)
        self.root.configure(bg=T.BG)
        self.f = T.Font(tkfont, self.root)
        T.stile_ttk(ttk, self.root)
        self.w = {}                                   # widget per nome (usato dai test)
        self._spunte, self._opzioni, self._campi = {}, {}, {}
        self._avvia_pronta = False
        self._gen_sch, self._chiave = None, None
        self._log_n = 0

        self.testa = self._testata()
        piede = tk.Frame(self.root, bg=T.HEAD)
        piede.pack(side="bottom", fill="x")
        tk.Frame(piede, bg=T.LINE, height=1).pack(side="top", fill="x")
        riga = tk.Frame(piede, bg=T.HEAD)
        riga.pack(fill="x", padx=T.SP_XL, pady=T.SP_S)
        punto = tk.Canvas(riga, width=8, height=8, bg=T.HEAD, highlightthickness=0, bd=0)
        punto.create_oval(1, 1, 7, 7, fill=T.GOLD, outline=T.GOLD)
        punto.pack(side="left", padx=(0, T.SP_S))
        self.piede = _L(riga, text="", font=self.f.piccolo, bg=T.HEAD, fg=T.VALUE)
        self.piede.pack(side="left")

        riquadri = tk.PanedWindow(self.root, orient="vertical", sashwidth=T.SP_S, bg=T.BG, bd=0, sashrelief="flat")
        riquadri.pack(fill="both", expand=True)
        self.scorre = Scorrevole(riquadri, bg=T.BG)
        riquadri.add(self.scorre, stretch="always", minsize=280)
        log = tk.Frame(riquadri, bg=T.BG)
        testa_log = tk.Frame(log, bg=T.BG)
        testa_log.pack(fill="x", padx=T.SP_XL, pady=(T.SP_XS, T.SP_XS))
        _L(testa_log, text="MESSAGGI DEL KIT", font=self.f.sezione, bg=T.BG, fg=T.MUTED).pack(side="left")
        corpo_log = tk.Frame(log, bg=T.FIELD, highlightthickness=1, highlightbackground=T.LINE, highlightcolor=T.LINE)
        corpo_log.pack(fill="both", expand=True, padx=T.SP_XL, pady=(0, T.SP_S))
        self.log = tk.Text(corpo_log, height=5, font=self.f.log, wrap="word", state="disabled", bg=T.FIELD, fg=T.VALUE, bd=0,
                           highlightthickness=0, padx=T.SP_M, pady=T.SP_XS, insertbackground=T.TEXT, selectbackground="#2E4B63")
        self.log.tag_configure("app", foreground=T.BLUE)
        sb = ttk.Scrollbar(corpo_log, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(fill="both", expand=True)
        riquadri.add(log, stretch="never", minsize=70, height=120)
        self.w["log"] = self.log
        self.root.protocol("WM_DELETE_WINDOW", self.chiudi)
        self._ridisegna()
        self.root.after(100, self._giro)

    # ------------------------------------------------------------ la testata

    def _testata(self):
        testa = tk.Frame(self.root, bg=T.HEAD)
        testa.pack(side="top", fill="x")
        dentro = tk.Frame(testa, bg=T.HEAD)
        dentro.pack(fill="x", padx=T.SP_XL, pady=T.SP_S)
        marchio = tk.Canvas(dentro, width=28, height=28, bg=T.HEAD, highlightthickness=0, bd=0)
        T.rettangolo_tondo(marchio, 0, 0, 28, 28, 6, fill=T.LIGHT, outline=T.LIGHT)
        marchio.create_rectangle(6, 9, 22, 19, outline=T.ON_PRIMARY, width=2)        # il fotogramma 3:2
        marchio.pack(side="left")
        nome = tk.Frame(dentro, bg=T.HEAD)
        nome.pack(side="left", padx=T.SP_M)
        _L(nome, text="FX30", font=self.f.marchio, bg=T.HEAD, fg=T.TEXT, anchor="w").pack(anchor="w")
        self._sottotitolo = _L(nome, text="open gate  ·  5.7K  ·  fasce cinema", font=self.f.piccolo, bg=T.HEAD, fg=T.MUTED, anchor="w")
        self._sottotitolo.pack(anchor="w")
        self.usb = tk.Frame(dentro, bg=T.HEAD)
        self.usb.pack(side="right")
        self._lingua = tk.Frame(dentro, bg=T.HEAD)          # la lingua: l'inglese è la principale
        self._lingua.pack(side="right", padx=(0, T.SP_L))
        self._bottone_lingua()
        tk.Frame(testa, bg=T.LINE, height=1).pack(side="bottom", fill="x")
        return testa

    def _bottone_lingua(self):
        for figlio in self._lingua.winfo_children():
            figlio.destroy()
        altra = "it" if lingua.LINGUA == "en" else "en"
        b = Bottone(self._lingua, dict(lingua.LINGUE)[altra], lambda: self._cambia_lingua(altra), "secondario", self.f.badge, T.HEAD)
        b.pack(side="right")
        self.w["lingua"] = b

    def _cambia_lingua(self, nuova):
        """Cambia la lingua di tutta la finestra e la ricorda per le volte dopo (lingua.txt)."""
        lingua.imposta(nuova, salva=True)
        self._sottotitolo.configure(text=_t("open gate  ·  5.7K  ·  fasce cinema"))
        self._bottone_lingua()
        self._chiave = None
        try:
            self._disegna_usb(self.m.vista())
        except Exception:
            pass
        self._ridisegna()

    def _disegna_usb(self, v):
        for figlio in self.usb.winfo_children():
            figlio.destroy()
        testo, colore = v["usb"]
        Chip(self.usb, testo, colore if colore in ("verde", "rosso", "arancio") else "spento", self.f.badge, T.HEAD).pack(side="right")
        self.w["usb"] = testo

    # ------------------------------------------------------------ il giro

    def _giro(self):
        try:
            self.m.tick()
        except Exception as exc:                      # un errore dell'app non deve lasciare la finestra muta
            self._nota("Errore dell'app: %s" % exc)
        if self.m.chiuso:
            self.root.destroy()
            return
        nuovi = self.m.messaggi[self._log_n:]
        if nuovi:
            self._log_n += len(nuovi)
            self.log.configure(state="normal")
            self.log.insert("end", "\n".join(nuovi) + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self._ridisegna()
        self.root.after(100, self._giro)

    def _ridisegna(self):
        v = self.m.vista()
        chiave = repr((self.m.gen_schermata, sorted((k, repr(x)) for k, x in v.items())))
        if chiave == self._chiave:
            return
        self._chiave = chiave
        if self.m.gen_schermata != self._gen_sch:          # a ogni schermata nuova le caselle e i campi rinascono
            self._gen_sch = self.m.gen_schermata
            self._spunte = {i: tk.BooleanVar(value=bool(val)) for i, _, val in v.get("spunte") or []}
            self._opzioni = {o[0]: tk.BooleanVar(value=bool(o[2])) for o in v.get("opzioni") or []}
            self._campi = {c[0]: tk.StringVar(value=c[2] or "") for c in v.get("campi") or []}   # già scritti (6.01, YES): si cambiano
            for var in self._campi.values():                # «Avvia» si accende solo con ogni campo scritto (YES compreso)
                var.trace_add("write", lambda *_: self._aggiorna_avvia())
        self._costruisci(v)
        if NITIDA:
            self._margine_testi(self.scorre.dentro)

    def _margine_testi(self, w):
        """Con il GDI scaling l'ultima lettera delle scritte usciva tagliata («MB/s» -> «MB/:», «23.98p» -> «23.98»): ogni Label con la
        larghezza decisa dal testo diventa più larga di MARGINE_GDI. Lo spazio va nel riquadro del widget (ipadx), non nel testo (padx):
        con il testo ancorato a sinistra la scritta resta dove era e l'allineamento con titoli e bottoni non cambia."""
        for f in w.winfo_children():
            if isinstance(f, tk.Label) and f.cget("text") and not int(f.cget("width")) and f.winfo_manager() in ("pack", "grid"):
                try:
                    largo = max(tkfont.Font(font=f.cget("font")).measure(r) for r in str(f.cget("text")).splitlines())
                except (tk.TclError, ValueError):
                    largo = 0
                a_capo = int(str(f.cget("wraplength")) or 0)
                largo = min(largo, a_capo) if a_capo else largo
                try:                                   # il monospaziato in grassetto perde di più (misurato: «23.98p» tagliato col 3%%)
                    fisso = bool(tkfont.Font(font=f.cget("font")).metrics("fixed"))
                except tk.TclError:
                    fisso = False
                extra = MARGINE_GDI[0] + int(largo * (MARGINE_GDI_MONO if fisso else MARGINE_GDI[1]) + 0.999)
                if (str(f.cget("anchor")) == "center" and f.winfo_manager() == "pack"
                        and f.pack_info().get("side") == "left" and f.pack_info().get("fill") in ("none", "y")):
                    f.configure(anchor="w")                  # in fila con altre scritte: era già larga quanto il testo, ora resta a sinistra
                if str(f.cget("anchor")) in ("w", "nw", "sw"):
                    # Tk ritaglia la scritta alla larghezza che ha misurato lui: allargare il riquadro non basta. Qualche spazio in fondo
                    # (invisibile) sposta il taglio oltre l'ultima lettera, e il testo resta allineato a sinistra
                    try:
                        sp = max(1, tkfont.Font(font=f.cget("font")).measure(" "))
                    except tk.TclError:
                        sp = 4
                    righe = str(f.cget("text")).splitlines()
                    f.configure(text=chr(10).join(r + " " * (-(-extra // sp)) for r in righe))
                    (f.pack_configure if f.winfo_manager() == "pack" else f.grid_configure)(ipady=MARGINE_GDI_Y)
                else:
                    f.configure(padx=int(str(f.cget("padx"))) + extra, pady=int(str(f.cget("pady"))) + MARGINE_GDI_Y)
            self._margine_testi(f)

    # ------------------------------------------------------------ la schermata

    def _label(self, padre, testo, colore="neutro", font=None, **kw):
        fg = T.tinta(colore)["testo"] if colore != "neutro" else kw.pop("fg", T.TEXT)
        kw.pop("fg", None)
        return _L(padre, text=testo, fg=fg, bg=kw.pop("bg", T.BG), font=font or self.f.corpo, justify="left", anchor="w",
                        wraplength=kw.pop("wrap", LARGO), **kw)

    def _sezione(self, padre, testo, bg=T.BG, pady=(T.SP_S, T.SP_XS)):
        _L(padre, text=_t(testo).upper(), font=self.f.sezione, fg=T.MUTED, bg=bg, anchor="w").pack(fill="x", pady=pady)

    def _costruisci(self, v):
        corpo = self.scorre.dentro
        for figlio in corpo.winfo_children():
            figlio.destroy()
        for k in [k for k in self.w if k not in ("log", "lingua")]:
            del self.w[k]
        self._disegna_usb(v)
        self.piede.configure(text=_t(v["piede"]))

        col = tk.Frame(corpo, bg=T.BG)
        col.pack(fill="x", padx=T.SP_XL, pady=(T.SP_L, T.SP_M))
        _L(col, text=v["titolo"], font=self.f.titolo, fg=T.TEXT, bg=T.BG, anchor="w", justify="left", wraplength=LARGO).pack(fill="x")
        self.w["titolo"] = v["titolo"]
        if v.get("sottotitolo"):
            _L(col, text=v["sottotitolo"], font=self.f.corpo, fg=T.MUTED, bg=T.BG, anchor="w", justify="left", wraplength=LARGO).pack(
                fill="x", pady=(T.SP_XS, 0))
        tk.Frame(col, bg=T.BG, height=T.SP_S).pack(fill="x")
        if v.get("scelta"):                                # la schermata iniziale: tre menu, una riga, la tabellina, «Applica»
            self._scelta(col, v["scelta"])
            self._bottoni(col, v, piccoli_dopo_il_primo=True)
        if v.get("opzionali"):                             # e sotto, a parte, le opzioni: fuori dal giro
            self._opzionali(col, v["opzionali"])

        if v.get("grande"):
            self._grande(col, *v["grande"])
        for testo, colore in v.get("ambiente") or []:
            self._riga_segnata(col, testo, colore)
        for testo, colore in v["righe"]:
            if colore in ("rosso", "arancio", "verde"):
                self._riga_segnata(col, testo, colore)
            else:
                self._label(col, testo, fg=T.VALUE).pack(fill="x", anchor="w", pady=1)
        if v.get("passi"):
            self._passi(col, v["passi"])
        if v.get("profili"):
            self._profili(col, v["profili"])
        if v.get("spunte"):
            self._spunte_scheda(col, v["spunte"])
        if v.get("opzioni"):
            self._opzioni_scheda(col, v["opzioni"])
        if v.get("campi"):
            self._campi_riga(col, v["campi"], v["azioni"])
        if not v.get("scelta"):
            self._bottoni(col, v)
        if v.get("altre"):
            self._altre(col, v.get("altre_titolo") or "Altri profili", v["altre"])
        if v.get("comandi"):
            self._comandi(col, v["comandi"])
        if v.get("esiti"):
            self._esiti(col, v["esiti"])
        if v.get("formati"):
            self._formati(col, v["formati"])
        if v.get("avvisi") and v.get("avvisi_riga"):
            self._avvisi_riga(col, v["avvisi"])
        elif v.get("avvisi"):
            self._avvisi(col, v["avvisi"])
        self._avvia_pronta = dict((i, ok) for i, _, ok in v.get("azioni") or []).get("avvia", False)
        self._aggiorna_avanti()
        self._aggiorna_avvia()

    # ------------------------------------------------------------ i pezzi

    def _profili(self, col, schede):
        gruppi = []
        for s in schede:
            sezione = s.get("sezione") or s["gruppo"]
            if not gruppi or gruppi[-1][0] != sezione:
                gruppi.append((sezione, []))
            gruppi[-1][1].append(s)
        larghezza = self.root.winfo_width()
        ncol = T.colonne(larghezza - 2 * T.SP_XL if isinstance(larghezza, int) and larghezza > 100 else 1080)
        for gruppo, lista in gruppi:
            self._sezione(col, TITOLI_GRUPPO.get(gruppo, gruppo), pady=(T.SP_S, T.SP_XS))
            griglia = tk.Frame(col, bg=T.BG)
            griglia.pack(fill="x")
            compatte = gruppo.startswith("fasce")          # le fasce sono venti: schede più basse, una colonna in più
            n_col = ncol + 1 if compatte else ncol
            for c in range(n_col):
                griglia.columnconfigure(c, weight=1, uniform="schede")
            for n, s in enumerate(lista):
                self._scheda_profilo(griglia, s, compatte).grid(row=n // n_col, column=n % n_col, sticky="nsew", padx=(0, T.SP_S),
                                                                 pady=(0, T.SP_S))

    def _scheda_profilo(self, padre, s, compatta=False):
        sp = SchedaProfilo(padre, lambda a="profilo:" + s["id"]: self._azione(a), attiva=s["attivo"])
        d = sp.dentro
        fg = T.TEXT if s["attivo"] else T.DIM
        righe = [_L(d, text=s["titolo"], font=self.f.scheda, fg=fg, bg=T.PANEL, anchor="w"),
                 _L(d, text=s["misure"], font=self.f.mono, fg=T.VALUE if s["attivo"] else T.DIM, bg=T.PANEL, anchor="w"),
                 _L(d, text=s["formato"], font=self.f.piccolo, fg=T.MUTED, bg=T.PANEL, anchor="w", justify="left", wraplength=300)]
        if compatta:                                     # menu e bitrate in una riga; «stesso giro» sta nel titolo della sezione
            righe.append(_L(d, text="menu %s = %s" % (s["menu"], s["esce"]), font=self.f.mono_semi, fg=T.GOLD if s["attivo"] else T.DIM,
                                  bg=T.PANEL, anchor="w"))
        else:
            righe += [_L(d, text="menu " + s["menu"], font=self.f.voce, fg=T.GOLD if s["attivo"] else T.DIM, bg=T.PANEL, anchor="w"),
                      _L(d, text="=  " + s["esce"], font=self.f.voce, fg=fg, bg=T.PANEL, anchor="w")]
        if s["anche"] and not compatta:
            righe.append(_L(d, text="stesso giro: " + "  ·  ".join("%s = %s" % x for x in s["anche"]), font=self.f.piccolo, fg=T.MUTED,
                                  bg=T.PANEL, anchor="w", justify="left", wraplength=300))
        if s.get("motivo"):
            righe.append(_L(d, text=s["motivo"], font=self.f.piccolo, fg=T.AMBER, bg=T.PANEL, anchor="w", justify="left",
                                  wraplength=300))
        for n, r in enumerate(righe):
            r.pack(fill="x", pady=(T.SP_XS if n == 3 else 0, 0))
            sp.lega(r)
        self.w["profilo:" + s["id"]] = sp
        return sp

    def _spunte_scheda(self, col, spunte):
        self._sezione(col, "Prima del clic, in camera")
        s = Scheda(col, margine=T.SP_S)
        s.pack(fill="x", pady=(0, T.SP_S))
        for n, (i, testo, _) in enumerate(spunte, 1):
            sp = Spunta(s.dentro, "%d.  %s" % (n, testo), self._spunte[i], self._aggiorna_avanti, self.f, T.PANEL)
            sp.pack(fill="x", padx=T.SP_S, pady=T.SP_XS)
            self.w["spunta:" + i] = sp

    def _opzioni_scheda(self, col, opzioni):
        self._sezione(col, "Opzioni")
        s = Scheda(col, margine=T.SP_S)
        s.pack(fill="x", pady=(0, T.SP_S))
        for i, testo, _, nota in opzioni:
            sp = Spunta(s.dentro, testo, self._opzioni[i], None, self.f, T.PANEL, nota=nota)
            sp.pack(fill="x", padx=T.SP_S, pady=T.SP_XS)
            self.w["opzione:" + i] = sp

    def _comandi(self, col, comandi):
        self._sezione(col, "Cosa fa l'app")
        s = Scheda(col, margine=T.SP_S)
        s.pack(fill="x", pady=(0, T.SP_S))
        for n, c in enumerate(comandi, 1):
            r = tk.Frame(s.dentro, bg=T.PANEL)
            r.pack(fill="x", padx=T.SP_S, pady=1)
            _L(r, text="%d." % n, font=self.f.mono, fg=T.MUTED, bg=T.PANEL, width=3, anchor="w").pack(side="left")
            _L(r, text=c["titolo"], font=self.f.corpo, fg=T.TEXT, bg=T.PANEL, anchor="w").pack(side="left")
            ch = Chip(r, c["stato"].upper(), c["colore"] if c["colore"] != "neutro" else "spento", self.f.badge, T.PANEL)
            ch.pack(side="right")
            self.w["comando:%d" % n] = ch

    def _esiti(self, col, esiti):
        self._sezione(col, "Esiti letti dai report del kit")
        s = Scheda(col, margine=T.SP_S)
        s.pack(fill="x", pady=(0, T.SP_S))
        griglia = tk.Frame(s.dentro, bg=T.PANEL)
        griglia.pack(fill="x", padx=T.SP_S)
        due = len(esiti) > 5
        metà = (len(esiti) + 1) // 2
        for c in range(2 if due else 1):
            griglia.columnconfigure(2 * c + 1, weight=1)
        for n, e in enumerate(esiti):
            r, c = (n % metà, n // metà) if due else (n, 0)
            _L(griglia, text=e["voce"], font=self.f.piccolo, fg=T.VALUE, bg=T.PANEL, anchor="w").grid(
                row=r, column=2 * c, sticky="w", padx=(0, T.SP_M), pady=1)
            Chip(griglia, e["esito"], e["colore"] if e["colore"] in ("verde", "rosso", "arancio") else "spento", self.f.badge, T.PANEL).grid(
                row=r, column=2 * c + 1, sticky="w", padx=(0, T.SP_L), pady=1)
            self.w["esito:%d" % n] = (e["voce"], e["esito"])

    def _passi(self, col, passi):
        s = Scheda(col, margine=T.SP_S, riempi=T.PANEL_2)
        s.pack(fill="x", pady=(T.SP_XS, T.SP_S))
        for n, testo in enumerate(passi, 1):
            r = tk.Frame(s.dentro, bg=T.PANEL_2)
            r.pack(fill="x", padx=T.SP_S, pady=1)
            _L(r, text="%d" % n, font=self.f.mono_semi, fg=T.GOLD, bg=T.PANEL_2, width=2, anchor="nw").pack(side="left", anchor="n")
            _L(r, text=testo, font=self.f.corpo, fg=T.TEXT, bg=T.PANEL_2, anchor="w", justify="left", wraplength=LARGO - 60).pack(
                side="left", fill="x")
            self.w["passo:%d" % n] = testo

    def _campi_riga(self, col, campi, azioni):
        box = tk.Frame(col, bg=T.BG)
        box.pack(fill="x", pady=(T.SP_S, 0))
        principale = next((i for i, _, ok in azioni if ok and i == "avvia"), None)
        primo = None
        for cid, etichetta, _ in campi:
            r = tk.Frame(box, bg=T.BG)
            r.pack(side="left", padx=(0, T.SP_XL))
            _L(r, text=etichetta, font=self.f.piccolo, fg=T.MUTED, bg=T.BG, anchor="w").pack(anchor="w")
            cornice = tk.Frame(r, bg=T.FIELD, highlightthickness=1, highlightbackground=T.LINE_STRONG, highlightcolor=T.BLUE)
            cornice.pack(anchor="w", pady=(2, 0))
            e = tk.Entry(cornice, textvariable=self._campi[cid], font=self.f.campo, width=8, bg=T.FIELD, fg=T.TEXT, bd=0,
                         insertbackground=T.TEXT, highlightthickness=0, relief="flat", selectbackground="#2E4B63")
            e.pack(padx=T.SP_S, pady=T.SP_XS)
            e.bind("<FocusIn>", lambda ev, f=cornice: f.configure(highlightbackground=T.BLUE))
            e.bind("<FocusOut>", lambda ev, f=cornice: f.configure(highlightbackground=T.LINE_STRONG))
            if principale:
                e.bind("<Return>", lambda ev, a=principale: self._azione(a))
            self.w["campo:" + cid] = e
            primo = primo or e
        if primo is not None:
            primo.focus_set()

    def _bottoni(self, col, v, piccoli_dopo_il_primo=False):
        bott = tk.Frame(col, bg=T.BG)
        bott.pack(fill="x", pady=(T.SP_M, T.SP_S))
        azioni = v["azioni"]
        primario = T.primario(azioni)
        for n, (aid, etichetta, attiva) in enumerate(azioni):
            tipo = "pericolo" if aid == "interrompi" else "primario" if aid == primario else "secondario"
            font = self.f.piccolo if (piccoli_dopo_il_primo and n) else self.f.corpo_semi
            if piccoli_dopo_il_primo and n == 1:
                tk.Frame(bott, bg=T.BG, width=T.SP_L).pack(side="left")
            b = Bottone(bott, etichetta, lambda a=aid: self._azione(a), tipo, font, T.BG)
            b.configure(state="normal" if attiva else "disabled")
            b.pack(side="left", padx=(0, T.SP_S), pady=T.SP_XS)
            self.w["azione:" + aid] = b

    def _scelta(self, col, s):
        """La schermata iniziale: a sinistra Base sopra e Rapporto sotto; al centro l'anteprima grande con sotto il
        rapporto vero e le misure del file; a destra, una sotto l'altra e larghe quanto lo spazio, la tabella menu della camera -> file
        (MB/s veri, con la «i») e quella del peso del file. Sotto: formato e «da provare in camera», il pacchetto, l'indicatore."""
        riga = tk.Frame(col, bg=T.BG)
        riga.pack(fill="x", pady=(T.SP_XS, T.SP_M))
        sx = tk.Frame(riga, bg=T.BG)
        sx.pack(side="left", anchor="n", padx=(0, T.SP_XXL))
        for n, (chiave, titolo, voci, scelto) in enumerate(s["menu"]):
            box = tk.Frame(sx, bg=T.BG)
            box.pack(fill="x", anchor="w", pady=(T.SP_L if n else 0, 0))
            _L(box, text=_t(titolo).upper(), font=self.f.sezione, fg=T.MUTED, bg=T.BG, anchor="w").pack(fill="x")
            testo = _t(next(e for k, e, _ in voci if k == scelto)) + "   ▾"
            menu = tk.Menu(self.root, tearoff=0, bg=T.PANEL, fg=T.TEXT, activebackground=T.LINE, activeforeground=T.TEXT,
                           disabledforeground=T.DIM, font=self.f.corpo, bd=0)
            for k, e, ok in voci:
                menu.add_command(label=("✓  " if k == scelto else "     ") + _t(e), state="normal" if ok else "disabled",
                                 command=lambda a="%s:%s" % (chiave, k): self._azione(a))
            b = Bottone(box, testo, None, "secondario", self.f.corpo_semi, T.BG)
            b.comando = lambda b=b, m=menu: m.tk_popup(b.c.winfo_rootx(), b.c.winfo_rooty() + b.c.winfo_height())
            b.pack(anchor="w", pady=(T.SP_XS, 0))
            self.w["menu:" + chiave] = b
            self.w["voci:" + chiave] = [(k, e, ok) for k, e, ok in voci]
            self.w["scelto:" + chiave] = scelto
        dx = tk.Frame(riga, bg=T.BG)                       # le due tabelle a destra, una sotto l'altra, larghe quanto lo spazio
        dx.pack(side="left", anchor="n", padx=(T.SP_XXL, 0))      # larga quanto le colonne (COLONNE_TAB), le due tabelle uguali
        _L(dx, text=T.t("MENU DELLA CAMERA  →  FILE"), font=self.f.sezione, fg=T.MUTED, bg=T.BG, anchor="w").pack(fill="x")
        tab = Scheda(dx, margine=T.SP_S, adatta=True)
        tab.pack(fill="x", pady=(T.SP_XS, 0))
        pesi = dict(s.get("peso") or [])
        self.w["peso"] = {}
        g = tk.Frame(tab.dentro, bg=T.PANEL)               # colonne distribuite su tutta la larghezza
        g.pack(fill="x", padx=T.SP_S)
        for j, larga in enumerate((0, COLONNE_TAB[0], COLONNE_TAB[0], 0)):
            g.grid_columnconfigure(j, minsize=larga)
        for n, (menu_cam, esce) in enumerate(s["tabella"]):
            _L(g, text="menu HS " + menu_cam, font=self.f.tabella, fg=T.GOLD, bg=T.PANEL, anchor="w").grid(row=n, column=0, sticky="w", pady=1)
            pz = pesi.get(menu_cam)
            # i MB/s veri al posto dei Mbit/s; la «i» spiega da dove vengono (300 ÷ 8, non 100 ÷ 8)
            # Best: la trasformazione del kit (50M -> 150M); Classic: il valore normale della camera, evidenziato «XAVC HS»
            if pz:                                         # «→ H.265 XAVC HS 4:2:2 300 Mbit»; Classic in arancione
                dice = "→   H.265 XAVC HS %s %d Mbit" % (pz["esce"], pz["mbit"])
                colore = T.AMBER if pz["classic"] else T.TEXT
            else:
                dice, colore = "→   " + esce, T.TEXT
            _L(g, text=dice, font=self.f.tabella, fg=colore, bg=T.PANEL,
                     anchor="w").grid(row=n, column=1, sticky="w", padx=(T.SP_XXL, 0))
            if pz:
                _L(g, text="%s MB/s" % pz["mb_s"], font=self.f.tabella, fg=T.TEXT, bg=T.PANEL, anchor="e").grid(row=n, column=2, sticky="e")
                i = _L(g, text="ⓘ", font=self.f.corpo, fg=T.GOLD, bg=T.PANEL, cursor="question_arrow")
                i.grid(row=n, column=3, sticky="e", padx=(T.SP_L, 0))
                Suggerimento(i, pz["info"], self.f.piccolo)
                self.w["peso"][menu_cam] = pz
        if self.w["peso"]:                                 # la tabella di riferimento: quanto pesa, uguale in ogni formato
            _L(dx, text=T.t("PESO DEL FILE, UGUALE IN OGNI FORMATO") + ("  ·  CLASSIC, XAVC HS" if s.get("classic") else "  ·  BEST"),
                     font=self.f.sezione, fg=T.AMBER if s.get("classic") else T.MUTED, bg=T.BG, anchor="w").pack(fill="x", pady=(T.SP_L, 0))
            tab2 = Scheda(dx, margine=T.SP_S, adatta=True)
            tab2.pack(fill="x", pady=(T.SP_XS, 0))
            g2 = tk.Frame(tab2.dentro, bg=T.PANEL)
            g2.pack(fill="x", padx=T.SP_S)
            for j, larga in enumerate((0,) + (COLONNE_TAB[1],) * 4):
                g2.grid_columnconfigure(j, minsize=larga)
            for n, (menu_cam, pz) in enumerate(self.w["peso"].items()):
                _L(g2, text="menu HS " + menu_cam, font=self.f.tabella, fg=T.GOLD, bg=T.PANEL, anchor="w").grid(row=n, column=0, sticky="w", pady=1)
                for j, testo in enumerate(("%s MB/s" % pz["mb_s"], "%s GB/min" % pz["gb_min"], "%s GB/%s" % (pz["gb_ora"], T.t("ora")),
                                           T.t("scheda") + " " + pz["scheda"]), 1):
                    _L(g2, text=testo, font=self.f.tabella, fg=T.VALUE, bg=T.PANEL, anchor="e").grid(row=n, column=j, sticky="e")
        if s.get("anteprima"):                             # l'anteprima alta quanto la colonna delle tabelle
            self.root.update_idletasks()
            for sc in (tab, locals().get("tab2")):
                if sc is not None:
                    sc.adegua()
            self.root.update_idletasks()
            self._anteprima(riga, s["anteprima"], altezza=dx.winfo_reqheight(), prima_di=dx)
        info = tk.Frame(col, bg=T.BG)
        info.pack(fill="x", pady=(0, T.SP_XS))
        formato = s["riga"].replace("  ·  da provare in camera", "")       # la riga del motore è in italiano: si toglie prima di tradurre
        if s.get("anteprima") and formato.startswith(s["anteprima"]["misure"] + "  ·  "):   # le misure sono già sotto l'anteprima
            formato = formato[len(s["anteprima"]["misure"]) + 5:]
        # nel font del testo: il monospaziato in grassetto, con la scala di Windows, disegna male la «p» (23.98p)
        _L(info, text=formato, font=self.f.corpo_semi, fg=T.VALUE, bg=T.BG).pack(side="left")
        # niente «da provare in camera» e niente «Il pacchetto carica: ...»: l'app è un software, non una spiegazione
        self.w["riga_scelta"] = s["riga"]
        self.w["tabella"] = list(s["tabella"])
        if s.get("indicatore"):
            testo, valore = s["indicatore"]
            var = tk.BooleanVar(value=bool(valore))
            sp = Spunta(col, testo, var, lambda: self._azione("indicatore"), self.f, T.BG)
            sp.pack(fill="x", pady=(T.SP_S, 0))
            self.w["opzione:indicatore"] = sp
        if s.get("motivo"):
            self._riga_segnata(col, s["motivo"], "arancio")

    def _anteprima(self, riga, a, altezza=None, prima_di=None):
        """Al centro, fra i menu e le tabelle: il 3:2 pieno della base (tratteggio) e il file scelto (pieno, centrato in altezza), con dentro
        le misure del file. Alta quanto la colonna delle tabelle (altezza, in pixel, titolo compreso)."""
        box = tk.Frame(riga, bg=T.BG)
        box.pack(side="left", anchor="n", **({"before": prima_di} if prima_di is not None else {}))
        titolo = _L(box, text=T.t("ANTEPRIMA"), font=self.f.sezione, fg=T.MUTED, bg=T.BG, anchor="w")
        titolo.pack(fill="x")
        try:
            A = max(180, int(altezza or 0) - titolo.winfo_reqheight() - T.SP_XS - 2 - 2 * MARGINE_GDI_Y * NITIDA)
        except Exception:                                  # anche con il Tk finto dei test (MagicMock)
            A = 260
        L = A * 3 // 2                                     # 3:2
        c = tk.Canvas(box, width=L + 2, height=A + 2, bg=T.BG, highlightthickness=0, bd=0)
        c.pack(anchor="w", pady=(T.SP_XS, 0))
        (fw, fh), (pw, ph) = a["file"], a["pieno"]
        k = min(L / pw, A / ph)
        ow, oh = pw * k, ph * k
        x0, y0 = 1 + (L - ow) / 2, 1 + (A - oh) / 2
        c.create_rectangle(x0, y0, x0 + ow, y0 + oh, outline=T.LINE_STRONG, fill=T.BG, dash=(3, 3))
        iw, ih = min(fw * k, ow), min(fh * k, oh)
        xi, yi = x0 + (ow - iw) / 2, y0 + (oh - ih) / 2
        c.create_rectangle(xi, yi, xi + iw, yi + ih, outline=T.GOLD, fill="#3A3322")
        # le misure del file DENTRO l'anteprima, al centro; il rapporto è già nel menu «Rapporto»
        c.create_text(xi + iw / 2, yi + ih / 2, text=a["misure"], font=self.f.voce, fill=T.VALUE)
        self.w["anteprima"] = (a["misure"], a["rapporto"], (round(xi), round(yi), round(xi + iw), round(yi + ih)))

    def _prove(self, col, prove):
        """«Prove in camera»: le voci di prova di fasce.json (diagnostiche, non formati), piccole, una riga di spiegazione ciascuna."""
        self._sezione(col, "Prove in camera", pady=(T.SP_M, T.SP_XS))
        for q in prove:
            r = tk.Frame(col, bg=T.BG)
            r.pack(fill="x", pady=(0, T.SP_XS))
            b = Bottone(r, q["titolo"], lambda a="profilo:" + q["id"]: self._azione(a), "secondario", self.f.piccolo, T.BG)
            b.configure(state="normal" if q["attivo"] else "disabled")
            b.pack(side="left", anchor="n")
            testo = q["spiegazione"] + ("  " + q["motivo"] if q["motivo"] else "")
            _L(r, text=testo, font=self.f.piccolo, fg=T.MUTED, bg=T.BG, anchor="w", justify="left", wraplength=LARGO - 420).pack(
                side="left", fill="x", padx=(T.SP_S, 0))
            self.w["azione:profilo:" + q["id"]] = b

    def _opzionali(self, col, opzionali):
        """«Opzionali»: i passi a parte (card speed, playback fix, NRT XML quando il kit l'ha), ognuno con «Applica» e «Togli». Non
        fanno parte del giro: il pacchetto parte senza."""
        self._sezione(col, "Opzionali (a parte dal pacchetto, a tuo rischio)", pady=(T.SP_M, T.SP_XS))
        for q in opzionali:
            r = tk.Frame(col, bg=T.BG)
            r.pack(fill="x", pady=(0, T.SP_XS))
            for aid, etichetta, attiva in q["azioni"]:
                b = Bottone(r, etichetta, lambda a=aid: self._azione(a), "secondario", self.f.piccolo, T.BG)
                b.configure(state="normal" if attiva else "disabled")
                b.pack(side="left", anchor="n", padx=(0, T.SP_XS))
                self.w["azione:" + aid] = b
            testo = _t(q["testo"]) + ("  (" + _t("applicato") + ")" if q["su"] else "")
            if q["nota"]:
                testo += "\n" + _t(q["nota"])
            _L(r, text=testo, font=self.f.piccolo, fg=T.VALUE if q["su"] else T.MUTED, bg=T.BG, anchor="w", justify="left",
               wraplength=LARGO - 420).pack(side="left", fill="x", padx=(T.SP_S, 0))
            self.w["opzionale:" + q["id"]] = testo

    def _avvisi_riga(self, col, avvisi):
        """Gli avvisi fissi in una riga sola, in fondo (i titoli; il testo intero è nella guida e nelle altre schermate)."""
        _L(col, text="  ·  ".join(_t(t) for t, _ in avvisi), font=self.f.piccolo, fg=T.AMBER, bg=T.BG, anchor="w", justify="left",
                 wraplength=LARGO).pack(fill="x", pady=(T.SP_M, 0))
        for n, (titolo, _) in enumerate(avvisi):
            self.w["avviso:%d" % n] = titolo

    def _altre(self, col, titolo, altre):
        """Le scelte di un altro profilo (verifica o ritorno): bottoni piccoli in griglia, perché con le fasce sono una ventina."""
        self._sezione(col, titolo, pady=(T.SP_S, T.SP_XS))
        griglia = tk.Frame(col, bg=T.BG)
        griglia.pack(fill="x", pady=(0, T.SP_S))
        larghezza = self.root.winfo_width()
        ncol = max(2, 2 * T.colonne(larghezza - 2 * T.SP_XL if isinstance(larghezza, int) and larghezza > 100 else 1080))
        for c in range(ncol):
            griglia.columnconfigure(c, weight=1, uniform="altre")
        for n, (aid, etichetta, attiva) in enumerate(altre):
            b = Bottone(griglia, etichetta, lambda a=aid: self._azione(a), "secondario", self.f.piccolo, T.BG)
            b.configure(state="normal" if attiva else "disabled")
            b.grid(row=n // ncol, column=n % ncol, sticky="w", padx=(0, T.SP_XS), pady=1)
            self.w["azione:" + aid] = b

    def _formati(self, col, formati):
        self._sezione(col, "Formati della lista (formati.json): verde = registrato in camera, ambra = da provare in camera")
        r = tk.Frame(col, bg=T.BG)
        r.pack(fill="x", pady=(0, T.SP_S))
        for fmt in formati:
            testo = fmt["nome"] + {"open gate": " open gate", "stock": " stock"}.get(fmt["stato"], "")
            Chip(r, testo, T.COLORE_FORMATO.get(fmt["stato"], "spento"), self.f.badge, T.BG).pack(side="left", padx=(0, T.SP_XS))
            self.w["formato:" + fmt["nome"]] = fmt["stato"]

    def _avvisi(self, col, avvisi):
        s = Scheda(col, margine=T.SP_S, riempi=T.AMBER_BG, bordo=T.AMBER_BG)
        s.pack(fill="x", pady=(T.SP_S, T.SP_S))
        for n, (titolo, testo) in enumerate(avvisi):
            r = tk.Frame(s.dentro, bg=T.AMBER_BG)
            r.pack(fill="x", padx=T.SP_S, pady=1)
            _L(r, text=titolo, font=self.f.corpo_semi, fg=T.AMBER, bg=T.AMBER_BG, anchor="nw").pack(side="left", anchor="n")
            _L(r, text=testo, font=self.f.corpo, fg=T.TEXT, bg=T.AMBER_BG, anchor="w", justify="left", wraplength=LARGO - 280).pack(
                side="left", fill="x", padx=(T.SP_S, 0))
            self.w["avviso:%d" % n] = titolo

    def _grande(self, col, testo, colore):
        t = T.tinta(colore)
        s = Scheda(col, riempi=t["pieno"], bordo=t["pieno"], margine=T.SP_M)
        s.pack(fill="x", pady=(0, T.SP_S))
        self._segno(s.dentro, colore, t["inchiostro"], t["pieno"]).pack(side="left", padx=(0, T.SP_M))
        g = _L(s.dentro, text=testo, font=self.f.grande, fg=t["inchiostro"], bg=t["pieno"], wraplength=LARGO - 100, justify="left", anchor="w")
        g.pack(side="left", fill="x", expand=True)
        self.w["grande"] = g

    def _segno(self, padre, colore, inchiostro, fondo):
        """Il segno accanto alla scritta grande, così lo stato non è solo un colore: spunta, croce o orologio."""
        L = 34
        c = tk.Canvas(padre, width=L, height=L, bg=fondo, highlightthickness=0, bd=0)
        c.create_oval(2, 2, L - 2, L - 2, outline=inchiostro, width=2)
        if colore == "verde":
            c.create_line(10, 18, 15, 23, 25, 12, fill=inchiostro, width=3, capstyle="round", joinstyle="round")
        elif colore == "rosso":
            c.create_line(12, 12, 22, 22, fill=inchiostro, width=3, capstyle="round")
            c.create_line(22, 12, 12, 22, fill=inchiostro, width=3, capstyle="round")
        else:
            c.create_line(L // 2, L // 2, L // 2, 9, fill=inchiostro, width=3, capstyle="round")
            c.create_line(L // 2, L // 2, 24, L // 2, fill=inchiostro, width=3, capstyle="round")
        return c

    def _riga_segnata(self, padre, testo, colore):
        """Una riga che conta (rossa, ambra, verde): una barra del suo colore a sinistra, su un fondo tenue."""
        t = T.tinta(colore)
        r = tk.Frame(padre, bg=t["tenue"])
        r.pack(fill="x", pady=2)
        tk.Frame(r, bg=t["pieno"], width=3).pack(side="left", fill="y")
        self._label(r, testo, colore, font=self.f.corpo_semi, bg=t["tenue"], wrap=LARGO - 40).pack(side="left", fill="x", padx=T.SP_M,
                                                                                               pady=T.SP_XS)

    def _aggiorna_avvia(self):
        b = self.w.get("azione:avvia")
        if b is not None and self._campi:
            pronta = self._avvia_pronta and all(x.get() for x in self._spunte.values())
            b.configure(state="normal" if pronta and all(x.get() for x in self._campi.values()) else "disabled")

    def _aggiorna_avanti(self):
        b = self.w.get("azione:avanti")
        if b is not None and self._spunte:
            b.configure(state="normal" if all(x.get() for x in self._spunte.values()) else "disabled")
        self._aggiorna_avvia()                             # con le condizioni e i campi nella stessa schermata

    def _nota(self, testo):
        self.log.configure(state="normal")
        self.log.insert("end", "[app] " + testo + "\n", "app")
        self.log.see("end")
        self.log.configure(state="disabled")

    # ------------------------------------------------------------ i tasti

    def _azione(self, aid):
        try:
            if aid == "avvia" and self._campi:
                valori = tuple(self.w["campo:" + c].get() for c in self._campi)     # il testo nei campi, così com'è
                self.m.azione(aid, testo=valori if len(valori) > 1 else valori[0],
                              spunte={i: bool(x.get()) for i, x in self._spunte.items()} or None,
                              opzioni={i: bool(x.get()) for i, x in self._opzioni.items()} or None)
            elif aid == "avanti" and self._spunte:
                self.m.azione(aid, spunte={i: bool(x.get()) for i, x in self._spunte.items()},
                              opzioni={i: bool(x.get()) for i, x in self._opzioni.items()})
            elif aid == "interrompi":
                if not self.m.puo_interrompere():
                    _mb("showinfo", ("Non ora"), "Un passo è in corso: non si può interrompere adesso.", parent=self.root)
                    return
                testo = ("Il kit sembra aspettare una risposta che l'app non conosce. Se stava davvero aspettando non ha mandato niente; "
                         "se stava ancora lavorando, il passo in corso può restare a metà (batteria fuori 10 secondi).")
                if _mb("askyesno", ("Interrompere?"), testo + "\n\nInterrompere?", parent=self.root):
                    self.m.azione("interrompi")
            else:
                self.m.azione(aid)
        except (RuntimeError, TypeError) as exc:
            _mb("showinfo", ("Non ora"), str(exc), parent=self.root)
        self._chiave = None
        self._ridisegna()

    def chiudi(self):
        c = self.m.richiesta_chiusura()
        if c == "libera":
            self.root.destroy()
        elif c == "aspetta":
            if _mb("askyesno", ("Chiudere?"), "Il kit aspetta una tua risposta: chiudere lo ferma senza mandare niente. Chiudere?",
                                   parent=self.root):
                try:
                    self.m.interrompi()
                except RuntimeError as exc:
                    _mb("showinfo", ("Non ora"), str(exc), parent=self.root)
                    return
                self.root.destroy()
        else:
            if _mb("askyesno", ("Il kit sta lavorando"), "Il kit sta lavorando con la camera. Non lo interrompo.\n\nSe confermi, la "
                                   "finestra si nasconde e l'app si chiude appena il kit finisce. Nascondere la finestra?", parent=self.root):
                self.m.chiudi_appena_sicuro = True
                self.root.withdraw()


def avvia(motore):
    app = App(motore)
    if motore.mac():                                  # la password per sudo, una volta per giro (motore._avvia_giro)
        from tkinter import simpledialog
        motore.chiedi_password = lambda: simpledialog.askstring(
            _t("Password del Mac"), _t("La password del tuo utente del Mac (per sudo: prendere la camera al driver USB del Mac). Serve solo "
                                       "per questo giro."), show="*", parent=app.root)
    app.root.mainloop()
    return 0
