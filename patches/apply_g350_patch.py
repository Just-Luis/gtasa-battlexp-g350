#!/usr/bin/env python3
import os, subprocess

os.chdir(os.path.expanduser("~/gtasa-pc-matching"))

# Reset modified files cleanly so the patch is always idempotent
subprocess.check_call([
    "git", "checkout", "--",
    "port/linux/CMakeLists.txt",
    "port/linux/platform/platform.h",
    "port/linux/platform/window_null.cpp",
    "port/linux/platform/window_sdl2.cpp",
    "port/linux/platform/osw_linux.cpp",
    "src/Game/Core/Pad.cpp",
    "src/Game/Renderer/clouds.cpp",
])

# 0. CMakeLists.txt: optimize specifically for BattleXP G350's in-order Cortex-A35 + ThinLTO
#    (apply -flto=thin to game/rw/platform/thirdparty only so rq_gles2/rq_dispatch stay plain ELF for objcopy)
p = "port/linux/CMakeLists.txt"
s = open(p).read()
s = s.replace(
    "set(GTASA_ARCH_COMPILE_OPTIONS -ffp-contract=off)",
    "set(GTASA_ARCH_COMPILE_OPTIONS -ffp-contract=off -mcpu=cortex-a35)\n  add_link_options(-fuse-ld=lld -flto=thin)",
    1,
)
s += "\nforeach(_t gtasa_game gtasa_renderware gtasa_thirdparty gtasa_platform)\n  if(TARGET ${_t})\n    target_compile_options(${_t} PRIVATE -flto=thin)\n  endif()\nendforeach()\n"
open(p, "w").write(s)

# 1. platform.h: declare PortPadRumble
p = "port/linux/platform/platform.h"
s = open(p).read()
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

# 4. clouds.cpp: skip expensive volumetric clouds when Visual FX Quality is Low
p = "src/Game/Renderer/clouds.cpp"
s = open(p).read()
s = s.replace(
    "void CClouds::VolumetricCloudsRender()\n{",
    "void CClouds::VolumetricCloudsRender()\n{\n#ifdef PLATFORM_LINUX\n    if (g_fx.GetFxQuality() == FX_QUALITY_LOW)\n        return;\n#endif",
    1,
)
open(p, "w").write(s)

# 5. osw_linux.cpp: allow 480x360 & 512x384 in video mode string list + default Joypad & Vibration ON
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

# 6. window_sdl2.cpp:
#    - Guard SDL 2.24+ virtual joystick test helpers for Ubuntu 22.04 SDL 2.0.20
#    - Add 480x360 (75%) and 512x384 (80%) internal render resolutions in Display Setup
#    - Add SDL_INIT_HAPTIC + rumble diagnostics & startup pulse
#    - Debounced Start=Menu (250ms), Select+Start & FN+X=Quit, clean Menu Nav
#    - Clean 1-to-1 controls.ini loader defaulting to PS2 Classic layout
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
print("v1.1 patches applied cleanly (Cortex-A35 + ThinLTO + 480x360/512x384 + Low-FX Volumetric Cloud skip + PS2 Classic)!")
