# FX30 open gate: cinema bands, 5.7K bit rates and a guided app (branch-04-12)

This branch is built on the FX30 open-gate kit of this repository. It changes nothing of what the kit does: it adds a guided
desktop app, cinema aspect-ratio bands on the 3.8K and on the 5.7K, two more bit-rate settings for the 5.7K, a 4:2:2 setting
for the 3.8K, and a mark on the rear screen. Everything in this README is a draft, to be reviewed before it is published.

## Credit

Built on the FX30 open-gate kit by ArcaneLantern (the access method, the runner, the helper, the firmware 6.01 map, the sensor,
output, encoder and screen designs, the 5.7K state), and on Sony-PMCA-RE by ma1co. This branch adds: a guided app, cinema
aspect-ratio bands on 3.8K and 5.7K with their generator, 150 and 70 Mbit/s steps for 5.7K, screen steps, a test bench, and
in-camera results on one NTSC FX30. Contributors to the base kit credited in its README: t2r05, @resaviews, jeromykovatana,
Maxim, Kwitglasses.

The base kit is the foundation of all of this: nothing here runs without it. The bench mentioned above is not in this branch.

## What this branch adds

| Part | Where | What it does |
|---|---|---|
| The app | `app/`, `windows/avvia_app.cmd`, `macos/avvia_app.command`, `linux/` | A guided window (English, or Italian with one button): pick the base (3.8K or 5.7K), the ratio (open gate or a band) and the quality, read what to set on the camera, then one click loads the whole package. It runs the kit's own launchers' commands as they are, and only those. |
| 3.8K in one session with U19 | `fx30_apply.py apply --con-u19` (`windows/open_gate_apply_u19.cmd`) | The open gate (L5, L16, L19, S16) and U19 after the read-only check, in one USB session, through the kit's `one_session.py`. U19: XAVC HS 4K 23.98p 30M 4:2:0 records 3840x2560 4:2:2 10-bit at about 70 Mbit/s. |
| 5.7K bit rates | `fx30_apply.py apply --57 --con-150 --con-422-70` | On top of K19: R19 (50M 4:2:2 at about 150 Mbit/s; Q19 for 4:2:0) and T19 (30M 4:2:0 recorded 4:2:2 at about 70 Mbit/s). |
| Cinema bands, 3.8K | `fx30_apply.py band<c>`, `windows/cinema_band_<c>_*.cmd` | Instead of the open gate: the sensor reads only the band, the file is 3840 wide at the band's ratio, the MP4 headers say so, and the rear screen shows the band. 1.66, 1.85, 1.90 (DCI), 2.00, 2.10, 2.20, 2.35, 2.39/2.40, 2.66. |
| Cinema bands, 5.7K | `fx30_apply.py band57-<c>`, `windows/cinema_band57_<c>_*.cmd` | On top of the 5.7K state: 1.78, 1.90, 2.00, 2.10, 2.20, 2.35, 2.39, 2.50, 2.66, file 5760 wide with a height that is a multiple of 64 (the encoder takes no other on the 5.7K). |
| Screen mark | `fx30_apply.py mark-top`, `mark-bottom` | On top of S16: the 3:2 view at the top or the bottom of the rear screen, a mark of which state is applied. |
| Eject from the PC | `fx30_espelli.py --solo` (Windows) | The camera leaves its USB screen so Movie can be set with the cable in. |
| Optional steps in the app | the "Optional" section of the app's first screen | Two steps of the base kit that do not touch the open gate, each with its own Apply and Remove, separate from the package (the package never runs them): the card-speed check off (`cardspeed`, V19: for an NVMe drive in a CFexpress Type A adapter) and the playback fix (`playback`, P29, with the camera at stock: after the open gate the kit refuses it). Off until you apply them, at your own risk. "Back to UHD" also takes them out (V20, P30) when the saved sessions show them applied. With the playback fix applied, the app's playback warning changes. |
| NRT XML | `fx30_apply.py nrt-xml` / `nrt-xml-putback` (`windows/nrt_xml_*.cmd`), the app's "Optional" section | A19 / A20 (readcheck.c levels 149 / 150): the clip's XML (CxxxxM01.XML and the MP4's xml box) says the file's real size, 3840x2560, 5760x3840 or a band's, without aspectRatio. From the base kit's `contrib/fx30_nrt_xml` (design `nrt_xml_misure_fx30_v1`, made by `windows/tools/nrt_xml/progetto_nrt_xml.py`). It goes after the package, in the same power-on; its put back before the open gate's. |
| T2, 1:1 at 2560x2560 | `fx30_apply.py square2560` / `square2560-putback` (`windows/stretti_t2_*.cmd`; `fx30_stretti.py`) | A 2560x2560 file with square pixels on the 3.8K base: L5, SQ16 (output size), SQ19 (encoder and MP4 headers), S16 and J5 (the horizontal ratio 3/2 in the five 4K stored records, readcheck.c 6005 / 6006 = the code of 105 / 106), then a read-only session in Movie; the put back is J6, S17, SQ20, SQ17, L6. While the saved sessions say it may be in memory, every other command that writes is refused. Designs and headers: `windows/tools/stretti/costruisci_t1.py` and `costruisci_t2.py`. Not in the app. |

How it sits in the kit's files: this branch's commands and steps live in modules of their own (`fx30_steps_extra.py`,
`fx30_cinema.py`, `fx30_fascia.py`, `fx30_espelli.py`) and folders of their own (`app/`, `windows/tools/fasce/`, `indicatore/`,
`og70m/`, `cinema/`, `libs/`). The kit's `fx30_run.py`, `fx30_apply.py`, `helper/readcheck.c` and `ct1_common.py` carry small hooks
into them (see "Files of the base kit changed here").

## What has run on a camera

On one FX30, NTSC, firmware 6.01, early December 2026:

- the 3.8K open gate with U19, in one USB session;
- the 5.7K with R19 and T19, in one USB session (about 300, 150 and 70 Mbit/s measured on the clips);
- the 3.8K bands 1.90 and 2.40, with their screen step;
- the 5.7K band 2.66 (5760x2176), with its screen step;
- the screen mark G16 (mark-bottom).

Everything else is built with the same rules and tested on the PC only. On a camera, at the first odd sign (lines, wrong colours,
black parts, a stop, a restart): battery out for 10 seconds, which returns the camera to stock.

## Using the app

1. Set up the kit as its README says (Windows: `windows/setup.cmd` and the Zadig step; macOS: `macos/setup.command`; Linux:
   `linux/setup.sh` and `linux/installa-regola-udev.sh`).
2. Start the app: `windows/avvia_app.cmd`, `macos/avvia_app.command` or `linux/avvia-app.sh`. `--a-vuoto` runs every command
   with `--dry-run` / `--selftest`: nothing goes to a camera.
3. On macOS the app runs as you and asks for your password at the start of each run: each step that talks to the camera runs
   through `sudo`, as the kit's own desktop window does.
4. Optional, a program instead of a script: `windows/tools/app_package/build_package.py` packages the app with PyInstaller
   (the base kit's `desktop/requirements-build.txt`), on the system it is for. The program stays inside this repository and runs
   the kit's scripts from `windows/tools`, with the kit's Python environment when there is one.

## Rebuilding the libraries

Every library of the kit, the base kit's and this branch's, rebuilds byte for byte from this repository:

    python -m pip install ziglang==0.13.0
    python -I -B windows/tools/libs/build_libs.py --verify

`--verify` builds all 186 into a temporary folder and compares each with `helper_fx30/` and with its pin. The libraries that call
into the camera's `libsencore.so` link against `windows/tools/libs/libsencore_stub.s`, a stand-in with the same name and symbols
and no code: the firmware is not needed. The bands' designs and headers come from `windows/tools/fasce/costruisci_fasce.py`
(`--controlla` checks that the ones here are the ones it writes) and their manifest from `manifest_fasce.py`. The headers of U19,
R19/Q19 and T19 come from `og70m/genera_og70m.py`, `modding/fx30/build_bitrate57_fx30.py` and `build_chroma57_fx30.py`, whose
input is a read of the camera's encoder tables (the same bytes as av-cam.bin in the 6.01 firmware), not included here.

## Files of the base kit changed here

As GPL v3 section 5(a) asks, the files of the base kit that this branch modifies (December 2026):

- `windows/tools/camera_tests/CT6_memory_read_check/fx30_run.py`: registers this branch's steps (`fx30_steps_extra.py`), reads the
  bands and the screen mark in a check or dump;
- `windows/tools/camera_tests/CT6_memory_read_check/fx30_apply.py`: the 5.7K bit-rate, chroma and band commands, `--con-u19`, U20
  in `putback`, and the hand-over of the 3.8K band and mark commands to `fx30_cinema.py`;
- `windows/tools/camera_tests/CT6_memory_read_check/helper/readcheck.c`: the level numbers of this branch's steps, and for J5 / J6 the code
  of levels 105 / 106;
- `windows/tools/camera_tests/CT1_usb_first_contact/ct1_common.py`: a guard for the three SCSI commands of the eject;
- `.gitignore`.

## License

GPL v3, as the base kit (`LICENSE`). Sony-PMCA-RE keeps its MIT license (`windows/tools/third_party/sony-pmca-re/LICENSE.txt`).
The app's fonts (`app/font/`) are under the SIL Open Font License 1.1 (`app/font/OFL.txt`).

Not affiliated with Sony. Use at your own risk: the kit changes the running memory of a camera.

## Still to do

- The NRT XML step (A19 / A20) is emulated on the PC only: a clip and its XML from a camera still have to confirm it.
- T2 (square2560) is tested on the PC only: a clip from a camera still has to confirm it before it goes into the app.
- The app has no "About" window with the license and the credits yet (GPL v3 section 5(d)).
- No macOS launchers (`.command`) for this branch's single commands: on a Mac they run through the app.
