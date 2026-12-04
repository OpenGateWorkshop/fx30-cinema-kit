"""Build every library of the kit from its source in this repository and compare it with the pinned file.

  python -I -B windows/tools/libs/build_libs.py [--verify] [--write] [--only STEP ...] [--list]

  --verify   build every library into a temporary folder and compare it, byte for byte, with the one in helper_fx30/ and with its pin
             (fx30_run.py PINS, which takes this branch's from fx30_steps_extra.py and windows/tools/fasce/fasce.json); exit 1 if one differs
  --write    build them into helper_fx30/ (then run windows/tools/fasce/manifest_fasce.py for the bands' pins)
  --list     print each library's build line

The compiler is ziglang 0.13.0 from pip (python -m pip install ziglang==0.13.0: clang and lld 18), with the flags of the CC array of
camera_tests/CT6_memory_read_check/helper_fx30/build_fx30_write.sh. The libraries that call into the camera's libsencore.so link against
libsencore_stub.s instead: a stand-in with the same soname and the same dynamic symbols, in the same order, and no code. The camera's
firmware is not needed and not read.

  sources                   libraries
  helper/readcheck.c        L5 L6 B5 B6 L16 L17 S16 S17 L19 L20 N19 K5 K6 K16 K17 K19 K20 M19 P29 P30 (the kit's open gate, 5.7K, playback),
                            R19 R20 Q19 Q20 T19 T20 U19 U20 H16 H17 G16 G17, the cinema bands (C X F Y D, Z), each with its header in helper/
  helper_fx30/fx30read.c    check dump check57 dump57 (-DDUMP, -DEXPECTED_H)
  helper_fx30/fx30cardspeed.c, fx30flash.c   V18 V19 V20, F18 F19 F20
The bands' headers and designs come from windows/tools/fasce/costruisci_fasce.py (python -I -B windows/tools/fasce/costruisci_fasce.py
--controlla checks that the ones in the repository are the ones it writes).
"""
import argparse
import hashlib
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
CT6 = TOOLS / "camera_tests" / "CT6_memory_read_check"
HELPER = CT6 / "helper"
HF = CT6 / "helper_fx30"
BUILD_SH = HF / "build_fx30_write.sh"
STUB = HERE / "libsencore_stub.s"
SEN = "-DIMAGER=0x13bd0d8UL -DCTRL_DRVPARAM=0x690U -DREC=0x160U"
AV = "-DAVCAM_PHYS=0x401000000UL"


def sites(level, design, shown=""):
    return "-DLEVEL=%s %s'-DSITES_H=\"expected_sites_%s.h\"' '-DDESIGN_LABEL=\"%s\"' %s +SEN" % (level, shown, design, design, SEN)


def words(level, design, shown=""):
    return "-DLEVEL=%s %s'-DWORDS_H=\"expected_words_%s.h\"' +SEN" % (level, shown, design)


def mp(level, design, shown=""):
    return "-DLEVEL=%s %s'-DMP_H=\"expected_mp_%s.h\"' %s" % (level, shown, design, AV)


# the kit's own write steps: the lines of helper_fx30/build_fx30_write.sh
LINES = {
    "L5": sites(5, "ogsq_fx30_v2"), "L6": sites(6, "ogsq_fx30_v2"), "B5": sites(5, "ogsq_fx30_v2b"), "B6": sites(6, "ogsq_fx30_v2b"),
    "L16": words(16, "outsz2560_fx30_v1"), "L17": words(17, "outsz2560_fx30_v1"), "S16": words(16, "lcd32dsq_fx30_v1"), "S17": words(17, "lcd32dsq_fx30_v1"),
    "L19": mp(19, "ogfile2560_hs_s_fx30_v2"), "L20": mp(20, "ogfile2560_hs_s_fx30_v2"), "N19": mp(19, "ogfile2560_hs_s_fx30_v1"),
    "K5": sites(5, "og57n_fx30_v1"), "K6": sites(6, "og57n_fx30_v1"), "K16": words(16, "og57cp_fx30_v1"), "K17": words(17, "og57cp_fx30_v1"),
    "K19": mp(19, "ogfile57r300m1_fx30_v4"), "K20": mp(20, "ogfile57r300m1_fx30_v4"), "M19": mp(19, "ogfile57r300m1_fx30_v3"),
    "P29": "-DLEVEL=29 '-DAD_H=\"expected_ad_avdec8k_fx30_v1.h\"' " + AV, "P30": "-DLEVEL=30 '-DAD_H=\"expected_ad_avdec8k_fx30_v1.h\"' " + AV,
    # this branch's steps (fx30_steps_extra.py): the number a step reports is its LEVEL; readcheck.c runs the code of the original level
    "R19": mp(141, "bitrate57_150m_hs422_fx30_v1"), "R20": mp(142, "bitrate57_150m_hs422_fx30_v1"),
    "Q19": mp(143, "bitrate57_150m_hs420_fx30_v1"), "Q20": mp(144, "bitrate57_150m_hs420_fx30_v1"),
    "T19": mp(145, "chroma57_422_70m_fx30_v1"), "T20": mp(146, "chroma57_422_70m_fx30_v1"),
    "U19": mp(147, "og70m_422_70m_fx30_v1"), "U20": mp(148, "og70m_422_70m_fx30_v1"),
    "H16": words(616, "indicatore_alto_fx30_v1"), "H17": words(617, "indicatore_alto_fx30_v1"),
    "G16": words(516, "indicatore_basso_fx30_v1"), "G17": words(517, "indicatore_basso_fx30_v1"),
    "A19": mp(149, "nrt_xml_misure_fx30_v1"), "A20": mp(150, "nrt_xml_misure_fx30_v1"),
    # T2, 1:1 at 2560x2560: J5 / J6 (the horizontal ratio 3/2, readcheck.c 6005 / 6006 = the code of 105 / 106), SQ16 / SQ17 and SQ19 / SQ20
    "J5": "-DLEVEL=6005 '-DW5_H=\"expected_w5_hratio32_og_fx30_v1.h\"' +SEN", "J6": "-DLEVEL=6006 '-DW5_H=\"expected_w5_hratio32_og_fx30_v1.h\"' +SEN",
    "SQ16": words(6116, "outsz2560sq_fx30_v1"), "SQ17": words(6117, "outsz2560sq_fx30_v1"),
    "SQ19": mp(6119, "ogfile2560sq_hs_s_fx30_v1"), "SQ20": mp(6120, "ogfile2560sq_hs_s_fx30_v1"),
}
# the two hand-made bands on the 3.8K: 2.40 (C, D) and 1.90 DCI (X, Y)
for _s, _b in (("C", ("fascia240_fx30_v1", "outsz1600_fx30_v1", "ogfile1600_hs_s_fx30_v1", "lcd240_fx30_v1", 200, "D")),
               ("X", ("fascia190_fx30_v1", "outsz2032_fx30_v1", "ogfile2032_hs_s_fx30_v1", "lcd190_fx30_v1", 400, "Y"))):
    _sen, _out, _enc, _scr, _base, _d = _b
    LINES.update({_s + "5": sites(_base + 5, _sen), _s + "6": sites(_base + 6, _sen), _s + "16": words(_base + 16, _out),
                  _s + "17": words(_base + 17, _out), _s + "19": mp(_base + 19, _enc), _s + "20": mp(_base + 20, _enc),
                  _d + "16": words(_base + 116 if _s == "C" else _base + 36, _scr), _d + "17": words(_base + 117 if _s == "C" else _base + 37, _scr)})
# the generated bands (3.8K: F<code>, 5.7K: Z<code>): -DLEVEL=<the original level> -DSHOWN_LEVEL=<the band's own number>
sys.path.insert(0, str(TOOLS / "fasce"))
import costruisci_fasce as CF  # noqa: E402
for _c, _d in CF.FASCE_DEF.items():
    if not _d.get("generata"):
        continue
    _n = _d["nomi"]
    for (_p, _lv), _kit, _part in zip(_d["livelli"].items(), (5, 6, 16, 17, 19, 20, 16, 17),
                                      ("sensore", "sensore", "uscita", "uscita", "encoder", "encoder", "schermo", "schermo")):
        _f = {"sensore": sites, "uscita": words, "encoder": mp, "schermo": words}[_part]
        LINES[_p] = _f(_kit, _n[_part], "-DSHOWN_LEVEL=%d " % _lv)
# the read-only pair and its 5.7K twin, card speed, flash
OTHER = {"check": ("fx30read.c", "-DDUMP=0 +SEN"), "dump": ("fx30read.c", "-DDUMP=1 +SEN"),
         "check57": ("fx30read.c", "-DDUMP=0 '-DEXPECTED_H=\"fx30_expected57.h\"' +SEN"),
         "dump57": ("fx30read.c", "-DDUMP=1 '-DEXPECTED_H=\"fx30_expected57.h\"' +SEN")}
OTHER.update({"V%d" % n: ("fx30cardspeed.c", "-DLEVEL=%d" % n) for n in (18, 19, 20)})
OTHER.update({"F%d" % n: ("fx30flash.c", "-DLEVEL=%d" % n) for n in (18, 19, 20)})


def flags():
    """The compiler flags of build_fx30_write.sh's CC array, from "cc" on."""
    t = BUILD_SH.read_text(encoding="utf8")
    parts = shlex.split(re.search(r"CC=\((.*?)\)\n", t, re.S).group(1).replace("\\\n", " "))
    return parts[parts.index("cc"):]


def stub(tmp):
    so = Path(tmp) / "libsencore.so"
    subprocess.run([sys.executable, "-m", "ziglang", "cc", "-target", "aarch64-linux-gnu", "-shared", "-nostdlib", "-fPIC", "-Wl,--hash-style=sysv",
                    "-Wl,-soname,libsencore.so", str(STUB), "-o", str(so)], check=True, capture_output=True)
    return so


def build(step, out, sen):
    """Build one library into the folder `out`; returns its path."""
    src, line = OTHER.get(step, ("readcheck.c", LINES.get(step)))
    if line is None:
        raise KeyError("no build line for %s" % step)
    cwd = HELPER if src == "readcheck.c" else HF
    so = Path(out) / ("libJit_fx30_%s.so" % step)
    cmd = ([sys.executable, "-m", "ziglang"] + flags() + shlex.split(line.replace("+SEN", "")) + [src]
           + ([str(sen)] if "+SEN" in line else []) + ["-o", str(so)])
    r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("%s: the build failed\n%s" % (step, r.stderr[-4000:]))
    return so


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pins():
    sys.path.insert(0, str(CT6))
    import fx30_run
    return {k: v for k, v in fx30_run.PINS.items()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", nargs="+", metavar="STEP")
    a = ap.parse_args(argv)
    steps = a.only or sorted(set(LINES) | set(OTHER))
    if a.list:
        for k in steps:
            src, line = OTHER.get(k, ("readcheck.c", LINES.get(k)))
            print("%-8s %s %s" % (k, src, line.replace("+SEN", "libsencore.so")))
        return 0
    if not (a.verify or a.write):
        ap.error("--verify, --write or --list")
    pinned = pins()
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        sen = stub(tmp)
        for k in steps:
            so = build(k, HF if a.write else tmp, sen)
            if a.write:
                print("%s %d %s" % (sha(so), so.stat().st_size, k))
                continue
            kit = HF / so.name
            ok = kit.is_file() and so.read_bytes() == kit.read_bytes() and pinned.get(k, (None, None))[1] == sha(so)
            bad += not ok
            print("%s %6d %-8s %s" % (sha(so), so.stat().st_size, k, "SAME as helper_fx30/ and the pin" if ok else
                                       "DIFFERENT (file %s, pin %s)" % (sha(kit)[:16] if kit.is_file() else "missing", (pinned.get(k) or (0, "none"))[1][:16])))
    if a.verify:
        missing = sorted(set(pinned) - set(steps)) if not a.only else []
        if missing:
            print("pinned but with no build line: %s" % " ".join(missing))
        print("%d built, %d different%s" % (len(steps), bad, ", %d pinned without a build line" % len(missing) if missing else ""))
        return 1 if bad or missing else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
