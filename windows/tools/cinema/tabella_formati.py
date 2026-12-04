"""Genera FORMATI-CINEMA.md e formati.json (ritagli dei formati cinema sul fotogramma della FX30).

Uso: python tabella_formati.py [--sorgente 3840x2560] [--multiplo 2] [--uscita CARTELLA]
Senza --sorgente le tabelle coprono 3840x2560 (open gate del kit), 5760x3840 (5.7K sperimentale) e, solo come riferimento,
la finestra del sensore 5952x3968 (non e' un file registrabile; solo sferico).
I formati si chiamano col solo rapporto: 2.39, 2, 1.78 (16:9), 1.33 (4:3), 1.9 (DCI 256:135).
Convenzioni di calcolo: vedi formati.py (ritaglio centrato, arrotondato verso il basso).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import formati as F  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
NOTE_SORGENTE = {"3840x2560": "open gate del kit (3:2)",
                 "5760x3840": "modalita' sperimentale del repo a monte (3:2), non verificata sulla camera",
                 "5952x3968": "finestra del sensore, SOLO riferimento: NON e' un file registrabile (3:2)"}


def tabella_md(sorgente, squeeze, multiplo):
    W, H = F.parse_sorgente(sorgente)
    righe = F.tutti(sorgente, squeeze, multiplo)
    rd = righe[0]["rapporto_desqueezato"]
    out = ["### %dx%d, squeeze %gx (desqueezato %.4g)" % (W, H, squeeze, rd), "",
           "| Formato | Ritaglio (sorgente) | Offset x,y | Taglio | Errore rapporto | Area usata | Desqueezato | 3840 | 4096 | 1920 |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for r in righe:
        c = r["consegna"]
        out.append("| %s | %d x %d | %d, %d | %s | %+.3f%% | %.1f%% | %d x %d | %s | %s | %s |" % (
            (r["formato"], r["w"], r["h"], r["x"], r["y"], r["taglio"], r["errore_rapporto_pct"],
             r["area_pct"], r["desqueezato"][0], r["desqueezato"][1])
            + tuple("%d x %d" % tuple(c[str(L)]) for L in F.LARGHEZZE_CONSEGNA)))
    return "\n".join(out) + "\n"


def squeeze_di(sorgente):
    """La finestra del sensore e' solo riferimento: solo sferico."""
    return (1.0,) if F.parse_sorgente(sorgente) == F.parse_sorgente(F.SORGENTE_RIFERIMENTO) else F.SQUEEZE


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sorgente", help="WxH, es. 3840x2560 (predefinito: tutte e tre, v. sopra)")
    ap.add_argument("--multiplo", type=int, default=2, choices=F.MULTIPLI)
    ap.add_argument("--uscita", default=AQUI, help="cartella di uscita (predefinita: questa)")
    a = ap.parse_args(argv)
    sorgenti = [a.sorgente] if a.sorgente else list(F.SORGENTI)
    md = ["# Formati cinema sul fotogramma della FX30", "",
          "Generato da `tabella_formati.py` (multiplo %d). Non modificare a mano." % a.multiplo, "",
          "Il ritaglio e' in pixel del fotogramma registrato (squeezato, se l'obiettivo e' anamorfico), centrato e il piu'",
          "grande possibile, con w e h arrotondati verso il basso al multiplo %d (offset pari). L'errore di rapporto e'" % a.multiplo,
          "quello del ritaglio arrotondato rispetto al formato. Le colonne 3840/4096/1920 sono le dimensioni di consegna",
          "(larghezza pari, altezza pari piu' vicina) dopo il desqueeze. Convenzioni complete in `formati.py`.", "",
          "I formati sono il solo rapporto: 1 (1:1), 1.33 (4:3), 1.43 (IMAX), 1.5 (3:2), 1.66, 1.78 (16:9), 1.85, 1.9 (DCI 256:135 = 1.896),",
          "2, 2.1, 2.2, 2.35, 2.39, 2.4, 2.66. Con il fotogramma 3:2 il formato 1.5 e' il fotogramma pieno; 1.33 e 1 tagliano la larghezza.",
          "Le tre sorgenti: 3840x2560 (open gate del kit, il file registrato), 5760x3840 (modalita' 5.7K sperimentale del repo",
          "dell'autore) e, solo come riferimento, la finestra del sensore 5952x3968 (**non e' un file registrabile**).", ""]
    dati = []
    for s in sorgenti:
        W, H = F.parse_sorgente(s)
        nota = NOTE_SORGENTE.get("%dx%d" % (W, H), "")
        md += ["## Sorgente %dx%d%s" % (W, H, " - " + nota if nota else ""), ""]
        if "riferimento" in nota.lower():
            md += ["**Solo riferimento: %dx%d e' la finestra del sensore, NON un file registrabile.**" % (W, H), ""]
        for sq in squeeze_di(s):
            md += [tabella_md(s, sq, a.multiplo)]
            dati += F.tutti(s, sq, a.multiplo)
    os.makedirs(a.uscita, exist_ok=True)
    with open(os.path.join(a.uscita, "FORMATI-CINEMA.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(md))
    with open(os.path.join(a.uscita, "formati.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(dati, f, indent=1)
        f.write("\n")
    print("scritti FORMATI-CINEMA.md e formati.json in", a.uscita, "(%d righe)" % len(dati))


if __name__ == "__main__":
    main()
