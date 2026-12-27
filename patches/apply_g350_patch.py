#!/usr/bin/env python3
"""
BattleXP G350 (RK3326 / Mali-G31 / dArkOSen) v1.3 (PGO + Mali-G31 + SilentPatch Batch 1 & 2) patch:
  - Cortex-A35 (-mcpu=cortex-a35) + ThinLTO across game, RW, thirdparty, platform, renderer
    (rq_gles2 / rq_dispatch stay plain ELF for prefix-backend.py objcopy)
  - Optional PGO flags:
      --pgo-gen            Pass 1 instrumented build writing /roms/ports/gtasa/pgo/gtasa-%p.profraw
      --pgo-use <profdata> Pass 2 final PGO + ThinLTO optimized build
  - PS2 Classic 1-to-1 controls.ini + debounced Start=ESC + Select+Start / FN+X quit + SDL2 rumble
  - Scaled 4:3 render modes (480x360, 512x384) + Low-FX volumetric cloud skip
  - 64 MB streaming memory budget (tuned for 1 GB unified RAM; avoids ZRAM swap freezes)
  - Persistent Mali-G31 GL ES shader binary cache (ports/gtasa/shaders/<hash>.bin)
  - Tier 2 renderer & queue optimizations:
      A. GTASA_PORT_NO_GAMMA=1 fast-path + skip redundant fullscreen glClear on FBO 0
      B. Mali-G31 glInvalidateFramebuffer on backFramebuffer depth/stencil before blit
      C. 4 MB RenderQueue command buffer
      D. Lock-free SPSC RenderQueue::ApplyQueued() (__ATOMIC_SEQ_CST) & batched Process()
      E. Disable es2TexPool texture ID recycling (maxUnusedSize = 0) fixing Mali r13p0 +0x618520 SIGSEGV
  - SilentPatchSA Batch 1 (adapted from SilentPatch, MIT License, Copyright (c) 2024 Adrian Zdanowicz):
      S1. Zero-initialize CCollisionData flags/shadow fields in CColModel::AllocateData
      S2. Initialize wheelId/wheelScale/wheelScaleRear in CFileLoader::LoadVehicleObject (Skimmer UB fix)
      S3. Two-pass CObject::TryToFreeUpTempObjects (vending machine object-pool crash fix)
      S4. CTimeCycle::Initialise: default fDirLightMult=1.0f, fix int truncation & red countryside rain
      S5. StencilShadows persistent 72 KB scratchpad (avoid per-frame 3x Malloc/Free churn)
      S6. Defer moving-list deletion in CPed::DropEntityThatThisPedIsHolding (gang recruitment UAF fix)
      S7. Check bInVehicle in CWeapon::TargetWeaponRangeMultiplier (AI accuracy bug fix)
      S8. Use GetPieceTypeB() when fReverseNormal < 0 in CPhysical::SetDamagedPieceRecord (car damage fix)
      S9. Skip EAX & NVIDIA intro splashes on startup (faster handheld boot)
      S10. Scale gamepad auto-aim & heat-seeking crosshairs to resolution (480x360 / 512x384 fix)
      S11. PostEffects scaling: re-init HeatHazeFX on video mode change & scale UnderWaterRipple frequency
      S12. HUD/Map/Corona scaling: corona flares, CFont::GetTextRect padding, Mission Title/Passed duration, PrintMap wraps
  - SilentPatchSA Batch 2 (MIT License, Copyright (c) 2024 Adrian Zdanowicz):
      S13. Gym glitch fix (COMMAND_GET_CURRENT_DATE returns STAT_DAYS_PASSED+1 for gym scripts)
      S14. COMMAND_CREATE_BIRDS float-as-int coordinate fix ("Ice Cold Killa" skylight birds)
      S15. SCM mission & savegame bytecode fixes (Basketball, Quadruple Stunt Bonus, Sweet's Girl,
           Mountain Cloud Boys, Ice Cold Killa, Driving/Bike School Blackboard cones, Air Raid weapon,
           Supply Lines & Beefy Baron CJ teleport)
      S16. RC vehicle streaming fix in CRenderer::ConstructRenderList (fixes Supply Lines low-LOD world)
      S17. Impound garage fixes (remove destroyed vehicles from apCarsToKeep; cars & bikes only)
      S18. Double vehicle explosion fix in CVehicle::RemoveDriver (preserve STATUS_WRECKED)
      S19. Garage paint job preservation in CVehicle::GetRemapIndex (check m_newRemapTxdIndex)
      S20. Nitrous reverse recharge fix in CAutomobile::NitrousControl
      S21. BMX fire fix in CFire::ProcessFire (burn driver, not CJ)
      S22. Passenger-side carjacking fix in CTaskComplexEnterCar (invert IsAlive check)
      S23. End of the Line neutral-zone roadblocks fix (stop spawning CJ clones)
      S24. CAEAudioUtility::GetCurrentTimeInMilliseconds double precision (dancing minigame timing fix)
      S25. New Game state resets in CGame::ReInitGameObjectVariables
      S26. PS2 sun glare, PS2 corona rotation & wet road reflections fix (RefFix) in CCoronas
      S27. White shooting stars (CClouds) & static/stored shadow alpha test fix (CShadows)
      S28. Dual rear wheels (RwMatrixUpdate), Hunter glass door fix, blurred heli rotors & plane props
           (excluding maverick/skimmer), and directional lighting on flying car parts
      S29. CTheZones::ZonesVisited out-of-bounds fix (zones.cpp) + Fx_c::AddDebris debrisId mask (fx.cpp)
      S30. RWMBR DXTTextureSwizzler DXT1A RGBA5551 & c0<=c1 fix (fixes bicycle wheels & open-roof car interiors)
      S31. Mali-G31 Vulkan 1.3 support: per-frame VkDescriptorPool fallback when VK_KHR_push_descriptor is absent,
           plus GTASA_VULKAN_SPIRV_TABLE embedded SPIR-V table support (no libshaderc runtime dependency)
      S32. 16-bit Vulkan DXT decompression (R5G6B5 / R5G5B5A1 / R4G4B4A4) in RQVKTexture.cpp (halves texture
           bandwidth/VRAM on Mali-G31: 52.9 avg / 53 med / 35 min FPS)
"""
import argparse
import os
import subprocess

parser = argparse.ArgumentParser(description="Apply BattleXP G350 patches (v1.3: PGO + Mali-G31 + SilentPatch Batch 1 & 2)")
pgo_group = parser.add_mutually_exclusive_group()
pgo_group.add_argument("--pgo-gen", action="store_true", help="Enable Clang PGO instrumentation (Pass 1)")
pgo_group.add_argument("--pgo-use", metavar="PROFDATA", help="Enable Clang PGO optimization using merged .profdata (Pass 2)")
parser.add_argument("--cheat-ui", action="store_true", help="Include opt-in dev Cheat/Test UI (FN+Y or L1+R1+SELECT)")
parser.add_argument("--root", default=os.path.expanduser("~/gtasa-pc-matching"), help="Path to gtasa-pc-matching checkout")
parser.add_argument("--no-git-reset", action="store_true", help="Skip initial git checkout reset (for dry-run/staging dirs)")
args = parser.parse_args()

os.chdir(args.root)

# Reset modified files cleanly (including hud.cpp to revert any prior 1.1a dev patch)
if not args.no_git_reset:
    subprocess.check_call([
        "git", "checkout", "--",
        "port/linux/CMakeLists.txt",
        "port/linux/platform/platform.h",
        "port/linux/platform/window_null.cpp",
        "port/linux/platform/window_sdl2.cpp",
        "port/linux/platform/osw_linux.cpp",
        "port/linux/platform/render_check_vulkan.cpp",
        "port/linux/renderer/glue/rwmbr_gl.cpp",
        "port/linux/renderer/RWMBR/SDK/driver/mbr/DXTTextureSwizzler.cpp",
        "port/linux/renderer/RWMBR/SDK/rq/RenderQueue.h",
        "port/linux/renderer/RWMBR/SDK/rq/RenderQueue.cpp",
        "port/linux/renderer/RWMBR/SDK/rq/es2/RQES2Shader.cpp",
        "port/linux/renderer/RWMBR/SDK/rq/es2/RQES2Texture.cpp",
        "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVK.h",
        "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKDevice.cpp",
        "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKState.cpp",
        "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKTexture.cpp",
        "src/Game/Audio/AEAudioUtility.cpp",
        "src/Game/Collision/ColModel.cpp",
        "src/Game/Control/garages.cpp",
        "src/Game/Control/roadblocks.cpp",
        "src/Game/Control/script6.cpp",
        "src/Game/Control/script11.cpp",
        "src/Game/Core/Fire.cpp",
        "src/Game/Core/Game.cpp",
        "src/Game/Core/Pad.cpp",
        "src/Game/Core/Physical.cpp",
        "src/Game/Core/Renderer.cpp",
        "src/Game/Core/FileLoader_overlay.cpp",
        "src/Game/Core/Init_overlay.cpp",
        "src/Game/Core/zones.cpp",
        "src/Game/Effects/fx.cpp",
        "src/Game/FrontEnd/Frontend.cpp",
        "src/Game/FrontEnd/hud.cpp",
        "src/Game/ModelInfo/VehicleModelInfo.cpp",
        "src/Game/Objects/Object.cpp",
        "src/Game/Peds/Ped.cpp",
        "src/Game/Renderer/Coronas.cpp",
        "src/Game/Renderer/PostEffects.cpp",
        "src/Game/Renderer/Shadows.cpp",
        "src/Game/Renderer/StencilShadows.cpp",
        "src/Game/Renderer/clouds.cpp",
        "src/Game/Renderer/font.cpp",
        "src/Game/SaveLoad/savegame_overlay.cpp",
        "src/Game/Task/TaskCar.cpp",
        "src/Game/Vehicles/Automobile.cpp",
        "src/Game/Vehicles/Heli.cpp",
        "src/Game/Vehicles/Planes.cpp",
        "src/Game/Vehicles/Vehicle.cpp",
        "src/Game/Weapons/Weapon.cpp",
        "src/Game/Weapons/WeaponEffects.cpp",
    ])

# 0. CMakeLists.txt: Cortex-A35 + ThinLTO / PGO (keep rq_gles2 & rq_dispatch plain ELF for objcopy)
p = "port/linux/CMakeLists.txt"
s = open(p).read()
assert "set(GTASA_ARCH_COMPILE_OPTIONS -ffp-contract=off)" in s, "GTASA_ARCH_COMPILE_OPTIONS not found!"

if args.pgo_gen:
    link_opts = "-fuse-ld=lld -fprofile-generate"
    target_opts = "-fprofile-generate=/roms/ports/gtasa/pgo"
    mode_label = "PGO-GEN (Pass 1)"
elif args.pgo_use:
    link_opts = "-fuse-ld=lld -flto=thin"
    target_opts = f"-flto=thin -fprofile-use={args.pgo_use} -Wno-profile-instr-unprofiled -Wno-profile-instr-out-of-date"
    mode_label = f"PGO-USE + ThinLTO ({args.pgo_use})"
else:
    link_opts = "-fuse-ld=lld -flto=thin"
    target_opts = "-flto=thin"
    mode_label = "ThinLTO (no PGO)"

s = s.replace(
    "set(GTASA_ARCH_COMPILE_OPTIONS -ffp-contract=off)",
    f"set(GTASA_ARCH_COMPILE_OPTIONS -ffp-contract=off -mcpu=cortex-a35)\n  add_link_options({link_opts})",
    1,
)
s += (
    "\nforeach(_t gtasa_game gtasa_renderware gtasa_thirdparty gtasa_platform gtasa_renderer)\n"
    "  if(TARGET ${_t})\n"
    f"    target_compile_options(${{_t}} PRIVATE {target_opts})\n"
    "  endif()\n"
    "endforeach()\n"
)
open(p, "w").write(s)

# 1. platform.h: declare PortPadRumble
p = "port/linux/platform/platform.h"
s = open(p).read()
assert "bool PortPadGetState(int pad, PortPadState *state);" in s, "PortPadGetState not found!"
s = s.replace(
    "bool PortPadGetState(int pad, PortPadState *state);",
    "bool PortPadGetState(int pad, PortPadState *state);\nvoid PortPadRumble(int pad, unsigned short low, unsigned short high, unsigned durationMs);",
    1,
)
open(p, "w").write(s)

# 2. window_null.cpp: stub PortPadRumble
p = "port/linux/platform/window_null.cpp"
s = open(p).read()
s += "\nvoid PortPadRumble(int, unsigned short, unsigned short, unsigned) {}\n"
open(p, "w").write(s)

# 3. Pad.cpp: wire CPad::StartShake & StopShaking to SDL2 rumble
p = "src/Game/Core/Pad.cpp"
s = open(p).read()
s = s.replace(
    "void CPad::StartShake(Int16 Duration, UInt8 Frequency, UInt32 DelayAfterThisOne)",
    "#ifdef PLATFORM_LINUX\nextern void PortPadRumble(int pad, unsigned short low, unsigned short high, unsigned durationMs);\n#endif\n\nvoid CPad::StartShake(Int16 Duration, UInt8 Frequency, UInt32 DelayAfterThisOne)",
    1,
)
s = s.replace(
    "        ShakeDur = Duration;\n        ShakeFreq = Frequency;\n    }",
    "        ShakeDur = Duration;\n        ShakeFreq = Frequency;\n#ifdef PLATFORM_LINUX\n        PortPadRumble(0, (unsigned short)(Frequency * 257u), (unsigned short)(Frequency * 257u), Duration > 0 ? (unsigned)Duration : 0u);\n#endif\n    }",
    1,
)
s = s.replace(
    "void CPad::StopShaking(Int16 PadNum)\n{\n}",
    "void CPad::StopShaking(Int16 PadNum)\n{\n#ifdef PLATFORM_LINUX\n    PortPadRumble(PadNum, 0, 0, 0);\n#endif\n}",
    1,
)
open(p, "w").write(s)

# 4. Streaming memory budget: 64 MB (tuned for 1 GB unified RAM: ~478 MB RSS plateau, ~330 MB free)
p = "src/Game/Core/FileLoader_overlay.cpp"
s = open(p).read()
assert "ms_memoryAvailable = 50 * 1024 * 1024;" in s, "FileLoader_overlay ms_memoryAvailable not found!"
s = s.replace(
    "    ms_memoryAvailable = 50 * 1024 * 1024;",
    "#ifdef PLATFORM_LINUX\n    ms_memoryAvailable = 64 * 1024 * 1024;\n#else\n    ms_memoryAvailable = 50 * 1024 * 1024;\n#endif",
    1,
)
open(p, "w").write(s)

p = "src/Game/Core/Init_overlay.cpp"
s = open(p).read()
target_ini = "            FrontEndMenuManager.m_field3c = atoi(pToken2);\n        }\n    }\n\n    CFileMgr::CloseFile(fid);\n}"
assert target_ini in s, "ReadIniFile end not found!"
s = s.replace(
    target_ini,
    "            FrontEndMenuManager.m_field3c = atoi(pToken2);\n        }\n    }\n\n    CFileMgr::CloseFile(fid);\n#ifdef PLATFORM_LINUX\n    if (ms_memoryAvailable < 64 * 1024 * 1024)\n        ms_memoryAvailable = 64 * 1024 * 1024;\n#endif\n}",
    1,
)
open(p, "w").write(s)

# 5. clouds.cpp: skip volumetric clouds when Visual FX Quality is Low
p = "src/Game/Renderer/clouds.cpp"
s = open(p).read()
s = s.replace(
    "void CClouds::VolumetricCloudsRender()\n{",
    "void CClouds::VolumetricCloudsRender()\n{\n#ifdef PLATFORM_LINUX\n    if (g_fx.GetFxQuality() == FX_QUALITY_LOW)\n        return;\n#endif",
    1,
)
open(p, "w").write(s)

# 6. osw_linux.cpp: allow 480x360 & 512x384 in video mode list + default Joypad & Vibration ON
p = "port/linux/platform/osw_linux.cpp"
s = open(p).read()
s = s.replace(
    "if ((vm.flags & rwVIDEOMODEEXCLUSIVE) && vm.width >= 640 && vm.height >= 480)",
    "if ((vm.flags & rwVIDEOMODEEXCLUSIVE) && vm.width >= 480 && vm.height >= 360)",
    1,
)
s = s.replace(
    "    FrontEndMenuManager.LoadSettings();",
    '    FrontEndMenuManager.LoadSettings();\n    int joyInit = 0;\n    if (!PortSettingsGetInt("GTA:San Andreas", "JoypadInit", &joyInit) || !joyInit) {\n        FrontEndMenuManager.m_ControlMethod = 1;\n        FrontEndMenuManager.m_PrefsUseVibration = 1;\n        PortSettingsSetInt("GTA:San Andreas", "JoypadInit", 1);\n    }',
    1,
)
open(p, "w").write(s)

# 7. RQES2Shader.cpp: Persistent Mali-G31 GL ES Shader Binary Cache (glProgramBinary / glGetProgramBinary)
p = "port/linux/renderer/RWMBR/SDK/rq/es2/RQES2Shader.cpp"
s = open(p).read()

shader_cache_header = """#include <stdlib.h>
#include <string.h>
#include "RQES2.h"
#ifdef PLATFORM_LINUX
#include <stdio.h>
#include <stdint.h>
#include <sys/stat.h>
#include <time.h>
namespace {
typedef void (*PFN_glProgramBinary)(GLuint, GLenum, const void *, GLsizei);
typedef void (*PFN_glGetProgramBinary)(GLuint, GLsizei, GLsizei *, GLenum *, void *);
typedef void (*PFN_glProgramParameteri)(GLuint, GLenum, GLint);
static bool gScInit = false;
static bool gScReady = false;
static PFN_glProgramBinary gScProgramBinary = NULL;
static PFN_glGetProgramBinary gScGetProgramBinary = NULL;
static PFN_glProgramParameteri gScProgramParameteri = NULL;
static char gScDir[512] = "";
static int gScHits = 0;
static int gScMisses = 0;

static const GLenum SC_PROGRAM_BINARY_LENGTH = 0x8741;
static const GLenum SC_NUM_PROGRAM_BINARY_FORMATS = 0x87FE;
static const GLenum SC_PROGRAM_BINARY_RETRIEVABLE_HINT = 0x8257;
static const uint32_t SC_MAGIC = 0x43425347u; // "GSBC"

static double ScNowMs() {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec * 1e-6;
}

static uint64_t ScHash64(const char *pCode, const char *vCode) {
    uint64_t h = 14695981039346656037ULL;
    const unsigned char *s = (const unsigned char *)vCode;
    while (*s) { h ^= *s++; h *= 1099511628211ULL; }
    h ^= 0xFFu; h *= 1099511628211ULL;
    s = (const unsigned char *)pCode;
    while (*s) { h ^= *s++; h *= 1099511628211ULL; }
    return h;
}

static void ScEnsureInit() {
    if (gScInit) return;
    gScInit = true;
    GLint numFmts = 0;
    glGetIntegerv(SC_NUM_PROGRAM_BINARY_FORMATS, &numFmts);
    gScProgramBinary = (PFN_glProgramBinary)eglGetProcAddress("glProgramBinary");
    if (!gScProgramBinary) gScProgramBinary = (PFN_glProgramBinary)eglGetProcAddress("glProgramBinaryOES");
    gScGetProgramBinary = (PFN_glGetProgramBinary)eglGetProcAddress("glGetProgramBinary");
    if (!gScGetProgramBinary) gScGetProgramBinary = (PFN_glGetProgramBinary)eglGetProcAddress("glGetProgramBinaryOES");
    gScProgramParameteri = (PFN_glProgramParameteri)eglGetProcAddress("glProgramParameteri");
    const char *envDir = getenv("GTASA_SHADER_CACHE_DIR");
    if (envDir && envDir[0])
        snprintf(gScDir, sizeof(gScDir), "%s", envDir);
    else
        snprintf(gScDir, sizeof(gScDir), "../shaders");
    mkdir(gScDir, 0755);
    gScReady = (numFmts > 0 && gScProgramBinary != NULL && gScGetProgramBinary != NULL);
    fprintf(stderr, "shader-cache: %s (formats=%d dir=%s)\\n", gScReady ? "enabled" : "unavailable", (int)numFmts, gScDir);
}

static bool ScTryLoad(GLuint prog, uint64_t hash) {
    if (!gScReady) return false;
    char path[600];
    snprintf(path, sizeof(path), "%s/%016llx.bin", gScDir, (unsigned long long)hash);
    FILE *f = fopen(path, "rb");
    if (!f) return false;
    uint32_t hdr[3];
    if (fread(hdr, sizeof(uint32_t), 3, f) != 3 || hdr[0] != SC_MAGIC || hdr[2] == 0 || hdr[2] > 4u * 1024u * 1024u) {
        fclose(f);
        remove(path);
        return false;
    }
    void *buf = malloc(hdr[2]);
    if (!buf) { fclose(f); return false; }
    bool ok = (fread(buf, 1, hdr[2], f) == hdr[2]);
    fclose(f);
    if (!ok) { free(buf); remove(path); return false; }
    gScProgramBinary(prog, (GLenum)hdr[1], buf, (GLsizei)hdr[2]);
    free(buf);
    GLint linked = 0;
    glGetProgramiv(prog, GL_LINK_STATUS, &linked);
    if (!linked) {
        while (glGetError() != GL_NO_ERROR) {}
        remove(path);
        return false;
    }
    gScHits++;
    return true;
}

static void ScSave(GLuint prog, uint64_t hash) {
    if (!gScReady) return;
    GLint binLen = 0;
    glGetProgramiv(prog, SC_PROGRAM_BINARY_LENGTH, &binLen);
    if (binLen <= 0 || binLen > 4 * 1024 * 1024) return;
    void *buf = malloc((size_t)binLen);
    if (!buf) return;
    GLsizei written = 0;
    GLenum fmt = 0;
    gScGetProgramBinary(prog, binLen, &written, &fmt, buf);
    if (written > 0) {
        char tmpPath[620], finalPath[600];
        snprintf(finalPath, sizeof(finalPath), "%s/%016llx.bin", gScDir, (unsigned long long)hash);
        snprintf(tmpPath, sizeof(tmpPath), "%s.tmp", finalPath);
        FILE *f = fopen(tmpPath, "wb");
        if (f) {
            uint32_t hdr[3] = { SC_MAGIC, (uint32_t)fmt, (uint32_t)written };
            if (fwrite(hdr, sizeof(uint32_t), 3, f) == 3 && fwrite(buf, 1, (size_t)written, f) == (size_t)written) {
                fclose(f);
                rename(tmpPath, finalPath);
            } else {
                fclose(f);
                remove(tmpPath);
            }
        }
    }
    free(buf);
}
} // namespace
#endif"""

assert '#include <stdlib.h>\n#include <string.h>\n#include "RQES2.h"' in s, "RQES2Shader header not found!"
s = s.replace('#include <stdlib.h>\n#include <string.h>\n#include "RQES2.h"', shader_cache_header, 1)

build_start_old = """bool ES2Shader::Build(const char *pCode, const char *vCode)
{
    fullProgram = glCreateProgram();"""

build_start_new = """bool ES2Shader::Build(const char *pCode, const char *vCode)
{
    fullProgram = glCreateProgram();
#ifdef PLATFORM_LINUX
    ScEnsureInit();
    uint64_t scHash = ScHash64(pCode, vCode);
    if (ScTryLoad(fullProgram, scHash)) {
        pixelShader = 0;
        vertexShader = 0;
        ownsPixelShader = false;
        ownsVertexShader = false;
        InitializeAfterCompile();
        return true;
    }
    double scT0 = ScNowMs();
    if (gScReady && gScProgramParameteri)
        gScProgramParameteri(fullProgram, SC_PROGRAM_BINARY_RETRIEVABLE_HINT, GL_TRUE);
#endif"""

assert build_start_old in s, "ES2Shader::Build start not found!"
s = s.replace(build_start_old, build_start_new, 1)

build_end_old = """        if (!success)
        {
            OutputShaderCode(pCode);
            OutputShaderCode(vCode);
        }
    }

    InitializeAfterCompile();"""

build_end_new = """        if (!success)
        {
            OutputShaderCode(pCode);
            OutputShaderCode(vCode);
        }
#ifdef PLATFORM_LINUX
        else {
            gScMisses++;
            ScSave(fullProgram, scHash);
            double scMs = ScNowMs() - scT0;
            if (scMs >= 15.0)
                fprintf(stderr, "shader-cache: compiled+saved %016llx in %.1f ms (hits=%d misses=%d)\\n",
                        (unsigned long long)scHash, scMs, gScHits, gScMisses);
        }
#endif
    }

    InitializeAfterCompile();"""

assert build_end_old in s, "ES2Shader::Build end not found!"
s = s.replace(build_end_old, build_end_new, 1)
open(p, "w").write(s)

# 8. rwmbr_gl.cpp:
#    - Tier 2A: GTASA_PORT_NO_GAMMA=1 fast-path in BlitThroughRamp + skip redundant fullscreen glClear on FBO 0
#    - Tier 2B: glInvalidateFramebuffer on backFramebuffer depth/stencil BEFORE ReadableBackBuffer/blit (Mali-G31 TBDR)
p = "port/linux/renderer/glue/rwmbr_gl.cpp"
s = open(p).read()

inv_decl_old = "BlitFramebufferFunc blitFramebuffer;\nbool checkedBlit;"
inv_decl_new = (
    "BlitFramebufferFunc blitFramebuffer;\n"
    "typedef void(GL_APIENTRY *InvalidateFramebufferFunc)(GLenum, GLsizei, const GLenum *);\n"
    "InvalidateFramebufferFunc invalidateFramebuffer;\n"
    "bool checkedBlit;"
)
assert inv_decl_old in s, "rwmbr_gl blitFramebuffer decl not found!"
s = s.replace(inv_decl_old, inv_decl_new, 1)

inv_init_old = (
    '        if (version && strncmp(version, "OpenGL ES 2", 11) != 0)\n'
    '            blitFramebuffer = (BlitFramebufferFunc)PortWindowGLGetProcAddress("glBlitFramebuffer");'
)
inv_init_new = (
    '        if (version && strncmp(version, "OpenGL ES 2", 11) != 0) {\n'
    '            blitFramebuffer = (BlitFramebufferFunc)PortWindowGLGetProcAddress("glBlitFramebuffer");\n'
    '            invalidateFramebuffer = (InvalidateFramebufferFunc)PortWindowGLGetProcAddress("glInvalidateFramebuffer");\n'
    '        }'
)
assert inv_init_old in s, "rwmbr_gl blitFramebuffer init not found!"
s = s.replace(inv_init_old, inv_init_new, 1)

ramp_old = (
    "bool BlitThroughRamp(GLuint source, int x, int y, int width, int height, GLenum filter)\n"
    "{\n"
    "    GLint savedActive, savedTextures[2], savedProgram, savedBuffer;"
)
ramp_new = (
    "bool BlitThroughRamp(GLuint source, int x, int y, int width, int height, GLenum filter)\n"
    "{\n"
    "    static int noGamma = -1;\n"
    "    if (noGamma < 0) {\n"
    '        const char *v = getenv("GTASA_PORT_NO_GAMMA");\n'
    "        noGamma = (v && v[0] && v[0] != '0') ? 1 : 0;\n"
    "    }\n"
    "    if (noGamma)\n"
    "        return false;\n"
    "    GLint savedActive, savedTextures[2], savedProgram, savedBuffer;"
)
assert ramp_old in s, "rwmbr_gl BlitThroughRamp not found!"
s = s.replace(ramp_old, ramp_new, 1)

swap_inv_old = (
    "    // what the swap reads: the back buffer, resolved first if it's multisampled\n"
    "    GLuint source = ReadableBackBuffer();"
)
swap_inv_new = (
    "    // Mali-G31 TBDR: discard depth/stencil tiles BEFORE flushing backFramebuffer via resolve/blit\n"
    "    if (backFramebuffer && invalidateFramebuffer) {\n"
    "        static const GLenum discards[2] = { 0x8D00 /* GL_DEPTH_ATTACHMENT */, 0x8D20 /* GL_STENCIL_ATTACHMENT */ };\n"
    "        glBindFramebuffer(GL_FRAMEBUFFER, backFramebuffer);\n"
    "        invalidateFramebuffer(GL_FRAMEBUFFER, 2, discards);\n"
    "    }\n"
    "    // what the swap reads: the back buffer, resolved first if it's multisampled\n"
    "    GLuint source = ReadableBackBuffer();"
)
assert swap_inv_old in s, "rwmbr_gl OS_ScreenSwapBuffers ReadableBackBuffer not found!"
s = s.replace(swap_inv_old, swap_inv_new, 1)

clear_old = """        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        glViewport(0, 0, windowWidth, windowHeight);
        GLfloat clear[4];
        glGetFloatv(GL_COLOR_CLEAR_VALUE, clear);
        glClearColor(0.0f, 0.0f, 0.0f, 1.0f);
        glClear(GL_COLOR_BUFFER_BIT);
        glClearColor(clear[0], clear[1], clear[2], clear[3]);
        // the largest rectangle of the back buffer's aspect, centred
        int width = windowWidth, height = windowHeight;
        if ((long long)windowWidth * backHeight > (long long)windowHeight * backWidth)
            width = (int)((long long)windowHeight * backWidth / backHeight);
        else
            height = (int)((long long)windowWidth * backHeight / backWidth);
        int x = (windowWidth - width) / 2, y = (windowHeight - height) / 2;"""

clear_new = """        // the largest rectangle of the back buffer's aspect, centred
        int width = windowWidth, height = windowHeight;
        if ((long long)windowWidth * backHeight > (long long)windowHeight * backWidth)
            width = (int)((long long)windowHeight * backWidth / backHeight);
        else
            height = (int)((long long)windowWidth * backHeight / backWidth);
        int x = (windowWidth - width) / 2, y = (windowHeight - height) / 2;
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        glViewport(0, 0, windowWidth, windowHeight);
        if (x > 0 || y > 0 || width != windowWidth || height != windowHeight) {
            GLfloat clear[4];
            glGetFloatv(GL_COLOR_CLEAR_VALUE, clear);
            glClearColor(0.0f, 0.0f, 0.0f, 1.0f);
            glClear(GL_COLOR_BUFFER_BIT);
            glClearColor(clear[0], clear[1], clear[2], clear[3]);
        }"""

assert clear_old in s, "rwmbr_gl fullscreen clear block not found!"
s = s.replace(clear_old, clear_new, 1)
open(p, "w").write(s)

# 9. RenderQueue.h & RenderQueue.cpp:
#    - Tier 2C: Enlarge command buffer 1 MB -> 4 MB
#    - Tier 2D: Lock-free SPSC ApplyQueued() (__ATOMIC_SEQ_CST for Dekker wake safety) & batched Process()
p = "port/linux/renderer/RWMBR/SDK/rq/RenderQueue.h"
s = open(p).read()
apply_old = """    void ApplyQueued()
    {
        if (useMutex)
            OS_MutexObtain(commandMutex);

        __sync_fetch_and_add((u_native *)&mainPointer, mainWorkPointer - mainPointer);

        if (useMutex)
            OS_MutexRelease(commandMutex);

        if (!multiThread)
            Process();
        else
            PortRenderQueueWake();  // PC: Android's thread polls (#4654)

        if (mainPointer + 1024 > queueEnd)
            Flush();
    }"""

apply_new = """    void ApplyQueued()
    {
        // Lock-free SPSC publish: SEQ_CST preserves Dekker ordering with PortRenderQueueWake()/Sleep()
        __atomic_store_n(&mainPointer, mainWorkPointer, __ATOMIC_SEQ_CST);

        if (!multiThread)
            Process();
        else
            PortRenderQueueWake();  // PC: Android's thread polls (#4654)

        if (mainPointer + 1024 > queueEnd)
            Flush();
    }"""

assert apply_old in s, "RenderQueue::ApplyQueued not found!"
s = s.replace(apply_old, apply_new, 1)
open(p, "w").write(s)

p = "port/linux/renderer/RWMBR/SDK/rq/RenderQueue.cpp"
s = open(p).read()
rq_size_old = (
    "    queueStart = (char *)malloc(IsLowSpecDevice() ? 0x80000 : 0x100000);\n"
    "    queueEnd = queueStart + (IsLowSpecDevice() ? 0x80000 : 0x100000);"
)
rq_size_new = (
    "    queueStart = (char *)malloc(0x400000);\n"
    "    queueEnd = queueStart + 0x400000;"
)
assert rq_size_old in s, "RenderQueue buffer size not found!"
s = s.replace(rq_size_old, rq_size_new, 1)

proc_old = """bool RenderQueue::Process()
{
    bool ret = false;
    while (true)
    {
        if (useMutex)
            OS_MutexObtain(commandMutex);
        if (renderPointer >= mainPointer)
        {
            if (useMutex)
                OS_MutexRelease(commandMutex);
            break;
        }
        if (useMutex)
            OS_MutexRelease(commandMutex);
        renderPointer = ProcessCommand(renderPointer);
        ret = true;
    }
    return ret;
}"""

proc_new = """bool RenderQueue::Process()
{
    bool ret = false;
    while (true)
    {
        char *end = __atomic_load_n(&mainPointer, __ATOMIC_ACQUIRE);
        if (renderPointer >= end)
            break;
        while (renderPointer < end)
            renderPointer = ProcessCommand(renderPointer);
        ret = true;
    }
    return ret;
}"""

assert proc_old in s, "RenderQueue::Process not found!"
s = s.replace(proc_old, proc_new, 1)
open(p, "w").write(s)

# 10. RQES2Texture.cpp: Disable es2TexPool texture ID recycling on Mali-G31 (maxUnusedSize = 0)
#     Reusing dirty GL texture IDs across mismatched dimensions/formats/mips crashes Mali Bifrost r13p0
#     inside libmali (+0x618520 NULL mip-array deref). Disabling the 2013 pool fixes the crash and frees 4-8 MB RAM.
p = "port/linux/renderer/RWMBR/SDK/rq/es2/RQES2Texture.cpp"
s = open(p).read()
tex_old = "es2TexPool.maxUnusedSize = IsLowSpecDevice() ? 0x100000 : 0x400000;"
tex_new = "es2TexPool.maxUnusedSize = 0;"
assert tex_old in s, "es2TexPool.maxUnusedSize not found!"
s = s.replace(tex_old, tex_new, 1)
open(p, "w").write(s)

# 11. window_sdl2.cpp:
#     - Guard SDL 2.24+ virtual joystick test helpers for Ubuntu 22.04 SDL 2.0.20
#     - Add 480x360 (75%) and 512x384 (80%) internal render resolutions in Display Setup
#     - Add SDL_INIT_HAPTIC + rumble diagnostics & startup pulse
#     - Debounced Start=Menu (250ms), Select+Start & FN+X=Quit, clean Menu Nav
#     - Clean 1-to-1 controls.ini loader defaulting to PS2 Classic layout
p = "port/linux/platform/window_sdl2.cpp"
s = '#include "FrontEnd/Frontend.h"\n#include "Core/player.h"\n' + open(p).read()

s = s.replace(
    "void AttachTestJoystick(const char *typeName)\n{",
    "void AttachTestJoystick(const char *typeName)\n{\n#ifdef SDL_VIRTUAL_JOYSTICK_DESC_VERSION",
    1,
)
s = s.replace(
    '        fprintf(stderr, "test pad: attached a virtual joystick of type %s\\n", typeName);\n}',
    '        fprintf(stderr, "test pad: attached a virtual joystick of type %s\\n", typeName);\n#endif\n}',
    1,
)
s = s.replace(
    "void AttachTestPad()\n{",
    "void AttachTestPad()\n{\n#ifdef SDL_VIRTUAL_JOYSTICK_DESC_VERSION",
    1,
)
s = s.replace(
    '        fprintf(stderr, "test pad: %s\\n", SDL_GetError());\n}',
    '        fprintf(stderr, "test pad: %s\\n", SDL_GetError());\n#endif\n}',
    1,
)

# Add 480x360 and 512x384 scaled render modes for Mali-G31 performance
s = s.replace(
    "    {640, 480},   {800, 600},",
    "    {480, 360},   {512, 384},   {640, 480},   {800, 600},",
    1,
)
s = s.replace(
    "    if (width < 640 || height < 480 || count >= maxModes)",
    "    if (width < 480 || height < 360 || count >= maxModes)",
    1,
)

# Enable SDL_INIT_HAPTIC
s = s.replace(
    "SDL_InitSubSystem(SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER)",
    "SDL_InitSubSystem(SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER | SDL_INIT_HAPTIC)",
    1,
)

controls_code = """const int TRIGGER_PRESSED = 32767 * 3 / 10;

enum G350Btn {
    GB_NONE = 0, GB_A, GB_B, GB_X, GB_Y,
    GB_L1, GB_R1, GB_L2, GB_R2, GB_L3, GB_R3,
    GB_SELECT, GB_START, GB_FN,
    GB_UP, GB_DOWN, GB_LEFT, GB_RIGHT
};

struct G350Layout {
    G350Btn foot[16];
    G350Btn veh[16];
    bool loaded;
};

G350Layout g350Layout;
Uint32 g350LastStartTick = 0;
bool g350RumbleTested = false;

G350Btn ParseBtnName(const char *name) {
    while (*name == ' ' || *name == '\\t') name++;
    char buf[32]; int n = 0;
    while (name[n] && name[n] != ' ' && name[n] != '\\t' && name[n] != '\\r' && name[n] != '\\n' && n < 31) {
        char c = name[n];
        if (c >= 'a' && c <= 'z') c -= 32;
        buf[n++] = c;
    }
    buf[n] = 0;
    if (!strcmp(buf, "A")) return GB_A;
    if (!strcmp(buf, "B")) return GB_B;
    if (!strcmp(buf, "X")) return GB_X;
    if (!strcmp(buf, "Y")) return GB_Y;
    if (!strcmp(buf, "L1")) return GB_L1;
    if (!strcmp(buf, "R1")) return GB_R1;
    if (!strcmp(buf, "L2")) return GB_L2;
    if (!strcmp(buf, "R2")) return GB_R2;
    if (!strcmp(buf, "L3")) return GB_L3;
    if (!strcmp(buf, "R3")) return GB_R3;
    if (!strcmp(buf, "SELECT") || !strcmp(buf, "BACK")) return GB_SELECT;
    if (!strcmp(buf, "START")) return GB_START;
    if (!strcmp(buf, "FN") || !strcmp(buf, "GUIDE")) return GB_FN;
    if (!strcmp(buf, "DPAD_UP") || !strcmp(buf, "UP")) return GB_UP;
    if (!strcmp(buf, "DPAD_DOWN") || !strcmp(buf, "DOWN")) return GB_DOWN;
    if (!strcmp(buf, "DPAD_LEFT") || !strcmp(buf, "LEFT")) return GB_LEFT;
    if (!strcmp(buf, "DPAD_RIGHT") || !strcmp(buf, "RIGHT")) return GB_RIGHT;
    return GB_NONE;
}

void LoadG350Controls() {
    if (g350Layout.loaded) return;
    g350Layout.loaded = true;
    memset(g350Layout.foot, 0, sizeof(g350Layout.foot));
    memset(g350Layout.veh, 0, sizeof(g350Layout.veh));
    g350Layout.foot[0]  = GB_B;
    g350Layout.foot[1]  = GB_A;
    g350Layout.foot[2]  = GB_X;
    g350Layout.foot[3]  = GB_Y;
    g350Layout.foot[4]  = GB_L2;
    g350Layout.foot[5]  = GB_R2;
    g350Layout.foot[6]  = GB_L1;
    g350Layout.foot[7]  = GB_R1;
    g350Layout.foot[8]  = GB_SELECT;
    g350Layout.foot[9]  = GB_L3;
    g350Layout.foot[10] = GB_R3;
    g350Layout.foot[12] = GB_UP;
    g350Layout.foot[13] = GB_RIGHT;
    g350Layout.foot[14] = GB_DOWN;
    g350Layout.foot[15] = GB_LEFT;

    g350Layout.veh[0]  = GB_B;
    g350Layout.veh[1]  = GB_A;
    g350Layout.veh[2]  = GB_X;
    g350Layout.veh[3]  = GB_Y;
    g350Layout.veh[4]  = GB_L2;
    g350Layout.veh[5]  = GB_R2;
    g350Layout.veh[6]  = GB_L1;
    g350Layout.veh[7]  = GB_R1;
    g350Layout.veh[8]  = GB_SELECT;
    g350Layout.veh[9]  = GB_L3;
    g350Layout.veh[10] = GB_R3;
    g350Layout.veh[12] = GB_UP;
    g350Layout.veh[14] = GB_DOWN;

    FILE *f = fopen("controls.ini", "r");
    if (!f) f = fopen("../controls.ini", "r");
    if (!f) {
        fprintf(stderr, "controls: no controls.ini, using PS2 Classic defaults\\n");
        return;
    }
    int section = 0;
    char line[256];
    while (fgets(line, sizeof(line), f)) {
        char *p = line;
        while (*p == ' ' || *p == '\\t') p++;
        if (*p == '#' || *p == ';' || *p == '\\r' || *p == '\\n' || !*p) continue;
        if (*p == '[') {
            if (!strncasecmp(p, "[OnFoot]", 8)) section = 1;
            else if (!strncasecmp(p, "[InVehicle]", 11)) section = 2;
            else section = 0;
            continue;
        }
        char *eq = strchr(p, '=');
        if (!eq || !section) continue;
        *eq = 0;
        char *k = p;
        char *ke = eq - 1;
        while (ke >= k && (*ke == ' ' || *ke == '\\t')) *ke-- = 0;
        G350Btn b = ParseBtnName(eq + 1);
        if (section == 1) {
            if (!strcasecmp(k, "Fire")) g350Layout.foot[0] = b;
            else if (!strcasecmp(k, "Sprint")) g350Layout.foot[1] = b;
            else if (!strcasecmp(k, "Jump")) g350Layout.foot[2] = b;
            else if (!strcasecmp(k, "EnterExit")) g350Layout.foot[3] = b;
            else if (!strcasecmp(k, "WeaponPrev")) g350Layout.foot[4] = b;
            else if (!strcasecmp(k, "WeaponNext")) g350Layout.foot[5] = b;
            else if (!strcasecmp(k, "AnswerPhone")) g350Layout.foot[6] = b;
            else if (!strcasecmp(k, "Aim")) g350Layout.foot[7] = b;
            else if (!strcasecmp(k, "Camera")) g350Layout.foot[8] = b;
            else if (!strcasecmp(k, "Crouch")) g350Layout.foot[9] = b;
            else if (!strcasecmp(k, "LookBehind")) g350Layout.foot[10] = b;
            else if (!strcasecmp(k, "GroupFwd")) g350Layout.foot[12] = b;
            else if (!strcasecmp(k, "ConvYes")) g350Layout.foot[13] = b;
            else if (!strcasecmp(k, "GroupBwd")) g350Layout.foot[14] = b;
            else if (!strcasecmp(k, "ConvNo")) g350Layout.foot[15] = b;
        } else if (section == 2) {
            if (!strcasecmp(k, "Fire")) g350Layout.veh[0] = b;
            else if (!strcasecmp(k, "Accelerate")) g350Layout.veh[1] = b;
            else if (!strcasecmp(k, "Brake")) g350Layout.veh[2] = b;
            else if (!strcasecmp(k, "EnterExit")) g350Layout.veh[3] = b;
            else if (!strcasecmp(k, "LookLeft")) g350Layout.veh[4] = b;
            else if (!strcasecmp(k, "LookRight")) g350Layout.veh[5] = b;
            else if (!strcasecmp(k, "FireAlt")) g350Layout.veh[6] = b;
            else if (!strcasecmp(k, "Handbrake")) g350Layout.veh[7] = b;
            else if (!strcasecmp(k, "Camera")) g350Layout.veh[8] = b;
            else if (!strcasecmp(k, "Horn")) g350Layout.veh[9] = b;
            else if (!strcasecmp(k, "SubMission")) g350Layout.veh[10] = b;
            else if (!strcasecmp(k, "RadioUp")) g350Layout.veh[12] = b;
            else if (!strcasecmp(k, "RadioDown")) g350Layout.veh[14] = b;
        }
    }
    fclose(f);
    fprintf(stderr, "controls: loaded controls.ini\\n");
}

bool IsG350BtnDown(SDL_GameController *c, G350Btn b) {
    switch (b) {
    case GB_A:      return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_A) != 0;
    case GB_B:      return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_B) != 0;
    case GB_X:      return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_X) != 0;
    case GB_Y:      return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_Y) != 0;
    case GB_L1:     return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_LEFTSHOULDER) != 0;
    case GB_R1:     return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_RIGHTSHOULDER) != 0;
    case GB_L2:     return SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERLEFT) > TRIGGER_PRESSED;
    case GB_R2:     return SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERRIGHT) > TRIGGER_PRESSED;
    case GB_L3:     return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_LEFTSTICK) != 0;
    case GB_R3:     return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_RIGHTSTICK) != 0;
    case GB_SELECT: return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_BACK) != 0;
    case GB_START:  return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_START) != 0;
    case GB_FN:     return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_GUIDE) != 0;
    case GB_UP:     return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_DPAD_UP) != 0;
    case GB_DOWN:   return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_DPAD_DOWN) != 0;
    case GB_LEFT:   return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_DPAD_LEFT) != 0;
    case GB_RIGHT:  return SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_DPAD_RIGHT) != 0;
    default:        return false;
    }
}"""

s = s.replace("const int TRIGGER_PRESSED = 32767 * 3 / 10;", controls_code, 1)

ctrl_cases = """        case SDL_CONTROLLERBUTTONDOWN:
        case SDL_CONTROLLERBUTTONUP: {
            bool down = sdl.type == SDL_CONTROLLERBUTTONDOWN;
            SDL_GameController *c = (!pads.empty() && pads[0].controller) ? pads[0].controller : NULL;
            if (down && c) {
                bool sel = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_BACK) != 0;
                bool sta = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_START) != 0;
                bool fn  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_GUIDE) != 0;
                bool bx  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_X) != 0;
                if ((sel && sta) || (fn && bx)) {
                    event->type = PORT_EVENT_QUIT;
                    return true;
                }
            }
            int key = 0;
            if (sdl.cbutton.button == SDL_CONTROLLER_BUTTON_START) {
                if (down) {
                    Uint32 now = SDL_GetTicks();
                    if (now - g350LastStartTick < 250) break;
                    g350LastStartTick = now;
                }
                key = rsESC;
            } else if (FrontEndMenuManager.m_field5c) {
                switch (sdl.cbutton.button) {
                case SDL_CONTROLLER_BUTTON_DPAD_UP:    key = rsUP; break;
                case SDL_CONTROLLER_BUTTON_DPAD_DOWN:  key = rsDOWN; break;
                case SDL_CONTROLLER_BUTTON_DPAD_LEFT:  key = rsLEFT; break;
                case SDL_CONTROLLER_BUTTON_DPAD_RIGHT: key = rsRIGHT; break;
                case SDL_CONTROLLER_BUTTON_A:          key = rsENTER; break;
                case SDL_CONTROLLER_BUTTON_B:          key = rsESC; break;
                }
            }
            if (key) {
                event->type = PORT_EVENT_KEY;
                event->down = down;
                event->key = key;
                return true;
            }
            break;
        }
        case SDL_KEYDOWN:"""
s = s.replace("        case SDL_KEYDOWN:", ctrl_cases, 1)

pad_state_new = """        LoadG350Controls();
        if (!g350RumbleTested) {
            g350RumbleTested = true;
            int rc = SDL_GameControllerRumble(c, 50000, 50000, 150);
            fprintf(stderr, "rumble: startup test rc=%d (err=%s)\\n", rc, rc < 0 ? SDL_GetError() : "ok");
        }
        const G350Btn *map = (FindPlayerVehicle() != NULL) ? g350Layout.veh : g350Layout.foot;
        for (int i = 0; i < 16; i++) {
            if (map[i] != GB_NONE && IsG350BtnDown(c, map[i]))
                state->buttons[i] = 0x80;
        }
        return true;"""

pad_state_old = """        for (int i = 0; i < NUM_CONTROLLER_BUTTONS; i++)
            if (controllerButtons[i] != SDL_CONTROLLER_BUTTON_INVALID &&
                SDL_GameControllerGetButton(c, controllerButtons[i]))
                state->buttons[i] = 0x80;
        if (SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERLEFT) > TRIGGER_PRESSED)
            state->buttons[4] = 0x80;
        if (SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERRIGHT) > TRIGGER_PRESSED)
            state->buttons[5] = 0x80;
        return true;"""

assert pad_state_old in s, "pad_state_old not found!"
s = s.replace(pad_state_old, pad_state_new, 1)

s += """
void PortPadRumble(int pad, unsigned short low, unsigned short high, unsigned durationMs)
{
    if (pad >= 0 && pad < (int)pads.size() && pads[pad].controller)
        SDL_GameControllerRumble(pads[pad].controller, low, high, durationMs);
}
"""

open(p, "w").write(s)

# ==============================================================================
# SilentPatchSA Batch 1 (adapted from SilentPatch, MIT License,
# Copyright (c) 2024 Adrian Zdanowicz / Silent)
# ==============================================================================

# S1. ColModel.cpp: zero-initialize CCollisionData flags & shadow fields on Malloc/new
p = "src/Game/Collision/ColModel.cpp"
s = open(p).read()

col_ctor_old = """      m_pTriCompressedShadVectorArray(NULL),
      m_pShadTriangleArray(NULL)
{
}"""
col_ctor_new = """      m_pTriCompressedShadVectorArray(NULL),
      m_pShadTriangleArray(NULL)
{
#ifdef PLATFORM_LINUX
    m_flags = 0;
#endif
}"""
assert col_ctor_old in s, "CCollisionData ctor not found!"
s = s.replace(col_ctor_old, col_ctor_new, 1)

col_alloc1_old = """    m_pColData->m_pTrianglePlaneArray = NULL;
    m_pColData->m_useDisksNotLines = bUseDisksNotLines;
}"""
col_alloc1_new = """    m_pColData->m_pTrianglePlaneArray = NULL;
#ifdef PLATFORM_LINUX
    m_pColData->m_flags = 0;
    m_pColData->m_useDisksNotLines = bUseDisksNotLines;
    m_pColData->m_nNoOfShadTriangles = 0;
    m_pColData->m_nNoOfShadTriangleVerts = 0;
    m_pColData->m_pTriCompressedShadVectorArray = NULL;
    m_pColData->m_pShadTriangleArray = NULL;
#else
    m_pColData->m_useDisksNotLines = bUseDisksNotLines;
#endif
}"""
assert col_alloc1_old in s, "CColModel::AllocateData(numSpheres...) end not found!"
s = s.replace(col_alloc1_old, col_alloc1_new, 1)

col_alloc2_old = """void CColModel::AllocateData(int32 size)
{
    m_useSingleAlloc = true;

    m_pColData = (CCollisionData *)CMemoryMgr::Malloc(size, 0);
}"""
col_alloc2_new = """void CColModel::AllocateData(int32 size)
{
    m_useSingleAlloc = true;

    m_pColData = (CCollisionData *)CMemoryMgr::Malloc(size, 0);
#ifdef PLATFORM_LINUX
    if (m_pColData && size >= (int32)sizeof(CCollisionData))
    {
        m_pColData->m_flags = 0;
        m_pColData->m_nNoOfShadTriangles = 0;
        m_pColData->m_nNoOfShadTriangleVerts = 0;
        m_pColData->m_pTriCompressedShadVectorArray = NULL;
        m_pColData->m_pShadTriangleArray = NULL;
    }
#endif
}"""
assert col_alloc2_old in s, "CColModel::AllocateData(size) not found!"
s = s.replace(col_alloc2_old, col_alloc2_new, 1)
open(p, "w").write(s)

# S2. FileLoader_overlay.cpp: initialize wheelId/wheelScale/wheelScaleRear in LoadVehicleObject (Skimmer UB fix)
p = "src/Game/Core/FileLoader_overlay.cpp"
s = open(p).read()
skimmer_old = """    int32 wheelId;
    float wheelScale, wheelScaleRear;"""
skimmer_new = """#ifdef PLATFORM_LINUX
    int32 wheelId = 0;
    float wheelScale = 1.0f, wheelScaleRear = 1.0f;
#else
    int32 wheelId;
    float wheelScale, wheelScaleRear;
#endif"""
assert skimmer_old in s, "LoadVehicleObject wheelId/wheelScale locals not found!"
s = s.replace(skimmer_old, skimmer_new, 1)
open(p, "w").write(s)

# S3. Object.cpp: two-pass TryToFreeUpTempObjects (vending machine object-pool crash fix)
p = "src/Game/Objects/Object.cpp"
s = open(p).read()
temp_obj_old = """void CObject::TryToFreeUpTempObjects(int32 num)
{
    CObject *pObj;
    CObjectPool &pObjPool = CPools::GetObjectPool();
    int32 i = pObjPool.GetSize();

    while (i)
    {
        i--;
        if (num <= 0)
            return;

        pObj = pObjPool.GetSlot(i);
        if (pObj)
        {
            if (pObj->ObjectCreatedBy == TEMP_OBJECT && !pObj->IsVisible())
            {
                CWorld::Remove(pObj);
                delete pObj;
                num--;
            }
        }
    }
}"""
temp_obj_new = """void CObject::TryToFreeUpTempObjects(int32 num)
{
    CObject *pObj;
    CObjectPool &pObjPool = CPools::GetObjectPool();
    int32 i = pObjPool.GetSize();

    while (i)
    {
        i--;
        if (num <= 0)
            return;

        pObj = pObjPool.GetSlot(i);
        if (pObj)
        {
            if (pObj->ObjectCreatedBy == TEMP_OBJECT && !pObj->IsVisible())
            {
                CWorld::Remove(pObj);
                delete pObj;
                num--;
            }
        }
    }
#ifdef PLATFORM_LINUX
    i = pObjPool.GetSize();
    while (i)
    {
        i--;
        if (num <= 0)
            return;

        pObj = pObjPool.GetSlot(i);
        if (pObj && pObj->ObjectCreatedBy == TEMP_OBJECT)
        {
            CWorld::Remove(pObj);
            delete pObj;
            num--;
        }
    }
#endif
}"""
assert temp_obj_old in s, "CObject::TryToFreeUpTempObjects not found!"
s = s.replace(temp_obj_old, temp_obj_new, 1)
open(p, "w").write(s)

# S4. Init_overlay.cpp: TimeCycle default fDirLightMult=1.0f, float scale & broken RAINY_COUNTRYSIDE fix
p = "src/Game/Core/Init_overlay.cpp"
s = open(p).read()
tc_var_old = "    float fDirLightMult;"
tc_var_new = """#ifdef PLATFORM_LINUX
    float fDirLightMult = 1.0f;
    int32 lastAmbR = 0, lastAmbG = 0, lastAmbB = 0;
#else
    float fDirLightMult;
#endif"""
assert tc_var_old in s, "CTimeCycle::Initialise fDirLightMult not found!"
s = s.replace(tc_var_old, tc_var_new, 1)

tc_sscanf_old = """            sscanf(pLine,
                   "%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %f %f %f %d %d %d %f %f %f %d %d %d "
                   "%d %d %d %f %f %f %f  %f %f %f %f  %f %f %f %f %f %d %d %f",
                   &nAmbR, &nAmbG, &nAmbB, &nAmbR_Obj, &nAmbG_Obj, &nAmbB_Obj, &nDirR, &nDirG, &nDirB, &nSkyTopR,
                   &nSkyTopG, &nSkyTopB, &nSkyBotR, &nSkyBotG, &nSkyBotB, &nSunCoreR, &nSunCoreG, &nSunCoreB,
                   &nSunCoronaR, &nSunCoronaG, &nSunCoronaB, &fSunSize, &fSpriteSize, &fSpriteBrightness,
                   &nShadowStrength, &nLightShadowStrength, &nPoleShadowStrength, &fFarClip, &fFogStart,
                   &fLightsOnGroundBrightness, &nCloudR, &nCloudG, &nCloudB, &nFluffBotR, &nFluffBotG, &nFluffBotB,
                   &fWaterRed, &fWaterGreen, &fWaterBlue, &fWaterAlpha, &fPostFx1Alpha, &fPostFx1Red, &fPostFx1Green,
                   &fPostFx1Blue, &fPostFx2Alpha, &fPostFx2Red, &fPostFx2Green, &fPostFx2Blue, &fCloudAlpha,
                   &nHighLightMinIntensity, &nWaterFogAlpha, &fDirLightMult);"""
tc_sscanf_new = """#ifdef PLATFORM_LINUX
            fDirLightMult = 1.0f;
            int32 nParsed =
#endif
            sscanf(pLine,
                   "%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %f %f %f %d %d %d %f %f %f %d %d %d "
                   "%d %d %d %f %f %f %f  %f %f %f %f  %f %f %f %f %f %d %d %f",
                   &nAmbR, &nAmbG, &nAmbB, &nAmbR_Obj, &nAmbG_Obj, &nAmbB_Obj, &nDirR, &nDirG, &nDirB, &nSkyTopR,
                   &nSkyTopG, &nSkyTopB, &nSkyBotR, &nSkyBotG, &nSkyBotB, &nSunCoreR, &nSunCoreG, &nSunCoreB,
                   &nSunCoronaR, &nSunCoronaG, &nSunCoronaB, &fSunSize, &fSpriteSize, &fSpriteBrightness,
                   &nShadowStrength, &nLightShadowStrength, &nPoleShadowStrength, &fFarClip, &fFogStart,
                   &fLightsOnGroundBrightness, &nCloudR, &nCloudG, &nCloudB, &nFluffBotR, &nFluffBotG, &nFluffBotB,
                   &fWaterRed, &fWaterGreen, &fWaterBlue, &fWaterAlpha, &fPostFx1Alpha, &fPostFx1Red, &fPostFx1Green,
                   &fPostFx1Blue, &fPostFx2Alpha, &fPostFx2Red, &fPostFx2Green, &fPostFx2Blue, &fCloudAlpha,
                   &nHighLightMinIntensity, &nWaterFogAlpha, &fDirLightMult);
#ifdef PLATFORM_LINUX
            if (nParsed <= 49)
            {
                fDirLightMult = 1.0f;
                sscanf(pLine,
                       "%*d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %f %f %f %d %d %d %f %f %f %d %d %d "
                       "%d %d %d %f %f %f %f %f %f %f %f %f %f %f %f %f %d %d %f",
                       &nAmbR_Obj, &nAmbG_Obj, &nAmbB_Obj, &nDirR, &nDirG, &nDirB, &nSkyTopR, &nSkyTopG, &nSkyTopB,
                       &nSkyBotR, &nSkyBotG, &nSkyBotB, &nSunCoreR, &nSunCoreG, &nSunCoreB, &nSunCoronaR,
                       &nSunCoronaG, &nSunCoronaB, &fSunSize, &fSpriteSize, &fSpriteBrightness, &nShadowStrength,
                       &nLightShadowStrength, &nPoleShadowStrength, &fFarClip, &fFogStart, &fLightsOnGroundBrightness,
                       &nCloudR, &nCloudG, &nCloudB, &nFluffBotR, &nFluffBotG, &nFluffBotB, &fWaterRed, &fWaterGreen,
                       &fWaterBlue, &fWaterAlpha, &fPostFx1Alpha, &fPostFx1Red, &fPostFx1Green, &fPostFx1Blue,
                       &fPostFx2Alpha, &fPostFx2Red, &fPostFx2Green, &fPostFx2Blue, &fCloudAlpha,
                       &nHighLightMinIntensity, &nWaterFogAlpha, &fDirLightMult);
                nAmbR = lastAmbR;
                nAmbG = lastAmbG;
                nAmbB = lastAmbB;
            }
            else
            {
                lastAmbR = nAmbR;
                lastAmbG = nAmbG;
                lastAmbB = nAmbB;
            }
#endif"""
assert tc_sscanf_old in s, "CTimeCycle::Initialise sscanf not found!"
s = s.replace(tc_sscanf_old, tc_sscanf_new, 1)

tc_mult_old = """            m_nDirectionalMult[Weathers][i] = fDirLightMult;
            m_nDirectionalMult[Weathers][i] *= 100.0f;"""
tc_mult_new = """#ifdef PLATFORM_LINUX
            {
                float dirMultScaled = fDirLightMult * 100.0f;
                if (dirMultScaled < 0.0f) dirMultScaled = 0.0f;
                else if (dirMultScaled > 255.0f) dirMultScaled = 255.0f;
                m_nDirectionalMult[Weathers][i] = (UInt8)dirMultScaled;
            }
#else
            m_nDirectionalMult[Weathers][i] = fDirLightMult;
            m_nDirectionalMult[Weathers][i] *= 100.0f;
#endif"""
assert tc_mult_old in s, "CTimeCycle::Initialise m_nDirectionalMult not found!"
s = s.replace(tc_mult_old, tc_mult_new, 1)
open(p, "w").write(s)

# S5. StencilShadows.cpp: lazy one-time 72 KB scratchpad allocation instead of 3x Malloc/Free per frame
p = "src/Game/Renderer/StencilShadows.cpp"
s = open(p).read()
ss_alloc_old = """    pStencilShadowEdges = (CStencilShadowEdge *)CMemoryMgr::Malloc(0x6000, 0);
    pointIn = (CVector *)CMemoryMgr::Malloc(0x6000, 0);
    pointOut = (CVector *)CMemoryMgr::Malloc(0x6000, 0);"""
ss_alloc_new = """#ifdef PLATFORM_LINUX
    static char *s_pStencilShadowPad = NULL;
    if (!s_pStencilShadowPad)
        s_pStencilShadowPad = (char *)CMemoryMgr::Malloc(3 * 0x6000, 0);
    pStencilShadowEdges = (CStencilShadowEdge *)s_pStencilShadowPad;
    pointIn = (CVector *)(s_pStencilShadowPad + 0x6000);
    pointOut = (CVector *)(s_pStencilShadowPad + 2 * 0x6000);
#else
    pStencilShadowEdges = (CStencilShadowEdge *)CMemoryMgr::Malloc(0x6000, 0);
    pointIn = (CVector *)CMemoryMgr::Malloc(0x6000, 0);
    pointOut = (CVector *)CMemoryMgr::Malloc(0x6000, 0);
#endif"""
assert ss_alloc_old in s, "StencilShadows Malloc block not found!"
s = s.replace(ss_alloc_old, ss_alloc_new, 1)

ss_free_old = """    CMemoryMgr::Free(pStencilShadowEdges);
    pStencilShadowEdges = NULL;
    CMemoryMgr::Free(pointIn);
    pointIn = NULL;
    CMemoryMgr::Free(pointOut);
    pointOut = NULL;"""
ss_free_new = """#ifndef PLATFORM_LINUX
    CMemoryMgr::Free(pStencilShadowEdges);
    CMemoryMgr::Free(pointIn);
    CMemoryMgr::Free(pointOut);
#endif
    pStencilShadowEdges = NULL;
    pointIn = NULL;
    pointOut = NULL;"""
assert ss_free_old in s, "StencilShadows Free block not found!"
s = s.replace(ss_free_old, ss_free_new, 1)
open(p, "w").write(s)

# S6. Ped.cpp: defer deletion of moving-list entities in DropEntityThatThisPedIsHolding (gang recruitment UAF fix)
p = "src/Game/Peds/Ped.cpp"
s = open(p).read()
drop_old = """            if (!(pEntityBeingHeld->GetIsTypeObject() &&
                  ((CObject *)pEntityBeingHeld)->ObjectCreatedBy == MISSION_OBJECT))
            {
                pEntityBeingHeld->DeleteRwObject();
                CWorld::Remove(pEntityBeingHeld);
                delete pEntityBeingHeld;
            }"""
drop_new = """            if (!(pEntityBeingHeld->GetIsTypeObject() &&
                  ((CObject *)pEntityBeingHeld)->ObjectCreatedBy == MISSION_OBJECT))
            {
#ifdef PLATFORM_LINUX
                if ((pEntityBeingHeld->GetIsTypeObject() || pEntityBeingHeld->GetIsTypePed() ||
                     pEntityBeingHeld->GetIsTypeVehicle()) &&
                    ((CPhysical *)pEntityBeingHeld)->m_pMovingListNode)
                {
                    pEntityBeingHeld->m_nFlags.bRemoveFromWorld = true;
                }
                else
#endif
                {
                    pEntityBeingHeld->DeleteRwObject();
                    CWorld::Remove(pEntityBeingHeld);
                    delete pEntityBeingHeld;
                }
            }"""
assert drop_old in s, "CPed::DropEntityThatThisPedIsHolding delete block not found!"
s = s.replace(drop_old, drop_new, 1)
open(p, "w").write(s)

# S7. Weapon.cpp: check bInVehicle in TargetWeaponRangeMultiplier (AI accuracy bug fix)
p = "src/Game/Weapons/Weapon.cpp"
s = open(p).read()
ai_acc_old = """            CPed *pPed = (CPed *)pTarget;
            if (pPed->m_pMyVehicle)"""
ai_acc_new = """            CPed *pPed = (CPed *)pTarget;
#ifdef PLATFORM_LINUX
            if (pPed->m_nPedFlags.bInVehicle && pPed->m_pMyVehicle)
#else
            if (pPed->m_pMyVehicle)
#endif"""
assert ai_acc_old in s, "CWeapon::TargetWeaponRangeMultiplier m_pMyVehicle check not found!"
s = s.replace(ai_acc_old, ai_acc_new, 1)
open(p, "w").write(s)

# S8. Physical.cpp: use GetPieceTypeB() when fReverseNormal < 0 in SetDamagedPieceRecord (car collision damage fix)
p = "src/Game/Core/Physical.cpp"
s = open(p).read()
car_dmg_old = """    if (fImpulseMagnitude > m_fDamageImpulseMagnitude)
    {
        m_nDamagedPieceType = colPoint.GetPieceTypeA();"""
car_dmg_new = """    if (fImpulseMagnitude > m_fDamageImpulseMagnitude)
    {
#ifdef PLATFORM_LINUX
        m_nDamagedPieceType = (fReverseNormal >= 0.0f) ? colPoint.GetPieceTypeA() : colPoint.GetPieceTypeB();
#else
        m_nDamagedPieceType = colPoint.GetPieceTypeA();
#endif"""
assert car_dmg_old in s, "CPhysical::SetDamagedPieceRecord not found!"
s = s.replace(car_dmg_old, car_dmg_new, 1)
open(p, "w").write(s)

# S9 & S11a. osw_linux.cpp: skip EAX/NVIDIA intro splashes + update RsGlobal before SetupBackBufferVertex
p = "port/linux/platform/osw_linux.cpp"
s = open(p).read()
splash_old = """            case GS_START_UP:
                CLoadingScreen::LoadSplashes(true, false);
                CLoadingScreen::Init(true, true);
                CLoadingScreen::DoPCTitleFadeIn();
                CLoadingScreen::DoPCTitleFadeOut();
                CLoadingScreen::Shutdown(false);
                CLoadingScreen::LoadSplashes(true, true);
                CLoadingScreen::Init(true, true);
                CLoadingScreen::DoPCTitleFadeIn();
                CLoadingScreen::DoPCTitleFadeOut();
                CLoadingScreen::Shutdown(false);
                gGameState = GS_INIT_LOGO_MPEG;
                break;"""
splash_new = """            case GS_START_UP:
                // Skip NVIDIA & EAX intro splashes for faster handheld boot (SilentPatch SkipIntroSplashes)
                gGameState = GS_INIT_LOGO_MPEG;
                break;"""
assert splash_old in s, "osw_linux.cpp GS_START_UP splash block not found!"
s = s.replace(splash_old, splash_new, 1)

vidmode_old = """    CPostEffects::SetupBackBufferVertex();
    RsGlobal.screenWidth = RwRasterGetWidth(RwCameraGetRaster(Scene.camera));
    RsGlobal.screenHeight = RwRasterGetHeight(RwCameraGetRaster(Scene.camera));"""
vidmode_new = """    RsGlobal.screenWidth = RwRasterGetWidth(RwCameraGetRaster(Scene.camera));
    RsGlobal.screenHeight = RwRasterGetHeight(RwCameraGetRaster(Scene.camera));
    CPostEffects::SetupBackBufferVertex();"""
assert vidmode_old in s, "osw_linux.cpp CSettings__SetCurrentVideoMode SetupBackBufferVertex block not found!"
s = s.replace(vidmode_old, vidmode_new, 1)
open(p, "w").write(s)

# S10. WeaponEffects.cpp: scale gamepad auto-aim, heat-seeking missile & co-op crosshairs to resolution
p = "src/Game/Weapons/WeaponEffects.cpp"
s = open(p).read()

we_hs1_old = """                    for (i = 0; i < 2; i++)
                    {
                        CSprite::RenderOneXLUSprite_Rotate_Aspect(
                            ScreenCoords.x, ScreenCoords.y, ScreenCoords.z,
                            SizeMult * CMaths::Min(28.0f, ScaleX) * faBorderMult[i],
                            SizeMult * CMaths::Min(20.0f, ScaleY) * faBorderMult[i], 0, 0, 0, 255, 0.01f, 0.0f, 255);
                    }
                    CSprite::RenderOneXLUSprite_Rotate_Aspect(
                        ScreenCoords.x, ScreenCoords.y, ScreenCoords.z, SizeMult * CMaths::Min(28.0f, ScaleX),
                        SizeMult * CMaths::Min(20.0f, ScaleY), gCrossHair[C].m_red, gCrossHair[C].m_green,
                        gCrossHair[C].m_blue, 255, 0.01f, 0.0f, gCrossHair[C].m_alpha);"""
we_hs1_new = """                    const float fChScaleX = (float)RsGlobal.screenWidth / 640.0f;
                    const float fChScaleY = (float)RsGlobal.screenHeight / 448.0f;
                    for (i = 0; i < 2; i++)
                    {
                        CSprite::RenderOneXLUSprite_Rotate_Aspect(
                            ScreenCoords.x, ScreenCoords.y, ScreenCoords.z,
                            SizeMult * CMaths::Min(28.0f, ScaleX) * faBorderMult[i] * fChScaleX,
                            SizeMult * CMaths::Min(20.0f, ScaleY) * faBorderMult[i] * fChScaleY, 0, 0, 0, 255, 0.01f, 0.0f, 255);
                    }
                    CSprite::RenderOneXLUSprite_Rotate_Aspect(
                        ScreenCoords.x, ScreenCoords.y, ScreenCoords.z, SizeMult * CMaths::Min(28.0f, ScaleX) * fChScaleX,
                        SizeMult * CMaths::Min(20.0f, ScaleY) * fChScaleY, gCrossHair[C].m_red, gCrossHair[C].m_green,
                        gCrossHair[C].m_blue, 255, 0.01f, 0.0f, gCrossHair[C].m_alpha);"""
assert we_hs1_old in s, "WeaponEffects heat-seeking outer crosshair not found!"
s = s.replace(we_hs1_old, we_hs1_new, 1)

we_hs2_old = """                    for (i = 0; i < 2; i++)
                    {
                        CSprite::RenderOneXLUSprite_Rotate_Aspect(
                            ScreenCoords.x - newx, ScreenCoords.y - newy, ScreenCoords.z,
                            SizeMult * CMaths::Min(28.0f, ScaleX) * faBorderMult[i],
                            SizeMult * CMaths::Min(20.0f, ScaleY) * faBorderMult[i], 0, 0, 0, 255, 0.01f, rotate, 255);
                    }
                    CSprite::RenderOneXLUSprite_Rotate_Aspect(
                        ScreenCoords.x - newx, ScreenCoords.y - newy, ScreenCoords.z,
                        SizeMult * CMaths::Min(28.0f, ScaleX), SizeMult * CMaths::Min(20.0f, ScaleY),
                        gCrossHair[C].m_red, gCrossHair[C].m_green, gCrossHair[C].m_blue, gCrossHair[C].m_alpha, 0.01f,
                        rotate, 255);"""
we_hs2_new = """                    for (i = 0; i < 2; i++)
                    {
                        CSprite::RenderOneXLUSprite_Rotate_Aspect(
                            ScreenCoords.x - newx, ScreenCoords.y - newy, ScreenCoords.z,
                            SizeMult * CMaths::Min(28.0f, ScaleX) * faBorderMult[i] * fChScaleX,
                            SizeMult * CMaths::Min(20.0f, ScaleY) * faBorderMult[i] * fChScaleY, 0, 0, 0, 255, 0.01f, rotate, 255);
                    }
                    CSprite::RenderOneXLUSprite_Rotate_Aspect(
                        ScreenCoords.x - newx, ScreenCoords.y - newy, ScreenCoords.z,
                        SizeMult * CMaths::Min(28.0f, ScaleX) * fChScaleX, SizeMult * CMaths::Min(20.0f, ScaleY) * fChScaleY,
                        gCrossHair[C].m_red, gCrossHair[C].m_green, gCrossHair[C].m_blue, gCrossHair[C].m_alpha, 0.01f,
                        rotate, 255);"""
assert we_hs2_old in s, "WeaponEffects heat-seeking inner crosshair not found!"
s = s.replace(we_hs2_old, we_hs2_new, 1)

we_tri_off_old = "                        static float TEST_EXTRA_TRI_SIZE = 15.0f;"
we_tri_off_new = "                        const float TEST_EXTRA_TRI_SIZE = 15.0f * ((float)RsGlobal.screenHeight / 448.0f);"
assert we_tri_off_old in s, "WeaponEffects TEST_EXTRA_TRI_SIZE not found!"
s = s.replace(we_tri_off_old, we_tri_off_new, 1)

we_pad_old = """                    float fInnerRadius = gCrossHair[C].m_fScale * 5.0f;
                    float fOuterRadius = gCrossHair[C].m_fScale * 25.0f;
                    if (ScreenCoords.z < 2.5f)
                        ScreenCoords.z = 2.5f;
                    float fTargetSizeMult = CWorld::Players[C].pPed->GetWeaponRadiusOnScreen();
                    if (fTargetSizeMult > 0.0f)
                    {
                        static float TARGET_AIM_RADIUS_MULT = 30.0f;
                        fInnerRadius = fTargetSizeMult * TARGET_AIM_RADIUS_MULT;
                        fOuterRadius = fInnerRadius + gCrossHair[C].m_fScale * 20.0f;
                    }"""
we_pad_new = """                    const float fCrosshairScaleY = (float)RsGlobal.screenHeight / 448.0f;
                    float fInnerRadius = gCrossHair[C].m_fScale * (5.0f * fCrosshairScaleY);
                    float fOuterRadius = gCrossHair[C].m_fScale * (25.0f * fCrosshairScaleY);
                    if (ScreenCoords.z < 2.5f)
                        ScreenCoords.z = 2.5f;
                    float fTargetSizeMult = CWorld::Players[C].pPed->GetWeaponRadiusOnScreen();
                    if (fTargetSizeMult > 0.0f)
                    {
                        static float TARGET_AIM_RADIUS_MULT = 30.0f;
                        fInnerRadius = fTargetSizeMult * (TARGET_AIM_RADIUS_MULT * fCrosshairScaleY);
                        fOuterRadius = fInnerRadius + gCrossHair[C].m_fScale * (20.0f * fCrosshairScaleY);
                    }"""
assert we_pad_old in s, "WeaponEffects gamepad auto-aim triangle block not found!"
s = s.replace(we_pad_old, we_pad_new, 1)

we_coop1_old = """        CSprite::RenderOneXLUSprite_Rotate_Aspect(
            (TheCamera.Cams[TheCamera.ActiveCam].X_Targetting + 1.0f) * RsGlobal.screenWidth * 0.5f,
            (TheCamera.Cams[TheCamera.ActiveCam].Y_Targetting + 1.0f) * RsGlobal.screenHeight * 0.5f, 100.0f, 10.0f,
            10.0f, 255, 128, 0, 128, 0.01f, (CTimer::GetTimeInMilliseconds() % 1024) * (TWOPI / 1024.0f), 255);"""
we_coop1_new = """        CSprite::RenderOneXLUSprite_Rotate_Aspect(
            (TheCamera.Cams[TheCamera.ActiveCam].X_Targetting + 1.0f) * RsGlobal.screenWidth * 0.5f,
            (TheCamera.Cams[TheCamera.ActiveCam].Y_Targetting + 1.0f) * RsGlobal.screenHeight * 0.5f, 100.0f,
            10.0f * ((float)RsGlobal.screenWidth / 640.0f), 10.0f * ((float)RsGlobal.screenHeight / 448.0f),
            255, 128, 0, 128, 0.01f, (CTimer::GetTimeInMilliseconds() % 1024) * (TWOPI / 1024.0f), 255);"""
assert we_coop1_old in s, "WeaponEffects co-op passenger crosshair not found!"
s = s.replace(we_coop1_old, we_coop1_new, 1)

we_coop2_old = """                CSprite::RenderOneXLUSprite_Rotate_Aspect(
                    ScreenCoords.x, ScreenCoords.y, ScreenCoords.z, SizeMult * ScaleX, SizeMult * ScaleY, Alpha, 0, 0,
                    Alpha, 0.01f, (CTimer::GetTimeInMilliseconds() % 1024) * (TWOPI / 1024.0f), 255);"""
we_coop2_new = """                CSprite::RenderOneXLUSprite_Rotate_Aspect(
                    ScreenCoords.x, ScreenCoords.y, ScreenCoords.z,
                    SizeMult * ScaleX * ((float)RsGlobal.screenWidth / 640.0f),
                    SizeMult * ScaleY * ((float)RsGlobal.screenHeight / 448.0f), Alpha, 0, 0,
                    Alpha, 0.01f, (CTimer::GetTimeInMilliseconds() % 1024) * (TWOPI / 1024.0f), 255);"""
assert we_coop2_old in s, "WeaponEffects co-op lock-on box not found!"
s = s.replace(we_coop2_old, we_coop2_new, 1)
open(p, "w").write(s)

# S11b. PostEffects.cpp: force HeatHazeFX reinit on SetupBackBufferVertex + scale UnderWaterRipple frequency
p = "src/Game/Renderer/PostEffects.cpp"
s = open(p).read()
pe_bb_old = """void CPostEffects::SetupBackBufferVertex()
{
    RwRect rect;"""
pe_bb_new = """void CPostEffects::SetupBackBufferVertex()
{
#ifdef PLATFORM_LINUX
    m_HeatHazeFXTypeLast = -1;
#endif
    RwRect rect;"""
assert pe_bb_old in s, "CPostEffects::SetupBackBufferVertex not found!"
s = s.replace(pe_bb_old, pe_bb_new, 1)

pe_water_old = """        UnderWaterRipple(col, m_xoffset * fXoffsetFactor * HUD_MULT_X,
                         m_yoffset * HUD_MULT_Y, m_waterStrength, m_waterSpeed,
                         m_waterFreq);"""
pe_water_new = """#ifdef PLATFORM_LINUX
        UnderWaterRipple(col, m_xoffset * fXoffsetFactor * HUD_MULT_X,
                         m_yoffset * HUD_MULT_Y, m_waterStrength, m_waterSpeed,
                         m_waterFreq / ((float)RsGlobal.screenHeight / 480.0f));
#else
        UnderWaterRipple(col, m_xoffset * fXoffsetFactor * HUD_MULT_X,
                         m_yoffset * HUD_MULT_Y, m_waterStrength, m_waterSpeed,
                         m_waterFreq);
#endif"""
assert pe_water_old in s, "CPostEffects::UnderWaterRipple call not found!"
s = s.replace(pe_water_old, pe_water_new, 1)
open(p, "w").write(s)

# S12a. Coronas.cpp: scale sun & headlight corona flares to resolution
p = "src/Game/Renderer/Coronas.cpp"
s = open(p).read()
cor_flare1_old = """                                    CSprite::RenderBufferedOneXLUSprite2D(
                                        pFlareDef->Position * (ShinyDudeScreen.x - HalfScreenWidth) + HalfScreenWidth,
                                        pFlareDef->Position * (ShinyDudeScreen.y - HalfScreenHeight) + HalfScreenHeight,
                                        pFlareDef->Size * 4.0f, pFlareDef->Size * 4.0f, TempCol, 255, 255);"""
cor_flare1_new = """                                    CSprite::RenderBufferedOneXLUSprite2D(
                                        pFlareDef->Position * (ShinyDudeScreen.x - HalfScreenWidth) + HalfScreenWidth,
                                        pFlareDef->Position * (ShinyDudeScreen.y - HalfScreenHeight) + HalfScreenHeight,
                                        pFlareDef->Size * 4.0f * ((float)ScreenWidth / 640.0f),
                                        pFlareDef->Size * 4.0f * ((float)ScreenHeight / 448.0f), TempCol, 255, 255);"""
assert cor_flare1_old in s, "Coronas sun flare RenderBufferedOneXLUSprite2D not found!"
s = s.replace(cor_flare1_old, cor_flare1_new, 1)

cor_flare2_old = """                                    CSprite::RenderBufferedOneXLUSprite2D(
                                        (pFlareDef->Position + 0.05f) * (ShinyDudeScreen.x - HalfScreenWidth) +
                                            HalfScreenWidth,
                                        (pFlareDef->Position + 0.05f) * (ShinyDudeScreen.y - HalfScreenHeight) +
                                            HalfScreenHeight,
                                        pFlareDef->Size, pFlareDef->Size, TempCol,
                                        (pFlareDef->IntensityMult * Intensity16) >> 8, 255);"""
cor_flare2_new = """                                    CSprite::RenderBufferedOneXLUSprite2D(
                                        (pFlareDef->Position + 0.05f) * (ShinyDudeScreen.x - HalfScreenWidth) +
                                            HalfScreenWidth,
                                        (pFlareDef->Position + 0.05f) * (ShinyDudeScreen.y - HalfScreenHeight) +
                                            HalfScreenHeight,
                                        pFlareDef->Size * ((float)ScreenWidth / 640.0f),
                                        pFlareDef->Size * ((float)ScreenHeight / 448.0f), TempCol,
                                        (pFlareDef->IntensityMult * Intensity16) >> 8, 255);"""
assert cor_flare2_old in s, "Coronas headlight red flare not found!"
s = s.replace(cor_flare2_old, cor_flare2_new, 1)

cor_flare3_old = """                                    CSprite::RenderBufferedOneXLUSprite2D(
                                        (pFlareDef->Position - 0.05f) * (ShinyDudeScreen.x - HalfScreenWidth) +
                                            HalfScreenWidth,
                                        (pFlareDef->Position - 0.05f) * (ShinyDudeScreen.y - HalfScreenHeight) +
                                            HalfScreenHeight,
                                        pFlareDef->Size, pFlareDef->Size, TempCol,
                                        (pFlareDef->IntensityMult * Intensity16) >> 8, 255);"""
cor_flare3_new = """                                    CSprite::RenderBufferedOneXLUSprite2D(
                                        (pFlareDef->Position - 0.05f) * (ShinyDudeScreen.x - HalfScreenWidth) +
                                            HalfScreenWidth,
                                        (pFlareDef->Position - 0.05f) * (ShinyDudeScreen.y - HalfScreenHeight) +
                                            HalfScreenHeight,
                                        pFlareDef->Size * ((float)ScreenWidth / 640.0f),
                                        pFlareDef->Size * ((float)ScreenHeight / 448.0f), TempCol,
                                        (pFlareDef->IntensityMult * Intensity16) >> 8, 255);"""
assert cor_flare3_old in s, "Coronas headlight blue flare not found!"
s = s.replace(cor_flare3_old, cor_flare3_new, 1)
open(p, "w").write(s)

# S12b. font.cpp: scale CFont::GetTextRect inner padding to resolution
p = "src/Game/Renderer/font.cpp"
s = open(p).read()
font_rect_old = """    if (Details.Centre)
    {
        pRect->left = x - (Details.Centrex * 0.5f + FONT_TEXT_RECT_MARGIN);
        pRect->right = x + (Details.Centrex * 0.5f + FONT_TEXT_RECT_MARGIN);
    }
    else if (Details.RightJustify)
    {
        pRect->left = Details.RightJustifyWrap - FONT_TEXT_RECT_MARGIN;
        pRect->right = x + FONT_TEXT_RECT_MARGIN;
    }
    else
    {
        pRect->left = x - FONT_TEXT_RECT_MARGIN;
        pRect->right = Details.WrapEnd + FONT_TEXT_RECT_MARGIN;
    }

    pRect->top = y - FONT_TEXT_RECT_MARGIN;
    // the line's height written out, where Android's calls GetHeight: the original has no copy of font.h's inline (#3901)
    pRect->bottom =
        y + (HALF_GLYPH_HEIGHT(Details.ScaleY, FONT_GLYPH_SIZE) + Details.ScaleY * FONT_LINE_SPACING) * NumberLines +
        FONT_TEXT_RECT_MARGIN;"""
font_rect_new = """#ifdef PLATFORM_LINUX
    const float marginX = FONT_TEXT_RECT_MARGIN * HUD_MULT_X;
    const float marginY = FONT_TEXT_RECT_MARGIN * HUD_MULT_Y;
#else
    const float marginX = FONT_TEXT_RECT_MARGIN;
    const float marginY = FONT_TEXT_RECT_MARGIN;
#endif
    if (Details.Centre)
    {
        pRect->left = x - (Details.Centrex * 0.5f + marginX);
        pRect->right = x + (Details.Centrex * 0.5f + marginX);
    }
    else if (Details.RightJustify)
    {
        pRect->left = Details.RightJustifyWrap - marginX;
        pRect->right = x + marginX;
    }
    else
    {
        pRect->left = x - marginX;
        pRect->right = Details.WrapEnd + marginX;
    }

    pRect->top = y - marginY;
    // the line's height written out, where Android's calls GetHeight: the original has no copy of font.h's inline (#3901)
    pRect->bottom =
        y + (HALF_GLYPH_HEIGHT(Details.ScaleY, FONT_GLYPH_SIZE) + Details.ScaleY * FONT_LINE_SPACING) * NumberLines +
        marginY;"""
assert font_rect_old in s, "CFont::GetTextRect margin block not found!"
s = s.replace(font_rect_old, font_rect_new, 1)
open(p, "w").write(s)

# S12c. hud.cpp: keep Mission Passed & Mission Title duration constant across resolutions (480x360/512x384)
p = "src/Game/FrontEnd/hud.cpp"
s = open(p).read()
hud_bm1_old = "            if (RsGlobal.screenWidth - 20 > BigMessageX[BIG_MESSAGE_COMPLETE])"
hud_bm1_new = "            if (620.0f > BigMessageX[BIG_MESSAGE_COMPLETE])"
assert hud_bm1_old in s, "CHud::DrawSuccessFailedMessage BigMessageX threshold not found!"
s = s.replace(hud_bm1_old, hud_bm1_new, 1)

hud_bm2_old = "            if (RsGlobal.screenWidth - 20 > BigMessageX[BIG_MESSAGE_TITLE])"
hud_bm2_new = "            if (620.0f > BigMessageX[BIG_MESSAGE_TITLE])"
assert hud_bm2_old in s, "CHud::DrawMissionTitle BigMessageX threshold not found!"
s = s.replace(hud_bm2_old, hud_bm2_new, 1)
open(p, "w").write(s)

# S12d. Frontend.cpp: scale DrawStandardMenus & PrintMap text wrap coordinates to resolution
p = "src/Game/FrontEnd/Frontend.cpp"
s = open(p).read()
menu_wrap_old = """    CFont::SetOrientation(FO_LEFT);
    CFont::SetWrapx(RsGlobal.screenWidth - 10);
    CFont::SetRightJustifyWrap(10.0f);"""
menu_wrap_new = """    CFont::SetOrientation(FO_LEFT);
    CFont::SetWrapx(RsGlobal.screenWidth - StretchX(10.0f));
    CFont::SetRightJustifyWrap(StretchX(10.0f));"""
assert menu_wrap_old in s, "CMenuManager::DrawStandardMenus wrap not found!"
s = s.replace(menu_wrap_old, menu_wrap_new, 1)

map_wrap1_old = """                CFont::SetFontStyle(FO_FONT_STYLE_HEADING);
                CFont::SetWrapx(640.0f);"""
map_wrap1_new = """                CFont::SetFontStyle(FO_FONT_STYLE_HEADING);
                CFont::SetWrapx(StretchX(640.0f));"""
assert map_wrap1_old in s, "CMenuManager::PrintMap SetWrapx(640.0f) not found!"
s = s.replace(map_wrap1_old, map_wrap1_new, 1)

map_wrap2_old = """                CFont::SetWrapx(RsGlobal.screenWidth - 40);
                CFont::SetRightJustifyWrap(84.0f);"""
map_wrap2_new = """                CFont::SetWrapx(RsGlobal.screenWidth - StretchX(40.0f));
                CFont::SetRightJustifyWrap(StretchX(84.0f));"""
assert map_wrap2_old in s, "CMenuManager::PrintMap legend wrap not found!"
s = s.replace(map_wrap2_old, map_wrap2_new, 1)

map_wrap3_old = """    DisplayingMap = false;
    CFont::SetWrapx(RsGlobal.screenWidth - 10);
    CFont::SetRightJustifyWrap(10.0f);"""
map_wrap3_new = """    DisplayingMap = false;
    CFont::SetWrapx(RsGlobal.screenWidth - StretchX(10.0f));
    CFont::SetRightJustifyWrap(StretchX(10.0f));"""
assert map_wrap3_old in s, "CMenuManager::PrintMap helper wrap not found!"
s = s.replace(map_wrap3_old, map_wrap3_new, 1)
open(p, "w").write(s)

# ==============================================================================
# SilentPatchSA Batch 2 (adapted from SilentPatch, MIT License,
# Copyright (c) 2024 Adrian Zdanowicz / Silent)
# ==============================================================================

# S13 & S14. script11.cpp: Gym glitch fix (COMMAND_GET_CURRENT_DATE) & CREATE_BIRDS float-as-int fix
p = "src/Game/Control/script11.cpp"
s = open(p).read()
s11_inc_old = '#include "../Core/Clock.h"'
s11_inc_new = '#include "../Core/Clock.h"\n#include "../Core/Stats.h"'
assert s11_inc_old in s, "script11.cpp Clock.h include not found!"
s = s.replace(s11_inc_old, s11_inc_new, 1)

gym_old = """    case COMMAND_GET_CURRENT_DATE:
        ScriptParams[0] = CClock::ms_nGameClockDays;
        ScriptParams[1] = CClock::ms_nGameClockMonths;
        StoreParameters(2);
        return 0;"""
gym_new = """    case COMMAND_GET_CURRENT_DATE:
#ifdef PLATFORM_LINUX
        if (strcmp(ScriptName, "gymbike") == 0 || strcmp(ScriptName, "gymbenc") == 0 ||
            strcmp(ScriptName, "gymtrea") == 0 || strcmp(ScriptName, "gymdumb") == 0)
        {
            ScriptParams[0] = CStats::StatTypesInt[STAT_DAYS_PASSED_IN_GAME - FIRST_INT_STAT] + 1;
            ScriptParams[1] = -1;
        }
        else
#endif
        {
            ScriptParams[0] = CClock::ms_nGameClockDays;
            ScriptParams[1] = CClock::ms_nGameClockMonths;
        }
        StoreParameters(2);
        return 0;"""
assert gym_old in s, "COMMAND_GET_CURRENT_DATE not found!"
s = s.replace(gym_old, gym_new, 1)

birds_old = """    case COMMAND_CREATE_BIRDS:
        CollectParameters(8);
        NewX = ScriptParams[0];
        NewY = ScriptParams[1];
        NewZ = ScriptParams[2];
        XComponent = ScriptParams[3];
        YComponent = ScriptParams[4];
        ZComponent = ScriptParams[5];"""
birds_new = """    case COMMAND_CREATE_BIRDS:
        CollectParameters(8);
#ifdef PLATFORM_LINUX
        NewX = *(float *)&ScriptParams[0];
        NewY = *(float *)&ScriptParams[1];
        NewZ = *(float *)&ScriptParams[2];
        XComponent = *(float *)&ScriptParams[3];
        YComponent = *(float *)&ScriptParams[4];
        ZComponent = *(float *)&ScriptParams[5];
#else
        NewX = ScriptParams[0];
        NewY = ScriptParams[1];
        NewZ = ScriptParams[2];
        XComponent = ScriptParams[3];
        YComponent = ScriptParams[4];
        ZComponent = ScriptParams[5];
#endif"""
assert birds_old in s, "COMMAND_CREATE_BIRDS not found!"
s = s.replace(birds_old, birds_new, 1)
open(p, "w").write(s)

# S15. script6.cpp & savegame_overlay.cpp: SCM mission & savegame bytecode fixes
#      (Basketball, Quadruple Stunt Bonus, Sweet's Girl, Mountain Cloud Boys, Ice Cold Killa,
#       Driving/Bike School Blackboard cones, Air Raid weapon restore, Supply Lines & Beefy Baron)
p = "src/Game/Control/script6.cpp"
s = open(p).read()

scm_helpers = """#include <string.h>
#ifdef PLATFORM_LINUX
namespace {
static uint8 *SpFindUniquePattern(uint8 *buf, size_t bufLen, const uint8 *pat, size_t patLen)
{
    if (!buf || !pat || patLen == 0 || bufLen < patLen)
        return NULL;
    uint8 *found = NULL;
    for (size_t i = 0; i + patLen <= bufLen; i++)
    {
        if (memcmp(buf + i, pat, patLen) == 0)
        {
            if (found)
                return NULL; // must match uniquely
            found = buf + i;
        }
    }
    return found;
}

static void SpBasketballFix(uint8 *pBuf, int32 nSize)
{
    int32 hits = 0;
    for (int32 i = 0; i + 4 <= nSize && hits < 7; i++)
    {
        uint32 bits = 0;
        memcpy(&bits, pBuf + i, 4);
        float repl = 0.0f;
        bool match = true;
        switch (bits)
        {
        case 0x449DE19Au: repl = 1291.8f; break;     // Save pickup X
        case 0xC4416AE1u: repl = -797.8284f; break;  // Save pickup Y
        case 0x44886C7Bu: repl = 1089.5f; break;     // Save pickup Z
        case 0x449DF852u: repl = 1286.8f; break;     // Save point X
        case 0xC44225C3u: repl = -797.69f; break;    // Save point Y
        case 0x44885C7Bu: repl = 1089.1f; break;     // Save point Z
        case 0x43373AE1u: repl = 90.0f; break;       // Save point A
        default: match = false; break;
        }
        if (match)
        {
            memcpy(pBuf + i, &repl, 4);
            hits++;
        }
    }
}

static void SpQuadrupleStuntBonus()
{
    static const uint8 pat[10] = { 0x20, 0x00, 0x02, 0x60, 0x14, 0x06, 0x00, 0x00, 0x80, 0x40 };
    static const uint8 repl[10] = { 0x18, 0x00, 0x02, 0x30, 0x14, 0x01, 0x04, 0x00, 0x00, 0x00 };
    uint8 *m = SpFindUniquePattern(CTheScripts::ScriptSpace, SIZE_MAIN_SCRIPT, pat, sizeof(pat));
    if (m)
        memcpy(m, repl, sizeof(repl));
}

static void SpSweetsGirlFix(uint8 *missionBuf)
{
    const int32 offsets[2] = { 2510, 2680 };
    for (int32 k = 0; k < 2; k++)
    {
        if (offsets[k] + 2 <= SIZE_MISSION_SCRIPT)
        {
            uint16 op = 0;
            memcpy(&op, missionBuf + offsets[k], 2);
            if (op == 0x0039u)
            {
                op = 0x0029u;
                memcpy(missionBuf + offsets[k], &op, 2);
            }
        }
    }
}

static void SpMountainCloudBoysFix(uint8 *missionBuf)
{
    static const uint8 pat[22] = {
        0xD6, 0x00, 0x04, 0x00, 0x39, 0x00, 0x03, 0xEF, 0x00, 0x04, 0x02,
        0x4D, 0x00, 0x01, 0x90, 0xF2, 0xFF, 0xFF, 0xD6, 0x00, 0x04, 0x01
    };
    static const uint8 repl[22] = {
        0x00, 0x00, 0x00, 0x00, 0xD6, 0x00, 0x04, 0x03, 0x39, 0x00, 0x03, 0x2B,
        0x00, 0x04, 0x0B, 0x39, 0x00, 0x03, 0xEF, 0x00, 0x04, 0x02
    };
    uint8 *m = SpFindUniquePattern(missionBuf, SIZE_MISSION_SCRIPT, pat, sizeof(pat));
    if (m)
        memcpy(m, repl, sizeof(repl));
}

static void SpIceColdKillaFix(uint8 *missionBuf)
{
    static const uint8 pat[5] = { 0x06, 0xB9, 0xA6, 0x27, 0x45 };
    uint8 *m = SpFindUniquePattern(missionBuf, SIZE_MISSION_SCRIPT, pat, sizeof(pat));
    if (m)
    {
        float v = 0.0f;
        memcpy(&v, m + 1, 4);
        v = -v;
        memcpy(m + 1, &v, 4);
    }
}

static void SpSupplyLinesFix(uint8 *missionBuf, bool isBeefyBaron)
{
    static const uint8 patBB[5] = { 0x06, 0xB8, 0x9E, 0x3A, 0x44 };
    static const uint8 patSL[5] = { 0x06, 0xB8, 0x1E, 0x2F, 0x44 };
    uint8 *m = SpFindUniquePattern(missionBuf, SIZE_MISSION_SCRIPT, isBeefyBaron ? patBB : patSL, 5);
    if (m)
    {
        float z = 10.0f;
        memcpy(m + 1, &z, 4);
    }
}

static void SpDrivingSchoolConesFix(uint8 *missionBuf)
{
    static const uint8 pat[43] = {
        0x04, 0x00, 0x02, 0x20, 0x03, 0x04, 0x00, 0xD6, 0x00, 0x04, 0x00, 0x1A, 0x00, 0x04, 0x2E, 0x02,
        0x20, 0x03, 0x4D, 0x00, 0x01, 0x60, 0x75, 0xFF, 0xFF, 0xBE, 0x00, 0x08, 0x01, 0x07, 0x24, 0x03,
        0x20, 0x03, 0x2E, 0x80, 0x08, 0x00, 0x02, 0x20, 0x03, 0x04, 0x01
    };
    static const uint8 patConeCoil[7] = { 0x1A, 0x00, 0x04, 0x17, 0x02, 0x20, 0x03 };
    static const uint8 patBurnLap[7]  = { 0x1A, 0x00, 0x04, 0x23, 0x02, 0x20, 0x03 };
    uint8 *m = SpFindUniquePattern(missionBuf, SIZE_MISSION_SCRIPT, pat, sizeof(pat));
    uint8 *mCoil = SpFindUniquePattern(missionBuf, SIZE_MISSION_SCRIPT, patConeCoil, sizeof(patConeCoil));
    uint8 *mBurn = SpFindUniquePattern(missionBuf, SIZE_MISSION_SCRIPT, patBurnLap, sizeof(patBurnLap));
    if (m && mCoil && mBurn)
    {
        static const uint8 gotoSkip[7] = { 0x02, 0x00, 0x01, 0x8B, 0x75, 0xFF, 0xFF };
        static const uint8 cmpVal[7]   = { 0x18, 0x00, 0x02, 0x20, 0x03, 0x04, 0x00 };
        static const uint8 subDel[16]  = { 0x0C, 0x00, 0x02, 0x20, 0x03, 0x04, 0x01, 0x08, 0x01, 0x07, 0x24, 0x03, 0x20, 0x03, 0x2E, 0x80 };
        memcpy(m, gotoSkip, sizeof(gotoSkip));
        memcpy(m + 11, cmpVal, sizeof(cmpVal));
        memcpy(m + 0x1B, subDel, sizeof(subDel));
        int32 zero = 0;
        memcpy(CTheScripts::ScriptSpace + 800, &zero, 4);
        mCoil[3] = 30;
        mBurn[3] = 42;
    }
}

static void SpBikeSchoolConesFix(uint8 *missionBuf)
{
    static const uint8 pat[41] = {
        0x04, 0x00, 0x02, 0x20, 0x03, 0x04, 0x00, 0xD6, 0x00, 0x04, 0x00, 0x1A, 0x00, 0x04, 0x2E, 0x02,
        0x20, 0x03, 0x4D, 0x00, 0x01, 0xF8, 0xAD, 0xFF, 0xFF, 0x08, 0x01, 0x07, 0x24, 0x03, 0x20, 0x03,
        0x2E, 0x80, 0x08, 0x00, 0x02, 0x20, 0x03, 0x04, 0x01
    };
    uint8 *m = SpFindUniquePattern(missionBuf, SIZE_MISSION_SCRIPT, pat, sizeof(pat));
    if (m)
    {
        static const uint8 gotoSkip[7] = { 0x02, 0x00, 0x01, 0x21, 0xAE, 0xFF, 0xFF };
        static const uint8 cmpVal[7]   = { 0x18, 0x00, 0x02, 0x20, 0x03, 0x04, 0x00 };
        static const uint8 subDel[16]  = { 0x0C, 0x00, 0x02, 0x20, 0x03, 0x04, 0x01, 0x08, 0x01, 0x07, 0x24, 0x03, 0x20, 0x03, 0x2E, 0x80 };
        memcpy(m, gotoSkip, sizeof(gotoSkip));
        memcpy(m + 11, cmpVal, sizeof(cmpVal));
        memcpy(m + 0x19, subDel, sizeof(subDel));
        int32 zero = 0;
        memcpy(CTheScripts::ScriptSpace + 800, &zero, 4);
    }
}

static void SpAirRaidFix(uint8 *missionBuf)
{
    static const uint8 patSave[12] = { 0xBD, 0x01, 0x03, 0x65, 0x01, 0x06, 0x00, 0x03, 0x48, 0x01, 0x04, 0x00 };
    static const uint8 patEnd[28]  = {
        0xEF, 0x04, 0x0E, 0x06, 0x43, 0x41, 0x53, 0x49, 0x4E, 0x4F,
        0xEF, 0x04, 0x0E, 0x0A, 0x4F, 0x4E, 0x5F, 0x4C, 0x4F, 0x4F, 0x4B, 0x45, 0x52, 0x53,
        0xD8, 0x00, 0x51, 0x00
    };
    uint8 *mSave = SpFindUniquePattern(missionBuf, SIZE_MISSION_SCRIPT, patSave, sizeof(patSave));
    uint8 *mEnd  = SpFindUniquePattern(missionBuf, SIZE_MISSION_SCRIPT, patEnd, sizeof(patEnd));
    if (!mSave || !mEnd)
        return;
    size_t afterOff = (size_t)((mEnd + 28) - missionBuf);
    if (afterOff + 80 > (size_t)SIZE_MISSION_SCRIPT)
        return;

    uint8 *out = missionBuf + afterOff;
    uint8 *initOut = mSave + 5;
    static const uint8 cmdGosub[3] = { 0x50, 0x00, 0x01 };
    memcpy(initOut, cmdGosub, 3);
    int32 offStore = -(int32)(out - missionBuf);
    memcpy(initOut + 3, &offStore, 4);

    static const uint8 storeBody[25] = {
        0x06, 0x00, 0x03, 0x48, 0x01, 0x04, 0x00,
        0xB8, 0x04, 0x02, 0x0C, 0x00, 0x04, 0x08, 0x03, 0x72, 0x01, 0x03, 0x73, 0x01, 0x03, 0x74, 0x01,
        0x51, 0x00
    };
    memcpy(out, storeBody, sizeof(storeBody));
    out += sizeof(storeBody);

    int32 origCleanup = 0;
    memcpy(&origCleanup, missionBuf + 0x1E, 4);
    int32 offRestore = -(int32)(out - missionBuf);
    memcpy(missionBuf + 0x1E, &offRestore, 4);

    static const uint8 restorePre[5] = { 0x12, 0x81, 0x4D, 0x00, 0x01 };
    memcpy(out, restorePre, sizeof(restorePre));
    out += sizeof(restorePre);
    memcpy(out, &origCleanup, 4);
    out += 4;

    static const uint8 restoreMid[26] = {
        0x47, 0x02, 0x03, 0x74, 0x01,
        0x8B, 0x03,
        0xB2, 0x01, 0x02, 0x0C, 0x00, 0x03, 0x72, 0x01, 0x03, 0x73, 0x01,
        0x49, 0x02, 0x03, 0x74, 0x01,
        0x02, 0x00, 0x01
    };
    memcpy(out, restoreMid, sizeof(restoreMid));
    out += sizeof(restoreMid);
    memcpy(out, &origCleanup, 4);
}

static void ApplySilentPatchMissionFixes(int32 missionId)
{
    uint8 *missionBuf = &CTheScripts::ScriptSpace[SIZE_MAIN_SCRIPT];
    switch (missionId)
    {
    case 0:
        SpBasketballFix(missionBuf, SIZE_MISSION_SCRIPT);
        SpQuadrupleStuntBonus();
        break;
    case 10:  SpSupplyLinesFix(missionBuf, true); break;
    case 18:  SpSweetsGirlFix(missionBuf); break;
    case 53:  SpMountainCloudBoysFix(missionBuf); break;
    case 61:  SpIceColdKillaFix(missionBuf); break;
    case 71:  SpDrivingSchoolConesFix(missionBuf); break;
    case 72:  SpAirRaidFix(missionBuf); break;
    case 73:  SpSupplyLinesFix(missionBuf, false); break;
    case 120: SpBikeSchoolConesFix(missionBuf); break;
    default: break;
    }
}
} // namespace

void ApplySilentPatchSaveLoadFixes()
{
    int32 headerSize = 0;
    memcpy(&headerSize, &CTheScripts::ScriptSpace[3], 4);
    if (headerSize > 0 && headerSize <= SIZE_MAIN_SCRIPT - 8)
        SpBasketballFix(&CTheScripts::ScriptSpace[8], headerSize);
    SpQuadrupleStuntBonus();
}
#endif"""

assert "#include <string.h>" in s, "script6.cpp string.h include not found!"
s = s.replace("#include <string.h>", scm_helpers, 1)

s6_call_old = """            CTheScripts::WipeLocalVariableMemoryForMissionScript();
            pNewOne = CTheScripts::StartNewScript(&CTheScripts::ScriptSpace[SIZE_MAIN_SCRIPT]);"""
s6_call_new = """            CTheScripts::WipeLocalVariableMemoryForMissionScript();
#ifdef PLATFORM_LINUX
            ApplySilentPatchMissionFixes(ScriptParams[0]);
#endif
            pNewOne = CTheScripts::StartNewScript(&CTheScripts::ScriptSpace[SIZE_MAIN_SCRIPT]);"""
assert s6_call_old in s, "script6.cpp StartNewScript mission launch not found!"
s = s.replace(s6_call_old, s6_call_new, 1)
open(p, "w").write(s)

p = "src/Game/SaveLoad/savegame_overlay.cpp"
s = open(p).read()
sg_load_old = """            else
                pNewScript->PCStack[loop2] = ScriptSpace + StackPointer;
        }
    }
}"""
sg_load_new = """            else
                pNewScript->PCStack[loop2] = ScriptSpace + StackPointer;
        }
    }
#ifdef PLATFORM_LINUX
    extern void ApplySilentPatchSaveLoadFixes();
    ApplySilentPatchSaveLoadFixes();
#endif
}"""
assert sg_load_old in s, "CTheScripts::Load end in savegame_overlay.cpp not found!"
s = s.replace(sg_load_old, sg_load_new, 1)
open(p, "w").write(s)

# S16. Renderer.cpp: RC vehicle streaming fix (use RC vehicle height & FindPlayerVehicle(-1, true))
p = "src/Game/Core/Renderer.cpp"
s = open(p).read()
rc_stream_old = """    CPed *pPlayer = FindPlayerPed();
    if (pPlayer && pPlayer->GetAreaCode() == AREA_MAIN_MAP)
    {
        float groundHeight = TheCamera.CalculateGroundHeight(0);
        float buildingHeight = TheCamera.CalculateGroundHeight(2);
        if (pPlayer->GetPosition().z - groundHeight > 50.0f && pPlayer->GetPosition().z - buildingHeight > 10.0f &&
            FindPlayerVehicle())
            ms_bInTheSky = true;"""
rc_stream_new = """#ifdef PLATFORM_LINUX
    CEntity *pPlayer = CWorld::Players[CWorld::PlayerInFocus].pRemoteVehicle;
    if (!pPlayer)
        pPlayer = FindPlayerVehicle();
    if (!pPlayer)
        pPlayer = FindPlayerPed();
    if (pPlayer && pPlayer->GetAreaCode() == AREA_MAIN_MAP)
    {
        float groundHeight = TheCamera.CalculateGroundHeight(0);
        float buildingHeight = TheCamera.CalculateGroundHeight(2);
        if (pPlayer->GetPosition().z - groundHeight > 50.0f && pPlayer->GetPosition().z - buildingHeight > 10.0f &&
            FindPlayerVehicle(-1, true))
            ms_bInTheSky = true;
#else
    CPed *pPlayer = FindPlayerPed();
    if (pPlayer && pPlayer->GetAreaCode() == AREA_MAIN_MAP)
    {
        float groundHeight = TheCamera.CalculateGroundHeight(0);
        float buildingHeight = TheCamera.CalculateGroundHeight(2);
        if (pPlayer->GetPosition().z - groundHeight > 50.0f && pPlayer->GetPosition().z - buildingHeight > 10.0f &&
            FindPlayerVehicle())
            ms_bInTheSky = true;
#endif"""
assert rc_stream_old in s, "CRenderer::ConstructRenderList ms_bInTheSky block not found!"
s = s.replace(rc_stream_old, rc_stream_new, 1)
open(p, "w").write(s)

# S17a, S18, S19. Vehicle.cpp: impound list cleanup on ~CVehicle, double explosion fix, garage paint job preservation
p = "src/Game/Vehicles/Vehicle.cpp"
s = open(p).read()

veh_dtor_old = """    CReplay::RecordVehicleDeleted(this);

    CarAlarmState = 0;"""
veh_dtor_new = """    CReplay::RecordVehicleDeleted(this);
#ifdef PLATFORM_LINUX
    CCarCtrl::RemoveFromInterestingVehicleList(this);
#endif

    CarAlarmState = 0;"""
assert veh_dtor_old in s, "CVehicle::~CVehicle RecordVehicleDeleted not found!"
s = s.replace(veh_dtor_old, veh_dtor_new, 1)

veh_remap_old = """int32 CVehicle::GetRemapIndex()
{
    CVehicleModelInfo *pModelInfo = (CVehicleModelInfo *)CModelInfo::GetModelInfo(GetModelIndex());

    for (int32 i = 0; i < pModelInfo->GetNumRemaps(); i++)
    {
        if (pModelInfo->GetRemapTxdIndex(i) == m_remapTxdIndex)
            return i;
    }

    return -1;
}"""
veh_remap_new = """int32 CVehicle::GetRemapIndex()
{
    CVehicleModelInfo *pModelInfo = (CVehicleModelInfo *)CModelInfo::GetModelInfo(GetModelIndex());
#ifdef PLATFORM_LINUX
    int32 txdIdx = (m_remapTxdIndex != -1) ? m_remapTxdIndex : m_newRemapTxdIndex;
    if (txdIdx == -1)
        return -1;
    for (int32 i = 0; i < pModelInfo->GetNumRemaps(); i++)
    {
        if (pModelInfo->GetRemapTxdIndex(i) == txdIdx)
            return i;
    }
#else
    for (int32 i = 0; i < pModelInfo->GetNumRemaps(); i++)
    {
        if (pModelInfo->GetRemapTxdIndex(i) == m_remapTxdIndex)
            return i;
    }
#endif

    return -1;
}"""
assert veh_remap_old in s, "CVehicle::GetRemapIndex not found!"
s = s.replace(veh_remap_old, veh_remap_new, 1)

veh_rmdrv_old = """void CVehicle::RemoveDriver(bool bDontTurnOffEngine)
{
    SetStatus(STATUS_ABANDONED);"""
veh_rmdrv_new = """void CVehicle::RemoveDriver(bool bDontTurnOffEngine)
{
#ifdef PLATFORM_LINUX
    if (GetStatus() != STATUS_WRECKED)
        SetStatus(STATUS_ABANDONED);
#else
    SetStatus(STATUS_ABANDONED);
#endif"""
assert veh_rmdrv_old in s, "CVehicle::RemoveDriver not found!"
s = s.replace(veh_rmdrv_old, veh_rmdrv_new, 1)
open(p, "w").write(s)

# S17b. garages.cpp: only allow impounding cars and bikes (not helis, planes, boats, trains, trailers)
p = "src/Game/Control/garages.cpp"
s = open(p).read()
impound_old = """void CGarages::StoreCarInNearestImpoundingGarage(CVehicle *pVeh)
{
    Int32 ClosestGarage = -1;"""
impound_new = """void CGarages::StoreCarInNearestImpoundingGarage(CVehicle *pVeh)
{
#ifdef PLATFORM_LINUX
    if (!pVeh)
        return;
    bool bIsBike = (pVeh->GetBaseVehicleType() == VEHICLE_TYPE_BIKE);
    bool bIsCar = (pVeh->GetBaseVehicleType() == VEHICLE_TYPE_CAR &&
                   pVeh->GetVehicleType() != VEHICLE_TYPE_HELI &&
                   pVeh->GetVehicleType() != VEHICLE_TYPE_PLANE &&
                   pVeh->GetVehicleType() != VEHICLE_TYPE_TRAILER);
    if (!bIsCar && !bIsBike)
        return;
#endif
    Int32 ClosestGarage = -1;"""
assert impound_old in s, "CGarages::StoreCarInNearestImpoundingGarage not found!"
s = s.replace(impound_old, impound_new, 1)
open(p, "w").write(s)

# S20 & S28d. Automobile.cpp: nitrous reverse recharge fix + directional lights on flying components
p = "src/Game/Vehicles/Automobile.cpp"
s = open(p).read()
nos_old = "        float fCooling = CMaths::Max(0.25f, 1.0f - m_fGasPedal);"
nos_new = """#ifdef PLATFORM_LINUX
        float fCooling = CMaths::Max(0.25f, (m_fGasPedal >= 0.0f) ? (1.0f - m_fGasPedal) : 1.0f);
#else
        float fCooling = CMaths::Max(0.25f, 1.0f - m_fGasPedal);
#endif"""
assert nos_old in s, "CAutomobile::NitrousControl fCooling not found!"
s = s.replace(nos_old, nos_new, 1)

fly_lit_old = """    if (m_nPhysicalFlags.bRenderScorched)
        pComponent->m_nPhysicalFlags.bRenderScorched = true;

    CWorld::Add(pComponent);"""
fly_lit_new = """    if (m_nPhysicalFlags.bRenderScorched)
        pComponent->m_nPhysicalFlags.bRenderScorched = true;
#ifdef PLATFORM_LINUX
    pComponent->m_nFlags.bLightObject = true;
#endif

    CWorld::Add(pComponent);"""
assert fly_lit_old in s, "CAutomobile::SpawnFlyingComponent CWorld::Add not found!"
s = s.replace(fly_lit_old, fly_lit_new, 1)
open(p, "w").write(s)

# S21. Fire.cpp: BMX on fire burns the BMX driver (if any), not CJ (already fixed upstream in #4951 under GTA_FIXES)
p = "src/Game/Core/Fire.cpp"
s = open(p).read()
if "if (pVehicle->pDriver && pVehicle->pDriver == FindPlayerPed())" not in s:
    bmx_old = """                    if (pVehicle->GetVehicleType() == VEHICLE_TYPE_BMX)
                    {
                        FindPlayerPed()->DoStuffToGoOnFire();
                        gFireManager.StartFire(FindPlayerPed(), m_pEntityStartedFire, FIRE_DEFAULT_SIZE, true,
                                               FIRE_ENTITY_BURN_TIME, FIRE_DEFAULT_GENERATIONS);"""
    bmx_new = """                    if (pVehicle->GetVehicleType() == VEHICLE_TYPE_BMX)
                    {
#ifdef PLATFORM_LINUX
                        if (pVehicle->pDriver)
                        {
                            gFireManager.StartFire(pVehicle->pDriver, m_pEntityStartedFire, FIRE_DEFAULT_SIZE, true,
                                                   FIRE_ENTITY_BURN_TIME, FIRE_DEFAULT_GENERATIONS);
                        }
#else
                        FindPlayerPed()->DoStuffToGoOnFire();
                        gFireManager.StartFire(FindPlayerPed(), m_pEntityStartedFire, FIRE_DEFAULT_SIZE, true,
                                               FIRE_ENTITY_BURN_TIME, FIRE_DEFAULT_GENERATIONS);
#endif"""
    assert bmx_old in s, "CFire BMX FindPlayerPed burn block not found!"
    s = s.replace(bmx_old, bmx_new, 1)
    open(p, "w").write(s)

# S22. TaskCar.cpp: passenger-side carjacking inverted IsAlive check
p = "src/Game/Task/TaskCar.cpp"
s = open(p).read()
carjack_old = """                        if (m_pTargetVehicle->pDriver->IsAlive())
                            m_pTargetVehicle->pDriver->GetPedIntelligence()->AddTaskPrimaryMaybeInGroup(
                                new CTaskComplexLeaveCarAndDie(m_pTargetVehicle,"""
carjack_new = """#ifdef PLATFORM_LINUX
                        if (!m_pTargetVehicle->pDriver->IsAlive())
#else
                        if (m_pTargetVehicle->pDriver->IsAlive())
#endif
                            m_pTargetVehicle->pDriver->GetPedIntelligence()->AddTaskPrimaryMaybeInGroup(
                                new CTaskComplexLeaveCarAndDie(m_pTargetVehicle,"""
assert carjack_old in s, "CTaskComplexEnterCar inverted IsAlive check not found!"
s = s.replace(carjack_old, carjack_new, 1)
open(p, "w").write(s)

# S23. roadblocks.cpp: stop neutral-zone gang roadblocks from spawning CJ clones (modelId = 0)
p = "src/Game/Control/roadblocks.cpp"
s = open(p).read()
rb_old = """    else if (pedType >= PEDTYPE_GANG1 && pedType <= PEDTYPE_GANG10)
    {
        for (i = 0; i < NUM_GANGS; i++)"""
rb_new = """    else if (pedType >= PEDTYPE_GANG1 && pedType <= PEDTYPE_GANG10)
    {
#ifdef PLATFORM_LINUX
        modelId = -1;
#endif
        for (i = 0; i < NUM_GANGS; i++)"""
assert rb_old in s, "CRoadBlocks::GenerateRoadBlockPedsForCar gang loop not found!"
s = s.replace(rb_old, rb_new, 1)
open(p, "w").write(s)

# S24. AEAudioUtility.cpp: double-precision audio uptime ms (fixes dancing minigame drift & div-by-zero)
p = "src/Game/Audio/AEAudioUtility.cpp"
s = open(p).read()
ae_time_old = """uint64 CAEAudioUtility::GetCurrentTimeInMilliseconds()
{
    LARGE_INTEGER Counter;

    QueryPerformanceCounter(&Counter);

    return (uint64)((float)Counter.QuadPart / (float)Frequency.QuadPart * 1000.0f - StartTimeInMilliseconds);
}"""
ae_time_new = """uint64 CAEAudioUtility::GetCurrentTimeInMilliseconds()
{
    LARGE_INTEGER Counter;

    QueryPerformanceCounter(&Counter);
#ifdef PLATFORM_LINUX
    if (Frequency.QuadPart <= 0)
        return 0;
    double ms = (double)Counter.QuadPart * 1000.0 / (double)Frequency.QuadPart - (double)StartTimeInMilliseconds;
    return ms > 0.0 ? (uint64)ms : 0;
#else
    return (uint64)((float)Counter.QuadPart / (float)Frequency.QuadPart * 1000.0f - StartTimeInMilliseconds);
#endif
}"""
assert ae_time_old in s, "CAEAudioUtility::GetCurrentTimeInMilliseconds not found!"
s = s.replace(ae_time_old, ae_time_new, 1)
open(p, "w").write(s)

# S25. Game.cpp: reset leaked static state on New Game (ReInitGameObjectVariables)
p = "src/Game/Core/Game.cpp"
s = open(p).read()
reinit_old = "    AudioEngine.ResetStatistics();"
reinit_new = """    AudioEngine.ResetStatistics();
#ifdef PLATFORM_LINUX
    CPlayerPed::bHasDisplayedPlayerQuitEnterCarHelpText = false;
    CGarages::RespraysAreFree = false;
    CGarages::BombsAreFree = false;
    CCarCtrl::LastTimeFireTruckCreated = 0;
    CCarCtrl::LastTimeAmbulanceCreated = 0;
    CStats::m_CycleSkillCounter = 0;
    CStats::m_SwimUnderWaterCounter = 0;
    CStats::m_WeaponCounter = 0;
#endif"""
assert reinit_old in s, "CGame::ReInitGameObjectVariables ResetStatistics not found!"
s = s.replace(reinit_old, reinit_new, 1)
open(p, "w").write(s)

# S26. Coronas.cpp: PS2 sun glare, PS2 corona rotation & wet road reflections (RefFix)
p = "src/Game/Renderer/Coronas.cpp"
s = open(p).read()
sun_glare_old = """                            if (aCoronas[Index].Identifier == SPECIALCORONA_SUNCORE)
                                ShinyDudeScreen.z = RwCameraGetFarClipPlane(Scene.camera) * 0.95f;

                            RwRenderStateSet(rwRENDERSTATEZTESTENABLE, (void *)TRUE);"""
sun_glare_new = """                            if (aCoronas[Index].Identifier == SPECIALCORONA_SUNCORE)
                                ShinyDudeScreen.z = RwCameraGetFarClipPlane(Scene.camera) * 0.95f;

#ifndef PLATFORM_LINUX
                            RwRenderStateSet(rwRENDERSTATEZTESTENABLE, (void *)TRUE);
#endif"""
assert sun_glare_old in s, "Coronas PS2 sun glare ZTESTENABLE not found!"
s = s.replace(sun_glare_old, sun_glare_new, 1)

cor_rot_old = """                                    aCoronas[Index].Blue / FogEffect, Intensity16, RecipZ * 20.0f, 0.0f, 255);"""
cor_rot_new = """#ifdef PLATFORM_LINUX
                                    aCoronas[Index].Blue / FogEffect, Intensity16, RecipZ, RecipZ * 20.0f, 255);
#else
                                    aCoronas[Index].Blue / FogEffect, Intensity16, RecipZ * 20.0f, 0.0f, 255);
#endif"""
assert cor_rot_old in s, "Coronas rotation call not found!"
s = s.replace(cor_rot_old, cor_rot_new, 1)

ref_fix_old = """                                    CSprite::RenderBufferedOneXLUSprite(
                                        ShinyDudeScreenR.x, ShinyDudeScreenR.y, RwIm2DGetNearScreenZ(),"""
ref_fix_new = """#ifdef PLATFORM_LINUX
                                    CSprite::RenderBufferedOneXLUSprite(
                                        ShinyDudeScreenR.x, ShinyDudeScreenR.y, 1.0f,
#else
                                    CSprite::RenderBufferedOneXLUSprite(
                                        ShinyDudeScreenR.x, ShinyDudeScreenR.y, RwIm2DGetNearScreenZ(),
#endif"""
assert ref_fix_old in s, "Coronas RenderReflections RenderBufferedOneXLUSprite not found!"
s = s.replace(ref_fix_old, ref_fix_new, 1)
open(p, "w").write(s)

# S27a. clouds.cpp: fix black shooting stars (unset texture raster before RwIm3DTransform)
p = "src/Game/Renderer/clouds.cpp"
s = open(p).read()
star_old = """            if (RwIm3DTransform(TempVertexBuffer.m_3d, 2, NULL, rwIM3D_VERTEXXYZ | rwIM3D_VERTEXRGBA))"""
star_new = """#ifdef PLATFORM_LINUX
            RwRenderStateSet(rwRENDERSTATETEXTURERASTER, NULL);
#endif
            if (RwIm3DTransform(TempVertexBuffer.m_3d, 2, NULL, rwIM3D_VERTEXXYZ | rwIM3D_VERTEXRGBA))"""
assert star_old in s, "CClouds shooting stars RwIm3DTransform not found!"
s = s.replace(star_old, star_new, 1)
open(p, "w").write(s)

# S27b. Shadows.cpp: restore fire & pickup shadows (ALPHATESTFUNCTIONALWAYS during static/stored shadows)
p = "src/Game/Renderer/Shadows.cpp"
s = open(p).read()
sh_stored_start_old = """    RwRenderStateSet(rwRENDERSTATEALPHATESTFUNCTIONREF, (void *)0);
    RwRenderStateSet(rwRENDERSTATETEXTUREFILTER, (void *)rwFILTERLINEAR);

    for (int32 ShadowNum = 0; ShadowNum < ShadowsStoredToBeRendered; ShadowNum++)"""
sh_stored_start_new = """    RwRenderStateSet(rwRENDERSTATEALPHATESTFUNCTIONREF, (void *)0);
    RwRenderStateSet(rwRENDERSTATETEXTUREFILTER, (void *)rwFILTERLINEAR);
#ifdef PLATFORM_LINUX
    void *prevAlphaTestFunc = NULL;
    RwRenderStateGet(rwRENDERSTATEALPHATESTFUNCTION, &prevAlphaTestFunc);
    RwRenderStateSet(rwRENDERSTATEALPHATESTFUNCTION, (void *)rwALPHATESTFUNCTIONALWAYS);
#endif

    for (int32 ShadowNum = 0; ShadowNum < ShadowsStoredToBeRendered; ShadowNum++)"""
assert sh_stored_start_old in s, "CShadows::RenderStoredShadows start not found!"
s = s.replace(sh_stored_start_old, sh_stored_start_new, 1)

sh_stored_end_old = """    RwRenderStateSet(rwRENDERSTATECULLMODE, (void *)rwCULLMODECULLBACK);

    ShadowsStoredToBeRendered = 0;"""
sh_stored_end_new = """    RwRenderStateSet(rwRENDERSTATECULLMODE, (void *)rwCULLMODECULLBACK);
#ifdef PLATFORM_LINUX
    RwRenderStateSet(rwRENDERSTATEALPHATESTFUNCTION, prevAlphaTestFunc);
#endif

    ShadowsStoredToBeRendered = 0;"""
assert sh_stored_end_old in s, "CShadows::RenderStoredShadows end not found!"
s = s.replace(sh_stored_end_old, sh_stored_end_new, 1)

sh_static_start_old = """    RwRenderStateSet(rwRENDERSTATEALPHATESTFUNCTIONREF, (void *)0);
    RwRenderStateSet(rwRENDERSTATETEXTUREFILTER, (void *)rwFILTERLINEAR);

    for (int32 ShadowNum = 0; ShadowNum < MAX_STATIC_SHADOWS; ShadowNum++)"""
sh_static_start_new = """    RwRenderStateSet(rwRENDERSTATEALPHATESTFUNCTIONREF, (void *)0);
    RwRenderStateSet(rwRENDERSTATETEXTUREFILTER, (void *)rwFILTERLINEAR);
#ifdef PLATFORM_LINUX
    void *prevAlphaTestFunc = NULL;
    RwRenderStateGet(rwRENDERSTATEALPHATESTFUNCTION, &prevAlphaTestFunc);
    RwRenderStateSet(rwRENDERSTATEALPHATESTFUNCTION, (void *)rwALPHATESTFUNCTIONALWAYS);
#endif

    for (int32 ShadowNum = 0; ShadowNum < MAX_STATIC_SHADOWS; ShadowNum++)"""
assert sh_static_start_old in s, "CShadows::RenderStaticShadows start not found!"
s = s.replace(sh_static_start_old, sh_static_start_new, 1)

sh_static_end_old = """    RwRenderStateSet(rwRENDERSTATEVERTEXALPHAENABLE, (void *)FALSE);
    RwRenderStateSet(rwRENDERSTATEZWRITEENABLE, (void *)TRUE);
}"""
sh_static_end_new = """    RwRenderStateSet(rwRENDERSTATEVERTEXALPHAENABLE, (void *)FALSE);
    RwRenderStateSet(rwRENDERSTATEZWRITEENABLE, (void *)TRUE);
#ifdef PLATFORM_LINUX
    RwRenderStateSet(rwRENDERSTATEALPHATESTFUNCTION, prevAlphaTestFunc);
#endif
}"""
assert sh_static_end_old in s, "CShadows::RenderStaticShadows end not found!"
s = s.replace(sh_static_end_old, sh_static_end_new, 1)
open(p, "w").write(s)

# S28a,b. VehicleModelInfo.cpp: Dual rear wheels (RwMatrixUpdate), Hunter glass door fix & plane _prop alpha
p = "src/Game/ModelInfo/VehicleModelInfo.cpp"
s = open(p).read()

prop_alpha_old = """        if (hasAlpha)
            CVisibilityPlugins::SetAtomicRenderCallback(pAtomic,
                                                        CVisibilityPlugins::RenderVehicleHiDetailAlphaCB_BigVehicle);"""
prop_alpha_new = """#ifdef PLATFORM_LINUX
        if (hasAlpha || strstr(pName, "_prop") != NULL)
#else
        if (hasAlpha)
#endif
            CVisibilityPlugins::SetAtomicRenderCallback(pAtomic,
                                                        CVisibilityPlugins::RenderVehicleHiDetailAlphaCB_BigVehicle);"""
assert prop_alpha_old in s, "SetAtomicRendererCB_BigVehicle hasAlpha not found!"
s = s.replace(prop_alpha_old, prop_alpha_new, 1)

drw_old = """                            static float DOUBLE_WHEEL_POS_MULT = 1.15f;
                            pExtraMatrix->pos.x = -0.25f * DOUBLE_WHEEL_POS_MULT;"""
drw_new = """                            static float DOUBLE_WHEEL_POS_MULT = 1.15f;
                            pExtraMatrix->pos.x = -0.25f * DOUBLE_WHEEL_POS_MULT;
#ifdef PLATFORM_LINUX
                            RwMatrixUpdate(pExtraMatrix);
#endif"""
assert drw_old in s, "VehicleModelInfo DOUBLE_WHEEL_POS_MULT not found!"
s = s.replace(drw_old, drw_new, 1)

hunter_cb_old = "void CVehicleModelInfo::PreprocessHierarchy()"
hunter_cb_new = """#ifdef PLATFORM_LINUX
static RpAtomic *SpUnmarkHunterDoorCB(RpAtomic *atomic, void *)
{
    const char *nodeName = GetFrameNodeName(RpAtomicGetFrame(atomic));
    if (nodeName && strncmp(nodeName, "door_lf", 7) == 0)
        CVisibilityPlugins::ClearAtomicFlag(atomic, VEHICLE_ATOMIC_LEFT);
    return atomic;
}
#endif

void CVehicleModelInfo::PreprocessHierarchy()"""
assert hunter_cb_old in s, "CVehicleModelInfo::PreprocessHierarchy header not found!"
s = s.replace(hunter_cb_old, hunter_cb_new, 1)

hunter_old = """                CVisibilityPlugins::SetAtomicRenderCallback(pAtomic, CVisibilityPlugins::RenderWheelAtomicCB);
            }
        }
        i++;
    }
}"""
hunter_new = """                CVisibilityPlugins::SetAtomicRenderCallback(pAtomic, CVisibilityPlugins::RenderWheelAtomicCB);
            }
        }
        i++;
    }
#ifdef PLATFORM_LINUX
    // Hunter glass door fix: unmark VEHICLE_ATOMIC_LEFT on door_lf* for vehicles using rustler anims
    int32 animIdx = GetAnimFileIndex();
    if (animIdx != -1)
    {
        static int32 s_rustlerAnimIdx = -2;
        if (s_rustlerAnimIdx == -2)
            s_rustlerAnimIdx = CAnimManager::GetAnimationBlockIndex("rustler");
        if (animIdx == s_rustlerAnimIdx && m_pRwObject)
            RpClumpForAllAtomics((RpClump *)m_pRwObject, SpUnmarkHunterDoorCB, NULL);
    }
#endif
}"""
assert hunter_old in s, "VehicleModelInfo PreprocessHierarchy end not found!"
s = s.replace(hunter_old, hunter_new, 1)
open(p, "w").write(s)

# S28c. Heli.cpp & Planes.cpp: blurred helicopter rotors & plane propellers (exclude maverick & skimmer)
p = "src/Game/Vehicles/Heli.cpp"
s = open(p).read()
heli_rotor_old = """    {
        int32 alpha1 = ROTOR_MOVING_MAX_ALPHA, alpha2 = 0;
        RpAtomic *pRotorAtomic = NULL;
        RpAtomic **ppAtomicData = &pRotorAtomic;

        if (m_aCarNodes[HELI_STATIC_ROTOR])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_STATIC_ROTOR], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, alpha1);
        }

        pRotorAtomic = NULL;
        if (m_aCarNodes[HELI_STATIC_ROTOR2])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_STATIC_ROTOR2], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, alpha1);
        }

        pRotorAtomic = NULL;
        if (m_aCarNodes[HELI_MOVING_ROTOR])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_MOVING_ROTOR], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, alpha2);
        }

        pRotorAtomic = NULL;
        if (m_aCarNodes[HELI_MOVING_ROTOR2])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_MOVING_ROTOR2], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, alpha2);
        }
    }"""
heli_rotor_new = """    {
#ifdef PLATFORM_LINUX
        bool bDisplayRotors = (GetModelIndex() != MODEL_MAVERICK);
        bool bHasMoving1 = (m_aCarNodes[HELI_MOVING_ROTOR] != NULL && bDisplayRotors);
        bool bHasMoving2 = (m_aCarNodes[HELI_MOVING_ROTOR2] != NULL && bDisplayRotors);
        float fRotorSpeed = (m_fEngineSpeed > 0.0f) ? CMaths::Min(1.7f * (1.0f / 0.22f) * m_fEngineSpeed, 1.5f) : 0.0f;
        float fMovingSpeed = (fRotorSpeed > 0.4f) ? (fRotorSpeed - 0.4f) : 0.0f;
        int32 nStaticAlpha = (int32)CMaths::Min((1.5f - fRotorSpeed) * 255.0f, 255.0f);
        int32 nMovingAlpha = (int32)CMaths::Min(fMovingSpeed * 175.0f, 175.0f);
        RpAtomic *pRotorAtomic = NULL;
        RpAtomic **ppAtomicData = &pRotorAtomic;

        if (m_aCarNodes[HELI_STATIC_ROTOR])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_STATIC_ROTOR], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, bHasMoving1 ? nStaticAlpha : ROTOR_MOVING_MAX_ALPHA);
        }
        pRotorAtomic = NULL;
        if (m_aCarNodes[HELI_STATIC_ROTOR2])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_STATIC_ROTOR2], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, bHasMoving2 ? nStaticAlpha : ROTOR_MOVING_MAX_ALPHA);
        }
        pRotorAtomic = NULL;
        if (m_aCarNodes[HELI_MOVING_ROTOR])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_MOVING_ROTOR], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, bHasMoving1 ? nMovingAlpha : 0);
        }
        pRotorAtomic = NULL;
        if (m_aCarNodes[HELI_MOVING_ROTOR2])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_MOVING_ROTOR2], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, bHasMoving2 ? nMovingAlpha : 0);
        }
#else
        int32 alpha1 = ROTOR_MOVING_MAX_ALPHA, alpha2 = 0;
        RpAtomic *pRotorAtomic = NULL;
        RpAtomic **ppAtomicData = &pRotorAtomic;

        if (m_aCarNodes[HELI_STATIC_ROTOR])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_STATIC_ROTOR], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, alpha1);
        }

        pRotorAtomic = NULL;
        if (m_aCarNodes[HELI_STATIC_ROTOR2])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_STATIC_ROTOR2], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, alpha1);
        }

        pRotorAtomic = NULL;
        if (m_aCarNodes[HELI_MOVING_ROTOR])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_MOVING_ROTOR], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, alpha2);
        }

        pRotorAtomic = NULL;
        if (m_aCarNodes[HELI_MOVING_ROTOR2])
        {
            RwFrameForAllObjects(m_aCarNodes[HELI_MOVING_ROTOR2], GetCurrentAtomicObjectCB, ppAtomicData);
            if (pRotorAtomic)
                SetComponentAtomicAlpha(pRotorAtomic, alpha2);
        }
#endif
    }"""
assert heli_rotor_old in s, "CHeli::Render rotor alpha block not found!"
s = s.replace(heli_rotor_old, heli_rotor_new, 1)
open(p, "w").write(s)

p = "src/Game/Vehicles/Planes.cpp"
s = open(p).read()
plane_prop_old = """void CPlane::Render()
{
    DontUseSmallerRemovalRange = CTimer::GetTimeInMilliseconds() + 3000;

    CVehicle::Render();
}"""
plane_prop_new = """void CPlane::Render()
{
    DontUseSmallerRemovalRange = CTimer::GetTimeInMilliseconds() + 3000;
#ifdef PLATFORM_LINUX
    bool bDisplayProps = (GetModelIndex() != MODEL_SKIMMER);
    bool bHasMoving1 = (m_aCarNodes[PLANE_MOVING_PROP] != NULL && bDisplayProps);
    bool bHasMoving2 = (m_aCarNodes[PLANE_MOVING_PROP2] != NULL && bDisplayProps);
    float fPropSpeed = (m_fEngineSpeed > 0.0f) ? CMaths::Min(1.7f * (1.0f / 0.31f) * m_fEngineSpeed, 1.5f) : 0.0f;
    float fMovingSpeed = (fPropSpeed > 0.4f) ? (fPropSpeed - 0.4f) : 0.0f;
    int32 nStaticAlpha = (int32)CMaths::Min((1.5f - fPropSpeed) * 255.0f, 255.0f);
    int32 nMovingAlpha = (int32)CMaths::Min(fMovingSpeed * 175.0f, 175.0f);
    RpAtomic *pPropAtomic = NULL;
    RpAtomic **ppAtomicData = &pPropAtomic;

    if (m_aCarNodes[PLANE_STATIC_PROP])
    {
        RwFrameForAllObjects(m_aCarNodes[PLANE_STATIC_PROP], GetCurrentAtomicObjectCB, ppAtomicData);
        if (pPropAtomic)
            SetComponentAtomicAlpha(pPropAtomic, bHasMoving1 ? nStaticAlpha : 255);
    }
    pPropAtomic = NULL;
    if (m_aCarNodes[PLANE_STATIC_PROP2])
    {
        RwFrameForAllObjects(m_aCarNodes[PLANE_STATIC_PROP2], GetCurrentAtomicObjectCB, ppAtomicData);
        if (pPropAtomic)
            SetComponentAtomicAlpha(pPropAtomic, bHasMoving2 ? nStaticAlpha : 255);
    }
    pPropAtomic = NULL;
    if (m_aCarNodes[PLANE_MOVING_PROP])
    {
        RwFrameForAllObjects(m_aCarNodes[PLANE_MOVING_PROP], GetCurrentAtomicObjectCB, ppAtomicData);
        if (pPropAtomic)
            SetComponentAtomicAlpha(pPropAtomic, bHasMoving1 ? nMovingAlpha : 0);
    }
    pPropAtomic = NULL;
    if (m_aCarNodes[PLANE_MOVING_PROP2])
    {
        RwFrameForAllObjects(m_aCarNodes[PLANE_MOVING_PROP2], GetCurrentAtomicObjectCB, ppAtomicData);
        if (pPropAtomic)
            SetComponentAtomicAlpha(pPropAtomic, bHasMoving2 ? nMovingAlpha : 0);
    }
#endif

    CVehicle::Render();
}"""
assert plane_prop_old in s, "CPlane::Render not found!"
s = s.replace(plane_prop_old, plane_prop_new, 1)
open(p, "w").write(s)

# S29. CTheZones::ZonesVisited OOB fix (zones.cpp) + Fx_c::AddDebris debrisId mask (fx.cpp)
p = "src/Game/Core/zones.cpp"
s = open(p).read()
zones_inc_old = '#include "Camera.h"\n#include <string.h>'
zones_inc_new = '#include "Camera.h"\n#include <string.h>\n#ifdef GTA_FIXES\n#include <math.h>\n#endif'
if zones_inc_new not in s:
    assert zones_inc_old in s, "zones.cpp include anchor not found!"
    s = s.replace(zones_inc_old, zones_inc_new, 1)

zones_get_old = """bool8 CTheZones::GetCurrentZoneLockedOrUnlocked(float x, float y)
{
    if (ZonesVisited[(UInt8)((x + 3000.0f) / ZONES_VISITED_CELL_SIZE)]
                    [ZONES_VISITED_GRID_SIZE - 1 - (UInt8)((y + 3000.0f) / ZONES_VISITED_CELL_SIZE)])
        return true;
    return false;
}"""
zones_get_new = """bool8 CTheZones::GetCurrentZoneLockedOrUnlocked(float x, float y)
{
#ifdef GTA_FIXES
    if (!(x >= -3000.0f && x < 3000.0f && y >= -3000.0f && y < 3000.0f))
        return true;
    int32 ix = (int32)floorf((x + 3000.0f) / ZONES_VISITED_CELL_SIZE);
    int32 iy = ZONES_VISITED_GRID_SIZE - 1 - (int32)floorf((y + 3000.0f) / ZONES_VISITED_CELL_SIZE);
    if (ix < 0 || ix >= ZONES_VISITED_GRID_SIZE || iy < 0 || iy >= ZONES_VISITED_GRID_SIZE)
        return true;
    return ZonesVisited[ix][iy] != 0;
#else
    if (ZonesVisited[(UInt8)((x + 3000.0f) / ZONES_VISITED_CELL_SIZE)]
                    [ZONES_VISITED_GRID_SIZE - 1 - (UInt8)((y + 3000.0f) / ZONES_VISITED_CELL_SIZE)])
        return true;
    return false;
#endif
}"""
if zones_get_new not in s:
    assert zones_get_old in s, "CTheZones::GetCurrentZoneLockedOrUnlocked not found!"
    s = s.replace(zones_get_old, zones_get_new, 1)

zones_set_old = """    if (!CTheScripts::bPlayerIsOffTheMap && CGame::currArea == AREA_MAIN_MAP)
    {
        if (!GetCurrentZoneLockedOrUnlocked(playerPosn.x, playerPosn.y))
        {
            ZonesVisited[(UInt8)((playerPosn.x + 3000.0f) / ZONES_VISITED_CELL_SIZE)]
                        [ZONES_VISITED_GRID_SIZE - 1 - (UInt8)((playerPosn.y + 3000.0f) / ZONES_VISITED_CELL_SIZE)] =
                            true;
            ZonesRevealed++;
        }
    }"""
zones_set_new = """    if (!CTheScripts::bPlayerIsOffTheMap && CGame::currArea == AREA_MAIN_MAP)
    {
#ifdef GTA_FIXES
        if (playerPosn.x >= -3000.0f && playerPosn.x < 3000.0f &&
            playerPosn.y >= -3000.0f && playerPosn.y < 3000.0f)
        {
            int32 ix = (int32)floorf((playerPosn.x + 3000.0f) / ZONES_VISITED_CELL_SIZE);
            int32 iy = ZONES_VISITED_GRID_SIZE - 1 - (int32)floorf((playerPosn.y + 3000.0f) / ZONES_VISITED_CELL_SIZE);
            if (ix >= 0 && ix < ZONES_VISITED_GRID_SIZE && iy >= 0 && iy < ZONES_VISITED_GRID_SIZE &&
                !ZonesVisited[ix][iy])
            {
                ZonesVisited[ix][iy] = true;
                ZonesRevealed++;
            }
        }
#else
        if (!GetCurrentZoneLockedOrUnlocked(playerPosn.x, playerPosn.y))
        {
            ZonesVisited[(UInt8)((playerPosn.x + 3000.0f) / ZONES_VISITED_CELL_SIZE)]
                        [ZONES_VISITED_GRID_SIZE - 1 - (UInt8)((playerPosn.y + 3000.0f) / ZONES_VISITED_CELL_SIZE)] =
                            true;
            ZonesRevealed++;
        }
#endif
    }"""
if zones_set_new not in s:
    assert zones_set_old in s, "CTheZones::SetCurrentZoneAsUnlocked not found!"
    s = s.replace(zones_set_old, zones_set_new, 1)
open(p, "w").write(s)

p = "src/Game/Effects/fx.cpp"
s = open(p).read()
fx_debris_old = """        g_fx.m_fxSysDebris->EnablePrim(3, false);
        g_fx.m_fxSysDebris->EnablePrim(debrisId, true);"""
fx_debris_new = """        g_fx.m_fxSysDebris->EnablePrim(3, false);
#ifdef GTA_FIXES
        debrisId &= 3;
#endif
        g_fx.m_fxSysDebris->EnablePrim(debrisId, true);"""
if fx_debris_new not in s:
    assert fx_debris_old in s, "Fx_c::AddDebris EnablePrim not found!"
    s = s.replace(fx_debris_old, fx_debris_new, 1)
open(p, "w").write(s)

# S30. DXTTextureSwizzler.cpp: Fix DXT1A RGBA5551 opaque blocks & c0 <= c1 transparency
#      (fixes bicycle wheels like bmxwheel/mtbikewheel64 & open-roof car interiors like blade/savanna/tornado/broadway)
p = "port/linux/renderer/RWMBR/SDK/driver/mbr/DXTTextureSwizzler.cpp"
s = open(p).read()
dxt16_old = """    if (!doColorCompare || colorTable[0] >= colorTable[1])
    {
        colorTable[2] = (((2 * (colorTable[0] >> 11) + (colorTable[1] >> 11)) / 3) << 11) |
                        (((2 * ((colorTable[0] >> 5) & 0x3F) + ((colorTable[1] >> 5) & 0x3F)) / 3) << 5) |
                        ((2 * (colorTable[0] & 0x1F) + (colorTable[1] & 0x1F)) / 3);

        colorTable[3] = ((((colorTable[0] >> 11) + 2 * (colorTable[1] >> 11)) / 3) << 11) |
                        (((((colorTable[0] >> 5) & 0x3F) + 2 * ((colorTable[1] >> 5) & 0x3F)) / 3) << 5) |
                        (((colorTable[0] & 0x1F) + 2 * (colorTable[1] & 0x1F)) / 3);
    }
    else
    {
        colorTable[2] = ((((colorTable[0] >> 11) + (colorTable[1] >> 11)) / 2) << 11) |
                        (((((colorTable[0] >> 5) & 0x3F) + ((colorTable[1] >> 5) & 0x3F)) / 2) << 5) |
                        (((colorTable[0] & 0x1F) + (colorTable[1] & 0x1F)) / 2);
        colorTable[3] = 0;
    }

    switch (targetFormat)
    {
    case GL_UNSIGNED_SHORT_4_4_4_4:
        colorTable[0] = (colorTable[0] & 0xF000) | ((colorTable[0] << 1) & 0x0F00) | ((colorTable[0] << 3) & 0x00F0);
        colorTable[1] = (colorTable[1] & 0xF000) | ((colorTable[1] << 1) & 0x0F00) | ((colorTable[1] << 3) & 0x00F0);
        colorTable[2] = (colorTable[2] & 0xF000) | ((colorTable[2] << 1) & 0x0F00) | ((colorTable[2] << 3) & 0x00F0);
        colorTable[3] = (colorTable[3] & 0xF000) | ((colorTable[3] << 1) & 0x0F00) | ((colorTable[3] << 3) & 0x00F0);

        OrBlockToPixels(dxtBlock, pixels, pitch, colorTable);
        return;

    case GL_UNSIGNED_SHORT_5_5_5_1:
        if (colorTable[3] == 0)
        {
            colorTable[0] = (colorTable[0] & 0xFFC0) | ((colorTable[0] << 1) & 0x3E) | 1;
            colorTable[1] = (colorTable[1] & 0xFFC0) | ((colorTable[1] << 1) & 0x3E) | 1;
            colorTable[2] = (colorTable[2] & 0xFFC0) | ((colorTable[2] << 1) & 0x3E) | 1;
            colorTable[3] = colorTable[2] & ~1;
        }
        break;
    }"""
dxt16_new = """    const bool isTransparentBlock = doColorCompare && (colorTable[0] <= colorTable[1]);

    if (!isTransparentBlock)
    {
        colorTable[2] = (((2 * (colorTable[0] >> 11) + (colorTable[1] >> 11)) / 3) << 11) |
                        (((2 * ((colorTable[0] >> 5) & 0x3F) + ((colorTable[1] >> 5) & 0x3F)) / 3) << 5) |
                        ((2 * (colorTable[0] & 0x1F) + (colorTable[1] & 0x1F)) / 3);

        colorTable[3] = ((((colorTable[0] >> 11) + 2 * (colorTable[1] >> 11)) / 3) << 11) |
                        (((((colorTable[0] >> 5) & 0x3F) + 2 * ((colorTable[1] >> 5) & 0x3F)) / 3) << 5) |
                        (((colorTable[0] & 0x1F) + 2 * (colorTable[1] & 0x1F)) / 3);
    }
    else
    {
        colorTable[2] = ((((colorTable[0] >> 11) + (colorTable[1] >> 11)) / 2) << 11) |
                        (((((colorTable[0] >> 5) & 0x3F) + ((colorTable[1] >> 5) & 0x3F)) / 2) << 5) |
                        (((colorTable[0] & 0x1F) + (colorTable[1] & 0x1F)) / 2);
        colorTable[3] = 0;
    }

    switch (targetFormat)
    {
    case GL_UNSIGNED_SHORT_4_4_4_4:
        colorTable[0] = (colorTable[0] & 0xF000) | ((colorTable[0] << 1) & 0x0F00) | ((colorTable[0] << 3) & 0x00F0);
        colorTable[1] = (colorTable[1] & 0xF000) | ((colorTable[1] << 1) & 0x0F00) | ((colorTable[1] << 3) & 0x00F0);
        colorTable[2] = (colorTable[2] & 0xF000) | ((colorTable[2] << 1) & 0x0F00) | ((colorTable[2] << 3) & 0x00F0);
        colorTable[3] = (colorTable[3] & 0xF000) | ((colorTable[3] << 1) & 0x0F00) | ((colorTable[3] << 3) & 0x00F0);

        OrBlockToPixels(dxtBlock, pixels, pitch, colorTable);
        return;

    case GL_UNSIGNED_SHORT_5_5_5_1:
        colorTable[0] = (colorTable[0] & 0xFFC0) | ((colorTable[0] << 1) & 0x3E) | 1;
        colorTable[1] = (colorTable[1] & 0xFFC0) | ((colorTable[1] << 1) & 0x3E) | 1;
        colorTable[2] = (colorTable[2] & 0xFFC0) | ((colorTable[2] << 1) & 0x3E) | 1;
        if (isTransparentBlock)
            colorTable[3] = colorTable[2] & ~1;
        else
            colorTable[3] = (colorTable[3] & 0xFFC0) | ((colorTable[3] << 1) & 0x3E) | 1;
        break;
    }"""
if dxt16_new not in s:
    assert dxt16_old in s, "dxtSwizzler_DecodeDXTColorBlock not found!"
    s = s.replace(dxt16_old, dxt16_new, 1)

dxt32_old = """    colorTable[0] = From16To32(dxtBlock[1] * 256 + dxtBlock[0]);
    colorTable[1] = From16To32(dxtBlock[3] * 256 + dxtBlock[2]);

    if (!doColorCompare || (dxtBlock[1] * 256 + dxtBlock[0]) >= (dxtBlock[3] * 256 + dxtBlock[2]))
    {
        colorTable[2] = (((2 * (colorTable[0] & 0xFF) + (colorTable[1] & 0xFF)) / 3) << 0) |
                        (((2 * ((colorTable[0] >> 8) & 0xFF) + ((colorTable[1] >> 8) & 0xFF)) / 3) << 8) |
                        (((2 * ((colorTable[0] >> 16) & 0xFF) + ((colorTable[1] >> 16) & 0xFF)) / 3) << 16);

        colorTable[3] = (((2 * (colorTable[1] & 0xFF) + (colorTable[0] & 0xFF)) / 3) << 0) |
                        (((2 * ((colorTable[1] >> 8) & 0xFF) + ((colorTable[0] >> 8) & 0xFF)) / 3) << 8) |
                        (((2 * ((colorTable[1] >> 16) & 0xFF) + ((colorTable[0] >> 16) & 0xFF)) / 3) << 16);
    }
    else
    {
        colorTable[2] = ((((colorTable[0] & 0xFF) + (colorTable[1] & 0xFF)) / 2) << 0) |
                        (((((colorTable[0] >> 8) & 0xFF) + ((colorTable[1] >> 8) & 0xFF)) / 2) << 8) |
                        (((((colorTable[0] >> 16) & 0xFF) + ((colorTable[1] >> 16) & 0xFF)) / 2) << 16);
        colorTable[3] = 0;
    }

    if (!doColorCompare)
    {
        OrBlockToPixels(dxtBlock, pixels, pitch, colorTable);
    }
    else
    {
        const u4 alphaConst = 0xFF000000;

        if (colorTable[3] == 0)
        {
            if (!hasAlpha)
                colorTable[3] = colorTable[2] | alphaConst;
            else
                colorTable[3] = colorTable[2];
        }
        else
            colorTable[3] = colorTable[3] | alphaConst;"""
dxt32_new = """    const u2 rawColor0 = dxtBlock[1] * 256 + dxtBlock[0];
    const u2 rawColor1 = dxtBlock[3] * 256 + dxtBlock[2];
    const bool isTransparentBlock = doColorCompare && (rawColor0 <= rawColor1);

    colorTable[0] = From16To32(rawColor0);
    colorTable[1] = From16To32(rawColor1);

    if (!isTransparentBlock)
    {
        colorTable[2] = (((2 * (colorTable[0] & 0xFF) + (colorTable[1] & 0xFF)) / 3) << 0) |
                        (((2 * ((colorTable[0] >> 8) & 0xFF) + ((colorTable[1] >> 8) & 0xFF)) / 3) << 8) |
                        (((2 * ((colorTable[0] >> 16) & 0xFF) + ((colorTable[1] >> 16) & 0xFF)) / 3) << 16);

        colorTable[3] = (((2 * (colorTable[1] & 0xFF) + (colorTable[0] & 0xFF)) / 3) << 0) |
                        (((2 * ((colorTable[1] >> 8) & 0xFF) + ((colorTable[0] >> 8) & 0xFF)) / 3) << 8) |
                        (((2 * ((colorTable[1] >> 16) & 0xFF) + ((colorTable[0] >> 16) & 0xFF)) / 3) << 16);
    }
    else
    {
        colorTable[2] = ((((colorTable[0] & 0xFF) + (colorTable[1] & 0xFF)) / 2) << 0) |
                        (((((colorTable[0] >> 8) & 0xFF) + ((colorTable[1] >> 8) & 0xFF)) / 2) << 8) |
                        (((((colorTable[0] >> 16) & 0xFF) + ((colorTable[1] >> 16) & 0xFF)) / 2) << 16);
        colorTable[3] = 0;
    }

    if (!doColorCompare)
    {
        OrBlockToPixels(dxtBlock, pixels, pitch, colorTable);
    }
    else
    {
        const u4 alphaConst = 0xFF000000;

        if (isTransparentBlock)
        {
            if (!hasAlpha)
                colorTable[3] = colorTable[2] | alphaConst;
            else
                colorTable[3] = colorTable[2];
        }
        else
            colorTable[3] = colorTable[3] | alphaConst;"""
if dxt32_new not in s:
    assert dxt32_old in s, "dxtSwizzler_DecodeDXTColorBlock8888 not found!"
    s = s.replace(dxt32_old, dxt32_new, 1)

dxt_unc_old = """        case STF_UNC:
            switch (internalformat)
            {
            case GL_COMPRESSED_RGBA_S3TC_DXT5_EXT:
                format = TF_RGBA_4444;
                break;
            case GL_COMPRESSED_RGBA_S3TC_DXT3_EXT:
                format = TF_RGBA_4444;
                break;
            }
            break;"""
dxt_unc_new = """        case STF_UNC:
            switch (internalformat)
            {
            case GL_COMPRESSED_RGBA_S3TC_DXT1_EXT:
                format = TF_RGBA_5551;
                break;
            case GL_COMPRESSED_RGBA_S3TC_DXT5_EXT:
                format = TF_RGBA_4444;
                break;
            case GL_COMPRESSED_RGBA_S3TC_DXT3_EXT:
                format = TF_RGBA_4444;
                break;
            }
            break;"""
if dxt_unc_new not in s:
    assert dxt_unc_old in s, "DXTTextureSwizzler STF_UNC switch not found!"
    s = s.replace(dxt_unc_old, dxt_unc_new, 1)
open(p, "w").write(s)

# S31. Mali-G31 Vulkan 1.3 support: per-frame VkDescriptorPool fallback (no VK_KHR_push_descriptor required)
#      + GTASA_VULKAN_SPIRV_TABLE embedded SPIR-V table support in CMakeLists.txt (no libshaderc dependency)
p = "port/linux/CMakeLists.txt"
s = open(p).read()
vk_chk_old = '''if(GLESV2_FOUND AND NOT GTASA_PORT_VULKAN STREQUAL "off")
  pkg_check_modules(VULKAN IMPORTED_TARGET vulkan)
  pkg_check_modules(SHADERC IMPORTED_TARGET shaderc)
  if(NOT VULKAN_FOUND OR NOT SHADERC_FOUND)
    set(VULKAN_FOUND OFF)
  endif()
endif()'''
vk_chk_new = '''set(GTASA_VULKAN_SPIRV_TABLE "" CACHE FILEPATH "Precompiled Vulkan SPIR-V table (no shaderc needed)")
if(GLESV2_FOUND AND NOT GTASA_PORT_VULKAN STREQUAL "off")
  pkg_check_modules(VULKAN IMPORTED_TARGET vulkan)
  if(GTASA_VULKAN_SPIRV_TABLE AND EXISTS "${GTASA_VULKAN_SPIRV_TABLE}")
    set(SHADERC_FOUND OFF)
  else()
    pkg_check_modules(SHADERC IMPORTED_TARGET shaderc)
    if(NOT VULKAN_FOUND OR NOT SHADERC_FOUND)
      set(VULKAN_FOUND OFF)
    endif()
  endif()
endif()'''
if vk_chk_new not in s:
    assert vk_chk_old in s, "CMakeLists.txt VULKAN check block not found!"
    s = s.replace(vk_chk_old, vk_chk_new, 1)

vk_src_old = "  file(GLOB RQ_VULKAN_SOURCES ${RQ_DIR}/vulkan/*.cpp)"
vk_src_new = '''  file(GLOB RQ_VULKAN_SOURCES ${RQ_DIR}/vulkan/*.cpp)
  if(GTASA_VULKAN_SPIRV_TABLE AND EXISTS "${GTASA_VULKAN_SPIRV_TABLE}")
    list(APPEND RQ_VULKAN_SOURCES "${GTASA_VULKAN_SPIRV_TABLE}")
  endif()'''
if vk_src_new not in s:
    assert vk_src_old in s, "CMakeLists.txt RQ_VULKAN_SOURCES not found!"
    s = s.replace(vk_src_old, vk_src_new, 1)

vk_link1_old = '''    if(vulkan_window)
      target_link_libraries(gtasa_rq_${name} PRIVATE PkgConfig::VULKAN PkgConfig::SHADERC)
    endif()'''
vk_link1_new = '''    if(vulkan_window)
      target_link_libraries(gtasa_rq_${name} PRIVATE PkgConfig::VULKAN)
      if(SHADERC_FOUND)
        target_link_libraries(gtasa_rq_${name} PRIVATE PkgConfig::SHADERC)
      elseif(GTASA_VULKAN_SPIRV_TABLE)
        target_compile_definitions(gtasa_rq_${name} PRIVATE GTASA_VULKAN_SPIRV_TABLE=1)
      endif()
    endif()'''
if vk_link1_new not in s:
    assert vk_link1_old in s, "CMakeLists.txt gtasa_rq vulkan link block not found!"
    s = s.replace(vk_link1_old, vk_link1_new, 1)

vk_link2_old = '''if(VULKAN_FOUND)
  target_link_libraries(gta_sa PRIVATE PkgConfig::VULKAN PkgConfig::SHADERC)
endif()'''
vk_link2_new = '''if(VULKAN_FOUND)
  target_link_libraries(gta_sa PRIVATE PkgConfig::VULKAN)
  if(SHADERC_FOUND)
    target_link_libraries(gta_sa PRIVATE PkgConfig::SHADERC)
  endif()
endif()'''
if vk_link2_new not in s:
    assert vk_link2_old in s, "CMakeLists.txt gta_sa vulkan link block not found!"
    s = s.replace(vk_link2_old, vk_link2_new, 1)
open(p, "w").write(s)

p = "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVK.h"
s = open(p).read()
rqvkh_old = "extern PFN_vkCmdPushDescriptorSetKHR cmdPushDescriptorSet;"
rqvkh_new = "extern PFN_vkCmdPushDescriptorSetKHR cmdPushDescriptorSet;\nvoid PushOrBindDescriptors(VkCommandBuffer cmd, uint32_t writeCount, VkWriteDescriptorSet *writes);"
if rqvkh_new not in s:
    assert rqvkh_old in s, "RQVK.h cmdPushDescriptorSet not found!"
    s = s.replace(rqvkh_old, rqvkh_new, 1)
open(p, "w").write(s)

p = "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKState.cpp"
s = open(p).read()
rqvks_old = "    if (numWrites)\n        cmdPushDescriptorSet(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, pipelineLayout, 0, numWrites, writes);"
rqvks_new = "    if (numWrites)\n        PushOrBindDescriptors(cmd, numWrites, writes);"
if rqvks_new not in s:
    assert rqvks_old in s, "RQVKState.cpp cmdPushDescriptorSet not found!"
    s = s.replace(rqvks_old, rqvks_new, 1)
open(p, "w").write(s)

p = "port/linux/platform/render_check_vulkan.cpp"
s = open(p).read()
rcvk1_old = '''            if (physical || (wanted && (uint32_t)atoi(wanted) != i) || candidate.apiVersion < VK_API_VERSION_1_3 ||
                !HasExtension(devices[i], VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME))
                continue;'''
rcvk1_new = '''            if (physical || (wanted && (uint32_t)atoi(wanted) != i) || candidate.apiVersion < VK_API_VERSION_1_3)
                continue;'''
if rcvk1_new not in s:
    assert rcvk1_old in s, "render_check_vulkan.cpp push_descriptor check not found!"
    s = s.replace(rcvk1_old, rcvk1_new, 1)
rcvk2_old = '''        const char *deviceExtensions[] = {VK_KHR_SWAPCHAIN_EXTENSION_NAME, VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME};
        VkDeviceCreateInfo deviceInfo = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
        deviceInfo.pNext = &features13;
        deviceInfo.queueCreateInfoCount = 1;
        deviceInfo.pQueueCreateInfos = &queueInfo;
        deviceInfo.enabledExtensionCount = 2;'''
rcvk2_new = '''        const char *deviceExtensions[] = {VK_KHR_SWAPCHAIN_EXTENSION_NAME};
        VkDeviceCreateInfo deviceInfo = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
        deviceInfo.pNext = &features13;
        deviceInfo.queueCreateInfoCount = 1;
        deviceInfo.pQueueCreateInfos = &queueInfo;
        deviceInfo.enabledExtensionCount = 1;'''
if rcvk2_new not in s:
    assert rcvk2_old in s, "render_check_vulkan.cpp deviceExtensions not found!"
    s = s.replace(rcvk2_old, rcvk2_new, 1)
open(p, "w").write(s)

p = "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKDevice.cpp"
s = open(p).read()
if "void PushOrBindDescriptors(" not in s:
    s = s.replace(
        "    std::vector<DeferredBase *> deletes;\n    bool submitted;\n};",
        "    std::vector<DeferredBase *> deletes;\n    std::vector<VkDescriptorPool> descPools;\n    size_t descPoolIndex;\n    bool submitted;\n};",
        1,
    )
    s = s.replace(
        "void BeginFrame()\n{\n    Frame &frame = frames[frameIndex];\n    if (frame.submitted)\n    {\n        PortWaitNote(\"the GPU: a frame's fence (vkWaitForFences)\");\n        Check(vkWaitForFences(device, 1, &frame.fence, VK_TRUE, UINT64_MAX), \"vkWaitForFences\");\n        PortWaitNote(NULL);\n        Check(vkResetFences(device, 1, &frame.fence), \"vkResetFences\");\n        frame.submitted = false;\n    }\n    RunDeletes(frame);",
        """void ResetDescriptorPools(Frame &frame)
{
    for (size_t i = 0; i < frame.descPools.size(); i++)
        Check(vkResetDescriptorPool(device, frame.descPools[i], 0), "vkResetDescriptorPool");
    frame.descPoolIndex = 0;
}

VkDescriptorPool MakeDescriptorPool()
{
    const uint32_t maxSets = 4096;
    VkDescriptorPoolSize sizes[2] = {};
    sizes[0].type = VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER;
    sizes[0].descriptorCount = maxSets;
    sizes[1].type = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;
    sizes[1].descriptorCount = maxSets * 3;
    VkDescriptorPoolCreateInfo info = {VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    info.maxSets = maxSets;
    info.poolSizeCount = 2;
    info.pPoolSizes = sizes;
    VkDescriptorPool pool = VK_NULL_HANDLE;
    Check(vkCreateDescriptorPool(device, &info, NULL, &pool), "vkCreateDescriptorPool");
    return pool;
}

void BeginFrame()
{
    Frame &frame = frames[frameIndex];
    if (frame.submitted)
    {
        PortWaitNote("the GPU: a frame's fence (vkWaitForFences)");
        Check(vkWaitForFences(device, 1, &frame.fence, VK_TRUE, UINT64_MAX), "vkWaitForFences");
        PortWaitNote(NULL);
        Check(vkResetFences(device, 1, &frame.fence), "vkResetFences");
        frame.submitted = false;
    }
    RunDeletes(frame);
    ResetDescriptorPools(frame);""",
        1,
    )
    s = s.replace(
        "        cmdPushDescriptorSet(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, pipelineLayout, 0, 2, writes);",
        "        PushOrBindDescriptors(cmd, 2, writes);",
        1,
    )
    s = s.replace(
        "}  // namespace\n",
        """}  // namespace

void PushOrBindDescriptors(VkCommandBuffer cmd, uint32_t writeCount, VkWriteDescriptorSet *writes)
{
    if (!writeCount)
        return;
    if (cmdPushDescriptorSet)
    {
        cmdPushDescriptorSet(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, pipelineLayout, 0, writeCount, writes);
        return;
    }
    Frame &frame = frames[frameIndex];
    VkDescriptorSet set = VK_NULL_HANDLE;
    for (;;)
    {
        if (frame.descPoolIndex >= frame.descPools.size())
            frame.descPools.push_back(MakeDescriptorPool());
        VkDescriptorSetAllocateInfo alloc = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        alloc.descriptorPool = frame.descPools[frame.descPoolIndex];
        alloc.descriptorSetCount = 1;
        alloc.pSetLayouts = &setLayout;
        VkResult r = vkAllocateDescriptorSets(device, &alloc, &set);
        if (r == VK_SUCCESS)
            break;
        if (r == VK_ERROR_OUT_OF_POOL_MEMORY || r == VK_ERROR_FRAGMENTED_POOL)
        {
            frame.descPoolIndex++;
            continue;
        }
        Check(r, "vkAllocateDescriptorSets");
        return;
    }
    for (uint32_t i = 0; i < writeCount; i++)
        writes[i].dstSet = set;
    vkUpdateDescriptorSets(device, writeCount, writes, 0, NULL);
    vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, pipelineLayout, 0, 1, &set, 0, NULL);
}
""",
        1,
    )
    s = s.replace(
        "    RunDeletes(frame);\n    BeginCommandBuffer(frame);",
        "    RunDeletes(frame);\n    ResetDescriptorPools(frame);\n    BeginCommandBuffer(frame);",
        1,
    )
    s = s.replace(
        '''        else if (!HasDeviceExtension(devices[i], VK_KHR_SWAPCHAIN_EXTENSION_NAME))
            snprintf(why, sizeof(why), "no %s", VK_KHR_SWAPCHAIN_EXTENSION_NAME);
        else if (!HasDeviceExtension(devices[i], VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME))
            snprintf(why, sizeof(why), "no %s", VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME);
        else''',
        '''        else if (!HasDeviceExtension(devices[i], VK_KHR_SWAPCHAIN_EXTENSION_NAME))
            snprintf(why, sizeof(why), "no %s", VK_KHR_SWAPCHAIN_EXTENSION_NAME);
        else''',
        1,
    )
    s = s.replace(
        '''    const char *deviceExtensions[3] = {VK_KHR_SWAPCHAIN_EXTENSION_NAME, VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME};
    // the window's own, when the device has it (the Windows exe's VK_EXT_full_screen_exclusive, #4766)
    const char *windowExtensionName = PortWindowVulkanDeviceExtension();
    windowExtension = windowExtensionName && HasDeviceExtension(physicalDevice, windowExtensionName);
    if (windowExtension)
        deviceExtensions[2] = windowExtensionName;
    if (trace && windowExtensionName)
        fprintf(stderr, "renderer: Vulkan %s %s\\n", windowExtensionName, windowExtension ? "enabled" : "not there");
    VkDeviceCreateInfo deviceInfo = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
    deviceInfo.pNext = &features13;
    deviceInfo.queueCreateInfoCount = 1;
    deviceInfo.pQueueCreateInfos = &queueInfo;
    deviceInfo.enabledExtensionCount = windowExtension ? 3 : 2;
    deviceInfo.ppEnabledExtensionNames = deviceExtensions;
    deviceInfo.pEnabledFeatures = &enabled;
    result = vkCreateDevice(physicalDevice, &deviceInfo, NULL, &device);
    if (result != VK_SUCCESS)
    {
        device = VK_NULL_HANDLE;
        return Fail("the Vulkan device (%s) doesn't open with dynamic rendering and push descriptors (%s, %d)",
                    properties.deviceName, ResultName(result), (int)result);
    }
    vkGetDeviceQueue(device, queueFamily, 0, &queue);
    MemoryInit();
    CacheInit();
    // vertices and indices written in place where the device's memory is the host's (an integrated GPU, lavapipe),
    // else copied into device-local buffers
    sharedBuffers = (properties.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU ||
                     properties.deviceType == VK_PHYSICAL_DEVICE_TYPE_CPU) &&
                    HasMemory(VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT | VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT |
                              VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
    if (const char *staging = getenv("GTASA_PORT_VULKAN_STAGING"))
        sharedBuffers = atoi(staging) == 0;
    cmdPushDescriptorSet = (PFN_vkCmdPushDescriptorSetKHR)vkGetDeviceProcAddr(device, "vkCmdPushDescriptorSetKHR");''',
        '''    const bool hasPushDescriptor = HasDeviceExtension(physicalDevice, VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME);
    const char *deviceExtensions[3];
    uint32_t numDeviceExtensions = 0;
    deviceExtensions[numDeviceExtensions++] = VK_KHR_SWAPCHAIN_EXTENSION_NAME;
    if (hasPushDescriptor)
        deviceExtensions[numDeviceExtensions++] = VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME;
    // the window's own, when the device has it (the Windows exe's VK_EXT_full_screen_exclusive, #4766)
    const char *windowExtensionName = PortWindowVulkanDeviceExtension();
    windowExtension = windowExtensionName && HasDeviceExtension(physicalDevice, windowExtensionName);
    if (windowExtension)
        deviceExtensions[numDeviceExtensions++] = windowExtensionName;
    if (trace && windowExtensionName)
        fprintf(stderr, "renderer: Vulkan %s %s\\n", windowExtensionName, windowExtension ? "enabled" : "not there");
    VkDeviceCreateInfo deviceInfo = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
    deviceInfo.pNext = &features13;
    deviceInfo.queueCreateInfoCount = 1;
    deviceInfo.pQueueCreateInfos = &queueInfo;
    deviceInfo.enabledExtensionCount = numDeviceExtensions;
    deviceInfo.ppEnabledExtensionNames = deviceExtensions;
    deviceInfo.pEnabledFeatures = &enabled;
    result = vkCreateDevice(physicalDevice, &deviceInfo, NULL, &device);
    if (result != VK_SUCCESS)
    {
        device = VK_NULL_HANDLE;
        return Fail("the Vulkan device (%s) doesn't open with dynamic rendering (%s, %d)",
                    properties.deviceName, ResultName(result), (int)result);
    }
    vkGetDeviceQueue(device, queueFamily, 0, &queue);
    MemoryInit();
    CacheInit();
    // vertices and indices written in place where the device's memory is the host's (an integrated GPU, lavapipe),
    // else copied into device-local buffers
    sharedBuffers = (properties.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU ||
                     properties.deviceType == VK_PHYSICAL_DEVICE_TYPE_CPU) &&
                    HasMemory(VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT | VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT |
                              VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
    if (const char *staging = getenv("GTASA_PORT_VULKAN_STAGING"))
        sharedBuffers = atoi(staging) == 0;
    cmdPushDescriptorSet = hasPushDescriptor
                               ? (PFN_vkCmdPushDescriptorSetKHR)vkGetDeviceProcAddr(device, "vkCmdPushDescriptorSetKHR")
                               : NULL;''',
        1,
    )
    s = s.replace(
        "    setInfo.flags = VK_DESCRIPTOR_SET_LAYOUT_CREATE_PUSH_DESCRIPTOR_BIT_KHR;",
        "    setInfo.flags = cmdPushDescriptorSet ? VK_DESCRIPTOR_SET_LAYOUT_CREATE_PUSH_DESCRIPTOR_BIT_KHR : 0;",
        1,
    )
    s = s.replace(
        "        frames[i].chunk = 0;\n        frames[i].used = 0;\n        frames[i].submitted = false;",
        "        frames[i].chunk = 0;\n        frames[i].used = 0;\n        frames[i].descPoolIndex = 0;\n        frames[i].submitted = false;",
        1,
    )
    assert "void PushOrBindDescriptors(" in s, "RQVKDevice.cpp PushOrBindDescriptors patch failed!"
    open(p, "w").write(s)

# S32. RQVKTexture.cpp: 16-bit Vulkan DXT decompression (R5G6B5 / R5G5B5A1 / R4G4B4A4) when BC1-3 is unavailable
p = "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKTexture.cpp"
s = open(p).read()
if "CONVERT_DXT16" not in s:
    s = s.replace(
        "void *ConvertDXTToRaw8888(const void *src, RQTextureFormat format, unsigned int w, unsigned int h);",
        "void *ConvertDXTToRaw8888(const void *src, RQTextureFormat format, unsigned int w, unsigned int h);\nvoid *ConvertDXTToRaw16(const void *src, RQTextureFormat format, unsigned int w, unsigned int h);",
        1,
    )
    s = s.replace("    CONVERT_DXT,", "    CONVERT_DXT,\n    CONVERT_DXT16,", 1)
    s = s.replace(
        '''        if (vk::features.textureCompressionBC && Samples(f))
            return f;
        conversion = CONVERT_DXT;
        return VK_FORMAT_R8G8B8A8_UNORM;''',
        '''        if (vk::features.textureCompressionBC && Samples(f))
            return f;
        static const VkFormat pack16[4] = {VK_FORMAT_R5G6B5_UNORM_PACK16, VK_FORMAT_R5G5B5A1_UNORM_PACK16,
                                           VK_FORMAT_R4G4B4A4_UNORM_PACK16, VK_FORMAT_R4G4B4A4_UNORM_PACK16};
        VkFormat f16 = pack16[format - TF_DXT1];
        if (Samples(f16))
        {
            conversion = CONVERT_DXT16;
            return f16;
        }
        conversion = CONVERT_DXT;
        return VK_FORMAT_R8G8B8A8_UNORM;''',
        1,
    )
    s = s.replace(
        "    case CONVERT_DXT:",
        '''    case CONVERT_DXT16:
    {
        bytes = (VkDeviceSize)width * height * 2;
        slice = vk::Allocate(bytes, 16);
        void *raw = ConvertDXTToRaw16(data, tex->GetFormat(), width, height);
        if (raw)
        {
            memcpy(slice.mapped, raw, bytes);
            free(raw);
        }
        else
            memset(slice.mapped, 0, bytes);
        return slice;
    }
    case CONVERT_DXT:''',
        1,
    )
    s = s.replace(
        "    if (tex->conversion == CONVERT_DXT)",
        "    if (tex->conversion == CONVERT_DXT || tex->conversion == CONVERT_DXT16)",
        1,
    )
    assert "CONVERT_DXT16" in s, "RQVKTexture.cpp 16-bit DXT patch failed!"
    open(p, "w").write(s)

# Optional dev-only Cheat / Test UI (--cheat-ui, OFF by default so public builds stay clean)
if args.cheat_ui:
    # C1. window_sdl2.cpp: FN+Y (or L1+R1+SELECT) toggle + D-Pad/A/B/L1/R1 navigation + button suppression
    p = "port/linux/platform/window_sdl2.cpp"
    s = open(p).read()
    cheat_hdr_old = '#include "FrontEnd/Frontend.h"\n#include "Core/player.h"\n'
    cheat_hdr_new = (
        '#include "FrontEnd/Frontend.h"\n'
        '#include "Core/player.h"\n'
        'extern "C" bool G350CheatMenuIsOpen();\n'
        'extern "C" void G350CheatMenuOnAction(int action);\n'
    )
    assert cheat_hdr_old in s, "window_sdl2.cpp header anchor not found for --cheat-ui!"
    s = s.replace(cheat_hdr_old, cheat_hdr_new, 1)

    cheat_tick_old = "Uint32 g350LastStartTick = 0;"
    cheat_tick_new = (
        "Uint32 g350LastStartTick = 0;\n"
        "Uint32 g350CheatLastToggleTick = 0;\n"
        "Uint32 g350CheatEatUntil = 0;"
    )
    assert cheat_tick_old in s, "window_sdl2.cpp g350LastStartTick not found for --cheat-ui!"
    s = s.replace(cheat_tick_old, cheat_tick_new, 1)

    cheat_ctrl_old = """                bool fn  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_GUIDE) != 0;
                bool bx  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_X) != 0;
                if ((sel && sta) || (fn && bx)) {
                    event->type = PORT_EVENT_QUIT;
                    return true;
                }
            }
            int key = 0;
            if (sdl.cbutton.button == SDL_CONTROLLER_BUTTON_START) {
                if (down) {
                    Uint32 now = SDL_GetTicks();
                    if (now - g350LastStartTick < 250) break;
                    g350LastStartTick = now;
                }
                key = rsESC;
            } else if (FrontEndMenuManager.m_field5c) {"""
    cheat_ctrl_new = """                bool fn  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_GUIDE) != 0;
                bool bx  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_X) != 0;
                bool by  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_Y) != 0;
                bool l1  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_LEFTSHOULDER) != 0;
                bool r1  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_RIGHTSHOULDER) != 0;
                if ((sel && sta) || (fn && bx)) {
                    event->type = PORT_EVENT_QUIT;
                    return true;
                }
                if (!FrontEndMenuManager.m_field5c && ((fn && by) || (l1 && r1 && sel))) {
                    Uint32 now = SDL_GetTicks();
                    if (now - g350CheatLastToggleTick >= 200) {
                        g350CheatLastToggleTick = now;
                        g350CheatEatUntil = now + 250;
                        G350CheatMenuOnAction(0);
                    }
                    break;
                }
            }
            int key = 0;
            if (sdl.cbutton.button == SDL_CONTROLLER_BUTTON_START) {
                if (down) {
                    if (G350CheatMenuIsOpen())
                        G350CheatMenuOnAction(6);
                    Uint32 now = SDL_GetTicks();
                    if (now - g350LastStartTick < 250) break;
                    g350LastStartTick = now;
                }
                key = rsESC;
            } else if (!FrontEndMenuManager.m_field5c && G350CheatMenuIsOpen()) {
                if (down) {
                    switch (sdl.cbutton.button) {
                    case SDL_CONTROLLER_BUTTON_DPAD_UP:         G350CheatMenuOnAction(1); break;
                    case SDL_CONTROLLER_BUTTON_DPAD_DOWN:       G350CheatMenuOnAction(2); break;
                    case SDL_CONTROLLER_BUTTON_DPAD_LEFT:       G350CheatMenuOnAction(3); break;
                    case SDL_CONTROLLER_BUTTON_DPAD_RIGHT:      G350CheatMenuOnAction(4); break;
                    case SDL_CONTROLLER_BUTTON_A:               G350CheatMenuOnAction(5); break;
                    case SDL_CONTROLLER_BUTTON_B:
                        G350CheatMenuOnAction(6);
                        g350CheatEatUntil = SDL_GetTicks() + 250;
                        break;
                    case SDL_CONTROLLER_BUTTON_LEFTSHOULDER:    G350CheatMenuOnAction(7); break;
                    case SDL_CONTROLLER_BUTTON_RIGHTSHOULDER:   G350CheatMenuOnAction(8); break;
                    }
                }
                break;
            } else if (FrontEndMenuManager.m_field5c) {"""
    assert cheat_ctrl_old in s, "window_sdl2.cpp ctrl_cases anchor not found for --cheat-ui!"
    s = s.replace(cheat_ctrl_old, cheat_ctrl_new, 1)

    cheat_pad_old = """        const G350Btn *map = (FindPlayerVehicle() != NULL) ? g350Layout.veh : g350Layout.foot;
        for (int i = 0; i < 16; i++) {
            if (map[i] != GB_NONE && IsG350BtnDown(c, map[i]))
                state->buttons[i] = 0x80;
        }
        return true;"""
    cheat_pad_new = """        bool cheatOpen = G350CheatMenuIsOpen();
        bool fnDown = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_GUIDE) != 0;
        bool eatBtns = cheatOpen || fnDown || (g350CheatEatUntil != 0 && SDL_GetTicks() < g350CheatEatUntil);
        if (cheatOpen) {
            state->axes[PORT_PAD_AXIS_X] = 0;
            state->axes[PORT_PAD_AXIS_Y] = 0;
        }
        if (!eatBtns) {
            const G350Btn *map = (FindPlayerVehicle() != NULL) ? g350Layout.veh : g350Layout.foot;
            for (int i = 0; i < 16; i++) {
                if (map[i] != GB_NONE && IsG350BtnDown(c, map[i]))
                    state->buttons[i] = 0x80;
            }
        }
        return true;"""
    assert cheat_pad_old in s, "window_sdl2.cpp PortPadGetState anchor not found for --cheat-ui!"
    s = s.replace(cheat_pad_old, cheat_pad_new, 1)
    open(p, "w").write(s)

    # C2. Game.cpp: run queued Cheat UI actions + freeze clock + wet roads override right after CWeather::Update(),
    #               and FarClip / FogStart overrides right after CTimeCycle::Update()
    p = "src/Game/Core/Game.cpp"
    s = open(p).read()
    game_proc_old = "void CGame::Process()\n{"
    game_proc_new = (
        '#ifdef PLATFORM_LINUX\n'
        'extern "C" void G350CheatMenuProcess();\n'
        'extern "C" void G350CheatMenuPostTimeCycle();\n'
        '#endif\n\n'
        'void CGame::Process()\n{'
    )
    assert game_proc_old in s, "CGame::Process anchor not found for --cheat-ui!"
    s = s.replace(game_proc_old, game_proc_new, 1)

    game_weather_old = "        CClock::Update();\n\n        CWeather::Update();"
    game_weather_new = (
        "        CClock::Update();\n\n"
        "        CWeather::Update();\n"
        "#ifdef PLATFORM_LINUX\n"
        "        G350CheatMenuProcess();\n"
        "#endif"
    )
    assert game_weather_old in s, "CGame::Process CWeather::Update anchor not found for --cheat-ui!"
    s = s.replace(game_weather_old, game_weather_new, 1)

    game_tc_old = "        CTimeCycle::Update();\n        CPopCycle::Update();"
    game_tc_new = (
        "        CTimeCycle::Update();\n"
        "#ifdef PLATFORM_LINUX\n"
        "        G350CheatMenuPostTimeCycle();\n"
        "#endif\n"
        "        CPopCycle::Update();"
    )
    assert game_tc_old in s, "CGame::Process CTimeCycle::Update anchor not found for --cheat-ui!"
    s = s.replace(game_tc_old, game_tc_new, 1)
    open(p, "w").write(s)

    # C3. hud.cpp: C++98 Cheat / Test UI (Time, Freeze, Weather 0-22, Wet Roads, FarClip, FogStart, Vehicles, Heal, Wanted, Gear, Speed)
    p = "src/Game/FrontEnd/hud.cpp"
    s = open(p).read()
    hud_inc_old = '#include "../Control/darkel.h"'
    hud_inc_new = (
        '#include "../Control/darkel.h"\n'
        '#ifdef PLATFORM_LINUX\n'
        '#include "../Core/TimeCycle.h"\n'
        '#include "../Renderer/weather.h"\n'
        '#include "../Control/cheat.h"\n'
        '#endif'
    )
    assert hud_inc_old in s, "hud.cpp darkel.h include anchor not found for --cheat-ui!"
    s = s.replace(hud_inc_old, hud_inc_new, 1)

    cheat_hud_code = """#ifdef PLATFORM_LINUX
namespace {

enum G350CheatRow {
    ROW_TIME = 0,
    ROW_FREEZE_TIME,
    ROW_WEATHER,
    ROW_WET_ROADS,
    ROW_FAR_CLIP,
    ROW_FOG_START,
    ROW_VEHICLE,
    ROW_HEAL_FIX,
    ROW_WANTED,
    ROW_GEAR,
    ROW_SPEED,
    ROW_COUNT
};

struct G350VehEntry {
    int modelId;
    const char *name;
};

static const char *const kG350WeatherNames[23] = {
    "00 ExSunny LA",    "01 Sunny LA",      "02 ExSunny Smog",  "03 Sunny Smog",
    "04 Cloudy LA",     "05 Sunny SF",      "06 ExSunny SF",    "07 Cloudy SF",
    "08 Rainy SF",      "09 Foggy SF",      "10 Sunny Vegas",   "11 ExSunny Vgs",
    "12 Cloudy Vegas",  "13 ExSunny Cntry", "14 Sunny Cntry",   "15 Cloudy Cntry",
    "16 Rainy Cntry",   "17 ExSunny Dsrt",  "18 Sunny Desert",  "19 Sandstorm",
    "20 Underwater",    "21 ExColour 1",    "22 ExColour 2"
};

static const int kG350KeyWeathers[] = { 0, 8, 9, 16, 17, 19, 20 };
static const int kG350NumKeyWeathers = (int)(sizeof(kG350KeyWeathers) / sizeof(kG350KeyWeathers[0]));

static const int kG350TimePresets[] = { 0, 6, 12, 18, 21 };
static const int kG350NumTimePresets = (int)(sizeof(kG350TimePresets) / sizeof(kG350TimePresets[0]));

static const G350VehEntry kG350Vehicles[] = {
    { MODEL_YOSEMITE, "Yosemite" },
    { MODEL_PETRO,    "Tanker" },
    { MODEL_HUNTER,   "Hunter" },
    { MODEL_SPARROW,  "Sparrow" },
    { MODEL_MAVERICK, "Maverick" },
    { MODEL_DODO,     "Dodo" },
    { MODEL_SKIMMER,  "Skimmer" },
    { MODEL_INFERNUS, "Infernus" },
    { MODEL_HYDRA,    "Hydra" },
    { MODEL_BMX,      "BMX" },
    { MODEL_RCBARON,  "RC Baron" }
};
static const int kG350NumVehicles = (int)(sizeof(kG350Vehicles) / sizeof(kG350Vehicles[0]));

static const char *const kG350GearNames[] = {
    "Weapons 1", "Weapons 2", "Weapons 3 HS", "Jetpack", "Parachute"
};
static const int kG350NumGears = (int)(sizeof(kG350GearNames) / sizeof(kG350GearNames[0]));

static const float kG350Speeds[] = { 0.5f, 1.0f, 2.0f };
static const char *const kG350SpeedNames[] = { "0.5x Slow", "1.0x Normal", "2.0x Fast" };
static const int kG350NumSpeeds = 3;

struct G350CheatState {
    bool open;
    int selected;
    bool freezeTime;
    uint8 frozenHour;
    uint8 frozenMin;
    int weatherIdx;
    int wetMode; // 0=Auto, 1=Wet 100%, 2=Dry 0%
    bool farClipOverride;
    float farClipVal;
    bool fogStartOverride;
    float fogStartVal;
    int vehIdx;
    int gearIdx;
    int speedIdx;
    char status[64];
    uint32 statusUntilMs;
    int queue[16];
    int qHead;
    int qTail;
};

static G350CheatState gCheat = {
    false, 0, false, 12, 0, 0, 0, false, 800.0f, false, 100.0f, 0, 0, 1, "", 0, {0}, 0, 0
};

static int G350RoundInt(float v) {
    return (v >= 0.0f) ? (int)(v + 0.5f) : (int)(v - 0.5f);
}

static float G350SnapStep(float v, float step) {
    return (float)G350RoundInt(v / step) * step;
}

static void G350CheatSetStatus(const char *msg) {
    snprintf(gCheat.status, sizeof(gCheat.status), "%s", msg ? msg : "");
    gCheat.statusUntilMs = CTimer::GetTimeInMilliseconds() + 3500;
}

static void G350CheatApplyTime(int hour) {
    int h = ((hour % 24) + 24) % 24;
    CClock::SetGameClock((uint8)h, 0, 0);
    gCheat.frozenHour = (uint8)h;
    gCheat.frozenMin = 0;
    char buf[48];
    snprintf(buf, sizeof(buf), "Time set to %02d:00", h);
    G350CheatSetStatus(buf);
}

static void G350CheatApplyWeather(int w) {
    int idx = ((w % 23) + 23) % 23;
    gCheat.weatherIdx = idx;
    CWeather::ForceWeatherNow((Int16)idx);
    CWeather::WetRoads = IsRainy((Int16)idx) ? 1.0f : 0.0f;
    char buf[48];
    snprintf(buf, sizeof(buf), "Weather: %s", kG350WeatherNames[idx]);
    G350CheatSetStatus(buf);
}

static void G350CheatHandleAction(int action) {
    if (action == 1) { // UP
        gCheat.selected = (gCheat.selected + ROW_COUNT - 1) % ROW_COUNT;
        return;
    }
    if (action == 2) { // DOWN
        gCheat.selected = (gCheat.selected + 1) % ROW_COUNT;
        return;
    }

    int delta = 0;
    bool fast = false;
    bool confirm = (action == 5);
    if (action == 3) delta = -1;
    else if (action == 4) delta = 1;
    else if (action == 7) { delta = -1; fast = true; }
    else if (action == 8) { delta = 1; fast = true; }

    switch (gCheat.selected) {
    case ROW_TIME:
        if (delta != 0) {
            int step = fast ? (delta * 4) : delta;
            G350CheatApplyTime((int)CClock::ms_nGameClockHours + step);
        } else if (confirm) {
            int cur = (int)CClock::ms_nGameClockHours;
            int nextH = kG350TimePresets[0];
            for (int i = 0; i < kG350NumTimePresets; i++) {
                if (kG350TimePresets[i] == cur) {
                    nextH = kG350TimePresets[(i + 1) % kG350NumTimePresets];
                    break;
                }
                if (kG350TimePresets[i] > cur) {
                    nextH = kG350TimePresets[i];
                    break;
                }
            }
            G350CheatApplyTime(nextH);
        }
        break;

    case ROW_FREEZE_TIME:
        if (delta != 0 || confirm) {
            gCheat.freezeTime = !gCheat.freezeTime;
            if (gCheat.freezeTime) {
                gCheat.frozenHour = CClock::ms_nGameClockHours;
                gCheat.frozenMin = CClock::ms_nGameClockMinutes;
                G350CheatSetStatus("Clock Frozen: ON");
            } else {
                CClock::ms_nLastClockTick = CTimer::GetTimeInMilliseconds();
                G350CheatSetStatus("Clock Frozen: OFF");
            }
        }
        break;

    case ROW_WEATHER:
        if (delta != 0) {
            if (fast) {
                int curPos = 0;
                for (int i = 0; i < kG350NumKeyWeathers; i++) {
                    if (kG350KeyWeathers[i] == gCheat.weatherIdx) {
                        curPos = i;
                        break;
                    }
                    if (kG350KeyWeathers[i] < gCheat.weatherIdx)
                        curPos = i;
                }
                int nextPos = (curPos + delta + kG350NumKeyWeathers) % kG350NumKeyWeathers;
                G350CheatApplyWeather(kG350KeyWeathers[nextPos]);
            } else {
                G350CheatApplyWeather(gCheat.weatherIdx + delta);
            }
        } else if (confirm) {
            if (CWeather::ForcedWeatherType >= 0) {
                CWeather::ReleaseWeather();
                G350CheatSetStatus("Weather Released (Auto)");
            } else {
                G350CheatApplyWeather(gCheat.weatherIdx);
            }
        }
        break;

    case ROW_WET_ROADS:
        if (delta != 0 || confirm) {
            int step = (delta != 0) ? delta : 1;
            gCheat.wetMode = (gCheat.wetMode + step + 3) % 3;
            if (gCheat.wetMode == 0) G350CheatSetStatus("Wet Roads: Auto");
            else if (gCheat.wetMode == 1) G350CheatSetStatus("Wet Roads: Forced 100%");
            else G350CheatSetStatus("Wet Roads: Forced Dry");
        }
        break;

    case ROW_FAR_CLIP:
        if (delta != 0) {
            float step = fast ? 250.0f : 50.0f;
            float base = gCheat.farClipOverride ? gCheat.farClipVal
                                                : G350SnapStep(CTimeCycle::GetFarClip(), 50.0f);
            float val = base + (float)delta * step;
            if (val < 100.0f) val = 100.0f;
            if (val > 4000.0f) val = 4000.0f;
            gCheat.farClipOverride = true;
            gCheat.farClipVal = val;
            char buf[48];
            snprintf(buf, sizeof(buf), "FarClip: %d", G350RoundInt(val));
            G350CheatSetStatus(buf);
        } else if (confirm) {
            gCheat.farClipOverride = !gCheat.farClipOverride;
            if (gCheat.farClipOverride) {
                gCheat.farClipVal = G350SnapStep(CTimeCycle::GetFarClip(), 50.0f);
                if (gCheat.farClipVal < 100.0f) gCheat.farClipVal = 100.0f;
                char buf[48];
                snprintf(buf, sizeof(buf), "FarClip Locked: %d", G350RoundInt(gCheat.farClipVal));
                G350CheatSetStatus(buf);
            } else {
                G350CheatSetStatus("FarClip: Auto");
            }
        }
        break;

    case ROW_FOG_START:
        if (delta != 0) {
            float step = fast ? 100.0f : 25.0f;
            float base = gCheat.fogStartOverride ? gCheat.fogStartVal
                                                 : G350SnapStep(CTimeCycle::GetFogStart(), 25.0f);
            float val = base + (float)delta * step;
            if (val < -100.0f) val = -100.0f;
            if (val > 3950.0f) val = 3950.0f;
            gCheat.fogStartOverride = true;
            gCheat.fogStartVal = val;
            char buf[48];
            snprintf(buf, sizeof(buf), "FogStart: %d", G350RoundInt(val));
            G350CheatSetStatus(buf);
        } else if (confirm) {
            gCheat.fogStartOverride = !gCheat.fogStartOverride;
            if (gCheat.fogStartOverride) {
                gCheat.fogStartVal = G350SnapStep(CTimeCycle::GetFogStart(), 25.0f);
                char buf[48];
                snprintf(buf, sizeof(buf), "FogStart Locked: %d", G350RoundInt(gCheat.fogStartVal));
                G350CheatSetStatus(buf);
            } else {
                G350CheatSetStatus("FogStart: Auto");
            }
        }
        break;

    case ROW_VEHICLE:
        if (delta != 0) {
            gCheat.vehIdx = (gCheat.vehIdx + delta + kG350NumVehicles) % kG350NumVehicles;
        } else if (confirm) {
            CPlayerPed *pPed = FindPlayerPed();
            if (pPed) {
                if (pPed->GetAreaCode() != AREA_MAIN_MAP) {
                    G350CheatSetStatus("Go outside to spawn");
                } else {
                    CVehicle *pVeh = CCheat::VehicleCheat(kG350Vehicles[gCheat.vehIdx].modelId);
                    char buf[48];
                    if (pVeh)
                        snprintf(buf, sizeof(buf), "Spawned %s", kG350Vehicles[gCheat.vehIdx].name);
                    else
                        snprintf(buf, sizeof(buf), "Spawn failed (pool full)");
                    G350CheatSetStatus(buf);
                }
            }
        }
        break;

    case ROW_HEAL_FIX:
        if (confirm || delta != 0) {
            CPlayerPed *pPed = FindPlayerPed();
            if (pPed) {
                pPed->m_nArmour = CWorld::Players[0].MaxArmour;
                CCheat::HealthCheat();
                G350CheatSetStatus("Full Health, Armor + Car Fix");
            }
        }
        break;

    case ROW_WANTED: {
        CPlayerPed *pPed = FindPlayerPed();
        if (!pPed) break;
        if (delta != 0) {
            int lvl = (int)pPed->GetWantedLevel() + delta;
            if (lvl < 0) lvl = 0;
            if (lvl > 6) lvl = 6;
            if (lvl > 0 && CCheat::IsCheatActive(CCheat::NOTWANTED_CHEAT))
                CCheat::ClearCheat(CCheat::NOTWANTED_CHEAT);
            pPed->CheatWantedLevel(lvl);
            char buf[48];
            snprintf(buf, sizeof(buf), "Wanted Level: %d", lvl);
            G350CheatSetStatus(buf);
        } else if (confirm) {
            CCheat::NotWantedCheat();
            G350CheatSetStatus(CCheat::IsCheatActive(CCheat::NOTWANTED_CHEAT)
                               ? "Never Wanted: ON" : "Never Wanted: OFF");
        }
        break;
    }

    case ROW_GEAR:
        if (delta != 0) {
            gCheat.gearIdx = (gCheat.gearIdx + delta + kG350NumGears) % kG350NumGears;
        } else if (confirm) {
            if (FindPlayerPed()) {
                switch (gCheat.gearIdx) {
                case 0: CCheat::WeaponCheat1(); break;
                case 1: CCheat::WeaponCheat2(); break;
                case 2: CCheat::WeaponCheat3(); break;
                case 3: CCheat::JetpackCheat(); break;
                case 4: CCheat::ParachuteCheat(); break;
                }
                char buf[48];
                snprintf(buf, sizeof(buf), "Given: %s", kG350GearNames[gCheat.gearIdx]);
                G350CheatSetStatus(buf);
            }
        }
        break;

    case ROW_SPEED:
        if (delta != 0 || confirm) {
            int step = (delta != 0) ? delta : 1;
            gCheat.speedIdx = (gCheat.speedIdx + step + kG350NumSpeeds) % kG350NumSpeeds;
            CTimer::SetTimeScale(kG350Speeds[gCheat.speedIdx]);
            char buf[48];
            snprintf(buf, sizeof(buf), "Game Speed: %s", kG350SpeedNames[gCheat.speedIdx]);
            G350CheatSetStatus(buf);
        }
        break;
    }
}

static void G350CheatPrintText(float x, float y, const char *ascii, int orient, const CRGBA &col) {
    char gxt[96];
    AsciiToGxtChar(ascii, gxt);
    CFont::SetOrientation(orient);
    CFont::SetColor(col);
    CFont::PrintString(x, y, gxt);
}

} // namespace

extern "C" bool G350CheatMenuIsOpen() {
    return gCheat.open;
}

extern "C" void G350CheatMenuOnAction(int action) {
    if (action == 0) {
        gCheat.open = !gCheat.open;
        if (gCheat.open) {
            int curW = (CWeather::ForcedWeatherType >= 0) ? (int)CWeather::ForcedWeatherType
                                                          : (int)CWeather::NewWeatherType;
            if (curW < 0 || curW >= 23) curW = 0;
            gCheat.weatherIdx = curW;
        }
        fprintf(stderr, "cheat-ui: %s\\n", gCheat.open ? "OPEN" : "CLOSED");
        return;
    }
    if (action == 6) {
        gCheat.open = false;
        return;
    }
    int nextTail = (gCheat.qTail + 1) & 15;
    if (nextTail != gCheat.qHead) {
        gCheat.queue[gCheat.qTail] = action;
        gCheat.qTail = nextTail;
    }
}

extern "C" void G350CheatMenuProcess() {
    if (FrontEndMenuManager.m_field5c) {
        gCheat.open = false;
        gCheat.qHead = gCheat.qTail;
    } else {
        while (gCheat.qHead != gCheat.qTail) {
            int act = gCheat.queue[gCheat.qHead];
            gCheat.qHead = (gCheat.qHead + 1) & 15;
            if (gCheat.open)
                G350CheatHandleAction(act);
        }
    }

    if (gCheat.freezeTime) {
        CClock::ms_nGameClockHours = gCheat.frozenHour;
        CClock::ms_nGameClockMinutes = gCheat.frozenMin;
        CClock::ms_nGameClockSeconds = 0;
        CClock::ms_nLastClockTick = CTimer::GetTimeInMilliseconds();
    }

    if (gCheat.wetMode == 1)
        CWeather::WetRoads = 1.0f;
    else if (gCheat.wetMode == 2)
        CWeather::WetRoads = 0.0f;
}

extern "C" void G350CheatMenuPostTimeCycle() {
    if (gCheat.farClipOverride) {
        float fc = gCheat.farClipVal;
        if (fc < 50.0f) fc = 50.0f;
        CTimeCycle::m_CurrentColours.m_fFarClip = fc;
        if (TheCamera.m_pRwCamera)
            RwCameraSetFarClipPlane(TheCamera.m_pRwCamera, fc);
    }
    if (gCheat.fogStartOverride) {
        CTimeCycle::m_CurrentColours.m_fFogStart = gCheat.fogStartVal;
    }
    if (gCheat.farClipOverride || gCheat.fogStartOverride) {
        // Prevent FarClip - FogStart <= 0 division-by-zero in GLES2 fog shader (ImplEnvMap.cpp)
        float maxFog = CTimeCycle::m_CurrentColours.m_fFarClip - 1.0f;
        if (CTimeCycle::m_CurrentColours.m_fFogStart > maxFog)
            CTimeCycle::m_CurrentColours.m_fFogStart = maxFog;
        if (TheCamera.m_pRwCamera)
            TheCamera.m_pRwCamera->fogPlane = CTimeCycle::m_CurrentColours.m_fFogStart;
    }
}

extern "C" void G350CheatMenuDraw() {
    if (!gCheat.open || FrontEndMenuManager.m_field5c)
        return;

    CFont::RenderFontBuffer();

    RwRenderStateSet(rwRENDERSTATETEXTURERASTER, NULL);
    RwRenderStateSet(rwRENDERSTATEVERTEXALPHAENABLE, (void *)TRUE);
    RwRenderStateSet(rwRENDERSTATESRCBLEND, (void *)rwBLENDSRCALPHA);
    RwRenderStateSet(rwRENDERSTATEDESTBLEND, (void *)rwBLENDINVSRCALPHA);

    const float panelL = SCALE_HUD_X(16.0f);
    const float panelR = SCALE_HUD_X(326.0f);
    const float panelT = SCALE_HUD_Y(14.0f);
    const float panelB = SCALE_HUD_Y(304.0f);
    const float borderX = SCALE_HUD_X(2.0f);
    const float borderY = SCALE_HUD_Y(2.0f);
    const float headerB = SCALE_HUD_Y(36.0f);
    const float rowStartY = SCALE_HUD_Y(40.0f);
    const float rowStepY = SCALE_HUD_Y(20.0f);

    // Outer gold accent border + dark translucent panel + header strip
    CSprite2d::DrawRect(CRect(panelL - borderX, panelT - borderY, panelR + borderX, panelB + borderY),
                        CRGBA(245, 195, 65, 200));
    CSprite2d::DrawRect(CRect(panelL, panelT, panelR, panelB), CRGBA(10, 12, 18, 215));
    CSprite2d::DrawRect(CRect(panelL, panelT, panelR, headerB), CRGBA(26, 34, 52, 240));

    // Selected row highlight bar
    float selY = rowStartY + rowStepY * gCheat.selected;
    CSprite2d::DrawRect(CRect(panelL + SCALE_HUD_X(4.0f), selY - SCALE_HUD_Y(1.0f),
                              panelR - SCALE_HUD_X(4.0f), selY + rowStepY - SCALE_HUD_Y(2.0f)),
                        CRGBA(245, 190, 50, 85));

    CFont::SetBackground(false, false);
    CFont::SetJustify(false);
    CFont::SetProportional(true);
    CFont::SetFontStyle(FO_FONT_STYLE_STANDARD);
    CFont::SetDropShadowPosition(0);
    CFont::SetEdge(1);
    CFont::SetDropColor(CRGBA(0, 0, 0, 255));
    CFont::SetAlphaFade(255.0f);
    CFont::SetSlant(0.0f);
    CFont::SetWrapx((float)RsGlobal.screenWidth);
    CFont::SetRightJustifyWrap(0.0f);

    // Header text
    CFont::SetScale(SCALE_HUD_X(0.35f), SCALE_HUD_Y(0.72f));
    G350CheatPrintText(panelL + SCALE_HUD_X(8.0f), panelT + SCALE_HUD_Y(3.5f),
                       "G350 TEST MENU", FO_LEFT, CRGBA(255, 215, 75, 255));
    G350CheatPrintText(panelR - SCALE_HUD_X(8.0f), panelT + SCALE_HUD_Y(3.5f),
                       "FN+Y", FO_RIGHT, CRGBA(180, 190, 205, 255));

    // Rows
    static const char *const kRowLabels[ROW_COUNT] = {
        "Time", "Freeze Time", "Weather", "Wet Roads",
        "FarClip", "FogStart",
        "Spawn Veh", "Heal + Fix", "Wanted", "Gear", "Game Speed"
    };

    CFont::SetScale(SCALE_HUD_X(0.31f), SCALE_HUD_Y(0.64f));
    for (int i = 0; i < ROW_COUNT; i++) {
        char val[48];
        val[0] = 0;
        switch (i) {
        case ROW_TIME:
            snprintf(val, sizeof(val), "%02d:%02d",
                     (int)CClock::ms_nGameClockHours, (int)CClock::ms_nGameClockMinutes);
            break;
        case ROW_FREEZE_TIME:
            snprintf(val, sizeof(val), "%s", gCheat.freezeTime ? "ON" : "OFF");
            break;
        case ROW_WEATHER: {
            int w = gCheat.weatherIdx;
            if (w < 0 || w >= 23) w = 0;
            snprintf(val, sizeof(val), "%s %s", kG350WeatherNames[w],
                     (CWeather::ForcedWeatherType >= 0) ? "(L)" : "(A)");
            break;
        }
        case ROW_WET_ROADS:
            if (gCheat.wetMode == 0)
                snprintf(val, sizeof(val), "Auto (%d%%)", (int)(CWeather::WetRoads * 100.0f + 0.5f));
            else if (gCheat.wetMode == 1)
                snprintf(val, sizeof(val), "Wet 100%%");
            else
                snprintf(val, sizeof(val), "Dry 0%%");
            break;
        case ROW_FAR_CLIP:
            if (gCheat.farClipOverride)
                snprintf(val, sizeof(val), "%d (L)", G350RoundInt(CTimeCycle::GetFarClip()));
            else
                snprintf(val, sizeof(val), "Auto (%d)", G350RoundInt(CTimeCycle::GetFarClip()));
            break;
        case ROW_FOG_START:
            if (gCheat.fogStartOverride)
                snprintf(val, sizeof(val), "%d (L)", G350RoundInt(CTimeCycle::GetFogStart()));
            else
                snprintf(val, sizeof(val), "Auto (%d)", G350RoundInt(CTimeCycle::GetFogStart()));
            break;
        case ROW_VEHICLE:
            snprintf(val, sizeof(val), "%s", kG350Vehicles[gCheat.vehIdx].name);
            break;
        case ROW_HEAL_FIX:
            snprintf(val, sizeof(val), "Press A");
            break;
        case ROW_WANTED:
            if (CCheat::IsCheatActive(CCheat::NOTWANTED_CHEAT))
                snprintf(val, sizeof(val), "Never");
            else if (FindPlayerWanted())
                snprintf(val, sizeof(val), "%d Stars", (int)FindPlayerWanted()->m_WantedLevel);
            else
                snprintf(val, sizeof(val), "0 Stars");
            break;
        case ROW_GEAR:
            snprintf(val, sizeof(val), "%s", kG350GearNames[gCheat.gearIdx]);
            break;
        case ROW_SPEED:
            snprintf(val, sizeof(val), "%s", kG350SpeedNames[gCheat.speedIdx]);
            break;
        }

        bool sel = (i == gCheat.selected);
        CRGBA lblCol = sel ? CRGBA(255, 225, 85, 255) : CRGBA(225, 228, 235, 255);
        CRGBA valCol = sel ? CRGBA(120, 245, 255, 255) : CRGBA(185, 200, 215, 255);
        float y = rowStartY + rowStepY * i + SCALE_HUD_Y(1.5f);
        G350CheatPrintText(panelL + SCALE_HUD_X(10.0f), y, kRowLabels[i], FO_LEFT, lblCol);
        G350CheatPrintText(panelR - SCALE_HUD_X(10.0f), y, val, FO_RIGHT, valCol);
    }

    // Status line
    if (gCheat.status[0] && CTimer::GetTimeInMilliseconds() < gCheat.statusUntilMs) {
        CFont::SetScale(SCALE_HUD_X(0.28f), SCALE_HUD_Y(0.58f));
        G350CheatPrintText(panelL + SCALE_HUD_X(10.0f), SCALE_HUD_Y(263.0f),
                           gCheat.status, FO_LEFT, CRGBA(115, 255, 135, 255));
    }

    // Footer legend
    CFont::SetScale(SCALE_HUD_X(0.26f), SCALE_HUD_Y(0.54f));
    G350CheatPrintText(panelL + SCALE_HUD_X(10.0f), SCALE_HUD_Y(282.0f),
                       "UD:Sel  LR:Set  L1/R1:Skip  A:Do  B:Off", FO_LEFT, CRGBA(180, 188, 200, 255));

    CFont::RenderFontBuffer();
    CFont::SetEdge(0);
    CFont::SetWrapx((float)RsGlobal.screenWidth);
    CFont::SetRightJustifyWrap(0.0f);
}
#endif

void CHud::Draw()"""

    assert "void CHud::Draw()" in s, "CHud::Draw not found for --cheat-ui!"
    s = s.replace("void CHud::Draw()", cheat_hud_code, 1)

    hud_draw_end_old = "    DrawBustedWastedMessage();\n}"
    hud_draw_end_new = "    DrawBustedWastedMessage();\n#ifdef PLATFORM_LINUX\n    G350CheatMenuDraw();\n#endif\n}"
    assert hud_draw_end_old in s, "CHud::Draw DrawBustedWastedMessage anchor not found for --cheat-ui!"
    s = s.replace(hud_draw_end_old, hud_draw_end_new, 1)
    open(p, "w").write(s)

    mode_label += " + CheatUI"

print(f"v1.3 (PGO + Mali-G31 + SilentPatch Batch 1 & 2) patches applied cleanly ({mode_label})!")
