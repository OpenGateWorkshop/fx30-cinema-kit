"""T19 / T20: sopra il 5.7K dell'autore (K19 applicato), il menu
XAVC HS 4K 24p (23.98p) «30M 4:2:0 10 bit» registra in 4:2:2 10 bit a circa 70 Mbit/s. Genera il design e l'header per readcheck.c.

  python -I -B windows/tools/modding/fx30/build_chroma57_fx30.py <cartella della lettura delle tabelle dell'encoder> [--check]

Sul descrittore #512 (classe 41, chiave 102003) e sulla sua riga di profilo: i quattro byte operativi del campionamento della voce gemella 4:2:2
(descrittore +0x83, riga +0x8f, +0x9d, +0xa0) e il blocco del bitrate della classe 32 di Sony (70 / 80 / 80). L'identità
della voce (classe, flag di croma +0x14 / +0x18, chiave) resta quella del 30M 4:2:0, così il menu la trova. Le guardie sono quelle di R19: i
296 + 14 siti di K19 a due stati (kind 2), le guardie di K19, e tutta la riga e tutto il descrittore, tolti i byte di K19 e quelli del passo.
I byte di partenza vengono dal dump E36 (stessi controlli di build_bitrate57_fx30.build). Con --check confronta invece di scrivere.
Scrive solo file nel repository.
"""
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_bitrate57_fx30 as B  # noqa: E402

NAME = "chroma57_422_70m_fx30_v1"
STEP, PUTBACK, LEVELS = "T19", "T20", (145, 146)
DESCRIPTOR, KEY, ROW, CLASS = 512, 102003, 0x3CABE8, 41
TWIN = 537                                   # 50M 4:2:2 10 bit, classe 34: la gemella da cui vengono i byte operativi
SOURCE_CLASS = 32                            # la voce Sony da 70 Mbit/s 4:2:2 (29.97p / 25p)
MENU = "XAVC HS 4K, 24p (23.98p), 30M 4:2:0 10 bit"
OPS = ((0x83, "desc", "campionamento del descrittore (1 = 4:2:0, 2 = 4:2:2)"),
       (0x8F, "row", "campionamento della riga (chroma_format_idc dell'encoder)"),
       (0x9D, "row", "general_profile_idc (2 = Main 10, 4 = RExt: Main 4:2:2 10)"),
       (0xA0, "row", "campionamento della riga (secondo campo)"))
SIX_70 = (7, 8543, 7, 9764, 5, 156249)


def build(e36):
    b = B.build(e36)
    stock, state = b["stock"], b["state"]
    descs = B.descriptors(stock)
    rows = B.profile_rows(stock, descs)
    d, t = descs[DESCRIPTOR], descs[TWIN]
    po, pt = rows[d["key"]], rows[t["key"]]
    assert (d["codec"], d["codfr"], d["infr"], d["cls"], d["chroma"], d["bitl"], d["key"], d["wh"], d["core"]) == (0xE, 5, 0, CLASS, 0, 1, KEY, (3840, 2160), 0), d
    assert po == ROW and (t["cls"], t["chroma"], t["bitl"], t["codfr"], t["key"]) == (34, 1, 1, 5, 101705)
    o = d["o"]
    # nello stato K19: 5760x3840, due core, level 180, high tier, M = 1, Main 10, blocco della classe 41
    assert (state.u16(o + 0x7E), state.u16(o + 0x80), state[o + 0x78]) == (5760, 3840, 2)
    assert (state.u16(po + 4), state.u16(po + 6), state.u16(po + 0x8A), state.u16(po + 0x8C)) == (5760, 3840, 5760, 3840)
    assert (state[po + B.LEVEL_OFF], state[po + B.TIER_OFF], state[po + B.PROFILE_IDC], state[po + 0x97]) == (180, 1, 2, 1)
    assert state.u32(po + 0xA8) == 90000 and state.u32(po + 0x14) == CLASS and state.u32(po + 0x20) == KEY and state.u32(po + 0x18) == 0
    old_six = B.rate_six(state.b, po - B.AVB + B.RATE_OFF)
    assert old_six == (0, 515624, 6, 8543, 4, 136717) == B.rate_six(stock.b, po - B.AVB + B.RATE_OFF), old_six
    # il blocco della classe 32: uno solo, in tutte le sue righe (4:2:0 e 4:2:2)
    src = sorted(x["k"] for x in descs if x["codec"] == 0xE and x["cls"] == SOURCE_CLASS)
    assert {B.rate_six(stock.b, rows[descs[k]["key"]] - B.AVB + B.RATE_OFF) for k in src} == {SIX_70} and len(src) == 10
    # nello stato K19 #512 e #537 differiscono solo in classe, flag di croma, chiave, i quattro byte operativi e il blocco
    dd = {i for i in range(B.DSIZE) if state[o + i] != state[t["o"] + i]}
    dr = {i for i in range(0x100) if state[po + i] != state[pt + i]}
    assert dd == {0x10, 0x14, 0x28, 0x29, 0x83}, sorted(dd)
    assert dr - set(range(0xAC, 0xC4)) == {0x14, 0x18, 0x20, 0x21, 0x8F, 0x9D, 0xA0}, sorted(dr)
    k19_bytes = set()
    for off, n, _, _, _ in b["hdr"]["mp_av"]:
        k19_bytes |= set(range(off, off + n))
    sites = []
    for rel, where, what in OPS:
        base, tbase = (o, t["o"]) if where == "desc" else (po, pt)
        off = base + rel
        old, new = state[off:off + 1], state[tbase + rel:tbase + rel + 1]
        assert old != new and stock[off:off + 1] == old and off not in k19_bytes
        sites.append({"binary": "av-cam.bin", "kind": "B2-chroma", "file_off": hex(off), "va": hex(off), "old": old.hex(), "new": new.hex(),
                      "note": "%s #%d (chiave %d, 30M 4:2:0 classe 41) +%#x: %d -> %d, %s, come la gemella 4:2:2 #%d (chiave 101705)"
                              % ("descrittore" if where == "desc" else "riga di profilo", DESCRIPTOR, KEY, rel, old[0], new[0], what, TWIN),
                      "code": False})
    names = ("obiettivo (bit rate medio)", "HRD: bit_rate_scale, bit_rate_value_minus1", "CPB: cpb_size_scale, cpb_size_value_minus1")
    o_hrd, _ = B.mbit(old_six)
    n_hrd, _ = B.mbit(SIX_70)
    for j in range(3):
        off = po + B.RATE_OFF + 8 * j
        old, new = state[off:off + 8], struct.pack("<II", *SIX_70[2 * j:2 * j + 2])
        assert not (set(range(off, off + 8)) & k19_bytes)
        sites.append({"binary": "av-cam.bin", "kind": "B1-rate", "file_off": hex(off), "va": hex(off), "old": old.hex(), "new": new.hex(),
                      "note": "profile key %d (#%d, 30M 4:2:0, 23.98p, classe 41): %s +%#x: (%d, %d) -> (%d, %d), %.3f -> %.3f Mbit/s "
                              "(i valori della classe 32 di Sony, 4:2:2, descrittori %s)"
                              % (KEY, DESCRIPTOR, names[j], B.RATE_OFF + 8 * j, old_six[2 * j], old_six[2 * j + 1], SIX_70[2 * j], SIX_70[2 * j + 1],
                                 o_hrd[j], n_hrd[j], src[:4]),
                      "code": False})
    site_bytes = set()
    for s in sites:
        a = int(s["file_off"], 16)
        site_bytes |= set(range(a, a + len(s["old"]) // 2))
    assert len(site_bytes) == 28
    guards = []
    for lo, n in ((po, 0x100), (o, B.DSIZE)):
        run = []
        for a in range(lo, lo + n):
            if a in k19_bytes or a in site_bytes:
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
    in_k19 = len([a for a in range(po, po + 0x100) if a in k19_bytes]) + len([a for a in range(o, o + B.DSIZE) if a in k19_bytes])
    assert sum(len(x) for _, x in guard_entries) + in_k19 + 28 == 0x100 + B.DSIZE
    after = B.Mem(state.b)
    for s in sites:
        after.put(int(s["file_off"], 16), bytes.fromhex(s["new"]))
    # dopo il passo la riga e il descrittore sono quelli della gemella 4:2:2 tranne identità (classe, flag di croma, chiave) e blocco (classe 32)
    assert {i for i in range(B.DSIZE) if after[o + i] != state[t["o"] + i]} == {0x10, 0x14, 0x28, 0x29}
    assert {i for i in range(0x100) if after[po + i] != state[pt + i]} - set(range(0xAC, 0xC4)) == {0x14, 0x18, 0x20, 0x21}
    return {"b": b, "desc": d, "twin": t, "row": po, "sites": sites, "guards": guard_entries, "old_six": old_six, "src": src, "in_k19": in_k19,
            "state": state, "after": after}


def design_json(r):
    b, d = r["b"], r["desc"]
    o_hrd, o_aut = B.mbit(r["old_six"])
    n_hrd, n_aut = B.mbit(SIX_70)
    lim = B.hevc_limits(180, 4)
    assert n_hrd[1] <= lim["max_bitrate_vcl_mbit"] and n_hrd[2] <= lim["max_cpb_vcl_mbit"]
    return {
        "design": NAME,
        "title": "%s in 4:2:2 10 bit a circa 70 Mbit/s sopra il 5.7K (K19 = ogfile57r300m1_fx30_v4): i quattro byte del campionamento della "
                 "voce gemella 4:2:2 e il blocco del bitrate della voce Sony da 70 Mbit/s 4:2:2 (classe 32)" % MENU,
        "generated_by": "modding/fx30/build_chroma57_fx30.py <lettura delle tabelle dell'encoder>",
        "family": "hs",
        "build": "fx30_601",
        "status": "generated without the firmware files",
        "format": "XAVC HS 4K (HEVC), menu 4:2:0 10-bit 30M, file 4:2:2 10-bit, 23.98p",
        "goes_on_top_of": "ogfile57r300m1_fx30_v4 (K19), con og57n_fx30_v1 (K5), og57cp_fx30_v1 (K16) e S16: il 5.7K dell'autore applicato",
        "goes_with": "bitrate57_150m_hs422/hs420_fx30_v1 (R19 / Q19): righe diverse, nessun byte in comune; si sommano",
        "steps": {"apply": STEP, "put_back": PUTBACK, "readcheck_levels": list(LEVELS),
                  "code": "readcheck.c livelli 19 (apply) / 20 (put back), compilati con -DLEVEL=%d / %d (RC_SHOWN, RC_K2)" % LEVELS},
        "source_of_the_bytes": {
            "table_bytes": "una lettura delle tabelle dell'encoder della camera (cartella con avcam_tables_av-cam_bin_390000.bin e encdump_spans.json: av-cam.bin 0x390000 + 0x46000, gli stessi byte del file 6.01)",
            "k19_state": "E36 con i 296 byte «new» av-cam.bin del design ogfile57r300m1_fx30_v4 (tutti i 296 «old» uguali a E36)",
            "chroma_bytes": "la voce gemella 4:2:2 #%d (50M 4:2:2, chiave 101705) nello stato K19: descrittore +0x83, riga +0x8f, +0x9d, +0xa0" % TWIN,
            "new_block": "il blocco della classe 32 di Sony (HEVC 4:2:2 a 29.97p / 25p, 70 / 80 / 80 Mbit/s), descrittori %s, uguale in tutte le sue righe"
                         % r["src"],
            "rule": "su tutte le 222 voci HEVC del dump: descrittore +0x83 = riga +0x8f = riga +0xa0 = croma + 1, riga +0x18 = descrittore +0x14 = "
                    "croma, +0x9d = 1 / 2 / 4; le gemelle 4:2:0 / 4:2:2 differiscono solo in quei byte e nella chiave"},
        "row": {"descriptor": d["k"], "descriptor_file_off": hex(d["o"]), "profile_key": KEY, "profile_file_off": hex(r["row"]), "quality_class": CLASS,
                "menu": MENU, "rate": "23.98p (coding-rate code 5)"},
        "identity_kept": {"descriptor +0x10 / riga +0x14": "classe 41", "descriptor +0x14 / riga +0x18": "croma 0 (4:2:0): la richiesta di libmpr "
                          "(g_videoParamComb riga 5, HEVC 4:2:0 10 bit) la cerca così", "descriptor +0x28 / riga +0x20": "chiave %d" % KEY},
        "bit_rate": {
            "fields": "+0xac obiettivo (scala, valore), +0xb4 HRD bit_rate (scala, valore_minus1), +0xbc CPB (scala, valore_minus1)",
            "before_k19_state": {"words": list(r["old_six"]), "mbit_hrd_rule": [round(x, 3) for x in o_hrd], "mbit_author_rule": [round(x, 3) for x in o_aut]},
            "after": {"words": list(SIX_70), "mbit_hrd_rule": [round(x, 3) for x in n_hrd], "mbit_author_rule": [round(x, 3) for x in n_aut]}},
        "level": {"k19_state": 180, "after": 180, "changed": False,
                  "why": "80 Mbit/s stanno nel level 6.0 high tier in Main 4:2:2 10 (H.265 A.8/A.9: HRD VCL fino a %.0f, NAL fino a %.0f Mbit/s)"
                         % (lim["max_bitrate_vcl_mbit"], lim["max_bitrate_nal_mbit"])},
        "tier": "high (+0x9f = 1), invariato",
        "patches": r["sites"],
        "guards": {"k19_sites_kind2": "296 av-cam.bin + 14 libmpr.so: T19 li vuole come K19 li lascia; T20 tutti come K19 li lascia oppure tutti come nel file",
                   "k19_guards": "%d av-cam.bin + %d libmpr.so, come nell'header di K19" % (sum(1 for e in b["hdr"]["mp_av"] if e[2] == 0),
                                                                                           sum(1 for e in b["hdr"]["mp_lm"] if e[2] == 0)),
                   "row_and_descriptor": [{"file_off": hex(a), "bytes": x.hex()} for a, x in r["guards"]],
                   "row_and_descriptor_bytes": sum(len(x) for _, x in r["guards"]),
                   "rule": "la riga di profilo (0x100) e il descrittore (0x90) per intero, tolti i siti di K19 (%d byte, già voci kind 2) e i 28 byte del passo"
                           % r["in_k19"]},
        "unknown": ["S: che il formato dei fotogrammi che arrivano all'encoder segua i campi di av-cam (il passo) e non la richiesta di libmpr (4:2:0); "
                    "se no: croma sbagliato, registrazione rifiutata o riavvio (memoria soltanto)",
                    "S: che cosa dice l'intestazione hvcC del file",
                    "D: PROF, XML e tempo residuo restano «30M 4:2:0»"],
        "while_applied": ["il menu %s registra 5760x3840 in 4:2:2 10 bit (RExt), obiettivo 70 Mbit/s (HRD e CPB 80) invece di 4:2:0 a 33 (35)" % MENU,
                          "il PROF, l'XML e il tempo residuo della scheda dicono ancora 30M 4:2:0 (libmpr non è toccato)",
                          "le altre impostazioni non cambiano; il 25p (#511) non è toccato"],
        "put_back": "%s (i byte del 30M 4:2:0), oppure batteria fuori 10 s; dopo un K20 %s rimette lo stesso i byte" % (PUTBACK, PUTBACK),
    }


def header_text(r):
    b = r["b"]
    av, lm = [], []
    for off, n, kind, st, ch in b["hdr"]["mp_av"]:
        av.append((off, n, 2, ch, st) if kind == 1 else (off, n, 0, st, b""))
    for off, n, kind, st, ch in b["hdr"]["mp_lm"]:
        lm.append((off, n, 2, ch, st) if kind == 1 else (off, n, 0, st, b""))
    for a, x in r["guards"]:
        av.append((a, len(x), 0, x, b""))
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
    out = ["/* Generated by modding/fx30/build_chroma57_fx30.py from modding/designs/%s.json (FX30 6.01). Do not edit. */" % NAME,
           "/* av-cam.bin bytes from the E36 dump (= the 6.01 file); K19 = ogfile57r300m1_fx30_v4. kind 1: a site of this step; kind 0: a guard, bytes that",
           " * must be as in the file; kind 2 (readcheck.c RC_K2, levels 141-146): a site of K19, stock = the bytes K19 leaves, changed = the file's. */",
           '#define MP_DESIGN "%s"' % NAME,
           "#define MP_AV_FIRST 0x%xUL                 /* file offset of the first page read of av-cam.bin */" % first,
           "#define MP_AV_BYTES 0x%xUL                  /* whole pages: every entry of mp_av lies inside */" % span,
           "#define MP_MAX %d                          /* room for the entries of the longer table */" % ((longest + 31) & ~31),
           "struct mp_site { u32 off; u8 len; u8 kind; u8 stock[16]; u8 changed[16]; };"]
    for var, t, binary in (("mp_av", av, "av-cam.bin"), ("mp_lm", lm, "libmpr.so")):
        out.append("static const struct mp_site %s[] = {      /* %s: file offsets */" % (var, binary))
        out += ["    { 0x%x, %d, %d, { %s }, { %s } }," % (a, n, kind, B.h16(st), B.h16(ch)) for a, n, kind, st, ch in t]
        out.append("};")
    return "\n".join(out) + "\n", {"av": len(av), "lm": len(lm), "kind2": sum(1 for e in av + lm if e[2] == 2),
                                   "guards": sum(1 for e in av + lm if e[2] == 0)}


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    r = build(sys.argv[1])
    check = "--check" in sys.argv
    dj = json.dumps(design_json(r), indent=1, ensure_ascii=False) + "\n"
    ht, counts = header_text(r)
    bad = []
    for path, text in ((B.DES / ("%s.json" % NAME), dj), (B.HELPER / ("expected_mp_%s.h" % NAME), ht)):
        if check:
            same = path.is_file() and path.read_text(encoding="utf8") == text
            print("%-60s %s" % (path.name, "uguale" if same else "DIVERSO"))
            bad += [] if same else [path.name]
        else:
            path.write_text(text, encoding="utf8", newline="\n")
            print("scritto", path.name)
    print("  %s: riga %#x, siti %s, voci av %d / lm %d (kind 2: %d, guardie %d)" % (NAME, r["row"], [s["file_off"] for s in r["sites"]],
                                                                                counts["av"], counts["lm"], counts["kind2"], counts["guards"]))
    if bad:
        raise SystemExit("diversi: %s" % bad)


if __name__ == "__main__":
    main()
