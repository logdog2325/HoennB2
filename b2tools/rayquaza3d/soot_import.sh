#!/bin/sh
# HoennB2's built Sootopolis chunks -> glTF (apicula) -> soot.npz (soot_import.py). Usage: soot_import.sh <work_dir>
set -e
REPO="$(cd "$(dirname "$0")/../.." && pwd)"; W="${1:-$REPO/work/agents/rayquaza3d}"
CELLS="$REPO/work/world_emerald/cells"; TMP="$W/tmp/soot_gltf.$$"; mkdir -p "$TMP"
for c in 00_00 01_00 02_00 00_01 02_01 00_02; do
  "$REPO/tools/apicula/bin/apicula" convert "$CELLS/s_SootopolisCity_$c/terrain.nsbmd" -f gltf -o "$TMP/s_SootopolisCity_$c" >/dev/null 2>&1
done
for c in 01_01 01_02 02_02; do   # the weather-event layout (LAYOUT_SOOTOPOLIS_CITY_LEGENDS_BATTLE)
  "$REPO/tools/apicula/bin/apicula" convert "$CELLS/s_SootopolisCity_alt_SootopolisCity_$c/terrain.nsbmd" -f gltf -o "$TMP/s_SootopolisCity_alt_SootopolisCity_$c" >/dev/null 2>&1
done
"/Applications/Blender 4.5.7.app/Contents/MacOS/Blender" --background --python "$(dirname "$0")/soot_import.py" -- "$TMP" "$CELLS" "$W/soot" 2>&1 | grep -E "^SOOT|Error|Traceback"
mv "$TMP" "$HOME/.Trash/rayquaza3d_soot_gltf.$$"   # project rule: never delete, move to the Trash
