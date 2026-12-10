#!/usr/bin/env bash
# Prepare a fresh container for the Super Tuff World build. Safe to run again.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
# Canyon City code expects /home/user/mesa-town
if [ ! -e /home/user/mesa-town ]; then ln -s "$REPO/lib/mesa-town" /home/user/mesa-town; fi
python3 -m pip install -q numpy pillow nbtlib 2>&1 | grep -v "WARNING: Running pip" || true
python3 "$REPO/tools/get_vanilla.py" 1.21.11
WP=2.27.1
if [ ! -x /opt/wp-dl/worldpainter/wpscript ]; then
  mkdir -p /opt/wp-dl && cd /opt/wp-dl
  curl -sSLO "https://www.worldpainter.net/files/worldpainter_${WP}.tar.gz"
  tar xzf "worldpainter_${WP}.tar.gz"
fi
echo "ready: wpscript at /opt/wp-dl/worldpainter/wpscript"

# helpers: C flood/slope tools (maze walk fix) and the WorldPainter painting helper on wpscript's classpath
gcc -O2 -o "$REPO/tools/flood" "$REPO/tools/flood.c"
gcc -O2 -o "$REPO/tools/slopelimit" "$REPO/tools/slopelimit.c"
WPLIB=/opt/wp-dl/worldpainter/lib
javac -nowarn --release 17 -cp "$(ls $WPLIB/*.jar | tr '\n' ':')" -d "$REPO/tools/wphelper/classes" "$REPO/tools/wphelper/stw/Paint.java"
VMO=/opt/wp-dl/worldpainter/wpscript.vmoptions
grep -q -- "-Xmx" "$VMO" || echo "-Xmx10g" >> "$VMO"
grep -q wphelper "$VMO" || echo "-classpath/a $REPO/tools/wphelper/classes" >> "$VMO"
echo "helpers built"
