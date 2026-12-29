#!/usr/bin/env python3
"""
BattleXP G350 (RK3326 / Mali-G31 / DavOS & dArkOSen) v2.0 patch for sa_modern-main:
  - Cortex-A35 (-mcpu=cortex-a35) + ThinLTO across ALL targets including gtasa_rq_gles2,
    gtasa_rq_vulkan, and gtasa_rq_dispatch (sa_modern uses -include RQBackendNames.h, no objcopy)
  - Optional PGO flags:
      --pgo-gen            Pass 1 instrumented build writing /roms/ports/gtasa/pgo/gtasa-%p.profraw
      --pgo-use <profdata> Pass 2 final PGO + ThinLTO optimized build
  - GTASA_VULKAN_SPIRV_TABLE CMake support: build dual GLES2 + Vulkan 1.3 binary with
    precompiled SPIR-V table and ZERO libshaderc build or runtime dependency
  - Original PC 1.0 Menu Parity:
      * Remove Vertical Sync, Smooth Gradients, and Discord Presence rows from Display Setup -> Advanced
      * Restore Back button to y = 360; keep Frame Limiter multi-FPS selector & Controller Vibration
      * Force GetSmoothGradients() = 0 (8-bit PC render targets, 50% less Mali-G31 RT bandwidth)
      * Stub discord_presence.cpp (no background thread/IPC polling on handheld)
      * Keep padbtns.txd support for native handheld button glyphs
  - Mali-G31 GPU & Vulkan 1.3 Fixes:
      * S30: DXTTextureSwizzler DXT1A RGBA5551 & c0 <= c1 fix (fixes bicycle wheels & open-roof interiors)
      * RQES2Texture: es2TexPool.maxUnusedSize = 0 (prevents Mali r13p0 SIGSEGV)
      * S31: Per-frame VkDescriptorPool fallback when VK_KHR_push_descriptor is absent (Mali-G31 g29p1)
      * S32: 16-bit Vulkan DXT decompression (R5G6B5 / R5G5B5A1 / R4G4B4A4) in RQVKTexture.cpp
  - G350 Performance & Handheld Tuning:
      * 4 MB lock-free SPSC RenderQueue::ApplyQueued() (__ATOMIC_SEQ_CST) & batched Process()
      * rwmbr_gl.cpp: GTASA_PORT_NO_GAMMA=1 fast-path, redundant FBO 0 glClear skip, Mali glInvalidateFramebuffer
      * 480x360 & 512x384 scaled 4:3 video modes + default Joypad & Vibration ON on first boot
      * SDL_INIT_HAPTIC + debounced Start=ESC, Select+Start / FN+X quit, menu D-pad/A/B nav
      * Optional controls.ini override in pads_sdl2.cpp (falls back to native PS2 Classic layout)
      * 64 MB streaming memory budget (tuned for 1 GB unified RAM)
      * Low-FX volumetric cloud skip + persistent 72 KB StencilShadows scratchpad (S5)
  - Remaining Un-Upstreamed SilentPatchSA Fixes (MIT License, Copyright (c) 2024 Adrian Zdanowicz):
      * S1: Zero-initialize CCollisionData flags/shadow fields in CColModel::AllocateData
      * S4: CTimeCycle::Initialise default fDirLightMult=1.0f & broken RAINY_COUNTRYSIDE fallback
      * S13: Gym glitch fix (COMMAND_GET_CURRENT_DATE returns STAT_DAYS_PASSED+1)
      * S17b: Impound garage fix (cars & bikes only)
      * S23: End of the Line neutral-zone roadblocks fix (stop spawning CJ clones)
      * S25: New Game state resets in CGame::ReInitGameObjectVariables
      * S27: White shooting stars (CClouds) & static/stored shadow alpha test fix (CShadows)
"""
import argparse
import os
import subprocess

parser = argparse.ArgumentParser(description="Apply BattleXP G350 v2.0 patches onto sa_modern-main")
pgo_group = parser.add_mutually_exclusive_group()
pgo_group.add_argument("--pgo-gen", action="store_true", help="Enable Clang PGO instrumentation (Pass 1)")
pgo_group.add_argument("--pgo-use", metavar="PROFDATA", help="Enable Clang PGO optimization using merged .profdata (Pass 2)")
parser.add_argument("--cheat-ui", action="store_true", help="Include Perf HUD (FPS/GPU/CPU/Ticks) + Debug/Hack Menu (FN+Y or L1+R1+SELECT)")
parser.add_argument("--root", default=os.path.expanduser("~/sa_modern"), help="Path to sa_modern-main checkout")
parser.add_argument("--no-git-reset", action="store_true", help="Skip initial git checkout reset (for dry-run/staging dirs)")
args = parser.parse_args()

os.chdir(args.root)

TOUCHED_FILES = [
    "port/linux/CMakeLists.txt",
    "port/linux/platform/cdstream_linux.cpp",
    "port/linux/platform/crash_report.cpp",
    "port/linux/platform/discord_presence.cpp",
    "port/linux/platform/osw_linux.cpp",
    "port/linux/platform/pads_sdl2.cpp",
    "port/linux/platform/render_check_vulkan.cpp",
    "port/linux/platform/window_sdl2.cpp",
    "port/linux/renderer/glue/rwmbr_gl.cpp",
    "port/linux/renderer/glue/rwmbr_os.cpp",
    "port/linux/renderer/RWMBR/SDK/driver/mbr/DXTTextureSwizzler.cpp",
    "port/linux/renderer/RWMBR/SDK/rq/RenderQueue.h",
    "port/linux/renderer/RWMBR/SDK/rq/RenderQueue.cpp",
    "port/linux/renderer/RWMBR/SDK/rq/es2/RQES2Texture.cpp",
    "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVK.h",
    "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKBuffer.cpp",
    "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKDevice.cpp",
    "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKGLSL.cpp",
    "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKMemory.cpp",
    "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKState.cpp",
    "port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKTexture.cpp",
    "port/windows/tools/spirv-sources.cpp",
    "src/Game/Collision/ColModel.cpp",
    "src/Game/Control/script11.cpp",
    "src/Game/Core/FileLoader_overlay.cpp",
    "src/Game/Core/Game.cpp",
    "src/Game/Core/Init_overlay.cpp",
    "src/Game/FrontEnd/Frontend.h",
    "src/Game/FrontEnd/Frontend_PC.cpp",
    "src/Game/FrontEnd/Menus.cpp",
    "src/Game/FrontEnd/hud.cpp",
    "src/Game/Renderer/Shadows.cpp",
    "src/Game/Renderer/StencilShadows.cpp",
    "src/Game/Renderer/clouds.cpp",
    "src/RenderWare/src/plcore/bamatrix.c",
    "src/RenderWare/src/plcore/bavector.c",
]

if not args.no_git_reset:
    subprocess.check_call(["git", "checkout", "--"] + TOUCHED_FILES)


def patch_file(path, replacements):
    s = open(path, encoding="utf-8").read()
    for label, old, new in replacements:
        assert old in s, f"[{path}] Anchor not found: {label}"
        s = s.replace(old, new, 1)
    open(path, "w", encoding="utf-8", newline="\n").write(s)


# ==============================================================================
# 0. port/linux/CMakeLists.txt: Cortex-A35 + ThinLTO/PGO + GTASA_VULKAN_SPIRV_TABLE
# ==============================================================================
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

cmake_path = "port/linux/CMakeLists.txt"
cmake_s = open(cmake_path, encoding="utf-8").read()

assert "set(GTASA_ARCH_COMPILE_OPTIONS -ffp-contract=off)" in cmake_s, "GTASA_ARCH_COMPILE_OPTIONS not found!"
cmake_s = cmake_s.replace(
    "set(GTASA_ARCH_COMPILE_OPTIONS -ffp-contract=off)",
    f"set(GTASA_ARCH_COMPILE_OPTIONS -ffp-contract=off -mcpu=cortex-a35)\n  add_link_options({link_opts})",
    1,
)

vk_check_old = """set(VULKAN_FOUND OFF)
if(GLESV2_FOUND AND NOT GTASA_PORT_VULKAN STREQUAL "off")
  pkg_check_modules(VULKAN IMPORTED_TARGET vulkan)
  pkg_check_modules(SHADERC IMPORTED_TARGET shaderc)
  if(NOT VULKAN_FOUND OR NOT SHADERC_FOUND)
    set(VULKAN_FOUND OFF)
  endif()
endif()
if(GTASA_PORT_VULKAN STREQUAL "on" AND NOT VULKAN_FOUND)
  message(FATAL_ERROR "GTASA_PORT_VULKAN is on, but SDL2, glesv2, vulkan or shaderc isn't found")
endif()"""

vk_check_new = """set(GTASA_VULKAN_SPIRV_TABLE "" CACHE FILEPATH "Precompiled SPIR-V table .cpp (no shaderc needed)")
set(VULKAN_FOUND OFF)
if(GLESV2_FOUND AND NOT GTASA_PORT_VULKAN STREQUAL "off")
  pkg_check_modules(VULKAN IMPORTED_TARGET vulkan)
  if(GTASA_VULKAN_SPIRV_TABLE AND EXISTS "${GTASA_VULKAN_SPIRV_TABLE}")
    set(SHADERC_FOUND OFF)
  else()
    pkg_check_modules(SHADERC IMPORTED_TARGET shaderc)
    if(NOT SHADERC_FOUND)
      set(VULKAN_FOUND OFF)
    endif()
  endif()
endif()
if(GTASA_PORT_VULKAN STREQUAL "on" AND NOT VULKAN_FOUND)
  message(FATAL_ERROR "GTASA_PORT_VULKAN is on, but SDL2, glesv2, vulkan or shaderc/SPIR-V table isn't found")
endif()"""
assert vk_check_old in cmake_s, "CMakeLists VULKAN_FOUND check not found!"
cmake_s = cmake_s.replace(vk_check_old, vk_check_new, 1)

vk_src_old = "  file(GLOB RQ_VULKAN_SOURCES ${RQ_DIR}/vulkan/*.cpp)"
vk_src_new = """  file(GLOB RQ_VULKAN_SOURCES ${RQ_DIR}/vulkan/*.cpp)
  if(GTASA_VULKAN_SPIRV_TABLE AND EXISTS "${GTASA_VULKAN_SPIRV_TABLE}")
    list(APPEND RQ_VULKAN_SOURCES "${GTASA_VULKAN_SPIRV_TABLE}")
  endif()"""
assert vk_src_old in cmake_s, "CMakeLists RQ_VULKAN_SOURCES not found!"
cmake_s = cmake_s.replace(vk_src_old, vk_src_new, 1)

vk_rq_link_old = """      if(vulkan_window)
        target_link_libraries(gtasa_rq_${name} PRIVATE PkgConfig::VULKAN PkgConfig::SHADERC)
      endif()"""
vk_rq_link_new = """      if(vulkan_window)
        if(GTASA_VULKAN_SPIRV_TABLE AND EXISTS "${GTASA_VULKAN_SPIRV_TABLE}")
          target_link_libraries(gtasa_rq_${name} PRIVATE PkgConfig::VULKAN)
          target_compile_definitions(gtasa_rq_${name} PRIVATE GTASA_VULKAN_SPIRV_TABLE)
        else()
          target_link_libraries(gtasa_rq_${name} PRIVATE PkgConfig::VULKAN PkgConfig::SHADERC)
        endif()
      endif()"""
assert vk_rq_link_old in cmake_s, "CMakeLists gtasa_rq_vulkan link not found!"
cmake_s = cmake_s.replace(vk_rq_link_old, vk_rq_link_new, 1)

vk_exe_link_old = """if(VULKAN_FOUND)
  target_link_libraries(gta_sa PRIVATE PkgConfig::VULKAN PkgConfig::SHADERC)
endif()"""
vk_exe_link_new = """if(VULKAN_FOUND)
  if(GTASA_VULKAN_SPIRV_TABLE AND EXISTS "${GTASA_VULKAN_SPIRV_TABLE}")
    target_link_libraries(gta_sa PRIVATE PkgConfig::VULKAN)
  else()
    target_link_libraries(gta_sa PRIVATE PkgConfig::VULKAN PkgConfig::SHADERC)
  endif()
endif()"""
assert vk_exe_link_old in cmake_s, "CMakeLists gta_sa vulkan link not found!"
cmake_s = cmake_s.replace(vk_exe_link_old, vk_exe_link_new, 1)

cmake_s += (
    "\nforeach(_t gtasa_game gtasa_renderware gtasa_thirdparty gtasa_platform gtasa_renderer "
    "gtasa_rq_dispatch gtasa_rq_gles2 gtasa_rq_vulkan)\n"
    "  if(TARGET ${_t})\n"
    f"    target_compile_options(${{_t}} PRIVATE {target_opts})\n"
    "  endif()\n"
    "endforeach()\n"
    "# Chunk 1.1: Allow ARM64 FMADD/FMLA in renderer & RenderWare only (keep gtasa_game at -ffp-contract=off)\n"
    "foreach(_t gtasa_renderware gtasa_renderer gtasa_rq_vulkan gtasa_rq_gles2)\n"
    "  if(TARGET ${_t})\n"
    "    target_compile_options(${_t} PRIVATE -ffp-contract=fast)\n"
    "  endif()\n"
    "endforeach()\n"
)
open(cmake_path, "w", encoding="utf-8", newline="\n").write(cmake_s)


# ==============================================================================
# 1. Original PC Menu Parity (Menus.cpp, Frontend_PC.cpp, discord_presence.cpp)
# ==============================================================================
patch_file("src/Game/FrontEnd/Menus.cpp", [
    (
        "SCR_DISPLAY_ADVANCED strip VSync/SmoothGradients/Discord",
        """         {MENUOPT_SLIDER_LOD, "FEM_LOD", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 57, 127, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_ONOFF_FRAME, "FEM_FRM", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         // PC's Widescreen row (MENUOPT_ONOFF_WIDESCREEN, "FED_WIS") was here: widescreen is always on (#5554); its
         // place has the Vertical Sync row (FED_VSY, sa_data_files' text; the user's request, 2026-12-10)
         {MENUOPT_ONOFF_VSYNC, "FED_VSY", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_FX_QUALITY, "FED_FXQ", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_ONOFF_MIPMAP, "FED_MIP", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_ANTIALIASING, "FED_AAS", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_RESOLUTION, "FED_RES", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         // not PC's: Smooth Gradients (#5614; FED_SMG, sa_data_files' text; the user's choice, 2026-12-10), after
         // Resolution, the other row of what the picture is made of
         {MENUOPT_ONOFF_SMOOTH_GRADIENTS, "FED_SMG", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         // not PC's: Discord Rich Presence's switch (#5599; FED_DRP, sa_data_files' text; the user's choice,
         // 2026-12-10), last: Display Setup's own rows already reach its Advanced button. Back moves from PC's 360 to
         // 400, a row's step below the last row (367: Smooth Gradients' row, #5614, moved it from #5599's 370), as
         // PC's Back is below Resolution
         {MENUOPT_ONOFF_DISCORD, "FED_DRP", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_BACK, "FEDS_TB", TI_ENTER, SCR_DISPLAY, 0, 320, 400, {MENU_ALIGN_CENTRE, 0}},""",
        """         {MENUOPT_SLIDER_LOD, "FEM_LOD", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 57, 127, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_ONOFF_FRAME, "FEM_FRM", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_FX_QUALITY, "FED_FXQ", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_ONOFF_MIPMAP, "FED_MIP", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_ANTIALIASING, "FED_AAS", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_RESOLUTION, "FED_RES", TI_OPTION, SCR_DISPLAY_ADVANCED, 0, 0, 0, {MENU_ALIGN_LEFT, 0}},
         {MENUOPT_BACK, "FEDS_TB", TI_ENTER, SCR_DISPLAY, 0, 320, 360, {MENU_ALIGN_CENTRE, 0}},""",
    ),
])

patch_file("src/Game/FrontEnd/Frontend.h", [
    (
        "Add public GetCurrentScreen() getter",
        "    void PrintMap();",
        "    Int8 GetCurrentScreen() const { return CurrentScreen; }\n    void PrintMap();",
    ),
])

patch_file("src/Game/FrontEnd/Frontend_PC.cpp", [
    (
        "Force GetSmoothGradients() = 0",
        """bool8 GetSmoothGradients()
{
    if (ChosenSmoothGradients < 0)""",
        """bool8 GetSmoothGradients()
{
    return 0;
    if (ChosenSmoothGradients < 0)""",
    ),
])

patch_file("port/linux/platform/discord_presence.cpp", [
    (
        "Stub DiscordPresenceProcess",
        """void DiscordPresenceProcess()
{
    static unsigned long long nextGather = 0;""",
        """void DiscordPresenceProcess()
{
    return;
    static unsigned long long nextGather = 0;""",
    ),
    (
        "Stub DiscordPresenceShutdown",
        """void DiscordPresenceShutdown()
{
    if (!Started)""",
        """void DiscordPresenceShutdown()
{
    return;
    if (!Started)""",
    ),
])


# ==============================================================================
# 2. Mali-G31 Fixes: S30 (DXT1A), es2TexPool, S31 (VkDescriptorPool), S32 (DXT16)
# ==============================================================================

# S30. DXTTextureSwizzler.cpp: DXT1A RGBA5551 & c0 <= c1 fix
patch_file("port/linux/renderer/RWMBR/SDK/driver/mbr/DXTTextureSwizzler.cpp", [
    (
        "dxtSwizzler_DecodeDXTColorBlock isTransparentBlock",
        """    if (!doColorCompare || colorTable[0] >= colorTable[1])""",
        """    const bool isTransparentBlock = doColorCompare && (colorTable[0] <= colorTable[1]);
    if (!isTransparentBlock)""",
    ),
    (
        "dxtSwizzler_DecodeDXTColorBlock GL_UNSIGNED_SHORT_5_5_5_1",
        """    case GL_UNSIGNED_SHORT_5_5_5_1:
        if (colorTable[3] == 0)
        {
            colorTable[0] = (colorTable[0] & 0xFFC0) | ((colorTable[0] << 1) & 0x3E) | 1;
            colorTable[1] = (colorTable[1] & 0xFFC0) | ((colorTable[1] << 1) & 0x3E) | 1;
            colorTable[2] = (colorTable[2] & 0xFFC0) | ((colorTable[2] << 1) & 0x3E) | 1;
            colorTable[3] = colorTable[2] & ~1;
        }
        break;""",
        """    case GL_UNSIGNED_SHORT_5_5_5_1:
        colorTable[0] = (colorTable[0] & 0xFFC0) | ((colorTable[0] << 1) & 0x3E) | 1;
        colorTable[1] = (colorTable[1] & 0xFFC0) | ((colorTable[1] << 1) & 0x3E) | 1;
        colorTable[2] = (colorTable[2] & 0xFFC0) | ((colorTable[2] << 1) & 0x3E) | 1;
        if (isTransparentBlock)
            colorTable[3] = colorTable[2] & ~1;
        else
            colorTable[3] = (colorTable[3] & 0xFFC0) | ((colorTable[3] << 1) & 0x3E) | 1;
        break;""",
    ),
    (
        "dxtSwizzler_DecodeDXTColorBlock8888 isTransparentBlock",
        """    if (!doColorCompare || (dxtBlock[1] * 256 + dxtBlock[0]) >= (dxtBlock[3] * 256 + dxtBlock[2]))""",
        """    const bool isTransparentBlock = doColorCompare && ((dxtBlock[1] * 256 + dxtBlock[0]) <= (dxtBlock[3] * 256 + dxtBlock[2]));
    if (!isTransparentBlock)""",
    ),
    (
        "dxtSwizzler_DecodeDXTColorBlock8888 alpha check",
        """        if (colorTable[3] == 0)
        {
            if (!hasAlpha)
                colorTable[3] = colorTable[2] | alphaConst;
            else
                colorTable[3] = colorTable[2];
        }""",
        """        if (isTransparentBlock)
        {
            if (!hasAlpha)
                colorTable[3] = colorTable[2] | alphaConst;
            else
                colorTable[3] = colorTable[2];
        }""",
    ),
    (
        "wrapped_glCompressedTexImage2D STF_UNC DXT1A",
        """        case STF_UNC:
            switch (internalformat)
            {
            case GL_COMPRESSED_RGBA_S3TC_DXT5_EXT:
                format = TF_RGBA_4444;
                break;
            case GL_COMPRESSED_RGBA_S3TC_DXT3_EXT:
                format = TF_RGBA_4444;
                break;
            }
            break;""",
        """        case STF_UNC:
            switch (internalformat)
            {
            case GL_COMPRESSED_RGBA_S3TC_DXT5_EXT:
                format = TF_RGBA_4444;
                break;
            case GL_COMPRESSED_RGBA_S3TC_DXT3_EXT:
                format = TF_RGBA_4444;
                break;
            case GL_COMPRESSED_RGBA_S3TC_DXT1_EXT:
                format = TF_RGBA_5551;
                break;
            }
            break;""",
    ),
])

# RQES2Texture.cpp: disable es2TexPool texture ID recycling (Mali r13p0 crash fix)
patch_file("port/linux/renderer/RWMBR/SDK/rq/es2/RQES2Texture.cpp", [
    (
        "es2TexPool.maxUnusedSize = 0",
        "es2TexPool.maxUnusedSize = IsLowSpecDevice() ? 0x100000 : 0x400000;",
        "es2TexPool.maxUnusedSize = 0;",
    ),
])

# S31 + Chunk 2: Mali-G31 Vulkan 1.3 per-frame descriptor cache (UNIFORM_BUFFER_DYNAMIC),
# POD pipeline cache, VBO/IBO bind cache, TBDR LOAD_OP_CLEAR, and vkCmdBlitImage present fast-path
patch_file("port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVK.h", [
    (
        "Declare PushOrBindDescriptors, BindDrawDescriptors, InvalidateBuffers/Descriptors, TBDR clear",
        "extern PFN_vkCmdPushDescriptorSetKHR cmdPushDescriptorSet;",
        "extern PFN_vkCmdPushDescriptorSetKHR cmdPushDescriptorSet;\n"
        "void PushOrBindDescriptors(VkCommandBuffer cmd, uint32_t count, VkWriteDescriptorSet *writes);\n"
        "void BindDrawDescriptors(VkCommandBuffer cmd, VkBuffer uboBuffer, VkDeviceSize uboOffset,\n"
        "                         VkDeviceSize uboRange, unsigned samplerMask, const VkDescriptorImageInfo *images);\n"
        "void InvalidateDescriptors();\n"
        "void InvalidateBuffers();\n"
        "bool IsRendering();\n"
        "void DeferFullClear(bool clearColor, const float color[4], bool clearDepth, float depth,\n"
        "                    bool clearStencil, uint32_t stencil);",
    ),
])

patch_file("port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKDevice.cpp", [
    (
        "Include unordered_map in RQVKDevice.cpp",
        "#include <algorithm>",
        "#include <algorithm>\n#include <unordered_map>",
    ),
    (
        "Frame descPools and descCache fields",
        "    std::vector<DeferredBase *> deletes;\n    bool submitted;\n};",
        "    std::vector<DeferredBase *> deletes;\n"
        "    std::vector<VkDescriptorPool> descPools;\n"
        "    size_t descPoolIndex;\n"
        "    struct DescKey {\n"
        "        VkBuffer uboBuffer;\n"
        "        uint32_t uboRange;\n"
        "        uint32_t samplerMask;\n"
        "        VkImageView views[3];\n"
        "        VkSampler samplers[3];\n"
        "        uint32_t layouts[3];\n"
        "        bool operator==(const DescKey &o) const { return memcmp(this, &o, sizeof(*this)) == 0; }\n"
        "    };\n"
        "    struct DescKeyHash {\n"
        "        size_t operator()(const DescKey &k) const {\n"
        "            const uint64_t *p = (const uint64_t *)&k;\n"
        "            uint64_t h = 14695981039346656037ULL;\n"
        "            for (size_t i = 0; i < sizeof(DescKey) / 8; i++) {\n"
        "                h ^= p[i];\n"
        "                h *= 1099511628211ULL;\n"
        "            }\n"
        "            return (size_t)h;\n"
        "        }\n"
        "    };\n"
        "    std::unordered_map<DescKey, VkDescriptorSet, DescKeyHash> descCache;\n"
        "    bool submitted;\n"
        "};\n"
        "VkDescriptorSet boundDescSet = VK_NULL_HANDLE;\n"
        "uint32_t boundDynOffset = ~0u;\n"
        "bool swapSupportsBlit = false;\n"
        "bool gammaIdentity = true;\n"
        "bool pendingClearColor = false;\n"
        "bool pendingClearDepth = false;\n"
        "bool pendingClearStencil = false;\n"
        "float pendingClearColorVal[4] = {0.0f, 0.0f, 0.0f, 0.0f};\n"
        "float pendingClearDepthVal = 1.0f;\n"
        "uint32_t pendingClearStencilVal = 0;",
    ),
    (
        "Chunk 2.3: Enable TRANSFER_DST_BIT on swapchain when blit supported",
        "    info.imageUsage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT;",
        "    info.imageUsage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT;\n"
        "    swapSupportsBlit = false;\n"
        "    if (caps.supportedUsageFlags & VK_IMAGE_USAGE_TRANSFER_DST_BIT) {\n"
        "        VkFormatProperties srcProps = {}, dstProps = {};\n"
        "        vkGetPhysicalDeviceFormatProperties(physicalDevice, VK_FORMAT_R8G8B8A8_UNORM, &srcProps);\n"
        "        vkGetPhysicalDeviceFormatProperties(physicalDevice, swapFormat, &dstProps);\n"
        "        if ((srcProps.optimalTilingFeatures & VK_FORMAT_FEATURE_BLIT_SRC_BIT) &&\n"
        "            (dstProps.optimalTilingFeatures & VK_FORMAT_FEATURE_BLIT_DST_BIT)) {\n"
        "            info.imageUsage |= VK_IMAGE_USAGE_TRANSFER_DST_BIT;\n"
        "            swapSupportsBlit = true;\n"
        "        }\n"
        "    }",
    ),
    (
        "Chunk 2.3: Track gammaIdentity in UpdateGammaTable",
        "    if (version == gammaSeen)\n        return;\n    gammaSeen = version;",
        "    gammaIdentity = identity;\n    if (version == gammaSeen)\n        return;\n    gammaSeen = version;",
    ),
    (
        "BeginFrame ResetDescriptorPools and descCache",
        "    RunDeletes(frame);\n    frame.chunk = 0;\n    frame.used = 0;\n    vkFrameSerial++;",
        "    RunDeletes(frame);\n"
        "    for (size_t i = 0; i < frame.descPools.size(); i++)\n"
        "        Check(vkResetDescriptorPool(device, frame.descPools[i], 0), \"vkResetDescriptorPool\");\n"
        "    frame.descPoolIndex = 0;\n"
        "    frame.descCache.clear();\n"
        "    boundDescSet = VK_NULL_HANDLE;\n"
        "    boundDynOffset = ~0u;\n"
        "    frame.chunk = 0;\n"
        "    frame.used = 0;\n"
        "    vkFrameSerial++;",
    ),
    (
        "Chunk 2.3: Direct vkCmdBlitImage present fast-path",
        """    if (present)
    {
        // the back buffer's drawing and copies, before the swap's pass samples it
        Barrier(VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT | VK_PIPELINE_STAGE_TRANSFER_BIT,
                VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT | VK_ACCESS_TRANSFER_WRITE_BIT,
                VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT, VK_ACCESS_SHADER_READ_BIT);
        VkImageMemoryBarrier toAttachment = {VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
        toAttachment.dstAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;
        toAttachment.oldLayout = VK_IMAGE_LAYOUT_UNDEFINED;
        toAttachment.newLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
        toAttachment.srcQueueFamilyIndex = toAttachment.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
        toAttachment.image = swapImages[imageIndex];
        toAttachment.subresourceRange.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT;
        toAttachment.subresourceRange.levelCount = 1;
        toAttachment.subresourceRange.layerCount = 1;
        vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
                             VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT, 0, 0, NULL, 0, NULL, 1, &toAttachment);

        VkRenderingAttachmentInfo color = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO};
        color.imageView = swapViews[imageIndex];
        color.imageLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
        color.loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR;
        color.storeOp = VK_ATTACHMENT_STORE_OP_STORE;
        color.clearValue.color.float32[3] = 1.0f;
        VkRenderingInfo info = {VK_STRUCTURE_TYPE_RENDERING_INFO};
        info.renderArea.extent = swapExtent;
        info.layerCount = 1;
        info.colorAttachmentCount = 1;
        info.pColorAttachments = &color;
        vkCmdBeginRendering(cmd, &info);
        // the largest rectangle of the back buffer's aspect, centred (rwmbr_gl.cpp's)
        int width = swapExtent.width, height = swapExtent.height;
        if ((long long)swapExtent.width * backColor.height > (long long)swapExtent.height * backColor.width)
            width = (int)((long long)swapExtent.height * backColor.width / backColor.height);
        else
            height = (int)((long long)swapExtent.width * backColor.height / backColor.width);
        VkViewport viewport = {(float)((swapExtent.width - width) / 2), (float)((swapExtent.height - height) / 2),
                               (float)width, (float)height, 0.0f, 1.0f};
        VkRect2D scissor = {{0, 0}, swapExtent};
        vkCmdSetViewport(cmd, 0, 1, &viewport);
        vkCmdSetScissor(cmd, 0, 1, &scissor);
        vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS,
                          smoothPass ? smoothPass : fxaa ? presentFxaaPipeline : presentPipeline);
        VkDescriptorImageInfo images[2] = {};
        // FXAA's taps are bilinear
        images[0].sampler = !fxaa && (unsigned)width == backColor.width && (unsigned)height == backColor.height
                                ? nearestSampler
                                : linearSampler;
        images[0].imageView = backColor.view;
        images[0].imageLayout = VK_IMAGE_LAYOUT_GENERAL;
        images[1].sampler = nearestSampler;
        images[1].imageView = smoothPass ? smoothImage.view : gammaImage.view;
        images[1].imageLayout = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;
        VkWriteDescriptorSet writes[2] = {{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET},
                                          {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET}};
        for (int i = 0; i < 2; i++)
        {
            writes[i].dstBinding = 1 + i;
            writes[i].descriptorCount = 1;
            writes[i].descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;
            writes[i].pImageInfo = &images[i];
        }
        cmdPushDescriptorSet(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, pipelineLayout, 0, 2, writes);
        vkCmdDraw(cmd, 3, 1, 0, 0);
        vkCmdEndRendering(cmd);
        InvalidateState();
        // the next frame's first draw into the back buffer (its clear) waits for this pass's reads of it
        // (BeginRendering's barrier): the next frame's commands are a later submission with nothing else ordering
        // them after these, so a GPU could clear and draw the next frame while this pass still sampled it, and show a
        // frame of the next one's clear colour and part of its world (#4741)
        backColor.sampled = true;

        VkImageMemoryBarrier toPresent = toAttachment;
        toPresent.srcAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;
        toPresent.dstAccessMask = 0;
        toPresent.oldLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
        toPresent.newLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;
        VkPipelineStageFlags presentSrcStage = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT;""",
        """    if (present)
    {
        static int noGamma = -1;
        if (noGamma < 0) {
            const char *v = getenv("GTASA_PORT_NO_GAMMA");
            noGamma = (v && v[0] && v[0] != '0') ? 1 : 0;
        }
        // the largest rectangle of the back buffer's aspect, centred (rwmbr_gl.cpp's)
        int width = swapExtent.width, height = swapExtent.height;
        if ((long long)swapExtent.width * backColor.height > (long long)swapExtent.height * backColor.width)
            width = (int)((long long)swapExtent.height * backColor.width / backColor.height);
        else
            height = (int)((long long)swapExtent.width * backColor.height / backColor.width);
        int dstX = ((int)swapExtent.width - width) / 2;
        int dstY = ((int)swapExtent.height - height) / 2;

        const bool useBlitPresent = swapSupportsBlit && !smoothPass && !fxaa &&
                                    (noGamma || gammaIdentity) &&
                                    backColor.format == VK_FORMAT_R8G8B8A8_UNORM;
        VkImageMemoryBarrier toAttachment = {VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
        toAttachment.srcQueueFamilyIndex = toAttachment.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED;
        toAttachment.image = swapImages[imageIndex];
        toAttachment.subresourceRange.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT;
        toAttachment.subresourceRange.levelCount = 1;
        toAttachment.subresourceRange.layerCount = 1;

        VkImageMemoryBarrier toPresent = toAttachment;
        VkPipelineStageFlags presentSrcStage = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT;

        if (useBlitPresent)
        {
            static bool loggedBlit = false;
            if (!loggedBlit) {
                loggedBlit = true;
                fprintf(stderr, "renderer: Vulkan direct vkCmdBlitImage present fast-path active\\n");
            }
            Barrier(VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT | VK_PIPELINE_STAGE_TRANSFER_BIT,
                    VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT | VK_ACCESS_TRANSFER_WRITE_BIT,
                    VK_PIPELINE_STAGE_TRANSFER_BIT, VK_ACCESS_TRANSFER_READ_BIT);
            toAttachment.dstAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
            toAttachment.oldLayout = VK_IMAGE_LAYOUT_UNDEFINED;
            toAttachment.newLayout = VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;
            vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT | VK_PIPELINE_STAGE_TRANSFER_BIT,
                                 VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 0, NULL, 0, NULL, 1, &toAttachment);
            if (dstX > 0 || dstY > 0 || width != (int)swapExtent.width || height != (int)swapExtent.height)
            {
                VkClearColorValue black = {{0.0f, 0.0f, 0.0f, 1.0f}};
                VkImageSubresourceRange range = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
                vkCmdClearColorImage(cmd, swapImages[imageIndex], VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, &black, 1, &range);
            }
            // Flip Y: backColor is GL bottom-up, swapchain image is top-down
            VkImageBlit blit = {};
            blit.srcSubresource.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT;
            blit.srcSubresource.layerCount = 1;
            blit.srcOffsets[0] = {0, (int32_t)backColor.height, 0};
            blit.srcOffsets[1] = {(int32_t)backColor.width, 0, 1};
            blit.dstSubresource.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT;
            blit.dstSubresource.layerCount = 1;
            blit.dstOffsets[0] = {dstX, dstY, 0};
            blit.dstOffsets[1] = {dstX + width, dstY + height, 1};
            VkFilter filter = ((unsigned)width == backColor.width && (unsigned)height == backColor.height)
                                  ? VK_FILTER_NEAREST
                                  : VK_FILTER_LINEAR;
            vkCmdBlitImage(cmd, backColor.image, VK_IMAGE_LAYOUT_GENERAL, swapImages[imageIndex],
                           VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 1, &blit, filter);
            InvalidateState();
            backColor.sampled = true;

            toPresent.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
            toPresent.dstAccessMask = 0;
            toPresent.oldLayout = VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;
            toPresent.newLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;
            presentSrcStage = VK_PIPELINE_STAGE_TRANSFER_BIT;
        }
        else
        {
            // the back buffer's drawing and copies, before the swap's pass samples it
            Barrier(VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT | VK_PIPELINE_STAGE_TRANSFER_BIT,
                    VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT | VK_ACCESS_TRANSFER_WRITE_BIT,
                    VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT, VK_ACCESS_SHADER_READ_BIT);
            toAttachment.dstAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;
            toAttachment.oldLayout = VK_IMAGE_LAYOUT_UNDEFINED;
            toAttachment.newLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
            vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
                                 VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT, 0, 0, NULL, 0, NULL, 1, &toAttachment);

            VkRenderingAttachmentInfo color = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO};
            color.imageView = swapViews[imageIndex];
            color.imageLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
            color.loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR;
            color.storeOp = VK_ATTACHMENT_STORE_OP_STORE;
            color.clearValue.color.float32[3] = 1.0f;
            VkRenderingInfo info = {VK_STRUCTURE_TYPE_RENDERING_INFO};
            info.renderArea.extent = swapExtent;
            info.layerCount = 1;
            info.colorAttachmentCount = 1;
            info.pColorAttachments = &color;
            vkCmdBeginRendering(cmd, &info);
            VkViewport viewport = {(float)dstX, (float)dstY, (float)width, (float)height, 0.0f, 1.0f};
            VkRect2D scissor = {{0, 0}, swapExtent};
            vkCmdSetViewport(cmd, 0, 1, &viewport);
            vkCmdSetScissor(cmd, 0, 1, &scissor);
            vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS,
                              smoothPass ? smoothPass : fxaa ? presentFxaaPipeline : presentPipeline);
            VkDescriptorImageInfo images[2] = {};
            // FXAA's taps are bilinear
            images[0].sampler = !fxaa && (unsigned)width == backColor.width && (unsigned)height == backColor.height
                                    ? nearestSampler
                                    : linearSampler;
            images[0].imageView = backColor.view;
            images[0].imageLayout = VK_IMAGE_LAYOUT_GENERAL;
            images[1].sampler = nearestSampler;
            images[1].imageView = smoothPass ? smoothImage.view : gammaImage.view;
            images[1].imageLayout = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;
            VkWriteDescriptorSet writes[2] = {{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET},
                                              {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET}};
            for (int i = 0; i < 2; i++)
            {
                writes[i].dstBinding = 1 + i;
                writes[i].descriptorCount = 1;
                writes[i].descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;
                writes[i].pImageInfo = &images[i];
            }
            PushOrBindDescriptors(cmd, 2, writes);
            vkCmdDraw(cmd, 3, 1, 0, 0);
            vkCmdEndRendering(cmd);
            InvalidateState();
            // the next frame's first draw into the back buffer (its clear) waits for this pass's reads of it
            backColor.sampled = true;

            toPresent.srcAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;
            toPresent.dstAccessMask = 0;
            toPresent.oldLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
            toPresent.newLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;
            presentSrcStage = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT;
        }""",
    ),
    (
        "Chunk 2.3: Fix windowShot barrier srcStage for blit present",
        "            vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, 0,",
        "            vkCmdPipelineBarrier(cmd, presentSrcStage, VK_PIPELINE_STAGE_TRANSFER_BIT, 0,",
    ),
    (
        "Define PushOrBindDescriptors, BindDrawDescriptors, InvalidateDescriptors, IsRendering, DeferFullClear",
        "}  // namespace\n\nVkCommandBuffer Cmd()",
        """VkDescriptorPool MakeDescriptorPool()
{
    VkDescriptorPoolSize sizes[2] = {};
    sizes[0].type = VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER_DYNAMIC;
    sizes[0].descriptorCount = 4096;
    sizes[1].type = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;
    sizes[1].descriptorCount = 4096 * 3;
    VkDescriptorPoolCreateInfo info = {VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    info.maxSets = 4096;
    info.poolSizeCount = 2;
    info.pPoolSizes = sizes;
    VkDescriptorPool pool = VK_NULL_HANDLE;
    Check(vkCreateDescriptorPool(device, &info, NULL, &pool), "vkCreateDescriptorPool");
    return pool;
}

VkDescriptorSet AllocDescriptorSet(Frame &frame)
{
    VkDescriptorSet set = VK_NULL_HANDLE;
    while (true)
    {
        if (frame.descPoolIndex >= frame.descPools.size())
            frame.descPools.push_back(MakeDescriptorPool());
        VkDescriptorSetAllocateInfo alloc = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        alloc.descriptorPool = frame.descPools[frame.descPoolIndex];
        alloc.descriptorSetCount = 1;
        alloc.pSetLayouts = &setLayout;
        VkResult r = vkAllocateDescriptorSets(device, &alloc, &set);
        if (r == VK_SUCCESS)
            return set;
        if (r == VK_ERROR_OUT_OF_POOL_MEMORY || r == VK_ERROR_FRAGMENTED_POOL)
        {
            frame.descPoolIndex++;
            continue;
        }
        Check(r, "vkAllocateDescriptorSets");
        return VK_NULL_HANDLE;
    }
}

}  // namespace

void InvalidateDescriptors()
{
    boundDescSet = VK_NULL_HANDLE;
    boundDynOffset = ~0u;
}

bool IsRendering()
{
    return rendering;
}

void DeferFullClear(bool clearColor, const float color[4], bool clearDepth, float depth,
                    bool clearStencil, uint32_t stencil)
{
    if (clearColor) {
        pendingClearColor = true;
        memcpy(pendingClearColorVal, color, sizeof(float) * 4);
    }
    if (clearDepth) {
        pendingClearDepth = true;
        pendingClearDepthVal = depth;
    }
    if (clearStencil) {
        pendingClearStencil = true;
        pendingClearStencilVal = stencil;
    }
}

void PushOrBindDescriptors(VkCommandBuffer cmd, uint32_t count, VkWriteDescriptorSet *writes)
{
    if (!count)
        return;
    if (cmdPushDescriptorSet)
    {
        cmdPushDescriptorSet(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, pipelineLayout, 0, count, writes);
        return;
    }
    Frame &frame = frames[frameIndex];
    VkDescriptorSet set = AllocDescriptorSet(frame);
    if (!set)
        return;
    for (uint32_t i = 0; i < count; i++)
        writes[i].dstSet = set;
    vkUpdateDescriptorSets(device, count, writes, 0, NULL);
    uint32_t zeroOffset = 0;
    vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, pipelineLayout, 0, 1, &set, 1, &zeroOffset);
    boundDescSet = VK_NULL_HANDLE;
    boundDynOffset = ~0u;
}

void BindDrawDescriptors(VkCommandBuffer cmd, VkBuffer uboBuffer, VkDeviceSize uboOffset,
                         VkDeviceSize uboRange, unsigned samplerMask, const VkDescriptorImageInfo *images)
{
    if (cmdPushDescriptorSet)
    {
        VkDescriptorBufferInfo uniforms = {};
        VkWriteDescriptorSet writes[4];
        uint32_t numWrites = 0;
        if (uboBuffer)
        {
            uniforms.buffer = uboBuffer;
            uniforms.offset = uboOffset;
            uniforms.range = uboRange;
            VkWriteDescriptorSet write = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
            write.dstBinding = 0;
            write.descriptorCount = 1;
            write.descriptorType = VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER;
            write.pBufferInfo = &uniforms;
            writes[numWrites++] = write;
        }
        for (unsigned slot = 0; slot < 3; slot++)
        {
            if (!(samplerMask & (1u << slot)))
                continue;
            VkWriteDescriptorSet write = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
            write.dstBinding = 1 + slot;
            write.descriptorCount = 1;
            write.descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;
            write.pImageInfo = &images[slot];
            writes[numWrites++] = write;
        }
        if (numWrites)
            cmdPushDescriptorSet(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, pipelineLayout, 0, numWrites, writes);
        return;
    }

    if (!uboBuffer && !samplerMask)
        return;

    Frame &frame = frames[frameIndex];
    Frame::DescKey key;
    memset(&key, 0, sizeof(key));
    key.uboBuffer = uboBuffer;
    key.uboRange = (uint32_t)uboRange;
    key.samplerMask = samplerMask & 7u;
    for (unsigned slot = 0; slot < 3; slot++)
    {
        if (samplerMask & (1u << slot))
        {
            key.views[slot] = images[slot].imageView;
            key.samplers[slot] = images[slot].sampler;
            key.layouts[slot] = (uint32_t)images[slot].imageLayout;
        }
    }

    VkDescriptorSet set = VK_NULL_HANDLE;
    auto it = frame.descCache.find(key);
    if (it != frame.descCache.end())
    {
        set = it->second;
    }
    else
    {
        set = AllocDescriptorSet(frame);
        if (!set)
            return;
        VkDescriptorBufferInfo uniforms = {};
        VkWriteDescriptorSet writes[4];
        uint32_t numWrites = 0;
        if (uboBuffer)
        {
            uniforms.buffer = uboBuffer;
            uniforms.offset = 0;
            uniforms.range = uboRange;
            VkWriteDescriptorSet write = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
            write.dstSet = set;
            write.dstBinding = 0;
            write.descriptorCount = 1;
            write.descriptorType = VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER_DYNAMIC;
            write.pBufferInfo = &uniforms;
            writes[numWrites++] = write;
        }
        for (unsigned slot = 0; slot < 3; slot++)
        {
            if (!(samplerMask & (1u << slot)))
                continue;
            VkWriteDescriptorSet write = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
            write.dstSet = set;
            write.dstBinding = 1 + slot;
            write.descriptorCount = 1;
            write.descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;
            write.pImageInfo = &images[slot];
            writes[numWrites++] = write;
        }
        if (numWrites)
            vkUpdateDescriptorSets(device, numWrites, writes, 0, NULL);
        frame.descCache.emplace(key, set);
    }

    uint32_t dynOffset = uboBuffer ? (uint32_t)uboOffset : 0u;
    if (set != boundDescSet || dynOffset != boundDynOffset)
    {
        vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, pipelineLayout, 0, 1, &set, 1, &dynOffset);
        boundDescSet = set;
        boundDynOffset = dynOffset;
    }
}

VkCommandBuffer Cmd()""",
    ),
    (
        "Chunk 2.2: Flush pending clear in EndRendering",
        """void EndRendering()
{
    if (rendering)
    {
        vkCmdEndRendering(frames[frameIndex].cmd);
        rendering = false;
    }
}""",
        """void EndRendering()
{
    if (!rendering && (pendingClearColor || pendingClearDepth || pendingClearStencil))
        BeginRendering();
    if (rendering)
    {
        vkCmdEndRendering(frames[frameIndex].cmd);
        rendering = false;
    }
}""",
    ),
    (
        "Chunk 2.2 + 2.3: BeginRendering TBDR LOAD_OP_CLEAR + separate depth/stencil + TRANSFER barrier",
        """    if (color->sampled)
    {
        // drawn to after it was sampled: the draws wait for those reads
        Barrier(VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT, 0, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT, 0);
        color->sampled = false;
    }
    color->recorded = vkFrameSerial;
    if (depth)
        depth->recorded = vkFrameSerial;
    VkRenderingAttachmentInfo colorAttachment = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO};
    colorAttachment.imageView = color->attachmentView ? color->attachmentView : color->view;
    colorAttachment.imageLayout = VK_IMAGE_LAYOUT_GENERAL;
    colorAttachment.loadOp = VK_ATTACHMENT_LOAD_OP_LOAD;
    colorAttachment.storeOp = VK_ATTACHMENT_STORE_OP_STORE;
    VkRenderingAttachmentInfo depthAttachment = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO};
    if (depth)
    {
        depthAttachment.imageView = depth->view;
        depthAttachment.imageLayout = VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL;
        depthAttachment.loadOp = VK_ATTACHMENT_LOAD_OP_LOAD;
        depthAttachment.storeOp = VK_ATTACHMENT_STORE_OP_STORE;
    }
    VkRenderingInfo info = {VK_STRUCTURE_TYPE_RENDERING_INFO};
    info.renderArea.extent.width = color->width;
    info.renderArea.extent.height = color->height;
    info.layerCount = 1;
    info.colorAttachmentCount = 1;
    info.pColorAttachments = &colorAttachment;
    info.pDepthAttachment = depth ? &depthAttachment : NULL;
    info.pStencilAttachment = depth ? &depthAttachment : NULL;
    vkCmdBeginRendering(cmd, &info);""",
        """    if (color->sampled)
    {
        // drawn to after it was sampled or blitted: the draws wait for those reads
        Barrier(VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT | VK_PIPELINE_STAGE_TRANSFER_BIT, 0,
                VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT, 0);
        color->sampled = false;
    }
    color->recorded = vkFrameSerial;
    if (depth)
        depth->recorded = vkFrameSerial;
    VkRenderingAttachmentInfo colorAttachment = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO};
    colorAttachment.imageView = color->attachmentView ? color->attachmentView : color->view;
    colorAttachment.imageLayout = VK_IMAGE_LAYOUT_GENERAL;
    if (pendingClearColor) {
        colorAttachment.loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR;
        memcpy(colorAttachment.clearValue.color.float32, pendingClearColorVal, sizeof(float) * 4);
    } else {
        colorAttachment.loadOp = VK_ATTACHMENT_LOAD_OP_LOAD;
    }
    colorAttachment.storeOp = VK_ATTACHMENT_STORE_OP_STORE;

    static int discardDepthEnv = -1;
    if (discardDepthEnv < 0) {
        const char *v = getenv("GTASA_PORT_VK_DISCARD_DEPTH");
        discardDepthEnv = (v && v[0] && v[0] != '0') ? 1 : 0;
    }
    VkAttachmentStoreOp dsStore = (discardDepthEnv && !currentTarget)
                                      ? VK_ATTACHMENT_STORE_OP_DONT_CARE
                                      : VK_ATTACHMENT_STORE_OP_STORE;

    VkRenderingAttachmentInfo depthAttachment = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO};
    VkRenderingAttachmentInfo stencilAttachment = {VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO};
    if (depth)
    {
        depthAttachment.imageView = depth->view;
        depthAttachment.imageLayout = VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL;
        depthAttachment.loadOp = pendingClearDepth ? VK_ATTACHMENT_LOAD_OP_CLEAR : VK_ATTACHMENT_LOAD_OP_LOAD;
        depthAttachment.clearValue.depthStencil.depth = pendingClearDepthVal;
        depthAttachment.storeOp = dsStore;

        stencilAttachment.imageView = depth->view;
        stencilAttachment.imageLayout = VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL;
        stencilAttachment.loadOp = pendingClearStencil ? VK_ATTACHMENT_LOAD_OP_CLEAR : VK_ATTACHMENT_LOAD_OP_LOAD;
        stencilAttachment.clearValue.depthStencil.stencil = pendingClearStencilVal;
        stencilAttachment.storeOp = dsStore;
    }
    pendingClearColor = false;
    pendingClearDepth = false;
    pendingClearStencil = false;

    VkRenderingInfo info = {VK_STRUCTURE_TYPE_RENDERING_INFO};
    info.renderArea.extent.width = color->width;
    info.renderArea.extent.height = color->height;
    info.layerCount = 1;
    info.colorAttachmentCount = 1;
    info.pColorAttachments = &colorAttachment;
    info.pDepthAttachment = depth ? &depthAttachment : NULL;
    info.pStencilAttachment = depth ? &stencilAttachment : NULL;
    vkCmdBeginRendering(cmd, &info);""",
    ),
    (
        "SubmitAndWait ResetDescriptorPools and descCache",
        "    RunDeletes(frame);\n    BeginCommandBuffer(frame);",
        "    RunDeletes(frame);\n"
        "    for (size_t i = 0; i < frame.descPools.size(); i++)\n"
        "        Check(vkResetDescriptorPool(device, frame.descPools[i], 0), \"vkResetDescriptorPool\");\n"
        "    frame.descPoolIndex = 0;\n"
        "    frame.descCache.clear();\n"
        "    boundDescSet = VK_NULL_HANDLE;\n"
        "    boundDynOffset = ~0u;\n"
        "    BeginCommandBuffer(frame);",
    ),
    (
        "Make VK_KHR_push_descriptor optional in device selection",
        """        else if (!HasDeviceExtension(devices[i], VK_KHR_SWAPCHAIN_EXTENSION_NAME))
            snprintf(why, sizeof(why), "no %s", VK_KHR_SWAPCHAIN_EXTENSION_NAME);
        else if (!HasDeviceExtension(devices[i], VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME))
            snprintf(why, sizeof(why), "no %s", VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME);
        else""",
        """        else if (!HasDeviceExtension(devices[i], VK_KHR_SWAPCHAIN_EXTENSION_NAME))
            snprintf(why, sizeof(why), "no %s", VK_KHR_SWAPCHAIN_EXTENSION_NAME);
        else""",
    ),
    (
        "Only enable VK_KHR_push_descriptor if supported",
        """    const char *deviceExtensions[8] = {VK_KHR_SWAPCHAIN_EXTENSION_NAME, VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME};
    unsigned numDeviceExtensions = 2;""",
        """    const bool hasPushDescriptor = HasDeviceExtension(physicalDevice, VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME);
    const char *deviceExtensions[8] = {VK_KHR_SWAPCHAIN_EXTENSION_NAME};
    unsigned numDeviceExtensions = 1;
    if (hasPushDescriptor)
        deviceExtensions[numDeviceExtensions++] = VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME;""",
    ),
    (
        "Only query vkCmdPushDescriptorSetKHR if enabled",
        '    cmdPushDescriptorSet = (PFN_vkCmdPushDescriptorSetKHR)vkGetDeviceProcAddr(device, "vkCmdPushDescriptorSetKHR");',
        '    cmdPushDescriptorSet = hasPushDescriptor\n'
        '        ? (PFN_vkCmdPushDescriptorSetKHR)vkGetDeviceProcAddr(device, "vkCmdPushDescriptorSetKHR")\n'
        '        : NULL;\n'
        '    if (!cmdPushDescriptorSet)\n'
        '        fprintf(stderr, "renderer: Vulkan using cached UNIFORM_BUFFER_DYNAMIC descriptor pools (no VK_KHR_push_descriptor)\\n");',
    ),
    (
        "Chunk 2.1: Use UNIFORM_BUFFER_DYNAMIC for binding 0 when using descriptor pools",
        "        bindings[i].descriptorType = i ? VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER : VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER;",
        "        bindings[i].descriptorType = i ? VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER\n"
        "                                       : (cmdPushDescriptorSet ? VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER\n"
        "                                                               : VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER_DYNAMIC);",
    ),
    (
        "Conditional PUSH_DESCRIPTOR_BIT_KHR on setLayout",
        "    setInfo.flags = VK_DESCRIPTOR_SET_LAYOUT_CREATE_PUSH_DESCRIPTOR_BIT_KHR;",
        "    setInfo.flags = cmdPushDescriptorSet ? VK_DESCRIPTOR_SET_LAYOUT_CREATE_PUSH_DESCRIPTOR_BIT_KHR : 0;",
    ),
    (
        "Init frame.descPoolIndex = 0",
        "        frames[i].chunk = 0;\n        frames[i].used = 0;\n        frames[i].submitted = false;",
        "        frames[i].chunk = 0;\n        frames[i].used = 0;\n        frames[i].descPoolIndex = 0;\n        frames[i].submitted = false;",
    ),
    (
        "Chunk 1.2: Shrink RQMaxBones from 128 to 64 (matches CLOTHES_MAX_BONES, 2x smaller skinned UBO)",
        "    RQMaxBones = 128;",
        "    RQMaxBones = 64;",
    ),
])

# Chunk 1.2b: Keep spirv-sources.cpp RQMaxBones in sync for vk_spirv_table.cpp regeneration
patch_file("port/windows/tools/spirv-sources.cpp", [
    (
        "Chunk 1.2: Shrink RQMaxBones in spirv-sources.cpp to 64",
        "int RQMaxBones = 128;",
        "int RQMaxBones = 64;",
    ),
])

# Chunk 3.1: Preserve FP16 (mediump / RelaxedPrecision) in Vulkan fragment shaders
# (keep ALL vertex shader math, UVs, reflection vectors, depth, and fog depth at highp FP32)
patch_file("port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKGLSL.cpp", [
    (
        "Chunk 3.1: Bump SPIR-V cache version for FP16 fragment shaders",
        'const char kCacheVersion[] = "rq-vulkan-1 vulkan1.3";',
        'const char kCacheVersion[] = "rq-vulkan-2-fp16 vulkan1.3";',
    ),
    (
        "Chunk 3.1: Emit precision mediump float in fragment shaders only",
        "    std::string vertexSource = common, pixelSource = common;",
        "    std::string vertexSource = common;\n"
        "    std::string pixelSource = \"#version 450\\nprecision mediump float;\\n\";\n"
        "    if (!out.uniforms.empty())\n"
        "        pixelSource += \"layout(std140, set = 0, binding = 0) uniform RQUniforms\\n{\\n\" + block + \"};\\n\";\n"
        "    pixelSource += samplers;",
    ),
    (
        "Chunk 3.1: Keep UV/fog/depth varyings highp, colors mediump in fragment shaders",
        """        char line[160];
        snprintf(line, sizeof(line), "layout(location = %d) in %s %s;\\n", location, d.type.c_str(), d.name.c_str());
        pixelSource += line;
    }
    pixelSource += "layout(location = 0) out vec4 out_FragColor;\\n";""",
        """        bool keepHighp = (d.name == "Out_Tex0" || d.name == "Out_Tex1" || d.name == "Out_PCEnv" ||
                          d.name == "Out_Refl" || d.name == "Out_FogAmt" || d.name == "Out_Z");
        char line[160];
        snprintf(line, sizeof(line), "layout(location = %d) in %s %s %s;\\n", location,
                 keepHighp ? "highp" : "mediump", d.type.c_str(), d.name.c_str());
        pixelSource += line;
    }
    pixelSource += "layout(location = 0) out mediump vec4 out_FragColor;\\n";""",
    ),
])

# Chunk 3.2: ARM64 NEON-accelerated RwMatrixMultiply and RwV3dTransformPoints
patch_file("src/RenderWare/src/plcore/bamatrix.c", [
    (
        "Chunk 3.2: Include arm_neon.h on aarch64 in bamatrix.c",
        "#include <math.h>",
        "#include <math.h>\n#if defined(__aarch64__)\n#include <arm_neon.h>\n#endif",
    ),
    (
        "Chunk 3.2: ARM64 NEON MatrixMultiply (aliasing-safe, preserves flags/pad)",
        """static void MatrixMultiply(RwMatrix *dstMat, const RwMatrix *matA, const RwMatrix *matB)
{
    const RwV3d *rowsA[4];""",
        """static void MatrixMultiply(RwMatrix *dstMat, const RwMatrix *matA, const RwMatrix *matB)
{
#if defined(__aarch64__)
    float32x4_t b0 = vld1q_f32(&matB->right.x);
    float32x4_t b1 = vld1q_f32(&matB->up.x);
    float32x4_t b2 = vld1q_f32(&matB->at.x);
    float32x4_t b3 = vld1q_f32(&matB->pos.x);

    float32x4_t a0 = vld1q_f32(&matA->right.x);
    float32x4_t a1 = vld1q_f32(&matA->up.x);
    float32x4_t a2 = vld1q_f32(&matA->at.x);
    float32x4_t a3 = vld1q_f32(&matA->pos.x);

    float32x4_t r0 = vmulq_laneq_f32(b0, a0, 0);
    r0 = vfmaq_laneq_f32(r0, b1, a0, 1);
    r0 = vfmaq_laneq_f32(r0, b2, a0, 2);

    float32x4_t r1 = vmulq_laneq_f32(b0, a1, 0);
    r1 = vfmaq_laneq_f32(r1, b1, a1, 1);
    r1 = vfmaq_laneq_f32(r1, b2, a1, 2);

    float32x4_t r2 = vmulq_laneq_f32(b0, a2, 0);
    r2 = vfmaq_laneq_f32(r2, b1, a2, 1);
    r2 = vfmaq_laneq_f32(r2, b2, a2, 2);

    float32x4_t r3 = vfmaq_laneq_f32(b3, b0, a3, 0);
    r3 = vfmaq_laneq_f32(r3, b1, a3, 1);
    r3 = vfmaq_laneq_f32(r3, b2, a3, 2);

    vst1_f32(&dstMat->right.x, vget_low_f32(r0));
    dstMat->right.z = vgetq_lane_f32(r0, 2);
    vst1_f32(&dstMat->up.x, vget_low_f32(r1));
    dstMat->up.z = vgetq_lane_f32(r1, 2);
    vst1_f32(&dstMat->at.x, vget_low_f32(r2));
    dstMat->at.z = vgetq_lane_f32(r2, 2);
    vst1_f32(&dstMat->pos.x, vget_low_f32(r3));
    dstMat->pos.z = vgetq_lane_f32(r3, 2);
    return;
#else
    const RwV3d *rowsA[4];""",
    ),
    (
        "Chunk 3.2: Close #endif in MatrixMultiply",
        """        *rowsDst[i] = row;
    }
}""",
        """        *rowsDst[i] = row;
    }
#endif
}""",
    ),
])

patch_file("src/RenderWare/src/plcore/bavector.c", [
    (
        "Chunk 3.2: Include arm_neon.h on aarch64 in bavector.c",
        "#include <math.h>",
        "#include <math.h>\n#if defined(__aarch64__)\n#include <arm_neon.h>\n#endif",
    ),
    (
        "Chunk 3.2: ARM64 NEON VectorMultPoints",
        """static RwV3d *VectorMultPoints(RwV3d *pointsOut, const RwV3d *pointsIn, RwInt32 numPoints, const RwMatrix *matrix)
{
    RwV3d *cachedOut = pointsOut;

    while (--numPoints >= 0)""",
        """static RwV3d *VectorMultPoints(RwV3d *pointsOut, const RwV3d *pointsIn, RwInt32 numPoints, const RwMatrix *matrix)
{
    RwV3d *cachedOut = pointsOut;
#if defined(__aarch64__)
    float32x4_t m0 = vld1q_f32(&matrix->right.x);
    float32x4_t m1 = vld1q_f32(&matrix->up.x);
    float32x4_t m2 = vld1q_f32(&matrix->at.x);
    float32x4_t m3 = vld1q_f32(&matrix->pos.x);
    while (--numPoints >= 0)
    {
        float32x4_t r = vfmaq_n_f32(m3, m0, pointsIn->x);
        r = vfmaq_n_f32(r, m1, pointsIn->y);
        r = vfmaq_n_f32(r, m2, pointsIn->z);
        vst1_f32(&pointsOut->x, vget_low_f32(r));
        pointsOut->z = vgetq_lane_f32(r, 2);
        pointsIn++;
        pointsOut++;
    }
    return cachedOut;
#else
    while (--numPoints >= 0)""",
    ),
    (
        "Chunk 3.2: Close #endif in VectorMultPoints",
        """        pointsOut->z =(((imageZ) +((matrix->pos.z))));

        pointsIn++;
        pointsOut++;
    }

    return cachedOut;
}""",
        """        pointsOut->z =(((imageZ) +((matrix->pos.z))));

        pointsIn++;
        pointsOut++;
    }
#endif

    return cachedOut;
}""",
    ),
])

# Chunk 1.3: Cap Vulkan memory pool block size from 64 MiB to 16 MiB (1 GB unified RAM)
patch_file("port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKMemory.cpp", [
    (
        "Chunk 1.3: Cap Vulkan BlockSize to 16 MiB",
        "    VkDeviceSize size = 64 << 20;",
        "    VkDeviceSize size = 16 << 20;",
    ),
])

# Chunk 1.4: POSIX_FADV_RANDOM on .img archives to eliminate wasted SD read-ahead
patch_file("port/linux/platform/cdstream_linux.cpp", [
    (
        "Chunk 1.4: POSIX_FADV_RANDOM on CdStreamOpen",
        """    imageFiles[i] = open(ResolvePath(pFilename).c_str(), O_RDONLY);
    if (imageFiles[i] < 0)
        return 0;""",
        """    imageFiles[i] = open(ResolvePath(pFilename).c_str(), O_RDONLY);
    if (imageFiles[i] < 0)
        return 0;
#if defined(__linux__)
    posix_fadvise(imageFiles[i], 0, 0, POSIX_FADV_RANDOM);
#endif""",
    ),
])

patch_file("port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKState.cpp", [
    (
        "Include unordered_map and unordered_set in RQVKState.cpp",
        "#include <vector>",
        "#include <unordered_map>\n#include <unordered_set>\n#include <vector>",
    ),
    (
        "Chunk 2.1: Replace std::map<std::string, VkPipeline> with POD unordered_map + 1-entry fast cache",
        "VkPipeline boundPipeline;\nstd::map<std::string, VkPipeline> pipelines;",
        """struct PipelineKeyPod
{
    unsigned shaderId;
    uint32_t topology;
    uint32_t colorFormat;
    uint8_t hasDepth;
    uint8_t samples;
    uint8_t blend;
    uint8_t src, dst, srcAlpha, dstAlpha;
    uint8_t colorWriteMask;
    uint32_t formats[VAT_MAX];
    uint32_t strides[VAT_MAX];
    bool operator==(const PipelineKeyPod &o) const { return memcmp(this, &o, sizeof(*this)) == 0; }
};
struct PipelineKeyHash
{
    size_t operator()(const PipelineKeyPod &k) const
    {
        const unsigned char *p = (const unsigned char *)&k;
        uint64_t h = 14695981039346656037ULL;
        size_t i = 0;
        for (; i + 8 <= sizeof(PipelineKeyPod); i += 8) {
            uint64_t v;
            memcpy(&v, p + i, 8);
            h ^= v;
            h *= 1099511628211ULL;
        }
        for (; i < sizeof(PipelineKeyPod); i++) {
            h ^= p[i];
            h *= 1099511628211ULL;
        }
        return (size_t)h;
    }
};
VkPipeline boundPipeline;
std::unordered_map<PipelineKeyPod, VkPipeline, PipelineKeyHash> pipelines;
bool lastPipelineKeyValid = false;
PipelineKeyPod lastPipelineKey;
VkPipeline lastPipelineVal = VK_NULL_HANDLE;""",
    ),
    (
        "Chunk 2.1: POD PipelineKey builder",
        """// the pipelines' map's key: the shader's (its modules', RQVKShader.cpp's id), then the state
std::string PipelineKey(unsigned shaderId, const PipelineState &st)
{
    std::string key;
    key.reserve(64);
    key.append((const char *)&shaderId, sizeof(shaderId));
    key.append((const char *)&st.topology, sizeof(st.topology));
    key.push_back((char)st.hasDepth);
    key.push_back((char)st.samples);
    key.append((const char *)&st.colorFormat, sizeof(st.colorFormat));
    key.push_back((char)st.blend);
    if (st.blend)
    {
        key.push_back((char)st.src);
        key.push_back((char)st.dst);
        key.push_back((char)st.srcAlpha);
        key.push_back((char)st.dstAlpha);
    }
    key.push_back((char)st.colorWriteMask);
    for (int i = 0; i < VAT_MAX; i++)
    {
        key.append((const char *)&st.formats[i], sizeof(st.formats[i]));
        if (st.formats[i] != VK_FORMAT_UNDEFINED)
            key.append((const char *)&st.strides[i], sizeof(st.strides[i]));
    }
    return key;
}""",
        """PipelineKeyPod PipelineKey(unsigned shaderId, const PipelineState &st)
{
    PipelineKeyPod key;
    memset(&key, 0, sizeof(key));
    key.shaderId = shaderId;
    key.topology = (uint32_t)st.topology;
    key.colorFormat = (uint32_t)st.colorFormat;
    key.hasDepth = (uint8_t)st.hasDepth;
    key.samples = (uint8_t)st.samples;
    key.blend = (uint8_t)st.blend;
    if (st.blend)
    {
        key.src = (uint8_t)st.src;
        key.dst = (uint8_t)st.dst;
        key.srcAlpha = (uint8_t)st.srcAlpha;
        key.dstAlpha = (uint8_t)st.dstAlpha;
    }
    key.colorWriteMask = (uint8_t)st.colorWriteMask;
    for (int i = 0; i < VAT_MAX; i++)
    {
        key.formats[i] = (uint32_t)st.formats[i];
        key.strides[i] = (st.formats[i] != VK_FORMAT_UNDEFINED) ? st.strides[i] : 0;
    }
    return key;
}""",
    ),
    (
        "Chunk 2.1: WarmJob/WarmShared/warmQueued use PipelineKeyPod",
        """struct WarmJob
{
    std::string key;""",
        """struct WarmJob
{
    PipelineKeyPod key;""",
    ),
    (
        "Chunk 2.1: warm.made uses PipelineKeyPod",
        "    std::vector<std::pair<std::string, VkPipeline> > made;  // made, for the map",
        "    std::vector<std::pair<PipelineKeyPod, VkPipeline> > made;  // made, for the map",
    ),
    (
        "Chunk 2.1: warmQueued uses unordered_set<PipelineKeyPod>",
        "std::set<std::string> warmQueued;  // the render queue's thread's: the keys queued, never queued twice",
        "std::unordered_set<PipelineKeyPod, PipelineKeyHash> warmQueued;  // the render queue's thread's: the keys queued, never queued twice",
    ),
    (
        "Chunk 2.1: WarmDrain uses PipelineKeyPod",
        "    std::vector<std::pair<std::string, VkPipeline> > made;",
        "    std::vector<std::pair<PipelineKeyPod, VkPipeline> > made;",
    ),
    (
        "Chunk 2.1: InvalidateState resets descriptors and VBO/IBO cache",
        """void InvalidateState()
{
    dynamicDirty = true;
    boundPipeline = VK_NULL_HANDLE;
}""",
        """void InvalidateState()
{
    dynamicDirty = true;
    boundPipeline = VK_NULL_HANDLE;
    InvalidateDescriptors();
    InvalidateBuffers();
}""",
    ),
    (
        "Chunk 2.1: Fast 1-entry + POD unordered_map lookup in PrepareDraw",
        """    std::string key = PipelineKey(shader->id, st);
    std::map<std::string, VkPipeline>::iterator found = pipelines.find(key);
    if (found == pipelines.end())
    {
        // the warm-up thread's, if it has made it; else made here, and noted in the list for the next start
        WarmDrain();
        found = pipelines.find(key);
    }
    if (found == pipelines.end())
    {
        unsigned long long start = RQ_Nanoseconds();
        VkPipeline made = MakePipeline(shader->vertexModule, shader->pixelModule, shader->id, st);
        CachePipelineMade();
        stats.pipelines++;
        stats.pipelineNs += RQ_Nanoseconds() - start;
        found = pipelines.insert(std::make_pair(key, made)).first;
        CacheNotePipeline(EntryText(shader, st));
    }
    VkPipeline pipeline = found->second;""",
        """    PipelineKeyPod key = PipelineKey(shader->id, st);
    VkPipeline pipeline = VK_NULL_HANDLE;
    if (lastPipelineKeyValid && key == lastPipelineKey)
    {
        pipeline = lastPipelineVal;
    }
    else
    {
        auto found = pipelines.find(key);
        if (found == pipelines.end())
        {
            // the warm-up thread's, if it has made it; else made here, and noted in the list for the next start
            WarmDrain();
            found = pipelines.find(key);
        }
        if (found == pipelines.end())
        {
            unsigned long long start = RQ_Nanoseconds();
            VkPipeline made = MakePipeline(shader->vertexModule, shader->pixelModule, shader->id, st);
            CachePipelineMade();
            stats.pipelines++;
            stats.pipelineNs += RQ_Nanoseconds() - start;
            found = pipelines.insert(std::make_pair(key, made)).first;
            CacheNotePipeline(EntryText(shader, st));
        }
        pipeline = found->second;
        lastPipelineKey = key;
        lastPipelineVal = pipeline;
        lastPipelineKeyValid = true;
    }""",
    ),
    (
        "Chunk 2.1: Use BindDrawDescriptors with UNIFORM_BUFFER_DYNAMIC cache",
        """    // the shader's uniforms (copied into the frame's ring when they've changed) and its textures
    VkDescriptorBufferInfo uniforms = {};
    VkDescriptorImageInfo images[3];
    VkWriteDescriptorSet writes[4];
    uint32_t numWrites = 0;
    if (!shader->block.empty())
    {
        if (shader->blockDirty || shader->blockFrame != vkFrameSerial)
        {
            VKSlice slice = Allocate(shader->block.size(), properties.limits.minUniformBufferOffsetAlignment);
            memcpy(slice.mapped, Data(shader->block), shader->block.size());
            shader->blockBuffer = slice.buffer;
            shader->blockOffset = slice.offset;
            shader->blockFrame = vkFrameSerial;
            shader->blockDirty = false;
        }
        uniforms.buffer = shader->blockBuffer;
        uniforms.offset = shader->blockOffset;
        uniforms.range = shader->block.size();
        VkWriteDescriptorSet write = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
        write.dstBinding = 0;
        write.descriptorCount = 1;
        write.descriptorType = VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER;
        write.pBufferInfo = &uniforms;
        writes[numWrites++] = write;
    }
    for (unsigned slot = 0; slot < 3; slot++)
    {
        if (!(shader->samplerMask & (1u << slot)))
            continue;
        TextureDescriptor(slot, images[slot]);
        VkWriteDescriptorSet write = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
        write.dstBinding = 1 + slot;
        write.descriptorCount = 1;
        write.descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;
        write.pImageInfo = &images[slot];
        writes[numWrites++] = write;
    }
    if (numWrites)
        cmdPushDescriptorSet(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, pipelineLayout, 0, numWrites, writes);""",
        """    // the shader's uniforms (copied into the frame's ring when they've changed) and its textures
    VkBuffer uboBuffer = VK_NULL_HANDLE;
    VkDeviceSize uboOffset = 0;
    VkDeviceSize uboRange = 0;
    if (!shader->block.empty())
    {
        if (shader->blockDirty || shader->blockFrame != vkFrameSerial)
        {
            VKSlice slice = Allocate(shader->block.size(), properties.limits.minUniformBufferOffsetAlignment);
            memcpy(slice.mapped, Data(shader->block), shader->block.size());
            shader->blockBuffer = slice.buffer;
            shader->blockOffset = slice.offset;
            shader->blockFrame = vkFrameSerial;
            shader->blockDirty = false;
        }
        uboBuffer = shader->blockBuffer;
        uboOffset = shader->blockOffset;
        uboRange = shader->block.size();
    }
    VkDescriptorImageInfo images[3] = {};
    for (unsigned slot = 0; slot < 3; slot++)
    {
        if (shader->samplerMask & (1u << slot))
            TextureDescriptor(slot, images[slot]);
    }
    BindDrawDescriptors(cmd, uboBuffer, uboOffset, uboRange, shader->samplerMask, images);""",
    ),
])

# Chunk 2.1c: Cache bound VBOs and IBO in RQVKBuffer.cpp
patch_file("port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKBuffer.cpp", [
    (
        "Chunk 2.1c: Add VBO/IBO bind cache state",
        "unsigned cpuCopySerial = ~0u, cpuCopyFrame = ~0u;\nVKSlice cpuCopy;",
        "unsigned cpuCopySerial = ~0u, cpuCopyFrame = ~0u;\n"
        "VKSlice cpuCopy;\n"
        "VkBuffer boundVB[VAT_MAX];\n"
        "VkDeviceSize boundVBOffset[VAT_MAX];\n"
        "VkBuffer boundIB = VK_NULL_HANDLE;\n"
        "VkDeviceSize boundIBOffset = ~0ULL;",
    ),
    (
        "Chunk 2.1c: Skip redundant vkCmdBindVertexBuffers",
        """    for (unsigned i = 0; i < VAT_MAX; i++)
    {
        if (buffers[i])
            vkCmdBindVertexBuffers(cmd, i, 1, &buffers[i], &offsets[i]);
    }""",
        """    for (unsigned i = 0; i < VAT_MAX; i++)
    {
        if (buffers[i] && (buffers[i] != boundVB[i] || offsets[i] != boundVBOffset[i]))
        {
            vkCmdBindVertexBuffers(cmd, i, 1, &buffers[i], &offsets[i]);
            boundVB[i] = buffers[i];
            boundVBOffset[i] = offsets[i];
        }
    }""",
    ),
    (
        "Chunk 2.1c: Define vk::InvalidateBuffers",
        "RQVertexBuffer *RQVertexBuffer::RQ_BACKEND_MEMBER(Create)",
        """void vk::InvalidateBuffers()
{
    for (unsigned i = 0; i < VAT_MAX; i++)
    {
        boundVB[i] = VK_NULL_HANDLE;
        boundVBOffset[i] = ~0ULL;
    }
    boundIB = VK_NULL_HANDLE;
    boundIBOffset = ~0ULL;
}

RQVertexBuffer *RQVertexBuffer::RQ_BACKEND_MEMBER(Create)""",
    ),
    (
        "Chunk 2.1c: Skip redundant vkCmdBindIndexBuffer",
        "    vkCmdBindIndexBuffer(cmd, indexBuffer, indexOffset & ~(VkDeviceSize)1, VK_INDEX_TYPE_UINT16);",
        "    VkDeviceSize alignedIdxOff = indexOffset & ~(VkDeviceSize)1;\n"
        "    if (indexBuffer != boundIB || alignedIdxOff != boundIBOffset)\n"
        "    {\n"
        "        vkCmdBindIndexBuffer(cmd, indexBuffer, alignedIdxOff, VK_INDEX_TYPE_UINT16);\n"
        "        boundIB = indexBuffer;\n"
        "        boundIBOffset = alignedIdxOff;\n"
        "    }",
    ),
])

patch_file("port/linux/platform/render_check_vulkan.cpp", [
    (
        "Remove push descriptor check in render_check_vulkan",
        """            if (physical || (wanted && (uint32_t)atoi(wanted) != i) || candidate.apiVersion < VK_API_VERSION_1_3 ||
                !HasExtension(devices[i], VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME))""",
        """            if (physical || (wanted && (uint32_t)atoi(wanted) != i) || candidate.apiVersion < VK_API_VERSION_1_3)""",
    ),
    (
        "Only require swapchain in render_check_vulkan",
        """        const char *deviceExtensions[] = {VK_KHR_SWAPCHAIN_EXTENSION_NAME, VK_KHR_PUSH_DESCRIPTOR_EXTENSION_NAME};
        VkDeviceCreateInfo deviceInfo = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
        deviceInfo.pNext = &features13;
        deviceInfo.queueCreateInfoCount = 1;
        deviceInfo.pQueueCreateInfos = &queueInfo;
        deviceInfo.enabledExtensionCount = 2;""",
        """        const char *deviceExtensions[] = {VK_KHR_SWAPCHAIN_EXTENSION_NAME};
        VkDeviceCreateInfo deviceInfo = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
        deviceInfo.pNext = &features13;
        deviceInfo.queueCreateInfoCount = 1;
        deviceInfo.pQueueCreateInfos = &queueInfo;
        deviceInfo.enabledExtensionCount = 1;""",
    ),
])

# S32. RQVKTexture.cpp: 16-bit Vulkan DXT decompression (R5G6B5 / R5G5B5A1 / R4G4B4A4)
patch_file("port/linux/renderer/RWMBR/SDK/rq/vulkan/RQVKTexture.cpp", [
    (
        "Declare ConvertDXTToRaw16",
        "void *ConvertDXTToRaw8888(const void *src, RQTextureFormat format, unsigned int w, unsigned int h);",
        "void *ConvertDXTToRaw8888(const void *src, RQTextureFormat format, unsigned int w, unsigned int h);\n"
        "void *ConvertDXTToRaw16(const void *src, RQTextureFormat format, unsigned int w, unsigned int h);",
    ),
    (
        "Add CONVERT_DXT16 enum",
        "    CONVERT_DXT,",
        "    CONVERT_DXT,\n    CONVERT_DXT16,",
    ),
    (
        "Prefer 16-bit Vulkan formats for DXT when BC1-3 unavailable",
        """        VkFormat f = bc[format - TF_DXT1];
        if (vk::features.textureCompressionBC && Samples(f))
            return f;
        conversion = CONVERT_DXT;
        return VK_FORMAT_R8G8B8A8_UNORM;""",
        """        VkFormat f = bc[format - TF_DXT1];
        if (vk::features.textureCompressionBC && Samples(f))
            return f;
        static const VkFormat raw16[4] = {
            VK_FORMAT_R5G6B5_UNORM_PACK16,
            VK_FORMAT_R5G5B5A1_UNORM_PACK16,
            VK_FORMAT_R4G4B4A4_UNORM_PACK16,
            VK_FORMAT_R4G4B4A4_UNORM_PACK16
        };
        VkFormat f16 = raw16[format - TF_DXT1];
        if (Samples(f16))
        {
            conversion = CONVERT_DXT16;
            return f16;
        }
        conversion = CONVERT_DXT;
        return VK_FORMAT_R8G8B8A8_UNORM;""",
    ),
    (
        "Handle CONVERT_DXT16 in ConvertMip",
        """    case CONVERT_DXT:
    {
        bytes = (VkDeviceSize)width * height * 4;
        slice = vk::Allocate(bytes, 16);
        void *raw = ConvertDXTToRaw8888(data, tex->GetFormat(), width, height);
        if (raw)
        {
            memcpy(slice.mapped, raw, bytes);
            free(raw);
        }
        else
            memset(slice.mapped, 0, bytes);
        return slice;
    }""",
        """    case CONVERT_DXT:
    {
        bytes = (VkDeviceSize)width * height * 4;
        slice = vk::Allocate(bytes, 16);
        void *raw = ConvertDXTToRaw8888(data, tex->GetFormat(), width, height);
        if (raw)
        {
            memcpy(slice.mapped, raw, bytes);
            free(raw);
        }
        else
            memset(slice.mapped, 0, bytes);
        return slice;
    }
    case CONVERT_DXT16:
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
    }""",
    ),
    (
        "Clamp convertWidth/convertHeight for CONVERT_DXT16",
        "    if (tex->conversion == CONVERT_DXT)",
        "    if (tex->conversion == CONVERT_DXT || tex->conversion == CONVERT_DXT16)",
    ),
    (
        "Chunk 2.2: Fold full-target un-scissored rqTargetClear into TBDR LOAD_OP_CLEAR",
        """    VkClearRect rect = {{{x0, y0}, {(uint32_t)(x1 - x0), (uint32_t)(y1 - y0)}}, 0, 1};
    vk::BeginRendering();
    vkCmdClearAttachments(vk::Cmd(), count, attachments, 1, &rect);""",
        """    if (!vk::IsRendering() && x0 == 0 && y0 == 0 && x1 == (int)width && y1 == (int)height)
    {
        vk::DeferFullClear((flags & CC_Color) != 0, clearColor->arr,
                           (depthAspects & VK_IMAGE_ASPECT_DEPTH_BIT) != 0, clearDepth,
                           (depthAspects & VK_IMAGE_ASPECT_STENCIL_BIT) != 0, (uint32_t)stencil);
        return;
    }
    VkClearRect rect = {{{x0, y0}, {(uint32_t)(x1 - x0), (uint32_t)(y1 - y0)}}, 0, 1};
    vk::BeginRendering();
    vkCmdClearAttachments(vk::Cmd(), count, attachments, 1, &rect);""",
    ),
])


# ==============================================================================
# 3. G350 Performance & Handheld Tuning
# ==============================================================================

# 3a. RenderQueue.h & RenderQueue.cpp: 4 MB buffer + lock-free SPSC
patch_file("port/linux/renderer/RWMBR/SDK/rq/RenderQueue.h", [
    (
        "Lock-free SPSC ApplyQueued",
        """    void ApplyQueued()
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
    }""",
        """    void ApplyQueued()
    {
        // Lock-free SPSC publish: SEQ_CST preserves Dekker ordering with PortRenderQueueWake()/Sleep()
        __atomic_store_n(&mainPointer, mainWorkPointer, __ATOMIC_SEQ_CST);

        if (!multiThread)
            Process();
        else
            PortRenderQueueWake();  // PC: Android's thread polls (#4654)

        if (mainPointer + 1024 > queueEnd)
            Flush();
    }""",
    ),
])

patch_file("port/linux/renderer/RWMBR/SDK/rq/RenderQueue.cpp", [
    (
        "4 MB RenderQueue buffer",
        "    queueStart = (char *)malloc(IsLowSpecDevice() ? 0x80000 : 0x100000);\n"
        "    queueEnd = queueStart + (IsLowSpecDevice() ? 0x80000 : 0x100000);",
        "    queueStart = (char *)malloc(0x400000);\n"
        "    queueEnd = queueStart + 0x400000;",
    ),
    (
        "Lock-free batched Process()",
        """bool RenderQueue::Process()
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
}""",
        """bool RenderQueue::Process()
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
}""",
    ),
])

# 3b. rwmbr_gl.cpp: GTASA_PORT_NO_GAMMA=1, glInvalidateFramebuffer, skip redundant FBO 0 glClear
patch_file("port/linux/renderer/glue/rwmbr_gl.cpp", [
    (
        "Declare invalidateFramebuffer",
        "BlitFramebufferFunc blitFramebuffer;\nbool checkedBlit;",
        "BlitFramebufferFunc blitFramebuffer;\n"
        "typedef void(GL_APIENTRY *InvalidateFramebufferFunc)(GLenum, GLsizei, const GLenum *);\n"
        "InvalidateFramebufferFunc invalidateFramebuffer;\n"
        "bool checkedBlit;",
    ),
    (
        "Load glInvalidateFramebuffer",
        '        if (version && strncmp(version, "OpenGL ES 2", 11) != 0)\n'
        '            blitFramebuffer = (BlitFramebufferFunc)PortWindowGLGetProcAddress("glBlitFramebuffer");',
        '        if (version && strncmp(version, "OpenGL ES 2", 11) != 0) {\n'
        '            blitFramebuffer = (BlitFramebufferFunc)PortWindowGLGetProcAddress("glBlitFramebuffer");\n'
        '            invalidateFramebuffer = (InvalidateFramebufferFunc)PortWindowGLGetProcAddress("glInvalidateFramebuffer");\n'
        '        }',
    ),
    (
        "GTASA_PORT_NO_GAMMA fast-path",
        "bool BlitThroughRamp(GLuint source, int x, int y, int width, int height, GLenum filter)\n{\n",
        "bool BlitThroughRamp(GLuint source, int x, int y, int width, int height, GLenum filter)\n{\n"
        "    static int noGamma = -1;\n"
        "    if (noGamma < 0) {\n"
        '        const char *v = getenv("GTASA_PORT_NO_GAMMA");\n'
        "        noGamma = (v && v[0] && v[0] != '0') ? 1 : 0;\n"
        "    }\n"
        "    if (noGamma)\n"
        "        return false;\n",
    ),
    (
        "Mali-G31 glInvalidateFramebuffer before resolve/blit",
        "    // what the swap reads: the back buffer, resolved first if it's multisampled\n    GLuint source = ReadableBackBuffer();",
        "    // Mali-G31 TBDR: discard depth/stencil tiles BEFORE flushing backFramebuffer via resolve/blit\n"
        "    if (backFramebuffer && invalidateFramebuffer) {\n"
        "        static const GLenum discards[2] = { 0x8D00 /* GL_DEPTH_ATTACHMENT */, 0x8D20 /* GL_STENCIL_ATTACHMENT */ };\n"
        "        glBindFramebuffer(GL_FRAMEBUFFER, backFramebuffer);\n"
        "        invalidateFramebuffer(GL_FRAMEBUFFER, 2, discards);\n"
        "    }\n"
        "    // what the swap reads: the back buffer, resolved first if it's multisampled\n"
        "    GLuint source = ReadableBackBuffer();",
    ),
    (
        "Skip redundant fullscreen glClear on FBO 0",
        """        glBindFramebuffer(GL_FRAMEBUFFER, 0);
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
        int x = (windowWidth - width) / 2, y = (windowHeight - height) / 2;""",
        """        // the largest rectangle of the back buffer's aspect, centred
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
        }""",
    ),
])

# 3b2. rwmbr_os.cpp: support 24-bit .bmp output in PortRendererWriteScreenshot (opens natively on Windows/macOS/Linux)
patch_file("port/linux/renderer/glue/rwmbr_os.cpp", [
    (
        "Support .bmp in PortRendererWriteScreenshot",
        """    if (file) {
        fprintf(file, "P6\\n%d %d\\n255\\n", width, height);
        for (int y = height - 1; y >= 0; y--)
            for (int x = 0; x < width; x++)
                fwrite(pixels + ((size_t)y * width + x) * 4, 1, 3, file);
        fclose(file);
        fprintf(stderr, "renderer: frame %d's %s written to %s\\n", frame, what, path);
    }""",
        """    if (file) {
        size_t nlen = strlen(path);
        if (nlen >= 4 && !strcmp(path + nlen - 4, ".bmp")) {
            int rowStride = (width * 3 + 3) & ~3;
            unsigned int imgSize = (unsigned int)(rowStride * height);
            unsigned int fileSize = 54u + imgSize;
            unsigned char hdr[54] = {
                'B','M',
                (unsigned char)(fileSize), (unsigned char)(fileSize >> 8),
                (unsigned char)(fileSize >> 16), (unsigned char)(fileSize >> 24),
                0,0, 0,0, 54,0,0,0,
                40,0,0,0,
                (unsigned char)(width), (unsigned char)(width >> 8),
                (unsigned char)(width >> 16), (unsigned char)(width >> 24),
                (unsigned char)(height), (unsigned char)(height >> 8),
                (unsigned char)(height >> 16), (unsigned char)(height >> 24),
                1,0, 24,0, 0,0,0,0,
                (unsigned char)(imgSize), (unsigned char)(imgSize >> 8),
                (unsigned char)(imgSize >> 16), (unsigned char)(imgSize >> 24),
                0x13,0x0B,0,0, 0x13,0x0B,0,0, 0,0,0,0, 0,0,0,0
            };
            fwrite(hdr, 1, 54, file);
            unsigned char pad[3] = {0, 0, 0};
            int padBytes = rowStride - width * 3;
            for (int y = 0; y < height; y++) {
                const unsigned char *row = pixels + (size_t)y * width * 4;
                for (int x = 0; x < width; x++) {
                    unsigned char bgr[3] = { row[x * 4 + 2], row[x * 4 + 1], row[x * 4 + 0] };
                    fwrite(bgr, 1, 3, file);
                }
                if (padBytes)
                    fwrite(pad, 1, padBytes, file);
            }
        } else {
            fprintf(file, "P6\\n%d %d\\n255\\n", width, height);
            for (int y = height - 1; y >= 0; y--)
                for (int x = 0; x < width; x++)
                    fwrite(pixels + ((size_t)y * width + x) * 4, 1, 3, file);
        }
        fclose(file);
        fprintf(stderr, "renderer: frame %d's %s written to %s\\n", frame, what, path);
    }""",
    ),
])

# 3c. osw_linux.cpp: allow 480x360 & 512x384 + default Joypad & Vibration ON
patch_file("port/linux/platform/osw_linux.cpp", [
    (
        "Allow 480x360 & 512x384 video modes",
        "if ((vm.flags & rwVIDEOMODEEXCLUSIVE) && vm.width >= 640 && vm.height >= 480)",
        "if ((vm.flags & rwVIDEOMODEEXCLUSIVE) && vm.width >= 480 && vm.height >= 360)",
    ),
    (
        "Default Joypad & Vibration ON on first boot",
        "    FrontEndMenuManager.LoadSettings();",
        '    FrontEndMenuManager.LoadSettings();\n'
        '    int joyInit = 0;\n'
        '    if (!PortSettingsGetInt("GTA:San Andreas", "JoypadInit", &joyInit) || !joyInit) {\n'
        '        FrontEndMenuManager.m_ControlMethod = 1;\n'
        '        FrontEndMenuManager.m_PrefsUseVibration = 1;\n'
        '        PortSettingsSetInt("GTA:San Andreas", "JoypadInit", 1);\n'
        '    }',
    ),
])

# 3d. window_sdl2.cpp: SDL 2.0.20 virtual joy guard, 480x360/512x384 modes, SDL_INIT_HAPTIC, Start=ESC & Quit combos
win_path = "port/linux/platform/window_sdl2.cpp"
win_s = '#include <sys/stat.h>\n#include <time.h>\n#include "FrontEnd/Frontend.h"\n#include "FrontEnd/Menus.h"\n' + open(win_path, encoding="utf-8").read()
open(win_path, "w", encoding="utf-8", newline="\n").write(win_s)

patch_file(win_path, [
    (
        "Guard AttachTestJoystick for SDL < 2.24",
        "void AttachTestJoystick(const char *typeName)\n{",
        "void AttachTestJoystick(const char *typeName)\n{\n#ifdef SDL_VIRTUAL_JOYSTICK_DESC_VERSION",
    ),
    (
        "End guard AttachTestJoystick",
        '        fprintf(stderr, "test pad: attached a virtual joystick of type %s\\n", typeName);\n}',
        '        fprintf(stderr, "test pad: attached a virtual joystick of type %s\\n", typeName);\n#endif\n}',
    ),
    (
        "Guard AttachTestPad for SDL < 2.24",
        "void AttachTestPad()\n{",
        "void AttachTestPad()\n{\n#ifdef SDL_VIRTUAL_JOYSTICK_DESC_VERSION",
    ),
    (
        "End guard AttachTestPad",
        '        fprintf(stderr, "test pad: %s\\n", SDL_GetError());\n}',
        '        fprintf(stderr, "test pad: %s\\n", SDL_GetError());\n#endif\n}',
    ),
    (
        "Add 480x360 and 512x384 modes",
        "    {640, 480},   {800, 600},",
        "    {480, 360},   {512, 384},   {640, 480},   {800, 600},",
    ),
    (
        "Lower AddVideoMode floor to 480x360",
        "    if (width < 640 || height < 480 || count >= maxModes)",
        "    if (width < 480 || height < 360 || count >= maxModes)",
    ),
    (
        "Enable SDL_INIT_HAPTIC",
        "SDL_InitSubSystem(SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER)",
        "SDL_InitSubSystem(SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER | SDL_INIT_HAPTIC)",
    ),
    (
        "SDL 2.0.20 fallback for SDL_GetWindowSizeInPixels",
        "    if (window && plainWindow)\n        SDL_GetWindowSizeInPixels(window, width, height);",
        "    if (window && plainWindow)\n#if SDL_VERSION_ATLEAST(2, 26, 0)\n        SDL_GetWindowSizeInPixels(window, width, height);\n#else\n        SDL_GetWindowSize(window, width, height);\n#endif",
    ),
    (
        "Handheld Start=ESC, Select+Start / FN+X quit, FN+R1 screenshot, menu nav",
        "        case SDL_KEYDOWN:",
        """        case SDL_CONTROLLERBUTTONDOWN:
        case SDL_CONTROLLERBUTTONUP: {
            static Uint32 g350LastStartTick = 0;
            static Uint32 g350LastShotTick = 0;
            static int g350ShotSeq = 0;
            bool down = sdl.type == SDL_CONTROLLERBUTTONDOWN;
            SDL_GameController *c = SDL_GameControllerFromInstanceID(sdl.cbutton.which);
            if (down && c) {
                bool sel = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_BACK) != 0;
                bool sta = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_START) != 0;
                bool fn  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_GUIDE) != 0;
                bool bx  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_X) != 0;
                bool r1  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_RIGHTSHOULDER) != 0;
                if ((sel && sta) || (fn && bx)) {
                    event->type = PORT_EVENT_QUIT;
                    return true;
                }
                if (fn && r1) {
                    Uint32 now = SDL_GetTicks();
                    if (now - g350LastShotTick >= 400) {
                        g350LastShotTick = now;
                        struct stat st;
                        const char *dir = (stat("/roms/ports/gtasa", &st) == 0)
                            ? "/roms/ports/gtasa/screenshots" : "screenshots";
                        mkdir(dir, 0755);
                        time_t t = time(NULL);
                        struct tm *tmv = localtime(&t);
                        char shotPath[512];
                        if (tmv)
                            snprintf(shotPath, sizeof(shotPath), "%s/shot_%04d%02d%02d_%02d%02d%02d_%02d.bmp",
                                     dir, tmv->tm_year + 1900, tmv->tm_mon + 1, tmv->tm_mday,
                                     tmv->tm_hour, tmv->tm_min, tmv->tm_sec, (++g350ShotSeq) % 100);
                        else
                            snprintf(shotPath, sizeof(shotPath), "%s/shot_%04d.bmp", dir, ++g350ShotSeq);
                        RequestScreenshot(shotPath);
                        SDL_GameControllerRumble(c, 35000, 35000, 50);
                        fprintf(stderr, "screenshot: queued %s\\n", shotPath);
                    }
                    break;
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
            } else if (FrontEndMenuManager.m_field5c && FrontEndMenuManager.GetCurrentScreen() != SCR_MAP) {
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
        case SDL_KEYDOWN:""",
    ),
])

# 3e. pads_sdl2.cpp: optional controls.ini override (keeps sa_modern native PS2 layout as default)
pads_path = "port/linux/platform/pads_sdl2.cpp"
pads_s = '#include "Core/player.h"\n' + open(pads_path, encoding="utf-8").read()
open(pads_path, "w", encoding="utf-8", newline="\n").write(pads_s)

controls_ini_helpers = """const int TRIGGER_PRESSED = 32767 * 3 / 10;

enum G350Btn {
    GB_NONE = 0, GB_A, GB_B, GB_X, GB_Y,
    GB_L1, GB_R1, GB_L2, GB_R2, GB_L3, GB_R3,
    GB_SELECT, GB_START, GB_FN,
    GB_UP, GB_DOWN, GB_LEFT, GB_RIGHT
};

struct G350Layout {
    G350Btn foot[16];
    G350Btn veh[16];
    bool checked;
    bool hasFile;
};

G350Layout g350Layout;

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
    if (g350Layout.checked) return;
    g350Layout.checked = true;
    FILE *f = fopen("controls.ini", "r");
    if (!f) f = fopen("../controls.ini", "r");
    if (!f) return;
    g350Layout.hasFile = true;
    memset(g350Layout.foot, 0, sizeof(g350Layout.foot));
    memset(g350Layout.veh, 0, sizeof(g350Layout.veh));
    g350Layout.foot[0]  = GB_B;      g350Layout.foot[1]  = GB_A;
    g350Layout.foot[2]  = GB_X;      g350Layout.foot[3]  = GB_Y;
    g350Layout.foot[4]  = GB_L2;     g350Layout.foot[5]  = GB_R2;
    g350Layout.foot[6]  = GB_L1;     g350Layout.foot[7]  = GB_R1;
    g350Layout.foot[8]  = GB_SELECT; g350Layout.foot[9]  = GB_L3;
    g350Layout.foot[10] = GB_R3;     g350Layout.foot[12] = GB_UP;
    g350Layout.foot[13] = GB_RIGHT;  g350Layout.foot[14] = GB_DOWN;
    g350Layout.foot[15] = GB_LEFT;
    g350Layout.veh[0]   = GB_B;      g350Layout.veh[1]   = GB_A;
    g350Layout.veh[2]   = GB_X;      g350Layout.veh[3]   = GB_Y;
    g350Layout.veh[4]   = GB_L2;     g350Layout.veh[5]   = GB_R2;
    g350Layout.veh[6]   = GB_L1;     g350Layout.veh[7]   = GB_R1;
    g350Layout.veh[8]   = GB_SELECT; g350Layout.veh[9]   = GB_L3;
    g350Layout.veh[10]  = GB_R3;     g350Layout.veh[12]  = GB_UP;
    g350Layout.veh[14]  = GB_DOWN;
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

patch_file(pads_path, [
    ("Insert controls.ini helpers in pads_sdl2.cpp", "const int TRIGGER_PRESSED = 32767 * 3 / 10;", controls_ini_helpers),
    (
        "Use controls.ini override in PortPadGetState",
        """        for (int i = 0; i < NUM_CONTROLLER_BUTTONS; i++)
            if (controllerButtons[i] != SDL_CONTROLLER_BUTTON_INVALID &&
                SDL_GameControllerGetButton(c, controllerButtons[i]))
                state->buttons[i] = 0x80;
        if (SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERLEFT) > TRIGGER_PRESSED)
            state->buttons[4] = 0x80;
        if (SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERRIGHT) > TRIGGER_PRESSED)
            state->buttons[5] = 0x80;
        return true;""",
        """        LoadG350Controls();
        if (g350Layout.hasFile) {
            const G350Btn *map = (FindPlayerVehicle() != NULL) ? g350Layout.veh : g350Layout.foot;
            for (int i = 0; i < 16; i++) {
                if (map[i] != GB_NONE && IsG350BtnDown(c, map[i]))
                    state->buttons[i] = 0x80;
            }
            return true;
        }
        for (int i = 0; i < NUM_CONTROLLER_BUTTONS; i++)
            if (controllerButtons[i] != SDL_CONTROLLER_BUTTON_INVALID &&
                SDL_GameControllerGetButton(c, controllerButtons[i]))
                state->buttons[i] = 0x80;
        if (SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERLEFT) > TRIGGER_PRESSED)
            state->buttons[4] = 0x80;
        if (SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERRIGHT) > TRIGGER_PRESSED)
            state->buttons[5] = 0x80;
        return true;""",
    ),
])

# 3f. 64 MB streaming memory budget (tuned for 1 GB unified RAM)
patch_file("src/Game/Core/FileLoader_overlay.cpp", [
    (
        "64 MB streaming budget default",
        "    ms_memoryAvailable = STREAMING_DEFAULT_MEMORY;",
        "#ifdef PLATFORM_LINUX\n    ms_memoryAvailable = 64 * 1024 * 1024;\n#else\n    ms_memoryAvailable = STREAMING_DEFAULT_MEMORY;\n#endif",
    ),
])

patch_file("src/Game/Core/Init_overlay.cpp", [
    (
        "64 MB streaming budget floor after ReadIniFile",
        "            FrontEndMenuManager.m_field3c = atoi(pToken2);\n        }\n    }\n\n    CFileMgr::CloseFile(fid);\n}",
        "            FrontEndMenuManager.m_field3c = atoi(pToken2);\n        }\n    }\n\n    CFileMgr::CloseFile(fid);\n"
        "#ifdef PLATFORM_LINUX\n    if (ms_memoryAvailable < 64 * 1024 * 1024)\n        ms_memoryAvailable = 64 * 1024 * 1024;\n#endif\n}",
    ),
    # S4. CTimeCycle::Initialise default fDirLightMult=1.0f & broken RAINY_COUNTRYSIDE fallback
    (
        "S4 fDirLightMult default",
        "    float fDirLightMult;",
        "#ifdef PLATFORM_LINUX\n    float fDirLightMult = 1.0f;\n    int32 lastAmbR = 0, lastAmbG = 0, lastAmbB = 0;\n#else\n    float fDirLightMult;\n#endif",
    ),
    (
        "S4 RAINY_COUNTRYSIDE fallback",
        """            sscanf(pLine,
                   "%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %f %f %f %d %d %d %f %f %f %d %d %d "
                   "%d %d %d %f %f %f %f  %f %f %f %f  %f %f %f %f %f %d %d %f",
                   &nAmbR, &nAmbG, &nAmbB, &nAmbR_Obj, &nAmbG_Obj, &nAmbB_Obj, &nDirR, &nDirG, &nDirB, &nSkyTopR,
                   &nSkyTopG, &nSkyTopB, &nSkyBotR, &nSkyBotG, &nSkyBotB, &nSunCoreR, &nSunCoreG, &nSunCoreB,
                   &nSunCoronaR, &nSunCoronaG, &nSunCoronaB, &fSunSize, &fSpriteSize, &fSpriteBrightness,
                   &nShadowStrength, &nLightShadowStrength, &nPoleShadowStrength, &fFarClip, &fFogStart,
                   &fLightsOnGroundBrightness, &nCloudR, &nCloudG, &nCloudB, &nFluffBotR, &nFluffBotG, &nFluffBotB,
                   &fWaterRed, &fWaterGreen, &fWaterBlue, &fWaterAlpha, &fPostFx1Alpha, &fPostFx1Red, &fPostFx1Green,
                   &fPostFx1Blue, &fPostFx2Alpha, &fPostFx2Red, &fPostFx2Green, &fPostFx2Blue, &fCloudAlpha,
                   &nHighLightMinIntensity, &nWaterFogAlpha, &fDirLightMult);""",
        """#ifdef PLATFORM_LINUX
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
#endif""",
    ),
])

# 3g. clouds.cpp: skip volumetric clouds on Low FX Quality
patch_file("src/Game/Renderer/clouds.cpp", [
    (
        "Skip volumetric clouds on Low FX",
        "void CClouds::VolumetricCloudsRender()\n{",
        "void CClouds::VolumetricCloudsRender()\n{\n#ifdef PLATFORM_LINUX\n    if (g_fx.GetFxQuality() == FX_QUALITY_LOW)\n        return;\n#endif",
    ),
])

# 3h. S5. StencilShadows.cpp: persistent 72 KB scratchpad
patch_file("src/Game/Renderer/StencilShadows.cpp", [
    (
        "S5 persistent 72 KB scratchpad alloc",
        """    pStencilShadowEdges = (CStencilShadowEdge *)CMemoryMgr::Malloc(0x6000, 0);
    pointIn = (CVector *)CMemoryMgr::Malloc(0x6000, 0);
    pointOut = (CVector *)CMemoryMgr::Malloc(0x6000, 0);""",
        """#ifdef PLATFORM_LINUX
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
#endif""",
    ),
    (
        "S5 persistent 72 KB scratchpad free skip",
        """    CMemoryMgr::Free(pStencilShadowEdges);
    pStencilShadowEdges = NULL;
    CMemoryMgr::Free(pointIn);
    pointIn = NULL;
    CMemoryMgr::Free(pointOut);
    pointOut = NULL;""",
        """#ifndef PLATFORM_LINUX
    CMemoryMgr::Free(pStencilShadowEdges);
    CMemoryMgr::Free(pointIn);
    CMemoryMgr::Free(pointOut);
#endif
    pStencilShadowEdges = NULL;
    pointIn = NULL;
    pointOut = NULL;""",
    ),
])


# ==============================================================================
# 4. Remaining Un-Upstreamed SilentPatchSA Fixes
# ==============================================================================

# S1. ColModel.cpp: zero-initialize CCollisionData flags & shadow fields
patch_file("src/Game/Collision/ColModel.cpp", [
    (
        "S1 CCollisionData ctor",
        "      m_pTriCompressedShadVectorArray(NULL),\n      m_pShadTriangleArray(NULL)\n{\n}",
        "      m_pTriCompressedShadVectorArray(NULL),\n      m_pShadTriangleArray(NULL)\n{\n#ifdef PLATFORM_LINUX\n    m_flags = 0;\n#endif\n}",
    ),
    (
        "S1 AllocateData(numSpheres...)",
        "    m_pColData->m_pTrianglePlaneArray = NULL;\n    m_pColData->m_useDisksNotLines = bUseDisksNotLines;\n}",
        "    m_pColData->m_pTrianglePlaneArray = NULL;\n#ifdef PLATFORM_LINUX\n"
        "    m_pColData->m_flags = 0;\n    m_pColData->m_useDisksNotLines = bUseDisksNotLines;\n"
        "    m_pColData->m_nNoOfShadTriangles = 0;\n    m_pColData->m_nNoOfShadTriangleVerts = 0;\n"
        "    m_pColData->m_pTriCompressedShadVectorArray = NULL;\n    m_pColData->m_pShadTriangleArray = NULL;\n"
        "#else\n    m_pColData->m_useDisksNotLines = bUseDisksNotLines;\n#endif\n}",
    ),
    (
        "S1 AllocateData(size)",
        "void CColModel::AllocateData(int32 size)\n{\n    m_useSingleAlloc = true;\n\n    m_pColData = (CCollisionData *)CMemoryMgr::Malloc(size, 0);\n}",
        "void CColModel::AllocateData(int32 size)\n{\n    m_useSingleAlloc = true;\n\n"
        "    m_pColData = (CCollisionData *)CMemoryMgr::Malloc(size, 0);\n"
        "#ifdef PLATFORM_LINUX\n    if (m_pColData && size >= (int32)sizeof(CCollisionData))\n    {\n"
        "        m_pColData->m_flags = 0;\n        m_pColData->m_nNoOfShadTriangles = 0;\n"
        "        m_pColData->m_nNoOfShadTriangleVerts = 0;\n"
        "        m_pColData->m_pTriCompressedShadVectorArray = NULL;\n"
        "        m_pColData->m_pShadTriangleArray = NULL;\n    }\n#endif\n}",
    ),
])

# S13. script11.cpp: Gym glitch fix (COMMAND_GET_CURRENT_DATE returns STAT_DAYS_PASSED+1)
patch_file("src/Game/Control/script11.cpp", [
    (
        "S13 COMMAND_GET_CURRENT_DATE",
        """    case COMMAND_GET_CURRENT_DATE:
        ScriptParams[0] = CClock::ms_nGameClockDays;
        ScriptParams[1] = CClock::ms_nGameClockMonths;
        StoreParameters(2);
        return 0;""",
        """    case COMMAND_GET_CURRENT_DATE:
#ifdef PLATFORM_LINUX
        ScriptParams[0] = (int32)CStats::GetStatValue(DAYS_PASSED) + 1;
        ScriptParams[1] = 1;
#else
        ScriptParams[0] = CClock::ms_nGameClockDays;
        ScriptParams[1] = CClock::ms_nGameClockMonths;
#endif
        StoreParameters(2);
        return 0;""",
    ),
])

# S25. Game.cpp: reset leaked static state on New Game
patch_file("src/Game/Core/Game.cpp", [
    (
        "S25 ReInitGameObjectVariables resets",
        "    CWeather::Init();\n    CCover::Init();",
        "    CWeather::Init();\n"
        "#ifdef PLATFORM_LINUX\n"
        "    CWeather::ForcedWeatherType = -1;\n"
        "    CWeather::WetRoads = 0.0f;\n"
        "#endif\n"
        "    CCover::Init();",
    ),
])

# S27b. Shadows.cpp: restore fire & pickup shadows (ALPHATESTFUNCTIONALWAYS)
patch_file("src/Game/Renderer/Shadows.cpp", [
    (
        "S27b static shadow alpha test",
        "void CShadows::RenderStaticShadows()\n{\n    RenderBuffer::ClearRenderBuffer();",
        "void CShadows::RenderStaticShadows()\n{\n    RenderBuffer::ClearRenderBuffer();\n#ifdef PLATFORM_LINUX\n    RwRenderStateSet(rwRENDERSTATEALPHATESTFUNCTION, (void *)rwALPHATESTFUNCTIONALWAYS);\n#endif",
    ),
    (
        "S27b stored shadow alpha test",
        "void CShadows::RenderStoredShadows()\n{\n    CVector ShadowPos;",
        "void CShadows::RenderStoredShadows()\n{\n#ifdef PLATFORM_LINUX\n    RwRenderStateSet(rwRENDERSTATEALPHATESTFUNCTION, (void *)rwALPHATESTFUNCTIONALWAYS);\n#endif\n    CVector ShadowPos;",
    ),
])

# 4b. crash_report.cpp: write minimal crash header before backtrace() so faults inside stripped libmali.so still create crash-*.txt
patch_file("port/linux/platform/crash_report.cpp", [
    (
        "Write crash header before backtrace() in CrashHandler",
        """  void *sp;
  ContextRegisters(context, &crash.pc, &sp);
  crash.count = backtrace(crash.frames, MAX_FRAMES);""",
        """  void *sp;
  ContextRegisters(context, &crash.pc, &sp);
  const char *diagnosticsPre = PortDiagnosticsLine();
  strncpy(crash.diagnostics, diagnosticsPre ? diagnosticsPre : "",
          sizeof(crash.diagnostics) - 1);
  {
    int y0, mo0, d0, h0, mi0, s0;
    LocalTime(&y0, &mo0, &d0, &h0, &mi0, &s0);
    Text preName;
    preName.length = 0;
    Append(preName, userFolder);
    Append(preName, "/crash-");
    AppendUnsigned(preName, y0, 10, 4);
    AppendUnsigned(preName, mo0, 10, 2);
    AppendUnsigned(preName, d0, 10, 2);
    Append(preName, "-");
    AppendUnsigned(preName, h0, 10, 2);
    AppendUnsigned(preName, mi0, 10, 2);
    AppendUnsigned(preName, s0, 10, 2);
    Append(preName, ".txt");
    strncpy(crash.path, preName.data, sizeof(crash.path) - 1);
    int preFd = userFolder[0]
                    ? open(crash.path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644)
                    : -1;
    if (preFd >= 0) {
      crash.count = 0;
      crash.first = 0;
      WriteShortReport(preFd, false);
      close(preFd);
    }
  }
  crash.count = backtrace(crash.frames, MAX_FRAMES);""",
    ),
])


# ==============================================================================
# 5. Optional Perf HUD (FPS/GPU/CPU/Speed/Ticks) + Debug/Hack Menu (--cheat-ui)
# ==============================================================================
if args.cheat_ui:
    # 5a. window_sdl2.cpp: wire FN+Y / L1+R1+SELECT toggle and menu nav
    patch_file("port/linux/platform/window_sdl2.cpp", [
        (
            "Declare G350CheatMenu hooks in window_sdl2.cpp",
            '#include "FrontEnd/Frontend.h"\n',
            '#include "FrontEnd/Frontend.h"\n'
            'extern "C" bool G350CheatMenuIsOpen();\n'
            'extern "C" void G350CheatMenuOnAction(int action);\n'
            'extern "C" void G350CheatEatButtonsMs(unsigned ms);\n',
        ),
        (
            "Wire cheat menu hotkeys in window_sdl2.cpp",
            """                bool bx  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_X) != 0;
                bool r1  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_RIGHTSHOULDER) != 0;
                if ((sel && sta) || (fn && bx)) {
                    event->type = PORT_EVENT_QUIT;
                    return true;
                }""",
            """                bool bx  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_X) != 0;
                bool by  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_Y) != 0;
                bool l1  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_LEFTSHOULDER) != 0;
                bool r1  = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_RIGHTSHOULDER) != 0;
                if ((sel && sta) || (fn && bx)) {
                    event->type = PORT_EVENT_QUIT;
                    return true;
                }
                if (!FrontEndMenuManager.m_field5c && ((fn && by) || (l1 && r1 && sel))) {
                    static Uint32 g350CheatLastToggleTick = 0;
                    Uint32 now = SDL_GetTicks();
                    if (now - g350CheatLastToggleTick >= 200) {
                        g350CheatLastToggleTick = now;
                        G350CheatEatButtonsMs(250);
                        G350CheatMenuOnAction(0);
                    }
                    break;
                }""",
        ),
        (
            "Wire cheat menu nav in window_sdl2.cpp",
            """            int key = 0;
            if (sdl.cbutton.button == SDL_CONTROLLER_BUTTON_START) {
                if (down) {
                    Uint32 now = SDL_GetTicks();
                    if (now - g350LastStartTick < 250) break;
                    g350LastStartTick = now;
                }
                key = rsESC;
            } else if (FrontEndMenuManager.m_field5c && FrontEndMenuManager.GetCurrentScreen() != SCR_MAP) {""",
            """            int key = 0;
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
                        G350CheatEatButtonsMs(250);
                        break;
                    case SDL_CONTROLLER_BUTTON_LEFTSHOULDER:    G350CheatMenuOnAction(7); break;
                    case SDL_CONTROLLER_BUTTON_RIGHTSHOULDER:   G350CheatMenuOnAction(8); break;
                    }
                }
                break;
            } else if (FrontEndMenuManager.m_field5c && FrontEndMenuManager.GetCurrentScreen() != SCR_MAP) {""",
        ),
    ])

    # 5b. pads_sdl2.cpp: eat gamepad input while debug menu is open or FN is held
    patch_file("port/linux/platform/pads_sdl2.cpp", [
        (
            "Declare G350CheatMenuIsOpen in pads_sdl2.cpp",
            '#include "Core/player.h"\n',
            '#include "Core/player.h"\n'
            'extern "C" bool G350CheatMenuIsOpen();\n'
            'extern "C" bool G350CheatButtonsEaten();\n',
        ),
        (
            "Eat gamepad input when cheat menu open in pads_sdl2.cpp",
            """        LoadG350Controls();
        if (g350Layout.hasFile) {""",
            """        bool cheatOpen = G350CheatMenuIsOpen();
        bool fnDown = SDL_GameControllerGetButton(c, SDL_CONTROLLER_BUTTON_GUIDE) != 0;
        if (cheatOpen) {
            state->axes[PORT_PAD_AXIS_X] = 0;
            state->axes[PORT_PAD_AXIS_Y] = 0;
            return true;
        }
        if (fnDown || G350CheatButtonsEaten())
            return true;
        LoadG350Controls();
        if (g350Layout.hasFile) {""",
        ),
    ])

    # 5c. Game.cpp: process debug menu queue + clock freeze + wet roads + FarClip/FogStart overrides
    patch_file("src/Game/Core/Game.cpp", [
        (
            "Declare G350CheatMenuProcess in Game.cpp",
            "void CGame::Process()\n{",
            '#ifdef PLATFORM_LINUX\n'
            'extern "C" void G350CheatMenuProcess();\n'
            'extern "C" void G350CheatMenuPostTimeCycle();\n'
            '#endif\n\n'
            'void CGame::Process()\n{',
        ),
        (
            "Call G350CheatMenuProcess after CWeather::Update",
            "        CWeather::Update();",
            "        CWeather::Update();\n#ifdef PLATFORM_LINUX\n        G350CheatMenuProcess();\n#endif",
        ),
        (
            "Call G350CheatMenuPostTimeCycle after CTimeCycle::Update",
            "        CTimeCycle::Update();\n        CPopCycle::Update();",
            "        CTimeCycle::Update();\n#ifdef PLATFORM_LINUX\n        G350CheatMenuPostTimeCycle();\n#endif\n        CPopCycle::Update();",
        ),
    ])

    # 5d. hud.cpp: Perf HUD (FPS, CPU%, GPU%/MHz, Tick/Speed/Vehicle km/h or Pos) + 12-row Debug/Hack Menu
    cheat_hud_code = """#ifdef PLATFORM_LINUX
#include <dirent.h>
#include <time.h>
#include <unistd.h>
namespace {

enum G350CheatRow {
    ROW_PERF_HUD = 0,
    ROW_TIME,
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
    { MODEL_BLADE,    "Blade" },
    { MODEL_SAVANNA,  "Savanna" },
    { MODEL_BMX,      "BMX" },
    { MODEL_INFERNUS, "Infernus" },
    { MODEL_YOSEMITE, "Yosemite" },
    { MODEL_PETRO,    "Tanker" },
    { MODEL_HUNTER,   "Hunter" },
    { MODEL_SPARROW,  "Sparrow" },
    { MODEL_MAVERICK, "Maverick" },
    { MODEL_DODO,     "Dodo" },
    { MODEL_SKIMMER,  "Skimmer" },
    { MODEL_HYDRA,    "Hydra" },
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

struct G350PerfState {
    bool initialized;
    double lastSampleSec;
    double lastFrameSec;
    int frameCount;
    float fps;
    float frameMs;
    unsigned long long prevCpuTotal;
    unsigned long long prevCpuIdle;
    int cpuPct;
    int gpuPct;
    int gpuMhz;
    char gpuLoadPath[256];
    bool gpuProbed;
    const char *rendererTag;
};

static G350PerfState gPerf = { false, 0.0, 0.0, 0, 0.0f, 0.0f, 0, 0, -1, -1, 0, "", false, "GL" };

struct G350CheatState {
    bool open;
    bool perfHud;
    int selected;
    bool freezeTime;
    uint8 frozenHour;
    uint8 frozenMin;
    int weatherIdx;
    int wetMode;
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
    double eatUntilSec;
};

static G350CheatState gCheat = {
    false, true, 0, false, 12, 0, 0, 0, false, 800.0f, false, 100.0f, 0, 0, 1, "", 0, {0}, 0, 0, 0.0
};

static double G350NowSec() {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

static void G350ProbeGpuPath() {
    if (gPerf.gpuProbed) return;
    gPerf.gpuProbed = true;
    const char *envR = getenv("GTASA_RENDERER");
    gPerf.rendererTag = (envR && !strcmp(envR, "vulkan")) ? "VK" : "GL";

    DIR *d = opendir("/sys/class/devfreq");
    if (d) {
        struct dirent *e;
        while ((e = readdir(d)) != NULL) {
            if (e->d_name[0] == '.') continue;
            if (strstr(e->d_name, "gpu") || strstr(e->d_name, "mali") || strstr(e->d_name, "ff400000")) {
                char p[256];
                snprintf(p, sizeof(p), "/sys/class/devfreq/%s/load", e->d_name);
                FILE *f = fopen(p, "r");
                if (f) {
                    fclose(f);
                    snprintf(gPerf.gpuLoadPath, sizeof(gPerf.gpuLoadPath), "%s", p);
                    break;
                }
            }
        }
        closedir(d);
    }
    if (!gPerf.gpuLoadPath[0]) {
        static const char *const kFallbacks[] = {
            "/sys/devices/platform/ff400000.gpu/utilisation",
            "/sys/class/misc/mali0/device/utilisation",
            "/sys/devices/platform/ff400000.gpu/devfreq/ff400000.gpu/load"
        };
        for (int i = 0; i < 3; i++) {
            FILE *f = fopen(kFallbacks[i], "r");
            if (f) {
                fclose(f);
                snprintf(gPerf.gpuLoadPath, sizeof(gPerf.gpuLoadPath), "%s", kFallbacks[i]);
                break;
            }
        }
    }
}

static void G350SampleSystemStats() {
    FILE *f = fopen("/proc/stat", "r");
    if (f) {
        unsigned long long u=0, n=0, s=0, idle=0, iow=0, irq=0, sirq=0, steal=0;
        if (fscanf(f, "cpu %llu %llu %llu %llu %llu %llu %llu %llu",
                   &u, &n, &s, &idle, &iow, &irq, &sirq, &steal) >= 4) {
            unsigned long long total = u + n + s + idle + iow + irq + sirq + steal;
            unsigned long long id = idle + iow;
            if (gPerf.prevCpuTotal > 0 && total > gPerf.prevCpuTotal) {
                unsigned long long dt = total - gPerf.prevCpuTotal;
                unsigned long long di = (id >= gPerf.prevCpuIdle) ? (id - gPerf.prevCpuIdle) : 0;
                int pct = (int)((dt - di) * 100ULL / dt);
                if (pct < 0) pct = 0;
                if (pct > 100) pct = 100;
                gPerf.cpuPct = pct;
            }
            gPerf.prevCpuTotal = total;
            gPerf.prevCpuIdle = id;
        }
        fclose(f);
    }
    G350ProbeGpuPath();
    if (gPerf.gpuLoadPath[0]) {
        FILE *gf = fopen(gPerf.gpuLoadPath, "r");
        if (gf) {
            char buf[64] = "";
            if (fgets(buf, sizeof(buf), gf)) {
                int pct = -1;
                unsigned long long hz = 0;
                if (sscanf(buf, "%d@%lluHz", &pct, &hz) == 2 || sscanf(buf, "%d@%llu", &pct, &hz) == 2) {
                    gPerf.gpuPct = pct;
                    gPerf.gpuMhz = (int)(hz / 1000000ULL);
                } else if (sscanf(buf, "%d", &pct) == 1) {
                    gPerf.gpuPct = pct;
                }
            }
            fclose(gf);
        }
    }
}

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
    if (action == 1) {
        gCheat.selected = (gCheat.selected + ROW_COUNT - 1) % ROW_COUNT;
        return;
    }
    if (action == 2) {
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
    case ROW_PERF_HUD:
        if (delta != 0 || confirm) {
            gCheat.perfHud = !gCheat.perfHud;
            G350CheatSetStatus(gCheat.perfHud ? "Perf HUD: ON" : "Perf HUD: OFF");
        }
        break;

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
                    if (kG350KeyWeathers[i] == gCheat.weatherIdx) { curPos = i; break; }
                    if (kG350KeyWeathers[i] < gCheat.weatherIdx) curPos = i;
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
    char gxt[128];
    AsciiToGxtChar(ascii, gxt);
    CFont::SetOrientation(orient);
    CFont::SetColor(col);
    CFont::PrintString(x, y, gxt);
}

static void G350PerfHudDraw() {
    if (!gCheat.perfHud || FrontEndMenuManager.m_field5c)
        return;

    double now = G350NowSec();
    if (!gPerf.initialized) {
        gPerf.initialized = true;
        gPerf.lastSampleSec = now;
        gPerf.lastFrameSec = now;
        G350SampleSystemStats();
    }
    gPerf.frameCount++;
    double dtFrame = now - gPerf.lastFrameSec;
    gPerf.lastFrameSec = now;
    if (dtFrame > 0.0 && dtFrame < 1.0)
        gPerf.frameMs = gPerf.frameMs * 0.85f + (float)(dtFrame * 1000.0) * 0.15f;

    double elapsed = now - gPerf.lastSampleSec;
    if (elapsed >= 0.5) {
        gPerf.fps = (float)((double)gPerf.frameCount / elapsed);
        gPerf.frameCount = 0;
        gPerf.lastSampleSec = now;
        G350SampleSystemStats();
    }

    CFont::RenderFontBuffer();
    RwRenderStateSet(rwRENDERSTATETEXTURERASTER, NULL);
    RwRenderStateSet(rwRENDERSTATEVERTEXALPHAENABLE, (void *)TRUE);
    RwRenderStateSet(rwRENDERSTATESRCBLEND, (void *)rwBLENDSRCALPHA);
    RwRenderStateSet(rwRENDERSTATEDESTBLEND, (void *)rwBLENDINVSRCALPHA);

    const float boxL = SCALE_HUD_X(8.0f);
    const float boxR = SCALE_HUD_X(244.0f);
    const float boxT = SCALE_HUD_Y(8.0f);
    const float boxB = SCALE_HUD_Y(54.0f);
    CSprite2d::DrawRect(CRect(boxL, boxT, boxR, boxB), CRGBA(8, 10, 16, 175));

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
    CFont::SetScale(SCALE_HUD_X(0.28f), SCALE_HUD_Y(0.56f));

    char line1[96], line2[96], line3[96];
    snprintf(line1, sizeof(line1), "FPS: %.1f (%.1fms) [%s]", gPerf.fps, gPerf.frameMs, gPerf.rendererTag);

    if (gPerf.gpuPct >= 0 && gPerf.gpuMhz > 0)
        snprintf(line2, sizeof(line2), "CPU: %d%%  GPU: %d%% %dMHz", gPerf.cpuPct >= 0 ? gPerf.cpuPct : 0, gPerf.gpuPct, gPerf.gpuMhz);
    else if (gPerf.gpuPct >= 0)
        snprintf(line2, sizeof(line2), "CPU: %d%%  GPU: %d%%", gPerf.cpuPct >= 0 ? gPerf.cpuPct : 0, gPerf.gpuPct);
    else
        snprintf(line2, sizeof(line2), "CPU: %d%%  GPU: N/A", gPerf.cpuPct >= 0 ? gPerf.cpuPct : 0);

    CVehicle *pVeh = FindPlayerVehicle(-1, false);
    if (pVeh) {
        int kmh = (int)(pVeh->GetMoveSpeed().Magnitude() * 180.0f + 0.5f);
        snprintf(line3, sizeof(line3), "TICK: %.2f  SPD: %.1fx  %d km/h",
                 CTimer::GetTimeStep(), CTimer::GetTimeScale(), kmh);
    } else {
        CVector pos = FindPlayerCoors(-1);
        snprintf(line3, sizeof(line3), "TICK: %.2f  SPD: %.1fx  %d,%d",
                 CTimer::GetTimeStep(), CTimer::GetTimeScale(), (int)pos.x, (int)pos.y);
    }

    CRGBA fpsCol = (gPerf.fps >= 45.0f) ? CRGBA(110, 255, 130, 255)
                 : (gPerf.fps >= 30.0f) ? CRGBA(255, 220, 80, 255)
                                        : CRGBA(255, 100, 90, 255);
    G350CheatPrintText(boxL + SCALE_HUD_X(6.0f), boxT + SCALE_HUD_Y(2.0f),  line1, FO_LEFT, fpsCol);
    G350CheatPrintText(boxL + SCALE_HUD_X(6.0f), boxT + SCALE_HUD_Y(16.0f), line2, FO_LEFT, CRGBA(140, 230, 255, 255));
    G350CheatPrintText(boxL + SCALE_HUD_X(6.0f), boxT + SCALE_HUD_Y(30.0f), line3, FO_LEFT, CRGBA(235, 235, 240, 255));

    CFont::RenderFontBuffer();
    CFont::SetEdge(0);
}

} // namespace

extern "C" bool G350CheatMenuIsOpen() {
    return gCheat.open;
}

extern "C" void G350CheatEatButtonsMs(unsigned ms) {
    gCheat.eatUntilSec = G350NowSec() + (double)ms * 0.001;
}

extern "C" bool G350CheatButtonsEaten() {
    return gCheat.eatUntilSec > 0.0 && G350NowSec() < gCheat.eatUntilSec;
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
        float maxFog = CTimeCycle::m_CurrentColours.m_fFarClip - 1.0f;
        if (CTimeCycle::m_CurrentColours.m_fFogStart > maxFog)
            CTimeCycle::m_CurrentColours.m_fFogStart = maxFog;
        if (TheCamera.m_pRwCamera)
            TheCamera.m_pRwCamera->fogPlane = CTimeCycle::m_CurrentColours.m_fFogStart;
    }
}

extern "C" void G350CheatMenuDraw() {
    G350PerfHudDraw();
    if (!gCheat.open || FrontEndMenuManager.m_field5c)
        return;

    CFont::RenderFontBuffer();
    RwRenderStateSet(rwRENDERSTATETEXTURERASTER, NULL);
    RwRenderStateSet(rwRENDERSTATEVERTEXALPHAENABLE, (void *)TRUE);
    RwRenderStateSet(rwRENDERSTATESRCBLEND, (void *)rwBLENDSRCALPHA);
    RwRenderStateSet(rwRENDERSTATEDESTBLEND, (void *)rwBLENDINVSRCALPHA);

    const float panelL = SCALE_HUD_X(16.0f);
    const float panelR = SCALE_HUD_X(332.0f);
    const float panelT = SCALE_HUD_Y(58.0f);
    const float panelB = SCALE_HUD_Y(356.0f);
    const float borderX = SCALE_HUD_X(2.0f);
    const float borderY = SCALE_HUD_Y(2.0f);
    const float headerB = SCALE_HUD_Y(80.0f);
    const float rowStartY = SCALE_HUD_Y(84.0f);
    const float rowStepY = SCALE_HUD_Y(19.0f);

    CSprite2d::DrawRect(CRect(panelL - borderX, panelT - borderY, panelR + borderX, panelB + borderY),
                        CRGBA(245, 195, 65, 200));
    CSprite2d::DrawRect(CRect(panelL, panelT, panelR, panelB), CRGBA(10, 12, 18, 220));
    CSprite2d::DrawRect(CRect(panelL, panelT, panelR, headerB), CRGBA(26, 34, 52, 240));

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

    CFont::SetScale(SCALE_HUD_X(0.34f), SCALE_HUD_Y(0.70f));
    G350CheatPrintText(panelL + SCALE_HUD_X(8.0f), panelT + SCALE_HUD_Y(3.0f),
                       "G350 DEBUG MENU", FO_LEFT, CRGBA(255, 215, 75, 255));
    G350CheatPrintText(panelR - SCALE_HUD_X(8.0f), panelT + SCALE_HUD_Y(3.0f),
                       "FN+Y / L1+R1+SEL", FO_RIGHT, CRGBA(180, 190, 205, 255));

    static const char *const kRowLabels[ROW_COUNT] = {
        "Perf HUD", "Time", "Freeze Time", "Weather", "Wet Roads",
        "FarClip", "FogStart", "Spawn Veh", "Heal + Fix", "Wanted", "Gear", "Game Speed"
    };

    CFont::SetScale(SCALE_HUD_X(0.30f), SCALE_HUD_Y(0.60f));
    for (int i = 0; i < ROW_COUNT; i++) {
        char val[48];
        val[0] = 0;
        switch (i) {
        case ROW_PERF_HUD:
            snprintf(val, sizeof(val), "%s", gCheat.perfHud ? "ON" : "OFF");
            break;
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
        float y = rowStartY + rowStepY * i + SCALE_HUD_Y(1.0f);
        G350CheatPrintText(panelL + SCALE_HUD_X(10.0f), y, kRowLabels[i], FO_LEFT, lblCol);
        G350CheatPrintText(panelR - SCALE_HUD_X(10.0f), y, val, FO_RIGHT, valCol);
    }

    if (gCheat.status[0] && CTimer::GetTimeInMilliseconds() < gCheat.statusUntilMs) {
        CFont::SetScale(SCALE_HUD_X(0.27f), SCALE_HUD_Y(0.56f));
        G350CheatPrintText(panelL + SCALE_HUD_X(10.0f), SCALE_HUD_Y(316.0f),
                           gCheat.status, FO_LEFT, CRGBA(115, 255, 135, 255));
    }

    CFont::SetScale(SCALE_HUD_X(0.25f), SCALE_HUD_Y(0.52f));
    G350CheatPrintText(panelL + SCALE_HUD_X(10.0f), SCALE_HUD_Y(334.0f),
                       "UD:Sel  LR:Set  L1/R1:Skip  A:Do  B:Off", FO_LEFT, CRGBA(180, 188, 200, 255));

    CFont::RenderFontBuffer();
    CFont::SetEdge(0);
    CFont::SetWrapx((float)RsGlobal.screenWidth);
    CFont::SetRightJustifyWrap(0.0f);
}
#endif

void CHud::Draw()"""

    patch_file("src/Game/FrontEnd/hud.cpp", [
        (
            "Include TimeCycle/weather/cheat headers in hud.cpp",
            '#include "../Control/darkel.h"',
            '#include "../Control/darkel.h"\n'
            '#ifdef PLATFORM_LINUX\n'
            '#include "../Core/TimeCycle.h"\n'
            '#include "../Renderer/weather.h"\n'
            '#include "../Control/cheat.h"\n'
            '#endif',
        ),
        (
            "Insert Perf HUD + Debug Menu in hud.cpp",
            "void CHud::Draw()",
            cheat_hud_code,
        ),
        (
            "Call G350CheatMenuDraw at end of CHud::Draw",
            "    DrawBustedWastedMessage();\n}",
            "    DrawBustedWastedMessage();\n#ifdef PLATFORM_LINUX\n    G350CheatMenuDraw();\n#endif\n}",
        ),
    ])

    mode_label += " + PerfHUD + DebugMenu"

print(f"BattleXP G350 v2.0 (sa_modern-main) patches applied cleanly ({mode_label})!")
