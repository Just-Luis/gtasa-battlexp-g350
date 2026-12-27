# GTA: San Andreas (PC Port) for BattleXP G350 / DavOS & dArkOSen — v1.4.1 (16-Bit Vulkan DXT Optimization)

Native 64-bit ARM (`aarch64`) Linux build of [Almamu/gtasa-pc-matching](https://github.com/Almamu/gtasa-pc-matching) tuned for stock-clocked **BattleXP G350** (RK3326 quad-core Cortex-A35 @ 1296 MHz / Mali-G31 MP2 @ 520 MHz, 1 GB unified RAM) on **DavOS** (Linux 5.10, Mali `g29p1` Vulkan 1.3) and **dArkOSen** (Debian Trixie, `glibc >= 2.34`).

> **Legal Notice:** No copyrighted Rockstar Games assets are included. You must supply your own copy of **Grand Theft Auto: San Andreas 1.0 (PC)**. The bundled `.bin` files in `ports/gtasa/shaders/` are compiled OpenGL ES shader binaries generated from GPL-3.0 RWMBR shader templates (and safely recompile automatically if run on a different GPU/driver).

## What's New in v1.4.1
- **16-Bit Vulkan DXT Decompression (`S32`):**
  - On GPUs without hardware BC1–BC3 (such as Mali-G31), [RQVKTexture.cpp](https://github.com/Just-Luis/gtasa-battlexp-g350/blob/main/patches/apply_g350_patch.py) now decompresses DXT1/DXT1A/DXT3/DXT5 directly into hardware-sampled **16-bit** Vulkan formats (`VK_FORMAT_R5G6B5_UNORM_PACK16`, `VK_FORMAT_R5G5B5A1_UNORM_PACK16`, `VK_FORMAT_R4G4B4A4_UNORM_PACK16`) instead of 32-bit `R8G8B8A8_UNORM`.
  - Halves texture memory bandwidth, doubles effective L2 texture cache capacity, cuts streaming upload copies in half, and saves ~50% GPU texture RAM.
  - **Benchmarked on BattleXP G350 (DavOS / Mali-G31 `g29p1`, ~3-minute uncapped gameplay):**
    - **Vulkan 16-bit DXT (v1.4.1):** **52.9 avg FPS** · **53 median** · **38 p5 lows** · **35 min FPS** · `10.31 ms/frame` · **0% of seconds below 33 FPS**
    - **Vulkan 32-bit DXT (v1.4):** 47.2 avg FPS · 46 median · 31 p5 lows · 14 min FPS · `12.12 ms/frame` · 5.5% below 33 FPS
    - **GLES2 (v1.3.1):** 39.3 avg FPS · 34 median · 20 p5 lows · 14 min FPS · `14.95 ms/frame` · 44% below 33 FPS
    - **Total gain vs. GLES2:** **+34.6% avg FPS**, **+55.9% median FPS**, **+90% higher lows**, and **never drops below 35 FPS**.

## Included from v1.4
- **Mali-G31 Vulkan 1.3 Renderer with Automatic GLES2 Fallback (`S31`):**
  - Implements a per-frame `VkDescriptorPool` fallback in RWMBR's Vulkan backend (`RQVKDevice.cpp`, `RQVKState.cpp`, `render_check_vulkan.cpp`), allowing Vulkan 1.3 to run on ARM proprietary Mali-G31 (`libmali` `g29p1`) drivers that do not expose `VK_KHR_push_descriptor`.
  - Embeds all **2,858 precompiled SPIR-V shader modules** (`vk_spirv_table.cpp`, 754 KB LZ77-packed) directly in `gta_sa` — zero `libshaderc` runtime dependency and zero runtime GLSL-to-SPIR-V compile stutters, plus persistent `VkPipelineCache` in `userdata/cache/vulkan/`.
  - **Benchmarked on BattleXP G350 (DavOS / Mali-G31 `g29p1`, ~3-minute uncapped gameplay):**
    - **Vulkan 1.3:** **47.2 avg FPS** · **46 median** · **31 p5 lows** · `12.12 ms/frame` · only 5.5% of seconds below 33 FPS (cleanly VSync-capped at 60 Hz)
    - **GLES2:** 39.3 avg FPS · 34 median · 20 p5 lows · `14.95 ms/frame` · 44% of seconds below 33 FPS
    - **Result:** **+20% avg FPS**, **+35% median FPS**, **+55% higher lows**, and **3× lower swap wait**.
  - **Smart Launcher (`Grand Theft Auto - San Andreas.sh`):** Defaults to **Vulkan** on Vulkan 1.3 drivers (DavOS / `g29p1`) and **automatically falls back to GLES2** on older drivers (dArkOSen / Linux 4.4 `r13p0`). Override manually with `GTASA_RENDERER=gles2` or `GTASA_RENDERER=vulkan`.

## Included from v1.3.1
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
- **Fresh install:** Extract **`gtasa-battlexp-g350-darkosen-v1.4.1.zip`** so `ports/` merges onto your SD card (`/roms/ports/` or `/roms2/ports/`), then copy `anim/`, `audio/`, `data/`, `models/`, `text/`, and `stream.ini` from your own **GTA:SA 1.0 (PC)** install into `ports/gtasa/data/`.
- **Upgrading from v1.4:** Replace `ports/gtasa/gta_sa` and `ports/gtasa/gta_sa.symbols.txt` from the zip.
- **Upgrading from v1.2 / v1.3 / v1.3.1:** Replace `ports/Grand Theft Auto - San Andreas.sh`, `ports/gtasa/gta_sa`, and `ports/gtasa/gta_sa.symbols.txt` from the zip (your saves in `userdata/`, shader cache in `shaders/`, `controls.ini`, and game files in `data/` stay untouched).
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
