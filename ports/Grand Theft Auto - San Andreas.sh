#!/bin/bash
# Grand Theft Auto: San Andreas (PC Port) for BattleXP G350 (DavOS / dArkOSen, RK3326 / Mali-G31)
# Put this script in /roms/ports/ (or /roms2/ports/) next to the gtasa/ folder.

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)" || exit 1
GAMEDIR="$SCRIPT_DIR/gtasa"
cd "$GAMEDIR" || exit 1
mkdir -p "$GAMEDIR/userdata" "$GAMEDIR/shaders"

exec > "$GAMEDIR/log.txt" 2>&1

export LD_LIBRARY_PATH="$GAMEDIR/libs${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
_has_sys_vulkan=0
for _d in /usr/lib /usr/lib64 /usr/lib/aarch64-linux-gnu /lib /lib64 /lib/aarch64-linux-gnu; do
	if [ -e "$_d/libvulkan.so.1" ]; then
		_has_sys_vulkan=1
		break
	fi
done
if [ "$_has_sys_vulkan" -eq 0 ] && command -v ldconfig > /dev/null 2>&1; then
	ldconfig -p 2>/dev/null | grep -q "libvulkan\.so\.1" && _has_sys_vulkan=1
fi
if [ "$_has_sys_vulkan" -eq 0 ] && [ -d "$GAMEDIR/libs-fallback" ]; then
	export LD_LIBRARY_PATH="$LD_LIBRARY_PATH:$GAMEDIR/libs-fallback"
fi
export SDL_VIDEODRIVER="${SDL_VIDEODRIVER:-kmsdrm}"
export ALSOFT_DRIVERS="${ALSOFT_DRIVERS:-alsa}"
export ALSOFT_CONF="$GAMEDIR/alsoft.conf"
export GTASA_PORT_EAX=0
export GTASA_PORT_NO_GAMMA=1
export GTASA_PORT_SELECT=skip
export GTASA_PORT_NO_MESSAGE_BOX=1
export GTASA_USER_DIR="$GAMEDIR/userdata"
export GTASA_SHADER_CACHE_DIR="$GAMEDIR/shaders"

# G350 has Nintendo face labels (B=bottom, A=right, Y=left, X=top),
# so keep sdl_mapping.py's default swap to map them to SDL Xbox positions.
if [ -f "$GAMEDIR/sdl_mapping.py" ] && command -v python3 > /dev/null; then
	MAPPED="$(python3 "$GAMEDIR/sdl_mapping.py")"
	[ -n "$MAPPED" ] && export SDL_GAMECONTROLLERCONFIG="$MAPPED"
fi

echo "GTA:SA PC Port for BattleXP G350, $(date)"
echo "kernel: $(uname -sr)"
echo "mem:    $(grep MemAvailable /proc/meminfo | tr -s ' ')"
echo "cpu:    $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo n/a) ($(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq 2>/dev/null || echo n/a) kHz)"
echo "gpu:    $(cat /sys/class/devfreq/*.gpu/governor 2>/dev/null | head -n1 || echo n/a) ($(cat /sys/class/devfreq/*.gpu/cur_freq 2>/dev/null | head -n1 || echo n/a) Hz)"
echo "padcfg: ${SDL_GAMECONTROLLERCONFIG:-<none>}"

chmod +x "$GAMEDIR/gta_sa"
if [ -z "${GTASA_RENDERER:-}" ]; then
	if [ "$_has_sys_vulkan" -eq 0 ]; then
		echo "No system libvulkan.so.1 found; using GLES2..."
		export GTASA_RENDERER=gles2
		"$GAMEDIR/gta_sa" --data "$GAMEDIR/data"
		status=$?
	else
		export GTASA_RENDERER=vulkan
		"$GAMEDIR/gta_sa" --data "$GAMEDIR/data"
		status=$?
		if [ "$status" -ne 0 ] && grep -qE "Vulkan.*(could not|can't|didn't) start" "$GAMEDIR/log.txt" 2>/dev/null; then
			echo "Vulkan unavailable on this driver; falling back to GLES2..."
			export GTASA_RENDERER=gles2
			"$GAMEDIR/gta_sa" --data "$GAMEDIR/data"
			status=$?
		fi
	fi
else
	"$GAMEDIR/gta_sa" --data "$GAMEDIR/data"
	status=$?
fi
echo "exit status $status"
exit "$status"
