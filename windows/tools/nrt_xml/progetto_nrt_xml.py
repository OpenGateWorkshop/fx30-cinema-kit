"""Il passo NRT XML con le misure vere: design e intestazione dei livelli 19/20 (passi A19/A20).

Il file `CxxxxM01.XML` e il box `meta -> xml ` dell'MP4 dicono `VideoLayout pixel="3840" numOfVerticalLine="2160" aspectRatio="16:9"`
anche quando il file e' 3840x2560, 5760x3840 o una fascia. La correzione dell'autore (contrib/fx30_nrt_xml, design
nrt_xml_fx30_601_guarded) riscrive le 15 istruzioni di NrtMetaWrapper::Init che riempiono VideoLayout (0x250290..0x2502c8), dopo
SetVideoFrame, ma scrive sempre 2560 e lascia la larghezza a 3840.

Questo design riscrive le stesse 15 istruzioni (14 cambiano, `mov w1, #-1` a 0x25029c resta) e LEGGE le misure dalla memoria:
se il descrittore dice larghezza 3840 (il solo modo UHD: FHD 1920, proxy 1280, DCI 4096, 8K 7680), pixel e numOfVerticalLine
vengono dalla riga 0 di g_videoParamComb (0x2cb13c: larghezza u16, altezza u16), che ogni nostro passo encoder porta gia' alla misura
del file (le 4 righe uguali all'altezza della traccia MP4 in tutti i design; la larghezza 5760 la scrive K19), e aspectRatio si omette
(la tabella della camera non ha 3:2 ne' i rapporti delle fasce). Negli altri modi tutto resta come in camera. Nessun salto, nessun
codice aggiunto, una lettura in sola lettura dalla tabella (adr, +503 KB). Un design solo per tutte le misure: niente livello per fascia.

Uso:  python -I -B windows/tools/nrt_xml/progetto_nrt_xml.py [--controlla]
Scrive modding/designs/nrt_xml_misure_fx30_v1.json e camera_tests/CT6_memory_read_check/helper/expected_mp_nrt_xml_misure_fx30_v1.h;
con --controlla non scrive e confronta con i file presenti (esce 1 se differiscono).
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
REPO = TOOLS.parent.parent
AUTORE = REPO / "contrib" / "fx30_nrt_xml" / "nrt_xml_fx30_601_guarded.json"
DESIGN_OUT = TOOLS / "modding" / "designs" / "nrt_xml_misure_fx30_v1.json"
HEADER_OUT = TOOLS / "camera_tests" / "CT6_memory_read_check" / "helper" / "expected_mp_nrt_xml_misure_fx30_v1.h"
NOME = "nrt_xml_misure_fx30_v1"

LIBMPR_SHA = "2ba4e927c2f9eef19802c46adbce8de3902536af300a9827b22356658924e9ce"
INIZIO, FINE = 0x250290, 0x2502cc            # le 15 istruzioni di NrtMetaWrapper::Init (0x2500fc) che riempiono VideoLayout
COMB0 = 0x2cb13c                             # g_videoParamComb riga 0 (AVC 4:2:0 8-bit): larghezza u16, altezza u16
COMB0_STOCK = bytes.fromhex("000f7008")      # 3840, 2160 (dump E36 della camera, zona 0x2ca000; = 'old' dei design L1-comb)
DESC_W, DESC_H, DESC_ASP = 0x5C, 0x5E, 0x48  # il descrittore che XavcsMovieWriter passa a Init (x20): larghezza, altezza, rapporto

# (indirizzo, istruzione, nota). L'adr punta a COMB0 - 0x5c: cosi' lo stesso ldrh [x9, #0x5c] legge il descrittore o la riga.
CODICE = [
    (0x250290, "stp xzr, x0, [x29, #0x80]", "b_pixelAspectValid = 0 (+0x80) e puntatore della std::string vuota (+0x88), come l'autore"),
    (0x250294, "stp xzr, xzr, [x29, #0x90]", "lunghezza della stringa = 0 (+0x90) e buffer SSO azzerato (+0x98), come l'autore"),
    (0x250298, "ldrh w4, [x20, #0x5c]", "larghezza del descrittore"),
    (0x25029c, "mov w1, #-1", "INVARIATA: secondo argomento di SetVideoLayout"),
    (0x2502a0, "mov x2, x21", "terzo argomento: &VideoLayout (x29 + 0x70)"),
    (0x2502a4, "adr x9, #0x%x" % (COMB0 - DESC_W), "x9 = riga 0 di g_videoParamComb - 0x5c (PC-relativo, nessun dato scritto)"),
    (0x2502a8, "cmp w4, #0xf00", "UHD? Il descrittore dice 3840 solo nei modi 4K UHD (anche quando il file e' open gate, 5.7K o fascia)"),
    (0x2502ac, "csel x9, x9, x20, eq", "UHD: si legge dalla riga; altrimenti dal descrittore, come in camera"),
    (0x2502b0, "ldrh w4, [x9, #0x5c]", "pixel"),
    (0x2502b4, "ldrh w0, [x9, #0x5e]", "numOfVerticalLine"),
    (0x2502b8, "cset w5, ne", "b_aspectValid: 0 in UHD (aspectRatio omesso), 1 negli altri modi"),
    (0x2502bc, "ldr w7, [x20, #0x48]", "aspectRatio del descrittore"),
    (0x2502c0, "stp w4, w0, [x29, #0x70]", "VideoLayout.pixel, VideoLayout.numOfVerticalLine"),
    (0x2502c4, "stp w5, w7, [x29, #0x78]", "VideoLayout.b_aspectValid, VideoLayout.aspectRatio"),
    (0x2502c8, "str xzr, [x29, #0xa8]", "campo opzionale finale (+0xa8 flag, +0xac valore) = 0, come l'autore"),
]


def assembla(codice):
    """Assembla con il clang di zig (ziglang 0.13.0); l'adr con l'offset dal suo indirizzo. Ritorna {indirizzo: 4 byte}."""
    righe = [".text", ".globl _start", "_start:"]
    for a, testo, _ in codice:
        if testo.startswith("adr "):
            reg, tgt = testo[4:].split(", #")
            testo = "adr %s, . + 0x%x" % (reg, int(tgt, 16) - a)
        righe.append("    " + testo)
    with tempfile.TemporaryDirectory() as tmp:
        s, o = Path(tmp) / "nrt.s", Path(tmp) / "nrt.o"
        s.write_text("\n".join(righe) + "\n")
        subprocess.run([sys.executable, "-m", "ziglang", "cc", "-target", "aarch64-linux-gnu", "-c", str(s), "-o", str(o)],
                       check=True, capture_output=True)
        from elftools.elf.elffile import ELFFile
        with open(o, "rb") as f:
            testo = ELFFile(f).get_section_by_name(".text").data()
    assert len(testo) == 4 * len(codice)
    return {a: testo[4 * i:4 * i + 4] for i, (a, _, _) in enumerate(codice)}


def disassembla(a, b):
    ins = list(Cs(CS_ARCH_ARM64, CS_MODE_ARM).disasm(b, a))
    assert len(ins) == 1, (hex(a), b.hex())
    return ("%s %s" % (ins[0].mnemonic, ins[0].op_str)).strip()


def costruisci():
    autore = json.loads(AUTORE.read_text(encoding="utf-8"))
    assert autore["artifact_sha256"]["libmpr.so"] == LIBMPR_SHA
    # i byte di serie delle 14 istruzioni li ha letti l'autore sul libmpr.so 6.01 (SHA sopra); il 15o (0x25029c) e' una sua guardia
    stock = {int(p["file_off"], 16): bytes.fromhex(p["old"]) for p in autore["patches"]}
    guardie = [(int(g["file_off"], 16), bytes.fromhex(g["bytes"]), g["note"]) for g in autore["guards"]]
    for off, b, _ in guardie:
        if off == 0x25029c:
            stock[off] = b
    assert sorted(stock) == list(range(INIZIO, FINE, 4))
    nuovi = assembla(CODICE)
    for a, testo, _ in CODICE:
        dis = disassembla(a, nuovi[a])
        atteso = testo if not testo.startswith("adr ") else "adr x9, #0x%x" % (COMB0 - DESC_W)
        assert dis == atteso, (hex(a), dis, atteso)
    assert nuovi[0x25029c] == stock[0x25029c]              # mov w1, #-1 resta
    # x9 dall'adr: raggiungibile (+-1 MB) e la riga dentro PT_LOAD[0] (0..0x2e195c), come tutto il libmpr.so che i passi toccano
    assert abs(COMB0 - DESC_W - 0x2502a4) < (1 << 20) and COMB0 + 4 <= autore["elf_segment_check"]["pt_load0_p_filesz"]

    patches = []
    for a, testo, nota in CODICE:
        if nuovi[a] == stock[a]:
            continue
        patches.append({"binary": "libmpr.so", "kind": "L3-nrt-misure-%02d" % (len(patches) + 1), "function": "FUN_002500fc (NrtMetaWrapper::Init)",
                        "file_off": "0x%x" % a, "va": "0x%x" % a, "old": stock[a].hex(), "new": nuovi[a].hex(),
                        "old_asm": disassembla(a, stock[a]), "new_asm": disassembla(a, nuovi[a]), "code": True, "note": nota})
    assert len(patches) == 14
    design = {
        "schema_version": 1,
        "design": NOME,
        "camera": "ILME-FX30 (FX30)",
        "build": "fx30_601",
        "version_txt": autore["version_txt"],
        "title": "NRT XML (*M01.XML e meta->xml dell'MP4) con la misura vera del file: pixel e numOfVerticalLine dalla riga 0 di g_videoParamComb "
                 "nei modi UHD (3840x2560, 5760x3840, ogni fascia), aspectRatio omesso; FHD, proxy, DCI e 8K come in camera",
        "derived_from": "contrib/fx30_nrt_xml/nrt_xml_fx30_601_guarded.json (stesse 15 istruzioni, stessi byte di serie e stesse guardie)",
        "target_process_library": "/usr/lib/libmpr.so",
        "mechanism": "volatile /proc/self/mem via libJit.so (RAM-only), livelli 19/20 di readcheck.c (passi A19/A20)",
        "persistent_writes": False,
        "artifact_sha256": {"libmpr.so": LIBMPR_SHA},
        "elf_segment_check": autore["elf_segment_check"],
        "behavior": {
            "predicate": "larghezza del descrittore == 3840 (UHD); i byte UHD vengono dalla riga 0 di g_videoParamComb (0x2cb13c)",
            "uhd_con_passo_encoder": "pixel/numOfVerticalLine = la riga (3840x2560, 5760x3840, 3840x1600, 5760x2176, ...), aspectRatio omesso, "
                                     "<Device> e il resto di Init invariati (SetVideoFrame e' gia' passato)",
            "uhd_senza_passo_encoder": "pixel=3840 numOfVerticalLine=2160, aspectRatio OMESSO: per questo A19 rifiuta se la riga e' ancora di serie",
            "dci_4096x2160": "come in camera (256:135)", "fhd_1920x1080": "come in camera (16:9)", "proxy_1280x720": "come in camera (16:9)",
            "uhd_8k_7680x4320": "come in camera (16:9)",
            "code_cave_required": False, "branches_added": 0, "memory_read": "g_videoParamComb riga 0 (4 byte), solo lettura",
            "registers_clobbered": "x4, x5, x7, x9 (temporanei; x3 non toccato), flag NZCV (nessuno li legge prima della chiamata)",
        },
        "requires": "un passo encoder che porti la riga 0 di g_videoParamComb alla misura del file: L19 (3840x2560), K19 (5760x3840), "
                    "le fasce 3.8K (ogfile<h>) o 5.7K (Z<c>E19). Si applica DOPO quello e si toglie PRIMA",
        "patches": patches,
        "guards": [{"binary": "libmpr.so", "file_off": "0x%x" % o, "va": "0x%x" % o, "bytes": b.hex(), "note": n} for o, b, n in guardie],
        "needs_changed": [{"binary": "libmpr.so", "file_off": "0x%x" % COMB0, "va": "0x%x" % COMB0, "bytes": COMB0_STOCK.hex(),
                           "note": "g_videoParamComb riga 0 (3840x2160 di serie): A19 rifiuta se e' ancora cosi' (nessun passo encoder applicato); "
                                   "mai scritta. A20 non la guarda (il ritorno va sempre)"}],
        "listing": [{"va": "0x%x" % a, "bytes": nuovi[a].hex(), "asm": disassembla(a, nuovi[a]), "note": n} for a, _, n in CODICE],
    }
    return design


def intestazione(design):
    def arr(b):
        b = b + bytes(16 - len(b))
        return "{ " + ", ".join("0x%02x" % x for x in b) + " }"
    righe = []
    for g in design["guards"]:
        b = bytes.fromhex(g["bytes"])
        righe.append((int(g["file_off"], 16), b, 0, b))
    for p in design["patches"]:
        righe.append((int(p["file_off"], 16), bytes.fromhex(p["old"]), 1, bytes.fromhex(p["new"])))
    for n in design["needs_changed"]:
        b = bytes.fromhex(n["bytes"])
        righe.append((int(n["file_off"], 16), b, 4, bytes(len(b))))
    righe.sort()
    out = [
        "/* Generated by windows/tools/nrt_xml/progetto_nrt_xml.py from modding/designs/%s.json (FX30 6.01). Do not edit. */" % NOME,
        "/* libmpr.so %s... (6.01). kind 1: a site of the design; kind 0: a guard, bytes that must be as in the file;" % LIBMPR_SHA[:16],
        " * kind 4 (MP_KIND4): bytes that level 19 refuses to find as in the file (an open-gate encoder step must be applied first); never written,",
        " * not looked at by level 20. No av-cam.bin entry: mp_av is empty, its one page is mapped and only read. */",
        '#define MP_DESIGN "%s"' % NOME,
        "#define MP_AV_FIRST 0x390000UL                 /* file offset of the first page read of av-cam.bin (no entry lies there) */",
        "#define MP_AV_BYTES 0x1000UL                   /* one page */",
        "#define MP_KIND4 1",
        "struct mp_site { u32 off; u8 len; u8 kind; u8 stock[16]; u8 changed[16]; };",
        "static const struct mp_site mp_av[] = {      /* av-cam.bin: none */",
        "};",
        "static const struct mp_site mp_lm[] = {      /* libmpr.so: file offsets */",
    ]
    for off, st, kind, ch in righe:
        out.append("    { 0x%06x, %d, %d, %s, %s }," % (off, len(st), kind, arr(st), arr(ch)))
    out.append("};")
    return "\n".join(out) + "\n"


def main():
    d = costruisci()
    js = json.dumps(d, indent=2, ensure_ascii=False) + "\n"
    h = intestazione(d)
    if "--controlla" in sys.argv:
        ok = DESIGN_OUT.read_text(encoding="utf-8") == js and HEADER_OUT.read_text(encoding="utf-8") == h
        print("UGUALI" if ok else "DIVERSI")
        return 0 if ok else 1
    DESIGN_OUT.write_text(js, encoding="utf-8", newline="\n")
    HEADER_OUT.write_text(h, encoding="utf-8", newline="\n")
    for x in d["listing"]:
        print(x["va"], x["bytes"], x["asm"])
    print("scritti", DESIGN_OUT.name, HEADER_OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
