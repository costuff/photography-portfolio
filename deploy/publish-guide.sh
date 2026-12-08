#!/usr/bin/env bash
# Copies docs/content-guide.md to the drive as Photography/Website/HOWTO.md, so the guide
# next to your photos is always the same as the one in the repo. Run from the Mac:
#   deploy/publish-guide.sh
set -euo pipefail
cd "$(dirname "$0")/.."
guide=docs/content-guide.md
mounted="/Volumes/ExtHDD-8TB/Photography/Website"          # share mounted in Finder
MINI="${MINI:-100.87.181.107}"                             # or straight on the Mac mini
on_mini="/Volumes/Expansion/ExtHDD-8TB/Photography/Website"

if [ -d "$mounted" ]; then
  cp "$guide" "$mounted/HOWTO.md"
  echo "HOWTO.md updated in $mounted"
else
  ssh "$MINI" "cat > '$on_mini/HOWTO.md'" < "$guide"
  echo "HOWTO.md updated on the Mac mini ($on_mini)"
fi
