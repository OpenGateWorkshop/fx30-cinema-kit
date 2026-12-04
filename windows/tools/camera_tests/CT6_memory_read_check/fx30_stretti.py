"""FX30 6.01: T2, a 1:1 file at 2560x2560 on the 3.8K base. Two commands of fx30_apply.py:

  python fx30_apply.py square2560          [--no-movie-session] [--dry-run | --selftest]
  python fx30_apply.py square2560-putback  [--dry-run | --selftest]

square2560 = L5 (the open gate's sensor side), SQ16 (the output size 2560x2560, instead of L16), SQ19 (the encoder and the MP4 headers at
2560x2560, instead of L19: 146 av-cam.bin sites, 13 libmpr.so sites), S16 (the open gate's screen) and J5 (the horizontal ratio 3/2 in the
five 4K stored records: the second stage takes the centre of the 3:2 picture), each in its own USB session, then the read-only session in
Movie. square2560-putback = J6, S17, SQ20, SQ17, L6: everything back to stock (or battery out for 10 seconds). Not run on a camera yet.

While a saved session says SQ16 or SQ19 may be in memory (t2_pending), every command of fx30_apply.py that writes is refused except
square2560-putback (guard(), called by fx30_apply.py and fx30_cinema.py): the open gate's put back would stop at L20 or L17, which refuse on
T2's bytes, and an apply needs a READY check that T2 keeps from saying READY anyway.
"""
import re
import subprocess
import sys
from pathlib import Path

import fx30_run

A = None                                          # fx30_apply.py, the running module (bind())


def bind(module):
    global A
    A = module


def say(text=""):
    A.say(text)


STEPS = {"square2560": ("L5", "SQ16", "SQ19", "S16", "J5"), "square2560-putback": ("J6", "S17", "SQ20", "SQ17", "L6")}
COMMANDS = tuple(STEPS)
T2_APPLY_STEPS = {"SQ16": "SQ17", "SQ19": "SQ20"}  # T2's own steps and their put backs
MOVIE_T2 = "Movie, File Format XAVC HS 4K, 24p (23.98p), as before the apply (if it is already in Movie: change nothing)"
NOTES = {("J5", "DONE"): "J5: the five 4K stored records now say horizontal ratio 3/2 (+0x4 +0x5); the camera reads them when it enters Movie.",
         ("J5", "NOTHING TO DO"): "J5: the five 4K stored records already said horizontal ratio 3/2.",
         ("J6", "DONE"): "J6: the five 4K stored records say horizontal ratio 1/1 again.",
         ("J6", "NOTHING TO DO"): "J6: the horizontal ratio was already 1/1 (J5 not in memory).",
         ("SQ16", "DONE"): "SQ16: the output size of the 4K class is now 2560x2560.",
         ("SQ16", "NOTHING TO DO"): "SQ16: the output size was already 2560x2560.",
         ("SQ17", "DONE"): "SQ17: T2's output size was in memory; it is 3840x2160 again.",
         ("SQ17", "NOTHING TO DO"): "SQ17: the output size was already 3840x2160 (SQ16 not in memory).",
         ("SQ19", "DONE"): "SQ19: the encoder and the MP4 headers now say 2560x2560 (XAVC HS 4K and XAVC S 4K, 23.98p and 25p).",
         ("SQ19", "NOTHING TO DO"): "SQ19: the encoder sites already said 2560x2560.",
         ("SQ20", "DONE"): "SQ20: T2's encoder sites were in memory; they are as in the files again.",
         ("SQ20", "NOTHING TO DO"): "SQ20: the encoder sites were already as in the files (SQ19 not in memory)."}


def t2_pending():
    """(True or False, why): may T2's output or encoder step (SQ16, SQ19) be in the camera's memory? From the saved sessions of this kit,
    newest first: a check or dump that says VERDICT READY decides no (T2's output word and encoder sites are neither stock nor the open
    gate's, so while either is in memory the check cannot say READY); newer than it, an SQ16 or SQ19 that may have written (anything but
    NOTHING WRITTEN) means yes, unless its put back (SQ17, SQ20) said DONE or NOTHING TO DO after it. No such session: no. A cold boot is
    not seen: after one, the check_readonly every apply needs says READY."""
    back = set()
    for folder, man in A.sessions():
        res = man.get("results", {})
        which = res.get("which")
        f = (res.get("ct6", {}).get("result") or {}).get("s3")
        if which in T2_APPLY_STEPS.values():
            if (f or {}).get("outcome") in ("DONE", "NOTHING TO DO"):
                back.add(which)
            continue
        if which in T2_APPLY_STEPS:
            outcome = (f or {}).get("outcome")
            if outcome != "NOTHING WRITTEN" and T2_APPLY_STEPS[which] not in back:
                return True, "%s: %s %s" % (folder.name, which, outcome or "no result")
            continue
        if which in ("check", "dump") and f and f.get("ready"):
            return False, "%s: VERDICT READY" % folder.name
    return False, "no saved session of this kit shows SQ16 or SQ19"


def blocks(what):
    """With T2 possibly in memory: is `what` refused? Every command that writes, except square2560-putback."""
    return what != "square2560-putback" and what not in getattr(A, "READ_ONLY", ())


def guard(what):
    """Refuse `what` (SystemExit, nothing sent) while T2 may be in memory. fx30_apply.py and fx30_cinema.py call it before a session starts."""
    pending, why = t2_pending()
    if pending and blocks(what):
        raise SystemExit("T2 (SQ16 or SQ19, the 2560x2560 output and encoder) may be in the camera's memory (%s). Run square2560-putback "
                         "(stretti_t2_putback) first, or pull the battery for 10 seconds; then check_readonly. Nothing was sent." % why)


def record_ratios(folder):
    """{mode: (+0x4, +0x5)} of the five 4K stored records, from a saved check or dump (its readcheck_result.txt prints each record whole:
    "other stored_record_<mode> <hex>"), or None if the five are not all there."""
    try:
        text = (Path(folder) / "readcheck_result.txt").read_bytes().decode("utf8", "replace")
    except OSError:
        return None
    recs = dict(re.findall(r"^other stored_record_(0x[0-9a-f]+) ([0-9a-f]+)", text, re.M))
    modes = ("0x820", "0x880", "0x890", "0x8c0", "0x8d0")
    if not all(m in recs and len(recs[m]) >= 12 for m in modes):
        return None
    return {m: (int(recs[m][8:10], 16), int(recs[m][10:12], 16)) for m in modes}


def ratio_verdict(dumped, ratios, left_out=False):
    """After square2560: ("kept", why), ("rewritten", why) or ("unknown", why) from the closing dump's facts (s3, None if it did not run)
    and record_ratios of its folder. Only "kept" lets the test clip be recorded."""
    if not dumped:
        return "unknown", ("the closing read-only session was left out (--no-movie-session)" if left_out else
                           "the closing read-only session did not finish")
    if ratios is None:
        return "unknown", "the closing dump does not show the five 4K stored records"
    agree = ((dumped.get("decoded") or {}).get("sensor_vs_record") or {}).get("agree")
    if agree is False:
        return "unknown", "the closing dump says the sensor and the stored records DO NOT AGREE"
    said = ", ".join("%s %d/%d" % (m, v[0], v[1]) for m, v in sorted(ratios.items()))
    if all(v == (3, 2) for v in ratios.values()):
        return "kept", said
    if all(v == (1, 1) for v in ratios.values()):
        return "rewritten", said
    return "unknown", "the five stored records do not say the same ratio (%s)" % said


def judge(what, k, f, t2_was_pending=False):
    """After step k has fetched its result (facts f["s3"]): ("go", note) or ("stop", why)."""
    outcome = (f or {}).get("outcome")
    if what == "square2560-putback" and k == "J6" and outcome == "NOTHING WRITTEN":
        refusals = f.get("refusal_lines") or []
        if refusals and all("the open gate (" in ln and ") is not applied" in ln for ln in refusals):
            if t2_was_pending:
                return "stop", ("J6 wrote nothing: it does not find the open gate's sensor step, but the saved sessions say T2 may be in memory. "
                                "The camera is not in the state this kit expects. NOTHING WAS WRITTEN by this put back. For safety: battery "
                                "out for 10 seconds (that returns everything to stock), then check_readonly.")
            return "go", "J6 wrote nothing: the open gate's sensor step is not in memory, so J5 is not either."
        return "stop", ("J6 could not tell whether J5 (the horizontal ratio 3/2) is in memory (%s). NOTHING WAS WRITTEN by this put back. "
                        "Return to stock with a cold boot (battery out for 10 seconds)." % ("; ".join(ln.strip() for ln in refusals[:2]) or "no reason given"))
    if not f or not f.get("ok"):
        return "stop", "outcome " + str(outcome)
    return "go", NOTES.get((k, outcome), "")


def movie_session():
    """The closing read-only session of square2560, taken in movie mode. Returns the dump's facts (s3), or None if it did not finish."""
    say()
    say("=" * 78)
    say("One more session, and it only READS: it records what the camera holds after the apply, for the report.")
    say(">>> 1. Unplug the USB cable.")
    say(">>> 2. Set %s." % MOVIE_T2)
    say("       Look at the rear screen for five seconds and remember it: what does it show (the whole 3:2 view, a square, bands at the sides),")
    say("       and anything odd (lines, colours, black parts)?")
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
    sv = (f.get("decoded") or {}).get("sensor_vs_record") or {}
    if sv.get("agree") is False:
        say("!! SENSOR AND STORED RECORDS DO NOT AGREE (sensor %s, records %s: %s)." % (sv.get("sensor"), sv.get("record"), sv.get("order")))
    say(">>> Unplug USB now.")
    return f


def report(dumped, left_out=False):
    """The end of square2560: record the test clip only when the camera kept the horizontal ratio 3/2 (J5) in Movie: without it nothing cuts
    the sides, and a 2560-wide file would get a squeezed picture."""
    import fx30_cinema
    fx30_cinema.bind(A)
    got = fx30_cinema.newest_reading() if dumped else None
    verdict, why = ratio_verdict(dumped, record_ratios(got[0]) if got else None, left_out)
    if verdict == "unknown":
        say("!! DO NOT RECORD: the ratio the camera holds in Movie is not known (%s)." % why)
        say("!! Either set Movie, plug USB in and run dump_info, then send camera_private (the ratio is read from it on the PC), or pull")
        say("!! the battery for 10 seconds (that returns everything to stock), then check_readonly.")
        return
    if verdict == "rewritten":
        say("!! The dump in Movie says horizontal ratio %s: the camera rewrote the records when it entered Movie, so nothing cuts the" % why)
        say("!! sides. Do not record. Battery out for 10 seconds, then check_readonly, and send camera_private.")
        return
    say("T2 is in memory and the dump in Movie says horizontal ratio 3/2 in the five 4K stored records (the camera kept it).")
    say("Record ONE clip of 10 seconds in XAVC HS 4K 23.98p of something ROUND filling the middle of the frame (a plate, a clock, a circle")
    say("  drawn on paper). Look at the rear screen while recording and remember what it shows. If the recording does not start, stops by")
    say("  itself, or the camera freezes or restarts: battery out for 10 seconds, and report it.")
    say("  On the PC: the file should be 2560x2560 with square pixels (SAR 1:1); the circle ROUND; no black bands, lines or wrong colours.")
    say("  DO NOT PLAY CLIPS BACK ON THE CAMERA. Do not change File Format or frame rate, no S&Q, no Proxy Recording.")
    say("To return to stock: battery out for 10 seconds, then check_readonly (or stretti_t2_putback).")


def main(a, steps):
    """square2560 or square2560-putback, from fx30_apply.main (the arguments already parsed)."""
    import fx30_cinema
    fx30_cinema.bind(A)
    what = a.what
    if a.no_screen or a.no_meta or a.variant_b or a.k57 or a.q420 or a.with150 or a.with422 or a.with_u19 or a.replug or a.movie_check:
        raise SystemExit("%s takes only --dry-run, --selftest and --no-movie-session. Nothing was sent." % what)
    applying = what == "square2560"
    for k in steps:                                  # every library must be the pinned one before anything starts
        name, sha, _ = fx30_run.WRITE_STEPS[k]
        p = fx30_run.S3 / name
        if not p.is_file() or A.c.sha256(p.read_bytes()) != sha:
            raise SystemExit("%s is missing or is not the pinned build. Nothing was sent." % name)
    say("FX30 6.01, %s: %d steps, one USB session each" % (what, len(steps)))
    for n, k in enumerate(steps, 1):
        say("  %d. %s  %s  (library %s...)" % (n, k, fx30_run.WRITE_STEPS[k][2], fx30_run.WRITE_STEPS[k][1][:16]))
    if applying and not a.no_movie_session:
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
    t2_was_pending, _ = t2_pending()
    guard(what)
    why = fx30_cinema.band_conflict(what)            # a cinema band of the 3.8K and the open gate's commands exclude each other
    if why:
        raise SystemExit(why + " Nothing was sent.")
    if applying:
        chk = fx30_cinema.last_check()
        if chk is None or not chk[1]:
            raise SystemExit("The newest saved read-only check of this kit %s. Run check_readonly first and get VERDICT READY. Nothing was sent."
                             % ("does not exist" if chk is None else "(%s) does not say READY" % chk[0]))
        got = fx30_cinema.last_facts()
        recs = (got[1] or {}).get("stored_records") if got else None
        if not recs or any("PAL" in str(v) for v in recs.values()):
            raise SystemExit("The newest saved read-only check of this kit (%s) does not show the five stored records in their NTSC timing (%s). "
                             "T2 is for an NTSC camera at 23.98p. Nothing was sent." % (got[0] if got else "none", recs))
    else:
        ident = A.last_identity()
        if ident is None or not ident[1]:
            raise SystemExit("The newest saved read-only check of this kit %s. Run check_readonly first: its identity lines must all say SAME. "
                             "Nothing was sent." % ("does not exist" if ident is None else "(%s) does not show the 6.01 software" % ident[0]))
    say()
    say("This WRITES into the running camera's memory (not its firmware, not its settings).")
    say("T2 makes a 2560x2560 (1:1) file: the open gate's sensor side (L5), the output size 2560x2560 (SQ16, instead of L16), the encoder and")
    say("  MP4 headers at 2560x2560 (SQ19, instead of L19: 146 sites in av-cam.bin, 13 in libmpr.so), the open gate's screen step (S16), and")
    say("  J5 (the horizontal ratio 3/2: the camera cuts the sides with it). Each library checks every byte it relies on and writes nothing")
    say("  if one is not as expected; every write is read back, and a failed step puts back what it wrote.")
    if applying:
        say("  What only the camera can tell: an encoder width other than 3840 in a 4K descriptor (heights 1600, 2032 and 2560 work); a")
        say("  2560-wide MP4 track; whether the output unit scales the cut 3/2 picture to 2560x2560 with square pixels.")
        say("  At the FIRST odd sign (a refused or stopped recording, lines, colours, black parts, a freeze, a restart): do not try again,")
        say("  battery out for 10 seconds.")
    else:
        say("  J6 gives the records their 1/1 back, then S17, SQ20, SQ17 and L6: everything back to stock. Steps whose side is already stock")
        say("  say NOTHING TO DO.")
    say("A cold boot (battery out for 10 seconds) returns the camera to stock. KEEP THE CAMERA SWITCHED ON from now until the script says it is finished.")
    if applying:
        say("Before you go on: an NTSC camera, cold booted after the last test (battery out for 10 seconds) and checked READY, in Movie with File")
        say("Format XAVC HS 4K 24p (23.98p), the USB cable attached, a charged battery.")
    else:
        say("Before you go on: a charged battery, and %s." % A.STILL)
    if input("Firmware version in the camera's menu: ").strip() != A.FIRMWARE:
        raise SystemExit("Not %s. Nothing was sent." % A.FIRMWARE)
    if input("Type YES to write to the camera's memory: ").strip() != "YES":
        raise SystemExit("Not confirmed. Nothing was sent.")
    wrote = []
    for n, k in enumerate(steps, 1):
        if not A.wait_for_drive(n == 1):
            raise SystemExit("The camera did not show up as a USB drive. Stopped before step %d (%s)." % (n, k))
        say()
        say("=" * 78)
        say("Step %d of %d: %s, %s" % (n, len(steps), k, fx30_run.WRITE_STEPS[k][2]))
        rc, which, f = fx30_cinema.run_step(k)
        action, info = ("stop", "the session did not finish") if rc or which != k or not f else judge(what, k, f, t2_was_pending)
        if action == "stop":
            say()
            say("STOPPED at step %d (%s): %s" % (n, k, info))
            if not wrote:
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
    if not applying:
        say("T2 is put back (the steps that said NOTHING TO DO found their side stock). Run check_readonly before anything else: it should")
        say("  say VERDICT READY. Battery out for 10 seconds returns everything to stock as well.")
        return
    dumped = None
    if a.no_movie_session:
        say(">>> BEFORE you unplug: set %s. Then unplug USB." % MOVIE_T2)
    else:
        dumped = movie_session()
    say()
    report(dumped, a.no_movie_session)
