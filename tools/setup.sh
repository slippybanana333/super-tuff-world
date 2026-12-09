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
