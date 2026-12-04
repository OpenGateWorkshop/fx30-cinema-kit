"""FX30 6.01: this branch's commands of fx30_apply.py on the 3.8K: the cinema bands, the screen marker and the 3.8K chroma step.

  python fx30_apply.py band<c> | band<c>-screen | band<c>-putback | band<c>-screen-putback  [--no-movie-session] [--dry-run | --selftest]
  python fx30_apply.py mark-top | mark-top-putback | mark-bottom | mark-bottom-putback      [--dry-run | --selftest]
  python fx30_apply.py chroma422-70 | chroma422-70-putback                                 [--dry-run | --selftest]

fx30_apply.py hands these commands to main() below; everything else of fx30_apply.py stays as it is. Each step runs in its own USB session
(fx30_run.py <step> --go --writes-memory), one after the other: after each session the camera is a USB drive again by itself.

THE CINEMA BANDS ON THE 3.8K go INSTEAD OF the open gate, never on top of it (c = 166 185 190 200 210 220 235 240 266; the bands are in
windows/tools/fasce/fasce.json, written by windows/tools/fasce/):
  band<c>                 sensor, output and encoder steps (the sensor reads a 5952-wide window of the band's height, the file is 3840 wide
                          at the band's ratio, the MP4 headers say so), then the read-only session in Movie (dump)
  band<c>-screen          the rear screen at the band's ratio and the focus frames inside it: last and alone, after a good clip
  band<c>-putback         every step of the band put back (each says NOTHING TO DO where its side is already stock)
  band<c>-screen-putback  only the screen step put back
  Before a session starts, the band, another band and the open gate are refused from the newest saved check or dump (band_conflict);
  every library checks every byte it relies on again and writes nothing on a camera that is not as it expects. NTSC 23.98p only.
THE SCREEN MARKER (on top of S16): mark-top (H16) puts the 3:2 live view at the top of the rear screen, mark-bottom (G16) at the bottom; the
  focus and tracking frames move with it. It only shows which state was applied in this power-on.
THE 3.8K CHROMA STEP (on top of L19): chroma422-70 (U19) makes XAVC HS 4K 23.98p 30M 4:2:0 record 3840x2560 4:2:2 10-bit at about 70 Mbps;
  chroma422-70-putback (U20) puts it back. fx30_apply.py apply --con-u19 runs U19 in the open gate's own session; putback runs U20 first.
"""
import json
import subprocess
import sys

import fx30_run

A = None                                          # fx30_apply.py, the running module (bind())


def bind(module):
    global A
    A = module


def say(text=""):
    A.say(text)


STEPS = {}
# ------------------------------------------------------------------------------------------- the bands
BANDS = {
    "240": {"label": "2.40", "apply": ("C5", "C16", "C19"), "screen": "D16", "putback": ("D17", "C20", "C17", "C6"), "screen_putback": "D17",
            "launcher": "cinema_band_240", "window": (2480, 838), "file": "3840x1600", "ratio": "2.40:1"},
    "190": {"label": "1.90", "apply": ("X5", "X16", "X19"), "screen": "Y16", "putback": ("Y17", "X20", "X17", "X6"), "screen_putback": "Y17",
            "launcher": "cinema_band_190", "window": (3140, 510), "file": "3840x2032", "ratio": "1.89:1"},
}
for _v in json.loads(fx30_run.FASCE_JSON.read_text(encoding="utf8"))["bands"] if fx30_run.FASCE_JSON.is_file() else []:
    if _v.get("generated") and _v.get("base") == "3.8K":
        _c = _v["code"]
        _want = {"apply": ["F%sS5" % _c, "F%sU16" % _c, "F%sE19" % _c], "screen": "F%sD16" % _c,
                 "putback": ["F%sD17" % _c, "F%sE20" % _c, "F%sU17" % _c, "F%sS6" % _c], "screen_putback": "F%sD17" % _c}
        if _v["steps"] != _want or not all(k in fx30_run.GEN_BAND_STEPS for k in _want["apply"] + _want["putback"]):
            continue                                 # pins refused by fx30_run.py or steps not the band's own: no command
        assert _c not in BANDS and len(_c) == 3 and _v["command"] == "band" + _c, _c
        BANDS[_c] = {"label": _v["label"], "apply": tuple(_v["steps"]["apply"]), "screen": _v["steps"]["screen"],
                     "putback": tuple(_v["steps"]["putback"]), "screen_putback": _v["steps"]["screen_putback"],
                     "launcher": "cinema_band_" + _c, "window": (_v["sensor"]["window"][1], _v["sensor"]["row"]),
                     "file": "%dx%d" % (_v["file"]["width"], _v["file"]["height"]), "ratio": "%.2f:1" % _v["file"]["ratio"],
                     "generated": True, "not_shown": _v["not_shown"][1:]}
for _b, _d in BANDS.items():
    STEPS.update({"band" + _b: _d["apply"], "band%s-screen" % _b: (_d["screen"],), "band%s-putback" % _b: _d["putback"],
                  "band%s-screen-putback" % _b: (_d["screen_putback"],)})
BAND_MAIN = tuple("band" + b for b in BANDS)
BAND_SCREEN = tuple("band%s-screen" % b for b in BANDS)
BAND_APPLY = BAND_MAIN + BAND_SCREEN
BAND_PUTBACK = tuple("band%s-putback" % b for b in BANDS) + tuple("band%s-screen-putback" % b for b in BANDS)
BAND = BAND_APPLY + BAND_PUTBACK
MOVIE_BAND = "Movie (press MODE, choose Movie with the control wheel, press its centre; File Format XAVC S 4K, 24p (23.98p), as before the apply)"


def band_of(what):
    """The band of a band command: its BANDS entry."""
    return BANDS[what[4:7]]


# ------------------------------------------------------------------------------------------- the screen marker and the 3.8K chroma step
STEPS.update({"mark-top": ("H16",), "mark-top-putback": ("H17",), "mark-bottom": ("G16",), "mark-bottom-putback": ("G17",)})
MARK = ("mark-top", "mark-top-putback", "mark-bottom", "mark-bottom-putback")
MARK_FRAME_WORDS = (0xDE78F4, 0xDE7944, 0xDE796C, 0xDE79BC, 0xDE79E4, 0xDE7A34)     # the y words the marker moves (S16's sites)
MARK_LAUNCHER = {"H": "screen_mark_57_putback", "G": "screen_mark_57_150_putback"}
STEPS.update({"chroma422-70": ("U19",), "chroma422-70-putback": ("U20",)})
OG70_APPLY = ("chroma422-70",)
OG70_PUTBACK = ("chroma422-70-putback",)
COMMANDS = BAND + MARK + OG70_APPLY + OG70_PUTBACK
# the commands of fx30_apply.py that write the open gate's steps (or go on top of them): refused on a band camera (band_conflict)
OPEN_GATE_COMMANDS = (("apply", "putback", "switch-to-b", "switch-to-a", "screen", "screen-putback", "playback") + OG70_APPLY + OG70_PUTBACK + MARK
                      + ("square2560", "square2560-putback"))          # T2 (fx30_stretti.py) writes the open gate's sensor and screen
BAND_STEP_NAMES = {k for d in BANDS.values() for c in ("apply", "putback") for k in d[c]} | {d[c] for d in BANDS.values() for c in ("screen", "screen_putback")}
OPEN_GATE_STEP_NAMES = {"L5", "L6", "B5", "B6", "L16", "L17", "L19", "L20", "N19", "S16", "S17", "U19", "U20",
                        "H16", "H17", "G16", "G17", "J5", "J6", "SQ16", "SQ17", "SQ19", "SQ20"}       # the screen marker goes on top of S16: an open-gate step for the bands


# ------------------------------------------------------------------------------------------- what the saved sessions say
def readings():
    """The saved checks and dumps of the 3.8K read-only pair that fetched a result, newest first: (folder, manifest, its s3 facts)."""
    for folder, man in A.sessions():
        res = man.get("results", {})
        f = (res.get("ct6", {}).get("result") or {}).get("s3")
        if res.get("which") in ("check", "dump") and f:
            yield folder, man, f


def newest_reading():
    return next(readings(), None)


def last_facts():
    """The newest saved read-only check or dump that fetched a result: (folder name, its "s3" facts) or None."""
    got = newest_reading()
    return (got[0].name, got[2]) if got else None


def mark_facts(what, f):
    """For mark-top / mark-bottom: what a saved check or dump (its "s3" facts) says against applying the marker, or None. S16 must be on the
    rear screen with no marker (all 30 screen words applied), and the open gate must be the 5.7K one: the 5.7K sensor design og57n_fx30_v1
    is ogsq_fx30_v2 with only the two picture records changed (0xc79440, 0xc79ff8), so the 3.8K check shows them as OTHER with the 5.7K and
    as TARGET with the 3840 open gate. The 150 Mbit/s step is not among the sites the check reads: for mark-bottom it is not checked. The
    library checks every byte it writes or relies on again."""
    st = {s["name"]: s["state"] for s in f.get("coprocessor_sites") or []}
    screen = [st.get("screen%d" % i, "NOT READ") for i in range(30)]
    n = screen.count("TARGET")
    if n != 30:
        return ("it does not show S16 on the rear screen with no marker on (%d of its 30 screen words applied%s)."
                % (n, ", 6 other: a marker looks on already" if n == 24 and screen.count("STOCK") == 0 else ""))
    rec = [st.get("record_left", "NOT READ"), st.get("record_right", "NOT READ")]
    if rec == ["TARGET", "TARGET"]:
        return "it shows the 3840 x 2560 open gate's picture records, not the 5.7K's: the %s mark would say the wrong mode." % (
            "5.7K" if what == "mark-top" else "5.7K + 150M")
    if not all(r.startswith("OTHER") for r in rec):
        return "it does not show the 5.7K's picture records (record_left %s, record_right %s)." % tuple(rec)
    return None


def l19_check():
    """chroma422-70: None if the newest saved check or dump shows the 6.01 software and the encoder step L19 applied, else why not."""
    got = newest_reading()
    if got is None:
        return "There is no saved read-only check of this kit. Run check_readonly (or dump_info) first."
    folder, _, f = got
    if not ("fx30read_v2 " in f.get("header", "") and "ILME-FX30 6.01" in f.get("header", "")) or f.get("identity_differs") or not f.get("identity_same"):
        return "The newest saved read-only check of this kit (%s) does not show the 6.01 software." % folder.name
    lm = f.get("libmpr_sites") or []
    l19 = f.get("avcam_target") == 101 and not f.get("avcam_stock") and not f.get("avcam_other") and len(lm) == 6 and all(ln.endswith("TARGET") for ln in lm)
    if not (f.get("ready") and l19):
        return ("The newest saved read-only check of this kit (%s) does not show the open gate applied with the encoder step L19 (%s; av-cam.bin "
                "sites: %s target of 101; libmpr.so: %d of 6). Run the apply first (open_gate_apply, without --no-meta)."
                % (folder.name, f.get("verdict"), f.get("avcam_target"), sum(ln.endswith("TARGET") for ln in lm)))
    return None


def mark_why(k, f):
    """Why a marker step (H16/H17/G16/G17), S16 or S17 wrote nothing, from the addresses in its refusal lines; None if they say nothing known."""
    refusals = " ".join((f or {}).get("refusal_lines") or [])
    has = lambda a: ("0x%08x" % a) in refusals
    if k in ("H16", "H17", "G16", "G17"):
        if (has(0x1E3048) or has(0x1E304C)) and k[1:] == "17":
            return ("the screen step S16 is not in memory (a stock screen, or another screen step such as the band's), so no marker is either: "
                    "there is nothing to put back. Nothing was written.")
        if has(0x1E3048) or has(0x1E304C):
            return ("the screen step S16 is not in memory (a stock screen, or another screen step such as the band's): the marker goes only on top "
                    "of S16. Nothing was written.")
        if has(0x1E3100 if k[0] == "H" else 0x1E30FC):
            return "the other screen marker is on: put it back first (%s). Nothing was written." % MARK_LAUNCHER["G" if k[0] == "H" else "H"]
        if any(has(a) for a in MARK_FRAME_WORDS):
            return "the focus-frame words are neither S16's nor this marker's. Nothing was written. Cold boot (battery out for 10 seconds) to be sure."
    if k in ("S16", "S17") and any(has(a) for a in MARK_FRAME_WORDS):
        return ("a screen marker may be on (the 3:2 view at the top or at the bottom of the screen): %s wrote nothing. Put the marker back first "
                "(%s or %s), then run this again; or cold boot (battery out for 10 seconds)." % (k, MARK_LAUNCHER["H"], MARK_LAUNCHER["G"]))
    return None


def band_state(folder, man):
    """What a saved check or dump says about the cinema band and the open gate (fx30_fascia.py), read again from the session's own files
    (readcheck_result.txt and the dump's pages). None if they are not there."""
    try:                                             # a reading aid: a folder touched by hand must not stop every command with a traceback
        import fx30_fascia
        if (folder / "readcheck_result.txt").is_file():
            return fx30_fascia.from_folder(folder)
        return ((man.get("results", {}).get("ct6", {}).get("result") or {}).get("s3") or {}).get("band")
    except Exception as e:
        return {"band_present": None, "summary": "not read (%s: %s)" % (type(e).__name__, e)}


def writes_since_reading():
    """The write sessions newer than the newest saved check or dump: [(folder name, step, outcome)]. A session that may have written counts
    (DONE, NOT DONE, UNDO INCOMPLETE, or no result at all); one that says NOTHING WRITTEN or NOTHING TO DO does not."""
    out = []
    for folder, man in A.sessions():
        res = man.get("results", {})
        which = res.get("which")
        f = (res.get("ct6", {}).get("result") or {}).get("s3")
        if which in ("check", "dump") and f:
            break
        if which in fx30_run.WRITE_STEPS:
            outcome = (f or {}).get("outcome")
            if outcome not in ("NOTHING WRITTEN", "NOTHING TO DO"):
                out.append((folder.name, which, outcome or "no result"))
        elif which == "one_session":                 # fx30_apply.py's runs in one USB session: each write step that may have written
            for e in (res.get("one_session") or {}).get("steps") or []:
                if e.get("step") in fx30_run.WRITE_STEPS and e.get("text") not in ("NOTHING WRITTEN", "NOTHING TO DO"):
                    out.append((folder.name, e.get("step"), e.get("text") or "no result"))
    return out


def last_check():
    """The newest saved read-only check or dump of the 3.8K pair that fetched a result: (folder name, ready?) or None."""
    got = newest_reading()
    if got is None:
        return None
    f = got[2]
    current = "fx30read_v2 " in f.get("header", "") and "ILME-FX30 6.01" in f.get("header", "")
    return got[0].name, current and bool(f.get("ready")) and not f.get("identity_differs")


def band_conflict(what):
    """None if the newest saved check or dump allows the command as far as the bands and the open gate go, else why not. The libraries check
    every byte again (on an open-gate camera the band's write nothing, and the other way round); this keeps a run from starting at all."""
    if what in BAND:                                 # this band's own steps may follow one another; the open gate's or another band's not
        bd = band_of(what)
        own = set(bd["apply"] + bd["putback"]) | {bd["screen"], bd["screen_putback"]}
        alien = [x for x in writes_since_reading() if x[1] in (BAND_STEP_NAMES | OPEN_GATE_STEP_NAMES) - own]
    elif what in OPEN_GATE_COMMANDS:
        alien = [x for x in writes_since_reading() if x[1] in BAND_STEP_NAMES]
    else:
        return None
    if alien:
        return ("A write session newer than the newest saved read-only check may have changed what it says (%s). Run check_readonly (or dump_info) "
                "first." % ", ".join("%s %s: %s" % x for x in alien[:3]))
    got = newest_reading()
    if got is None:
        if what in BAND_APPLY:
            return "There is no saved read-only check of this kit. Run check_readonly (or dump_info) first."
        return None                                  # a put back or an open-gate command without a saved check: the libraries decide
    folder, man, f = got
    if what in BAND_MAIN:                             # the bands are built for NTSC 23.98p only
        recs = f.get("stored_records") or {}
        if not recs or any("PAL" in str(v) for v in recs.values()):
            return ("The newest saved read-only check of this kit (%s) does not show the five stored records in their NTSC timing (%s). The "
                    "cinema bands are for an NTSC camera at 23.98p." % (folder.name, recs))
    b = band_state(folder, man) or {}
    if b.get("band_present") is None:                # unreadable: the band's commands do not start; the open gate's go on
        return ("The newest saved read-only check of this kit (%s) could not be read for the cinema band (%s). Run check_readonly again."
                % (folder.name, b.get("summary", "no band facts")) if what in BAND else None)
    present = [d for d in BANDS.values() if d["label"] in (b.get("bands") or [])]
    if what in OPEN_GATE_COMMANDS and b["band_present"]:
        return ("The newest saved read-only check of this kit (%s) shows the cinema band (%s). The open gate's steps go INSTEAD OF the band, never "
                "on top of it: run %s (or pull the battery for 10 seconds), then check_readonly."
                % (folder.name, b["summary"], " or ".join(d["launcher"] + "_putback" for d in present) or "the band's putback"))
    if what in BAND and b["open_gate_present"]:
        return ("The newest saved read-only check of this kit (%s) shows the open gate (%s). The band goes INSTEAD OF the open gate: run "
                "open_gate_putback (or pull the battery for 10 seconds), then check_readonly." % (folder.name, b["summary"]))
    if what in BAND_APPLY and b.get("band_ambiguous"):
        return ("The newest saved read-only check of this kit (%s) shows a cinema band but not which one (%s: %s). Run dump_info (it reads the "
                "stored records), or that band's putback, or pull the battery for 10 seconds." % (folder.name, b["summary"], ", ".join(b["bands_maybe"])))
    if what in BAND:
        mine = band_of(what)
        other = [d for d in present if d is not mine]
        if other:
            return ("The newest saved read-only check of this kit (%s) shows another cinema band (%s). One band at a time: run %s_putback (or pull "
                    "the battery for 10 seconds), then check_readonly." % (folder.name, b["summary"], other[0]["launcher"]))
    if what in BAND_SCREEN and not (b.get("band_complete") and b.get("bands") == [band_of(what)["label"]] and b["parts"].get("screen") == "stock"):
        return ("The newest saved read-only check of this kit (%s) does not show the band's sensor, output and encoder applied with the screen "
                "stock (%s). %s goes after %s, in the same power-on." % (folder.name, b["summary"], what, what[:7]))
    return None


NOTES = {("H16", "NOTHING TO DO"): "H16: the 5.7K mark (view at the top) was already on.",
         ("G16", "NOTHING TO DO"): "G16: the 5.7K + 150M mark (view at the bottom) was already on.",
         ("H17", "NOTHING TO DO"): "H17: the 5.7K mark was not on (S16's centred view).",
         ("G17", "NOTHING TO DO"): "G17: the 5.7K + 150M mark was not on (S16's centred view).",
         ("U20", "DONE"): "U20: the 3.8K chroma step U19 was in memory; 30M 4:2:0 records 4:2:0 at 33 Mbps again.",
         ("U20", "NOTHING TO DO"): "U20: the 30M 4:2:0 setting was already as in the file (U19 not in memory)."}


def judge(what, k, f):
    """After step k of the command `what` has fetched its result (facts f["s3"] of fx30_run.write_result): ("go", note) or ("stop", why)."""
    outcome = (f or {}).get("outcome")
    if outcome == "NOTHING WRITTEN" and mark_why(k, f):
        return "stop", mark_why(k, f)
    if not f or not f.get("ok"):
        return "stop", "outcome " + str(outcome)
    return "go", NOTES.get((k, outcome), "")


def run_step(k):
    """One step in its own USB session (fx30_run.py); returns (return code, which, facts)."""
    cmd = [sys.executable, "-I", "-B", str(A.RUNNER), k, "--go", "--writes-memory", "--firmware-shown", A.FIRMWARE]
    clear = A.last_result_sha()
    if clear:
        cmd += ["--clear-result", clear]
    rc = subprocess.run(cmd).returncode
    which, f = A.step_outcome()
    return rc, which, f


def movie_session(band):
    """The closing read-only session of a band, taken in movie mode. Returns the dump's facts (s3), or None if it did not finish."""
    say()
    say("=" * 78)
    say("One more session, and it only READS: it records what the camera holds after the apply, for the report.")
    say(">>> 1. Unplug the USB cable.")
    say(">>> 2. Set %s." % MOVIE_BAND)
    say("       Look at the rear screen for five seconds and remember it: the whole %s band's picture, or anything odd (lines, colours, black parts)?"
        % band["label"])
    say(">>> 3. Plug the USB cable in again, still in Movie.")
    say(">>> Do NOT switch the camera off.")
    say("Waiting for the unplug and the replug (Ctrl+C to stop; the steps stay applied either way) ...")
    if not A.wait_for_replug():
        say("The camera did not come back as a USB drive. The steps are applied all the same.")
        return None
    cmd = [sys.executable, "-I", "-B", str(A.RUNNER), "dump", "--go", "--firmware-shown", A.FIRMWARE]
    clear = A.last_result_sha()
    if clear:
        cmd += ["--clear-result", clear]
    rc = subprocess.run(cmd).returncode
    which, f = A.step_outcome()
    say()
    if rc or which != "dump" or not f:
        say("The read-only session did not finish. The steps are applied all the same.")
        return None
    decoded = f.get("decoded") or {}
    w = (decoded.get("design_mode_windows") or {}).get("0x8c0")
    if w:
        say("The 4K 24p mode's stored record describes a %d-row window from sensor row %d (%s; stock 3348 rows from row 406)." % (w["window"][0], w["window"][1], w["state"]))
    sn, sv = decoded.get("sensor_window"), decoded.get("sensor_vs_record") or {}
    if sn:
        say("The SENSOR is programmed for %d rows from row %d (%s)." % (sn["rows"], sn["window_row"], sn["state"]))
        if sv.get("agree") is True:
            say("Sensor and stored records AGREE.")
        elif sv.get("agree") is False:
            say("!! SENSOR AND STORED RECORDS DO NOT AGREE (sensor %s, records %s: %s)." % (sv["sensor"], sv["record"], sv["order"]))
            say("!! The picture will not fill the frame. Please send this folder; do not spend time on test recordings.")
        else:
            say("They were not compared: %s. Was the camera in Movie when you plugged it in? If not, run dump_info once more in Movie." % sv.get("why", "the pages were not read"))
    b = f.get("band") or {}
    say("The cinema band (read by fx30_fascia.py): %s; sensor %s, output %s, encoder %s, screen %s." % (
        b.get("summary", "not read"), *((b.get("parts") or {}).get(p, "?") for p in ("sensor", "output", "encoder", "screen"))))
    if w:
        say("  The band's window is %d rows from sensor row %d: the 4K 24p mode's record says %d rows from row %d."
            % (band["window"][0], band["window"][1], w["window"][0], w["window"][1]))
    panel = (decoded.get("display") or {}).get("panel_types")
    if panel:
        say("The rear panel reports type %d (%s)." % (panel["rear_0x16295d4"], panel["rear_aspect"]))
    say(">>> Unplug USB now.")
    return f


def band_ok_to_record(what, f, left_out=False):
    """After a band's apply (or its screen step): None if the closing dump says the band is in memory as intended (every part, and the sensor
    and the stored records agree), else why not to record."""
    if not f:
        return "the closing read-only session was left out (--no-movie-session)" if left_out else "the closing read-only session did not finish"
    bd = band_of(what)
    want = "band %s applied (sensor, output, encoder%s)" % (bd["label"], ", screen" if what in BAND_SCREEN else "; screen stock")
    got = (f.get("band") or {}).get("summary")
    if got != want:
        return "the dump says %s, not %s" % (got, want)
    agree = ((f.get("decoded") or {}).get("sensor_vs_record") or {}).get("agree")
    if agree is not True:
        return "the dump does not show the sensor and the stored records agreeing (%s)" % {False: "they DISAGREE", None: "not compared"}[agree]
    return None


# ------------------------------------------------------------------------------------------- the one-session 3.8K apply (apply --con-u19)
STATO_MISTO = "MIXED STATE found and completed"


def say_mixed_state(rec):
    """Some steps DONE and others NOTHING TO DO in one session: the camera held part of the state (for example after the power switch with
    the battery in: the coprocessor is stock again, the encoder still changed). This run put back the rest."""
    steps = rec.get("steps") or []
    done = [e.get("step") for e in steps if e.get("text") == "DONE"]
    already = [e.get("step") for e in steps if e.get("text") == "NOTHING TO DO"]
    if not (done and already):
        return False
    say()
    say("%s: %s were already in memory (NOTHING TO DO), %s were written now (DONE)." % (STATO_MISTO, ", ".join(already), ", ".join(done)))
    say("  This happens after the power switch with the battery in: the coprocessor returns to stock (sensor, records, output, screen),")
    say("  the encoder stays changed. This run put everything back in place. The power switch does NOT return to stock: only the battery out.")
    return True


# ------------------------------------------------------------------------------------------- main
def main(a, steps):
    """One of COMMANDS, from fx30_apply.main (the arguments already parsed)."""
    what = a.what
    if a.no_screen or a.no_meta or a.variant_b or a.k57 or a.q420 or a.with150 or a.with422 or a.with_u19 or a.replug or a.movie_check:
        raise SystemExit("%s takes only --dry-run, --selftest and --no-movie-session. Nothing was sent." % what)
    applying = what in BAND_APPLY or what in OG70_APPLY or what in ("mark-top", "mark-bottom")
    closing = what in BAND_APPLY
    for k in steps:                                  # every library must be the pinned one before anything starts
        name, sha, _ = fx30_run.WRITE_STEPS[k]
        p = fx30_run.S3 / name
        if not p.is_file() or A.c.sha256(p.read_bytes()) != sha:
            raise SystemExit("%s is missing or is not the pinned build. Nothing was sent." % name)
    say("FX30 6.01, %s: %d steps, one USB session each" % (what, len(steps)))
    for n, k in enumerate(steps, 1):
        say("  %d. %s  %s  (library %s...)" % (n, k, fx30_run.WRITE_STEPS[k][2], fx30_run.WRITE_STEPS[k][1][:16]))
    if closing and not a.no_movie_session:
        say("  then one read-only session (dump) in Movie: it records the state for the report. Nothing is written in it.")
    if a.dry_run or a.selftest:
        mode = "--selftest" if a.selftest else "--dry-run"
        for k in steps:
            say()
            say("--- %s, %s:" % (k, "its self-test on the simulated camera" if a.selftest else "what the session would send"))
            r = subprocess.run([sys.executable, "-I", "-B", str(A.RUNNER), k, mode], capture_output=True, text=True, encoding="utf8", errors="replace")
            out = (r.stdout.rstrip() or r.stderr.rstrip()).splitlines()
            say("\n".join(out[-4:] if a.selftest else out))
            if r.returncode or (a.selftest and not any("all checks passed" in x for x in out)):
                raise SystemExit("STOP: %s's %s failed:\n%s" % (k, mode, (r.stderr or r.stdout)[-1200:]))
        say()
        say("Self-test only: nothing was sent to any device." if a.selftest else "Dry run only: nothing was sent to any device.")
        return
    import fx30_stretti                              # T2 in memory: only its own put back (fx30_stretti.py)
    fx30_stretti.bind(A)
    fx30_stretti.guard(what)
    why = band_conflict(what)                        # bands and open gate exclude each other
    if why:
        raise SystemExit(why + " Nothing was sent.")
    if what in BAND_PUTBACK or what in BAND_SCREEN or what in MARK:
        ident = A.last_identity()
        if ident is None or not ident[1]:
            raise SystemExit("The newest saved read-only check of this kit %s. Run check_readonly first: its identity lines must all say SAME. "
                             "Nothing was sent." % ("does not exist" if ident is None else "(%s) does not show the 6.01 software" % ident[0]))
        if what in ("mark-top", "mark-bottom"):
            name, f = last_facts() or ("none", {})
            why = mark_facts(what, f)
            if why:
                raise SystemExit("The newest saved read-only check of this kit (%s): %s Apply the 5.7K first (with S16), then run "
                                 "check_readonly, then this again. Nothing was sent." % (name, why))
            say("The newest saved check (%s) shows S16 and the 5.7K's picture records%s. It must be from this power-on, after the 5.7K "
                "apply." % (name, "" if what == "mark-top" else " (the 150 Mbit/s step is not among what it reads: not checked)"))
    elif what in OG70_APPLY:
        why = l19_check()
        if why:
            raise SystemExit(why + " Nothing was sent.")
    elif what in OG70_PUTBACK:
        ident = A.last_identity()
        if ident is None or not ident[1]:
            raise SystemExit("The newest saved read-only check of this kit %s. Run check_readonly first: its identity lines must all say SAME. "
                             "Nothing was sent." % ("does not exist" if ident is None else "(%s) does not show the 6.01 software" % ident[0]))
    else:                                            # a band's apply
        chk = last_check()
        if chk is None or not chk[1]:
            raise SystemExit("The newest saved read-only check of this kit %s. Run check_readonly first and get VERDICT READY. Nothing was sent."
                             % ("does not exist" if chk is None else "(%s) does not say READY" % chk[0]))
    say()
    say("This WRITES into the running camera's memory (not its firmware, not its settings).")
    if what in BAND:
        bd = band_of(what)
        say("The cinema band %s goes INSTEAD OF the open gate. Each library checks every byte it relies on and writes nothing if one is not as" % bd["label"])
        say("  expected; every write is read back, and a failed step puts back what it wrote.")
        if what in BAND_MAIN:
            say("  The sensor reads a 5952x%d window from row %d and the file is %s at 23.98p." % (bd["window"][0], bd["window"][1], bd["file"]))
            if bd.get("not_shown"):
                say("  What only the camera can tell:")
                for x in bd["not_shown"]:
                    say("  - " + x)
            say("  At the FIRST odd sign (lines, colours, black parts, a stop, an error, a restart): do not try again, battery out for 10 seconds.")
        elif what in BAND_SCREEN:
            say("  %s shows the band at %s on the rear screen and moves the focus frames into it. Run it LAST and ALONE, after %s has given"
                % (bd["screen"], bd["ratio"], what[:7]))
            say("  a good clip: if the focus frames go missing, %s is the suspect (%s-putback takes it out)." % (bd["screen"], what))
        else:
            say("  It puts back only what the band wrote; each step says NOTHING TO DO where its side is already stock.")
    elif what in MARK:
        say("The screen marker uses the screen step's code (S16/S17) and changes 7 words on top of S16: one instruction of the live view's")
        say("  layout and the 6 focus/tracking frame entries that go with it. The library checks S16's 30 words and the code around the")
        say("  instruction first, and writes nothing if one is not as expected.")
        if what in ("mark-top", "mark-bottom"):
            say("  After it the 3:2 picture sits at the %s of the rear screen with one black band %s it, instead of S16's thin bands above and below."
                % (("TOP", "below") if what == "mark-top" else ("BOTTOM", "above")))
            say("  It only says which mode the kit applied in this power-on (%s); it does not read the sensor or the encoder."
                % ("5.7K" if what == "mark-top" else "5.7K with the 150 Mbit/s step"))
    else:
        say("The 3.8K chroma step changes 28 bytes of av-cam.bin: in the descriptor and the profile row of XAVC HS 4K 23.98p 30M 4:2:0 10 bit,")
        say("  the four sampling bytes (as the 4:2:2 entries have them) and the bit rate (Sony's own 70 Mbps 4:2:2 entry). The setting keeps its")
        say("  name, class and key. Its library first checks that L19 is applied (all its sites), and the whole profile row and descriptor; if")
        say("  anything is not as expected it writes nothing.")
        if what in OG70_APPLY:
            say("  If the camera does not feed the encoder 4:2:2 pictures for this setting, expect wrong colours, a refused recording or a restart:")
            say("  a battery pull clears it. The PROF, XML and remaining-time display keep saying 30M 4:2:0. 70 Mbps: any U3 card.")
    say("A cold boot (battery out for 10 seconds) returns the camera to stock. KEEP THE CAMERA SWITCHED ON from now until the script says it is finished.")
    if what in BAND_MAIN:
        say("Before you go on: an NTSC camera with File Format already set to XAVC S 4K at 24p (23.98p), %s, a charged battery," % A.STILL)
        say("and a camera that was cold booted and has not been in Movie or S&Q since (battery out for 10 seconds, then switch on in a still mode).")
        say("The bands are for an NTSC camera at 23.98p (the script refuses a PAL one).")
    elif what in BAND_SCREEN:
        say("Before you go on: a charged battery, %s, and the band applied in this power-on (%s, then its read-only session)." % (A.STILL, what[:7]))
        say("Only if the camera has stayed switched on since that read-only session: after a cold boot the band is gone, and the screen step")
        say("  alone would show a stock picture squeezed to the band's shape. If it was switched off: run check_readonly first.")
    elif what in OG70_APPLY + OG70_PUTBACK:
        say("Before you go on: a charged battery, %s, the open-gate apply done in this power-on, and the camera not recording." % A.STILL)
    else:
        say("Before you go on: a charged battery, and %s." % A.STILL)
    if input("Firmware version in the camera's menu: ").strip() != A.FIRMWARE:
        raise SystemExit("Not %s. Nothing was sent." % A.FIRMWARE)
    if input("Type YES to write to the camera's memory: ").strip() != "YES":
        raise SystemExit("Not confirmed. Nothing was sent.")
    wrote = []                                       # the steps of this run that said DONE (for the message if a later one stops)
    for n, k in enumerate(steps, 1):
        if not A.wait_for_drive(n == 1):
            raise SystemExit("The camera did not show up as a USB drive. Stopped before step %d (%s)." % (n, k))
        say()
        say("=" * 78)
        say("Step %d of %d: %s, %s" % (n, len(steps), k, fx30_run.WRITE_STEPS[k][2]))
        rc, which, f = run_step(k)
        action, info = ("stop", "the session did not finish") if rc or which != k or not f else judge(what, k, f)
        if action == "stop":
            say()
            say("STOPPED at step %d (%s): %s" % (n, k, info))
            if not wrote and f and f.get("outcome") == "NOTHING WRITTEN":
                say("Nothing was written in this run%s. A cold boot (battery out for 10 seconds) returns the camera to stock."
                    % (" (the steps before it wrote nothing either)" if n > 1 else ""))
            elif not wrote:
                say("No step before it wrote anything. To be sure of the camera's state: cold boot it (battery out for 10 seconds).")
            else:
                say("Steps before it are %s. To be sure of the camera's state: cold boot it (battery out for 10 seconds)."
                    % ("applied" if applying else "put back"))
                say("(The steps of this run that wrote: %s.)" % ", ".join(wrote))
            say("Please send the newest folders in camera_private.")
            raise SystemExit(1)
        if f and f.get("outcome") == "DONE":
            wrote.append(k)
        if info:
            say(info)
    say()
    say("All %d steps passed (%s)." % (len(steps), what))
    if what in ("mark-top", "mark-bottom"):
        top = what == "mark-top"
        say("The %s mark is in memory. Unplug USB and set %s." % ("5.7K" if top else "5.7K + 150M", A.MOVIE))
        say("  The 3:2 picture should now sit at the %s of the rear screen, with one black band (about 1/9 of the height) %s it."
            % (("TOP", "below") if top else ("BOTTOM", "above")))
        say("  If the picture is still centred, or anything is odd: battery out for 10 seconds.")
        say("  To take the mark off: %s (S16's centred view again), or battery out. While it is on, open_gate_putback stops at S17"
            % MARK_LAUNCHER[STEPS[what][0][0]])
        say("  without writing anything and says to put the mark back first.")
    elif what in ("mark-top-putback", "mark-bottom-putback"):
        say("The screen mark is put back: in Movie the 3:2 picture is centred again (S16). The other steps stay as they were.")
    elif what in OG70_APPLY:
        say("THE 3.8K CHROMA STEP U19 IS IN MEMORY.")
        say("  Unplug USB. Set Movie, File Format XAVC HS 4K, 24p (23.98p), record setting 30M 4:2:0 10 bit: it records HEVC Main 4:2:2 10")
        say("  (RExt), 3840x2560, level 5.0 high tier, at about 70 Mbps. If the camera refuses the recording, stops, restarts, or the colours are")
        say("  wrong: set a still mode, replug USB and run dump_info, then send camera_private. To put it back: open_gate_og70m_putback (or")
        say("  open_gate_putback, which runs U20 first), or the battery.")
    elif what in OG70_PUTBACK:
        say("The 3.8K chroma step is put back; the open-gate steps stay as they were. Battery out for 10 seconds returns everything to stock.")
    elif what in BAND_PUTBACK and not what.endswith("-screen-putback"):
        say("The cinema band is put back (the steps that said NOTHING TO DO found their side stock). Run check_readonly before anything else:")
        say("  it should say VERDICT READY. Battery out for 10 seconds returns everything to stock as well.")
    elif what in BAND_PUTBACK:
        say("The band's screen step is put back; the rear screen shows a 16:9 picture again. The rest of the band stays applied.")
    if not closing:
        return
    dumped = None
    if a.no_movie_session:
        say(">>> BEFORE you unplug: set %s. Then unplug USB." % MOVIE_BAND)
    else:
        dumped = movie_session(band_of(what))
    say()
    bd = band_of(what)
    why = band_ok_to_record(what, dumped, left_out=a.no_movie_session)
    if why:                                          # no test recording on a state the dump does not confirm
        say("!! DO NOT RECORD YET: %s." % why)
        if dumped:
            say("!! Pull the battery for 10 seconds (that returns the camera to stock) and send the newest folders in camera_private.")
        else:
            say("!! Set %s, plug USB in and run dump_info. Record only if it says the band %s is applied and that the" % (MOVIE_BAND, bd["label"]))
            say("!! sensor and the stored records AGREE; otherwise pull the battery for 10 seconds and send camera_private.")
        return
    say("The cinema band %s is in memory%s. Record in XAVC S 4K or XAVC HS 4K at 23.98p." % (bd["label"], " with its screen step" if what in BAND_SCREEN else ""))
    say("  Do not change File Format or frame rate while it is applied (other rates are not set up), do not use S&Q or Proxy Recording,")
    say("  and DO NOT PLAY CLIPS BACK ON THE CAMERA. At the FIRST odd sign: battery out for 10 seconds.")
    if what in BAND_MAIN:
        say("  The rear screen still shows a 16:9 layout (the picture squeezed into it): %s-screen, later and alone, shows it at %s."
            % (what, bd["ratio"]))
    say("To return to stock: %s_putback, or battery out for 10 seconds. Not open_gate_putback: it does not put back the band." % bd["launcher"])
