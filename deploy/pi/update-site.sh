#!/usr/bin/env bash
# Downloads the newest GitHub Release of the site and switches to it if it is new.
# Run by photo-site-update.timer. Keeps the last 3 versions for quick rollback.
set -euo pipefail

REPO="${REPO:-costuff/photography-portfolio}"
ROOT="${ROOT:-/srv/photo-site}"
KEEP="${KEEP:-3}"

api="${API:-https://api.github.com/repos/${REPO}/releases/latest}"
json="$(curl -fsSL -H 'Accept: application/vnd.github+json' "$api")"
tag="$(printf '%s' "$json" | jq -r '.tag_name')"
[ -n "$tag" ] && [ "$tag" != "null" ] || { echo "no release found"; exit 0; }

current="$(cat "$ROOT/current/VERSION" 2>/dev/null || true)"
if [ "$tag" = "$current" ]; then
  exit 0
fi

asset() { printf '%s' "$json" | jq -r --arg n "$1" '.assets[] | select(.name == $n) | .browser_download_url'; }
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
curl -fsSL -o "$tmp/site.tar.gz" "$(asset site.tar.gz)"
curl -fsSL -o "$tmp/site.tar.gz.sha256" "$(asset site.tar.gz.sha256)"
echo "$(cat "$tmp/site.tar.gz.sha256")  $tmp/site.tar.gz" | sha256sum -c --quiet

dest="$ROOT/releases/$tag"
rm -rf "$dest.partial"; mkdir -p "$dest.partial"
tar -xzf "$tmp/site.tar.gz" -C "$dest.partial"
rm -rf "$dest"; mv "$dest.partial" "$dest"

# atomic switch: the web server always sees either the old or the new version
ln -sfn "$dest" "$ROOT/current.new" && mv -T "$ROOT/current.new" "$ROOT/current"
echo "deployed $tag (was ${current:-none})"

# keep only the newest $KEEP releases (by version number), never the live one
live="$(readlink -f "$ROOT/current")"
for old in $(ls -1 "$ROOT/releases" | sort -rV | tail -n +"$((KEEP + 1))"); do
  [ "$(readlink -f "$ROOT/releases/$old")" = "$live" ] || rm -rf "${ROOT:?}/releases/$old"
done
