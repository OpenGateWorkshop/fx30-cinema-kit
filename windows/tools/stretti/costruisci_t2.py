"""La T2 dei formati stretti: 1:1 a 2560 x 2560 sulla base 3.8K. Nessun file del firmware serve o viene letto.

  python -I -B windows/tools/stretti/costruisci_t2.py               scrive i due design e le due intestazioni
  python -I -B windows/tools/stretti/costruisci_t2.py --controlla   li rifà e li confronta con quelli del repo (esce con 1 se differiscono)
  [--e36 D] [--dump-stock D] [--dump-og D]   cartelle di letture vere della camera (facoltative): controlla i byte di partenza
                                             e prova sul PC i due salti di libmpr (emulazione); l'esito si stampa e non entra nei design

Cosa costruisce. T2 = sensore dell'open gate (L5) + J5 (il rapporto orizzontale 3/2 della prova T1, riuscita in camera) + un'uscita
e un encoder NUOVI a 2560 x 2560 + lo schermo dell'open gate (S16). Il sensore, i record e lo schermo non cambiano: qui ci sono solo
  SQ16 / SQ17  readcheck.c 6116 / 6117 (il codice di 16 / 17, cioè L16 / L17)  outsz2560sq_fx30_v1        uscita 3840x2160 -> 2560x2560
  SQ19 / SQ20  readcheck.c 6119 / 6120 (il codice di 19 / 20, cioè L19 / L20)  ogfile2560sq_hs_s_fx30_v1  encoder e MP4 a 2560x2560

COME, SENZA IL FIRMWARE. Ogni byte di partenza viene da design o intestazioni pubblicati dell'autore:
  - L19 (ogfile2560_hs_s_fx30_v2.json e la sua intestazione): le stesse voci, gli stessi blocchi, le altezze;
  - il 5.7K dell'autore (ogfile57r300m1_fx30_v4.json, copia identica a quella del ramo bitrate57-fx30): le larghezze negli stessi blocchi
    (descrittore +0x7e, profili +0x04, +0x34, +0x4c, +0x8a / +0x8e, righe di g_videoParamComb, larghezza della traccia MP4, gli id del PROF),
    con i loro byte «old» confrontati dall'autore con av-cam.bin e libmpr.so;
  - CODICE_E36: le poche parole di codice di libmpr.so intorno ai due salti nuovi (sotto), lette in una lettura vera della camera stock
    (E36) e scritte qui: con --e36 si ricontrollano su quella lettura.
Ogni byte d'arrivo è calcolato con una regola, e ogni regola è provata sui casi noti: con 3840 x 2560 ridà i byte nuovi di L19, con
5760 x 3840 ridà i byte nuovi del 5.7K dell'autore negli stessi campi (autoprova: esce con 1 se no).

I DUE SALTI NUOVI (libmpr.so). La voce stsd (0x221490) e l'aspetto dei pixel del PROF (0x2230b4) accettano solo le larghezze di Sony
(480, 640, 800, 1280, 1440, 1920, 3840, 4096, 7680): con 2560 la prima ritorna 2 (nessuna voce), la seconda 3. Il 5.7K dell'autore cambia il
confronto con 7680 in 5760; a 2560 quel confronto non si raggiunge (2560 < 3840 va sul ramo del 1920). Qui, in ognuna, il salto dopo il
confronto con 1920 (`b` al test comune) diventa un salto alla strada «accettata»: ogni larghezza fra 1441 e 3839 passa (1920 come prima,
2560 nuova), le altre fanno quello che facevano. Con --e36 le due funzioni girano sul PC (unicorn) sui byte veri, prima e dopo.
"""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
REPO = TOOLS.parents[1]
DES = TOOLS / "modding" / "designs"
CT6 = TOOLS / "camera_tests" / "CT6_memory_read_check"
HELPER = CT6 / "helper"

W, H = 2560, 2560                                   # il file di T2: 1:1
W0, H0 = 3840, 2160                                 # lo stock della classe 4K
NOME_USCITA = "outsz2560sq_fx30_v1"
NOME_ENC = "ogfile2560sq_hs_s_fx30_v1"
PASSI = {"SQ16": 6116, "SQ17": 6117, "SQ19": 6119, "SQ20": 6120}
SOGLIA_UNITA = 8847360                              # 4096 x 2160: sopra, la riga 3 dei tipi di unità (sito A0-unit di L19)
AV_VA = 0xFFFFFFC000000000

# Le parole di libmpr.so intorno ai due salti nuovi, lette nel dump E36 vero (file libmpr_mp4writer_libmpr_so_21f000.bin). Le altre guardie
# del codice sono quelle del 5.7K dell'autore (libmpr_code_guards di ogfile57r300m1_fx30_v4) e di L19.
CODICE_E36 = {
    # voce stsd 0x221490: ... cmp w0,#0x5a0 / b.hi -> 0x22151c: cmp w0,#0xf00; b.eq 0x22158c; b.hi 0x221530; cmp w0,#0x780; b 0x2214f8
    0x2214f8: "a0040054",     # b.eq #0x22158c            (il test comune: uguale -> accettata)
    0x2214fc: "40008052",     # mov w0, #2                (altrimenti: nessuna voce)
    0x221500: "c0035fd6",     # ret
    0x22151c: "1f003c71",     # cmp w0, #0xf00
    0x221520: "60030054",     # b.eq #0x22158c
    0x221524: "68000054",     # b.hi #0x221530
    0x221528: "1f001e71",     # cmp w0, #0x780
    0x22152c: "f3ffff17",     # b #0x2214f8               -> b #0x22158c (SITO)
    0x22158c: "00098052",     # mov w0, #0x48             (la strada accettata: 72 dpi nelle due risoluzioni, ritorna 0)
    0x221590: "bf1c0079",     # strh wzr, [x5, #0xe]
    # aspetto dei pixel del PROF 0x2230b4: ... b.hi -> 0x2230f0: cmp w1,#0xf00; b.eq 0x223118; b.hi 0x223104; cmp w1,#0x780; b 0x2230d4
    0x2230d4: "20020054",     # b.eq #0x223118
    0x2230d8: "60008052",     # mov w0, #3
    0x2230dc: "c0035fd6",     # ret
    0x2230f0: "3f003c71",     # cmp w1, #0xf00
    0x2230f4: "20010054",     # b.eq #0x223118
    0x2230f8: "68000054",     # b.hi #0x223104
    0x2230fc: "3f001e71",     # cmp w1, #0x780
    0x223100: "f5ffff17",     # b #0x2230d4               -> b #0x223118 (SITO)
    0x223118: "20008052",     # mov w0, #1                (1:1)
    0x22311c: "400000b9",     # str w0, [x2]
}


def b_imm(src, dst):
    """B (incondizionato) da src a dst."""
    d = (dst - src) // 4
    assert (dst - src) % 4 == 0 and -(1 << 25) <= d < (1 << 25)
    return struct.pack("<I", 0x14000000 | (d & 0x3FFFFFF))


def movz(rd, imm):
    assert 0 <= imm < 0x10000 and 0 <= rd < 31
    return struct.pack("<I", 0x52800000 | (imm << 5) | rd)


def carica(nome):
    return json.loads((DES / (nome + ".json")).read_text(encoding="utf8"))


hx = lambda b: ", ".join("0x%02x" % x for x in b)
ENT = re.compile(r"    \{ (0x[0-9a-f]+), (\d+), ([012]), \{ ([^}]*) \}, \{ ([^}]*) \} \},")


def voci_intestazione(text):
    """Le voci di un'intestazione mp: [(tabella, off, len, kind, stock, changed)]."""
    out, tab = [], None
    for line in text.splitlines():
        m = re.match(r"static const struct mp_site (mp_av|mp_lm)\[\]", line)
        if m:
            tab = "av" if m.group(1) == "mp_av" else "lm"
        m = ENT.match(line)
        if m:
            n = int(m.group(2))
            by = lambda s: bytes(int(x, 16) for x in s.split(","))[:n]
            out.append((tab, int(m.group(1), 16), n, int(m.group(3)), by(m.group(4)), by(m.group(5))))
    return out


# ------------------------------------------------------------------------------------------------ i campi delle misure (la regola)
def campo(nome, w, h):
    """I byte di un campo che porta le misure del file, per w x h. Ogni forma è quella di L19 (altezze) e del 5.7K (larghezze)."""
    if nome in ("desc+0x7e", "prof+0x04", "prof+0x8a", "prof+0x8e", "comb+0x04"):
        return struct.pack("<HH", w, h)                    # u16 larghezza, u16 altezza
    if nome == "prof+0x34":
        return struct.pack("<II", w, h)                    # u32 larghezza, u32 altezza
    if nome == "prof+0x4c":
        assert w * 3 % 2 == 0
        return struct.pack("<I", w * 3 // 2)               # u32 1,5 x larghezza (byte di una riga 4:2:0 a 8 bit)
    if nome == "clip":
        return struct.pack("<3I", w, h, 23)                # riga del formato clip: larghezza, altezza, codice 23 (L19)
    if nome == "traccia_h":
        return movz(6, h)                                  # movz w6, #altezza
    if nome == "traccia_w":
        return movz(7, w)                                  # movz w7, #larghezza
    raise AssertionError(nome)


# ------------------------------------------------------------------------------------------------ uscita (SQ16/SQ17)
def design_uscita(osz, dump_stock=None, dump_og=None, prove_dump=None):
    s = osz["sites"][0]
    assert s["ram_address"] == "0x155d444" and s["old"] == "000f7008" and s["new"] == "000f000a"
    enc = lambda w, h: struct.pack("<HH", w, h).hex()
    assert enc(3840, 2160) == s["old"] and enc(3840, 2560) == s["new"], "la forma della parola"
    assert W % 64 == 0 and H % 64 == 0, "due unità di scaler: larghezze multiple di 64; altezze multiple di 64"
    guardie = list(osz["guards"]) + [{"ram_address": "0x155d630", "bytes": "00000000",
                                     "note": "scaler unit count 0 (two units: widths multiple of 64), as read on the stock and open-gate dumps"}]
    for cart, want in ((dump_stock, s["old"]), (dump_og, s["new"])):
        if cart:
            b = (Path(cart) / "cp_sizetable_0155d000.bin").read_bytes()
            assert b[0x444:0x448].hex() == want
            for g in guardie:
                a = int(g["ram_address"], 16) - 0x155D000
                assert b[a:a + len(g["bytes"]) // 2].hex() == g["bytes"], (Path(cart).name, g)
            if prove_dump is not None:
                prove_dump.append("%s: la parola %s e le tre guardie (fra cui 0x155d630 = 0, due unità di scaler) come nel design" % (Path(cart).name, want))
    px = W * H * 3 // 2
    out = {k: osz[k] for k in ("build", "camera", "kind", "artifact", "emulated_image_sha256", "table", "precondition", "restore") if k in osz}
    out.update({
        "design": NOME_USCITA,
        "title": "Output size of the stock 4K size class: 3840x2160 to %dx%d (1:1), in the coprocessor's movie size table (RAM) (FX30 6.01): the narrow-format test T2" % (W, H),
        "generated_by": "windows/tools/stretti/costruisci_t2.py", "derived_from": {"design": osz["design"]},
        "status": "generated without the firmware files",
        "levels": {"apply": PASSI["SQ16"], "put_back": PASSI["SQ17"], "step_names": ["SQ16", "SQ17"]},
        "summary": {"sites": 1, "bytes": 4, "output_size": [W, H], "picture_bytes_%dx%d_at_1.5_bytes" % (W, H): px,
                    "stock_output_unit_bytes": osz["summary"]["stock_output_unit_bytes"],
                    "goes_with": ["ogsq_fx30_v2 (L5, the open gate's sensor side) and hratio32_og_fx30_v1 (J5, the horizontal ratio 3/2)",
                                  "no unit change: %d x %d (%d bytes at 1.5 bytes a pixel) is smaller than the stock 3840 x 2160; the output buffer id "
                                  "0x2d9 stays (a guard)" % (W, H, px),
                                  "the scaler's unit count stays 0 (two units): %d is a multiple of 64 (a guard)" % W]},
        "sites": [{"ram_address": s["ram_address"], "old": s["old"], "new": enc(W, H),
                   "note": "size class 3, second entry: output width and height 3840 x 2160 -> %d x %d [A7 IV 0x143c7bc]" % (W, H)}],
        "guards": guardie,
        "proofs": ["la parola (u16 larghezza, u16 altezza) riscritta con 3840 x 2560 ridà la parola di outsz2560_fx30_v1",
                   "%d e %d sono multipli di 64 (due unità di scaler; sul 5.7K solo altezze multiple di 64 registrano)" % (W, H)],
        "not_shown": ["anything on a camera", "whether the second stage cuts the 3/2 front end to %d columns centred as T1 showed, and the output "
                      "unit then scales it to %d x %d with square pixels" % (2891, W, H)],
    })
    return out


# ------------------------------------------------------------------------------------------------ encoder (SQ19/SQ20)
def basi(l19):
    """Da L19: {base del descrittore: nota}, {base del profilo: (chiave, hevc)}; la riga del formato clip; la riga 3 dei tipi di unità."""
    desc, prof = {}, {}
    for p in l19["patches"]:
        o, n = int(p["file_off"], 16), p["note"]
        if p["kind"] == "A1-desc":
            assert re.search(r": height -> 2560$", n), n
            desc[o - 0x80] = n
        elif p["kind"] == "A2-profile":
            m = re.match(r"profile key (\d+): raster height \+0x(06|38|8c) -> 2560$", n)
            assert m, n
            rel = int(m.group(2), 16)
            b = o - rel
            k, hevc = prof.get(b, (int(m.group(1)), False))
            assert k == int(m.group(1))
            prof[b] = (k, hevc or rel == 0x8C)
    assert len(desc) == 29 and len(prof) == 29
    return desc, prof


def siti_enc(l19, w, h):
    """I siti dell'encoder per w x h: [(tabella, off, nome del campo, nota)] con i byte (campo(...)). Le basi sono quelle di L19."""
    desc, prof = basi(l19)
    out = []
    for b, n in sorted(desc.items()):
        out.append(("av", b + 0x7E, "desc+0x7e", n.replace("height -> 2560", "raster +0x7e: %dx%d -> %dx%d" % (W0, H0, w, h))))
    for b, (k, hevc) in sorted(prof.items()):
        out.append(("av", b + 0x04, "prof+0x04", "profile key %d: raster +0x04 -> %dx%d" % (k, w, h)))
        out.append(("av", b + 0x34, "prof+0x34", "profile key %d: raster +0x34 -> %dx%d (u32)" % (k, w, h)))
        out.append(("av", b + 0x4C, "prof+0x4c", "profile key %d: +0x4c 1.5 x width: %d -> %d (rows for a first core +0x56 stay 0: one core)" % (k, W0 * 3 // 2, w * 3 // 2)))
        if hevc:
            out.append(("av", b + 0x8A, "prof+0x8a", "profile key %d (HEVC): raster +0x8a -> %dx%d" % (k, w, h)))
        else:
            out.append(("av", b + 0x8E, "prof+0x8e", "profile key %d (AVC): raster +0x8e -> %dx%d (as the 5.7K's; L19 leaves it: its height has no effect)" % (k, w, h)))
    clip = next(p for p in l19["patches"] if p["kind"] == "A3-clip")
    out.append(("av", int(clip["file_off"], 16), "clip", "clip-format row 1 (8192x4320, code 3; unused on this camera) -> %dx%d, code 23 (as L19)" % (w, h)))
    for p in l19["patches"]:
        if p["kind"] == "L1-comb":
            out.append(("lm", int(p["file_off"], 16) - 2, "comb+0x04", p["note"].replace("height 2160 -> 2560", "3840x2160 -> %dx%d" % (w, h))))
    for off, fmt in ((0x21FF68, "XAVC S 4K (AVC)"), (0x2200A0, "XAVC HS 4K (HEVC)")):
        out.append(("lm", off, "traccia_h", "MP4 track height, %s: 2160 -> %d (`mov w6, #0x870` -> `mov`)" % (fmt, h)))
        out.append(("lm", off + 4, "traccia_w", "MP4 track width, %s: 3840 -> %d (`mov w7, #0xf00` -> `mov`)" % (fmt, w)))
    return out


def siti_codice():
    """I siti di codice di libmpr.so che non portano misure: [(off, old, new, nota)]."""
    k19 = {int(p["file_off"], 16): p for p in carica("ogfile57r300m1_fx30_v4")["patches"]}
    out = []
    for off in (0x222AEC, 0x222F28, 0x222F74):      # gli id del PROF: la larghezza letta -> la costante 3840 (gli id UHD), come il 5.7K
        p = k19[off]
        out.append((off, bytes.fromhex(p["old"]), bytes.fromhex(p["new"]), p["note"] + " (as ogfile57r300m1_fx30_v4)"))
    out.append((0x22152C, bytes.fromhex(CODICE_E36[0x22152C]), b_imm(0x22152C, 0x22158C),
                "stsd entry set-up 0x221490: after its 1920 compare, `b 0x2214f8` (equal or return 2) -> `b 0x22158c` (the accepted path): every "
                "width from 1441 to 3839 builds an entry (1920 as before, %d new); the others as before" % W))
    out.append((0x223100, bytes.fromhex(CODICE_E36[0x223100]), b_imm(0x223100, 0x223118),
                "PROF pixel aspect 0x2230b4: after its 1920 compare, `b 0x2230d4` (equal or return 3) -> `b 0x223118` (1:1): every width from "
                "1441 to 3839 says square pixels (1920 as before, %d new); the others as before" % W))
    return out


def guardie_codice():
    """Le guardie del codice di libmpr.so intorno ai siti nuovi: [(off, bytes)]. Quelle del 5.7K dell'autore che non sono siti qui, più le
    parole di CODICE_E36 che non sono siti."""
    k19 = carica("ogfile57r300m1_fx30_v4")
    siti = {o for o, _, _, _ in siti_codice()} | {0x21FF68, 0x21FF6C, 0x2200A0, 0x2200A4}
    g = {}
    for x in k19["libmpr_code_guards"]:
        for y in x["guards"]:
            o = int(y["file_off"], 16)
            if 0x221000 <= o < 0x224000:                 # stsd e PROF (le guardie della traccia MP4 sono già in L19)
                g[o] = bytes.fromhex(y["bytes"])
    for p in k19["patches"]:                             # i confronti con 7680 del 5.7K: qui restano stock (guardie)
        o = int(p["file_off"], 16)
        if o in (0x221538, 0x22310C):
            g[o] = bytes.fromhex(p["old"])
    for o, v in CODICE_E36.items():
        if o not in siti:
            assert g.get(o, bytes.fromhex(v)) == bytes.fromhex(v), hex(o)
            g[o] = bytes.fromhex(v)
    return sorted(g.items())


def byte_pubblicati(h19_text):
    """I byte stock pubblicati: (tabella, off) -> byte, dall'intestazione di L19 (siti e guardie) e dal 5.7K dell'autore (old dei siti e guardie
    del codice). Dove dicono lo stesso byte devono essere uguali."""
    pubb = {}
    for tab, off, n, _kind, st, _ch in voci_intestazione(h19_text):
        for k in range(n):
            pubb[(tab, off + k)] = st[k]
    k19 = carica("ogfile57r300m1_fx30_v4")
    for p in k19["patches"]:
        t = "av" if p["binary"] == "av-cam.bin" else "lm"
        for k, x in enumerate(bytes.fromhex(p["old"])):
            assert pubb.setdefault((t, int(p["file_off"], 16) + k), x) == x, ("L19 e il 5.7K non dicono lo stesso byte stock", p["file_off"])
    for x in k19["libmpr_code_guards"]:
        for y in x["guards"]:
            for k, v in enumerate(bytes.fromhex(y["bytes"])):
                assert pubb.setdefault(("lm", int(y["file_off"], 16) + k), v) == v
    return pubb


def voci_enc(l19, h19_text):
    """Le voci dell'intestazione di SQ19/SQ20: [(tabella, off, len, kind, stock, changed, nota)]. Da quelle di L19: le guardie restano (tranne
    quelle che qui sono siti o li toccano), i siti di L19 lasciano il posto ai campi interi (larghezza e altezza), la riga 3 dei tipi di unità
    diventa una guardia; in più i campi nuovi, il codice e le sue guardie."""
    voci = voci_intestazione(h19_text)
    pubb = byte_pubblicati(h19_text)
    nuove = []
    for tab, off, nome, nota in siti_enc(l19, W, H):
        new = campo(nome, W, H)
        old = bytes(pubb[(tab, off + k)] for k in range(len(new)))       # KeyError: un byte stock che nessun design pubblicato dice
        assert old == campo(nome, W0, H0) or nome == "clip", (hex(off), nome, old.hex())
        nuove.append((tab, off, len(new), 1, old, new, nota))
    for off, old, new, nota in siti_codice():
        for k in range(len(old)):
            assert pubb.get(("lm", off + k), old[k]) == old[k]
        nuove.append(("lm", off, len(old), 1, old, new, nota))
    for off, b in guardie_codice():
        for k in range(len(b)):
            assert pubb.get(("lm", off + k), b[k]) == b[k]
        nuove.append(("lm", off, len(b), 0, b, bytes(len(b)), "code guard"))
    a0 = next(p for p in l19["patches"] if p["kind"] == "A0-unit")
    occupati = {(t, o + k) for t, o, n, _, _, _, _ in nuove for k in range(n)}
    out = []
    for tab, off, n, kind, st, ch in voci:
        if tab == "av" and off == int(a0["file_off"], 16):
            assert W * H <= SOGLIA_UNITA and kind == 1
            out.append((tab, off, n, 0, st, bytes(n), "unit-type row 3: stays stock (%d x %d is in the 4K class)" % (W, H)))
            continue
        if kind == 1:
            continue                                     # i siti di L19: sostituiti dai campi interi
        libere = [k for k in range(n) if (tab, off + k) not in occupati]
        if len(libere) == n:
            out.append((tab, off, n, 0, st, bytes(n), "guard of L19"))
        elif libere == list(range(len(libere))) and libere:          # la guardia di una riga di comb (6 byte): i primi 4, il resto è un sito
            out.append((tab, off, len(libere), 0, st[:len(libere)], bytes(len(libere)), "guard of L19 (its bytes before the site)"))
        else:
            assert not libere, (tab, hex(off))          # una guardia di L19 che qui è tutta sito (la larghezza della traccia)
    out += nuove
    out.sort(key=lambda v: (v[0] != "av", v[1]))
    for t in ("av", "lm"):                               # nessuna sovrapposizione, al più 16 byte
        ts = [v for v in out if v[0] == t]
        assert all(0 < v[2] <= 16 for v in ts)
        assert all(a[1] + a[2] <= b[1] for a, b in zip(ts, ts[1:])), t
    return out


def autoprova(l19, pubb):
    """Le regole dei campi ridanno i casi noti: con 3840 x 2560 i byte nuovi di L19 (e lo stock negli altri byte dei campi), con 5760 x 3840 i
    byte nuovi del 5.7K dell'autore negli stessi campi."""
    prove = []
    nuovi19 = {}
    for p in l19["patches"]:
        if p["kind"] != "A0-unit":
            t = "av" if p["binary"] == "av-cam.bin" else "lm"
            for k, x in enumerate(bytes.fromhex(p["new"])):
                nuovi19[(t, int(p["file_off"], 16) + k)] = x
    mio = {}
    for tab, off, nome, _ in siti_enc(l19, 3840, 2560):
        for k, x in enumerate(campo(nome, 3840, 2560)):
            mio[(tab, off + k)] = x
    assert set(nuovi19) <= set(mio), "un byte che L19 cambia è fuori dai campi"
    avc_h = {(t, o + 2 + k) for t, o, nome, _ in siti_enc(l19, 3840, 2560) if nome == "prof+0x8e" for k in (0, 1)}
    diversi = {a for a in mio if mio[a] != nuovi19.get(a, pubb[a])}
    assert diversi == avc_h and len(avc_h) == 34, ("con 3840 x 2560 le regole non ridanno L19", sorted(diversi - avc_h)[:4])
    prove.append("con 3840 x 2560 le regole ridanno i %d byte nuovi di L19 (ogfile2560_hs_s_fx30_v2), e lo stock pubblicato negli altri byte "
                 "dei campi, tranne uno: l'altezza del campo +0x8e dei 17 profili AVC, che L19 lascia a 2160 (e AVC registra lo stesso a 3840x2560, "
                 "clip 1613/1614) mentre il 5.7K dell'autore la scrive insieme alla larghezza; qui si segue il 5.7K, che cambia la larghezza" % len(nuovi19))
    k19 = carica("ogfile57r300m1_fx30_v4")
    nuovi57 = {}
    for p in k19["patches"]:
        t = "av" if p["binary"] == "av-cam.bin" else "lm"
        for k, x in enumerate(bytes.fromhex(p["new"])):
            nuovi57[(t, int(p["file_off"], 16) + k)] = x
    n = 0
    for tab, off, nome, _ in siti_enc(l19, 5760, 3840):
        for k, x in enumerate(campo(nome, 5760, 3840)):
            a = (tab, off + k)
            assert a in nuovi57 and nuovi57[a] == x, ("con 5760 x 3840 le regole non ridanno il 5.7K", nome, hex(off + k))
            n += 1
    prove.append("con 5760 x 3840 le regole ridanno %d byte nuovi del 5.7K dell'autore (ogfile57r300m1_fx30_v4) negli stessi campi: descrittore "
                 "+0x7e, profili +0x04 +0x34 +0x4c +0x8a/+0x8e, g_videoParamComb, riga del formato clip, larghezza e altezza della traccia MP4" % n)
    return prove


def design_encoder(l19, voci, pubb):
    siti = [v for v in voci if v[3] == 1]
    per_tipo = {}
    patches = []
    for tab, off, n, _k, st, ch, nota in siti:
        if tab == "av":
            kind = ("A1-desc" if "descriptor" in nota else "A3-clip" if "clip-format" in nota else "A2-profile")
        else:
            kind = ("L1-comb" if "g_videoParamComb" in nota else "L4-mp4size")
        per_tipo[kind] = per_tipo.get(kind, 0) + 1
        patches.append({"binary": "av-cam.bin" if tab == "av" else "libmpr.so", "kind": kind, "file_off": "%#x" % off,
                        "va": "%#x" % (AV_VA + off if tab == "av" else off), "old": st.hex(), "new": ch.hex(), "note": nota,
                        "code": tab == "lm" and kind == "L4-mp4size"})
    guardie = [{"binary": "av-cam.bin" if t == "av" else "libmpr.so", "file_off": "%#x" % o, "bytes": st.hex(), "note": nota}
               for t, o, n, k, st, _c, nota in voci if k == 0]
    av = [p for p in patches if p["binary"] == "av-cam.bin"]
    lm = [p for p in patches if p["binary"] == "libmpr.so"]
    out = {k: l19[k] for k in ("family", "format", "build", "artifact_sha256", "level")}
    out.update({
        "design": NOME_ENC,
        "title": ("A %d by %d file (1:1) on XAVC HS 4K and on XAVC S 4K at 23.98p and 25p: the narrow-format test T2. ogfile2560_hs_s_fx30_v2's "
                  "blocks with the width and the height (the width fields as in ogfile57r300m1_fx30_v4), one core, the 4K class; the MP4 headers "
                  "(tkhd, stsd, Sony's PROF) say %dx%d with square pixels") % (W, H, W, H),
        "generated_by": "windows/tools/stretti/costruisci_t2.py",
        "derived_from": {"design": l19["design"], "width_fields": "ogfile57r300m1_fx30_v4 (the author's 5.7K)"},
        "status": "generated without the firmware files", "raster": [W, H], "rates": l19["rates"],
        "levels": {"apply": PASSI["SQ19"], "put_back": PASSI["SQ20"], "step_names": ["SQ19", "SQ20"]},
        "goes_with": "ogsq_fx30_v2 (L5), hratio32_og_fx30_v1 (J5) and %s (SQ16), all in RAM; the screen stays S16's" % NOME_USCITA,
        "summary": {"av-cam.bin": {"sites": len(av), "bytes": sum(len(p["old"]) // 2 for p in av)},
                    "libmpr.so": {"sites": len(lm), "bytes": sum(len(p["old"]) // 2 for p in lm), "code_sites": sum(p["code"] for p in lm)},
                    "guards": len(guardie)},
        "sites_by_kind": per_tipo,
        "encoder_cores": "one, as L19 (%d x %d x 23.976 = %.1f Mpixel/s, below the 3840 x 2560 open gate's %.1f)" % (W, H, W * H * 23.976 / 1e6, 3840 * 2560 * 23.976 / 1e6),
        "unit_row_guard": {"file_off": next(p for p in l19["patches"] if p["kind"] == "A0-unit")["file_off"],
                           "note": "unit-type row 3 stays stock: %d x %d = %d pixels is in the 4K class (below 8 847 360)" % (W, H, W * H)},
        "while_applied": ["the format's other frame rates find no descriptor: their recordings are refused at encoder open (as with the open gate)",
                          "the MP4 headers say %d by %d, square pixels; Sony's XML still says 3840x2160" % (W, H),
                          "the PROF profile id is the UHD one for every AVC recording and for HEVC 4:2:x (as the author's 5.7K): record only the 4K 23.98p",
                          "libmpr.so builds an stsd entry and says square pixels for any width from 1441 to 3839 (stock: 1920 only in that range)"],
        "descriptors": l19["descriptors"], "patches": patches, "guards": guardie,
        "proofs": autoprova(l19, pubb) + [
            "i byte stock di ogni sito e di ogni guardia sono quelli pubblicati: l'intestazione di L19 e il design del 5.7K dell'autore (old e "
            "guardie del codice); solo le %d parole di CODICE_E36 vengono da una lettura vera della camera (--e36 le ricontrolla)" % len(CODICE_E36),
            "%d e %d multipli di 64 (CTU HEVC, macroblocchi AVC: nessun ritaglio di conformità)" % (W, H),
            "AVC livello 5.1/5.2: %d macroblocchi (limite 36 864; l'open gate ne ha 38 400 e registra)" % (W * H // 256)],
        "not_shown": ["anything on a camera",
                      "an encoder width other than 3840 in a one-core 4K descriptor (the height was changed so: 1600, 2032, 2560 work)",
                      "whether the two branch changes in libmpr.so are all the MP4 writer needs for a 2560-wide track (only the author's 5760 is known)"],
    })
    return out


def intestazione_uscita(d, h_ref):
    # la forma è quella di expected_words_outsz2560_fx30_v1.h (L16), con STRETTI_T2_DESIGN
    sites = [(int(s["ram_address"], 16), bytes.fromhex(s["old"]), bytes.fromhex(s["new"])) for s in d["sites"]]
    guards = [(int(g["ram_address"], 16), bytes.fromhex(g["bytes"])) for g in d["guards"]]
    assert "struct ram_word { u32 address; u8 stock[4]; u8 changed[4]; };" in h_ref and "struct ram_guard { u32 address; u32 len; u8 bytes[16]; };" in h_ref
    out = ["/* Generated by windows/tools/stretti/costruisci_t2.py from modding/designs/%s.json (FX30 6.01, narrow-format test T2; bench only). Do not edit. */" % d["design"],
           "/* Words of the coprocessor's tables (cpapp-b.bin 6.01): %d site(s), %d guard(s). */" % (len(sites), len(guards)),
           '#define WORDS_DESIGN "%s"' % d["design"], '#define STRETTI_T2_DESIGN "%s"' % d["design"],
           "struct ram_word { u32 address; u8 stock[4]; u8 changed[4]; };", "static const struct ram_word ram_words[] = {"]
    out += ["    { 0x%x, { %s }, { %s } }," % (a, hx(o), hx(n)) for a, o, n in sites]
    out += ["};", "/* bytes beside the sites that must be as listed before anything is written */",
            "struct ram_guard { u32 address; u32 len; u8 bytes[16]; };", "static const struct ram_guard ram_guards[] = {"]
    out += ["    { 0x%x, %d, { %s } }," % (a, len(b), hx(b.ljust(16, b"\0"))) for a, b in guards]
    out += ["};"]
    return "\n".join(out) + "\n"


def intestazione_encoder(d, voci, h19_text):
    keep = [ln for ln in h19_text.splitlines() if ln.startswith(("#define MP_AV_FIRST", "#define MP_AV_BYTES", "struct mp_site"))]
    assert len(keep) == 3
    first = int(re.search(r"0x([0-9a-f]+)UL", keep[0]).group(1), 16)
    span = int(re.search(r"0x([0-9a-f]+)UL", keep[1]).group(1), 16)
    av = [v for v in voci if v[0] == "av"]
    lm = [v for v in voci if v[0] == "lm"]
    assert all(first <= v[1] and v[1] + v[2] <= first + span for v in av)
    mx = max(len(av), len(lm))
    mx = (mx + 15) // 16 * 16
    out = ["/* Generated by windows/tools/stretti/costruisci_t2.py from modding/designs/%s.json (FX30 6.01, narrow-format test T2; bench only). Do not edit. */" % d["design"],
           "/* av-cam.bin 35a17d2db0131a1c..., libmpr.so 2ba4e927c2f9eef1... (6.01). kind 1: a site of the design; kind 0: a guard, bytes that must be as in the file. */",
           '#define MP_DESIGN "%s"' % d["design"], '#define STRETTI_T2_DESIGN "%s"' % d["design"]] + keep[:2] + [
           "#define MP_MAX %d                          /* room for the entries of the longer table (levels 6119 and 6120) */" % mx, keep[2],
           "static const struct mp_site mp_av[] = {      /* av-cam.bin: file offsets */"]
    row = lambda v: "    { 0x%x, %d, %d, { %s }, { %s } }," % (v[1], v[2], v[3], hx(v[4].ljust(16, b"\0")), hx(v[5].ljust(16, b"\0")))
    out += [row(v) for v in av] + ["};", "static const struct mp_site mp_lm[] = {      /* libmpr.so: file offsets */"] + [row(v) for v in lm] + ["};"]
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------------------------------------ prove sui dump veri
def verifica_e36(voci, cart):
    c = Path(cart)
    av = (c / "avcam_tables_av-cam_bin_390000.bin").read_bytes()
    mp4 = (c / "libmpr_mp4writer_libmpr_so_21f000.bin").read_bytes()
    comb = (c / "libmpr_videoparamcomb_libmpr_so_2ca000.bin").read_bytes()
    n = 0
    for tab, off, ln, kind, st, _ch, _nota in voci:
        if tab == "av":
            got = av[off - 0x390000:off - 0x390000 + ln]
        elif 0x21F000 <= off < 0x21F000 + len(mp4):
            got = mp4[off - 0x21F000:off - 0x21F000 + ln]
        elif 0x2CA000 <= off < 0x2CA000 + len(comb):
            got = comb[off - 0x2CA000:off - 0x2CA000 + ln]
        else:
            continue                                     # l'intestazione ELF (0x0): non è nelle zone di E36
        assert got == st, (tab, hex(off), got.hex(), st.hex())
        n += 1
    for off, v in CODICE_E36.items():
        assert mp4[off - 0x21F000:off - 0x21F000 + 4].hex() == v, hex(off)
    return "%s: i byte stock di %d voci su %d (siti e guardie; fuori solo l'intestazione ELF) e le %d parole di CODICE_E36 sono quelli della camera" % (
        c.name, n, len(voci), len(CODICE_E36))


def emula(mp4, entrata, regs, mem=None, passi=400):
    """Esegue una funzione foglia di libmpr.so (zona 0x21f000 di E36) con unicorn; ritorna (w0, memoria scritta in 0x700000.. )."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
    from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_LR, UC_ARM64_REG_SP
    import unicorn.arm64_const as A
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(0x21F000, (len(mp4) + 0xFFF) & ~0xFFF)
    uc.mem_write(0x21F000, mp4)
    uc.mem_map(0x700000, 0x10000)
    uc.mem_map(0x7F0000, 0x10000)
    for a, b in (mem or {}).items():
        uc.mem_write(a, b)
    for r, v in regs.items():
        uc.reg_write(getattr(A, "UC_ARM64_REG_" + r.upper()), v)
    uc.reg_write(UC_ARM64_REG_LR, 0x7F0000)
    uc.reg_write(UC_ARM64_REG_SP, 0x7F8000)
    uc.emu_start(entrata, 0x7F0000, count=passi)
    return uc.reg_read(UC_ARM64_REG_X0) & 0xFFFFFFFF, bytes(uc.mem_read(0x700000, 0x40))


LARGHEZZE = (0, 480, 640, 720, 800, 1280, 1440, 1600, 1920, 2048, 2560, 3392, 3648, 3840, 4096, 5760, 7680, 8192)


def prova_salti(cart):
    """Le due funzioni di libmpr.so sul PC, sui byte veri di E36, stock e con i due salti: per ogni larghezza di LARGHEZZE e i due codec, cosa
    ritornano. Con i salti: 2560 accettata (stsd: voce larga 2560, 72 dpi; aspetto: 1:1); ogni larghezza di Sony come stock."""
    mp4 = bytearray((Path(cart) / "libmpr_mp4writer_libmpr_so_21f000.bin").read_bytes())
    patched = bytearray(mp4)
    for off, old, new, _ in siti_codice():
        if 0x221000 <= off < 0x224000 and off in (0x22152C, 0x223100):
            assert patched[off - 0x21F000:off - 0x21F000 + 4] == old
            patched[off - 0x21F000:off - 0x21F000 + 4] = new
    tab = {}
    for nome, img in (("stock", bytes(mp4)), ("T2", bytes(patched))):
        for codec in (0x61766331, 0x68766331):           # 'avc1', 'hvc1'
            for w in LARGHEZZE:
                req = struct.pack("<12xI24xHHI", codec, 2560, w, 0)          # +0xc codec, +0x28 altezza, +0x2a larghezza, +0x2c
                r, out = emula(img, 0x221490, {"x2": 0x701000, "x4": 0, "x5": 0x700000}, {0x701000: req})
                tab[(nome, "stsd", codec, w)] = (r, struct.unpack_from("<H", out, 8)[0] if r == 0 else None)
            for w in LARGHEZZE:
                r, out = emula(img, 0x2230B4, {"x1": w, "x2": 0x700000, "x3": 0x700004})
                tab[(nome, "aspetto", 0, w)] = (r, struct.unpack_from("<II", out, 0) if r == 0 else None)
    sony = (480, 640, 800, 1280, 1440, 1920, 3840, 4096, 7680)
    for f in ("stsd", "aspetto"):
        for codec in ((0x61766331, 0x68766331) if f == "stsd" else (0,)):
            for w in LARGHEZZE:
                s, t = tab[("stock", f, codec, w)], tab[("T2", f, codec, w)]
                if w in sony or not (1441 <= w <= 3839):
                    assert s == t, (f, codec, w, s, t)
                else:
                    assert s[0] != 0 and t[0] == 0, (f, codec, w, s, t)
            assert tab[("stock", f, codec, W)][0] != 0 and tab[("T2", f, codec, W)][0] == 0
    assert tab[("T2", "stsd", 0x68766331, W)][1] == W and tab[("T2", "aspetto", 0, W)][1] == (1, 1)
    acc = lambda n, f, c: [w for w in LARGHEZZE if tab[(n, f, c, w)][0] == 0]
    return ("%s, emulazione (unicorn) delle due funzioni di libmpr.so: voce stsd stock accetta %s, con T2 %s (la voce a %d è larga %d); aspetto "
            "stock %s, con T2 %s (%d: 1:1); ogni larghezza di Sony dà lo stesso risultato prima e dopo"
            % (Path(cart).name, acc("stock", "stsd", 0x68766331), acc("T2", "stsd", 0x68766331), W, tab[("T2", "stsd", 0x68766331, W)][1],
               acc("stock", "aspetto", 0), acc("T2", "aspetto", 0), W))


# ------------------------------------------------------------------------------------------------ main
def costruisci(a=None):
    """I quattro file {percorso: testo} e le righe delle prove sui dump (stampate, fuori dai design)."""
    prove_dump = []
    usc = design_uscita(carica("outsz2560_fx30_v1"), getattr(a, "dump_stock", None), getattr(a, "dump_og", None), prove_dump)
    l19 = carica("ogfile2560_hs_s_fx30_v2")
    h19 = (HELPER / "expected_mp_ogfile2560_hs_s_fx30_v2.h").read_text(encoding="utf8")
    voci = voci_enc(l19, h19)
    enc = design_encoder(l19, voci, byte_pubblicati(h19))
    if getattr(a, "e36", None):
        prove_dump.append(verifica_e36(voci, a.e36))
        prove_dump.append(prova_salti(a.e36))
    files = {
        DES / (NOME_USCITA + ".json"): json.dumps(usc, indent=1, ensure_ascii=False) + "\n",
        DES / (NOME_ENC + ".json"): json.dumps(enc, indent=1, ensure_ascii=False) + "\n",
        HELPER / ("expected_words_%s.h" % NOME_USCITA): intestazione_uscita(usc, (HELPER / "expected_words_outsz2560_fx30_v1.h").read_text(encoding="utf8")),
        HELPER / ("expected_mp_%s.h" % NOME_ENC): intestazione_encoder(enc, voci, h19),
    }
    return files, prove_dump, (usc, enc)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dump-stock", default=None)
    ap.add_argument("--dump-og", default=None)
    ap.add_argument("--e36", default=None)
    ap.add_argument("--controlla", action="store_true", help="non scrive: confronta con i file già nel repo (esce con 1 se diversi)")
    a = ap.parse_args(argv)
    files, prove_dump, (usc, enc) = costruisci(a)
    for x in prove_dump:
        print("  dump vero:", x)
    if not prove_dump:
        print("  (nessun dump vero: le prove sui dump non sono state fatte)")
    if a.controlla:
        bad = [str(p) for p, t in files.items() if not p.is_file() or p.read_text(encoding="utf8") != t]
        for b in bad:
            print("DIVERSO:", b)
        print("UGUALI" if not bad else "")
        return 1 if bad else 0
    for p, t in files.items():
        p.write_text(t, encoding="utf8", newline="\n")
        print("scritto", p.relative_to(REPO))
    for d in (usc, enc):
        for x in d["proofs"]:
            print("  prova %s: %s" % (d["design"], x))
    print("  %s: %s" % (enc["design"], json.dumps(enc["summary"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
