"""Verificatore del passo NRT XML, adattato da contrib/fx30_nrt_xml/verify_fx30_nrt_xml.py dell'autore. SOLO PC.

  python -I -B windows/tools/nrt_xml/verifica_nrt_xml.py              tutto quello che gira senza libmpr.so
  python -I -B windows/tools/nrt_xml/verifica_nrt_xml.py --libmpr F   anche l'Init vero e SetVideoLayout vero
                                                                                              dell'autore sul libmpr.so 6.01 (NON ESEGUITO
                                                                                              QUI: il file non e' nel repository)

Cosa controlla:
 1. Il design con le funzioni dell'autore (verify_design_against_bytes, apply_design, putback_design) su un'immagine fatta dei soli byte noti
    (guardie e siti): schema, byte di serie e nuovi, decodifica Capstone, guardia rovinata rifiutata, putback bit per bit; nessun sito in
    comune con le guardie, con i siti di serie dell'autore fuori dallo stesso tratto, ne' con i siti libmpr.so di ogni nostro design.
 2. Unicorn sulle 15 istruzioni (0x250290 ... 0x2502cc, fino alla chiamata di SetVideoLayout a 0x2502d0), di serie, dell'autore
    (nrt_xml_fx30_601_guarded) e nostre, per ogni modo della camera (UHD, FHD, proxy, DCI, 8K) e ogni stato della riga 0 di
    g_videoParamComb (di serie, open gate 3.8K, 5.7K, ogni fascia 3.8K e 5.7K): VideoLayout, argomenti x0..x3, registri da preservare,
    byte scritti (solo dentro VideoLayout), e l'XML che SetVideoLayout ne fa (il modello dell'autore: pixel e numOfVerticalLine in
    decimale, aspectRatio solo con b_aspectValid, dalla tabella 0..4).
I byte di serie del tratto e delle guardie sono quelli che l'autore ha letto sul libmpr.so 6.01 (SHA nel design): qui non c'e' il file intero.
"""
import importlib.util
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_ARM64, UC_HOOK_MEM_WRITE, UC_MODE_ARM, Uc
from unicorn import arm64_const as R

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
REPO = TOOLS.parent.parent
CONTRIB = REPO / "contrib" / "fx30_nrt_xml"
DESIGNS = TOOLS / "modding" / "designs"
NOSTRO = DESIGNS / "nrt_xml_misure_fx30_v1.json"
AUTORE = CONTRIB / "nrt_xml_fx30_601_guarded.json"
FASCE57 = TOOLS / "fasce" / "fasce.json"

_spec = importlib.util.spec_from_file_location("verify_fx30_nrt_xml", CONTRIB / "verify_fx30_nrt_xml.py")
V = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V)

COMB0 = 0x2CB13C
BASE = 0x7F10000000                # come l'autore (ASLR_BASE)
IMG = 0x2E2000
STACK, STACK_SZ = 0x7F20000000, 0x10000
HEAP = 0x7F30000000
FRAME = STACK + 0x8000             # x29 di Init
INNER = HEAP + 0x200               # [x22 + 8]: l'oggetto NRT interno
SPAN0, SPAN1, CALL = 0x250290, 0x2502CC, 0x2502D0
LAYOUT0, LAYOUT1 = 0x70, 0xB0      # VideoLayout: x29 + 0x70 ... + 0xaf
# i byte di VideoLayout che SetVideoLayout legge (il resto e' riempimento): 0x70 pixel, 0x74 vline, 0x78 b_aspectValid, 0x7c aspectRatio,
# 0x80 b_pixelAspectValid, 0x88 puntatore e 0x90 lunghezza della stringa, 0x98 il suo primo byte, 0xa8 flag e 0xac valore opzionali
SIGNIFICATIVI = [(0x70, 8), (0x78, 1), (0x7C, 4), (0x80, 1), (0x88, 16), (0x98, 1), (0xA8, 1), (0xAC, 4)]

# I modi della camera: il descrittore che XavcsMovieWriter passa a Init (larghezza, altezza, aspectRatio) per ogni formato (l'autore,
# 0x1164a8.. e 0x116234..); UHD e' 3840x2160 anche quando il file e' open gate, 5.7K o una fascia (lo mostra l'XML delle clip).
MODI = {"UHD 4K": (3840, 2160, 1), "FHD": (1920, 1080, 1), "proxy 720p": (1280, 720, 1), "DCI 4K": (4096, 2160, 2), "8K": (7680, 4320, 1)}
# Le fasce 3.8K (larghezza 3840); le 5.7K vengono da windows/tools/fasce/fasce.json.
FASCE38 = {"1.66": 2320, "1.85": 2080, "1.90": 2032, "2.00": 1920, "2.10": 1824, "2.20": 1744, "2.35": 1632, "2.39/2.40": 1600, "2.66": 1440}


def stati_riga():
    """{nome: (larghezza, altezza)} della riga 0 di g_videoParamComb in ogni stato del kit (None = di serie)."""
    s = {"di serie (nessun passo encoder)": (3840, 2160), "open gate 3.8K (L19)": (3840, 2560), "5.7K (K19)": (5760, 3840)}
    for k, h in FASCE38.items():
        s["fascia 3.8K %s" % k] = (3840, h)
    for b in json.loads(FASCE57.read_text(encoding="utf8"))["bands"]:
        s["fascia 5.7K %s" % b["label"]] = (b["file"]["width"], b["file"]["height"])
    return s


def immagine_nota(design_span, guards_design):
    """Un'immagine di libmpr.so con i soli byte noti: le guardie, il tratto (i 'old' o i 'new' di un design) e la riga 0 di serie."""
    img = bytearray(IMG)
    for g in guards_design["guards"]:
        o = int(g["file_off"], 16)
        b = bytes.fromhex(g["bytes"])
        img[o:o + len(b)] = b
    for o, b in design_span.items():
        img[o:o + len(b)] = b
    img[COMB0:COMB0 + 4] = bytes.fromhex("000f7008")
    return img


def tratto(design, quali):
    return {int(p["file_off"], 16): bytes.fromhex(p[quali]) for p in design["patches"]}


def esegui(img, riga, modo):
    """Esegue 0x250290 ... 0x2502cc (fino alla bl di SetVideoLayout) con la riga 0 = riga e il descrittore del modo."""
    w, h, asp = modo
    im = bytearray(img)
    im[COMB0:COMB0 + 4] = struct.pack("<HH", *riga)
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(BASE, IMG)
    uc.mem_write(BASE, bytes(im))
    uc.mem_map(STACK, STACK_SZ)
    uc.mem_map(HEAP, 0x10000)
    uc.reg_write(R.UC_ARM64_REG_CPACR_EL1, 3 << 20)
    uc.mem_write(STACK, b"\xa5" * STACK_SZ)                    # disegno: si vede quali byte vengono scritti
    param = bytearray(b"\x5a" * 0x140)
    struct.pack_into("<I", param, 0x48, asp)
    struct.pack_into("<HH", param, 0x5C, w, h)
    uc.mem_write(HEAP + 0x400, bytes(param))
    uc.mem_write(HEAP + 0x100 + 8, struct.pack("<Q", INNER))
    regs = {i: 0x1111111100000000 + i for i in range(31)}       # valori riconoscibili in ogni registro
    regs.update({29: FRAME, 21: FRAME + 0x70, 0: FRAME + 0x98, 20: HEAP + 0x400, 22: HEAP + 0x100, 3: FRAME + 0x6C, 19: 0})
    for i, v in regs.items():
        uc.reg_write(getattr(R, "UC_ARM64_REG_X%d" % i) if i < 29 else (R.UC_ARM64_REG_X29 if i == 29 else R.UC_ARM64_REG_X30), v)
    uc.reg_write(R.UC_ARM64_REG_SP, FRAME - 0x100)
    scritti = []
    uc.hook_add(UC_HOOK_MEM_WRITE, lambda u, acc, a, size, val, ud: scritti.append((a, size)))
    uc.emu_start(BASE + SPAN0, BASE + CALL, count=64)
    assert uc.reg_read(R.UC_ARM64_REG_PC) == BASE + CALL
    fuori = [(hex(a), n) for a, n in scritti if not (FRAME + LAYOUT0 <= a and a + n <= FRAME + LAYOUT1)]
    raw = bytes(uc.mem_read(FRAME + LAYOUT0, LAYOUT1 - LAYOUT0))
    out = {"x%d" % i: uc.reg_read(getattr(R, "UC_ARM64_REG_X%d" % i)) for i in range(29)}
    out.update(x29=uc.reg_read(R.UC_ARM64_REG_X29), x30=uc.reg_read(R.UC_ARM64_REG_X30), sp=uc.reg_read(R.UC_ARM64_REG_SP))
    return {"raw": raw, "regs": out, "fuori": fuori, "iniziali": regs}


def significativi(raw):
    return b"".join(raw[o - LAYOUT0:o - LAYOUT0 + n] for o, n in SIGNIFICATIVI)


def xml(raw):
    """Il modello di SetVideoLayout (0x2311ec) che l'autore ha emulato sul file vero."""
    pixel, vline = struct.unpack_from("<II", raw, 0)
    a = '<VideoLayout pixel="%d" numOfVerticalLine="%d"' % (pixel, vline)
    if raw[0x78 - LAYOUT0]:
        a += ' aspectRatio="%s"' % V.ASPECT_ENUM_NAMES.get(struct.unpack_from("<I", raw, 0x7C - LAYOUT0)[0], "UNKNOWN")
    return a + "/>"


def controlla_registri(r, nome):
    """Dopo il tratto: argomenti di SetVideoLayout giusti; i registri che Init tiene (x19..x30, sp) e x3 come prima."""
    g = r["regs"]
    assert g["x0"] == INNER, nome                               # 0x2502cc: ldr x0, [x22, #8]
    assert g["x1"] & 0xFFFFFFFF == 0xFFFFFFFF, nome
    assert g["x2"] == FRAME + 0x70, nome
    assert g["x3"] == FRAME + 0x6C, nome
    for i in list(range(19, 29)):
        assert g["x%d" % i] == r["iniziali"][i], (nome, i)
    assert g["x29"] == FRAME and g["x30"] == r["iniziali"][30] and g["sp"] == FRAME - 0x100, nome
    toccati = sorted(i for i in range(4, 19) if g["x%d" % i] != r["iniziali"][i])
    assert set(toccati) <= {4, 5, 6, 7, 9}, (nome, toccati)
    assert r["fuori"] == [], (nome, r["fuori"])


def parte1(nostro, autore):
    print("== 1. il design con le funzioni dell'autore")
    img = immagine_nota(tratto(nostro, "old"), nostro)
    for p in nostro["patches"]:
        assert p["old"] == next(q["old"] for q in autore["patches"] if q["file_off"] == p["file_off"]), p["file_off"]
    assert [g["bytes"] for g in nostro["guards"]] == [g["bytes"] for g in autore["guards"]]
    r = V.verify_design_against_bytes(bytes(img), nostro, require_sha256=False)
    assert r["ok"] and r["overall_state"] == "stock", r
    app = V.apply_design(bytes(img), nostro)
    r = V.verify_design_against_bytes(app, nostro, require_sha256=False)
    assert r["ok"] and r["overall_state"] == "patched", r
    assert V.putback_design(app, nostro) == bytes(img)
    for g in nostro["guards"]:
        bad = bytearray(app)
        bad[int(g["file_off"], 16)] ^= 0xFF
        assert not V.verify_design_against_bytes(bytes(bad), nostro, require_sha256=False)["ok"], g["file_off"]
    print("   ok: %d siti di serie -> nuovi -> di serie bit per bit, %d guardie rovinate una per una rifiutate, decodifica Capstone"
          % (r["sites_checked"], len(nostro["guards"])))
    # nessun nostro design scrive dove questo scrive, ne' sulle sue guardie
    mio = [(int(p["file_off"], 16), len(p["old"]) // 2) for p in nostro["patches"]] + \
          [(int(g["file_off"], 16), len(g["bytes"]) // 2) for g in nostro["guards"]]
    n = 0
    for f in sorted(DESIGNS.glob("*.json")):
        if f == NOSTRO:
            continue
        d = json.loads(f.read_text(encoding="utf8"))
        for p in d.get("patches", []):
            if p.get("binary", "av-cam.bin") != "libmpr.so":
                continue
            o, ln = int(p["file_off"], 16), len(p["old"]) // 2
            n += 1
            assert not any(o < a + l and a < o + ln for a, l in mio), (f.name, hex(o))
    print("   ok: nessuno dei %d siti libmpr.so degli altri %d design tocca il tratto o le guardie" % (n, len(list(DESIGNS.glob("*.json"))) - 1))


def parte2(nostro, autore):
    print("== 2. Unicorn sulle 15 istruzioni (di serie / autore / nostre), ogni modo per ogni stato della riga 0")
    stock_img = immagine_nota(tratto(nostro, "old"), nostro)
    autore_img = immagine_nota(tratto(autore, "new"), autore)
    nostro_img = immagine_nota(tratto(nostro, "new"), nostro)
    righe = stati_riga()
    tab = []
    for nome_riga, riga in righe.items():
        for nome_modo, modo in MODI.items():
            s = esegui(stock_img, riga, modo)
            a = esegui(autore_img, riga, modo)
            n = esegui(nostro_img, riga, modo)
            for r, chi in ((s, "serie"), (a, "autore"), (n, "nostro")):
                controlla_registri(r, (chi, nome_riga, nome_modo))
            w, h, asp = modo
            assert xml(s["raw"]) == '<VideoLayout pixel="%d" numOfVerticalLine="%d" aspectRatio="%s"/>' % (w, h, V.ASPECT_ENUM_NAMES[asp])
            if nome_modo != "UHD 4K":
                # i modi normali: ogni byte che SetVideoLayout legge uguale a quelli di serie
                assert significativi(n["raw"]) == significativi(s["raw"]), (nome_riga, nome_modo)
            else:
                assert xml(n["raw"]) == '<VideoLayout pixel="%d" numOfVerticalLine="%d"/>' % riga, (nome_riga, xml(n["raw"]))
                assert significativi(n["raw"])[8:] == significativi(a["raw"])[8:], nome_riga      # il resto come il design dell'autore
            tab.append((nome_riga, nome_modo, xml(s["raw"]), xml(a["raw"]), xml(n["raw"])))
    print("   ok: %d stati della riga x %d modi; registri, argomenti, scritture solo in VideoLayout" % (len(righe), len(MODI)))
    print()
    print("   %-34s %-10s %-56s %s" % ("riga 0 di g_videoParamComb", "modo", "design dell'autore", "questo design"))
    for nome_riga, nome_modo, s, a, n in tab:
        if nome_modo == "UHD 4K" or nome_riga.startswith(("di serie", "5.7K")):
            print("   %-34s %-10s %-56s %s" % (nome_riga, nome_modo, a.replace("<VideoLayout ", "").replace("/>", ""),
                                                n.replace("<VideoLayout ", "").replace("/>", "")))
    return tab


def parte3(nostro, libmpr):
    """NON ESEGUITO QUI: l'Init vero (0x2500fc) e SetVideoLayout vero (0x2311ec) dell'autore sul file, con questo design applicato."""
    print("== 3. Init e SetVideoLayout veri sul libmpr.so 6.01:", libmpr)
    data = Path(libmpr).read_bytes()
    V.verify_fx30_elf_and_rodata(data)
    assert V.verify_design_against_bytes(data, nostro)["ok"]
    patched = bytearray(V.apply_design(data, nostro))
    for nome_riga, riga in stati_riga().items():
        patched[COMB0:COMB0 + 4] = struct.pack("<HH", *riga)
        for nome_modo, (w, h, asp) in MODI.items():
            t = V.run_nrt_meta_wrapper_init_emu(bytes(patched), width=w, height=h, aspect_enum=asp)
            assert t["ret"] == 0 and t["set_video_layout_called"] and t["set_device_called"], (nome_riga, nome_modo)
            attrs = V.run_real_set_video_layout_emu(bytes(patched), t["video_layout_raw_struct"])["attrs"]
            print("   %-34s %-10s %s" % (nome_riga, nome_modo, attrs))


def main():
    nostro = json.loads(NOSTRO.read_text(encoding="utf8"))
    autore = json.loads(AUTORE.read_text(encoding="utf8"))
    parte1(nostro, autore)
    parte2(nostro, autore)
    if "--libmpr" in sys.argv:
        parte3(nostro, sys.argv[sys.argv.index("--libmpr") + 1])
    else:
        print("\n(Init e SetVideoLayout veri: solo con --libmpr <libmpr.so 6.01>, non disponibile qui)")
    print("\nVERIFICA NRT XML: TUTTO OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
