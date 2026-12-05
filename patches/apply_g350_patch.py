#!/usr/bin/env python3
"""
BattleXP G350 (RK3326 / Mali-G31 / dArkOSen) v1.2 patch:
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
"""
import argparse
import os
import subprocess

parser = argparse.ArgumentParser(description="Apply BattleXP G350 v1.2 patches")
pgo_group = parser.add_mutually_exclusive_group()
pgo_group.add_argument("--pgo-gen", action="store_true", help="Enable Clang PGO instrumentation (Pass 1)")
pgo_group.add_argument("--pgo-use", metavar="PROFDATA", help="Enable Clang PGO optimization using merged .profdata (Pass 2)")
args = parser.parse_args()

os.chdir(os.path.expanduser("~/gtasa-pc-matching"))

# Reset modified files cleanly (including hud.cpp to revert any prior 1.1a dev patch)
subprocess.check_call([
    "git", "checkout", "--",
    "port/linux/CMakeLists.txt",
    "port/linux/platform/platform.h",
    "port/linux/platform/window_null.cpp",
    "port/linux/platform/window_sdl2.cpp",
    "port/linux/platform/osw_linux.cpp",
    "port/linux/renderer/glue/rwmbr_gl.cpp",
    "port/linux/renderer/RWMBR/SDK/rq/RenderQueue.h",
    "port/linux/renderer/RWMBR/SDK/rq/RenderQueue.cpp",
    "port/linux/renderer/RWMBR/SDK/rq/es2/RQES2Shader.cpp",
    "port/linux/renderer/RWMBR/SDK/rq/es2/RQES2Texture.cpp",
    "src/Game/Core/Pad.cpp",
    "src/Game/Core/FileLoader_overlay.cpp",
    "src/Game/Core/Init_overlay.cpp",
    "src/Game/Renderer/clouds.cpp",
    "src/Game/FrontEnd/hud.cpp",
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
print(f"v1.2 patches applied cleanly ({mode_label})!")
