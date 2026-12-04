# GTA: San Andreas (PC Port) for BattleXP G350 / dArkOSen — v1.1 (Performance Update)

Native 64-bit ARM (`aarch64`) Linux build of [Almamu/gtasa-pc-matching](https://github.com/Almamu/gtasa-pc-matching) optimized for the **BattleXP G350** (RK3326 Cortex-A35 / Mali-G31) on **dArkOSen** (Debian Trixie, `glibc >= 2.34`).

> **Legal Notice:** No copyrighted Rockstar Games assets are included. You must supply your own copy of **Grand Theft Auto: San Andreas 1.0 (PC)**.

## What's New in v1.1
- **Cortex-A35 + ThinLTO optimization (`-mcpu=cortex-a35 -flto=thin`):** Tuned specifically for the RK3326's in-order Cortex-A35 cores with cross-unit inlining (~6,000 functions inlined across game & RenderWare code).
- **Scaled internal resolutions in Display Setup (`480×360` and `512×384`):** Pick `480 x 360` (75% — **44% fewer pixels** for Mali-G31) or `512 x 384` (80% — **36% fewer pixels**) directly inside **Options → Display Setup → Advanced → Resolution**, cleanly upscaled fullscreen to 640×480!
- **Volumetric clouds disabled on Visual FX: Low:** Eliminates heavy transparent alpha overdraw in Los Santos when playing on Low FX.
- **Verified PS2 Classic controls + `controls.ini` + debounced Start menu + `SDL_INIT_HAPTIC` rumble.**

## Quick Install / Upgrade
- **Fresh install:** Extract **`gtasa-battlexp-g350-darkosen-v1.1.zip`** so `ports/` merges onto your SD card (`/roms/ports/` or `/roms2/ports/`), then copy `anim/`, `audio/`, `data/`, `models/`, and `text/` from your own **GTA:SA 1.0 (PC)** install into `ports/gtasa/data/`.
- **Upgrading from v1.0:** Just replace `ports/gtasa/gta_sa` (and `gta_sa.symbols.txt`) from the zip.

## Recommended In-Game Settings (Stock Clocks)
- **Options → Controller Setup → Configuration:** `Joypad` *(enables Auto-Aim & right-stick camera on foot)*
- **Options → Display Setup → Advanced:**
  - **Resolution:** `512 x 384` *(or `480 x 360` for maximum FPS)*
  - **Visual FX Quality:** `Low`
  - **Draw Distance:** `20%–35%`
  - **Anti-Aliasing:** `Off` · **Mip Mapping:** `On` · **Frame Limiter:** `30` (or `25`)

## Source & License
- Built from [Almamu/gtasa-pc-matching](https://github.com/Almamu/gtasa-pc-matching) (GPL-3.0).
- Full G350 patch script (`apply_g350_patch.py`) is attached for GPL-3.0 compliance and reproducibility.
