# GTA: San Andreas (PC Port) for BattleXP G350 / dArkOSen — v1.3.1 (Map-Edge Crash & DXT1A Texture Fixes)

Native 64-bit ARM (`aarch64`) Linux build of [Almamu/gtasa-pc-matching](https://github.com/Almamu/gtasa-pc-matching) tuned for stock-clocked **BattleXP G350** (RK3326 quad-core Cortex-A35 @ 1296 MHz / Mali-G31 MP2 @ 520 MHz, 1 GB unified RAM) on **dArkOSen** (Debian Trixie, `glibc >= 2.34`).

> **Legal Notice:** No copyrighted Rockstar Games assets are included. You must supply your own copy of **Grand Theft Auto: San Andreas 1.0 (PC)**. The bundled `.bin` files in `ports/gtasa/shaders/` are compiled OpenGL ES shader binaries generated from GPL-3.0 RWMBR shader templates (and safely recompile automatically if run on a different GPU/driver).

## What's New in v1.3.1
- **Map-Edge Car Crash Fix (`S29`):**
  - Bounds-checks `CTheZones::ZonesVisited[10][10]` in `GetCurrentZoneLockedOrUnlocked()` and `SetCurrentZoneAsUnlocked()` (`zones.cpp`), preventing out-of-bounds writes past `[-3000, 3000)` from corrupting `Fx_c::AddDebris::debrisId` and crashing on the next vehicle impact.
  - Adds a defensive `debrisId &= 3;` guard in `Fx_c::AddDebris()` (`fx.cpp`).
- **DXT1A Texture Decoding Fix (`S30`):**
  - Fixes software DXT1A (`GL_UNSIGNED_SHORT_5_5_5_1`) decompression in RWMBR's `DXTTextureSwizzler.cpp` so opaque DXT1A blocks are properly converted from RGB565 to RGBA5551 and `color0 <= color1` transparent blocks are handled per the S3TC spec.
  - Fixes garbled/yellow textures on open-roof car interiors (`Blade`, `Savanna`, `Tornado`, `Broadway`) and broken bicycle wheels (`BMX`, `Mountain Bike`) on Mali-G31.

## Included from v1.3
- **SilentPatchSA Stability, Crash & Performance Fixes (`S1`–`S8`):**
  - Zero-initializes `CCollisionData` flags/shadow pointers in `CColModel::AllocateData` and initializes Skimmer wheel locals in `LoadVehicleObject`.
  - Two-pass `CObject::TryToFreeUpTempObjects` fixing vending-machine object-pool crashes, and deferred moving-list deletion in `CPed::DropEntityThatThisPedIsHolding` fixing gang-recruitment use-after-free crashes.
  - Persistent `72 KB` scratchpad in `StencilShadows` removing 3× per-frame heap `Malloc`/`Free` churn.
  - Fixes `CTimeCycle::Initialise` directional-light scaling & broken red countryside rain, AI accuracy `bInVehicle` checks, and car collision damaged-piece reporting (`GetPieceTypeB()`).
- **Faster Handheld Boot & Scaled 480×360 / 512×384 Fixes (`S9`–`S12`):**
  - Skips NVIDIA & EAX intro splashes on startup for faster handheld boot.
  - Scales gamepad auto-aim, heat-seeking rocket, and co-op crosshairs to resolution (crisp at `480×360` and `512×384`).
  - Re-initializes `HeatHazeFX` on resolution change, scales underwater ripple frequency, corona flares, `CFont::GetTextRect` padding, `PrintMap` text wraps, and keeps Mission Title / Mission Passed durations consistent across resolutions.
- **SilentPatchSA Mission, Script, Vehicle & Audio Fixes (`S13`–`S25`):**
  - Fixes the Gym glitch (`COMMAND_GET_CURRENT_DATE`), `COMMAND_CREATE_BIRDS` skylight bird coordinates, RC vehicle world streaming LODs (Supply Lines), impound garage behavior, double vehicle explosions, garage paint-job preservation, nitrous reverse recharge, passenger-side carjacking, End of the Line neutral-zone CJ clones, double-precision audio timing (dancing minigames), and New Game state resets.
  - Alignment-safe SCM mission & savegame bytecode fixes for Basketball, Quadruple Stunt Bonus, Sweet's Girl, Mountain Cloud Boys, Ice Cold Killa, Driving/Bike School Blackboard cones, Air Raid, Supply Lines, and Beefy Baron.
- **PS2 Visual Restorations (`S26`–`S28`):**
  - Restores PS2 sun glare, PS2 corona rotation, wet road reflections (`RefFix`), white shooting stars, and static/stored shadow alpha testing.
  - Fixes dual rear wheels (`Yosemite`, `Tanker`, etc.), Hunter glass door rendering, blurred spinning helicopter rotors & plane propellers (excluding Maverick/Skimmer), and directional lighting on detached flying car components.
- **All v1.2 optimizations preserved:** PGO + ThinLTO (`-mcpu=cortex-a35`), persistent Mali-G31 shader cache with 143 pre-warmed `.bin` shaders, `64 MB` streaming budget, Mali `r13p0` `es2TexPool = 0` crash fix, lock-free SPSC `RenderQueue` (`4 MB`), `GTASA_PORT_NO_GAMMA=1` direct swap + `glInvalidateFramebuffer`, OpenAL Soft `alsoft.conf` + `GTASA_PORT_EAX=0`, `480×360` & `512×384` modes, Low-FX volumetric cloud skip, PS2 Classic `controls.ini`, debounced `Start → ESC`, `Select + Start` / `FN + X` clean quit, and `SDL_INIT_HAPTIC` rumble. *(Clean user build — no debug/cheat HUD overlays included.)*

## Quick Install / Upgrade
- **Fresh install:** Extract **`gtasa-battlexp-g350-darkosen-v1.3.1.zip`** so `ports/` merges onto your SD card (`/roms/ports/` or `/roms2/ports/`), then copy `anim/`, `audio/`, `data/`, `models/`, `text/`, and `stream.ini` from your own **GTA:SA 1.0 (PC)** install into `ports/gtasa/data/`.
- **Upgrading from v1.2 / v1.3:** Replace `ports/gtasa/gta_sa` and `ports/gtasa/gta_sa.symbols.txt` from the zip (your saves in `userdata/`, shader cache in `shaders/`, `controls.ini`, and game files in `data/` stay untouched).
- **Upgrading from v1.1:** Replace `ports/Grand Theft Auto - San Andreas.sh`, `ports/gtasa/gta_sa`, `ports/gtasa/gta_sa.symbols.txt`, and copy `ports/gtasa/alsoft.conf` and `ports/gtasa/shaders/` from the zip.

## Recommended In-Game Settings (Stock Clocks)
- **Options → Controller Setup → Configuration:** `Joypad` *(enables Auto-Aim & right-stick camera on foot)*
- **Options → Display Setup → Advanced:**
  - **Resolution:** `480 x 360` *(maximum FPS — ~35–41+ FPS avg)* or `512 x 384` *(sharper 80% scale)*
  - **Visual FX Quality:** `Low`
  - **Draw Distance:** `20%–35%`
  - **Anti-Aliasing:** `Off` · **Mip Mapping:** `On` · **Frame Limiter:** `Off` *(or `On` for steady 30 FPS pacing)*

## Source & License
- Built from [Almamu/gtasa-pc-matching](https://github.com/Almamu/gtasa-pc-matching) (**GPL-3.0**, see `LICENSE`).
- SilentPatchSA fixes adapted from [CookiePLMonster/SilentPatch](https://github.com/CookiePLMonster/SilentPatch) (**MIT License**, Copyright (c) 2024 Adrian Zdanowicz, see `LICENSE_SILENTPATCH.txt`).
- Full G350 patch script (`apply_g350_patch.py`, including `--pgo-gen` / `--pgo-use` support) is attached and mirrored in `patches/` for GPL-3.0 compliance and reproducibility.
