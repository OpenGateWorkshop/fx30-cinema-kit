"""FX30 6.01: il passo R19 / Q19 che, SOPRA il 5.7K dell'autore (K19 = ogfile57r300m1_fx30_v4),
porta l'impostazione XAVC HS 4K 23.98p «50M» a 150 Mbit/s. Solo progetto e banco: niente camera.

  python -I -B windows/tools/modding/fx30/build_bitrate57_fx30.py <cartella del dump E36>      (scrive i 2 design e i 2 header)
  python -I -B windows/tools/modding/fx30/build_bitrate57_fx30.py <E36> --check                (rifà tutto e confronta coi file in git)

Che cosa fa:
  - prende i byte veri delle tabelle dell'encoder dal dump E36 della camera (av-cam.bin 0x390000 + 0x46000; il dump dice sha256_camera ==
    sha256_pc, cioè byte per byte il file 6.01) e controlla che ogni sito av-cam di K19 abbia lì i byte «old» del design v4;
  - costruisce lo stato «K19 applicato» = E36 + i byte «new» di K19;
  - trova le due righe di profilo del 50M a 23.98p (descrittore #537 4:2:2 chiave 101705, #521 4:2:0 chiave 102002, classe 34) e controlla
    che, nello stato K19, abbiano 5760x3840, level 180 (6.0), high tier e il blocco del bitrate stock della classe 34 (50 / 58 / 58);
  - prende il blocco del bitrate (24 byte da +0xac: obiettivo, HRD, CPB) dalla voce Sony della classe 23 (150 / 160 / 160 Mbit/s, HEVC 3840,
    descrittori #431-#436): unico in tutte le sue righe. Controlla che in ogni classe con righe 4:2:0 e 4:2:2 il blocco sia lo stesso (il blocco
    dipende dalla classe, non dalla crominanza) e che a 23.98p le righe di due classi differiscano solo per classe, chiave e blocco;
  - scrive i due design JSON (modding/designs/bitrate57_150m_hs42x_fx30_v1.json) e i due header (helper/expected_mp_...h) per readcheck.c
    livelli 141/142 (R19/R20, 4:2:2) e 143/144 (Q19/Q20, 4:2:0).
Guardie dell'header: i 296 + 14 siti di K19 come voci «kind 2» (byte di K19 applicato / byte del file), le 31 + 13 guardie di K19, e la riga di
profilo (0x100 byte) e il descrittore (0x90 byte) del 50M per intero, tolti i siti di K19 e i 24 byte del passo.
"""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
DES = TOOLS / "modding/designs"
HELPER = TOOLS / "camera_tests/CT6_memory_read_check/helper"
K19_DESIGN = DES / "ogfile57r300m1_fx30_v4.json"
K19_HEADER = HELPER / "expected_mp_ogfile57r300m1_fx30_v4.h"
V2_DESIGN = DES / "ogfile2560_hs_s_fx30_v2.json"
AVB, AVLEN = 0x390000, 0x46000                   # lo span di E36 (avcam_tables_av-cam_bin_390000.bin)
DESC, DSIZE, NDESC = 0x392758, 0x90, 689          # build_ogfile.OTHER_BUILDS["fx30_601"] (gen_fx30_write.py, run_ogfile_emu_fx30.py)
PROF_LO, PROF_HI = 0x3A9000, 0x3D5CE8            # le tabelle delle righe di profilo (PROFILE_END di gen_fx30_write.py)
RATE_OFF, LEVEL_OFF, TIER_OFF, PROFILE_IDC = 0xAC, 0x9E, 0x9F, 0x9D
SOURCE_CLASS = 23                                 # la voce Sony da 150 Mbit/s («150M 4:2:0», 59.94p / 50p)
VARIANTS = {
    "hs422": {"step": "R19", "putback": "R20", "levels": (141, 142), "descriptor": 537, "key": 101705, "row": 0x3CC4E8,
              "chroma": 1, "format": "4:2:2 10-bit", "profile_idc": 4, "menu": "XAVC HS 4K, 24p (23.98p), 50M 4:2:2 10 bit"},
    "hs420": {"step": "Q19", "putback": "Q20", "levels": (143, 144), "descriptor": 521, "key": 102002, "row": 0x3CB4E8,
              "chroma": 0, "format": "4:2:0 10-bit", "profile_idc": 2, "menu": "XAVC HS 4K, 24p (23.98p), 50M 4:2:0 10 bit"},
}
hx = lambda b: ", ".join("0x%02x" % x for x in b)
h16 = lambda b: hx(b.ljust(16, b"\0"))


def name_of(v):
    return "bitrate57_150m_%s_fx30_v1" % v


def rate_six(b, o):
    return struct.unpack_from("<6I", b, o)


def mbit(six):
    """(obiettivo, HRD, CPB) in Mbit/s, con la regola dell'HRD H.265 ((v + 1) << (6 + s), CPB (v + 1) << (4 + s)) e con quella che l'autore usa
    in build_og57.rate_figures (v << ...): differiscono di meno di 0,001%."""
    s0, v0, s1, v1, s2, v2 = six
    hrd = (((v0 + 1) << (6 + s0)) / 1e6, ((v1 + 1) << (6 + s1)) / 1e6, ((v2 + 1) << (4 + s2)) / 1e6)
    author = ((v0 << (6 + s0)) / 1e6, (v1 << (6 + s1)) / 1e6, (v2 << (4 + s2)) / 1e6)
    return hrd, author


def parse_header(path):
    """Le voci di un header expected_mp_*.h: {'mp_av': [(off, len, kind, stock, changed)], 'mp_lm': [...]}."""
    text = path.read_text(encoding="utf8")
    out = {}
    for var in ("mp_av", "mp_lm"):
        body = re.search(r"static const struct mp_site %s\[\] = \{.*?\n(.*?)\n\};" % var, text, re.S).group(1)
        rows = []
        for ln in body.splitlines():
            m = re.match(r"\s*\{ 0x([0-9a-f]+), (\d+), (\d), \{ ([^}]*) \}, \{ ([^}]*) \} \},$", ln)
            assert m, ln
            n = int(m.group(2))
            st = bytes(int(x, 16) for x in m.group(4).split(", "))[:n]
            ch = bytes(int(x, 16) for x in m.group(5).split(", "))[:n]
            rows.append((int(m.group(1), 16), n, int(m.group(3)), st, ch))
        out[var] = rows
    return out


def load(e36):
    e36 = Path(e36)
    av = (e36 / "avcam_tables_av-cam_bin_390000.bin").read_bytes()
    spans = json.loads((e36 / "encdump_spans.json").read_text(encoding="utf8"))
    sp = next(s for s in spans["spans"] if s["name"] == "avcam_tables")
    assert len(av) == AVLEN and int(sp["offset"], 16) == AVB and sp["ok"] and sp["sha256_camera"] == sp["sha256_pc"] == hashlib.sha256(av).hexdigest(), \
        "il dump E36 non è quello atteso (span 0 delle tabelle av-cam uguale al file 6.01)"
    return av


class Mem:
    """Una vista per offset di file su un pezzo di av-cam.bin."""

    def __init__(self, data, base=AVB):
        self.b, self.base = bytearray(data), base

    def __getitem__(self, s):
        if isinstance(s, slice):
            return bytes(self.b[s.start - self.base:s.stop - self.base])
        return self.b[s - self.base]

    def put(self, off, data):
        self.b[off - self.base:off - self.base + len(data)] = data

    def u32(self, off):
        return struct.unpack_from("<I", self.b, off - self.base)[0]

    def u16(self, off):
        return struct.unpack_from("<H", self.b, off - self.base)[0]


def descriptors(m):
    out = []
    for k in range(NDESC):
        o = DESC + k * DSIZE
        f = struct.unpack("<7I", m[o:o + 28])
        out.append({"k": k, "o": o, "codec": f[0], "infr": f[1], "codfr": f[2], "cls": f[4], "chroma": f[5], "bitl": f[6], "key": m.u32(o + 0x28),
                    "wh": (m.u16(o + 0x7E), m.u16(o + 0x80)), "core": m[o + 0x78]})
    return out


def profile_rows(m, descs):
    """chiave -> offset della riga di profilo (formato, classe e chiave uguali a quelli del descrittore; una sola riga per chiave HEVC)."""
    by_key = {}
    for o in range(PROF_LO, PROF_HI - 0xFF, 4):
        by_key.setdefault(m.u32(o + 0x20), []).append(o)
    rows = {}
    for d in descs:
        if d["codec"] != 0xE:
            continue
        hits = [o for o in by_key.get(d["key"], []) if m.u32(o) == d["codec"] and m.u32(o + 0x14) == d["cls"]]
        assert len(hits) == 1, (d["k"], d["key"], [hex(h) for h in hits])
        rows[d["key"]] = hits[0]
    return rows


def evidence(m, descs, rows):
    """Il blocco della classe 23, e i controlli che giustificano di copiarlo sulla riga del 50M."""
    hevc = [d for d in descs if d["codec"] == 0xE]
    blocks = {}
    for d in hevc:
        blocks.setdefault(d["cls"], {}).setdefault(rate_six(m.b, rows[d["key"]] - AVB + RATE_OFF), []).append((d["k"], d["chroma"]))
    assert all(len(v) == 1 for v in blocks.values()), "una classe HEVC con due blocchi del bitrate"
    both = {c: sorted({ch for _, ch in next(iter(v.values()))}) for c, v in blocks.items()}
    chroma_free = sorted(c for c, ch in both.items() if ch == [0, 1])
    src = blocks[SOURCE_CLASS]
    six = next(iter(src))
    src_desc = sorted(k for k, _ in src[six])
    assert six == (1, 1171874, 8, 9764, 6, 156249), six
    hrd, author = mbit(six)
    assert abs(hrd[0] - 150) < 0.01 and abs(hrd[1] - 160) < 0.02 and abs(hrd[2] - 160) < 0.01
    # a 23.98p (codice 5, 3840x2160, un core) le righe di classi diverse differiscono solo per classe (+0x14), chiave (+0x20) e blocco
    base = [d for d in hevc if d["codfr"] == 5 and d["wh"] == (3840, 2160) and d["core"] == 0 and not d["infr"]]
    pairs = []
    skip = set(range(0x14, 0x18)) | set(range(0x20, 0x24)) | set(range(RATE_OFF, RATE_OFF + 24))
    for a in base:
        for b in base:
            if a["k"] < b["k"] and (a["chroma"], a["bitl"]) == (b["chroma"], b["bitl"]) and a["cls"] != b["cls"]:
                ra, rb = m[rows[a["key"]]:rows[a["key"]] + 0x100], m[rows[b["key"]]:rows[b["key"]] + 0x100]
                diff = [hex(o) for o in range(0x100) if ra[o] != rb[o] and o not in skip]
                pairs.append({"a": a["k"], "b": b["k"], "classes": [a["cls"], b["cls"]], "other_bytes_that_differ": diff})
    return six, src_desc, chroma_free, pairs


def build(e36):
    av = load(e36)
    k19 = json.loads(K19_DESIGN.read_text(encoding="utf8"))
    assert k19["design"] == "ogfile57r300m1_fx30_v4" and k19["build"] == "fx30_601"
    stock, state = Mem(av), Mem(av)
    k19_av = [(int(p["file_off"], 16), bytes.fromhex(p["old"]), bytes.fromhex(p["new"])) for p in k19["patches"] if p["binary"] == "av-cam.bin"]
    assert len(k19_av) == 296
    for off, old, new in k19_av:
        assert AVB <= off and off + len(old) <= AVB + AVLEN and stock[off:off + len(old)] == old, "E36 non ha i byte di partenza di K19 a %#x" % off
        state.put(off, new)
    hdr = parse_header(K19_HEADER)
    assert sum(1 for e in hdr["mp_av"] if e[2] == 1) == 296 and sum(1 for e in hdr["mp_lm"] if e[2] == 1) == 14
    assert sorted((e[0], e[3], e[4]) for e in hdr["mp_av"] if e[2] == 1) == sorted(k19_av), "header e design di K19 non coincidono"
    for off, n, kind, st, _ in hdr["mp_av"]:
        if kind == 0:
            assert stock[off:off + n] == st, "una guardia di K19 non è nei byte di E36 (%#x)" % off
    descs = descriptors(stock)
    rows = profile_rows(stock, descs)
    six, src_desc, chroma_free, pairs = evidence(stock, descs, rows)
    k19_bytes = set()
    for off, n, _, _, _ in hdr["mp_av"]:
        k19_bytes |= set(range(off, off + n))
    results = {}
    for v, cfg in VARIANTS.items():
        d = descs[cfg["descriptor"]]
        po = rows[d["key"]]
        assert (d["codec"], d["codfr"], d["infr"], d["cls"], d["chroma"], d["bitl"], d["key"], d["wh"], d["core"]) == \
            (0xE, 5, 0, 34, cfg["chroma"], 1, cfg["key"], (3840, 2160), 0), d
        assert po == cfg["row"], hex(po)
        # nello stato K19 applicato: 5760x3840, due core, level 180, high tier, M = 1, blocco del 50M
        o = d["o"]
        assert (state.u16(o + 0x7E), state.u16(o + 0x80), state[o + 0x78], state.u32(o + 0x38), state.u32(o + 0x3C), state[o + 0x85]) == (5760, 3840, 2, 2, 6, 1)
        assert (state.u16(po + 4), state.u16(po + 6), state.u16(po + 0x8A), state.u16(po + 0x8C), state.u16(po + 0x4C), state.u16(po + 0x56)) == (5760, 3840, 5760, 3840, 8640, 1920)
        assert (state[po + LEVEL_OFF], stock[po + LEVEL_OFF], state[po + TIER_OFF], state[po + PROFILE_IDC], state[po + 0x97]) == (180, 150, 1, cfg["profile_idc"], 1)
        assert state.u32(po + 0xA8) == 90000 and state.u32(po + 0x14) == 34 and state.u32(po + 0x20) == cfg["key"]
        old_six = rate_six(state.b, po - AVB + RATE_OFF)
        assert old_six == (0, 781249, 6, 14159, 4, 226561) and rate_six(stock.b, po - AVB + RATE_OFF) == old_six
        sites = []
        names = ("obiettivo (bit rate medio)", "HRD: bit_rate_scale, bit_rate_value_minus1", "CPB: cpb_size_scale, cpb_size_value_minus1")
        o_hrd, o_aut = mbit(old_six)
        n_hrd, n_aut = mbit(six)
        for j in range(3):
            off = po + RATE_OFF + 8 * j
            old, new = state[off:off + 8], struct.pack("<II", *six[2 * j:2 * j + 2])
            assert not (set(range(off, off + 8)) & k19_bytes), "un sito del passo cade su una voce di K19"
            sites.append({"binary": "av-cam.bin", "kind": "B1-rate", "file_off": hex(off), "va": hex(off), "old": old.hex(), "new": new.hex(),
                          "note": "profile key %d (#%d, %s, 23.98p, classe 34): %s +%#x: (%d, %d) -> (%d, %d), %.3f -> %.3f Mbit/s "
                                  "(i valori della classe 23 di Sony, descrittori %s)"
                                  % (cfg["key"], d["k"], cfg["format"], names[j], RATE_OFF + 8 * j, old_six[2 * j], old_six[2 * j + 1], six[2 * j], six[2 * j + 1],
                                     o_hrd[j], n_hrd[j], src_desc),
                          "code": False})
        site_bytes = set(range(po + RATE_OFF, po + RATE_OFF + 24))
        guards = []
        for lo, n in ((po, 0x100), (o, DSIZE)):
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
        assert all(state[a:a + len(b)] == stock[a:a + len(b)] for a, b in guard_entries), "una guardia di riga è cambiata da K19"
        covered = sum(len(b) for _, b in guard_entries)
        in_row_k19 = len([a for a in range(po, po + 0x100) if a in k19_bytes]) + len([a for a in range(o, o + DSIZE) if a in k19_bytes])
        assert covered + in_row_k19 + 24 == 0x100 + DSIZE
        # i byte della riga dopo il passo: la riga della classe 23 «a 23.98p», cioè quella del 50M con il blocco della classe 23 (classe +0x14 invariata)
        after = Mem(state.b)
        for s in sites:
            after.put(int(s["file_off"], 16), bytes.fromhex(s["new"]))
        results[v] = {"cfg": cfg, "desc": d, "row": po, "sites": sites, "guards": guard_entries, "old_six": old_six,
                      "row_k19": state[po:po + 0x100], "row_after": after[po:po + 0x100], "in_row_k19": in_row_k19}
    return {"stock": stock, "state": state, "k19_av": k19_av, "hdr": hdr, "six": six, "src_desc": src_desc, "chroma_free": chroma_free,
            "pairs": pairs, "results": results, "k19": k19}


def hevc_limits(level_idc, profile_idc, tier=1):
    """H.265 tabella A.8 (MaxBR, MaxCPB in unità di 1000 / 1100 bit) e A.9 (CpbVclFactor, CpbNalFactor) per i level 6.x, high tier."""
    maxbr = {180: 240000, 183: 480000, 186: 800000}[level_idc] if tier else {180: 60000, 183: 120000, 186: 240000}[level_idc]
    maxcpb = maxbr
    vcl, nal = {1: (1000, 1100), 2: (1000, 1100), 4: (1667, 1834)}[profile_idc]     # Main, Main 10; RExt Main 4:2:2 10
    return {"max_bitrate_vcl_mbit": maxbr * vcl / 1e6, "max_bitrate_nal_mbit": maxbr * nal / 1e6, "max_cpb_vcl_mbit": maxcpb * vcl / 1e6,
            "max_cpb_nal_mbit": maxcpb * nal / 1e6}


def design_json(b, v):
    r = b["results"][v]
    cfg, d = r["cfg"], r["desc"]
    o_hrd, o_aut = mbit(r["old_six"])
    n_hrd, n_aut = mbit(b["six"])
    lim = hevc_limits(180, cfg["profile_idc"])
    assert n_hrd[1] <= lim["max_bitrate_vcl_mbit"] and n_hrd[2] <= lim["max_cpb_vcl_mbit"]
    return {
        "design": name_of(v),
        "title": "%s a 150 Mbit/s sopra il 5.7K (K19 = ogfile57r300m1_fx30_v4): il blocco del bitrate della riga di profilo (obiettivo, HRD, CPB) "
                 "con i valori della voce Sony da 150 Mbit/s (classe 23)" % cfg["menu"],
        "generated_by": "modding/fx30/build_bitrate57_fx30.py <lettura delle tabelle dell'encoder>",
        "family": "hs",
        "build": "fx30_601",
        "status": "generated without the firmware files",
        "format": "XAVC HS 4K (HEVC) %s, 23.98p" % cfg["format"],
        "goes_on_top_of": "ogfile57r300m1_fx30_v4 (K19), con og57n_fx30_v1 (K5), og57cp_fx30_v1 (K16) e S16: il 5.7K dell'autore applicato",
        "steps": {"apply": cfg["step"], "put_back": cfg["putback"], "readcheck_levels": list(cfg["levels"]),
                  "code": "readcheck.c livelli 19 (apply) / 20 (put back), compilati con -DLEVEL=%d / %d (RC_SHOWN, RC_K2)" % cfg["levels"]},
        "source_of_the_bytes": {
            "table_bytes": "una lettura delle tabelle dell'encoder della camera (cartella con avcam_tables_av-cam_bin_390000.bin e encdump_spans.json: av-cam.bin 0x390000 + 0x46000, gli stessi byte del file 6.01)",
            "k19_state": "E36 con i 296 byte «new» av-cam.bin del design ogfile57r300m1_fx30_v4 (tutti i 296 «old» uguali a E36)",
            "new_block": "il blocco della classe 23 di Sony (HEVC 3840x2160, 150 / 160 / 160 Mbit/s), descrittori %s, uguale in tutte le sue righe" % b["src_desc"],
            "why_this_block": ["è l'unica voce HEVC in camera fra 120 e 170 Mbit/s (le altre vicine: classe 24 = 140 Mbit/s 4:2:2, classe 21 = 200)",
                               "il blocco dipende dalla classe, non dalla crominanza: le classi %s hanno righe 4:2:0 e 4:2:2 con lo stesso blocco" % b["chroma_free"],
                               "a 23.98p le righe di classi diverse (stessa crominanza) differiscono solo per classe +0x14, chiave +0x20 e blocco: %d coppie, "
                               "%d con altri byte diversi" % (len(b["pairs"]), sum(1 for p in b["pairs"] if p["other_bytes_that_differ"])),
                               "è lo schema di K19: copiare per intero il blocco di una voce Sony esistente (K19 per il 100M: le righe 5760x3240 della "
                               "classe 15, 300 / 339,9 / 340)"]},
        "row": {"descriptor": d["k"], "descriptor_file_off": hex(d["o"]), "profile_key": cfg["key"], "profile_file_off": hex(r["row"]), "quality_class": 34,
                "menu": cfg["menu"], "chroma": cfg["format"], "rate": "23.98p (coding-rate code 5)"},
        "bit_rate": {
            "fields": "+0xac obiettivo (scala, valore), +0xb4 HRD bit_rate (scala, valore_minus1), +0xbc CPB (scala, valore_minus1)",
            "before_k19_state": {"words": list(r["old_six"]), "mbit_hrd_rule": [round(x, 3) for x in o_hrd], "mbit_author_rule": [round(x, 3) for x in o_aut]},
            "after": {"words": list(b["six"]), "mbit_hrd_rule": [round(x, 3) for x in n_hrd], "mbit_author_rule": [round(x, 3) for x in n_aut]},
            "ratio_after_over_before": [round(n / o, 3) for n, o in zip(n_hrd, o_hrd)],
            "k19_for_comparison": "100M: 97 / 100 / 100 -> 300 / 339,9 / 340 (x3,09 / x3,40 / x3,40)",
            "rule_if_no_sony_entry": "non usata: con la regola «x3» del K19 sull'obiettivo (50 -> 150) l'HRD e il CPB andrebbero calcolati (58 -> 174), "
                                     "valori che la camera non ha mai usato; la voce Sony esiste e si usa quella"},
        "level": {"k19_state": 180, "after": 180, "changed": False,
                  "why": "150 / 160 Mbit/s stanno nel level 6.0 high tier (H.265 A.8/A.9, %s: HRD VCL fino a %.0f, NAL fino a %.0f Mbit/s, CPB fino a %.0f Mbit)"
                         % ("Main 4:2:2 10" if cfg["profile_idc"] == 4 else "Main 10", lim["max_bitrate_vcl_mbit"], lim["max_bitrate_nal_mbit"], lim["max_cpb_vcl_mbit"]),
                  "reference_entry_level": "le righe Sony della classe 23 hanno level 153 (5.1) perché sono 3840x2160 a 59.94 / 50p: il 5.1 viene dalla frequenza "
                                           "dei campioni, non dal bitrate. A 5760x3840 serve comunque il 6.x, e K19 ha già messo 180"},
        "tier": "high (+0x9f = 1), invariato",
        "patches": r["sites"],
        "guards": {"k19_sites_kind2": "%d av-cam.bin + %d libmpr.so: R19/Q19 li vogliono come K19 li lascia; R20/Q20 tutti come K19 li lascia oppure tutti come nel file"
                                      % (296, 14),
                   "k19_guards": "%d av-cam.bin + %d libmpr.so, come nell'header di K19" % (sum(1 for e in b["hdr"]["mp_av"] if e[2] == 0),
                                                                                           sum(1 for e in b["hdr"]["mp_lm"] if e[2] == 0)),
                   "row_and_descriptor": [{"file_off": hex(a), "bytes": x.hex()} for a, x in r["guards"]],
                   "row_and_descriptor_bytes": sum(len(x) for _, x in r["guards"]),
                   "rule": "la riga di profilo (0x100) e il descrittore (0x90) per intero, tolti i siti di K19 (%d byte, già voci kind 2) e i 24 byte del passo"
                           % r["in_row_k19"]},
        "while_applied": ["il menu %s registra con obiettivo 150 Mbit/s (HRD e CPB 160) invece di 50 (58); tutto il resto del 5.7K come K19" % cfg["menu"],
                          "il PROF, l'XML e il tempo residuo della scheda dicono ancora 50 Mbit/s (libmpr non è toccato, come con K19)",
                          "le altre impostazioni non cambiano; il 25p (#520 4:2:0 classe 34) non è toccato"],
        "put_back": "%s (byte del 50M), oppure batteria fuori 10 s; dopo un K20 %s rimette lo stesso i byte (le voci di K19 risultano tutte come nel file)"
                    % (cfg["putback"], cfg["putback"]),
    }


def header_text(b, v):
    r = b["results"][v]
    name = name_of(v)
    av, lm = [], []
    for off, n, kind, st, ch in b["hdr"]["mp_av"]:
        av.append((off, n, 2, ch, st) if kind == 1 else (off, n, 0, st, b""))
    for off, n, kind, st, ch in b["hdr"]["mp_lm"]:
        lm.append((off, n, 2, ch, st) if kind == 1 else (off, n, 0, st, b""))
    for a, x in r["guards"]:
        av.append((a, len(x), 0, x, b""))
    for s in r["sites"]:
        old, new = bytes.fromhex(s["old"]), bytes.fromhex(s["new"])
        av.append((int(s["file_off"], 16), len(old), 1, old, new))
    av.sort()
    lm.sort()
    for t in (av, lm):
        assert all(t[k][0] + t[k][1] <= t[k + 1][0] for k in range(len(t) - 1)), "voci sovrapposte"
        assert all(0 < e[1] <= 16 for e in t)
    first = av[0][0] & ~0xFFF
    span = ((max(a + n for a, n, *_ in av) - first) + 0xFFF) & ~0xFFF
    assert (first, span) == (0x390000, 0x3E000), (hex(first), hex(span))
    longest = max(len(av), len(lm))
    out = ["/* Generated by modding/fx30/build_bitrate57_fx30.py from modding/designs/%s.json (FX30 6.01). Do not edit. */" % name,
           "/* av-cam.bin bytes from the E36 dump (= the 6.01 file); K19 = ogfile57r300m1_fx30_v4. kind 1: a site of this step; kind 0: a guard, bytes that",
           " * must be as in the file; kind 2 (readcheck.c RC_K2, levels 141-144): a site of K19, stock = the bytes K19 leaves, changed = the file's. */",
           '#define MP_DESIGN "%s"' % name,
           "#define MP_AV_FIRST 0x%xUL                 /* file offset of the first page read of av-cam.bin */" % first,
           "#define MP_AV_BYTES 0x%xUL                  /* whole pages: every entry of mp_av lies inside */" % span,
           "#define MP_MAX %d                          /* room for the entries of the longer table */" % ((longest + 31) & ~31),
           "struct mp_site { u32 off; u8 len; u8 kind; u8 stock[16]; u8 changed[16]; };"]
    for var, t, binary in (("mp_av", av, "av-cam.bin"), ("mp_lm", lm, "libmpr.so")):
        out.append("static const struct mp_site %s[] = {      /* %s: file offsets */" % (var, binary))
        out += ["    { 0x%x, %d, %d, { %s }, { %s } }," % (a, n, kind, h16(st), h16(ch)) for a, n, kind, st, ch in t]
        out.append("};")
    return "\n".join(out) + "\n", {"av": len(av), "lm": len(lm), "sites": len(r["sites"]), "kind2": sum(1 for e in av + lm if e[2] == 2),
                                   "guards": sum(1 for e in av + lm if e[2] == 0)}


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    b = build(sys.argv[1])
    check = "--check" in sys.argv
    bad = []
    for v in VARIANTS:
        dj = json.dumps(design_json(b, v), indent=1, ensure_ascii=False) + "\n"
        ht, counts = header_text(b, v)
        for path, text in ((DES / ("%s.json" % name_of(v)), dj), (HELPER / ("expected_mp_%s.h" % name_of(v)), ht)):
            if check:
                same = path.is_file() and path.read_text(encoding="utf8") == text
                print("%-60s %s" % (path.name, "uguale" if same else "DIVERSO"))
                bad += [] if same else [path.name]
            else:
                path.write_text(text, encoding="utf8", newline="\n")
                print("scritto", path.relative_to(TOOLS.parent.parent))
        r = b["results"][v]
        print("  %s: riga %#x, siti %s, voci av %d / lm %d (kind 2: %d, guardie %d)" % (name_of(v), r["row"], [s["file_off"] for s in r["sites"]],
                                                                                    counts["av"], counts["lm"], counts["kind2"], counts["guards"]))
    if bad:
        raise SystemExit("diversi: %s" % bad)


if __name__ == "__main__":
    main()
