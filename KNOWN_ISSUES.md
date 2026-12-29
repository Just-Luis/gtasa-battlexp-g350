# RG40XX H / muOS (`Mali-G31 r20p0`, GLES2) — Issues, Root Causes & Fixes

**Reported by:** `eastercake_` (Reddit)
**Device / OS:** Anbernic RG40XX H (Allwinner H700, ARM64) · muOS 2612 SUPERNOVA · Linux `4.9.170`
**GPU / Driver:** ARM Mali-G31 · `OpenGL ES 3.2 v1.r20p0-01rel0` · SDL `2.28.5` (`mali` video driver) · Renderer: `gles2`
**Build:** v2.0 (`sa_modern-main` rebase)

---

## Issue 1: Segmentation Fault (Exit 139) During Game Loading (No Crash Log in `userdata/`)

### Symptoms
- Game boots through splash screen and Main Menu, then crashes with `Segmentation fault` (`exit status: 139`) during game loading.
- No `crash-*.txt` file is written to `userdata/`.
- Log ends right after:
  ```text
  renderer: GL program binaries in /mnt/sdcard/ports/gtasa/userdata/cache/gl/1e0b111fad27fc1f
  pad glyphs: no models/padbtns.txd (the release's data files have it): the pads' buttons are named as PC names them
  diagnostics: gta_sa arm64 (64-bit), SDL 2.28.5 (mali), renderer OpenGL: OpenGL ES 3.2 v1.r20p0-01rel0..., ARM, Mali-G31; smooth gradients: dither only (no GL_EXT_texture_norm16); Vulkan loader 1.4.372, not used
  controls: loaded controls.ini
  pad glyphs: prompts for the pad (generic)
  Segmentation fault "$GAMEDIR/gtasa" --data "$GAMEDIR/data"
  exit status: 139
  ```

### Root Causes
1. **Why no `crash-*.txt` was generated (`crash_report.cpp`):**
   - `PortCrashReportInstall` installs `CrashHandler` for `SIGSEGV` with `SA_SIGINFO | SA_ONSTACK` (no `SA_NODEFER`).
   - `CrashHandler` calls `backtrace(crash.frames, MAX_FRAMES)` **before** opening/writing `crash-*.txt` (`port/linux/platform/crash_report.cpp`).
   - When a crash occurs inside stripped proprietary `libmali.so` (`r20p0`) or on a corrupted/overflowed worker-thread stack (note: `sigaltstack` is only configured on the main thread), `backtrace()` itself faults during ARM64 unwinding. Because `SIGSEGV` is masked inside the handler, the process is immediately terminated by the kernel with `SIGSEGV` before `open(crash.path, ...)` runs.
2. **GLES2 / Mali-G31 `r20p0` loading crash triggers:**
   - **GL Program Binary Cache (`userdata/cache/gl/`):** v2.0 rebased onto `sa_modern-main`, which enables `glProgramBinary` / `glGetProgramBinary` caching in `port/linux/renderer/RWMBR/SDK/rq/es2/RQES2Shader.cpp`. Splash/menu only use 2D shaders; 3D shaders are loaded/stored during game loading, where Mali `r20p0` (`Linux 4.9.170`) can fault inside `libmali.so` on cached/retrievable program binaries.
   - **Launcher environment / stale `userdata/`:** Upgrading in place over older v1.x files or mismatched muOS launcher env vars (`LD_LIBRARY_PATH` / `SDL_VIDEODRIVER` / `GTASA_PORT_*`) can also trigger load-time crashes.

### Fixes & Workarounds
- **User-confirmed resolution:** Resolved via updated muOS launcher script settings (user reports smooth performance, higher than `re3`/`reVC`, with no shader compilation stutter).
- **Recommended GLES2 / Mali `r20p0` troubleshooting env vars:**
  ```sh
  # Disable glProgramBinary cache if Mali r20p0 crashes on shader binary load/store:
  export GTASA_PORT_GL_CACHE=0
  # Delete stale cached binaries:
  rm -rf "$GAMEDIR/userdata/cache/gl"
  # Enable verbose startup/loading trace if debugging further:
  export GTASA_PORT_TRACE=1
  ```
- **Planned Code Hardening (v2.0.1 / v2.1):**
  - Update `port/linux/platform/crash_report.cpp` to write the minimal crash header (signal, fault address, `PC`, diagnostics) to `crash-*.txt` **before** invoking `backtrace()`, so faults inside `libmali.so` still produce a crash report.

---

## Issue 2: Missing Native Gamepad Button Prompts (`models/padbtns.txd`)

### Symptoms
- Log prints:
  ```text
  pad glyphs: no models/padbtns.txd (the release's data files have it): the pads' buttons are named as PC names them
  ```
- In-game prompts fall back to PC keyboard key names instead of controller button icons; user requested mod/ASI support for gamepad button display.

### Root Cause
- Native gamepad button glyphs are already implemented in `sa_modern` (`src/Game/Renderer/PadGlyphs.cpp`) and enabled in v2.0, but `assets/models/padbtns.txd` (`11,186,824` bytes in `sa_modern-main/assets/models/padbtns.txd`) was omitted from `gtasa-battlexp-g350-darkosen-v2.0.zip`.

### Fix
- **Immediate user fix:** Copy `models/padbtns.txd` from the upstream `sa_modern` release into `ports/gtasa/data/models/padbtns.txd`.
- **Planned Release Packaging Fix (v2.0.1 / v2.1):** Bundle `sa_modern-main/assets/models/padbtns.txd` into `ports/gtasa/data/models/padbtns.txd` inside the release zip so native controller prompts work out of the box.

---

## Feature Request Notes: `.asi` Mods & SkyGFX
- **Windows `.asi` plugins:** Not directly loadable (32-bit x86 Windows DLLs patching hardcoded `gta_sa.exe` addresses vs. native 64-bit `aarch64` Linux binary).
- **Modding path:** `sa_modern` includes its own native cross-platform modding framework (`gtasamf`, initialized in `osw_linux.cpp`).
- **SkyGFX / PS2 visuals:** Several PS2 visual restorations are already built in (PS2 sun glare, corona rotation, wet road reflections, white shooting stars, static/stored shadow alpha test, `timecycp.dat` support). Additional SkyGFX features (PS2 colorfilter, radiosity, PS2 pipelines) can be ported natively in C++ / shaders.

---

# Knulli / Linux 4.4.189 (`libvulkan.so.1` Missing) — Issue & Fix

**Reported by:** `DragonfruitSpecial24` (Reddit)
**Device / OS:** BattleXP G350 · **Knulli** (`/userdata/roms/ports/gtasa/`) · Linux `4.4.189` · `GO-Super Gamepad`
**Build:** v2.0 (dual Vulkan + GLES2 binary)

---

## Issue 3: `error while loading shared libraries: libvulkan.so.1` (Exit 127)

### Symptoms
- Fails immediately on launch before `main()` runs, preventing the launcher's automatic Vulkan → GLES2 fallback from executing:
  ```text
  /userdata/roms/ports/gtasa/gta_sa: error while loading shared libraries: libvulkan.so.1: cannot open shared object file: No such file or directory
  exit status 127
  ```

### Root Cause
- `port/linux/CMakeLists.txt` links `gta_sa` directly against `PkgConfig::VULKAN` (`-lvulkan`, creating a hard `DT_NEEDED: libvulkan.so.1`).
- `gtasa-battlexp-g350-darkosen-v2.0.zip` only bundles `libogg.so.0`, `libopenal.so.1`, `libvorbis.so.0`, and `libvorbisfile.so.3` in `ports/gtasa/libs/`, omitting `libvulkan.so.1`.
- OSes running Linux `4.4.189` / Mali `r13p0` without Vulkan (such as Pan4ELEC, older ArkOS, or minimal dArkOSen installs) do not have `libvulkan.so.1` installed on the system, so `ld-linux-aarch64.so.1` aborts with exit `127`.

### Fix
1. **Immediate workaround for affected users:**
   - Copy an `aarch64` `libvulkan.so.1` (standard Khronos Vulkan loader) into `ports/gtasa/libs/libvulkan.so.1` (or use `v1.3.1`, which is GLES2-only and has no `libvulkan.so.1` dependency).
2. **Planned Release Fix (v2.0.1 / v2.1):**
   - Bundle `aarch64` Khronos `libvulkan.so.1` (Apache-2.0) in a fallback folder (e.g. `ports/gtasa/libs-fallback/libvulkan.so.1`) and append it to `LD_LIBRARY_PATH` only if the system doesn't already provide `libvulkan.so.1` (or append it at the end of `LD_LIBRARY_PATH`).
   - That way:
     - Systems **with** Vulkan (DavOS, muOS) continue using their native system `libvulkan.so.1` and ICD paths.
     - Systems **without** `libvulkan.so.1` (Pan4ELEC / Linux `4.4.189`) satisfy `DT_NEEDED`, fail Vulkan init cleanly, and trigger the launcher's automatic `GTASA_RENDERER=gles2` fallback.
   - *(Alternative long-term fix: switch Vulkan loading to `dlopen("libvulkan.so.1")` so `gta_sa` has no `DT_NEEDED: libvulkan.so.1` at all.)*

---

## Issue 4: Missing Game Folders When Extracting Directly from a PC DVD ISO

### Symptoms
- User mounted/opened a GTA:SA 1.0 PC ISO and only saw `audio/`, without `anim/`, `data/`, `models/`, `text/`, or `stream.ini`.

### Root Cause
- On the original PC DVD/ISO, only `audio/` is stored uncompressed; `anim/`, `data/`, `models/`, `text/`, and `stream.ini` are packed inside the InstallShield `.cab` archives (`data1.cab` / `data2.cab`).

### Fix
- Run the installer (`setup.exe`) on Windows first, then copy `anim/`, `audio/`, `data/`, `models/`, `text/`, and `stream.ini` from the **installed** `GTA San Andreas` directory into `ports/gtasa/data/`.

---

# R36S / Latest dArkOS — Broken Vulkan → GLES2 Fallback & Missing `libsndio.so.7`

**Reported by:** `South_You6743` (Reddit, `r/R36S`)
**Device / OS:** R36S · latest dArkOS (no Vulkan)
**Build:** v2.0

---

## Issue 5: Automatic Vulkan → GLES2 Fallback Broken in `Grand Theft Auto - San Andreas.sh`

### Symptoms
- On non-Vulkan OSes (like official dArkOS / ArkOS), the game fails to start with Vulkan and exits without falling back to OpenGL ES 2. User had to hardcode `GTASA_RENDERER=gles2` in the `.sh` file.

### Root Cause
- `g350/Grand Theft Auto - San Andreas.sh` (line 42) checks:
  ```sh
  if [ "$status" -ne 0 ] && grep -q "renderer: Vulkan can't start" "$GAMEDIR/log.txt" 2>/dev/null; then
  ```
- In v2.0 (`sa_modern-main` rebase), `PortRendererStartFailed()` in `port/linux/platform/osw_linux.cpp` (lines 991–1004) changed the failure message to:
  ```text
  The Vulkan renderer could not start.
  ```
- Because the string no longer matched `"renderer: Vulkan can't start"`, the fallback never triggered!

### Fix (v2.0.1 / v2.1)
- Update `Grand Theft Auto - San Andreas.sh` line 42 to match both old and new error messages:
  ```sh
  if [ "$status" -ne 0 ] && grep -qE "Vulkan.*(could not|can't|didn't) start" "$GAMEDIR/log.txt" 2>/dev/null; then
  ```

---

## Issue 6: Missing `libsndio.so.7` on Latest dArkOS

### Symptoms
- `libopenal.so.1` fails to load on latest dArkOS because `libsndio.so.7` is not installed on the OS. User had to manually add `libsndio.so.7` to `ports/gtasa/libs/`.

### Root Cause
- The bundled `ports/gtasa/libs/libopenal.so.1` (taken from Debian Trixie / DavOS) is dynamically linked against `libsndio.so.7`, which was not bundled in `ports/gtasa/libs/`.

### Fix (v2.0.1 / v2.1)
- Bundle `aarch64` `libsndio.so.7` in `ports/gtasa/libs/` (or bundle a `libopenal.so.1` compiled without sndio support, since `alsoft.conf` uses `ALSOFT_DRIVERS=alsa`).

---

## Other Community Questions / Requests from `r/R36S` Thread
- **`SeaIssue561` ("How to activate cheats?"):** No in-game cheat UI is included in the clean release build (standard PC keyboard cheat codes require a keyboard; `--cheat-ui` exists as an optional build flag in `apply_g350_patch_v2.py`).
- **`Henriquelj` ("Can we make it work with modloader?"):** Classic ModLoader is a 32-bit x86 Windows `.asi` plugin, so it cannot load directly; `sa_modern`'s native `gtasamf` framework is the long-term path for mods.
- **`Plenty_Platform_7768`:** Running `dArkOSen 111126` on original R36S — asked if it's outdated since it doesn't have Vulkan (answered by `Accurate_Heat_3630`: official dArkOS doesn't have Vulkan yet, while dArkOS4Clone / ArcherOS / DavOS do).
- **`Creepazoid`:** Confirmed working great on **R36S + DavOS** ("better than the phone version", played through CJ's house / Big Smoke / Ballas).
- **`laurorual`:** Maintains a muOS fork and agreed to test a build on R35S after vacation.


