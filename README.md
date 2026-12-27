# GTA: San Andreas (PC Port) for BattleXP G350 / DavOS & dArkOSen — v2.0 (FP16 Vulkan 1.3 + NEON + TBDR Overhaul)

Native 64-bit ARM (`aarch64`) Linux build of [Almamu/gtasa-pc-matching (`sa_modern`)](https://github.com/Almamu/gtasa-pc-matching) tuned for stock-clocked **BattleXP G350** (RK3326 quad-core Cortex-A35 / Mali-G31 MP2 @ 520 MHz, 1 GB unified RAM) on **DavOS** (Linux 5.10, Mali `g29p1` Vulkan 1.3) and **dArkOSen** (Debian Trixie, `glibc >= 2.34`).

> **Legal Notice:** No copyrighted Rockstar Games assets are included. You must supply your own copy of **Grand Theft Auto: San Andreas 1.0 (PC)**. The bundled `.bin` files in `ports/gtasa/shaders/` are compiled OpenGL ES shader binaries generated from GPL-3.0 RWMBR shader templates (and safely recompile automatically if run on a different GPU/driver).

## What's New in v2.0

### Real-Hardware Benchmark (BattleXP G350, DavOS / Mali-G31 `g29p1`, `640×480`, VSync ON / 60 Hz)
Tested across a full **New Game → Intro Cutscene → First Mission (*Big Smoke / Sweet & Kendl* BMX chase) → Safehouse Save** run (`16,989` frames, `0` errors, `0` runtime shader compiles):
- **54.16 avg FPS** (`18.46 ms/frame`) · **57.34 median FPS** · **46.25 p10** · **43.54 p5** · **36.48 p1**
- **99.5% of frames ≥ 30 FPS** · **98.0% ≥ 40 FPS** · **78.5% ≥ 50 FPS** · **50.9% locked at 60 Hz**
- **-26.7% GPU swap/present wait** (`383.4 → 281.1 ms/s`) · **-19.0% main-thread wait** (`470.2 → 380.8 ms/s`) · **+58.4% RenderQueue idle headroom** (`131.2 → 207.8 ms/s`)

### 1. Rebased on Latest `sa_modern` + Original PC 1.0 Menu Parity
- Rebased cleanly onto upstream `sa_modern-main` with ThinLTO + Profile-Guided Optimization (`-mcpu=cortex-a35`) across all game, RenderWare, and renderer targets.
- Restores original PC 1.0 Display Setup → Advanced menu layout (keeps Frame Limiter multi-FPS selector & Controller Vibration; strips extra VSync/Smooth Gradients/Discord rows; forces 8-bit PC render targets for 50% less Mali-G31 RT bandwidth; stubs Discord RPC).
- Preserves native handheld button glyphs (`padbtns.txd`), `FN+R1` screenshots, PS2 Classic `controls.ini`, and Map marker behavior.

### 2. Deep Mali-G31 Vulkan 1.3 Optimizations
- **FP16 (`mediump` / `RelaxedPrecision`) Fragment Shaders:** Emits `precision mediump float;` in Vulkan fragment shaders while keeping **all vertex math**, `gl_Position`, **all UV/reflection/depth/fog varyings** at `highp` FP32 — unlocking Mali-G31 Bifrost's **2× FP16 ALU throughput** with zero UV shimmer or fog banding. All **2,860 precompiled SPIR-V modules** are embedded in `gta_sa` (`0` `libshaderc` dependency).
- **Cached `UNIFORM_BUFFER_DYNAMIC` Descriptor Pools & POD Pipeline Cache:** Eliminates per-draw `std::string` heap allocations / `std::map` lookups with a zero-alloc `PipelineKeyPod` hash table + 1-entry fast path, caches `VkDescriptorSet`s per frame via `UNIFORM_BUFFER_DYNAMIC` (skipping redundant `vkAllocateDescriptorSets` / `vkUpdateDescriptorSets` on Mali-G31), and caches bound VBOs/IBOs.
- **Mali-G31 TBDR `LOAD_OP_CLEAR` & Direct `vkCmdBlitImage` Present:** Folds full-target clears into `VK_ATTACHMENT_LOAD_OP_CLEAR` (eliminating wasted tile-memory DRAM loads) and replaces the full-screen present shader pass with a hardware Y-flipped `vkCmdBlitImage` (auto-falling back when gamma/FXAA is active).
- **16-Bit Vulkan DXT Decompression (`S32`) & 16 MiB Memory Pools:** Decompresses DXT1/1A/3/5 into 16-bit hardware-sampled formats (`R5G6B5`/`R5G5B5A1`/`R4G4B4A4`) and caps Vulkan memory pool blocks at `16 MiB` (`18` peak blocks, zero ZRAM pressure on 1 GB unified RAM).

### 3. ARM64 CPU, Audio & SD Streaming Optimizations
- **ARM64 NEON `RwMatrixMultiply` & `RwV3dTransformPoints`:** Vectorized (`vfmaq_laneq_f32` / `vfmaq_n_f32`) RenderWare matrix and point transforms for ped skinning, vehicles, and world hierarchy updates (aliasing-safe, preserves `flags`/padding).
- **Renderer/RenderWare FMA (`-ffp-contract=fast`):** Enables single-cycle ARM64 `FMADD`/`FMLA` strictly on renderer & RenderWare targets while keeping `gtasa_game` at `-ffp-contract=off` for x86 physics determinism.
- **Halved Skinned Bone UBO (`RQMaxBones = 64`):** Matches `CLOTHES_MAX_BONES`, cutting skinned ped uniform buffer copies in half while keeping all vanilla peds, CJ outfits, and cutscenes on GPU skinning.
- **SD-Card Streaming & OpenAL Tuning:** Adds `POSIX_FADV_RANDOM` on `.img` archives (`cdstream_linux.cpp`) to stop wasteful 128 KB SD read-ahead on random seeks, and tunes `alsoft.conf` to `32000 Hz` / `linear` (`GTASA_PORT_EAX=0`).
- **All SilentPatchSA (`S1`, `S4`, `S13`, `S17b`, `S23`, `S25`, `S27`, `S30`) & Handheld Fixes Preserved:** Includes 4 MB lock-free SPSC `RenderQueue`, `64 MB` streaming budget, Low-FX volumetric cloud skip, persistent 72 KB StencilShadows scratchpad, `480×360` & `512×384` scaled 4:3 modes, `SDL_INIT_HAPTIC` rumble, debounced `Start → ESC`, `Select+Start` / `FN+X` clean quit, and automatic Vulkan → GLES2 fallback on older drivers. *(Clean user release — no debug/cheat HUD overlays included.)*

## Quick Install / Upgrade
- **Fresh install:** Extract **`gtasa-battlexp-g350-darkosen-v2.0.zip`** so `ports/` merges onto your SD card (`/roms/ports/` or `/roms2/ports/`), then copy `anim/`, `audio/`, `data/`, `models/`, `text/`, and `stream.ini` from your own **GTA:SA 1.0 (PC)** install into `ports/gtasa/data/`.
- **Upgrading from v1.4 / v1.4.1:** Replace `ports/Grand Theft Auto - San Andreas.sh`, `ports/gtasa/gta_sa`, `ports/gtasa/gta_sa.symbols.txt`, and `ports/gtasa/alsoft.conf` from the zip (your saves in `userdata/`, `controls.ini`, and game files in `data/` stay untouched).
- **Upgrading from v1.1–v1.3.1:** Replace the files above and ensure `ports/gtasa/shaders/` and `ports/gtasa/libs/` are copied from the zip.

## Recommended In-Game Settings (Stock Clocks)
- **Options → Controller Setup → Configuration:** `Joypad` *(enables Auto-Aim & right-stick camera on foot)*
- **Options → Display Setup → Advanced:**
  - **Resolution:** `640 x 480` *(native crisp 4:3 — 54+ avg / 57+ med FPS on Vulkan 1.3)* or `480 x 360` *(maximum headroom on GLES2)*
  - **Visual FX Quality:** `Low`
  - **Draw Distance:** `20%–35%`
  - **Anti-Aliasing:** `Off` · **Mip Mapping:** `On` · **Frame Limiter:** `Off` *(or `30 FPS` for locked 30 pacing)*

## Source & License
- Built from [Almamu/gtasa-pc-matching](https://github.com/Almamu/gtasa-pc-matching) (**GPL-3.0**, see `LICENSE`).
- SilentPatchSA fixes adapted from [CookiePLMonster/SilentPatch](https://github.com/CookiePLMonster/SilentPatch) (**MIT License**, Copyright (c) 2024 Adrian Zdanowicz, see `LICENSE_SILENTPATCH.txt`).
- Full reproducible G350 v2.0 patch script (`apply_g350_patch_v2.py`, supporting `--pgo-gen`, `--pgo-use`, and `--cheat-ui`) is attached and mirrored in `patches/` for GPL-3.0 compliance.
