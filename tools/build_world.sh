#!/bin/bash
# Full Super Tuff World build: maps -> WorldPainter terrain (resumable bands) -> merge -> stamp builds -> level.dat.
# Usage: bash tools/build_world.sh [work_dir]   (tools/setup.sh first). Safe to re-run after a restart: finished steps are skipped.
set -euo pipefail
REPO=$(cd "$(dirname "$0")/.." && pwd); WORK=${1:-$HOME/stw-build}
mkdir -p "$WORK"; cd "$REPO/design"
MAPS=$REPO/design/out/world
log() { echo "$(date +%T) $*"; }
[ -f "$MAPS/biome8.raw" ] || python3 world_maps.py
WORLD="$WORK/world"
if [ ! -f "$WORK/MERGED" ]; then
  python3 world_config.py "$MAPS/height16.png" "$MAPS/biome8.raw" "$MAPS/zone8.raw" "$WORK/bands" \
    | python3 -c "import json,sys; c=json.load(sys.stdin); c['band_rows']=4; print(json.dumps(c, indent=1))" > "$WORK/config.json"
  mkdir -p "$WORK/bands"
  log "WorldPainter (bands already DONE are skipped)"
  /opt/wp-dl/worldpainter/wpscript "$REPO/tools/wp_world.js" "$WORK/config.json" 2>&1 | grep --line-buffered -v "^Picked up" | tee -a "$WORK/wp.log"
  grep -q "all bands exported" "$WORK/wp.log" || { log "WorldPainter did not finish"; exit 1; }
  rm -rf "$WORLD"; python3 "$REPO/tools/merge_bands.py" "$WORK/bands" "$WORLD"
  touch "$WORK/MERGED"; rm -rf "$WORK/bands"
fi
if [ ! -f "$WORK/STAMPED" ]; then
  [ -d "$WORK/world_unstamped_backup" ] || { log "backing up the merged world's region files before stamping"; cp -r "$WORLD" "$WORK/world_unstamped_backup"; }
  rm -rf "$WORLD"; cp -r "$WORK/world_unstamped_backup" "$WORLD"         # stamp always starts from the clean merge
  log "stamping builds"
  python3 -u world_stamp.py "$WORLD" 2>&1 | tee "$WORK/stamp.log"
  grep -q "STAMP CHECK OK" "$WORK/stamp.log" || { log "stamp check failed"; exit 1; }
  touch "$WORK/STAMPED"
fi
if [ ! -f "$WORK/STRUCTURES" ]; then
  log "vanilla structures (resumable: chunks that already hold a start are skipped)"
  python3 -u vstruct/apply.py "$WORLD" 2>&1 | tee -a "$WORK/structures.log"
  grep -q "^failed {}" "$WORK/structures.log" || { log "some structures failed (see vstruct_apply.log)"; exit 1; }
  touch "$WORK/STRUCTURES"
fi
python3 "$REPO/tools/finish_level.py" "$WORLD" 71
log "world ready: $WORLD"
