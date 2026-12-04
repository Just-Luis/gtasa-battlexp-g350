# GTA: San Andreas (PC Port) for BattleXP G350 / dArkOSen — v1.0

Native 64-bit ARM (`aarch64`) Linux build of [Almamu/gtasa-pc-matching](https://github.com/Almamu/gtasa-pc-matching) ready to drag-and-drop onto **BattleXP G350** (RK3326 / Mali-G31) running **dArkOSen** (Debian Trixie, `glibc >= 2.34`).

> **Legal Notice:** No copyrighted Rockstar Games assets are included. You must provide your own copy of **Grand Theft Auto: San Andreas 1.0 (PC)**.

## Highlights
- Native `aarch64` OpenGL ES 2 (Mali-G31 KMSDRM) + OpenAL Soft 1.23.1 (ALSA) build — ~250 MB RAM footprint
- Authentic **PS2 Classic** gamepad layout out of the box (with **Auto-Aim / Lock-On** enabled in Joypad mode)
- Editable `ports/gtasa/controls.ini` for easy 1-to-1 remapping on PC
- Native **Start** → Pause Menu (debounced), D-Pad/A/B menu navigation, and **Select + Start** / **FN + X** clean quit
- SDL2 haptic/rumble wired to `CPad::StartShake`

## Quick Install
1. Download **`gtasa-battlexp-g350-darkosen-v1.0.zip`** and extract `ports/` onto your SD card (`/roms/ports/` or `/roms2/ports/`).
2. Copy `anim/`, `audio/`, `data/`, `models/`, and `text/` from your own **GTA:SA 1.0 (PC)** install into `ports/gtasa/data/`.
3. Launch **Grand Theft Auto - San Andreas** from **Ports** on your BattleXP G350.
4. *(Recommended)* In **Options → Display Setup → Advanced**, set **Visual FX Quality** to **Low** and lower **Draw Distance** to ~25–35% for smooth performance on stock clocks.

## Source & License
- Built from [Almamu/gtasa-pc-matching](https://github.com/Almamu/gtasa-pc-matching) (GPL-3.0).
- The G350 controller & rumble patch script (`apply_g350_patch.py`) is attached for GPL-3.0 compliance and reproducibility.
