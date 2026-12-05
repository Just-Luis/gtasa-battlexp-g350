# GTA: San Andreas (PC Port) for BattleXP G350 / dArkOSen — v1.2 (PGO + Mali-G31 Optimization Update)

Native 64-bit ARM (`aarch64`) Linux build of [Almamu/gtasa-pc-matching](https://github.com/Almamu/gtasa-pc-matching) tuned for stock-clocked **BattleXP G350** (RK3326 quad-core Cortex-A35 @ 1296 MHz / Mali-G31 MP2 @ 520 MHz, 1 GB unified RAM) on **dArkOSen** (Debian Trixie, `glibc >= 2.34`).

> **Legal Notice:** No copyrighted Rockstar Games assets are included. You must supply your own copy of **Grand Theft Auto: San Andreas 1.0 (PC)**. The bundled `.bin` files in `ports/gtasa/shaders/` are compiled OpenGL ES shader binaries generated from GPL-3.0 RWMBR shader templates (and safely recompile automatically if run on a different GPU/driver).

## What's New in v1.2
- **Profile-Guided Optimization (PGO) + ThinLTO across Engine & Renderer:** Built with a real BattleXP G350 gameplay profile (`-fprofile-use` + `-flto=thin` + `-mcpu=cortex-a35` across game, RenderWare, third-party, platform, and renderer), shrinking the binary from `8.5 MB` to `7.6 MB` and cutting CPU load from `~38–40%` down to `~26–33%` at stock clocks.
- **Persistent Mali-G31 Shader Binary Cache + 143 Pre-Warmed Shaders:** Uses `glProgramBinary` / `glGetProgramBinary` (`ports/gtasa/shaders/`) and ships with **143 pre-compiled Mali-G31 `.bin` shaders** so first-time G350 players skip `56 ms – 1,441 ms` shader-compilation stutters.
- **Direct Swap Path (`GTASA_PORT_NO_GAMMA=1`) + Redundant Fullscreen Clear Skip:** Bypasses the per-frame gamma double-copy, ~28 synchronous `glGet*` queries, and full-screen brightness shader, plus skips redundant FBO 0 clears on 4:3 displays. *(In-game Brightness slider is bypassed; use the G350's hardware brightness buttons, or set `GTASA_PORT_NO_GAMMA=0` in the launcher script to re-enable.)*
- **Mali-G31 Tile-Based Depth/Stencil Discard (`glInvalidateFramebuffer`):** Discards `backFramebuffer` depth and stencil attachments before resolve/blit so Mali-G31 skips unnecessary LPDDR3 tile write-back every frame.
- **Lock-Free SPSC `RenderQueue` + `4 MB` Command Buffer:** Eliminates thousands of per-command mutex lock/unlocks per second and prevents mid-frame synchronous flushes during heavy scenes and texture uploads.
- **`64 MB` Streaming Memory Budget + Mali-G31 `r13p0` Crash Fix (`es2TexPool = 0`):** Keeps unified RAM plateaued safely around `390–495 MB` (`300+ MB` free, eliminating ZRAM swap freezes) and disables legacy texture-ID recycling to prevent Mali Bifrost `r13p0` texture-redefinition crashes while freeing an extra `4–8 MB` of RAM.
- **OpenAL Soft Audio Tuning (`alsoft.conf` + `GTASA_PORT_EAX=0`):** Eliminates ALSA `mmap commit error: Broken pipe` underruns and removes software EAX 4.0 reverb DSP overhead.
- **All v1.1 features preserved:** `480×360` & `512×384` scaled 4:3 render modes, Low-FX volumetric cloud skip, 1-to-1 PS2 Classic `controls.ini`, debounced `Start → ESC`, `Select + Start` & `FN + X` clean quit, and `SDL_INIT_HAPTIC` rumble.

## Quick Install / Upgrade
- **Fresh install:** Extract **`gtasa-battlexp-g350-darkosen-v1.2.zip`** so `ports/` merges onto your SD card (`/roms/ports/` or `/roms2/ports/`), then copy `anim/`, `audio/`, `data/`, `models/`, and `text/` from your own **GTA:SA 1.0 (PC)** install into `ports/gtasa/data/`.
- **Upgrading from v1.1:** Replace `ports/Grand Theft Auto - San Andreas.sh`, `ports/gtasa/gta_sa`, `ports/gtasa/gta_sa.symbols.txt`, and copy the new `ports/gtasa/alsoft.conf` and `ports/gtasa/shaders/` folder from the zip (your saves in `userdata/` and game files in `data/` stay untouched).

## Recommended In-Game Settings (Stock Clocks)
- **Options → Controller Setup → Configuration:** `Joypad` *(enables Auto-Aim & right-stick camera on foot)*
- **Options → Display Setup → Advanced:**
  - **Resolution:** `480 x 360` *(maximum FPS — ~35–41+ FPS avg)* or `512 x 384` *(sharper 80% scale)*
  - **Visual FX Quality:** `Low`
  - **Draw Distance:** `20%–35%`
  - **Anti-Aliasing:** `Off` · **Mip Mapping:** `On` · **Frame Limiter:** `Off` *(or `On` for steady 30 FPS pacing)*

## Source & License
- Built from [Almamu/gtasa-pc-matching](https://github.com/Almamu/gtasa-pc-matching) (GPL-3.0).
- Full G350 patch script (`apply_g350_patch.py`, including `--pgo-gen` / `--pgo-use` support) is attached and mirrored in `patches/` for GPL-3.0 compliance and reproducibility.
