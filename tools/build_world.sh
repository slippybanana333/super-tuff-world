#!/bin/bash
# Full Super Tuff World build: maps -> WorldPainter terrain -> stamp builds -> level.dat -> zip parts.
# Usage: bash tools/build_world.sh [work_dir]      (needs tools/setup.sh first; ~3 h, ~15 GB disk)
set -euo pipefail
REPO=$(cd "$(dirname "$0")/.." && pwd); WORK=${1:-$HOME/stw-build}
mkdir -p "$WORK"; cd "$REPO/design"
MAPS=$REPO/design/out/world
[ -f "$MAPS/biome8.raw" ] || python3 world_maps.py
python3 world_config.py "$MAPS/height16.png" "$MAPS/biome8.raw" "$MAPS/zone8.raw" "$WORK/wp" > "$WORK/config.json"
rm -rf "$WORK/wp"; mkdir -p "$WORK/wp"
/opt/wp-dl/worldpainter/wpscript "$REPO/tools/wp_world.js" "$WORK/config.json" 2>&1 | grep -v "^Picked up" | tee "$WORK/wp.log"
WORLD="$WORK/wp/Super Tuff World"
python3 world_stamp.py "$WORLD" | tee "$WORK/stamp.log"
python3 "$REPO/tools/finish_level.py" "$WORLD" 71
echo "world ready: $WORLD"
