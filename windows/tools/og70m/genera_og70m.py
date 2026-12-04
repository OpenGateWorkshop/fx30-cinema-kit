"""U19 / U20: nell'open gate 3840x2560 (L19 = ogfile2560_hs_s_fx30_v2 applicato), il menu XAVC HS 4K
24p (23.98p) «30M 4:2:0 10 bit» registra in 4:2:2 10 bit a circa 70 Mbit/s. Genera il design e l'header per readcheck.c (livelli 147 / 148).

  python -I -B windows/tools/og70m/genera_og70m.py <cartella della lettura delle tabelle dell'encoder> [--check]

L'ingresso: una lettura delle tabelle dell'encoder della camera (cartella con avcam_tables_av-cam_bin_390000.bin e encdump_spans.json: av-cam.bin 0x390000 + 0x46000, gli stessi byte del file 6.01). Non è nel repository.

Lo stesso passo del 5.7K (T19), sopra L19 invece che sopra K19: sul descrittore #512 (classe 41,
chiave 102003) e sulla sua riga di profilo, i quattro byte del campionamento della gemella 4:2:2 (#537: descrittore +0x83, riga +0x8f, +0x9d,
+0xa0) e il blocco del bitrate della classe 32 di Sony (70 / 80 / 80). L'identità della voce (classe, flag di croma, chiave) resta.
Voci dell'header: kind 1 i 7 siti del passo; kind 2 le voci di L19 (i suoi siti: stock = come L19 li lascia, changed = il file); kind 0 le
guardie di L19 e tutta la riga e tutto il descrittore, tolti i byte di L19, del passo e della durata; kind 3 il sito della durata del fotogramma nella riga (+0xce:
come nel file, 23.976p, o 24.000p, mai scritto). Scrive solo file nel repository.
"""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
DES = TOOLS / "modding" / "designs"
HELPER = TOOLS / "camera_tests" / "CT6_memory_read_check" / "helper"
V2 = DES / "ogfile2560_hs_s_fx30_v2.json"
L19_H = HELPER / "expected_mp_ogfile2560_hs_s_fx30_v2.h"
NAME = "og70m_422_70m_fx30_v1"
STEP, PUTBACK, LEVELS = "U19", "U20", (147, 148)
AVB, AVLEN = 0x390000, 0x46000
DESC, DSIZE, NDESC = 0x392758, 0x90, 689
PROF_LO, PROF_HI = 0x3A9000, 0x3D5CE8
DESCRIPTOR, KEY, ROW, CLASS, TWIN = 512, 102003, 0x3CABE8, 41, 537
OPS = ((0x83, "desc", "campionamento del descrittore (1 = 4:2:0, 2 = 4:2:2)"),
       (0x8F, "row", "campionamento della riga (chroma_format_idc dell'encoder)"),
       (0x9D, "row", "general_profile_idc (2 = Main 10, 4 = RExt: Main 4:2:2 10)"),
       (0xA0, "row", "campionamento della riga (secondo campo)"))
SIX_70 = (7, 8543, 7, 9764, 5, 156249)
OLD_SIX = (0, 515624, 6, 8543, 4, 136717)
MENU = "XAVC HS 4K, 24p (23.98p), 30M 4:2:0 10 bit"
HX = lambda b: ", ".join("0x%02x" % x for x in b)
H16 = lambda b: HX(b.ljust(16, b"\0"))


class Mem:
    def __init__(self, data):
        self.b = bytearray(data)

    def __getitem__(self, s):
        if isinstance(s, slice):
            return bytes(self.b[s.start - AVB:s.stop - AVB])
        return self.b[s - AVB]

    def put(self, off, data):
        self.b[off - AVB:off - AVB + len(data)] = data

    def u32(self, off):
        return struct.unpack_from("<I", self.b, off - AVB)[0]

    def u16(self, off):
        return struct.unpack_from("<H", self.b, off - AVB)[0]

    def six(self, off):
        return struct.unpack_from("<6I", self.b, off - AVB)


def mbit(six):
    s0, v0, s1, v1, s2, v2 = six
    return ((v0 + 1) << (6 + s0)) / 1e6, ((v1 + 1) << (6 + s1)) / 1e6, ((v2 + 1) << (4 + s2)) / 1e6


def parse_header(path):
    t = re.sub(r"/\*.*?\*/", "", Path(path).read_text(encoding="utf8"), flags=re.S)
    out = {}
    for var in ("mp_av", "mp_lm"):
        body = re.search(r"%s\[\] = \{(.*?)\n\};" % var, t, re.S).group(1)
        rows = []
        for m in re.finditer(r"\{ (0x[0-9a-f]+), (\d+), (\d), \{ ([^}]*) \}, \{ ([^}]*) \} \}", body):
            n = int(m.group(2))
            b = lambda s: bytes(int(x, 16) for x in s.split(", "))[:n]
            rows.append((int(m.group(1), 16), n, int(m.group(3)), b(m.group(4)), b(m.group(5))))
        out[var] = rows
    return out


def load(e36):
    e36 = Path(e36)
    av = (e36 / "avcam_tables_av-cam_bin_390000.bin").read_bytes()
    sp = next(s for s in json.loads((e36 / "encdump_spans.json").read_text(encoding="utf8"))["spans"] if s["name"] == "avcam_tables")
    assert len(av) == AVLEN and int(sp["offset"], 16) == AVB and sp["ok"] and sp["sha256_camera"] == sp["sha256_pc"] == hashlib.sha256(av).hexdigest()
    return av


def descriptors(m):
    out = []
    for k in range(NDESC):
        o = DESC + k * DSIZE
        f = struct.unpack("<7I", m[o:o + 28])
        out.append({"k": k, "o": o, "codec": f[0], "infr": f[1], "codfr": f[2], "cls": f[4], "chroma": f[5], "bitl": f[6], "key": m.u32(o + 0x28),
                    "wh": (m.u16(o + 0x7E), m.u16(o + 0x80)), "core": m[o + 0x78]})
    return out


def profile_rows(m, descs):
    by_key = {}
    for o in range(PROF_LO, PROF_HI - 0xFF, 4):
        by_key.setdefault(m.u32(o + 0x20), []).append(o)
    rows = {}
    for d in descs:
        if d["codec"] == 0xE:
            hits = [o for o in by_key.get(d["key"], []) if m.u32(o) == d["codec"] and m.u32(o + 0x14) == d["cls"]]
            assert len(hits) == 1, d["k"]
            rows[d["key"]] = hits[0]
    return rows


def build(e36):
    av = load(e36)
    stock, state = Mem(av), Mem(av)
    v2 = json.loads(V2.read_text(encoding="utf8"))
    assert v2["design"] == "ogfile2560_hs_s_fx30_v2"
    l19_av = [(int(p["file_off"], 16), bytes.fromhex(p["old"]), bytes.fromhex(p["new"])) for p in v2["patches"] if p["binary"] == "av-cam.bin"]
    for off, old, new in l19_av:
        assert stock[off:off + len(old)] == old, "E36 non ha i byte di partenza di L19 a %#x" % off
        state.put(off, new)
    l19 = parse_header(L19_H)
    assert sorted((e[0], e[3], e[4]) for e in l19["mp_av"] if e[2] == 1) == sorted(l19_av), "header e design di L19 non coincidono"
    for off, n, kind, st, _ in l19["mp_av"]:
        if kind == 0:
            assert stock[off:off + n] == st, "una guardia di L19 non è nei byte di E36 (%#x)" % off
    descs = descriptors(stock)
    rows = profile_rows(stock, descs)
    d, t = descs[DESCRIPTOR], descs[TWIN]
    po, pt = rows[d["key"]], rows[t["key"]]
    o = d["o"]
    assert (d["codec"], d["codfr"], d["infr"], d["cls"], d["chroma"], d["bitl"], d["key"], d["wh"]) == (0xE, 5, 0, CLASS, 0, 1, KEY, (3840, 2160)) and po == ROW
    assert (t["cls"], t["chroma"], t["bitl"], t["codfr"], t["key"]) == (34, 1, 1, 5, 101705)
    # nello stato L19: 3840x2560, un core, level 150, high tier, Main 10, blocco della classe 41
    assert (state.u16(o + 0x7E), state.u16(o + 0x80), state.u16(po + 4), state.u16(po + 6), state.u16(po + 0x8A), state.u16(po + 0x8C)) == (3840, 2560) * 3
    assert (state[po + 0x9E], state[po + 0x9F], state[po + 0x9D], state.u32(po + 0xA8), state.u32(po + 0x18)) == (150, 1, 2, 90000, 0)
    assert state.six(po + 0xAC) == OLD_SIX == stock.six(po + 0xAC)
    src = sorted(x["k"] for x in descs if x["codec"] == 0xE and x["cls"] == 32)
    assert {stock.six(rows[descs[k]["key"]] + 0xAC) for k in src} == {SIX_70} and len(src) == 10
    dd = {i for i in range(DSIZE) if state[o + i] != state[t["o"] + i]}
    dr = {i for i in range(0x100) if state[po + i] != state[pt + i]}
    assert dd == {0x10, 0x14, 0x28, 0x29, 0x83} and dr - set(range(0xAC, 0xC4)) == {0x14, 0x18, 0x20, 0x21, 0x8F, 0x9D, 0xA0}, (sorted(dd), sorted(dr))
    l19_bytes = set()
    for off, n, _, _, _ in l19["mp_av"]:
        l19_bytes |= set(range(off, off + n))
    # il sito della durata del fotogramma nella riga (e nessuno nel descrittore): kind 3
    # (the frame duration at +0xce, 23.976p = 10010; a 24.000p step on top of L19 would make it 10000)
    w3 = [(po + 0xCE, 2, state[po + 0xCE:po + 0xD0], struct.pack("<H", 10000))]
    assert [(off - po, n) for off, n, _, _ in w3] == [(0xCE, 2)] and w3[0][2] == state[po + 0xCE:po + 0xD0], w3
    assert struct.unpack("<H", w3[0][2])[0] == 10010 and struct.unpack("<H", w3[0][3])[0] == 10000
    w_bytes = set(range(po + 0xCE, po + 0xD0))
    sites = []
    for rel, where, what in OPS:
        base, tbase = (o, t["o"]) if where == "desc" else (po, pt)
        off = base + rel
        old, new = state[off:off + 1], state[tbase + rel:tbase + rel + 1]
        assert old != new and stock[off:off + 1] == old and off not in l19_bytes | w_bytes
        sites.append({"binary": "av-cam.bin", "kind": "B2-chroma", "file_off": hex(off), "va": hex(off), "old": old.hex(), "new": new.hex(),
                      "note": "%s #%d (chiave %d, 30M 4:2:0 classe 41) +%#x: %d -> %d, %s, come la gemella 4:2:2 #%d (chiave 101705)"
                              % ("descrittore" if where == "desc" else "riga di profilo", DESCRIPTOR, KEY, rel, old[0], new[0], what, TWIN), "code": False})
    names = ("obiettivo (bit rate medio)", "HRD: bit_rate_scale, bit_rate_value_minus1", "CPB: cpb_size_scale, cpb_size_value_minus1")
    on, nn = mbit(OLD_SIX), mbit(SIX_70)
    for j in range(3):
        off = po + 0xAC + 8 * j
        old, new = state[off:off + 8], struct.pack("<II", *SIX_70[2 * j:2 * j + 2])
        assert not (set(range(off, off + 8)) & (l19_bytes | w_bytes))
        sites.append({"binary": "av-cam.bin", "kind": "B1-rate", "file_off": hex(off), "va": hex(off), "old": old.hex(), "new": new.hex(),
                      "note": "profile key %d (#%d, 30M 4:2:0, 23.98p, classe 41): %s +%#x: (%d, %d) -> (%d, %d), %.3f -> %.3f Mbit/s (classe 32 di Sony, "
                              "4:2:2, descrittori %s)" % (KEY, DESCRIPTOR, names[j], 0xAC + 8 * j, OLD_SIX[2 * j], OLD_SIX[2 * j + 1], SIX_70[2 * j],
                                                          SIX_70[2 * j + 1], on[j], nn[j], src[:4]), "code": False})
    site_bytes = set()
    for s in sites:
        a = int(s["file_off"], 16)
        site_bytes |= set(range(a, a + len(s["old"]) // 2))
    assert len(site_bytes) == 28
    guards = []
    for lo, n in ((po, 0x100), (o, DSIZE)):
        run = []
        for a in range(lo, lo + n):
            if a in l19_bytes or a in site_bytes or a in w_bytes:
                if run:
                    guards.append(run)
                run = []
                continue
            run.append(a)
            if len(run) == 16:
                guards.append(run)
                run = []
        if run:
            guards.append(run)
    guard_entries = [(g[0], state[g[0]:g[-1] + 1]) for g in guards]
    assert all(state[a:a + len(x)] == stock[a:a + len(x)] for a, x in guard_entries)
    in_l19 = len([a for a in range(po, po + 0x100) if a in l19_bytes]) + len([a for a in range(o, o + DSIZE) if a in l19_bytes])
    assert sum(len(x) for _, x in guard_entries) + in_l19 + 28 + 2 == 0x100 + DSIZE
    after = Mem(state.b)
    for s in sites:
        after.put(int(s["file_off"], 16), bytes.fromhex(s["new"]))
    assert {i for i in range(DSIZE) if after[o + i] != state[t["o"] + i]} == {0x10, 0x14, 0x28, 0x29}
    assert {i for i in range(0x100) if after[po + i] != state[pt + i]} - set(range(0xAC, 0xC4)) == {0x14, 0x18, 0x20, 0x21}
    return {"l19": l19, "w3": w3, "desc": d, "row": po, "sites": sites, "guards": guard_entries, "src": src, "in_l19": in_l19, "v2": v2}


def design_json(r):
    d = r["desc"]
    on, nn = mbit(OLD_SIX), mbit(SIX_70)
    return {
        "design": NAME,
        "title": "Open gate 3840x2560 (L19 = ogfile2560_hs_s_fx30_v2): %s in 4:2:2 10 bit a circa 70 Mbit/s, con i quattro byte del campionamento "
                 "della voce gemella 4:2:2 e il blocco del bitrate della voce Sony da 70 Mbit/s 4:2:2 (classe 32)" % MENU,
        "generated_by": "windows/tools/og70m/genera_og70m.py <lettura delle tabelle dell'encoder>",
        "family": "hs",
        "build": "fx30_601",
        "status": "generated without the firmware files",
        "format": "XAVC HS 4K (HEVC) 3840x2560, menu 4:2:0 10-bit 30M, file 4:2:2 10-bit, 23.98p",
        "goes_on_top_of": "ogfile2560_hs_s_fx30_v2 (L19) applicato, con L5, L16 (e S16): l'open gate del kit v2",
        "goes_with": "la durata del fotogramma nella stessa riga (+0xce/+0xcf) è una voce kind 3: come nel file (23.976p) o a 24.000p, mai scritta",
        "same_step_as": "chroma57_422_70m_fx30_v1 (T19): stessi 7 siti, stessi byte vecchi e nuovi; cambia lo stato di partenza",
        "steps": {"apply": STEP, "put_back": PUTBACK, "readcheck_levels": list(LEVELS),
                  "code": "readcheck.c livelli 119 (apply) / 120 (put back), compilati con -DLEVEL=%d / %d (SHOWN_LEVEL, OG70_LEVEL: voce kind 3)" % LEVELS},
        "source_of_the_bytes": {
            "table_bytes": "una lettura delle tabelle dell'encoder della camera (cartella con avcam_tables_av-cam_bin_390000.bin e encdump_spans.json: av-cam.bin 0x390000 + 0x46000, gli stessi byte del file 6.01)",
            "l19_state": "le tabelle con i %d byte «new» av-cam.bin del design ogfile2560_hs_s_fx30_v2 (tutti i «old» uguali alle tabelle)" % sum(1 for p in r["v2"]["patches"] if p["binary"] == "av-cam.bin"),
            "chroma_bytes": "la voce gemella 4:2:2 #%d (50M 4:2:2, chiave 101705) nello stato L19: descrittore +0x83, riga +0x8f, +0x9d, +0xa0" % TWIN,
            "new_block": "il blocco della classe 32 di Sony (HEVC 4:2:2 a 29.97p / 25p, 70 / 80 / 80 Mbit/s), descrittori %s" % r["src"]},
        "row": {"descriptor": d["k"], "descriptor_file_off": hex(d["o"]), "profile_key": KEY, "profile_file_off": hex(r["row"]), "quality_class": CLASS,
                "menu": MENU, "rate": "23.98p (coding-rate code 5)"},
        "identity_kept": {"descriptor +0x10 / riga +0x14": "classe 41", "descriptor +0x14 / riga +0x18": "croma 0 (4:2:0): la richiesta di libmpr "
                          "(g_videoParamComb riga 5) la cerca così", "descriptor +0x28 / riga +0x20": "chiave %d" % KEY},
        "bit_rate": {"before": {"words": list(OLD_SIX), "mbit": [round(x, 3) for x in on]}, "after": {"words": list(SIX_70), "mbit": [round(x, 3) for x in nn]}},
        "level": {"l19_state": 150, "after": 150, "changed": False,
                  "why": "level 5.0 high tier, Main 4:2:2 10: HRD VCL fino a 166,7 Mbit/s (MaxBR 100000 x CpbVclFactor 1667); 80 sta dentro. "
                         "Il 3840x2560 supera già il MaxLumaPs del 5.x (con le impostazioni stock, e i file si leggono)"},
        "tier": "high (+0x9f = 1), invariato",
        "patches": r["sites"],
        "frame_duration_entry": {"file_off": hex(r["w3"][0][0]), "len": 2, "file": 10010, "at_24p": 10000, "kind": 3},
        "guards": {"l19_sites_kind2": "%d av-cam.bin + %d libmpr.so" % (sum(1 for e in r["l19"]["mp_av"] if e[2] == 1), sum(1 for e in r["l19"]["mp_lm"] if e[2] == 1)),
                   "l19_guards": "%d av-cam.bin + %d libmpr.so" % (sum(1 for e in r["l19"]["mp_av"] if e[2] == 0), sum(1 for e in r["l19"]["mp_lm"] if e[2] == 0)),
                   "row_and_descriptor": [{"file_off": hex(a), "bytes": x.hex()} for a, x in r["guards"]],
                   "row_and_descriptor_bytes": sum(len(x) for _, x in r["guards"]),
                   "rule": "la riga (0x100) e il descrittore (0x90) per intero, tolti i byte delle voci di L19 (%d), i 28 del passo e i 2 della durata (kind 3)" % r["in_l19"]},
        "unknown": ["S: che il formato dei fotogrammi che arrivano all'encoder segua i campi di av-cam (il passo) e non la richiesta di libmpr (4:2:0)",
                    "S: che cosa dice l'intestazione hvcC del file", "D: PROF, XML e tempo residuo restano «30M 4:2:0»"],
        "while_applied": ["il menu %s registra 3840x2560 in 4:2:2 10 bit (RExt), obiettivo 70 Mbit/s (HRD e CPB 80) invece di 4:2:0 a 33 (35)" % MENU,
                          "il PROF, l'XML e il tempo residuo della scheda dicono ancora 30M 4:2:0 (libmpr non è toccato)"],
        "put_back": "%s (i byte del 30M 4:2:0), oppure batteria fuori 10 s; la put back del kit lo lancia prima di L20; dopo un L20 %s rimette lo stesso i byte"
                    % (PUTBACK, PUTBACK),
    }


def header_text(r):
    av, lm = [], []
    for off, n, kind, st, ch in r["l19"]["mp_av"]:
        av.append((off, n, 2, ch, st) if kind == 1 else (off, n, 0, st, b""))
    for off, n, kind, st, ch in r["l19"]["mp_lm"]:
        lm.append((off, n, 2, ch, st) if kind == 1 else (off, n, 0, st, b""))
    for a, x in r["guards"]:
        av.append((a, len(x), 0, x, b""))
    for off, n, st, ch in r["w3"]:
        av.append((off, n, 3, st, ch))
    for s in r["sites"]:
        av.append((int(s["file_off"], 16), len(s["old"]) // 2, 1, bytes.fromhex(s["old"]), bytes.fromhex(s["new"])))
    av.sort()
    lm.sort()
    for t in (av, lm):
        assert all(t[k][0] + t[k][1] <= t[k + 1][0] for k in range(len(t) - 1)), "voci sovrapposte"
        assert all(0 < e[1] <= 16 for e in t)
    first = av[0][0] & ~0xFFF
    span = ((max(a + n for a, n, *_ in av) - first) + 0xFFF) & ~0xFFF
    assert (first, span) == (0x390000, 0x3E000), (hex(first), hex(span))
    longest = max(len(av), len(lm))
    out = ["/* Generated by windows/tools/og70m/genera_og70m.py from modding/designs/%s.json (FX30 6.01). Do not edit. */" % NAME,
           "/* av-cam.bin bytes from a read of the encoder tables (= the 6.01 file); L19 = ogfile2560_hs_s_fx30_v2. kind 1: a site of this step; kind 0: a guard, bytes that",
           " * must be as in the file; kind 2 (levels 119/120 and 147/148): a site of L19, stock = the bytes L19 leaves, changed = the file's; kind 3",
           " * (OG70_LEVEL, levels 147/148): the frame duration in this step's row, stock = the file's, changed = 24.000p; either is fine, never written. */",
           '#define MP_DESIGN "%s"' % NAME,
           "#define MP_AV_FIRST 0x%xUL                 /* file offset of the first page read of av-cam.bin */" % first,
           "#define MP_AV_BYTES 0x%xUL                  /* whole pages: every entry of mp_av lies inside */" % span,
           "#define MP_MAX %d                          /* room for the entries of the longer table */" % ((longest + 31) & ~31),
           "struct mp_site { u32 off; u8 len; u8 kind; u8 stock[16]; u8 changed[16]; };"]
    for var, t, binary in (("mp_av", av, "av-cam.bin"), ("mp_lm", lm, "libmpr.so")):
        out.append("static const struct mp_site %s[] = {      /* %s: file offsets */" % (var, binary))
        out += ["    { 0x%x, %d, %d, { %s }, { %s } }," % (a, n, kind, H16(st), H16(ch)) for a, n, kind, st, ch in t]
        out.append("};")
    return "\n".join(out) + "\n", {"av": len(av), "lm": len(lm), "kind2": sum(1 for e in av + lm if e[2] == 2), "kind3": sum(1 for e in av if e[2] == 3),
                                   "guards": sum(1 for e in av + lm if e[2] == 0)}


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    r = build(sys.argv[1])
    check = "--check" in sys.argv
    dj = json.dumps(design_json(r), indent=1, ensure_ascii=False) + "\n"
    ht, counts = header_text(r)
    bad = []
    for path, text in ((DES / ("%s.json" % NAME), dj), (HELPER / ("expected_mp_%s.h" % NAME), ht)):
        if check:
            same = path.is_file() and path.read_text(encoding="utf8") == text
            print("%-60s %s" % (path.name, "uguale" if same else "DIVERSO"))
            bad += [] if same else [path.name]
        else:
            path.write_text(text, encoding="utf8", newline="\n")
            print("scritto", path.name)
    print("  %s: riga %#x, siti %s, voci av %d / lm %d (kind 2: %d, kind 3: %d, guardie %d)" % (
        NAME, r["row"], [s["file_off"] for s in r["sites"]], counts["av"], counts["lm"], counts["kind2"], counts["kind3"], counts["guards"]))
    if bad:
        raise SystemExit("diversi: %s" % bad)


if __name__ == "__main__":
    main()
