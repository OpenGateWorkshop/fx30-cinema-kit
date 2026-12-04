"""FX30 (ILME-FX30) firmware 6.01: apply, or put back, the open-gate state in the camera's MEMORY.

  python fx30_apply.py apply    [--no-screen] [--no-meta] [--variant-b] [--dry-run]
  python fx30_apply.py putback  [--no-screen] [--variant-b] [--dry-run]
  python fx30_apply.py switch-to-b | switch-to-a  [--dry-run]         (A/B test of the sensor step, in the same power-on)
  python fx30_apply.py apply --57 [--no-screen] [--no-meta] [--dry-run]     5.7K: a real 5760x3840 file, 300 Mbps, no B pictures (NOT RUN)
  python fx30_apply.py putback --57 [--no-screen] [--dry-run]
  python fx30_apply.py screen | screen-putback  [--dry-run]
  python fx30_apply.py playback | playback-putback  [--dry-run]      (optional, NOT RUN ON ANY CAMERA: in-camera playback)
  python fx30_apply.py flash | flash-putback | flash-check  [--dry-run]   (NOT RUN ON ANY CAMERA: an external flash with the electronic shutter)
  python fx30_apply.py cardspeed | cardspeed-putback | cardspeed-check  [--dry-run]   (NOT RUN ON ANY CAMERA: no card-speed check, e.g. V90 for S-I)
  python fx30_apply.py nrt-xml | nrt-xml-putback  [--dry-run]   (the clip XML says the file's real size)
  python fx30_apply.py square2560 | square2560-putback  [--dry-run]   (T2: a 1:1 file at 2560x2560 on the 3.8K; fx30_stretti.py)
  python fx30_apply.py bitrate57-150 | bitrate57-150-putback  [--420] [--replug] [--dry-run]   (on top of the 5.7K: the 50M setting at 150 Mbps)
  python fx30_apply.py chroma57-422-70 | chroma57-422-70-putback  [--replug] [--dry-run]   (on top of the 5.7K: 30M 4:2:0 -> 4:2:2 at 70 Mbps)
  python fx30_apply.py band57-<c> | band57-<c>-screen | band57-<c>-putback | band57-<c>-screen-putback  [--dry-run]   (the
                 cinema bands ON TOP OF the 5.7K, c = 178 190 200 210 220 235 239 250 266; windows/tools/fasce/fasce.json)
  python fx30_apply.py apply --57 [--con-150 [--420]] [--con-422-70] [--movie-check] [--dry-run]   (the 5.7K
                 and its steps on top in ONE USB session: check57, K5, K16, K19, S16, then R19 (Q19 with --420) and/or T19; one flag at least)
  every one also takes --selftest (each step's self-test, nothing sent), --replug and --movie-check (below)

ONE USB SESSION (2026-11-29): every step of a run goes to the camera in ONE service session (one_session.py): one wait for the camera as a
USB drive, no unplugging between steps. A run that writes the open-gate, screen, switch or playback steps starts that session with the
kit's READ-ONLY check (check_readonly's library): nothing is written unless it says VERDICT READY; the flash and card-speed steps start it
with the same check, which must show the 6.01 software (identity lines all SAME), as their saved check did. So no separate check_readonly
run is needed first. Each step is still the pinned library, run by fx30_run.py's own per-library code; the session stops at the first step
that does not end in DONE or NOTHING TO DO (READY or APPLIED for flash-check and cardspeed-check). Before the camera, the whole plan runs on
the simulated camera. NOT RUN ON AN FX30 YET (it ran on an A7 IV and an FX2).
  putback        stays one USB session per step: which put back runs next depends on what the camera answered (OTHER_PUTBACK).
  --replug       the old way for every run: each step in its own USB session, with an unplug and replug in between (and the newest
                 saved check_readonly must say READY, or show the 6.01 software, first)
  --movie-check  after apply, screen or a switch: the closing read-only session in Movie (a second connection; see below). Off by default.
  --dry-run / --selftest also run the whole plan as ONE simulated session (not with --replug, not for putback).

THE EXTERNAL-FLASH TEST (session HS1, 2026-11-27; modding/FX30_FLASH_ENABLE.md; independent of the open-gate steps):
  flash          one step, F19 (design fx30flash_v2), in the main application's memory: the shutter-type rules take the ZV-E1's path (two
                 pointer slots: with the electronic shutter the camera calls 'invalid' instead of 'electronic', which is what forces Flash
                 Mode off), the twelve flash menu flags of the FX30's class are set as the FX3's, and three key codes of libObj.so's copy of
                 the shoe table map a Sony flash to the FX3's codes instead of 'not supported'. The rule change takes effect at the next
                 switch to Movie and back to P/A/S/M (emulated: build/emu_exclusion_fx30.py); the script says so.
  flash-putback  F20: puts those 17 sites back (the flash ban returns at the next switch to Movie and back).
  flash-check    F18: READ-ONLY, what those sites hold now (READY / APPLIED / NOT READY), the shoe table's state and the shoe object's
                 first bytes, for the report. Run it once with the flash on the camera and switched on.
  They need a saved read-only check of this kit (check_readonly or dump_info) whose identity lines are all SAME; they do not need the
  open-gate sites to be stock.

THE CARD-SPEED STEP (session MR1, 2026-11-27; modding/CARD_SPEED_CHECK.md; independent of the open-gate and flash steps):
  cardspeed          one step, V19 (design cardspeed_off_fx30_v1): two instructions of libmpr.so's RateCheck::GetMediaTransferRateInh become
                     NOPs, so the camera no longer compares the card's speed with the movie setting: XAVC S-I (V90 or CFexpress VPG200 in
                     Sony's tables), 200 Mbps XAVC HS/S (V60), 100 Mbps (V30) and the rest are allowed on any card the camera mounts,
                     including an NVMe drive in a CFexpress Type A adapter (the camera rates a card without VPG at 240 Mbps, the V30 level).
                     A setting missing from Sony's tables is still refused. A card that cannot keep up stops the recording with the
                     camera's own card-write error.
  cardspeed-putback  V20: the two stock instructions back.
  cardspeed-check    V18: READ-ONLY, what the two sites hold now (READY = stock, APPLIED = no card-speed check, NOT READY).
  Same rule as the flash commands: a saved read-only check of this kit whose identity lines are all SAME.

THE NRT XML STEP (this branch; from the base kit's contrib/fx30_nrt_xml; emulated, not yet run on a camera):
  nrt-xml            one step, A19 (design nrt_xml_misure_fx30_v1): the clip's CxxxxM01.XML and the MP4's meta -> xml box say the file's
                     real size (VideoLayout pixel / numOfVerticalLine: 3840x2560, 5760x3840, every band), without aspectRatio (the
                     camera's list has no 3:2 nor the bands' ratios). FHD, proxy and DCI clips keep the camera's own values. 14
                     instructions of libmpr.so's NrtMetaWrapper::Init; the size is read from the table the encoder step already holds
                     at the file's size. Run it AFTER an open-gate apply (4K, --57 or a band) in the same power-on: on a camera without
                     one it writes nothing. One step for every size: a band changed later is followed by itself.
  nrt-xml-putback    A20: the 14 stock instructions back (the XML says 3840x2160 16:9 again). Run it BEFORE the open-gate put back.
  Same rule as the flash commands: a saved read-only check of this kit whose identity lines are all SAME.

The FX30 port (2026-11-26) of the open-gate state that works on the A7 IV, A7S III and FX3: a true 3840x2560 file of the 3:2 area of
the sensor, shown at 3:2 on the rear screen. How it is built (modding/FX30_PORT.md):
  - The FX30 reads its 4K (6K-oversampled) picture from a 5952x3348 window of the sensor. The window is set in two places: seven sensor
    registers (the register matrix's column 1: first row, number of line pairs, the phase-detect rows, the lead-in) and the tables and
    records that tell the image processor what the sensor sends. L5 makes the window 5952x3968 (3:2) from row 94 in BOTH, in the five
    drive modes that share the 4K picture records (0x820, 0x880, 0x890, 0x8c0, 0x8d0), keeps the 4K mode's own sensor mode and line
    timing, and squeezes the picture into the stock 4336x2438 first-stage picture (the A7 IV's ogsq_v3 method).
  - KIT v1 (ran on three FX30s, 2026-11-25/26) changed the tables and records but not the sensor's registers: every step applied, the file was
    3840x2560, but the sensor still sent 3348 rows, so the picture filled only the top 2160 rows (black below) with a shifting blue cast.
    KIT v2 writes the registers too. v2 RECORDS ON FX30s (the repo's issues, 2026-11-26/27: NTSC and PAL, XAVC S 4K 24p / 25p: the whole
    3840x2560 picture with right colours; XAVC HS 4:2:2 restarts the camera when recording starts; the power switch removes the image
    processor's part of the patch after about ten seconds off and leaves the encoder's part).
  - L16 makes the 4K output 3840x2560; L19 sets up the encoder and the MP4 headers for it (the FX3 kit's encoder step, moved);
  - S16 shows the 3:2 picture on the rear screen and sets the camera's own De-Squeeze Display ratios for it (the FX3 kit's screen step).
  - No raw-write-buffer step: the FX30's stock buffer already holds the taller first stage.

  apply    four steps (after the read-only check, in one USB session): L5 sensor side (ogsq_fx30_v2), L16 output size (outsz2560_fx30_v1), L19 encoder side
           (ogfile2560_hs_s_fx30_v2), S16 rear screen at 3:2 with the focus frames and De-Squeeze Display set for the 3:2 picture
           (lcd32dsq_fx30_v1). --no-screen leaves out S16; --no-meta uses N19 (the MP4 headers keep 3840x2160). A step that finds
           its bytes already applied says NOTHING TO DO and counts as passed.
  putback  the reverse: S17, L20, L17, L6 (--no-screen leaves out S17). A cold boot (battery out for 10 seconds) also undoes everything.
           If L6 finds that the sensor side holds variant B, it writes nothing and the script runs B6 instead (--variant-b: B6 straight away).
  5.7K (apply --57; added 2026-11-28, NOT RUN ON ANY FX30): the A7 IV's real 5760x3840 state on the FX30. The sensor window is the 4K open
           gate's (5952x3968 from row 94, which records on FX30s). What differs from the 4K apply:
             K5   the two picture records: the first-stage scaler gives 5760x3840 instead of 4336x2438 (real 5.7K rows and columns);
             K16  four scaler units, a 30.8 MB output buffer, the output size 5760x3840 (in L16's place);
             K19  the encoder on both cores, 300 Mbps on the 100M record settings, I and P pictures only (no B pictures), and MP4 headers
                  that say 5760x3840 (M19 with --no-meta: the headers keep 3840x2160);
             S16  the same screen step.
           It is a state of its own: start from a cold boot, not from an applied 4K open gate. putback --57 runs S17, R20, Q20, K20, K17,
           K6 (R20 and Q20 put back the 5.7K bitrate step if it is applied and say NOTHING TO DO otherwise); a plain putback finds the
           5.7K steps too (each 4K put back that wrote nothing is followed by its 5.7K twin), but not the bitrate step. The closing session
           reads with the 5.7K twin of the dump (dump57), to which this state is READY.
  VARIANT B of the sensor step (an A/B test; apply --variant-b, or switch-to-b after a normal apply): ogsq_fx30_v2b is ogsq_fx30_v2 with the
           two values a tester reported clean colour with (repo issue 1): first phase-detect row = window row + 51 = 145 instead of 121,
           read-out length 2020 instead of 2014. Sensor registers, picture records and every other step are the same. A is the default
           because its values follow the rule every stock mode obeys; B is for the case that A gives a full picture with wrong colour.
           switch-to-b = L6 then B5; switch-to-a = B6 then L5 (with --movie-check both end with the read-only session in Movie).
  screen / screen-putback   only the screen step (S16) or its put back (S17).
  playback / playback-putback   only the playback step (P29) or its put back (P30), NOT RUN ON ANY CAMERA. Like the FX3, the FX30 opens
           every playback decoder at 4096x2160, so a 3840x2560 clip is expected not to play ("Unable to display"). P29 makes it open the A7 IV's
           7690x4320 channel with its memory (avdec8k_fx30_v1). It changes four instructions of av-cam.bin (kernel code) and one table word;
           the library refuses unless the processors' caches can be made to fetch the new instructions. Independent of the open-gate steps.

The closing session (apply, screen and the switches; --movie-check only since 2026-11-29): the script asks for Movie and an unplug and replug
and runs the read-only dump itself, which reads
the window the SENSOR is programmed for, what the five stored records say, whether the two agree, the panel type, and the screen state.
Nothing is written in that session. The sensor gets its registers when the camera sets the movie mode: enter Movie AFTER the apply.

THE 5.7K BITRATE STEP (independent of the other steps):
  bitrate57-150          one step, R19 (design bitrate57_150m_hs422_fx30_v1), ON TOP OF THE 5.7K STATE (apply --57, with K19): the menu
                         setting XAVC HS 4K 23.98p 50M 4:2:2 10 bit records at about 150 Mbps instead of 50. It changes the 24 bytes of
                         one profile row that hold the bit rate (target, HRD, CPB) to the values of Sony's own 150 Mbps entry (class 23:
                         150 / 160 / 160 Mbit); level 6.0 high tier stays. --420: Q19, the same for 50M 4:2:0 10 bit.
  bitrate57-150-putback  R20 (Q20 with --420): the 50 Mbps bytes back; it works with K19 applied or already put back by K20.
  Both run in ONE USB session that starts with the 5.7K read-only check (check57): nothing is written unless it says VERDICT READY with
  the 6.01 software, and, for bitrate57-150, unless all 296 + 14 sites of K19 hold K19's bytes (the 5.7K encoder step is applied). The
  library itself checks the same again (every K19 site, the whole profile row and descriptor) before it writes.
  With --replug (launcher open_gate_57_bitrate150_replug.cmd), TWO sessions: check57 alone, then an unplug and replug, then the step in
  its own session, only if the newest saved session is still that check57 (the pinned library, firmware 6.01 typed in) and it passes the
  same gate. --movie-check does not go with these commands: the closing dump57 does not read the bit-rate row.
  putback --57 runs R20, Q20 and T20 before K20 (K20 does not know these steps): with a step applied they put it back, without it they
  say NOTHING TO DO, and in a state they do not know they write nothing and the put back goes on. A plain putback does not run them.

THE 5.7K CHROMA STEP (independent of the other steps):
  chroma57-422-70          one step, T19 (design chroma57_422_70m_fx30_v1), ON TOP OF THE 5.7K STATE (apply --57, with K19): the menu
                           setting XAVC HS 4K 23.98p 30M 4:2:0 10 bit records 4:2:2 10 bit (HEVC RExt) at about 70 Mbps instead of 4:2:0 at
                           33. It changes 28 bytes: the four sampling bytes of the descriptor and profile row (as in the 4:2:2 twin, 50M
                           4:2:2) and the bit-rate block (Sony's 70 Mbps 4:2:2 entry, class 32: 70 / 80 / 80 Mbit). The entry's identity
                           (class, chroma flags, key) is kept, so the menu still finds it. Level 6.0 high tier stays.
  chroma57-422-70-putback  T20: the 30M 4:2:0 bytes back; it works with K19 applied or already put back by K20.
  The same gate and session rules as the bitrate step (check57 first, or --replug). --420 does not go with these commands.

Rules it keeps:
- It writes only after the read-only check of this kit says VERDICT READY (the flash and card-speed steps: shows the 6.01 software): in the
  same session (the default), or, with --replug and for putback, the newest saved check_readonly.
- It stops at the first step that does not end in DONE or NOTHING TO DO, and says what state that leaves.
- Each step is one pinned library; the runner (fx30_run.py) refuses any other bytes (in one session: each write must be that step's
  pinned library, in the planned order).
Nothing is written to a firmware file or to the camera's settings. What is written lives in the running camera's memory. A cold
boot (battery out for 10 seconds) removes it. On the A7S III the power switch removed it as well, so keep the FX30 switched on from
the first step to the last.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "CT1_usb_first_contact"))
sys.path.insert(0, str(HERE))
import ct1_common as c  # noqa: E402
import fx30_run  # noqa: E402

FIRMWARE = fx30_run.FIRMWARE
STEPS = {"apply": ("L5", "L16", "L19"), "putback": ("L20", "L17", "L6"), "screen": ("S16",), "screen-putback": ("S17",),
         "playback": ("P29",), "playback-putback": ("P30",), "switch-to-b": ("L6", "B5"), "switch-to-a": ("B6", "L5"),
         "flash": ("F19",), "flash-putback": ("F20",), "flash-check": ("F18",),
         "cardspeed": ("V19",), "cardspeed-putback": ("V20",), "cardspeed-check": ("V18",),
         "bitrate57-150": ("R19",), "bitrate57-150-putback": ("R20",),
         "chroma57-422-70": ("T19",), "chroma57-422-70-putback": ("T20",),
         "nrt-xml": ("A19",), "nrt-xml-putback": ("A20",)}
BITRATE57_PUTBACK = ("R20", "Q20", "T20")         # in putback --57, before K20; one that writes nothing (another state) does not stop it
RATE57 = ("bitrate57-150", "bitrate57-150-putback")              # --420 goes with these
CHROMA57 = ("chroma57-422-70", "chroma57-422-70-putback")       # 30M 4:2:0 -> 4:2:2 10-bit at about 70 Mbps (T19 / T20)
BITRATE57 = RATE57 + CHROMA57                     # every step on top of the 5.7K state: check57 first (check_k19 / check_ready57)
ON_K19 = ("bitrate57-150", "chroma57-422-70")     # the applies: check57 must show K19 applied (check_k19)
ON_K19_STEPS = ("R19", "Q19", "T19")
BITRATE57_STEP = {"bitrate57-150": "R19", "bitrate57-150-putback": "R20", "chroma57-422-70": "T19", "chroma57-422-70-putback": "T20"}
Q420 = {"R19": "Q19", "R20": "Q20"}                    # --420: the 4:2:0 10-bit 50M setting instead of the 4:2:2 one
# The cinema bands on the 5.7K: from windows/tools/fasce/fasce.json, as fx30_run.py's pins. Each band:
# band57-<c> (sensor, output, encoder), band57-<c>-screen (S16's view to the band), band57-<c>-putback, band57-<c>-screen-putback; all ON TOP
# OF the 5.7K state, in ONE USB session that starts with check57. The applies want check57 READY with K19 applied and no PAL record; the
# screen step and the put backs want check57 with the 6.01 software (the band's own bytes make check57 NOT READY). Each library checks
# every byte it relies on: on a stock camera, the 4K open gate, another band or a half-done state it writes nothing.
BAND57 = {_v["code"]: _v for _v in (json.loads(fx30_run.FASCE_JSON.read_text(encoding="utf8"))["bands"] if fx30_run.FASCE_JSON.is_file() else [])
          if _v.get("base") == "5.7K"}
for _c, _v in BAND57.items():
    _s = _v["steps"]
    STEPS.update({"band57-%s" % _c: tuple(_s["apply"]), "band57-%s-screen" % _c: (_s["screen"],), "band57-%s-putback" % _c: tuple(_s["putback"]),
                  "band57-%s-screen-putback" % _c: (_s["screen_putback"],)})
BAND57_MAIN = tuple("band57-%s" % c for c in BAND57)
BAND57_SCREEN = tuple("band57-%s-screen" % c for c in BAND57)
BAND57_CMDS = BAND57_MAIN + BAND57_SCREEN + tuple("band57-%s-putback" % c for c in BAND57) + tuple("band57-%s-screen-putback" % c for c in BAND57)
BAND57_FIRST = {_v["steps"]["apply"][0] for _v in BAND57.values()}            # the first step of a band57-<c>: the gate wants K19 applied
BAND57_STEP_NAMES = {k for _v in BAND57.values() for k in _v["libraries"]}


def band57_of(what):
    return BAND57[what.split("-")[1]]


# This branch's commands on the 3.8K (the cinema bands, the screen marker, the 3.8K chroma step U19): fx30_cinema.py runs them.
import fx30_cinema  # noqa: E402
import fx30_stretti  # noqa: E402
STEPS.update(fx30_cinema.STEPS)
STEPS.update(fx30_stretti.STEPS)                 # T2, 1:1 at 2560x2560 (square2560): fx30_stretti.py runs it
OG70_PUTBACK = ("U20",)                           # putback (4K): U20 before L20, as R20/Q20/T20 before K20; NOTHING WRITTEN does not stop it
FLASH = ("flash", "flash-putback", "flash-check")
CARDSPEED = ("cardspeed", "cardspeed-putback", "cardspeed-check")
NRTXML = ("nrt-xml", "nrt-xml-putback")         # the clip XML's size (A19 / A20): the library itself wants an encoder step applied
INDEPENDENT = FLASH + CARDSPEED + NRTXML         # steps that need only the identity lines of a saved check, not the open-gate sites stock
READ_ONLY = ("flash-check", "cardspeed-check")
VARIANT_B = {"L5": "B5", "L6": "B6"}             # --variant-b: the sensor step and its put back
K57 = {"L5": "K5", "L16": "K16", "L19": "K19", "N19": "M19", "L20": "K20", "L17": "K17", "L6": "K6"}     # --57: the 5.7K state's steps
# putback: a put back that wrote nothing because another variant or state is in memory is followed by the others' put back, in this order
OTHER_PUTBACK = {"L6": ("B6", "K6"), "B6": ("L6", "K6"), "K6": ("L6", "B6"), "L20": ("K20",), "K20": ("L20",), "L17": ("K17",), "K17": ("L17",)}
RUNNER = HERE / "fx30_run.py"
LISTER = HERE.parent / "CT1_usb_first_contact" / "ct1_stage2_service.py"
STILL = "a still-image mode (press MODE, choose Program Auto, Aperture Priority, Shutter Priority or Manual Exposure with the control wheel, press its centre)"
MOVIE = "Movie (press MODE, choose Movie with the control wheel, press its centre; File Format XAVC S 4K, 24p (25p under PAL))"


def say(text=""):
    print(text, flush=True)


def sessions():
    """Saved sessions of this kit, newest first: (folder, manifest)."""
    root = c.PRIVATE_ROOT
    out = []
    if root.is_dir():
        for folder in sorted((p for p in root.iterdir() if p.is_dir() and p.name.startswith("CT6_")), reverse=True):
            try:
                out.append((folder, json.loads((folder / "manifest.json").read_text(encoding="utf8"))))
            except (OSError, ValueError):
                continue
    return out


def last_check():
    """The newest saved read-only check of this kit that fetched a result: (folder name, ready?) or None. A check that stopped before the
    camera answered says nothing and is skipped. A check made with another kit does not count: its header is not this helper's."""
    for folder, man in sessions():
        res = man.get("results", {})
        f = (res.get("ct6", {}).get("result") or {}).get("s3")
        if res.get("which") in ("check", "dump", "check57", "dump57") and f:       # a dump makes every check the check makes; the 5.7K twins count
            current = "fx30read_v2 " in f.get("header", "") and "ILME-FX30 6.01" in f.get("header", "")
            return folder.name, current and bool(f.get("ready")) and not f.get("identity_differs")
    return None


def last_identity():
    """For the flash steps: the newest saved read-only check or dump of this kit that fetched a result: (folder name, its identity lines all
    SAME?) or None. The open-gate sites may be stock or applied: the flash step's own library checks every byte it relies on."""
    for folder, man in sessions():
        res = man.get("results", {})
        f = (res.get("ct6", {}).get("result") or {}).get("s3")
        if res.get("which") in ("check", "dump") and f:
            current = "fx30read_v2 " in f.get("header", "") and "ILME-FX30 6.01" in f.get("header", "")
            return folder.name, current and not f.get("identity_differs") and bool(f.get("identity_same"))
    return None


def last_result_sha():
    """The SHA-256 of the result the newest session fetched: the runner deletes a result left on the RAM disk only if it has this hash."""
    for _, man in sessions():
        try:
            return man["results"]["ct6"]["result"]["sha256"]
        except (KeyError, TypeError):
            continue
    return None


def usb_state():
    r = subprocess.run([sys.executable, "-I", "-B", str(LISTER), "--list"], capture_output=True, text=True, encoding="utf8", errors="replace", cwd=str(LISTER.parent))
    import re
    m = re.search(r"libusb sees: (\d+) Sony mass-storage device\(s\).*?, (\d+) Sony service device\(s\)", r.stdout)
    if not m:
        return "other"
    return "drive" if int(m.group(1)) == 1 and int(m.group(2)) == 0 else "service" if int(m.group(2)) else "other"


def wait_for_drive(first, timeout=600):
    asked, end = False, time.time() + timeout
    while usb_state() != "drive":
        if not asked:
            say()
            if first:
                say("The camera is not showing as a USB drive. Turn it on, in %s, connect USB (USB Connection Mode: Mass Storage)." % STILL)
            else:
                say(">>> Unplug the USB cable from the camera and plug it in again.")
                say(">>> Do NOT power the camera off or pull the battery: that would leave the steps half done.")
            say("Waiting for the camera (Ctrl+C to stop) ...")
            asked = True
        if time.time() > end:
            return False
        time.sleep(2)
    return True


def wait_for_replug(timeout=900):
    """Wait until the camera has been unplugged and shows up as a USB drive again. False on timeout."""
    end = time.time() + timeout
    while usb_state() != "other":                    # still plugged in, as a drive or in service mode
        if time.time() > end:
            return False
        time.sleep(1)
    while usb_state() != "drive":
        if time.time() > end:
            return False
        time.sleep(2)
    return True


def movie_session(dump="dump"):
    """The closing read-only session, taken in movie mode (dump57 after the 5.7K apply: the dump to which that state is READY)."""
    say()
    say("=" * 78)
    say("One more session, and it only READS: it records what the camera holds after the apply, for the report.")
    say(">>> 1. Unplug the USB cable.")
    say(">>> 2. Set %s." % MOVIE)
    say("       Look at the rear screen for five seconds and remember it: the whole 3:2 picture, or anything odd (lines, colours, black parts)?")
    say(">>> 3. Plug the USB cable in again, still in Movie.")
    say(">>> Do NOT switch the camera off: on the A7S III the power switch removed the patch.")
    say("Waiting for the unplug and the replug (Ctrl+C to stop; the patch stays applied either way) ...")
    if not wait_for_replug():
        say("The camera did not come back as a USB drive. The steps are applied all the same.")
        return
    cmd = [sys.executable, "-I", "-B", str(RUNNER), dump, "--go", "--firmware-shown", FIRMWARE]
    clear = last_result_sha()
    if clear:
        cmd += ["--clear-result", clear]
    rc = subprocess.run(cmd).returncode
    which, f = step_outcome()
    say()
    if rc or which != dump or not f:
        say("The read-only session did not finish. The steps are applied all the same.")
        return
    decoded = f.get("decoded") or {}
    wins = decoded.get("design_mode_windows") or {}
    w = wins.get("0x8c0")
    if w:
        say("The 4K 24p mode's stored record describes a %d-row window from sensor row %d (%s; stock 3348 rows from row 406)." % (w["window"][0], w["window"][1], w["state"]))
    sn, sv = decoded.get("sensor_window"), decoded.get("sensor_vs_record") or {}
    if sn:
        say("The SENSOR is programmed for %d rows from row %d (%s)." % (sn["rows"], sn["window_row"], sn["state"]))
        if sv.get("agree") is True:
            say("Sensor and stored records AGREE. (Kit v1 failed here: its sensor stayed on 3348 rows.)")
        elif sv.get("agree") is False:
            say("!! SENSOR AND STORED RECORDS DO NOT AGREE (sensor %s, records %s: %s)." % (sv["sensor"], sv["record"], sv["order"]))
            say("!! The picture will not fill the frame. Please send this folder; do not spend time on test recordings.")
        else:
            say("They were not compared: %s. Was the camera in Movie when you plugged it in? If not, run dump_info once more in Movie." % sv.get("why", "the pages were not read"))
    panel = (decoded.get("display") or {}).get("panel_types")
    if panel:
        say("The rear panel reports type %d (%s; three cameras reported 2, 4:3)." % (panel["rear_0x16295d4"], panel["rear_aspect"]))
    say(">>> Unplug USB now.")


def step_outcome():
    for _, man in sessions():
        f = man.get("results", {}).get("ct6", {}).get("result", {}).get("s3")
        return (man.get("results", {}).get("which"), f) if f else (None, None)
    return None, None


# ------------------------------------------------------------ one USB session (one_session.py, 2026-11-29)

NOT_READY_TEXT = b"fx30read fx30read_v2 check for ILME-FX30 6.01; read-only\n== summary\nVERDICT NOT READY (simulated)\n== done\n"
ALSO_OK = {(k, o) for k in ("F18", "V18") for o in ("READY", "APPLIED")}      # the flash and card-speed steps' read-only checks


def check_ready(facts):
    """The read-only check as last_check() reads a saved one: this kit's helper, this camera's software, VERDICT READY. (ok, text)"""
    f = facts.get("s3") or {}
    head = f.get("header", "")
    current = "fx30read_v2 " in head and "ILME-FX30 6.01" in head
    ok = bool(facts.get("header_ok")) and current and bool(f.get("ready")) and not f.get("identity_differs")
    return ok, "%s%s" % (f.get("verdict", "no verdict line"), "" if ok else ": nothing is written unless the read-only check says READY")


def check_identity(facts):
    """For the flash and card-speed steps, as last_identity() reads a saved check: this kit's helper and the 6.01 software (identity lines all
    SAME); the open-gate sites may be stock or applied. (ok, text)"""
    f = facts.get("s3") or {}
    head = f.get("header", "")
    current = "fx30read_v2 " in head and "ILME-FX30 6.01" in head
    ok = bool(facts.get("header_ok")) and current and not f.get("identity_differs") and bool(f.get("identity_same"))
    return ok, ("the 6.01 software (%d identity lines SAME)" % f.get("identity_same", 0) if ok else
                "%s: not the 6.01 software of this kit (%d identity lines differ); nothing is written" % (f.get("verdict", "no verdict line"), f.get("identity_differs", 0)))


CHECK57_HEAD = "fx30read fx30read_v2 5.7K check for ILME-FX30 6.01; read-only"   # check57's first line (fx30read.c run(), FX30_LABEL of the 5.7K twin)


def check_ready57(facts):
    """For bitrate57-150-putback: the 5.7K read-only check (check57) of this kit says VERDICT READY with the 6.01 software. (ok, text)"""
    f = facts.get("s3") or {}
    head = f.get("header", "")
    ok = (bool(facts.get("header_ok")) and head.startswith(CHECK57_HEAD) and bool(f.get("ready"))
          and not f.get("identity_differs") and bool(f.get("identity_same")))
    return ok, "%s%s" % (f.get("verdict", "no verdict line"), "" if ok else ": nothing is written unless the 5.7K read-only check says READY")


def check57_identity(facts):
    """For a 5.7K band's screen step and put backs: check57 of this kit with the 6.01 software (identity lines all SAME); its verdict may be NOT
    READY (the band's bytes are neither stock nor the 5.7K's). (ok, text)"""
    f = facts.get("s3") or {}
    ok = (bool(facts.get("header_ok")) and f.get("header", "").startswith(CHECK57_HEAD) and not f.get("identity_differs") and bool(f.get("identity_same")))
    return ok, ("check57 with the 6.01 software (%d identity lines SAME)" % f.get("identity_same", 0) if ok else
                "%s: not this kit's check57 with the 6.01 software; nothing is written" % f.get("verdict", "no verdict line"))


def check_band57(facts):
    """For band57-<c>: check_k19, and no stored record in PAL timing (the bands are built and tried for NTSC 23.98p only). (ok, text)"""
    ok, text = check_k19(facts)
    pal = [m for m, v in ((facts.get("s3") or {}).get("stored_records") or {}).items() if "PAL" in v]
    if ok and pal:
        return False, "the stored records are in PAL timing (%s): the cinema bands are for NTSC 23.98p only; nothing is written" % ", ".join(pal)
    return ok, text


def gate57(first):
    """The gate of a session that starts with check57, by its first write step."""
    if first in ON_K19_STEPS:
        return check_k19
    if first in BAND57_FIRST:
        return check_band57
    if first in BAND57_STEP_NAMES:
        return check57_identity
    return check_ready57


def check_k19(facts):
    """For bitrate57-150: check57 READY (as check_ready57) and the 5.7K encoder step K19 applied: all 296 av-cam.bin sites TARGET (none stock,
    none other) and all 14 libmpr.so sites TARGET. (ok, text)"""
    ok, text = check_ready57(facts)
    if not ok:
        return ok, text
    f = facts.get("s3") or {}
    lm = f.get("libmpr_sites") or []
    k19 = (f.get("avcam_target"), f.get("avcam_stock"), f.get("avcam_other")) == (296, 0, 0) and len(lm) == 14 and all(ln.rstrip().endswith("  TARGET") for ln in lm)
    if k19:
        return True, "%s; K19 applied (296 + 14 sites TARGET)" % f.get("verdict")
    return False, ("the 5.7K encoder step K19 is not applied (av-cam.bin sites: %s target, %s stock, %s other; libmpr.so: %d of %d target): run apply --57 "
                   "first; nothing is written" % (f.get("avcam_target"), f.get("avcam_stock"), f.get("avcam_other"),
                                                  sum(ln.rstrip().endswith("  TARGET") for ln in lm), len(lm)))


def canned_check57(state):
    """A simulated check57 result for the one-session self-test of the bitrate steps: 'k19' (K19 applied), 'stock' or 'not ready'."""
    tag = {"k19": "TARGET", "stock": "STOCK", "not ready": "OTHER"}[state]
    lines = [CHECK57_HEAD, "  bytes 3517008 sha256 (simulated)  SAME as the 6.01 update"]
    lines += ["lm 0x%06x at 0x7f5ffe%04x bytes 000f7008  %s" % (0x2cb000 + 4 * k, 0xb000 + 4 * k, tag) for k in range(14)]
    lines += ["av 0x%06x bytes 0000000001000000  %s" % (0x3a0000 + 8 * k, tag) for k in range(296)]
    lines += ["== summary", "VERDICT NOT READY (simulated)" if state == "not ready" else "VERDICT READY (simulated)", "== done"]
    return ("\n".join(lines) + "\n").encode()


def saved_check57_gate(what, folder, man):
    """--replug for the bitrate steps: the newest saved session of this kit must be a 5.7K read-only check (check57) that fetched a
    result, made with the pinned check57 library and firmware 6.01 typed in, and its result must pass the same gate as in one session
    (check_k19 for bitrate57-150 and chroma57-422-70, check_ready57 for the put backs). (ok, text)"""
    if man is None:
        return False, "there is no saved session of this kit"
    res = man.get("results", {})
    facts = (res.get("ct6") or {}).get("result")
    name = getattr(folder, "name", folder)
    if res.get("which") != "check57" or not facts or not facts.get("s3"):
        return False, "the newest saved session (%s) is not a 5.7K read-only check (check57) with a result" % name
    if res.get("library_sha256") != fx30_run.PINS["check57"][1] or res.get("firmware_shown_on_camera") != FIRMWARE:
        return False, "the newest saved check57 (%s) was not made with this kit's pinned check57 library and firmware %s" % (name, FIRMWARE)
    ok, text = gate57(STEPS[what][0])(facts)
    return ok, "%s (%s)" % (text, name)


def newest_session():
    found = sessions()
    return found[0] if found else (None, None)


def replug_check57(what):
    """--replug for the bitrate steps, session 1 of 2: check57 alone (it only reads), then an unplug and replug. Returns only if the check
    just saved passes saved_check57_gate and is still the newest saved session after the replug; the step then runs in its own session."""
    if not wait_for_drive(True):
        raise SystemExit("The camera did not show up as a USB drive. Nothing was sent.")
    before = newest_session()[0]
    say()
    say("=" * 78)
    say("Session 1 of 2: check57, the 5.7K read-only check (it only reads)")
    cmd = [sys.executable, "-I", "-B", str(RUNNER), "check57", "--go", "--firmware-shown", FIRMWARE]
    clear = last_result_sha()
    if clear:
        cmd += ["--clear-result", clear]
    rc = subprocess.run(cmd).returncode
    folder, man = newest_session()
    ok, text = saved_check57_gate(what, folder, man)
    fresh = not rc and folder is not None and folder != before
    if not fresh or not ok:
        say()
        say("STOPPED after check57: %s. Nothing was written." % (text if fresh else "the session did not finish or saved no new result"))
        raise SystemExit(1)
    say()
    say("check57: %s" % text)
    say()
    say(">>> Unplug the USB cable from the camera and plug it in again (still in a still mode).")
    say(">>> Do NOT power the camera off or pull the battery: that would remove the 5.7K state.")
    say("Waiting for the unplug and the replug (Ctrl+C to stop; nothing has been written yet) ...")
    if not wait_for_replug():
        raise SystemExit("The camera did not come back as a USB drive. Nothing was written.")
    now, man = newest_session()
    ok, text = saved_check57_gate(what, now, man)
    if now != folder or not ok:
        raise SystemExit("The newest saved session is no longer that check57 (%s). Nothing was written." % text)


def replug_check57_selftest(what, q420=False):
    """The --replug gate and session 1 on canned results and a fake USB: the step's session may follow only a fresh, passing check57."""
    import types
    step = BITRATE57_STEP[what] if not q420 else Q420[BITRATE57_STEP[what]]
    was = fx30_run.WHICH
    try:
        fx30_run.WHICH = "check57"
        facts = {st: fx30_run.check_result(canned_check57(st)) for st in ("k19", "stock", "not ready")}
        four_k = fx30_run.check_result(canned_check57("k19").replace(CHECK57_HEAD.encode(), CHECK57_HEAD.replace(" 5.7K", "").encode(), 1))
    finally:
        fx30_run.WHICH = was

    def man(which="check57", st="k19", sha=fx30_run.PINS["check57"][1], fw=FIRMWARE, result=None):
        return {"results": {"which": which, "library_sha256": sha, "firmware_shown_on_camera": fw, "ct6": {"result": result or facts[st]}}}

    cases = [("a check57 with K19 applied", man(), True),
             ("a check57 of a stock 5.7K camera (K19 not applied)", man(st="stock"), what not in ON_K19),
             ("a check57 that says NOT READY", man(st="not ready"), False),
             ("a 4K check (check)", man(which="check", sha=fx30_run.PINS["check"][1], result=four_k), False),
             ("a check57 with the 4K check's first line", man(result=four_k), False),
             ("a check57 made with another library", man(sha="0" * 64), False),
             ("a check57 with another firmware typed in", man(fw="6.00"), False),
             ("a step's result (%s) newer than the check" % step, man(which=step, result={"s3": {"outcome": "DONE"}}), False),
             ("no saved session", None, False)]
    good, bad = [], []
    for text, m, want in cases:
        ok = saved_check57_gate(what, "CT6_test", m)[0]
        (good if ok == want else bad).append("saved check: %s: %s" % (text, "the step may follow" if want else "refused"))
    keep = {k: globals()[k] for k in ("sessions", "wait_for_drive", "wait_for_replug", "last_result_sha", "say")}
    real_run = subprocess.run
    flows = (("a fresh check57 with K19, then the replug", man(), None, 0, True),
             ("check57 of a stock 5.7K camera", man(st="stock"), None, 0, what not in ON_K19),
             ("check57 saved no new result (the session failed)", None, None, 1, False),
             ("check57 ended with an error after saving", man(), None, 1, False),
             ("another session saved during the replug", man(), man(which=step, result={"s3": {"outcome": "DONE"}}), 0, False))
    for text, saved, extra, rc, want in flows:
        state = {"list": [("CT6_old", man(which="dump57"))], "runs": []}

        def run(cmd, **kw):
            state["runs"].append(cmd[4])
            if saved is not None:
                state["list"].insert(0, ("CT6_new", saved))
            return types.SimpleNamespace(returncode=rc)

        def replug():
            if extra is not None:
                state["list"].insert(0, ("CT6_newer", extra))
            return True
        globals().update(sessions=lambda: list(state["list"]), wait_for_drive=lambda first, timeout=0: True, wait_for_replug=replug,
                         last_result_sha=lambda: None, say=lambda *x: None)
        subprocess.run = run
        try:
            replug_check57(what)
            ok = True
        except SystemExit:
            ok = False
        finally:
            subprocess.run = real_run
            globals().update(keep)
        (good if ok == want and state["runs"] == ["check57"] else bad).append(
            "session 1: %s: %s" % (text, "goes on to %s in session 2" % step if want else "stops, %s is not sent" % step))
    for line in good:
        say("PASS  replug: " + line)
    for line in bad:
        say("FAIL  replug: " + line)
    if bad:
        raise SystemExit("STOP: the --replug self-test failed. Nothing was sent to any device.")
    say("--replug for %s (%s): every check passed. Nothing was sent to any device." % (what, step))


def one_session_plan(steps, gate):
    """The read-only check first when the run needs one (nothing is written unless it passes), then the steps."""
    return (("check",) if gate else ()) + tuple(steps)


def kit_adapter(plan, identity=False):
    import one_session as osn
    gate = check_identity if identity else check_ready
    if plan and plan[0] == "check57":                              # the bitrate steps: on top of the 5.7K state
        gate = gate57(plan[1])
    return osn, osn.KitAdapter(fx30_run.R, fx30_run.c, fx30_run, also_ok=ALSO_OK, check_ok=gate, name="fx30_one_session_%dsteps" % len(plan))


def one_session_selftest(plan, identity=False):
    """The whole plan as ONE session on the simulated camera (one_session.selftest). Nothing is sent to any device."""
    osn, ad = kit_adapter(plan, identity)
    libs = osn.libraries(plan, ad)
    if plan[0] == "check57":
        return bitrate57_selftest(plan, osn, ad, libs)
    good, bad = osn.selftest(plan, libs, ad)
    if plan[0] == "check":                                         # this kit's gate: a check that does not pass stops before any write
        keep = fx30_run.run_helper
        bad_check = NOT_READY_TEXT if not identity else NOT_READY_TEXT.replace(b"== summary", b"identity (simulated) DIFFERS from the 6.01 update\n== summary")
        fx30_run.run_helper = lambda data: (bad_check, "canned") if fx30_run.WHICH == "check" else keep(data)   # use() puts it in the runner
        try:
            s, sim, stopped = osn.simulate(plan, libs, ad)
        finally:
            fx30_run.run_helper = keep
        writes = [e["name"] for e in s.events if e["kind"] == "service_out"].count("SET_FILE2")
        (good if stopped and writes == 1 else bad).append("the read-only check %s: the session stops after it, no %s step is sent"
                                                          % ("shows other software" if identity else "says NOT READY", "further" if identity else "write"))
    for line in good:
        say("PASS  one session: " + line)
    for line in bad:
        say("FAIL  one session: " + line)
    if bad:
        raise SystemExit("STOP: the one-session self-test failed. Nothing was sent to any device.")
    say("The %d steps in ONE session on the simulated camera: every check passed. Nothing was sent to any device." % len(plan))


def bitrate57_selftest(plan, osn, ad, libs):
    """The bitrate steps' session on the simulated camera, with simulated check57 results: K19 applied (the normal session); for R19 / Q19
    also a stock camera and a check that is NOT READY, where the session must stop after the check without sending the step."""
    keep = fx30_run.run_helper
    good, bad = [], []
    lib = (fx30_run.S3 / fx30_run.PINS["check57"][0]).read_bytes()   # the pinned check57 library prints CHECK57_HEAD as these three strings
    parts = (b"fx30read fx30read_v2 5.7K\x00", b" check\x00", b" for ILME-FX30 6.01; read-only\n\x00")
    (good if all(p in lib for p in parts) and CHECK57_HEAD == "".join(p[:-1].decode() for p in parts).rstrip("\n") else bad).append(
        "the gate's first line is the one the pinned check57 library prints: %s" % CHECK57_HEAD)
    was = fx30_run.WHICH
    try:
        fx30_run.WHICH = "check57"
        facts = lambda text: fx30_run.check_result(text)
        k19, stock = facts(canned_check57("k19")), facts(canned_check57("stock"))
        four_k = facts(canned_check57("k19").replace(CHECK57_HEAD.encode(), CHECK57_HEAD.replace(" 5.7K", "").encode(), 1))
    finally:
        fx30_run.WHICH = was
    gate = gate57(plan[1])
    (good if gate(k19)[0] else bad).append("%s passes a READY check57 with K19 applied" % gate.__name__)
    (good if not gate(four_k)[0] else bad).append("%s refuses the 4K check's result (header without 5.7K)" % gate.__name__)
    (good if check_ready57(stock)[0] and not check_k19(stock)[0] else bad).append("a stock 5.7K check: READY for the put back, refused for R19 / Q19 / T19")
    try:
        fx30_run.run_helper = lambda data: (canned_check57("k19"), "canned") if fx30_run.WHICH == "check57" else keep(data)
        g, b = osn.selftest(plan, libs, ad)
        good, bad = g + good, b + bad
        for state in (("stock", "not ready") if gate in (check_k19, check_band57) else ("not ready",) if gate is check_ready57 else ()):
            fx30_run.run_helper = lambda data, st=state: (canned_check57(st), "canned") if fx30_run.WHICH == "check57" else keep(data)
            s, sim, stopped = osn.simulate(plan, libs, ad)
            writes = [e["name"] for e in s.events if e["kind"] == "service_out"].count("SET_FILE2")
            (good if stopped and writes == 1 else bad).append("check57 on a %s camera: the session stops after it, %s is not sent"
                                                              % ("stock (K19 not applied)" if state == "stock" else "NOT READY", plan[1]))
        if gate is check_band57:
            (good if not check_band57(dict(k19, s3=dict(k19["s3"], stored_records={"0x8c0": "applied (PAL)"})))[0] else bad).append(
                "a check57 with a PAL stored record: %s is not sent" % plan[1])
    finally:
        fx30_run.run_helper = keep
    for line in good:
        say("PASS  one session: " + line)
    for line in bad:
        say("FAIL  one session: " + line)
    if bad:
        raise SystemExit("STOP: the one-session self-test failed. Nothing was sent to any device.")
    say("The %d steps in ONE session on the simulated camera: every check passed. Nothing was sent to any device." % len(plan))


REPLUG57 = ("open_gate_apply_57_replug.cmd, then open_gate_57_bitrate150_replug.cmd and open_gate_57_chroma422_70_replug.cmd "
            "(the steps one session each)")


def tutto_plan(plan):
    """The 5.7K run with its steps on top (--con-150 / --con-422-70), or the 3.8K with U19 (--con-u19): the read-only check, then the
    state's steps, in one session."""
    return len(plan) > 1 and (plan[0] == "check57" and plan[1] == "K5" or plan[0] == "check" and "U19" in plan)


def one_session_apply(what, plan, shown, applying, identity=False):
    """Every step in ONE USB session: one wait for the camera, the read-only check first, no replug. Stops at the first step that is not
    done; a step whose undo did not complete always stops."""
    try:
        ready = wait_for_drive(True)
    except KeyboardInterrupt:
        ready = False
    if not ready:
        say()
        say("STOPPED: the camera did not show up as a USB drive. Nothing was sent.")
        raise SystemExit(1)
    osn, ad = kit_adapter(plan, identity)
    libs = osn.libraries(plan, ad)
    say()
    say("All %d steps in ONE USB connection (no replug)%s. Each library is the pinned one; the session stops at the first step that is not"
        % (len(plan), ", the read-only check first" if plan[0] == "check" else ""))
    say("done. Before it, the whole plan runs on the simulated camera, and each library passes its own refusals and self-test.")
    import platform
    keep = fx30_run.run_helper
    if plan[0] == "check57" and len(plan) > 1 and (plan[1] in ON_K19_STEPS or plan[1] in BAND57_STEP_NAMES):
        # the self-test run_live does before the camera runs the plan on the SIMULATED camera, whose check57 must show K19 applied for
        # check_k19 (as bitrate57_selftest does for --selftest). The real camera never calls run_helper: it runs the library itself.
        fx30_run.run_helper = lambda data: (canned_check57("k19"), "canned") if fx30_run.WHICH == "check57" else keep(data)
    try:
        try:
            res = osn.run_live(plan, libs, ad, shown, first_clear=last_result_sha(),
                               record={"which": "one_session", "model": fx30_run.MODEL, "what": what,
                                       "pc": {"platform": platform.platform(), "python": sys.version.split()[0]}})
        finally:
            fx30_run.run_helper = keep
    except (Exception, KeyboardInterrupt) as exc:     # not a clean stop (USB error, Ctrl+C) in the middle of the session
        if not tutto_plan(plan):
            raise
        say()
        say("!! THE SESSION WAS CUT OFF: %s: %s" % (type(exc).__name__, exc))
        say("!! Some steps may be in memory and others not. Battery out for 10 seconds (that returns the camera to stock), then send the")
        say("!! newest folders in camera_private. Its manifest lists the steps that ended in DONE or NOTHING TO DO.")
        raise SystemExit(1)
    rec = res.get("one_session") or {}
    for n, e in enumerate(rec.get("steps", []), 1):
        say("Step %d (%s): %s." % (n, e.get("step"), e.get("text")))
    if rec.get("done") == len(plan):
        fx30_cinema.say_mixed_state(rec)
        return
    n = rec.get("stopped_at")
    say()
    say("STOPPED %s: %s." % ("at step %d (%s)" % (n, plan[n - 1]) if n else "before the first step", res.get("one_session_stop") or "see the lines above"))
    checked = plan[0] in ("check", "check57") and rec.get("done", 0) >= 1
    written = rec.get("done", 0) - (1 if checked else 0)          # write steps that passed
    if plan[0] == "check57" and not checked and len(plan) > 1 and plan[1] == "K5":
        say("The 5.7K read-only check did not say READY (or did not finish): NOTHING WAS WRITTEN. Its lines are above.")
        say("Start from a cold boot (battery out for 10 seconds) in %s, and run this again." % STILL)
    elif plan[0] == "check57" and not checked:
        say("The 5.7K read-only check did not say READY with K19 applied (or did not finish): NOTHING WAS WRITTEN. Its lines are above.")
        say("%s goes on top of the 5.7K state: apply --57 first (from a cold boot), then this. Nothing of this run is in memory." % what)
    elif plan[0] == "check" and not checked:
        say("The read-only check did not %s (or did not finish): NOTHING WAS WRITTEN. Its lines are above."
            % ("show the 6.01 software" if identity else "say READY"))
        if not identity:
            say("Start from a cold boot (battery out for 10 seconds) in %s, and run this again." % STILL)
            say("(If an open-gate state of this kit is applied in this power-on, the check says NOT READY: put it back, or pull the battery, first.)")
    elif written == 0:
        say("No step of this run was %s. To be sure of the camera's state: cold boot it (battery out for 10 seconds)." % ("applied" if applying else "put back"))
    else:
        say("Steps before it are %s, the rest are not. To be sure of the camera's state: cold boot it (battery out for 10 seconds)."
            % ("applied" if applying else "put back"))
        if not tutto_plan(plan):
            say("If the camera does not take a second library in one session, run this again after a cold boot with --replug.")
    ct6 = (rec.get("steps") or [{}])[-1].get("ct6") or {}
    if tutto_plan(plan) and n and n >= 2 and ct6.get("library_sent") and not ct6.get("result_found") and "write_error" not in ct6:
        say("Library %d (%s) was %s by the camera but gave no result: it did not run and wrote nothing.%s"
            % (n, plan[n - 1], "accepted" if ct6.get("write_status") == 0 else "refused",
               " The camera probably does not load a second library in one session." if n == 2 else ""))
        say("After a cold boot, use the proven flow: %s." % REPLUG57)
    if ct6.get("library_sent") and ct6.get("library_on_camera_after") is not False:
        say("This step's library may still be on the camera's service partition (a cold boot does not remove it). It is not loaded again")
        say("  by itself, and the next run of any launcher of this kit deletes it before doing anything else.")
    say("Please send the newest folders in camera_private.")
    raise SystemExit(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=sorted(STEPS))
    ap.add_argument("--dry-run", action="store_true", help="show the steps and what each would send; nothing is sent")
    ap.add_argument("--no-screen", action="store_true", help="with apply or putback: without the screen step (S16 / S17)")
    ap.add_argument("--selftest", action="store_true", help="each step's self-test on the simulated camera, and the whole run as ONE simulated session; nothing is sent")
    ap.add_argument("--replug", action="store_true", help="the old way: each step in its own USB session, with an unplug and replug in between "
                                                          "(and the newest saved check_readonly must say READY first); putback always runs so")
    ap.add_argument("--movie-check", action="store_true", help="with apply, screen or a switch: end with the read-only session in movie mode (a second connection)")
    ap.add_argument("--no-movie-session", "--senza-dump", dest="no_movie_session", action="store_true", help="without the closing read-only session: the default since 2026-11-29 (kept for old launchers)")
    ap.add_argument("--no-meta", action="store_true", help="with apply: the encoder step without the MP4 header heights (N19); the headers keep saying 3840x2160")
    ap.add_argument("--variant-b", action="store_true", help="with apply or putback: the sensor step's variant B (B5 / B6: first phase-detect row 145, read-out length 2020)")
    ap.add_argument("--420", dest="q420", action="store_true", help="with bitrate57-150, bitrate57-150-putback or apply --57 --con-150: the 50M 4:2:0 10-bit setting (Q19 / Q20) instead of 4:2:2 (R19 / R20)")
    ap.add_argument("--57", dest="k57", action="store_true", help="with apply or putback: the 5.7K state (K5, K16, K19 / M19: a real 5760x3840 file, 300 Mbps, no B pictures). NOT RUN ON ANY FX30")
    ap.add_argument("--con-150", dest="with150", action="store_true", help="with apply --57 (one session): R19 (or Q19 with --420) after S16, in the same session "
                                                                         "(the 50M setting at about 150 Mbps); the session starts with check57")
    ap.add_argument("--con-422-70", dest="with422", action="store_true", help="with apply --57 (one session): T19 last, in the same session (30M 4:2:0 -> 4:2:2 at about "
                                                                             "70 Mbps); the session starts with check57")
    ap.add_argument("--con-u19", dest="with_u19", action="store_true", help="with apply (the 3.8K, one session): U19 last, in the same session "
                                                                           "(XAVC HS 4K 23.98p 30M 4:2:0 -> 4:2:2 at about 70 Mbps)")
    a = ap.parse_args()
    if a.movie_check and a.no_movie_session:
        raise SystemExit("--movie-check and --no-movie-session say opposite things. Nothing was sent.")
    steps = STEPS[a.what]
    if a.what in fx30_cinema.COMMANDS:               # this branch's 3.8K commands: fx30_cinema.py
        fx30_cinema.bind(sys.modules[__name__])
        return fx30_cinema.main(a, steps)
    if a.what in fx30_stretti.COMMANDS:              # T2: fx30_stretti.py
        fx30_stretti.bind(sys.modules[__name__])
        return fx30_stretti.main(a, steps)
    if a.with_u19 and not (a.what == "apply" and not a.k57 and not a.replug and not a.no_meta and not a.variant_b):
        raise SystemExit("--con-u19 goes with apply in one session (not with --57, --replug, --no-meta or --variant-b). Nothing was sent.")
    tutto = a.with150 or a.with422                   # the 5.7K and its steps on top in one session
    if tutto and not (a.what == "apply" and a.k57 and not a.replug and not a.no_meta):
        raise SystemExit("--con-150 and --con-422-70 go with apply --57 in one session (not with --replug or --no-meta). Nothing was sent.")
    if a.q420 and a.what not in RATE57 and not a.with150:
        raise SystemExit("--420 goes with bitrate57-150, bitrate57-150-putback or --con-150. Nothing was sent.")
    if a.q420:
        steps = tuple(Q420.get(k, k) for k in steps)
    if a.k57 and (a.what not in ("apply", "putback") or a.variant_b):
        raise SystemExit("--57 goes with apply or putback, and not with --variant-b. Nothing was sent.")
    if a.variant_b and a.what not in ("apply", "putback"):
        raise SystemExit("--variant-b goes with apply or putback (after a normal apply use switch-to-b). Nothing was sent.")
    if a.variant_b:
        steps = tuple(VARIANT_B.get(k, k) for k in steps)
    if a.no_screen and a.what not in ("apply", "putback"):
        raise SystemExit("--no-screen goes with apply or putback. Nothing was sent.")
    if a.no_meta and a.what != "apply":
        raise SystemExit("--no-meta goes with apply (the put back L20 puts back either encoder step). Nothing was sent.")
    if a.no_meta:
        steps = tuple("N19" if k == "L19" else k for k in steps)
    if a.k57:
        steps = tuple(K57.get(k, k) for k in steps)
    with_screen = not a.no_screen
    if a.what in ("apply", "putback") and with_screen:
        steps = steps + STEPS["screen"] if a.what == "apply" else STEPS["screen-putback"] + steps
    if tutto:                                        # on top of K19, in the same session: each library checks every K19 site itself
        steps = steps + (("Q19" if a.q420 else "R19",) if a.with150 else ()) + (("T19",) if a.with422 else ())
    if a.with_u19:                                   # on top of L19, in the same session: U19's library checks every L19 site itself
        steps = steps + ("U19",)
    if not a.k57 and a.what == "putback" and "L20" in steps:   # U20 before L20 (NOTHING TO DO without U19)
        i = steps.index("L20")
        steps = steps[:i] + OG70_PUTBACK + steps[i:]
    if a.k57 and a.what == "putback":                # K20 does not know the 5.7K bitrate step: its put backs run first (NOTHING TO DO without it)
        i = steps.index("K20")
        steps = steps[:i] + BITRATE57_PUTBACK + steps[i:]
    switching = a.what in ("switch-to-b", "switch-to-a")
    applying = a.what in ("apply", "screen", "playback") or switching
    closing = a.what in ("apply", "screen") or switching   # the closing read-only session in Movie: after the open-gate, screen or switch steps
    extra = [x for k in steps if a.what == "putback" for x in OTHER_PUTBACK.get(k, ())]
    for k in list(steps) + extra:                    # every library must be the pinned one before anything starts
        name, sha, _ = fx30_run.WRITE_STEPS[k]
        p = fx30_run.S3 / name
        if not p.is_file() or c.sha256(p.read_bytes()) != sha:
            raise SystemExit("%s is missing or is not the pinned build. Nothing was sent." % name)
    movie = closing and a.movie_check
    one = not a.replug and a.what != "putback"       # putback: which put back runs next depends on the camera's answer (OTHER_PUTBACK)
    identity = a.what in INDEPENDENT
    if a.what in BAND57_CMDS and (a.k57 or a.no_screen or a.no_meta or a.variant_b or a.q420 or tutto or a.replug):
        # --replug would run the steps one session each WITHOUT check57 first, so without the K19 and PAL gate
        raise SystemExit("The 5.7K band commands run in ONE session that starts with check57: they take none of --replug, --57, --no-screen, "
                         "--no-meta, --variant-b, --420, --con-150, --con-422-70. Nothing was sent.")
    plan = ("check57",) + tuple(steps) if a.what in BITRATE57 or tutto or a.what in BAND57_CMDS else one_session_plan(steps, applying or identity)
    say("FX30 6.01, %s: %d steps, %s" % (a.what, len(steps), "one USB session per step, with a replug in between" if not one else
                                          "all in ONE USB session" + (", after the read-only check in the same session" if plan[0] == "check" else "")))
    if one and plan[0] == "check":
        say("  0. check  %s  (library %s...)" % ("the read-only check: nothing is written unless it %s" % ("shows the 6.01 software" if identity else "says VERDICT READY"),
                                                 fx30_run.PINS["check"][1][:16]))
    elif plan[0] == "check57":
        say("  0. check57  the 5.7K read-only check: nothing is written unless it %s  (library %s...)"
            % ("shows the 6.01 software (a band's bytes make it NOT READY)" if gate57(steps[0]) is check57_identity else
               "says VERDICT READY" + (" and all 296 + 14 sites of K19 hold K19's bytes" if a.what in ON_K19 or a.what in BAND57_MAIN else "")
               + (", with no PAL stored record" if a.what in BAND57_MAIN else ""), fx30_run.PINS["check57"][1][:16]))
        if not one:
            say("     --replug: in its own session; then an unplug and replug, and the step only if that check is still the newest saved session")
    for n, k in enumerate(steps, 1):
        say("  %d. %s  %s  (library %s...)" % (n, k, fx30_run.WRITE_STEPS[k][2], fx30_run.WRITE_STEPS[k][1][:16]))
    if a.what == "putback" and not a.replug:
        say("  (putback stays one USB session per step: a put back that finds another variant or state writes nothing, and the next one runs)")
    if movie:
        say("  then one read-only session (dump) in Movie: it records the state for the report. Nothing is written in it.")
    elif tutto or a.with_u19:
        say("  WITHOUT the closing %s (no --movie-check): at the end unplug, Movie, look at the screen, REC. The check of the state is skipped."
            % ("dump" if a.with_u19 else "dump57"))
    elif a.movie_check:
        say("  (--movie-check goes with apply, screen or a switch: there is no closing session after %s)" % a.what)
    if a.dry_run or a.selftest:
        mode = "--selftest" if a.selftest else "--dry-run"
        for k in (plan if one or a.what in BITRATE57 else list(steps) + extra):
            say()
            say("--- %s, %s:" % (k, "its self-test on the simulated camera" if a.selftest else "what the session would send"))
            r = subprocess.run([sys.executable, "-I", "-B", str(RUNNER), k, mode], capture_output=True, text=True, encoding="utf8", errors="replace")
            out = (r.stdout.rstrip() or r.stderr.rstrip()).splitlines()
            say("\n".join(out[-4:] if a.selftest else out))
            if r.returncode or (a.selftest and not any("all checks passed" in x for x in out)):
                raise SystemExit("STOP: %s's %s failed:\n%s" % (k, mode, (r.stderr or r.stdout)[-1200:]))
        if one:
            say()
            one_session_selftest(plan, identity)
        elif a.what in BITRATE57 and a.selftest and a.what not in BAND57_CMDS:
            say()
            replug_check57_selftest(a.what, a.q420)
        say()
        say("Self-test only: nothing was sent to any device." if a.selftest else "Dry run only: nothing was sent to any device.")
        return
    fx30_stretti.bind(sys.modules[__name__])        # T2 in memory: every write refused but its own put back
    fx30_stretti.guard(a.what)
    if a.what in fx30_cinema.OPEN_GATE_COMMANDS and not a.k57:   # a cinema band of the 3.8K and the open gate exclude each other
        why = fx30_cinema.band_conflict(a.what)
        if why:
            raise SystemExit(why + " Nothing was sent.")
    if one or a.what in BITRATE57 or a.what in BAND57_CMDS:   # the read-only check runs first: in the same connection, or (--replug) in its own session
        pass
    elif a.what in INDEPENDENT:
        ident = last_identity()
        if ident is None or not ident[1]:
            raise SystemExit("The newest saved read-only check of this kit %s. Run check_readonly first: its identity lines must all say SAME. "
                             "Nothing was sent." % ("does not exist" if ident is None else "(%s) does not show the 6.01 software" % ident[0]))
    else:
        chk = last_check()
        if applying and (chk is None or not chk[1]):
            raise SystemExit("The newest saved read-only check of this kit %s. Run check_readonly first and get VERDICT READY. Nothing was sent."
                             % ("does not exist" if chk is None else "(%s) does not say READY" % chk[0]))
    say()
    if a.what == "flash-check":
        say("This only READS the camera's memory: nothing is written.")
        say("Before you go on: a charged battery and %s. To read the shoe table with a flash attached: fit the flash and switch it on first." % STILL)
    elif a.what == "cardspeed-check":
        say("This only READS the camera's memory: nothing is written.")
        say("Before you go on: a charged battery and %s." % STILL)
    else:
        say("This WRITES into the running camera's memory (not its firmware, not its settings).")
    if a.what in ("flash", "flash-putback"):
        say("The external-flash step is NEW and has NOT RUN ON ANY CAMERA. It changes 17 places in the main application's memory: two pointers of")
        say("  the shutter-type rules, twelve menu flags and three entries of the shoe table. Its library checks every byte around them against")
        say("  the 6.01 files and the whole shoe table first; if anything is not as expected it writes nothing. It does not touch the open-gate")
        say("  steps, the settings or the firmware. A cold boot (battery out for 10 seconds) returns the camera to stock.")
        say("Before you go on: a charged battery, %s, and the flash NOT attached (or switched off)." % STILL)
    elif a.what in READ_ONLY:
        pass
    elif a.what in ("cardspeed", "cardspeed-putback"):
        say("The card-speed step is NEW and has NOT RUN ON ANY CAMERA. It changes two instructions of libmpr.so (the recorder library) in the")
        say("  main application's memory: the two places that mark a card as too slow for the movie setting. Its library first checks libmpr.so's")
        say("  header and the whole card-speed check (636 bytes) against the 6.01 file; if anything is not as expected it writes nothing.")
        say("  It does not touch the open-gate or flash steps, the settings or the firmware. A cold boot (battery out for 10 seconds) returns")
        say("  the camera to stock.")
        say("While it is applied the camera lets you record any movie setting on any card it accepts. A card that is too slow fills the")
        say("  camera's buffer and the camera stops the recording with its own card-write message; the clip up to that point is normally kept.")
        say("Before you go on: a charged battery and %s." % STILL)
    elif a.what in NRTXML:
        say("The NRT XML step changes 14 instructions of libmpr.so (the recorder library) in the main application's memory: the ones that")
        say("  fill the clip XML's VideoLayout. Its library first checks libmpr.so's header and the code around them against the 6.01 file;")
        say("  if anything is not as expected it writes nothing. It does not touch the picture, the open-gate steps, the settings or the")
        say("  firmware. A cold boot (battery out for 10 seconds) returns it to stock.")
        if a.what == "nrt-xml":
            say("  It goes AFTER an open-gate apply (4K, --57 or a band) in this power-on: without one, its library writes nothing.")
        else:
            say("  Put it back BEFORE the open-gate put back (a plain open-gate put back would leave UHD clips without aspectRatio).")
        say("Before you go on: a charged battery and %s." % STILL)
    elif a.what in BAND57_CMDS:
        v = band57_of(a.what)
        say("The cinema band %s on the 5.7K is GENERATED (windows/tools/fasce). It goes ON TOP OF the 5.7K state" % v["label"])
        say("  (K5, K16, K19 and S16 applied in this power-on; R19, Q19 or T19 before it, if wanted). Each library checks every byte it relies")
        say("  on and writes nothing if one is not as expected; every write is read back, and a failed step puts back what it wrote.")
        if a.what in BAND57_MAIN:
            say("  The sensor reads a 5952x%d window from row %d; the file is %dx%d at 23.98p. What only the camera can tell:"
                % (v["sensor"]["window"][1], v["sensor"]["row"], v["file"]["width"], v["file"]["height"]))
            for x in v["not_shown"][1:]:
                say("  - " + x)
            say("  At the FIRST odd sign (lines, colours, black parts, a stop, an error, a restart): do not try again, battery out for 10 seconds.")
        elif a.what in BAND57_SCREEN:
            say("  %s shows the band on the rear screen and moves the focus frames into it. Run it LAST and ALONE, after %s has given a good clip."
                % (v["steps"]["screen"], "band57-" + v["code"]))
        else:
            say("  It puts back only what the band wrote (each step says NOTHING TO DO where its side is already the 5.7K's), the screen step")
            say("  last; then open_gate_putback_57 (or the battery) for the 5.7K itself. R20/Q20/T20 only after this.")
    elif a.what in CHROMA57:
        say("The 5.7K chroma step changes 28 bytes of av-cam.bin: in the descriptor and the profile")
        say("  row of the menu setting XAVC HS 4K 23.98p 30M 4:2:0 10 bit, the four sampling bytes (as the 4:2:2 entries have them) and the bit")
        say("  rate (target, HRD and CPB, the values of Sony's own 70 Mbps 4:2:2 entry). The setting keeps its name, class and key.")
        say("  Its library first checks that the 5.7K encoder step K19 is applied (all its 296 + 14 sites), and the whole profile row and its")
        say("  descriptor against the 6.01 file; if anything is not as expected it writes nothing. Nothing else changes.")
        if a.what == "chroma57-422-70":
            say("  It goes ON TOP OF THE 5.7K STATE: run apply --57 first, in this power-on. NEW: if the camera does not feed the encoder 4:2:2")
            say("  pictures for this setting, expect wrong colours, a refused recording or a restart: a battery pull clears it. The PROF, XML")
            say("  and the remaining-time display keep saying 30M 4:2:0. 70 Mbps is about 9 MB a second: any U3 card.")
    elif a.what in BITRATE57:
        what420 = "4:2:0" if a.q420 else "4:2:2"
        say("The 5.7K bitrate step changes 24 bytes of ONE profile row of av-cam.bin: the bit rate of")
        say("  the menu setting XAVC HS 4K 23.98p 50M %s 10 bit (target, HRD and CPB), to the values of Sony's own 150 Mbps entry." % what420)
        say("  Its library first checks that the 5.7K encoder step K19 is applied (all its 296 + 14 sites), and the whole profile row and its")
        say("  descriptor against the 6.01 file; if anything is not as expected it writes nothing. Nothing else changes.")
        if a.what == "bitrate57-150":
            say("  It goes ON TOP OF THE 5.7K STATE: run apply --57 first, in this power-on. The camera's PROF, XML and the remaining-time display")
            say("  keep saying 50 Mbps (as with K19's 300 Mbps): 150 Mbps is about 19 MB a second, so use a V90 card or CFexpress Type A.")
    elif a.what in ("playback", "playback-putback"):
        say("The playback step is NEW and has NOT RUN ON ANY CAMERA. It changes four instructions of av-cam.bin (the kernel's AV code) and one")
        say("  word of its decode table. Its library checks the whole code page against the firmware file, reads the processors' cache type,")
        say("  and refuses unless it can make every processor fetch the new instructions; it then writes the instructions first and the")
        say("  table word last (put back: the table word first). If anything is not as expected it writes nothing.")
    elif switching:
        say("This changes only the sensor step, from variant %s to variant %s; the other steps stay applied." % (("A", "B") if a.what == "switch-to-b" else ("B", "A")))
        say("  It has to follow an apply of this kit in the same power-on. The two variants differ in two values (first phase-detect row,")
        say("  read-out length); A is the default, B has the values of the repo's issue 1.")
    elif applying:
        if "K5" in steps:
            say("THE 5.7K STATE HAS NOT RUN ON ANY FX30. It is the A7 IV's working 5.7K state built for the FX30 and checked on the FX30's own code in")
            say("  emulation. Its sensor window is the 4K open gate's, which records on FX30s; what is new is a first-stage picture of 5760x3840, the")
            say("  output buffers for it and an encoder on both cores at about 300 Mbps. If the camera cannot do it, expect a restart or a broken")
            say("  file when MOVIE starts or when recording starts, not lasting harm: a battery pull clears it. Start from a cold boot, not from an")
            if any(k in steps for k in ON_K19_STEPS):
                say("  In the same session, after S16: %s. " % ", ".join(
                    {"R19": "R19 (50M 4:2:2 at about 150 Mbps)", "Q19": "Q19 (50M 4:2:0 at about 150 Mbps)", "T19": "T19 (30M 4:2:0 -> 4:2:2 at about 70 Mbps)"}[k]
                    for k in steps if k in ON_K19_STEPS))
                say("  Each library checks every site of K19 before it writes; if K19 is not applied it writes nothing and the session stops.")
            say("  applied 4K open gate.")
        else:
            say("The 4K open gate of this kit records on FX30s (NTSC and PAL, XAVC S 4K at 24p / 25p). Known limits are listed in README.md.")
    else:
        say("It has to follow an apply of this kit.")
    if a.what not in READ_ONLY:
        say("A cold boot (battery out for 10 seconds) returns the camera to stock. On the A7S III the power switch did too:")
        say("so KEEP THE CAMERA SWITCHED ON from now until the script says it is finished.")
    if a.what in INDEPENDENT:
        pass
    elif a.what in ("playback", "playback-putback"):
        say("Before you go on: a charged battery, %s, and the camera NOT in playback (no clip open)." % STILL)
    elif a.what in BAND57_CMDS:
        say("Before you go on: a charged battery, %s, the 5.7K state applied in this power-on, NTSC, and the camera not recording." % STILL)
    elif a.what in BITRATE57:
        say("Before you go on: a charged battery, %s, the 5.7K state applied in this power-on%s, and the camera not recording."
            % (STILL, "" if a.what in ON_K19 else " (or already put back)"))
    elif a.what == "apply" and a.with_u19:
        say("Before you go on: File Format already set to XAVC HS 4K at 23.98p (U19 changes its 30M 4:2:0 setting) or XAVC S 4K at 24p, %s," % STILL)
        say("a charged battery, and a camera that was cold booted (battery out for 10 seconds) and has not been in Movie or S&Q since.")
        say("Plug the cable in ONCE.")
    elif a.what == "apply" and tutto:
        say("Before you go on: File Format already set to XAVC HS 4K at 23.98p (the settings the steps on top change), %s, a charged" % STILL)
        say("battery, and a camera that was cold booted (battery out for 10 seconds) and has not been in Movie or S&Q since; not after a 4K")
        say("open gate in this power-on. Plug the cable in ONCE.")
    elif a.what == "apply":
        say("Before you go on: File Format already set to XAVC S 4K at 24p (25p on a PAL camera), %s, a charged battery," % STILL)
        say("and a camera that was cold booted and has not been in Movie or S&Q since. (If it starts in Movie: choose a still mode,")
        say("pull the battery for 10 seconds, put it back and switch on: it starts in the still mode.) If kit v1 is still applied: cold boot first.")
        say("(If the open-gate state is already applied in this power-on, its steps will say NOTHING TO DO: that is fine.)")
    else:
        say("Before you go on: a charged battery, and %s." % STILL)
    if input("Firmware version in the camera's menu: ").strip() != FIRMWARE:
        raise SystemExit("Not %s. Nothing was sent." % FIRMWARE)
    if a.what not in READ_ONLY and input("Type YES to write to the camera's memory: ").strip() != "YES":
        raise SystemExit("Not confirmed. Nothing was sent.")
    if one:
        one_session_apply(a.what, plan, FIRMWARE, applying, identity)
    elif a.what in BITRATE57:
        replug_check57(a.what)                       # session 1: check57 alone, then the replug; the step below is session 2
    unknown_bitrate = []
    for n, k in enumerate(steps if not one else (), 1):
        if not wait_for_drive(n == 1):
            raise SystemExit("The camera did not show up as a USB drive. Stopped before step %d (%s)." % (n, k))
        say()
        say("=" * 78)
        say("Step %d of %d: %s, %s" % (n, len(steps), k, fx30_run.WRITE_STEPS[k][2]))
        cmd = [sys.executable, "-I", "-B", str(RUNNER), k, "--go", "--writes-memory", "--firmware-shown", FIRMWARE]
        clear = last_result_sha()
        if clear:
            cmd += ["--clear-result", clear]
        rc = subprocess.run(cmd).returncode
        which, f = step_outcome()
        for other in (OTHER_PUTBACK.get(k, ()) if a.what == "putback" else ()):
            if rc or which != k or not f or f.get("outcome") != "NOTHING WRITTEN":
                break
            # the camera holds another variant or the other state: this put back wrote nothing (it writes only over its own bytes); run the next one
            say()
            say("%s wrote nothing: the camera does not hold its bytes. Running the put back of the other variant or state (%s)." % (k, other))
            if not wait_for_drive(False):
                raise SystemExit("The camera did not show up as a USB drive. Stopped before %s." % other)
            cmd = [sys.executable, "-I", "-B", str(RUNNER), other, "--go", "--writes-memory", "--firmware-shown", FIRMWARE]
            clear = last_result_sha()
            if clear:
                cmd += ["--clear-result", clear]
            rc = subprocess.run(cmd).returncode
            which, f = step_outcome()
            k = other
        if (k in BITRATE57_PUTBACK or k in OG70_PUTBACK) and a.what == "putback" and not rc and which == k and f and f.get("outcome") == "NOTHING WRITTEN":
            # the camera is not in a state this put back knows (a 4K open gate, M19, a half-done K19): it wrote nothing; K20 and the rest go on
            say()
            say("%s wrote nothing: the camera is not in a state it knows. Going on with the next step." % k)
            unknown_bitrate.append(k)
            continue
        if rc or which != k or not f or not f.get("ok"):
            say()
            say("STOPPED at step %d (%s): %s" % (n, k, "the session did not finish" if rc or which != k or not f else "outcome " + f["outcome"]))
            if f and fx30_cinema.mark_why(k, f):         # S16 / S17 with the screen marker on
                say(fx30_cinema.mark_why(k, f))
            say("Steps before it are %s. To be sure of the camera's state: cold boot it (battery out for 10 seconds)." % ("applied" if applying else "put back"))
            say("Please send the newest folders in camera_private.")
            raise SystemExit(1)
    say()
    say("All %d steps passed (%s)." % (len(steps), a.what))
    if unknown_bitrate:
        say("(%s wrote nothing. If bitrate57-150 or chroma57-422-70 was applied in this power-on, a 4K row may still hold its bytes: cold boot the camera" % " and ".join(unknown_bitrate))
        say(" (battery out for 10 seconds) to be sure.)")
    if a.what == "flash-check":
        which, f = step_outcome()                    # in one session the newest result is the last step's: F18's
        say("The external-flash step's sites: %s." % (f or {}).get("outcome", "not read"))
        for ln in (f or {}).get("flash_lines", []):
            if not ln.startswith("instance bytes"):
                say("  " + ln.strip())
        say("Please send the newest folder in camera_private with your report (it holds the whole result, with the shoe object's first bytes).")
    elif a.what == "flash":
        say("The external-flash step is in the camera's memory. Now, in this order (and write down what each does):")
        say("  1. Unplug USB.")
        say("  2. Turn the MODE dial / press MODE: choose Movie, wait two seconds, then choose Manual Exposure (M) again. The camera only")
        say("     re-checks the shutter type when it leaves the still modes; without this Flash Mode stays greyed out.")
        say("  3. Fit a Sony flash on the shoe (a Multi Interface flash such as an HVL-F28RM/F46RM/F60RM) and switch it on; if it was already")
        say("     on, switch it off and on again. Set the FLASH to MANUAL power, low (1/16 or 1/32).")
        say("  4. MENU > Exposure/Color > Flash > Flash Mode: choose Fill-flash. Is the Flash menu there at all, and is Flash Mode greyed out?")
        say("  5. Shutter 1/8 s (not faster), ISO 400 or less, lens cap off, a wall or a card at 1-2 m. Take one still.")
        say("     Did the flash fire? Is the frame lit evenly, lit only in a band, or not lit?")
        say("  6. Then 1/15 s and 1/30 s, one still each: where does a dark band appear? (expected near 1/15 s or 1/30 s: the sensor's read-out)")
        say("  7. Plug USB in again (a still mode) and run flash_check once, with the flash on the camera and switched on.")
        say("Do not use TTL, wireless or high-speed sync for this test. If the camera stops or freezes: battery out for 10 seconds (that also")
        say("returns it to stock). To return to stock without that: flash_putback, then Movie and back to a still mode.")
    elif a.what == "flash-putback":
        say("The external-flash step is put back. The flash ban returns at the next switch to Movie and back to a still mode (or a cold boot).")
    elif a.what == "cardspeed-check":
        which, f = step_outcome()                    # in one session: V18's
        say("The card-speed step's sites: %s (READY = stock, the card speed is checked; APPLIED = it is not)." % (f or {}).get("outcome", "not read"))
        for ln in (f or {}).get("flash_lines", []):
            say("  " + ln.strip())
        say("Please send the newest folder in camera_private with your report.")
    elif a.what == "cardspeed":
        say("The card-speed check is off in the camera's memory. Now, in this order (and write down what each does):")
        say("  1. Unplug USB. Set Movie, then File Format XAVC S-I 4K (or the setting your card was refused for).")
        say("  2. The camera works out a slot's 'card fast enough' state when a card is mounted or a movie setting changes. So take the card")
        say("     out and put it back (or change File Format to something else and back) once now, with the step applied.")
        say("  3. Is the 'cannot record with this card' / V90 message gone? Record 30 seconds, then a few minutes.")
        say("     Does the recording run to the end, or does the camera stop it (and with which message)?")
        say("  4. Check the clip on a computer (plays to the end, no dropped frames).")
        say("  5. Plug USB in again (a still mode) and run cardspeed_check once.")
        say("Tell us the card or drive (make, model; for an NVMe adapter both the adapter and the drive), the file format and frame rate.")
        say("To return to stock: cardspeed_putback, or battery out for 10 seconds.")
    elif a.what == "cardspeed-putback":
        say("The card-speed step is put back: the camera checks the card's speed again at the next card mount or movie-setting change.")
    elif a.what == "nrt-xml":
        say("THE NRT XML STEP IS APPLIED.")
        say("  1. Unplug USB. Movie, the open-gate setting as usual. Record one short clip (5 to 10 seconds).")
        say("  2. On a computer: open PRIVATE/M4ROOT/CLIP/CxxxxM01.XML next to the clip. The line <VideoLayout ...> should say the file's")
        say("     size (e.g. pixel=\"5760\" numOfVerticalLine=\"3840\") and no aspectRatio; <Device ...> and the rest as before.")
        say("  3. Open the MP4 in Gyroflow: it should find the gyro data as before, and the size should match the video.")
        say("  4. One FHD clip (XAVC S HD) for comparison: its XML should still say 1920 / 1080 / 16:9.")
        say("To return to stock: nrt_xml_putback (BEFORE the open-gate put back), or battery out for 10 seconds.")
    elif a.what == "nrt-xml-putback":
        say("The NRT XML step is put back: new clips say 3840x2160 16:9 in their XML again. Now the open-gate put back, if wanted.")
    elif a.what == "bitrate57-150":
        what420 = "4:2:0" if a.q420 else "4:2:2"
        say("THE 5.7K BITRATE STEP IS APPLIED.")
        say("  1. Unplug USB. Set Movie, File Format XAVC HS 4K, 24p (23.98p), record setting 50M %s 10 bit." % what420)
        say("  2. Record 1 to 3 minutes of a detailed, moving scene (foliage, high ISO). Then one clip in 100M (300 Mbps) for comparison.")
        say("  3. On a computer: the video stream's bit rate at a steady state should be about 150 Mbps (it was 50); level 6.0 (180), high tier;")
        say("     5760x3840; frame count = length x 23.976; no repeated frames.")
        say("  If the camera stops, restarts or records a broken file: set a still mode, replug USB and run dump_info_57, then send camera_private.")
        say("To return to 50 Mbps: bitrate57-150-putback%s, or battery out for 10 seconds (that also removes the 5.7K state)." % (" --420" if a.q420 else ""))
        say("putback --57 puts this step back too (R20, Q20 and T20 run before K20). A plain putback does not: after it, run bitrate57-150-putback")
        say("  (it still puts the step back after K20) or cold boot.")
    elif a.what == "bitrate57-150-putback":
        say("The 5.7K bitrate step is put back: XAVC HS 4K 23.98p 50M %s records at 50 Mbps again." % ("4:2:0" if a.q420 else "4:2:2"))
    elif a.what == "chroma57-422-70":
        say("THE 5.7K CHROMA STEP IS APPLIED.")
        say("  1. Unplug USB. Set Movie, File Format XAVC HS 4K, 24p (23.98p), record setting 30M 4:2:0 10 bit.")
        say("  2. Record 30 seconds of a scene with saturated colours top AND bottom (a colour chart, signs, fabric), then 1 to 3 minutes of a")
        say("     detailed, moving scene. Then one clip in 50M 4:2:2 for comparison.")
        say("  3. On a computer: the stream should be HEVC Main 4:2:2 10 (RExt), chroma_format_idc 2, 5760x3840, level 6.0 high tier, about")
        say("     70 Mbps at a steady state (it was 33); colours right on the whole picture; frame count = length x 23.976.")
        say("  If the camera refuses the recording, stops, restarts, or the colours are wrong: set a still mode, replug USB and run")
        say("  dump_info_57, then send camera_private.")
        say("To return to 30M 4:2:0: chroma57-422-70-putback, or battery out for 10 seconds (that also removes the 5.7K state).")
        say("putback --57 puts this step back too (T20 runs before K20). A plain putback does not: after it, run chroma57-422-70-putback")
        say("  (it still puts the step back after K20) or cold boot.")
    elif a.what == "chroma57-422-70-putback":
        say("The 5.7K chroma step is put back: XAVC HS 4K 23.98p 30M 4:2:0 records 4:2:0 at 33 Mbps again.")
    elif a.what in BAND57_MAIN:
        v = band57_of(a.what)
        say("THE CINEMA BAND %s ON THE 5.7K IS APPLIED." % v["label"])
        say("  1. Unplug USB. Set Movie, File Format XAVC HS 4K (or XAVC S 4K), 24p (23.98p), a record setting of the 5.7K kit.")
        say("  2. Record ONE short clip of a test chart or a well-lit scene from edge to edge; on the PC: %dx%d, no black rows, colours, cadence."
            % (v["file"]["width"], v["file"]["height"]))
        say("  3. Then a 1-3 minute clip; try autofocus up to the top and bottom edges. The rear screen still shows the 5.7K's 3:2 view (the")
        say("     band squeezed into it): band57-%s-screen, later and alone, shows the band." % v["code"])
        say("  Do not change File Format or frame rate, no S&Q or Proxy, DO NOT PLAY CLIPS BACK ON THE CAMERA. At the FIRST odd sign: battery out")
        say("  for 10 seconds, then send camera_private. Before any other step: set a still mode, replug USB and run dump_info_57.")
        say("To return to the 5.7K: band57-%s-putback; to stock: then open_gate_putback_57, or battery out for 10 seconds." % v["code"])
    elif a.what in BAND57_SCREEN:
        say("The 5.7K band's screen step is applied: Movie shows the band on the rear screen with the focus frames in it (De-Squeeze Display Off).")
    elif a.what in BAND57_CMDS:
        say("The 5.7K band is put back (%s): the 5.7K state as the kit left it." % a.what)
    if "K5" in steps and any(k in steps for k in ON_K19_STEPS):
        say("ON TOP OF THE 5.7K, in this session: %s." % "; ".join(
            {"R19": "R19, the menu setting XAVC HS 4K 23.98p 50M 4:2:2 10 bit records at about 150 Mbps",
             "Q19": "Q19, the menu setting XAVC HS 4K 23.98p 50M 4:2:0 10 bit records at about 150 Mbps",
             "T19": "T19, the menu setting XAVC HS 4K 23.98p 30M 4:2:0 10 bit records 4:2:2 10 bit at about 70 Mbps"}[k] for k in steps if k in ON_K19_STEPS))
        say("  The PROF, XML and remaining-time display keep the menu's name. 150 Mbps: a V90 card or CFexpress Type A.")
        say("  These are XAVC HS 4K 23.98p settings: use them in that format. At the first restart: battery out, send camera_private.")
    if "K5" in steps:
        say("THE 5.7K STATE IS APPLIED (not yet run on any FX30; please report exactly what happens).")
        say("  Expected: XAVC S 4K at 24p (25p on a PAL camera) records a 5760x3840 file; on the 100M record settings at about 300 Mbps, with")
        say("  I and P pictures only. Use a fast card (V90 or CFexpress Type A): 300 Mbps is 37 MB a second, and the camera's own card check")
        say("  goes by the menu's record setting, not by the real rate.")
        say("  SteadyShot: Off or Standard, not Active (Active asks for a larger picture than the 5.7K records hold).")
        say("  Do not play 5.7K clips back on the camera (they do not play on the A7 IV either). Check them on a computer.")
        say("  If the camera stops, restarts or records a broken file: set a still mode, replug USB and run dump_info_57, then send camera_private.")
    if "B5" in steps:
        say("The sensor step is VARIANT B (first phase-detect row 145, read-out length 2020). Please say so in your report.")
    elif switching:
        say("The sensor step is variant A again (the default: first phase-detect row 121, read-out length 2014).")
    if applying and a.what == "apply":
        if a.no_meta:
            say("The files' MP4 headers say 3840x2160 (--no-meta): editors may open them squeezed; a remux to 3840x2560 fixes that.")
        else:
            say("The files' MP4 headers (tkhd, stsd, Sony's PROF) now say 3840x2560: editors should open them at 3:2 without a remux.")
            say("  Sony's XML (in the file and the sidecar) still says 3840x2160, 16:9.")
        say("DO NOT PLAY CLIPS BACK ON THE CAMERA while it is applied: the FX30 opens playback at 4096x2160 like the FX3, where an open-gate")
        say("  clip showed 'unable to display' and a second try froze the camera until the battery was pulled. Check the clips on a computer.")
        say("  (The optional, untested playback step is meant to fix this: fx30_apply.py playback / playback_fix_apply.)")
    if with_screen and a.what in ("apply", "screen"):
        say("The screen step: in Movie the rear screen should now show the whole picture at 3:2. The FX30's rear screen is 4:3 (panel type 2,")
        say("  read on three cameras), so there are thin black bars above and below. A circle should look round.")
        say("  De-Squeeze Display (MENU > Setup > Display Option > De-Squeeze Display) now de-squeezes the 3:2 picture:")
        say("  1.3x shows 1.95:1, 1.5x 2.25:1, 1.6x 2.475:1, 2.0x 3:1 (the whole frame; the stock centre crop is off). The file does not change.")
        say("  While it is applied every 16:9 picture is shown as if it were this 3:2 picture (other movie formats look wrong on the screen).")
        say("  Please report: the screen with De-Squeeze Display Off and at each factor (a photo of something round helps), and the focus frames.")
    if a.what == "playback":
        say("The camera's playback decoder now opens the A7 IV's 7690x4320 channel (the one the A7 IV plays 3840x2560 clips with).")
        say("Please test, in this order, and write down what each does:")
        say("  1. Unplug USB. Press the playback button and open an ordinary clip (16:9, e.g. 4K or HD, recorded without the open-gate state).")
        say("  2. Then ONE open-gate 3840x2560 clip. If it says 'Unable to display': do NOT try again (a retry froze an FX3 before);")
        say("     leave playback and report. If the camera freezes or restarts: pull the battery for 10 seconds.")
        say("  3. If it plays: does it show the whole 3:2 frame, and does it play to the end?")
        say("Then send the newest folders in camera_private. To put it back: playback-putback, or battery out for 10 seconds.")
    elif a.what == "playback-putback":
        say("The playback decoder is stock again (4096x2160).")
    if closing and a.with_u19 and not movie:          # the 3.8K in one session with U19, without the closing read
        say()
        say("!! THE CHECK WAS SKIPPED (no --movie-check): no read in Movie has confirmed that the sensor reads 3968 rows.")
        say(">>> 1. With the cable still in, set Movie (XAVC HS 4K 23.98p, 30M 4:2:0 10 bit for U19). If the camera does not change mode with")
        say("       the cable in: unplug first, then set Movie.")
        say(">>> 2. Unplug the USB cable (if not done yet).  3. Do NOT plug it in again.")
        if "S16" in steps:
            say(">>> 4. Look at the rear screen before recording. ACTIVE: the whole 3:2 picture with THIN black bands above and below (the")
            say("       screen is 4:3). NOT ACTIVE: the stock 16:9 picture with taller bands. A 16:9 layout with a bar at the bottom: open and")
            say("       close MENU once and look again.")
        else:
            say(">>> 4. Without S16 the screen stays 16:9 even when the open gate is active. Record 10 seconds and check the clip on a computer:")
            say("       it must be 3840x2560.")
        say(">>> 5. If it is not active, or you see lines, wrong colours or black parts: BATTERY OUT for 10 seconds (everything back to stock),")
        say("       then run apply --con-u19 --movie-check and send camera_private.")
        say()
        say("Record in XAVC S 4K or XAVC HS 4K at 24p (23.98p). Do not use 30p, 60p, 120p, S&Q or Proxy. DO NOT PLAY CLIPS BACK ON THE CAMERA.")
        say("U19: the menu setting 30M 4:2:0 10 bit of XAVC HS 4K 23.98p records 4:2:2 at about 70 Mbit/s (PROF and XML still say 30M 4:2:0).")
        say("To return to stock: battery out for 10 seconds.")
        return
    if closing:
        if not movie and tutto:                      # the minimal run for the set (no --movie-check)
            say()
            say("!! THE CHECK WAS SKIPPED (no --movie-check): no read in Movie has confirmed the 5.7K state (sensor rows, picture records).")
            say(">>> 1. With the cable still in, set Movie (XAVC HS 4K 23.98p), as this kit says when there is no closing read. If the camera")
            say("       does not change mode with the cable in: unplug first, then set Movie.")
            say(">>> 2. Unplug the USB cable (if not done yet).  3. Do NOT plug it in again.")
            if "S16" in steps:
                say(">>> 4. Look at the rear screen before recording. ACTIVE: the whole 3:2 picture with THIN black bands above and below (the")
                say("       screen is 4:3). NOT ACTIVE: the stock 16:9 picture with taller bands. A 16:9 layout with a bar at the bottom: open and")
                say("       close MENU once and look again.")
            else:
                say(">>> 4. Without S16 the screen stays 16:9 even when the 5.7K is active. Record 10 seconds and check the clip on a computer:")
                say("       it must be 5760x3840.")
            say(">>> 5. If it is not active, or you see lines, wrong colours or black parts: BATTERY OUT for 10 seconds (everything back to stock),")
            say("       then do the run with the check (open_gate_apply_57_tutto.cmd) and send camera_private.")
        elif not movie:
            say(">>> BEFORE you unplug: set %s. Then unplug USB." % MOVIE)
        else:
            movie_session("dump57" if "K5" in steps else "dump")
        say()
        if tutto:                                    # the 5.7K and its steps on top: the record settings they change
            say("Record in XAVC HS 4K 23.98p: 100M -> about 300 Mbps (K19)%s%s. The PROF and XML keep the menu's names." % (
                "; 50M 4:2:%s -> about 150 Mbps (%s)" % ("0" if "Q19" in steps else "2", "Q19" if "Q19" in steps else "R19")
                if any(k in steps for k in ("R19", "Q19")) else "", "; 30M 4:2:0 -> 4:2:2 at about 70 Mbps (T19)" if "T19" in steps else ""))
            say("  A V90 card or CFexpress Type A. SteadyShot Off or Standard. Do not play 5.7K clips back on the camera.")
            say("  Do not use other frame rates, S&Q or Proxy Recording. At the first restart or broken file: battery out, send camera_private.")
            say("To return to stock: battery out for 10 seconds.")
            return
        say("Record in XAVC S 4K at 24p (23.98p), or 25p on a PAL camera. XAVC HS 4K: testers report that its 4:2:2 10-bit settings restart the")
        say("  camera when recording starts (the patch is gone after the restart); 4:2:0 recorded for some. Use XAVC S unless you are testing HS.")
        say("  Power: switching the camera off for more than about ten seconds removes the image processor's part and keeps the encoder's part,")
        say("  which gives a 16:9 picture in a taller file. After any power-off, pull the battery for ten seconds and apply again.")
        say("  30p (and 24.00p on a PAL camera) read the tall window too, but their encoder is not set up: do not record them.")
        say("  Do not use 60p, 120p, S&Q or Proxy Recording.")
        say("If the rear screen first shows a 16:9 layout with a bar at the bottom: open and close MENU once (seen under kit v1).")
        if "B5" not in steps:
            say("A/B test: if the picture fills the frame but its colours are wrong, set a still mode and run open_gate_switch_to_b (the sensor")
            say("  step's variant B: two values differ), record again and report both. If the picture does not fill the frame, B will not help.")
        say("If the camera stops or restarts: do NOT pull the battery yet. Choose a still mode, replug USB and run dump_info, then send camera_private.")
        say("To return to stock: battery out for 10 seconds.")


if __name__ == "__main__":
    main()
