"""This branch's write steps for fx30_run.py: the 5.7K bit-rate and chroma steps, the 3.8K chroma step, the cinema bands on the 3.8K and
on the 5.7K, and the screen marker. fx30_run.py imports this module and calls register() on its own tables (WRITE_STEPS, PINS, LEVELS);
nothing of the original steps changes.

Every step here is one library built from helper/readcheck.c with its own header, exactly like the original write steps, and is pinned by
its SHA-256 (and its size). Their readcheck.c level numbers are not the number in the step's name, so the result's first line is checked
against NAMED_LEVELS (rc_level()).

  R19 / R20   on top of K19 (the 5.7K encoder step): XAVC HS 4K 23.98p 50M 4:2:2 10 bit records at about 150 Mbps (the bit-rate block of
              Sony's 150 Mbps entry, class 23: target 150, HRD 160, CPB 160 Mbit; level 6.0 high tier kept). Q19 / Q20: the same for 50M 4:2:0.
  T19 / T20   on top of K19: XAVC HS 4K 23.98p 30M 4:2:0 records 4:2:2 10-bit (RExt) at about 70 Mbps (the 4:2:2 twin's four sampling
              bytes and Sony's class 32 block: 70 / 80 / 80 Mbit; the entry's identity is kept).
  U19 / U20   the same as T19 on top of L19 (the 3.8K open gate): 3840x2560 4:2:2 10-bit at about 70 Mbps.
  bands       instead of the 3.8K open gate (C, X, F<code>), or on top of the 5.7K state (Z<code>): a sensor window, the output size, the
              encoder and MP4 heights and the rear screen for one cinema ratio (windows/tools/fasce/fasce.json). Each library checks every
              byte it relies on: on a stock camera, the other state, another band or a half-done state it writes nothing.
  H16 / G16   on top of S16: the 3:2 live view at the top (H16) or at the bottom (G16) of the 4:3 rear panel, with the focus and tracking
              frames' 16:9 entries (7 words): a mark on the screen of which state is applied. H17 / G17 put S16's centred view back.
"""
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
FASCE_JSON = HERE.parents[1] / "fasce" / "fasce.json"

# ------------------------------------------------------------------------------------------- the 5.7K bit-rate and chroma steps
BITRATE57_STEPS = {
    "R19": ("libJit_fx30_R19.so", "a46083ea41b488f990e97dda2a9cb6ddc8de09b11895afd8149a2c53101c30ba",
            "5.7K bit-rate step bitrate57_150m_hs422_fx30_v1: on top of K19 applied, XAVC HS 4K 23.98p 50M 4:2:2 records at 150 Mbps (the "
            "bit-rate block of profile row 101705: target 150, HRD 160, CPB 160 Mbit; level 6.0 high tier kept)"),
    "R20": ("libJit_fx30_R20.so", "36d7acc749fc5dae6570098c30e42ba9af344c8f79c3de353d226dd64f5eeb66",
            "put back the 5.7K bit-rate step bitrate57_150m_hs422_fx30_v1 (50M 4:2:2 at 50 Mbps again; K19 applied or already put back)"),
    "Q19": ("libJit_fx30_Q19.so", "5401fb23e936ce57fc305374e146e2c25b0402e856efd5a028d37d3339637d9e",
            "5.7K bit-rate step bitrate57_150m_hs420_fx30_v1: on top of K19 applied, XAVC HS 4K 23.98p 50M 4:2:0 records at 150 Mbps (the "
            "bit-rate block of profile row 102002: target 150, HRD 160, CPB 160 Mbit; level 6.0 high tier kept)"),
    "Q20": ("libJit_fx30_Q20.so", "d56d0cc4bac2c2eb3e66400400e4b459aab6f97ef440dc882a8e59e2647d7ab0",
            "put back the 5.7K bit-rate step bitrate57_150m_hs420_fx30_v1 (50M 4:2:0 at 50 Mbps again; K19 applied or already put back)"),
    "T19": ("libJit_fx30_T19.so", "7d6f8e61bc10aa0d0f7c45745e1615386d0c48ffe61464d02806e35aad3a7cee",
            "5.7K chroma step chroma57_422_70m_fx30_v1: on top of K19 applied, XAVC HS 4K 23.98p 30M 4:2:0 records 4:2:2 10-bit (RExt) at "
            "about 70 Mbps (descriptor #512 sampling, profile row 102003 sampling, profile and class 32 block: target 70, HRD 80, CPB 80 Mbit; "
            "level 6.0 high tier kept)"),
    "T20": ("libJit_fx30_T20.so", "d7b754d7d7eca5c47c6aa5ca507d36e1153dd065f0a54da5c83370e76742f2b0",
            "put back the 5.7K chroma step chroma57_422_70m_fx30_v1 (30M 4:2:0 at 33 Mbps again; K19 applied or already put back)"),
}
BITRATE57_LEVELS = {"R19": 141, "R20": 142, "Q19": 143, "Q20": 144, "T19": 145, "T20": 146}
BITRATE57_SIZES = {"R19": 36984, "R20": 37272, "Q19": 36984, "Q20": 37272, "T19": 37256, "T20": 37552}

# ------------------------------------------------------------------------------------------- the 3.8K chroma step
OG70_STEPS = {
    "U19": ("libJit_fx30_U19.so", "0125254ff56647f1c18462f52df63316eed0e7c1ae151c209f8502d0a9a8ad64",
            "open-gate chroma step og70m_422_70m_fx30_v1: on top of L19 applied, XAVC HS 4K 23.98p 30M 4:2:0 records 3840x2560 4:2:2 10-bit "
            "(RExt) at about 70 Mbps (descriptor #512 sampling, profile row 102003 sampling, profile and class 32 block: target 70, HRD 80, "
            "CPB 80 Mbit; level 5.0 high tier kept)"),
    "U20": ("libJit_fx30_U20.so", "5fe4cbddab8b9bb77182e03de29abdf2fc4a8ecc0cd9f8c7adebc89c2df24b5e",
            "put back the open-gate chroma step og70m_422_70m_fx30_v1 (30M 4:2:0 at 33 Mbps again; L19 applied or already put back)"),
}
OG70_LEVELS = {"U19": 147, "U20": 148}
OG70_SIZES = {"U19": 27968, "U20": 28320}

# ------------------------------------------------------------------------------------------- the NRT XML step
# The clip's CxxxxM01.XML and the MP4's meta -> xml box say the file's real size. Design nrt_xml_misure_fx30_v1 (windows/tools/nrt_xml/
# progetto_nrt_xml.py, from the base kit's contrib/fx30_nrt_xml, nrt_xml_fx30_601_guarded): 14 instructions of NrtMetaWrapper::Init in
# libmpr.so (0x250290 ... 0x2502c8). In the UHD modes VideoLayout takes width and height from g_videoParamComb row 0, which the encoder
# step already holds at the file's size (L19 3840x2560, K19 5760x3840, every band), and leaves aspectRatio out; FHD, proxy and DCI as in
# the camera. One step for every size. readcheck.c levels 149 / 150: the code of 19 / 20 under their own number (RESERVED_STEPS).
# A19 refuses while row 0 is stock (no encoder step applied): apply it after the encoder step; put it back first.
NRT_STEPS = {
    "A19": ("libJit_fx30_A19.so", "717f78586d717d967658428d431bedfdea4eca94cfd902ac174f4d11d3783a65",
            "apply the NRT XML design nrt_xml_misure_fx30_v1: the clip XML and the MP4's xml box say the file's real size (14 instructions "
            "of libmpr.so; needs an open-gate encoder step applied)"),
    "A20": ("libJit_fx30_A20.so", "693e0f04fd52d3f7c8f4703b8cba5c36c7ff5e2dc6f483755c6c49b21a31de31",
            "put back the NRT XML design nrt_xml_misure_fx30_v1 (the XML says 3840x2160 16:9 again)"),
}
NRT_LEVELS = {"A19": 149, "A20": 150}

# ------------------------------------------------------------------------------------------- T2, 1:1 at 2560x2560 on the 3.8K
# square2560 (fx30_stretti.py) = L5, SQ16, SQ19, S16, J5. The sensor side is the open gate's (L5) with J5, the horizontal ratio 3/2 in the
# five 4K stored records (design hratio32_og_fx30_v1, from the narrow-format test T1: readcheck.c 6005 / 6006 = the code of 105 / 106);
# SQ16 / SQ19 (readcheck.c 6116 / 6119, the code of 16 / 19) set the output size and the encoder to 2560x2560 INSTEAD OF L16 / L19, from
# stock as a band's do; the screen is S16's. Designs and headers: windows/tools/stretti/costruisci_t1.py and costruisci_t2.py.
STRETTI_STEPS = {
    "J5": ("libJit_fx30_J5.so", "be0147a3caf1eec6381dae5e19e35a053b575f64c320bb85e2d8501871c72bf0",
           "apply the horizontal ratio 3/2 hratio32_og_fx30_v1 on top of L5: the horizontal sampling ratio of the five 4K stored records "
           "1/1 -> 3/2 (bytes +0x4 +0x5, 10 bytes)"),
    "J6": ("libJit_fx30_J6.so", "0da65219299a86c7907d1eedf57554764b57db34989843218c10929815a75cf4",
           "put back the horizontal ratio hratio32_og_fx30_v1 (1/1 again; L5 stays applied)"),
    "SQ16": ("libJit_fx30_SQ16.so", "db77c2de3e36c81a0b41e2754abf1baafa38f29fe1c6fbf7f7c02ee9c83bd40d",
             "apply the output size of T2 outsz2560sq_fx30_v1: 3840x2160 -> 2560x2560 (one word)"),
    "SQ17": ("libJit_fx30_SQ17.so", "db83e051da735e8dbc7fecf3c1c28f65ea9c07dd2d0eee9001d69987a6001c2f",
             "put back the output size of T2 outsz2560sq_fx30_v1 (3840x2160 again)"),
    "SQ19": ("libJit_fx30_SQ19.so", "838bacc875fdd3791566e6578e03cdcc06b3515d2155e443258d804a20238032",
             "apply the encoder side of T2 ogfile2560sq_hs_s_fx30_v1: a 2560x2560 file on XAVC HS 4K and XAVC S 4K at 23.98p and 25p, MP4 "
             "headers 2560x2560 with square pixels (146 av-cam.bin sites, 13 libmpr.so sites)"),
    "SQ20": ("libJit_fx30_SQ20.so", "512cc11d0267e8e16ae1b7b4a8e6f53d298719afc8ec8c2b93e515596cf1f8f2",
             "put back the encoder side of T2 ogfile2560sq_hs_s_fx30_v1"),
}
STRETTI_LEVELS = {"J5": 6005, "J6": 6006, "SQ16": 6116, "SQ17": 6117, "SQ19": 6119, "SQ20": 6120}
STRETTI_SIZES = {"J5": 29792, "J6": 29808, "SQ16": 16344, "SQ17": 16344, "SQ19": 29608, "SQ20": 29616}
NRT_SIZES = {"A19": 18808, "A20": 18512}

# ------------------------------------------------------------------------------------------- the cinema bands on the 3.8K
# Instead of the open gate, never on top of it. 2.40 (C, D) and 1.90 DCI (X, Y): readcheck.c levels 200 / 400 + the level of the original
# step whose code they run (205 = L5's code with the band's header, ...; the screen 316/317 and 436/437 = S16/S17's code).
#   C5  / C6   sensor: the window 5952 x 2480 (2.40:1) from row 838 in the five 4K modes (window registers, tables, picture and stored records)
#   C16 / C17  output 3840 x 1600            C19 / C20  encoder and MP4 headers at 1600 rows (the 106 sites of L19)
#   D16 / D17  rear screen at 2.40:1 and its focus frames (De-Squeeze Display stays stock); run last and alone
BAND_STEPS = {
    "C5": ("libJit_fx30_C5.so", "5286e022375fce3fa4fe48d9104d5821efa1822d0374edd76eb5f9ea50e71901",
           "apply the cinema band 2.40 sensor side fascia240_fx30_v1: the window 5952x2480 from row 838 in modes "
           "0x820/0x880/0x890/0x8c0/0x8d0 (the sensor's seven window registers, 6 table spans, the two picture records, the five stored records)"),
    "C6": ("libJit_fx30_C6.so", "5af2bf7ab2b05dfd0933d6ed44cc2011e978aec5cdd0c3bb3bfbe887beed68ee", "put back the cinema band 2.40 sensor side fascia240_fx30_v1"),
    "C16": ("libJit_fx30_C16.so", "fc16f672c3023c954a13b212433a4a6d22278487c78fdcbab0c206bd5bf6c4a9",
            "apply the cinema band 2.40 output size outsz1600_fx30_v1 (one word: 3840x1600)"),
    "C17": ("libJit_fx30_C17.so", "04742afac78c94adcf5950bda26a03cd9c9242cf4fea1792586b11e31f57fab2", "put back the cinema band 2.40 output size outsz1600_fx30_v1"),
    "C19": ("libJit_fx30_C19.so", "38c02e58f6ca76df9024bd5db78e01c50f3d66636656000aaf224634ce8e3971",
            "apply the cinema band 2.40 encoder side ogfile1600_hs_s_fx30_v1 (100 + 4 sites at 1600 rows, and the MP4 headers say 3840x1600: "
            "2 more)"),
    "C20": ("libJit_fx30_C20.so", "1dde80afd380dcab39cb90b006a0531079d8627fa013e2dc0cab04a5f6d4757b", "put back the cinema band 2.40 encoder side ogfile1600_hs_s_fx30_v1"),
    "D16": ("libJit_fx30_D16.so", "466885e3de90d1c861720ec92fcd7ebbfa74cb46bcce559b9b0edb55d0269e79",
            "apply the cinema band 2.40 screen words lcd240_fx30_v1 (2.40:1 picture on the rear screen and the focus-frame rectangles: 20 words; "
            "De-Squeeze Display stock)"),
    "D17": ("libJit_fx30_D17.so", "ca5d9b470c410a6c4df2c04b58d0f363afcc3f0d2f4c0032655f23ba0d4b371e", "put back the cinema band 2.40 screen words lcd240_fx30_v1"),
    "X5": ("libJit_fx30_X5.so", "80d2eecf2e253f83c969937b41ea37c709d91d2aff6731d5ebb15fea974f6b9c",
           "apply the cinema band 1.90 DCI sensor side fascia190_fx30_v1: the window 5952x3140 from row 510 (the one Sony's DCI mode 0x5c0 reads) "
           "in modes 0x820/0x880/0x890/0x8c0/0x8d0 (the sensor's seven window registers, 6 table spans, the two picture records, the five stored "
           "records; vertical ratio 161/151)"),
    "X6": ("libJit_fx30_X6.so", "e1ed10115ab6f487fec30cddde27ba39025ab06d915524c6a86c151d7243c868",
           "put back the cinema band 1.90 DCI sensor side fascia190_fx30_v1"),
    "X16": ("libJit_fx30_X16.so", "28e492ada35095d80363010121153891a491a21843621a7be26d15066820cf4b",
            "apply the cinema band 1.90 DCI output size outsz2032_fx30_v1 (one word: 3840x2032)"),
    "X17": ("libJit_fx30_X17.so", "74a8bf8aa5966da009124e0021b1ef6142f1607f4d05e90591526343bae900c9",
            "put back the cinema band 1.90 DCI output size outsz2032_fx30_v1"),
    "X19": ("libJit_fx30_X19.so", "4a47676df43b70ba5888a174de2b873f408be22a025314f44e52ccf0af7d4205",
            "apply the cinema band 1.90 DCI encoder side ogfile2032_hs_s_fx30_v1 (100 + 4 sites at 2032 rows, and the MP4 headers say "
            "3840x2032: 2 more)"),
    "X20": ("libJit_fx30_X20.so", "a9998299ebd3beea003a9da7787bb63c5082c7320e71bed9acf0d4e3c26156c8",
            "put back the cinema band 1.90 DCI encoder side ogfile2032_hs_s_fx30_v1"),
    "Y16": ("libJit_fx30_Y16.so", "177fb090dabafb1186c5e9978f2804a4689ed1c644d272511b6350f53f8625e2",
            "apply the cinema band 1.90 DCI screen words lcd190_fx30_v1 (1.89:1 picture on the rear screen, ratio 127/240, and the focus-frame "
            "rectangles: 20 words; De-Squeeze Display stock)"),
    "Y17": ("libJit_fx30_Y17.so", "1d1333abc317d3f3a83a3ba295d0a08a606835d42422fc81c25c411acd92dfa1",
            "put back the cinema band 1.90 DCI screen words lcd190_fx30_v1"),
}
BAND_LEVELS = {"C5": 205, "C6": 206, "C16": 216, "C17": 217, "C19": 219, "C20": 220, "D16": 316, "D17": 317,
               "X5": 405, "X6": 406, "X16": 416, "X17": 417, "X19": 419, "X20": 420, "Y16": 436, "Y17": 437}
BAND_SIZES = {"C5": 36184, "C6": 36184, "C16": 16248, "C17": 16248, "C19": 25968, "C20": 25968, "D16": 17608, "D17": 17624,
              "X5": 36120, "X6": 36120, "X16": 16248, "X17": 16248, "X19": 25968, "X20": 25968, "Y16": 17608, "Y17": 17624}
# The generated bands on the 3.8K (windows/tools/fasce: one rule for every ratio): steps F<code>S5/S6 sensor, U16/U17 output, E19/E20
# encoder, D16/D17 screen; readcheck.c levels 2000 + 100 k + n. Their pins come from fasce.json, which must give exactly the pins of this
# fingerprint (SHA-256 of the lines "<step> <sha256>\n" in name order): otherwise NO generated 3.8K band is loaded (fail closed). Changing a
# generated library means changing this line by hand, as with every other pin of the kit.
GEN_PIN_FINGERPRINT = "aff3c4d97f0c9789ba0bdfc42dfc70f74a343ac464475d7b3c37c94f3ead21ac"
GEN_PART_LEVEL = {"S5": 5, "S6": 6, "U16": 16, "U17": 17, "E19": 19, "E20": 20, "D16": 36, "D17": 37}
GEN_BAND_STEPS, GEN_BAND_ERROR = {}, None

# ------------------------------------------------------------------------------------------- the cinema bands on the 5.7K
# On top of the 5.7K state (K5, K16, K19, S16; R19/Q19/T19 before them): Z<code>S5/S6 sensor window and the two picture records (the
# vertical Lrc scales the band's rows to the 5760-wide front end), Z<code>U16/U17 the output size word, Z<code>E19/E20 every 5.7K height
# 3840 of K19, Z<code>D16/D17 the rear screen from S16's 3:2 to the band. Pins, readcheck.c levels (4000 + 100 k + n) and sizes from
# fasce.json (the entries with base 5.7K).
BAND57_STEPS, BAND57_LEVELS, BAND57_SIZES = {}, {}, {}

# ------------------------------------------------------------------------------------------- the screen marker
MARK_STEPS = {
    "H16": ("libJit_fx30_H16.so", "a8fec50355e64aa17bd91910aa28c0be277dccdbbf42445299ad37e785081af7",
            "apply the screen marker indicatore_alto_fx30_v1 on top of S16: the 3:2 live view at the top of the rear screen, the focus and "
            "tracking frames' 16:9 entries with it (7 words): the 5.7K mark"),
    "H17": ("libJit_fx30_H17.so", "52f0d83ee7b27c7e59ee65e61892224e34dea5f71e017838a5ece27684e708c1",
            "put back the screen marker indicatore_alto_fx30_v1 (S16's centred 3:2 view again)"),
    "G16": ("libJit_fx30_G16.so", "9ded6684f7d6a4645c57e0a96c28cc33f2d0bf172f9a36c93ec2af69c195791a",
            "apply the screen marker indicatore_basso_fx30_v1 on top of S16: the 3:2 live view at the bottom of the rear screen, the focus and "
            "tracking frames' 16:9 entries with it (7 words): the 5.7K + 150 Mbit/s mark"),
    "G17": ("libJit_fx30_G17.so", "8da3620895d4317b20d1b7cde3b39f907eb03f980a92b826bacdec64336b069a",
            "put back the screen marker indicatore_basso_fx30_v1 (S16's centred 3:2 view again)"),
}
MARK_LEVELS = {"H16": 616, "H17": 617, "G16": 516, "G17": 517}
MARK_SIZES = {"H16": 17880, "H17": 17880, "G16": 17880, "G17": 17880}

# Kept for the NRT XML step (the clip's XML with the file's own size, NRT_STEPS above): the step names A19 / A20,
# readcheck.c levels 149 / 150 (the code of 19 / 20 under their own number, as R19 is 141), so the runner's 1149 / 1150 (1219 / 1220
# are the 2.40 band's C19 / C20 here), the commands nrt-xml / nrt-xml-putback (fx30_apply.py) and their launchers. register() refuses
# any other step on these names or levels.
RESERVED_STEPS = {"A19": 1149, "A20": 1150}
NAMED_LEVELS, PINNED_SIZES = {}, {}               # every step here: readcheck.c's level, the pinned size in bytes (filled by register())


def _bands():
    try:
        return json.loads(FASCE_JSON.read_text(encoding="utf8"))["bands"] if FASCE_JSON.is_file() else []
    except (OSError, ValueError, KeyError):
        return []


def _generated_bands(write_steps, pins):
    """The generated 3.8K bands' steps from fasce.json, checked: file name, level (2000 + 100 k + n, n from the step's name), every SHA-256
    new to the kit, and the fingerprint above. Returns ({step: (file, sha, what)}, {step: level}, {step: bytes}, None) or ({}, {}, {}, why)."""
    if not FASCE_JSON.is_file():
        return {}, {}, {}, "no fasce.json"
    steps, levels, sizes = {}, {}, {}
    mine = set(GEN_BAND_STEPS)                     # at import empty; a later call leaves out the generated steps already loaded
    known = ({v[1] for k, v in write_steps.items() if k not in mine} | {v[1] for k, v in pins.items() if k not in mine}
             | {v[1] for k, v in BAND_STEPS.items() if k not in mine})
    for v in _bands():
        if not v.get("generated") or v.get("base") != "3.8K":
            continue
        for k, lib in v["libraries"].items():
            m = re.fullmatch(r"F(\d{3})(S5|S6|U16|U17|E19|E20|D16|D17)", k)
            if not (m and m.group(1) == v["code"] and lib["file"] == "libJit_fx30_%s.so" % k and re.fullmatch(r"[0-9a-f]{64}", lib["sha256"])
                    and lib["level"] % 100 == GEN_PART_LEVEL[m.group(2)] and 2000 <= lib["level"] < 3000 and (k not in BAND_STEPS or k in mine)
                    and (k not in write_steps or k in mine) and lib["sha256"] not in known and lib["sha256"] not in {s for _f, s, _w in steps.values()}):
                return {}, {}, {}, "fasce.json entry %s does not check" % k
            steps[k] = (lib["file"], lib["sha256"], "%s the cinema band %s (generated) %s %s (%s)" % (
                lib["action"], v["label"], lib["part"], lib["design"], "window 5952x%d from row %d, file %dx%d" % (
                    v["sensor"]["window"][1], v["sensor"]["row"], v["file"]["width"], v["file"]["height"])))
            levels[k], sizes[k] = lib["level"], lib["bytes"]
    if len(set(levels.values())) != len(levels):
        return {}, {}, {}, "two generated steps with one level"
    fp = hashlib.sha256("".join("%s %s\n" % (k, steps[k][1]) for k in sorted(steps)).encode()).hexdigest()
    if fp != GEN_PIN_FINGERPRINT:
        return {}, {}, {}, "the generated pins in fasce.json are not the ones written in fx30_steps_extra.py (fingerprint %s)" % fp
    return steps, levels, sizes, None


def _bands57(write_steps):
    steps, levels, sizes = {}, {}, {}
    for v in _bands():
        if v.get("base") != "5.7K":
            continue
        for k, lib in v["libraries"].items():
            assert k not in write_steps and re.fullmatch(r"[0-9a-f]{64}", lib["sha256"]) and 4000 <= lib["level"] <= 4999, k
            steps[k] = (lib["file"], lib["sha256"], "%s the cinema band %s on the 5.7K (generated, on top of the 5.7K state) %s %s "
                        "(window 5952x%d from row %d, file %dx%d)" % (lib["action"], v["label"], lib["part"], lib["design"],
                                                                     v["sensor"]["window"][1], v["sensor"]["row"], v["file"]["width"],
                                                                     v["file"]["height"]))
            levels[k], sizes[k] = lib["level"], lib["bytes"]
    return steps, levels, sizes


def register(write_steps, pins, levels):
    """Add this branch's steps to fx30_run.py's tables. The runner's own level numbers are 1000 + readcheck.c's level (none of its
    level-specific code runs for them)."""
    global GEN_BAND_STEPS, GEN_BAND_ERROR
    tables = [(BITRATE57_STEPS, BITRATE57_LEVELS, BITRATE57_SIZES), (OG70_STEPS, OG70_LEVELS, OG70_SIZES), (NRT_STEPS, NRT_LEVELS, NRT_SIZES),
             (STRETTI_STEPS, STRETTI_LEVELS, STRETTI_SIZES)]
    for steps, lv, sz in tables:
        write_steps.update(steps)
    gen, gl, gs, GEN_BAND_ERROR = _generated_bands(write_steps, pins)
    GEN_BAND_STEPS.clear()
    GEN_BAND_STEPS.update(gen)
    BAND_LEVELS.update(gl)
    BAND_SIZES.update(gs)
    BAND_STEPS.update(GEN_BAND_STEPS)
    write_steps.update(BAND_STEPS)
    s57, l57, z57 = _bands57(write_steps)
    BAND57_STEPS.update(s57)
    BAND57_LEVELS.update(l57)
    BAND57_SIZES.update(z57)
    write_steps.update(BAND57_STEPS)
    write_steps.update(MARK_STEPS)
    for steps, lv, sz in tables + [(BAND_STEPS, BAND_LEVELS, BAND_SIZES), (BAND57_STEPS, BAND57_LEVELS, BAND57_SIZES),
                                   (MARK_STEPS, MARK_LEVELS, MARK_SIZES)]:
        pins.update({k: v[:2] for k, v in steps.items()})
        levels.update({k: 1000 + n for k, n in lv.items()})
        NAMED_LEVELS.update(lv)
        PINNED_SIZES.update(sz)
    taken = [k for k, n in levels.items() if (k in RESERVED_STEPS or n in RESERVED_STEPS.values()) and RESERVED_STEPS.get(k) != n]
    if taken:
        raise SystemExit("fx30_steps_extra.py: %s use a name or a level kept for the NRT XML step" % ", ".join(sorted(taken)))


def rc_level(which):
    """The level number a step's result says on its first line: the number in the step's name, or NAMED_LEVELS for this branch's steps
    (Z185S5 is level 4105, not 185)."""
    return str(NAMED_LEVELS.get(which, which[1:]))


def refusal_lines(lines, which, harmless):
    """The lines of the step's own section (after "== level <n>", not the level-1 facts before it) that carry a refusal or a fault, also
    those such as "site 0x...: !! is not as level 5 leaves it ..."; fx30_apply.py tells from them why a put back wrote nothing."""
    head = "== level %s" % rc_level(which)
    start = next((i for i, ln in enumerate(lines) if ln == head or ln.startswith(head + ":")), None)
    return [] if start is None else [ln for ln in lines[start + 1:] if "!! " in ln and not any(h.match(ln.strip()) for h in harmless)]


__all__ = ["BITRATE57_STEPS", "BITRATE57_LEVELS", "BITRATE57_SIZES", "OG70_STEPS", "OG70_LEVELS", "OG70_SIZES", "NRT_STEPS", "NRT_LEVELS",
           "NRT_SIZES", "STRETTI_STEPS", "STRETTI_LEVELS", "STRETTI_SIZES", "BAND_STEPS", "BAND_LEVELS",
           "BAND_SIZES", "BAND57_STEPS", "BAND57_LEVELS", "BAND57_SIZES", "MARK_STEPS", "MARK_LEVELS", "MARK_SIZES", "NAMED_LEVELS",
           "PINNED_SIZES", "RESERVED_STEPS", "FASCE_JSON", "GEN_PIN_FINGERPRINT", "GEN_BAND_STEPS", "GEN_BAND_ERROR", "rc_level"]
