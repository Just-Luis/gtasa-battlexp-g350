#!/bin/bash
# Grand Theft Auto: San Andreas (PC Port) for dArkOSen (BattleXP G350 / RK3326, Mali-G31)
# Put this script in /roms/ports/ (or /roms2/ports/) next to the gtasa/ folder.

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)" || exit 1
GAMEDIR="$SCRIPT_DIR/gtasa"
cd "$GAMEDIR" || exit 1
mkdir -p "$GAMEDIR/userdata" "$GAMEDIR/shaders"

exec > "$GAMEDIR/log.txt" 2>&1

export LD_LIBRARY_PATH="$GAMEDIR/libs${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export SDL_VIDEODRIVER="${SDL_VIDEODRIVER:-kmsdrm}"
export ALSOFT_DRIVERS="${ALSOFT_DRIVERS:-alsa}"
export ALSOFT_CONF="$GAMEDIR/alsoft.conf"
export GTASA_PORT_EAX=0
export GTASA_PORT_NO_GAMMA=1
export GTASA_PORT_SELECT=skip
export GTASA_RENDERER=gles2
export GTASA_PORT_NO_MESSAGE_BOX=1
export GTASA_USER_DIR="$GAMEDIR/userdata"
export GTASA_SHADER_CACHE_DIR="$GAMEDIR/shaders"

# G350 has Nintendo face labels (B=bottom, A=right, Y=left, X=top),
# so keep sdl_mapping.py's default swap to map them to SDL Xbox positions.
if [ -f "$GAMEDIR/sdl_mapping.py" ] && command -v python3 > /dev/null; then
	MAPPED="$(python3 "$GAMEDIR/sdl_mapping.py")"
	[ -n "$MAPPED" ] && export SDL_GAMECONTROLLERCONFIG="$MAPPED"
fi

echo "GTA:SA PC Port for dArkOSen, $(date)"
echo "kernel: $(uname -sr)"
echo "mem:    $(grep MemAvailable /proc/meminfo | tr -s ' ')"
echo "padcfg: ${SDL_GAMECONTROLLERCONFIG:-<none>}"

chmod +x "$GAMEDIR/gta_sa"
"$GAMEDIR/gta_sa" --data "$GAMEDIR/data"
status=$?
echo "exit status $status"
exit "$status"
