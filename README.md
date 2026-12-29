# GTA: San Andreas (PC Port) for BattleXP G350 / DavOS, dArkOS, Knulli & muOS — v2.0.1 (Compatibility Hotfix)

Native 64-bit ARM (`aarch64`) Linux build of [Almamu/gtasa-pc-matching (`sa_modern`)](https://github.com/Almamu/gtasa-pc-matching) tuned for stock-clocked **BattleXP G350** (RK3326 quad-core Cortex-A35 / Mali-G31 MP2 @ 520 MHz, 1 GB unified RAM) and other RK3326 / H700 handhelds (`glibc >= 2.34`).

> **Legal Notice:** No copyrighted Rockstar Games assets are included. You must supply your own copy of **Grand Theft Auto: San Andreas 1.0 (PC)**. `models/padbtns.txd` is the open-source controller glyph texture dictionary from `sa_modern`. The bundled `.bin` files in `ports/gtasa/shaders/` are compiled OpenGL ES shader binaries generated from GPL-3.0 RWMBR shader templates (and safely recompile automatically if run on a different GPU/driver).

## What's Fixed in v2.0.1

- **Fixed Automatic Vulkan → OpenGL ES 2 Fallback (`Grand Theft Auto - San Andreas.sh`):**
  - Updated the launcher's fallback detection to match `sa_modern`'s `"The Vulkan renderer could not start."` message (fixing the broken fallback on official **dArkOS**, **ArkOS**, and other GLES2-only OSes).
- **Fixed Missing `libvulkan.so.1` Crash (`exit status 127`) on Non-Vulkan OSes (Knulli / Linux 4.4.189):**
  - Bundled a fallback `aarch64` Khronos Vulkan loader (`ports/gtasa/libs-fallback/libvulkan.so.1`, Apache-2.0) that is **only** added to `LD_LIBRARY_PATH` when the OS has no system `libvulkan.so.1`, allowing Knulli / PAN4ELEC / older ArkOS to start cleanly and go straight to GLES2 while Vulkan OSes (DavOS, dArkOS4Clone, ArcherOS, muOS) continue using their native system loader.
- **Fixed Missing `libsndio.so.7` on Latest dArkOS:**
  - Bundled `libsndio.so.7`, `libbsd.so.0`, and `libmd.so.0` (`aarch64`, Debian Bookworm) in `ports/gtasa/libs/` so `libopenal.so.1` loads cleanly without manual library copies.
- **Bundled Native Handheld Button Prompts (`ports/gtasa/data/models/padbtns.txd`):**
  - Included `sa_modern`'s `models/padbtns.txd` in the zip so native controller button glyphs work out of the box (no longer falling back to PC key names).
- **Crash Report Hardening (`apply_g350_patch_v2.py`):**
  - Added a patch for `crash_report.cpp` to write the minimal crash header (signal, fault address, PC, diagnostics) before `backtrace()`, ensuring `crash-*.txt` is still created even if a fault occurs inside stripped `libmali.so`.

## Highlights from v2.0
- **54.16 avg FPS / 57.34 median FPS / 43.54 p5 / 36.48 p1** at native `640×480` (VSync ON) on BattleXP G350 (DavOS / Mali-G31 `g29p1` Vulkan 1.3), `99.5%` of frames ≥ 30 FPS, `0` crashes, `0` runtime shader compiles.
- **FP16 (`mediump`) Vulkan Fragment Shaders** with `highp` FP32 vertex/UV/depth/fog precision and **2,860 embedded SPIR-V modules** (`0` `libshaderc` dependency).
- **Cached `UNIFORM_BUFFER_DYNAMIC` Descriptor Pools**, **POD Pipeline Cache**, **TBDR `LOAD_OP_CLEAR`**, **Direct `vkCmdBlitImage` Present**, **16-Bit Vulkan DXT Decompression (`S32`)**, and **16 MiB Vulkan Memory Pools**.
- **ARM64 NEON `RwMatrixMultiply` & `RwV3dTransformPoints`**, **Halved Skinned Bone UBO (`RQMaxBones = 64`)**, **`POSIX_FADV_RANDOM` SD streaming**, and **all SilentPatchSA & PS2 visual fixes**.

## Quick Install / Upgrade
- **Fresh install:** Extract **`gtasa-battlexp-g350-darkosen-v2.0.1.zip`** so `ports/` merges onto your SD card (`/roms/ports/`, `/roms2/ports/`, or `/userdata/roms/ports/`), then install **GTA:SA 1.0 (PC)** on a PC and copy `anim/`, `audio/`, `data/`, `models/`, `text/`, and `stream.ini` from the **installed** game folder into `ports/gtasa/data/` *(do not overwrite `ports/gtasa/data/models/padbtns.txd`)*.
- **Upgrading from v2.0:** Extract the zip over your existing `ports/` folder (your saves in `userdata/`, `controls.ini`, and PC game files in `data/` stay untouched).

## Troubleshooting
- **Mali-G31 `r20p0` / muOS (GLES2) crash during loading:** Delete `ports/gtasa/userdata/cache/gl/` and add `export GTASA_PORT_GL_CACHE=0` to `Grand Theft Auto - San Andreas.sh`.
- **Force renderer manually:** Set `export GTASA_RENDERER=gles2` or `export GTASA_RENDERER=vulkan` in `Grand Theft Auto - San Andreas.sh`.
- **PC DVD ISO only shows `audio/`:** On the original PC DVD/ISO, the other folders are packed inside InstallShield `.cab` archives — run `setup.exe` on Windows first, then copy the folders from the installed `GTA San Andreas` directory.

## Source & License
- Built from [Almamu/gtasa-pc-matching](https://github.com/Almamu/gtasa-pc-matching) (**GPL-3.0**, see `LICENSE`).
- SilentPatchSA fixes adapted from [CookiePLMonster/SilentPatch](https://github.com/CookiePLMonster/SilentPatch) (**MIT License**, Copyright (c) 2024 Adrian Zdanowicz, see `LICENSE_SILENTPATCH.txt`).
- Full reproducible G350 v2.0.1 patch script (`apply_g350_patch_v2.py`) is in `patches/` for GPL-3.0 compliance.
