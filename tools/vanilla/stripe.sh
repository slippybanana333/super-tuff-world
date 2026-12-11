#!/usr/bin/env bash
# One GitHub Actions stripe job: real vanilla generation (Fabric 1.21.11 server + Chunky) of region columns
# C0..C0+1 (x = C0*512 .. C0*512+1023, z = -10000..10000), then our builds stamped on top, then a release zip.
#   bash tools/vanilla/stripe.sh <stripe 0..19> <out_dir>
# Stripe 10 (x 0..1023, holds the spawn) also sets the world border + spawn, makes the overworld end at the border
# (tools/vanilla/level_void.py), boots the server once more to prove the world loads, and carries level.dat.
set -euo pipefail
S=$1; OUT=$2
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
SEED=-5411648336924710390
MC=1.21.11; LOADER=0.20.1; INSTALLER=1.1.2
C0=$(( -20 + 2 * S )); C1=$(( C0 + 1 ))
X0=$(( C0 * 512 )); X1=$(( C1 * 512 + 512 ))
[ $X0 -lt -10000 ] && X0=-10000; [ $X1 -gt 10000 ] && X1=10000
# Chunky rectangle (chunk-aligned, 16 blocks of margin on each side; the margin chunks land in other stripes' regions
# and are thrown away)
CX=$(( (X0 + X1) / 2 )); RX=$(( (X1 - X0) / 2 + 16 )); RZ=10016
SRV=$HOME/srv; mkdir -p "$SRV" "$OUT"; cd "$SRV"
echo "stripe $S: region columns $C0..$C1, x $X0..$X1, chunky centre $CX 0 radius $RX $RZ"

if [ ! -f server.jar ]; then
  curl -fsSL -o server.jar "https://meta.fabricmc.net/v2/versions/loader/$MC/$LOADER/$INSTALLER/server/jar"
  mkdir -p mods
  for p in fabric-api chunky; do
    url=$(curl -fsSL "https://api.modrinth.com/v2/project/$p/version?game_versions=%5B%22$MC%22%5D&loaders=%5B%22fabric%22%5D" \
          | python3 -c "import json,sys; print(json.load(sys.stdin)[0]['files'][0]['url'])")
    curl -fsSL -o "mods/$p.jar" "$url"; echo "mod $p: $url"
  done
fi
# Running a Minecraft server needs the Minecraft EULA (https://aka.ms/MinecraftEULA) accepted by whoever runs it;
# the repository owner accepts it by running this workflow.
echo "eula=true" > eula.txt
cat > server.properties <<EOF
level-name=world
level-seed=$SEED
level-type=minecraft\:normal
generate-structures=true
online-mode=false
view-distance=4
simulation-distance=4
spawn-protection=0
max-tick-time=-1
pause-when-empty-seconds=-1
sync-chunk-writes=true
motd=Super Tuff World generator
EOF

start_server() {   # $1 = log file
  rm -f cmd; touch cmd
  ( tail -n +1 -f cmd | java -Xms4g -Xmx12g -XX:+UseG1GC -jar server.jar nogui > "$1" 2>&1 ) &
  for i in $(seq 1 600); do grep -q 'Done (' "$1" && return 0; grep -qE 'Exception in server tick|Failed to start' "$1" && break; sleep 2; done
  tail -50 "$1"; echo "server did not start"; exit 1
}
cmd() { echo "$*" >> cmd; }
stop_server() {   # $1 = log file
  cmd "save-all flush"; sleep 5; cmd "stop"
  for i in $(seq 1 600); do pgrep -f "server.jar nogui" > /dev/null || break; sleep 2; done
  pkill -f "tail -n +1 -f cmd" || true
  grep -E "ERROR|Exception" "$1" | grep -v "Chunky" | head -20 || true
}

# Generate in 4 z-pieces, restarting the server between them: one 84k-chunk Chunky task in one JVM ran out of heap
# (stripe 9, Actions run 48722695366) and lost every unsaved chunk.
NP=4; PZ=$(( 20000 / NP ))
for k in $(seq 0 $((NP - 1))); do
  [ -f GEN_DONE_$k ] && continue
  CZ=$(( -10000 + PZ * k + PZ / 2 )); RZP=$(( PZ / 2 + 16 ))
  start_server gen$k.log
  if [ "$S" = 10 ] && [ "$k" = 0 ]; then
    cmd "worldborder center 0 0"; cmd "worldborder set 20000"
    cmd "forceload add 0 0"; sleep 20
    cmd "execute positioned 0 0 0 positioned over motion_blocking_no_leaves run setworldspawn ~ ~ ~"
    cmd "gamerule spawnRadius 0"; cmd "gamerule spawn_radius 0"
    cmd "forceload remove all"
    cmd "locate structure minecraft:stronghold"; cmd "locate structure #minecraft:village"
  fi
  cmd "chunky world minecraft:overworld"; cmd "chunky shape rectangle"
  cmd "chunky center $CX $CZ"; cmd "chunky radius $RX $RZP"; cmd "chunky quiet 60"; cmd "chunky start"
  t0=$(date +%s)
  until grep -q "Task finished for minecraft:overworld" gen$k.log; do
    sleep 60
    if ! pgrep -f "server.jar nogui" > /dev/null; then tail -60 gen$k.log; echo "server died"; exit 1; fi
    if grep -q "OutOfMemoryError" gen$k.log; then grep -m3 -B2 "OutOfMemoryError" gen$k.log; echo "out of heap"; exit 1; fi
    m=$(( ($(date +%s) - t0) / 60 ))
    if [ $((m % 5)) = 0 ]; then cmd "save-all"; grep "\[Chunky\]" gen$k.log | tail -1 || true; free -g | head -2; fi
  done
  grep "Task finished" gen$k.log
  stop_server gen$k.log
  if grep -q "OutOfMemoryError\|Failed to save chunk" gen$k.log; then grep -m3 "OutOfMemoryError\|Failed to save" gen$k.log; echo "chunks lost"; exit 1; fi
  du -sh world/region
  touch GEN_DONE_$k
done
cp gen0.log gen.log    # the spawn /locate lines for the stripe-10 check
du -sh world/region; ls world/region | wc -l

# keep only this stripe's own region columns (every chunk in them is fully generated)
prune() {
  for d in region entities poi; do
    for f in world/$d/r.*.mca; do
      [ -e "$f" ] || continue
      rx=$(basename "$f" | cut -d. -f2)
      if [ "$rx" -lt "$C0" ] || [ "$rx" -gt "$C1" ]; then rm -f "$f"; fi
    done
  done
}
prune
n=$(ls world/region/r.*.mca | wc -l); mb=$(du -sm world/region | cut -f1)
echo "region files kept: $n ($mb MB)"
[ "$n" -ge 80 ] && [ "$mb" -ge 400 ] || { echo "too little terrain saved"; exit 1; }

# our builds (terrain blend around the city + maze, Canyon City, Hollowmere) - only where this stripe owns the regions
python3 -u "$REPO/design/vanilla_stamp.py" world "--cols=$C0,$C1" 2>&1 | tee stamp.log

if [ "$S" = 10 ]; then
  python3 "$REPO/tools/vanilla/level_void.py" world
  # prove it: boot again, load one chunk past the border (must come out empty), and re-run /locate
  start_server check.log
  cmd "forceload add 10400 0"; sleep 30; cmd "forceload remove all"
  cmd "locate structure minecraft:stronghold"; cmd "locate structure #minecraft:village"
  sleep 10; stop_server check.log
  python3 "$REPO/tools/vanilla/check_void.py" world 10400 0
  echo "locate before:"; grep -E "The nearest|Could not find" gen.log || true
  echo "locate after:";  grep -E "The nearest|Could not find" check.log || true
  b=$(grep -E "The nearest minecraft:stronghold" gen.log | head -1 | sed -E 's/.* is at (\[[^]]*\]).*/\1/')
  a=$(grep -E "The nearest minecraft:stronghold" check.log | head -1 | sed -E 's/.* is at (\[[^]]*\]).*/\1/')
  [ -n "$b" ] && [ "$a" = "$b" ] || { echo "stronghold /locate changed or missing: before '$b' after '$a'"; exit 1; }
  prune      # the check boot made void chunks around the spawn in stripe 9's columns and at x 10400: not ours
fi

rm -f world/session.lock
cd "$SRV"
N=$(printf "%02d" $((S + 1)))
if [ "$S" = 10 ]; then
  zip -q -r -1 "$OUT/super-tuff-world-part$N.zip" world
else
  zip -q -r -1 "$OUT/super-tuff-world-part$N.zip" world/region world/entities world/poi
fi
ls -l "$OUT"
