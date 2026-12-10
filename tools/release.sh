#!/bin/bash
# Upload world zip parts as a GitHub release.  bash tools/release.sh <parts_dir> <tag> <notes.md>
set -euo pipefail
DIR=$1; TAG=$2; NOTES=$3; REPO=slippybanana333/super-tuff-world
API=https://api.github.com/repos/$REPO
BODY=$(python3 -c "import json,sys; print(json.dumps({'tag_name': sys.argv[1], 'name': 'Super Tuff World ' + sys.argv[1], 'body': open(sys.argv[2]).read(), 'target_commitish': 'claude/world-layout-1796846006', 'prerelease': True}))" "$TAG" "$NOTES")
ID=$(curl -sS -X POST -H "Accept: application/vnd.github+json" -H "Content-Type: application/json" "$API/releases" -d "$BODY" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('id') or d)")
[[ "$ID" =~ ^[0-9]+$ ]] || { echo "release create failed: $ID"; exit 1; }
echo "release id $ID"
for f in "$DIR"/*.zip "$DIR"/SHA256SUMS.txt; do
  n=$(basename "$f")
  for try in 1 2 3 4; do
    code=$(curl -sS -o /tmp/upl.json -w "%{http_code}" -X POST -H "Content-Type: application/octet-stream" \
      --data-binary @"$f" "https://uploads.github.com/repos/$REPO/releases/$ID/assets?name=$n") || code=000
    [ "$code" = 201 ] && { echo "uploaded $n"; break; }
    echo "upload $n failed ($code), retry $try"; sleep $((try * 15))
  done
done
