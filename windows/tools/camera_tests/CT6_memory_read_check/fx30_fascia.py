"""FX30 6.01: which state a saved read-only check or dump of this kit shows for the cinema bands, side by side with the
open gate and stock. PC side only: it reads the lines the check and dump libraries (fx30read_v2, pinned, unchanged) already print and,
for a dump, the coprocessor pages it copies. Nothing is sent to the camera.

Those libraries do not know the bands: with a band applied their verdict is NOT READY, because the band's bytes are neither stock nor the
open gate's. This module tells why, part by part:
  sensor   the five stored records (the result's "other stored_record_..." lines hold all 352 bytes: compared at the band's and the open
           gate's offsets); the nine table sites (only "bytes differing from stock N" is printed: N must be the band's count and the state
           OTHER); with a dump, the sensor's window registers in the register matrix, byte for byte.
  output   the output-size word (the check prints its bytes: compared byte for byte; with a dump also the size table page).
  encoder  the 101 av-cam.bin sites and the 6 libmpr.so sites: their bytes are printed, compared byte for byte.
  screen   the 30 screen words (their bytes are printed: compared byte for byte; with a dump also the four display pages).
Each item gives the set of states it fits (stock, band <name>, open gate); a part's state is what all its items agree on. With the check
alone, the nine table sites give only a count: the sensor part is decided by the five stored records, compared byte for byte.

    python fx30_fascia.py CT6_FOLDER [CT6_FOLDER ...]      (a saved check_readonly or dump_info session folder)
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DESIGNS = HERE.parent.parent / "modding" / "designs"
EXPECTED = HERE / "helper_fx30" / "fx30_expected.json"
REFERENCE = HERE / "helper_fx30" / "fx30_reference.json"

# The bands this kit carries, and the open gate's designs they are told apart from. A band is one entry: its four designs.
BANDS = {
    "2.40": {"sensor": "fascia240_fx30_v1", "output": "outsz1600_fx30_v1", "encoder": "ogfile1600_hs_s_fx30_v1", "screen": "lcd240_fx30_v1"},
    "1.90": {"sensor": "fascia190_fx30_v1", "output": "outsz2032_fx30_v1", "encoder": "ogfile2032_hs_s_fx30_v1", "screen": "lcd190_fx30_v1"},
}
FASCE_JSON = HERE.parent.parent / "fasce" / "fasce.json"          # the generated bands, as fx30_run.py and fx30_apply.py
for _v in json.loads(FASCE_JSON.read_text(encoding="utf8"))["bands"] if FASCE_JSON.is_file() else []:
    if _v["generated"] and _v.get("base", "3.8K") == "3.8K":       # the 3.8K bands (the 5.7K ones are read by check57 / dump57)
        assert _v["label"] not in BANDS, _v["label"]
        BANDS[_v["label"]] = dict(_v["designs"])
OPEN_GATE = {"sensor": ("ogsq_fx30_v2", "ogsq_fx30_v2b"), "output": "outsz2560_fx30_v1", "encoder": ("ogfile2560_hs_s_fx30_v2", "ogfile2560_hs_s_fx30_v1"),
             "screen": "lcd32dsq_fx30_v1"}
# The screen mode marker (H16/G16) goes on top of the open gate's screen step: the 6 focus-frame words it moves count as the open
# gate's too, so that a band command is refused before a session while a marker is on, as with S16 alone.
MARKERS = ("indicatore_alto_fx30_v1", "indicatore_basso_fx30_v1")
STOCK, OG = "stock", "open gate"
PARTS = ("sensor", "output", "encoder", "screen")
_cache = {}


def design(name):
    if name not in _cache:
        _cache[name] = json.loads((DESIGNS / ("%s.json" % name)).read_text(encoding="utf8"))
    return _cache[name]


def band_label(b):
    return "band %s" % b


# ------------------------------------------------------------------ what the result says

SITE = re.compile(r"^site (\S+) (0x[0-9a-f]+) len (\d+)(?: bytes (?:differing from stock )?(\S+))?  (STOCK|TARGET-B|TARGET|OTHER.*|NOT READ)$")
OTHER = re.compile(r"^other (\S+) ([0-9a-f]+)$")
AV = re.compile(r"^av (0x[0-9a-f]+) bytes ([0-9a-f]+)  ")
LM = re.compile(r"^lm (0x[0-9a-f]+) at 0x[0-9a-f]+ bytes ([0-9a-f]+)  ")


def parse(lines):
    sites, other, av, lm = {}, {}, {}, {}
    for ln in lines:
        m = SITE.match(ln)
        if m:              # "bytes differing from stock N" (a count) or, for the sites filled at run time, "bytes <the bytes in hex>"
            sites[m.group(1)] = {"address": int(m.group(2), 16), "length": int(m.group(3)), "shown": m.group(4), "state": m.group(5),
                                 "count": "differing from stock" in ln}
            continue
        m = OTHER.match(ln)
        if m:
            other[m.group(1)] = bytes.fromhex(m.group(2))
            continue
        m = AV.match(ln)
        if m:
            av[int(m.group(1), 16)] = bytes.fromhex(m.group(2))
            continue
        m = LM.match(ln)
        if m:
            lm[int(m.group(1), 16)] = bytes.fromhex(m.group(2))
    return sites, other, av, lm


def page_reader(pages):
    def mem(addr, n):
        out = bytearray()
        for k in range(n):
            p = pages.get((addr + k) & ~0xFFF)
            if p is None:
                return None
            out.append(p[1][(addr + k) & 0xFFF])
        return bytes(out)
    return mem


def diff_count(a, b):
    return sum(x != y for x, y in zip(a, b))


# ------------------------------------------------------------------ the items of each part

def fits_bytes(got, cands):
    """cands: {state: [acceptable bytes, ...]} -> the set of states whose bytes `got` is."""
    return {st for st, bs in cands.items() if any(got == b for b in bs)}


def fits_site(site, cands_count, cands_bytes=None):
    """A coprocessor site of the check. Where it prints the bytes (the sites filled at run time: output size, screen words) they are
    compared with cands_bytes ({state: [bytes]}); where it prints a count only, STOCK and TARGET are the library's own verdicts and an
    OTHER fits the states whose count of bytes differing from stock is that number (cands_count: {state: count})."""
    if site is None or site["state"] == "NOT READ":
        return None
    shown = site["shown"]
    if not site["count"] and cands_bytes is not None and shown is not None and len(shown) == 2 * site["length"]:
        return fits_bytes(bytes.fromhex(shown), cands_bytes)
    if site["state"] == "STOCK":
        return {STOCK}
    if site["state"] in ("TARGET", "TARGET-B"):
        return {OG}
    if site["state"].startswith("OTHER") and site["count"] and shown is not None and shown.isdigit():
        return {st for st, n in cands_count.items() if int(shown) == n}
    return set()


def sensor_items(sites, other, mem):
    out = []
    ogs = [design(n) for n in OPEN_GATE["sensor"]]
    bands = {band_label(b): design(v["sensor"]) for b, v in BANDS.items()}
    first = next(iter(bands.values()))
    for k, p in enumerate(first["patches"]):
        name = next((n for n, s in sites.items() if s["address"] == int(p["addr"], 16) and s["length"] == len(p["old"]) // 2), None)
        counts = {lab: diff_count(bytes.fromhex(d["patches"][k]["old"]), bytes.fromhex(d["patches"][k]["new"])) for lab, d in bands.items()}
        out.append(("table site %s" % (name or p["addr"]), fits_site(sites.get(name), counts)))
        if mem is not None:                          # a dump: the bytes themselves, where its pages hold them (the register matrix)
            a, n = int(p["addr"], 16), len(p["old"]) // 2
            got = mem(a, n)
            if got is not None:
                cands = {STOCK: [bytes.fromhex(p["old"])], OG: [bytes.fromhex(o["patches"][k]["new"]) for o in ogs]}
                for lab, d in bands.items():
                    cands[lab] = [bytes.fromhex(d["patches"][k]["new"])]
                out.append(("bytes at %s (dump page)" % p["addr"], fits_bytes(got, cands)))
    for mode in first["stored_records"]:
        name = "stored_record_" + mode
        site = sites.get(name)
        if site is not None and site["state"] == "STOCK":
            out.append(("stored record %s" % mode, {STOCK}))
            continue
        if site is not None and site["state"] in ("TARGET", "TARGET-B"):
            out.append(("stored record %s" % mode, {OG}))
            continue
        rec = other.get(name)
        if rec is None:
            out.append(("stored record %s" % mode, None))
            continue
        fit = set()
        offs_all = set()
        for d in list(bands.values()) + ogs:
            offs_all |= {int(x, 16) for x in d["stored_records"][mode]["offsets_that_differ"]}
        for sy in ("ntsc", "pal"):
            st = bytes.fromhex(first["stored_records"][mode][sy]["stock"])
            if all(rec[o] == st[o] for o in offs_all):
                fit.add(STOCK)
            for lab, d in [(lab, d) for lab, d in bands.items()] + [(OG, o) for o in ogs]:
                sr = d["stored_records"][mode]
                new = bytes.fromhex(sr[sy]["design"])
                offs = {int(x, 16) for x in sr["offsets_that_differ"]}
                stk = bytes.fromhex(sr[sy]["stock"])
                if all(rec[o] == new[o] for o in offs) and all(rec[o] == stk[o] for o in offs_all - offs):
                    fit.add(lab)
        out.append(("stored record %s" % mode, fit))
    return out


def output_items(sites, mem):
    out = []
    og = design(OPEN_GATE["output"])["sites"][0]
    bands = {band_label(b): design(v["output"])["sites"][0] for b, v in BANDS.items()}
    name = next((n for n, s in sites.items() if s["address"] == int(og["ram_address"], 16) and s["length"] == 4), None)
    cands = {STOCK: [bytes.fromhex(og["old"])], OG: [bytes.fromhex(og["new"])]}
    cands.update({lab: [bytes.fromhex(s["new"])] for lab, s in bands.items()})
    out.append(("output size word", fits_site(sites.get(name), {lab: diff_count(bytes.fromhex(s["old"]), bytes.fromhex(s["new"])) for lab, s in bands.items()}, cands)))
    if mem is not None:
        got = mem(int(og["ram_address"], 16), 4)
        if got is not None:
            out.append(("output size word (dump page)", fits_bytes(got, cands)))
    return out


def encoder_items(av, lm):
    out = []
    ogs = [design(n) for n in OPEN_GATE["encoder"]]
    bands = {band_label(b): design(v["encoder"]) for b, v in BANDS.items()}
    by = lambda d, binary: {int(p["file_off"], 16): p for p in d["patches"] if p["binary"] == binary}
    for binary, got_map, label in (("av-cam.bin", av, "av-cam.bin"), ("libmpr.so", lm, "libmpr.so")):
        og_sites = by(ogs[0], binary)
        for off, p in sorted(og_sites.items()):
            got = got_map.get(off)
            if got is None:
                out.append(("%s 0x%x" % (label, off), None))
                continue
            stock = bytes.fromhex(p["old"])
            cands = {STOCK: [stock], OG: []}
            for o in ogs:                              # L19 (v2) or N19 (v1: the two MP4 heights stay stock)
                q = by(o, binary).get(off)
                cands[OG].append(bytes.fromhex(q["new"]) if q else stock)
            for lab, d in bands.items():
                q = by(d, binary).get(off)
                cands[lab] = [bytes.fromhex(q["new"]) if q else stock]
            out.append(("%s 0x%x" % (label, off), fits_bytes(got, cands)))
    return out


def screen_items(sites, mem):
    out = []
    og = {int(s["ram_address"], 16): s for s in design(OPEN_GATE["screen"])["sites"]}
    bands = {band_label(b): {int(s["ram_address"], 16): s for s in design(v["screen"])["sites"]} for b, v in BANDS.items()}
    marks = [{int(s["ram_address"], 16): s for s in design(m)["sites"]} for m in MARKERS]
    for a, s in sorted(og.items()):
        name = next((n for n, x in sites.items() if x["address"] == a and x["length"] == 4), None)
        counts = {lab: (diff_count(bytes.fromhex(w[a]["old"]), bytes.fromhex(w[a]["new"])) if a in w else 0) for lab, w in bands.items()}
        cands = {STOCK: [bytes.fromhex(s["old"])], OG: [bytes.fromhex(s["new"])] + [bytes.fromhex(m[a]["new"]) for m in marks if a in m]}
        cands.update({lab: [bytes.fromhex(w[a]["new"]) if a in w else bytes.fromhex(s["old"])] for lab, w in bands.items()})   # a word the band leaves stock
        site = sites.get(name)
        fit = fits_site(site, {lab: n for lab, n in counts.items() if n}, cands)
        if fit is not None and site["count"] and site["state"] == "STOCK":
            fit |= {lab for lab, n in counts.items() if n == 0}
        out.append(("screen word 0x%x" % a, fit))
        if mem is not None:
            got = mem(a, 4)
            if got is not None:
                out.append(("screen word 0x%x (dump page)" % a, fits_bytes(got, cands)))
    return out


def part_state(items):
    """What every item of a part agrees on: one state, 'not read', or 'mixed'."""
    seen = [f for _n, f in items if f is not None]
    if not seen:
        return "not read", []
    common = set.intersection(*seen)
    bad = [n for n, f in items if f is not None and not f]
    if len(common) == 1:
        return common.pop(), bad
    if len(common) > 1:
        return " or ".join(sorted(common)), bad
    return "mixed", bad


def check_designs():
    """What this reading relies on: every band's sensor patches are the open gate's sites, at the same
    addresses in the same order (they are paired by index), and no band writes, at a site, the byte the open gate writes there (else a part
    holding the band could read as the open gate: the check calls a whole site TARGET or STOCK). With the generated bands:
    every two bands differ in every part (stored records, output word, at least one encoder site and one screen word), so that a part can fit
    one band only; an encoder site whose bytes a band shares with the open gate (the 1.66's unit-type row, as L19's) is allowed, since the
    check prints the encoder's bytes and the other sites tell the two apart."""
    if _cache.get("checked"):
        return
    og = design(OPEN_GATE["sensor"][0])
    for b, v in BANDS.items():
        d = design(v["sensor"])
        assert [(p["addr"], len(p["old"])) for p in d["patches"]] == [(p["addr"], len(p["old"])) for p in og["patches"]], b
        for p, q in zip(d["patches"], og["patches"]):
            o, n, g = bytes.fromhex(p["old"]), bytes.fromhex(p["new"]), bytes.fromhex(q["new"])
            assert n != g and n != o, (b, p["addr"])          # the check calls a site TARGET only if all its bytes are the open gate's
        enc = {(p["binary"], p["file_off"]): p for p in design(v["encoder"])["patches"]}
        for o_name in OPEN_GATE["encoder"]:
            shared = [q["file_off"] for q in design(o_name)["patches"] if (q["binary"], q["file_off"]) in enc and enc[(q["binary"], q["file_off"])]["new"] == q["new"]]
            assert all(enc[(q["binary"], q["file_off"])]["kind"] == "A0-unit" for q in design(o_name)["patches"] if q["file_off"] in shared), (b, shared)
            assert len(shared) < len(enc), (b, o_name)
        scr = {s["ram_address"]: s for s in design(v["screen"])["sites"]}
        assert all(scr[s["ram_address"]]["new"] != s["new"] for s in design(OPEN_GATE["screen"])["sites"] if s["ram_address"] in scr), b
        for m in MARKERS:                             # nor the marker's (its words read as the open gate's)
            assert all(scr[s["ram_address"]]["new"] != s["new"] for s in design(m)["sites"] if s["ram_address"] in scr), (b, m)
        assert design(v["output"])["sites"][0]["new"] != design(OPEN_GATE["output"])["sites"][0]["new"], b
    names = sorted(BANDS)
    for i, b1 in enumerate(names):                    # every two bands differ in every part
        for b2 in names[i + 1:]:
            v1, v2 = BANDS[b1], BANDS[b2]
            s1, s2 = design(v1["sensor"]), design(v2["sensor"])
            for m in s1["stored_records"]:
                assert any(s1["stored_records"][m][sy]["design"] != s2["stored_records"][m][sy]["design"] for sy in ("ntsc", "pal")), (b1, b2, m)
            assert design(v1["output"])["sites"][0]["new"] != design(v2["output"])["sites"][0]["new"], (b1, b2)
            e1 = {(p["binary"], p["file_off"]): p["new"] for p in design(v1["encoder"])["patches"]}
            e2 = {(p["binary"], p["file_off"]): p["new"] for p in design(v2["encoder"])["patches"]}
            assert any(e1.get(k) != e2.get(k) for k in set(e1) | set(e2)), (b1, b2)
            w1 = {s["ram_address"]: s["new"] for s in design(v1["screen"])["sites"]}
            w2 = {s["ram_address"]: s["new"] for s in design(v2["screen"])["sites"]}
            assert any(w1.get(k) != w2.get(k) for k in set(w1) | set(w2)), (b1, b2)
    _cache["checked"] = True


def state(lines, pages=None):
    """The facts for the report and for fx30_apply: each part's state, and a one-line summary."""
    check_designs()
    sites, other, av, lm = parse(lines)
    mem = page_reader(pages) if pages else None
    items = {"sensor": sensor_items(sites, other, mem), "output": output_items(sites, mem), "encoder": encoder_items(av, lm), "screen": screen_items(sites, mem)}
    parts, odd = {}, {}
    for p in PARTS:
        parts[p], bad = part_state(items[p])
        if bad or parts[p] == "mixed":
            fits = {}
            for n, f in items[p]:
                if f is not None:
                    fits.setdefault(" or ".join(sorted(f)) or "none", []).append(n)
            odd[p] = {k: v[:6] for k, v in fits.items()}
    bands_seen = sorted({b for b in BANDS if any(parts[p] == band_label(b) for p in PARTS)})
    og_seen = any(parts[p] == OG for p in PARTS)
    core = [parts[p] for p in ("sensor", "output", "encoder")]
    if all(x == STOCK for x in core + [parts["screen"]]):
        summary = "stock"
    elif len(bands_seen) == 1 and all(x == band_label(bands_seen[0]) for x in core) and parts["screen"] in (STOCK, band_label(bands_seen[0])):
        summary = "band %s applied (sensor, output, encoder%s)" % (bands_seen[0], ", screen" if parts["screen"] != STOCK else "; screen stock")
    elif og_seen and not bands_seen:
        summary = "open gate (no band)"
    elif bands_seen and not og_seen:
        summary = "band %s in part: %s" % ("/".join(bands_seen), ", ".join("%s %s" % (p, parts[p]) for p in PARTS))
    else:
        summary = "mixed or unknown: %s" % ", ".join("%s %s" % (p, parts[p]) for p in PARTS)
    # a part that fits several bands and nothing else (the check alone, the stored records not read: seven bands share the sensor's counts)
    # still says that a band is there: band_present, and band_ambiguous for fx30_apply
    maybe = set()
    for p in PARTS:
        opts = parts[p].split(" or ")
        if len(opts) > 1 and all(o.startswith("band ") for o in opts):
            maybe |= {o[5:] for o in opts}
    return {"parts": parts, "summary": summary, "bands": bands_seen, "band_present": bool(bands_seen or maybe), "open_gate_present": og_seen,
            "band_complete": summary.startswith("band ") and " applied " in summary, "odd_items": odd,
            "band_ambiguous": bool(maybe) and not bands_seen, "bands_maybe": sorted(maybe)}


def from_folder(folder):
    """The state from a saved session folder of this kit (its readcheck_result.txt and, for a dump, its cp_<name>_<address>.bin pages)."""
    folder = Path(folder)
    lines = (folder / "readcheck_result.txt").read_bytes().decode("utf8", "replace").split("\n")
    pages = {}
    for f in folder.glob("cp_*_*.bin"):
        if not re.fullmatch(r"cp_[a-z0-9]+_[0-9a-f]{8}", f.stem):   # only the names fx30_run.py writes (cp_<name>_<address in 8 hex digits>)
            continue
        b = f.read_bytes()
        if len(b) == 4096:
            pages[int(f.stem.rsplit("_", 1)[1], 16)] = (f.stem.split("_")[1], b)
    return state(lines, pages or None)


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    for folder in argv:
        s = from_folder(folder)
        print("== %s: %s" % (Path(folder).name, s["summary"]))
        for p in PARTS:
            print("  %-8s %s" % (p, s["parts"][p]))
        for p, fits in s["odd_items"].items():
            for k, v in fits.items():
                print("    %s: %s fit %s" % (p, ", ".join(v), k))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
