"""Il rapporto orizzontale 3/2 (J5/J6), il lato sensore della T2 (nato come prova diagnostica T1 dei formati stretti).

  python -I -B windows/tools/stretti/costruisci_t1.py               scrive il design e l'intestazione
  python -I -B windows/tools/stretti/costruisci_t1.py --controlla   li rifà e li confronta con quelli del repo (esce con 1 se differiscono)
  python -I -B windows/tools/stretti/costruisci_t1.py --dump <cartella con le CT6_*>   in più legge i dump veri (solo lettura) e stampa
                                                                    cosa dicono dei byte che T1 guarda; l'esito non entra nel design

Cosa costruisce: il passo J5/J6 (readcheck.c livelli 6005/6006 = il codice di 105/106, cioè W5/W6, già girato in camera) SOPRA
l'open gate applicato (L5, variante A, NTSC). Cambia soltanto due byte in ognuno dei cinque record memorizzati dei modi 4K, +0x4 e +0x5:
il rapporto di campionamento orizzontale, da 1/1 (come in tutti i dump veri) a 3/2. Il rapporto verticale (+0x6/+0x7 = 27/32 dell'open
gate), il sensore, le tabelle, i record d'immagine, l'uscita e l'encoder restano quelli dell'open gate.

Scrive:
  windows/tools/modding/designs/hratio32_og_fx30_v1.json
  windows/tools/camera_tests/CT6_memory_read_check/helper/expected_w5_hratio32_og_fx30_v1.h

L'intestazione è quella di gen_fx30_s1plus.w5_header (la stessa forma e lo stesso generatore di W5) più quattro definizioni: STRETTI_DESIGN
(senza, readcheck.c non compila 6005/6006) e i testi del rapporto (W5_WHAT, W5_NEITHER). Le guardie:
  - i 9 siti di L5 come L5 li lascia (le stesse di W5, prese da ogsq_fx30_v2.json e confrontate con expected_sites_ogsq_fx30_v2.h);
  - in ogni record, i 24 byte che L5 scrive, con i valori NTSC applicati (gli stessi di rec_new[..][0] di expected_sites_ogsq_fx30_v2.h).
I siti: +0x4 +0x5 di ogni record, «da» 01 01 (L5 applicato) «a» 03 02. I nomi from_ntsc_applied / to_pal_applied sono quelli che il
generatore di W5 vuole: qui vogliono dire 1/1 e 3/2.
"""
import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
DES = TOOLS / "modding" / "designs"
CT6 = TOOLS / "camera_tests" / "CT6_memory_read_check"
HELPER = CT6 / "helper"
GEN = CT6 / "helper_fx30" / "gen_fx30_s1plus.py"
NAME = "hratio32_og_fx30_v1"
DESIGN = DES / ("%s.json" % NAME)
HEADER = HELPER / ("expected_w5_%s.h" % NAME)
MODES = ("0x820", "0x880", "0x890", "0x8c0", "0x8d0")
SITE_OFFS = (0x4, 0x5)
FROM, TO = bytes([1, 1]), bytes([3, 2])           # orizzontale 1/1 -> 3/2 (numeratore a +0x4, come il verticale 27/32 ha 27 a +0x6)
LEVELS = {"apply": 6005, "put_back": 6006, "step_names": ["J5", "J6"]}


def gen():
    spec = importlib.util.spec_from_file_location("gen_fx30_s1plus", GEN)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def header_records(v2h):
    """rec_modes, rec_offs e rec_new[..][0] (NTSC) di expected_sites_ogsq_fx30_v2.h, l'intestazione dell'autore che L5 porta."""
    modes = re.search(r"rec_modes\[N_RECS\] = \{([^}]*)\}", v2h).group(1)
    offs = re.search(r"rec_offs\[REC_BYTES\] = \{([^}]*)\}", v2h).group(1)
    new = re.search(r"rec_new\[N_RECS\]\[REC_VARIANTS\]\[REC_BYTES\] = \{(.*?)\};", v2h, re.S).group(1)
    groups = re.findall(r"\{\s*\{([^}]*)\}\s*,\s*\{([^}]*)\}\s*\}", new)
    return ([int(x, 16) for x in modes.split(",")], [int(x, 16) for x in offs.split(",")],
            [bytes(int(x, 16) for x in g[0].split(",")) for g in groups])


def build():
    og = json.loads((DES / "ogsq_fx30_v2.json").read_text(encoding="utf8"))
    w5 = json.loads((DES / "s1plus24_sensor_fx30_v1.json").read_text(encoding="utf8"))
    v2h = (HELPER / "expected_sites_ogsq_fx30_v2.h").read_text(encoding="utf8")
    h_modes, h_offs, h_new = header_records(v2h)
    assert ["0x%x" % m for m in h_modes] == list(MODES) == list(og["stored_records"]), "i cinque modi di L5"
    proofs = []
    records = []
    for i, mode in enumerate(MODES):
        sr = og["stored_records"][mode]
        offs = [int(x, 16) for x in sr["offsets_that_differ"]]
        assert offs == h_offs, (mode, "le 24 posizioni di L5 nel JSON e nell'intestazione")
        assert not set(offs) & set(SITE_OFFS), mode          # L5 non tocca +0x4 +0x5: le guardie e i siti non si sovrappongono
        new = bytes.fromhex(sr["ntsc"]["design"])
        gb = bytes(new[o] for o in offs)
        assert gb == h_new[i], (mode, "i byte NTSC applicati del JSON e di rec_new dell'intestazione")
        for sy in ("ntsc", "pal"):                            # 1/1 nello stock e dopo L5, in entrambe le varianti
            for k in ("stock", "design"):
                b = bytes.fromhex(sr[sy][k])
                assert len(b) == 0x160 and b[SITE_OFFS[0]:SITE_OFFS[-1] + 1] == FROM, (mode, sy, k)
        assert new[6:8] == bytes([27, 32]), (mode, "il verticale dell'open gate")
        w = next(r for r in w5["records"] if r["mode"] == mode)
        if w["role"] != "site":                               # dove W5 guarda soltanto, le guardie sono identiche alle sue
            assert [int(x, 16) for x in w["guard_offsets"]] == offs and bytes.fromhex(w["guard_bytes"]) == gb, mode
        else:                                                 # dove W5 ha siti, le sue guardie contengono le 24 di L5 meno i suoi siti
            wg = dict(zip((int(x, 16) for x in w["guard_offsets"]), bytes.fromhex(w["guard_bytes"])))
            ws = {int(x, 16) for x in w["site_offsets"]}
            assert all(wg[o] == new[o] for o in offs if o not in ws) and all(o in ws for o in offs if o not in wg), mode
            assert ws & set(offs), mode                       # e W5 cambia byte che T1 guarda: T1 rifiuta sopra W5
        records.append({
            "mode": mode, "index": sr["index"], "address_on_the_dumps": w["address_on_the_dumps"], "role": "site",
            "guard_offsets": ["0x%x" % o for o in offs], "guard_bytes": gb.hex(),
            "site_offsets": ["0x%x" % o for o in SITE_OFFS], "from_ntsc_applied": FROM.hex(), "to_pal_applied": TO.hex(),
            "meaning": "from = 1/1 (L5 applied, as in every real dump), to = 3/2; the generator's key names are W5's",
            "fields": [{"offset": "0x4", "from": 1, "to": 3, "meaning": "horizontal sampling ratio, numerator"},
                       {"offset": "0x5", "from": 1, "to": 2, "meaning": "horizontal sampling ratio, denominator"}]})
    proofs.append("le 24 posizioni e i byte NTSC applicati di L5 (ogsq_fx30_v2.json) = rec_offs e rec_new[..][0] di expected_sites_ogsq_fx30_v2.h, nei 5 record")
    proofs.append("+0x4 +0x5 = 01 01 nello stock e nel design di L5, NTSC e PAL, nei 5 record; +0x6 +0x7 = 27/32 nel design")
    proofs.append("guardie dei record 0x820 0x880 0x890 identiche a quelle di W5; in 0x8c0 e 0x8d0 W5 cambia byte che T1 guarda (T1 rifiuta sopra W5)")
    d = {
        "design": NAME,
        "build": w5["build"],
        "title": "Narrow formats, diagnostic T1: the horizontal sampling ratio of the five 4K stored records 1/1 -> 3/2, on top of the applied NTSC open gate",
        "generated_by": "windows/tools/stretti/costruisci_t1.py",
        "status": "generated without the firmware files",
        "levels": LEVELS,
        "level_choice": ("6005/6006: 6000 + 100 k + n for the narrow formats on the 3.8K base (k = 0: this diagnostic; n = 5/6, the sensor "
                         "side). readcheck.c and the kit use 1-39, 105-108, 119/120, 141-148, 205-317, 405-437, 516/517, 616/617, 2000-2999 and "
                         "4000-4999: none in 6000-6999."),
        "on_top_of": {"design": "ogsq_fx30_v2", "step": "L5", "variant": "NTSC (60 Hz table)",
                      "state": "applied (the 9 sites as L5 leaves them, the 5 records NTSC design)"},
        "same_mechanism_as": "readcheck.c levels 105/106 (S1+ W5/W6, run on a camera): same code, built with this header",
        "chain": w5["chain"],
        "sources": {"records": "modding/designs/ogsq_fx30_v2.json stored_records (= expected_sites_ogsq_fx30_v2.h, checked here)",
                    "guard_sites": "ogsq_fx30_v2.json patches[].new (the 9 sites as L5 leaves them), the same as W5's"},
        "guard_sites": w5["guard_sites"],
        "records": records,
        "proofs": proofs,
        "not_touched": ["the 9 table/register sites of L5", "bytes +0x6 +0x7 (vertical 27/32) and every other byte L5 writes",
                        "records of the other 26 modes", "output size (L16), encoder (L19), screen (S16)"],
        "expected_on_the_camera": ("If the second stage follows the horizontal ratio as it follows the vertical one : it takes the centre 3968 x 3968 of the sensor field (5952 x 3/2 = 8928 'seen' columns, 16:9 of "
                                   "3348 rows = 5952 seen = 3968 real) and scales it into the 3840 x 2560 file: the picture is stretched 1.5 "
                                   "times in width (a circle becomes an ellipse 1.5 times wider than tall)."),
        "unknowns": ["Whether the camera's resize calculation (0xa8c274) reads +0x4/+0x5 of THIS record at all (no stock record has a "
                     "horizontal ratio above 1 with a vertical one below 1).",
                     "Whether the camera rewrites +0x4/+0x5 when Movie is entered (every real dump shows 1/1; the closing dump in Movie says).",
                     "Live view and focus frames with the cut (S16 is the open gate's)."],
    }
    g = gen()
    text = g.w5_header(d, og, v2h)
    lines = text.split("\n")
    assert lines[0].startswith("/* Generated by helper_fx30/gen_fx30_s1plus.py") and lines[1].startswith("/* S1+ sensor step")
    extra = ['#define STRETTI_DESIGN "%s"' % NAME,
             '#define W5_WHAT "the horizontal ratio 3/2 (bytes +0x4 +0x5) of "',
             '#define W5_NEITHER "!! holds neither 1/1 nor 3/2 at +0x4 +0x5; nothing is written\\n"']
    head = ["/* Generated by windows/tools/stretti/costruisci_t1.py (with helper_fx30/gen_fx30_s1plus.w5_header) from modding/designs/%s.json "
            "(FX30 6.01). Do not edit. */" % NAME,
            "/* Narrow formats, diagnostic T1: step J5/J6 (readcheck.c levels 6005/6006, the code of 105/106). On top of ogsq_fx30_v2 applied "
            "(NTSC). Sites: +0x4 +0x5 of the five 4K stored records, 01 01 <-> 03 02 (the generator's 'ntsc'/'pal' arrays: 1/1 and 3/2). */"]
    text = "\n".join(head + extra + lines[2:])
    return d, text


def dump_check(root):
    """Solo lettura: dai readcheck_result.txt delle cartelle CT6_* di `root`, i byte +0x4..+0x7 dei cinque record e, dove L5 è applicato
    (+0x6 +0x7 = 27/32), se i 24 byte di L5 sono quelli che T1 vuole come guardie. Stampa e basta."""
    d, _t = build()
    want = {r["mode"]: ([int(x, 16) for x in r["guard_offsets"]], bytes.fromhex(r["guard_bytes"])) for r in d["records"]}
    n = 0
    for f in sorted(Path(root).glob("CT6_*/readcheck_result.txt")):
        t = f.read_bytes().decode("utf8", "replace")
        recs = dict(re.findall(r"^other stored_record_(0x[0-9a-f]+) ([0-9a-f]+)", t, re.M))
        if set(recs) != set(MODES):
            continue
        n += 1
        out = []
        for m in MODES:
            b = bytes.fromhex(recs[m])
            offs, gb = want[m]
            tag = "%s %d/%d %d/%d" % (m, b[4], b[5], b[6], b[7])
            if b[6:8] == bytes([27, 32]):
                tag += " L5:%s" % ("uguali" if bytes(b[o] for o in offs) == gb else "DIVERSI")
            out.append(tag)
        print("%s  %s" % (f.parent.name, "  ".join(out)))
    print("%d letture con i cinque record" % n)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--controlla", action="store_true")
    ap.add_argument("--dump", help="cartella con le CT6_* (solo lettura)")
    a = ap.parse_args(argv)
    d, text = build()
    js = json.dumps(d, indent=1, ensure_ascii=False) + "\n"
    if a.controlla:
        ok = DESIGN.is_file() and DESIGN.read_text(encoding="utf8") == js and HEADER.is_file() and HEADER.read_text(encoding="utf8") == text
        print("design e intestazione: %s" % ("UGUALI a quelli del repo" if ok else "DIVERSI"))
        if a.dump:
            dump_check(a.dump)
        return 0 if ok else 1
    DESIGN.write_text(js, encoding="utf8", newline="\n")
    HEADER.write_text(text, encoding="utf8", newline="\n")
    print("scritto", DESIGN)
    print("scritto %s (sha256 %s)" % (HEADER, hashlib.sha256(text.encode("utf8")).hexdigest()[:16]))
    if a.dump:
        dump_check(a.dump)
    return 0


if __name__ == "__main__":
    sys.exit(main())
