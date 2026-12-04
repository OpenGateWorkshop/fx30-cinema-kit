"""The manifest of the cinema bands (fasce.json), the app's list of bands and the generated bands' launchers. PC only: nothing goes to a camera.

  python -I -B windows/tools/fasce/manifest_fasce.py [--controlla]

Writes, from costruisci_fasce.FASCE_DEF (geometry, names, levels), the designs and the libraries in helper_fx30/ (SHA-256 and size of each):
  windows/tools/fasce/fasce.json      one entry per band, on the 3.8K and on the 5.7K: read by fx30_run.py (fx30_steps_extra.py: the pins),
                                      fx30_apply.py and fx30_cinema.py (the commands band<c> and band57-<c>), fx30_fascia.py and the app
  windows/tools/cinema/fasce.json     the app's list: one entry per format, with the launcher and arguments of each action
  windows/cinema_band_<c>_*.cmd, windows/cinema_band57_<c>_*.cmd   the four launchers of each generated band (CRLF; those of the hand-made
                                      2.40 and 1.90 are kept as they are)
Build the libraries first (windows/tools/libs/build_libs.py --write). --controlla writes nothing: it exits with 1 if a file differs.
A generated 3.8K band's pins must also be in the fingerprint of fx30_steps_extra.py (GEN_PIN_FINGERPRINT): change it by hand when they change.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import costruisci_fasce as CF  # noqa: E402

REPO = CF.REPO
WIN = REPO / "windows"
HF = CF.CT6 / "helper_fx30"
OUT = HERE / "fasce.json"
APP = WIN / "tools" / "cinema" / "fasce.json"
SCHEMA = 1
# The bands recorded on a camera (NTSC FX30, firmware 6.01): the app shows the others with an extra warning before the first run.
WORKED = {("3.8K", "240"), ("3.8K", "190"), ("5.7K", "266")}
MENU38 = {"mode": "MOVIE", "system": "NTSC", "frame_rate": "23.98p", "file_formats": ["XAVC S 4K", "XAVC HS 4K"],
          "note": "any bit rate and 4:2:0 / 4:2:2 of those two formats at 23.98p; other frame rates find no descriptor while the band is on "
                  "(the recording is refused). PAL is refused before a session starts. De-Squeeze Display Off."}
MENU57 = {"mode": "MOVIE", "system": "NTSC", "frame_rate": "23.98p", "file_formats": ["XAVC HS 4K", "XAVC S 4K"],
          "note": "as with the 5.7K state (K19): its settings at 23.98p; with R19/Q19/T19 applied first, their settings too. PAL is refused "
                  "before a session starts. De-Squeeze Display Off."}
REQUIRES57 = {"kit": "the 5.7K applied in this power-on: K5, K16, K19 and S16 (open_gate_apply_57*.cmd); R19/Q19/T19, if wanted, BEFORE the band",
              "put_back_order": "the band's putback (cinema_band57_<c>_putback) before open_gate_putback_57 and before the R20/Q20/T20 put backs"}
PARTS = ("sensor", "sensor", "output", "output", "encoder", "encoder", "screen", "screen")
ACTIONS = ("apply", "put back", "apply", "put back", "apply", "put back", "apply", "put back")
NAME_OF_PART = {"sensor": "sensore", "output": "uscita", "encoder": "encoder", "screen": "schermo"}
TWINS = ("5", "6", "16", "17", "19", "20", "S16", "S17")
LAUNCHERS = ("apply", "screen", "putback", "screen_putback")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def design(n):
    return json.loads((CF.DES / ("%s.json" % n)).read_text(encoding="utf8"))


def library(step, level):
    p = HF / ("libJit_fx30_%s.so" % step)
    return {"file": p.name, "sha256": sha(p), "bytes": p.stat().st_size, "level": level}


def entry(d):
    """One band of fasce.json."""
    base, code = d.get("base", "3.8K"), d.get("codice") or next(c for c, x in CF.FASCE_DEF.items() if x is d)
    b57 = base == "5.7K"
    steps = list(d["livelli"])
    names = d["nomi"]
    scr, sen = design(names["schermo"]), design(names["sensore"])
    rat = [int(x) for x in scr["summary"]["ratio_new"].split("/")]
    w, h = d["uscita"]
    gen = bool(d.get("generata"))
    twin = (("K", "K", "K", "K", "K", "K") if b57 else ("L",) * 6) + ("", "")
    libs = {}
    for p, part, act, t, tw in zip(steps, PARTS, ACTIONS, twin, TWINS):
        libs[p] = dict(library(p, d["livelli"][p]), part=part, action=act, design=names[NAME_OF_PART[part]], twin_of=t + tw)
    rv = sen["summary"]["vertical_sampling_ratio"]
    sensor = {"window": [5952, d["h"]], "row": d["riga"], "window_ratio": round(5952 / d["h"], 4), "vertical_ratio": rv,
              "vertical_ratio_rows": round(d["h"] * rv[0] / rv[1], 3),
              "pixel_aspect_error_pct": round((5952 / d["h"]) / (w / h) * 100 - 100, 3),
              "readout_line_periods": sen["summary"]["readout_line_periods"], "phase_detect_rows": sen["summary"]["pdaf"]["p"],
              "rule": "costruisci_fasce.geometria57" if d.get("regola64") else "costruisci_fasce.geometria" if gen else None}
    if b57:
        sensor.update(front_end=sen["summary"]["front_end"], lrc_vertical_step_q12=sen["summary"]["lrc_vertical"]["step_q12"])
    out = {"id": "%s-%s" % (base, d["etichetta"]), "base": base, "code": code, "format": d.get("formato") or CF.FORMATO_LISTA[code],
           "label": d["etichetta"], "generated": gen, "dci": d["dci"]}
    if b57:
        out.update(on_top_of="the 5.7K state (K5, K16, K19, S16)", requires=REQUIRES57)
    out.update({
        "file": {"width": w, "height": h, "ratio": round(w / h, 4), "ratio_error_pct": round((w / h * 100 / int(code) - 1) * 100, 3)},
        "sensor": sensor, "menu": MENU57 if b57 else MENU38,
        "command": ("band57-%s" if b57 else "band%s") % code,
        "launchers": {k: ("windows/cinema_band57_%s_%s.cmd" if b57 else "windows/cinema_band_%s_%s.cmd") % (code, k) for k in LAUNCHERS},
        "steps": {"apply": [steps[0], steps[2], steps[4]], "screen": steps[6],
                  "putback": [steps[5], steps[3], steps[1], steps[7]] if b57 else [steps[7], steps[5], steps[3], steps[1]],
                  "screen_putback": steps[7]},
        "libraries": libs,
        "designs": {"sensor": names["sensore"], "output": names["uscita"], "encoder": names["encoder"], "screen": names["schermo"]},
        "screen": {"ratio": rat, "exact": rat[0] * w == rat[1] * h, "focus_frames": scr["summary"]["frame_rectangles_new"],
                   "de_squeeze": "S16's De-Squeeze words stay as S16 leaves them: use De-Squeeze Display Off" if b57 else
                                 "stays stock: use De-Squeeze Display Off"},
        "status": {"camera": "worked" if (base, code) in WORKED else "not tried"},
        "not_shown": sen["not_shown"],
    })
    return out


def launchers(v):
    """The four .cmd of a generated band (CRLF)."""
    s, f, eti, c = v["steps"], v["file"], v["label"], v["code"]
    w, r = v["sensor"]["window"], v["sensor"]["row"]
    if v["base"] == "5.7K":
        common = ("rem WRITES into the camera's memory (not firmware, not settings). It goes ON TOP OF the 5.7K state (open_gate_apply_57 first, "
                  "same power-on; R19/Q19/T19 before it, if wanted), in ONE USB session that starts with the 5.7K read-only check (check57). A "
                  "cold boot (battery out for 10 seconds) returns it to stock.")
        texts = {
            "apply": ("rem FX30 (firmware 6.01): put the cinema band %s on the 5.7K in memory: %s sensor (window %dx%d from row %d), %s output "
                      "%dx%d, %s encoder at %d rows." % (eti, s["apply"][0], w[0], w[1], r, s["apply"][1], f["width"], f["height"],
                                                        s["apply"][2], f["height"]), "band57-%s" % c),
            "screen": ("rem FX30 (firmware 6.01): show the 5.7K band %s on the rear screen (%s, on top of S16), LAST and ALONE after "
                       "cinema_band57_%s_apply." % (eti, s["screen"], c), "band57-%s-screen" % c),
            "putback": ("rem FX30 (firmware 6.01): put the 5.7K band %s back to the 5.7K state (%s), before open_gate_putback_57."
                        % (eti, ", ".join(s["putback"])), "band57-%s-putback" % c),
            "screen_putback": ("rem FX30 (firmware 6.01): put back only the 5.7K band %s's screen step %s (S16's 3:2 view again)."
                               % (eti, s["screen"]), "band57-%s-screen-putback" % c)}
    else:
        common = ("rem WRITES into the camera's memory (not firmware, not settings). The band goes INSTEAD OF the open gate and of any other band: "
                  "it refuses if the newest saved check shows the open gate or another band. It asks for the firmware version and a typed YES. "
                  "A cold boot (battery out for 10 seconds) returns it to stock.")
        texts = {
            "apply": ("rem FX30 (firmware 6.01): put the cinema band %s in memory: %s sensor (window %dx%d from row %d), %s output %dx%d, %s "
                      "encoder at %d rows, then a read-only session in Movie." % (eti, s["apply"][0], w[0], w[1], r, s["apply"][1], f["width"],
                                                                                  f["height"], s["apply"][2], f["height"]), "band%s" % c),
            "screen": ("rem FX30 (firmware 6.01): show the band %s on the rear screen (%s), LAST and ALONE after cinema_band_%s_apply."
                       % (eti, s["screen"], c), "band%s-screen" % c),
            "putback": ("rem FX30 (firmware 6.01): put the cinema band %s back to stock (%s)." % (eti, ", ".join(s["putback"])), "band%s-putback" % c),
            "screen_putback": ("rem FX30 (firmware 6.01): put back only the band %s's screen step %s." % (eti, s["screen"]),
                               "band%s-screen-putback" % c)}
    out = {}
    for k, (rem, cmd) in texts.items():
        lines = ["@echo off", rem, common, 'cd /d "%~dp0"', 'if not exist ".venv\\Scripts\\python.exe" (', "  echo Python environment missing: run setup.cmd first.",
                 "  pause", "  exit /b 1", ")", '".venv\\Scripts\\python.exe" -I -B "tools\\camera_tests\\CT6_memory_read_check\\fx30_apply.py" %s %%*' % cmd,
                 "echo.", "pause"]
        out[REPO / v["launchers"][k]] = ("\r\n".join(lines) + "\r\n").encode("ascii")
    return out


def python_line(cmd_bytes):
    """The argv of the line a launcher runs with the kit's Python, from its windows/ folder (without the interpreter and %*); %FWV% (the
    firmware version the launcher asks for) becomes {firmware}."""
    for ln in cmd_bytes.decode("ascii").replace("\r\n", "\n").split("\n"):
        if ln.startswith('".venv\\Scripts\\python.exe"'):
            parts = ln.split()[1:]
            assert parts[-1] == "%*", ln
            return [x.strip('"').replace("%FWV%", "{firmware}") for x in parts[:-1]]
    raise AssertionError("no python line")


def app_entry(v, files, code=None):
    """One format of the app's list (code: a format covered by a hand-made band, as the 2.39 on the 3.8K by the 2.40)."""
    b57 = v["base"] == "5.7K"
    actions = {}
    for k_app, k in (("apply", "apply"), ("schermo", "screen"), ("putback", "putback"), ("putback_schermo", "screen_putback")):
        path = REPO / v["launchers"][k]
        actions[k_app] = {"cmd": path.name, "argv": python_line(files.get(path) or path.read_bytes())}
    dump = "dump_info_57.cmd" if b57 else "dump_info.cmd"
    label = "%.2f" % (int(code) / 100) if code else v["label"]
    return {"id": "b%d-%s" % (5760 if b57 else 3840, label), "base": 5760 if b57 else 3840,
            "rapporto": CF.FORMATO_LISTA[code] if code else v["format"], "nome": "%s su %s" % (label, v["base"]),
            "file": [v["file"]["width"], v["file"]["height"]], "sensore": {"righe": v["sensor"]["window"][1], "dalla": v["sensor"]["row"]},
            "formato_menu": "XAVC HS/S 4K 23.98p, sopra il 5.7K" if b57 else "XAVC S/HS 4K 23.98p", "kit": v["base"], "azioni": actions,
            "verifica": {"cmd": dump, "argv": python_line((WIN / dump).read_bytes())},
            "stato": {"camera": "riuscita" if v["status"]["camera"] == "worked" else "non provata"}}


def build():
    bands = [entry(d) for _, d in sorted(CF.FASCE_DEF.items(), key=lambda kv: (kv[1].get("base", "3.8K"), kv[0]))]
    man = {"about": "FX30 6.01 cinema bands (wider than 3:2, the file at the band's ratio, the sensor read only inside the band): on the 3.8K "
                    "INSTEAD OF the open gate, on the 5.7K ON TOP OF the 5.7K state. Read by the kit and by the app. Written by "
                    "windows/tools/fasce/manifest_fasce.py from costruisci_fasce.py, the designs and the libraries; do not edit.",
           "schema": SCHEMA,
           "rule": {"3.8K": {"file": "the multiple of 16 nearest 3840 / ratio (within 0.3%)",
                             "sensor": "the window this sensor can read nearest in aspect (phase-detect blocks in pairs, timing fields off the "
                                       "rounding edges, vertical ratio n/d within 0.1 rows of 3348, centre within 30 rows): pixels off square by "
                                       "at most 0.5%",
                             "covered_by_a_hand_made_band": {CF.FORMATO_LISTA[c]: CF.FORMATO_LISTA[t] for c, t in CF.GIA_FATTE_38.items() if c != t}},
                    "5.7K": {"file": "the multiple of 64 at or above 5760 / ratio (on the 5.7K the encoder takes only heights that are multiples of 64)",
                             "sensor": "as on the 3.8K; pixels off square by at most 0.5% (0.58% for the 1.90 and 0.75% for the 2.39: "
                                       "costruisci_fasce.ECCEZIONE57)",
                             "front_end": "5760 x the file's height: the vertical Lrc reduces, the second scaler goes 1:1"}},
           "generator_sha256": sha(HERE / "costruisci_fasce.py"),
           "bands": bands}
    files = {OUT: (json.dumps(man, indent=1, ensure_ascii=False) + "\n").encode("utf8")}
    for v in bands:
        if v["generated"]:
            files.update(launchers(v))
    by_code = {(v["base"], v["code"]): v for v in bands}
    app = [app_entry(v, files) for v in bands]
    app += [app_entry(by_code[("3.8K", t)], files, code=c) for c, t in CF.GIA_FATTE_38.items() if c != t]
    app.sort(key=lambda a: (a["base"], float(a["rapporto"])))
    files[APP] = (json.dumps({"versione": 1, "fasce": app}, indent=1, ensure_ascii=False) + "\n").encode("utf8")
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--controlla", action="store_true")
    a = ap.parse_args(argv)
    files = build()
    if a.controlla:
        bad = [str(p) for p, b in files.items() if not p.is_file() or p.read_bytes() != b]
        for b in bad:
            print("DIFFERENT:", b)
        return 1 if bad else 0
    for p, b in files.items():
        p.write_bytes(b)
        print("written", p.relative_to(REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
