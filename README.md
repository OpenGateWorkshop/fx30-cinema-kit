# FX30 cinema kit: open gate, cinema bands and a guided app (firmware 6.01)

For the Sony FX30 (ILME-FX30) on firmware **6.01**. This kit adds three things to the camera:

- a **3:2 open gate** at 3.8K or 5.7K;
- **cinema aspect-ratio bands**, recorded at their real size;
- **higher bit rates**.

A guided desktop app runs it in one click. The kit changes only the camera's running memory: take the battery out and the camera
is stock again.

It is built on the [FX30 open-gate kit by ArcaneLantern](https://github.com/ArcaneLantern/fx30-open-gate-test). That kit is the
foundation of everything here: the access method, the runner, the firmware map, the open-gate and 5.7K states. Its own README is
kept as [README-BASE-KIT.md](README-BASE-KIT.md). Where a file of the kit says "see README.md", it means that file.

Not affiliated with Sony. Use at your own risk.

## What you get

**Base**
- **3.8K open gate**: 3840×2560.
- **5.7K open gate**: 5760×3840.

**Cinema bands**
- The sensor reads only the band, so the file is the band's real size and the MP4 headers say so.
- On the 3.8K: 1.66, 1.85, 1.90 (DCI), 2.00, 2.10, 2.20, 2.35, 2.39/2.40, 2.66.
- On the 5.7K: 16:9, 17:9, 2.00, 2.10, 2.20, 2.35, 2.39, 2.50, 2.66.
- The rear screen shows the band.

**Quality** (H.265 4:2:2 10-bit)
- On the 5.7K: about 300, 150 or 70 Mbit/s.
- On the 3.8K: about 70 Mbit/s (U19).
- The bit rate is the same for every format.
- The app shows which menu setting to pick for each choice and what the file records.

**Optional, off by default**
- Card-speed check off: for an NVMe drive in a CFexpress Type A adapter.
- Playback fix.
- NRT XML: the clip's XML says the file's real size.

Each one is applied separately from the package, at your own risk.

## Quick start (Windows)

1. Download the zip from **Releases** and unzip it anywhere. Keep its folders as they are: the program finds the kit's files
   beside it.
2. Install the camera's USB driver once, with [Zadig](https://zadig.akeo.ie):
   - Options > List All Devices;
   - pick the camera;
   - choose libusb-win32;
   - Replace Driver.

   The first run switches the camera to service mode, where it shows up as a new device. Install the driver for that one too,
   then run again.
3. Start `app\dist\FX30\FX30.exe`.
4. In the app, pick the base (3.8K or 5.7K), the ratio and the quality. Set the camera as the app says, then click Apply.

From the source instead of the program:
1. Install Python 3.10 or later.
2. Run `windows\setup.cmd`.
3. Do the Zadig step above.
4. Run `windows\avvia_app.cmd`.

**macOS**
- Run `macos/setup.command`, then `macos/avvia_app.command`.
- No driver is needed: each run asks for your password.

**Linux**
- Run `linux/setup.sh` and `linux/installa-regola-udev.sh`, then `linux/avvia-app.sh`.

**Without a camera:** `--a-vuoto` runs every command as a dry run, and nothing is sent.

## Before you start

- **Firmware.** The camera's menu must show Ver. 6.01.
- **USB Connection Mode:** Mass Storage.
- **Battery:** charged.
- **Power Save:** Off.
- **Apply in Movie.** The package and the bands are applied with the camera in Movie.
- **Playback.** Never play open-gate clips back on the camera.
- **HDMI monitor:** set HDMI Info. Display to Off.
- **Going back to stock.** Take the battery out for 10 seconds. Do the same at the first odd sign: lines, wrong colours, black
  parts, a stop or a restart.

## What has run on a camera

Tested on one FX30, firmware 6.01, NTSC, in early December 2026:

- the 3.8K open gate at about 70 Mbit/s (U19), in one USB session;
- the 5.7K open gate at about 300, 150 and 70 Mbit/s;
- the 3.8K bands 1.90 and 2.40, with their screen step;
- the 5.7K band 2.66 (5760×2176) at 300 and 70 Mbit/s, with its screen step;
- the screen mark.

Everything else is built with the same rules and tested on the PC only. That includes the other bands, the optional steps, NRT XML
and the 1:1 below.

## Commands

The app runs the kit's own commands, and only those. The same commands run from the launchers in `windows/`. On a Mac they run
through the app.

| Part | Command | What it does |
|---|---|---|
| 3.8K with U19 | `fx30_apply.py apply --con-u19` (`open_gate_apply_u19.cmd`) | Open gate (L5, L16, L19, S16), then U19. U19: XAVC HS 4K 30M 4:2:0 records 3840×2560 4:2:2 10-bit at about 70 Mbit/s. |
| 5.7K bit rates | `fx30_apply.py apply --57 --con-150 --con-422-70` | On top of K19: R19 (50M at about 150 Mbit/s; Q19 for 4:2:0) and T19 (30M 4:2:0 recorded 4:2:2 at about 70 Mbit/s). |
| 3.8K bands | `fx30_apply.py band<c>` (`cinema_band_<c>_*.cmd`) | The band instead of the open gate: file 3840 wide at the band's ratio. |
| 5.7K bands | `fx30_apply.py band57-<c>` (`cinema_band57_<c>_*.cmd`) | File 5760 wide. The height is a multiple of 64, because on the 5.7K the encoder takes no other. |
| Screen mark | `fx30_apply.py mark-top`, `mark-bottom` | The 3:2 view at the top or the bottom of the rear screen. |
| Eject | `fx30_espelli.py --solo` | The camera leaves its USB screen, so Movie can be set with the cable in. |
| NRT XML | `fx30_apply.py nrt-xml` / `nrt-xml-putback` | A19 / A20, from the base kit's `contrib/fx30_nrt_xml`. Goes after the package, in the same power-on. |
| 1:1, 2560×2560 (test) | `fx30_apply.py square2560` / `square2560-putback` (`stretti_t2_*.cmd`) | A square file on the 3.8K base. Not in the app yet. |

This kit's code lives in its own modules (`fx30_steps_extra.py`, `fx30_cinema.py`, `fx30_fascia.py`, `fx30_espelli.py`,
`fx30_stretti.py`) and its own folders (`app/`, `windows/tools/fasce/`, `indicatore/`, `og70m/`, `cinema/`, `libs/`).

## Rebuilding the libraries

Every library rebuilds byte for byte from this repository, the base kit's and this kit's:

    python -m pip install ziglang==0.13.0
    python -I -B windows/tools/libs/build_libs.py --verify

`--verify` builds all of them in a temporary folder. It compares each one with `helper_fx30/` and with its pin.

The firmware is not needed. The libraries that call into the camera's `libsencore.so` link against `libsencore_stub.s`, a stand-in
with no code.

Where the designs and headers come from:
- the bands: `windows/tools/fasce/costruisci_fasce.py`;
- U19: `og70m/genera_og70m.py`;
- R19/Q19 and T19: `modding/fx30/build_bitrate57_fx30.py` and `build_chroma57_fx30.py`.

The input for U19, R19/Q19 and T19 is a read of the camera's encoder tables, which is not included here.

## Files of the base kit changed here

As GPL v3 section 5(a) asks, these are the base kit's files that this kit modifies (December 2026):

- **`fx30_run.py`:**
  - registers this kit's steps;
  - reads the bands and the screen mark in a check or dump.
- **`fx30_apply.py`:**
  - adds the 5.7K bit-rate, chroma and band commands, `--con-u19`, and U20 in `putback`;
  - hands the 3.8K band and mark commands over to `fx30_cinema.py`.
- **`helper/readcheck.c`:**
  - the level numbers of this kit's steps;
  - for J5 / J6, the code of levels 105 / 106.
- **`ct1_common.py`:**
  - a guard for the eject's SCSI commands;
  - no console window for the USB listing.
- **`README.md`:** now this file. The base kit's README is `README-BASE-KIT.md`.
- **`.gitignore`.**

## Credit and license

**Credit**
- The base kit is by ArcaneLantern, with the contributors credited in its README: t2r05, @resaviews, jeromykovatana, Maxim and
  Kwitglasses.
- It is built on [Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) by ma1co.

**License**
- This kit is GPL v3, like the base kit (`LICENSE`).
- Sony-PMCA-RE keeps its MIT license (`windows/tools/third_party/sony-pmca-re/LICENSE.txt`).
- The app's fonts are under the SIL Open Font License 1.1 (`app/font/OFL.txt`).

## Still to do

- **NRT XML and 1:1:** a clip from a camera still has to confirm them.
- **The app:** it has no "About" window with the license and the credits yet.
