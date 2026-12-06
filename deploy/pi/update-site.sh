#!/usr/bin/env bash
# Keeps the live site up to date. Run by photo-site-update.timer every 2 minutes.
#
# Two modes:
#  - Release only (default): downloads the newest GitHub Release (site.tar.gz) and
#    switches to it.
#  - Drive (CONTENT_DIR set in /etc/photo-site.conf, see enable-drive.sh): takes the
#    code of the newest release tag, adds the photos and stories from the drive and
#    builds the site here with Hugo. Rebuilds when the drive changes or a new release
#    comes out. If the drive is unreachable it keeps using the last copy it made.
#
# Either way the switch is atomic and the last $KEEP versions stay for rollback.
set -euo pipefail

CONF="${CONF:-/etc/photo-site.conf}"
# shellcheck disable=SC1090
[ -r "$CONF" ] && . "$CONF"

REPO="${REPO:-costuff/photography-portfolio}"
ROOT="${ROOT:-/srv/photo-site}"
KEEP="${KEEP:-3}"
CONTENT_DIR="${CONTENT_DIR:-}"          # e.g. /mnt/exthdd/Photography/Website
MOUNT_POINT="${MOUNT_POINT:-$CONTENT_DIR}" # e.g. /mnt/exthdd
SETTLE_SECONDS="${SETTLE_SECONDS:-120}" # wait until the drive has been quiet this long
REQUIRE_MOUNT="${REQUIRE_MOUNT:-1}"     # 0 only for testing with a plain folder
HELPER="${HELPER:-/usr/local/lib/photo-site/site-content.py}"
HUGO="${HUGO:-hugo}"
API="${API:-https://api.github.com/repos/${REPO}/releases/latest}"

log() { echo "$*"; }

# ---- newest release tag -------------------------------------------------------
json="$(curl -sSL -H 'Accept: application/vnd.github+json' -w '\n%{http_code}' "$API")"
code="${json##*$'\n'}"; json="${json%$'\n'*}"
if [ "$code" = 404 ]; then log "no release yet: push a tag like v1.0.0"; exit 0; fi
[ "$code" = 200 ] || { log "GitHub API answered $code, trying again later"; exit 0; }
tag="$(printf '%s' "$json" | jq -r '.tag_name')"
[ -n "$tag" ] && [ "$tag" != "null" ] || { log "no release found"; exit 0; }

current="$(cat "$ROOT/current/VERSION" 2>/dev/null || true)"
# work next to the releases: same disk (no copying when switching), not in RAM-backed /tmp
mkdir -p "$ROOT/releases"
tmp="$(mktemp -d "$ROOT/.work.XXXXXX")"; trap 'rm -rf "$tmp"' EXIT

switch_to() { # $1 = folder with the built site, $2 = version name
  local dest="$ROOT/releases/$2"
  echo "$2" > "$1/VERSION"
  rm -rf "$dest"; mv "$1" "$dest"
  ln -sfn "$dest" "$ROOT/current.new" && mv -T "$ROOT/current.new" "$ROOT/current"
  log "deployed $2 (was ${current:-none})"
  # keep only the newest $KEEP versions, never the live one
  local live old
  live="$(readlink -f "$ROOT/current")"
  for old in $(ls -1t "$ROOT/releases" | grep -v '\.partial$' | tail -n +"$((KEEP + 1))"); do
    [ "$(readlink -f "$ROOT/releases/$old")" = "$live" ] || rm -rf "${ROOT:?}/releases/$old"
  done
}

# ---- release only ---------------------------------------------------------------
from_release() {
  [ "$tag" = "$current" ] && return 0
  asset() { printf '%s' "$json" | jq -r --arg n "$1" '.assets[] | select(.name == $n) | .browser_download_url'; }
  curl -fsSL -o "$tmp/site.tar.gz" "$(asset site.tar.gz)"
  curl -fsSL -o "$tmp/site.tar.gz.sha256" "$(asset site.tar.gz.sha256)"
  echo "$(cat "$tmp/site.tar.gz.sha256")  $tmp/site.tar.gz" | sha256sum -c --quiet
  mkdir "$tmp/site"
  tar -xzf "$tmp/site.tar.gz" -C "$tmp/site"
  switch_to "$tmp/site" "$tag"
}

# ---- drive ----------------------------------------------------------------------
drive_reachable() {
  timeout 30 ls -A "$CONTENT_DIR" >/dev/null 2>&1 || return 1
  [ "$REQUIRE_MOUNT" = 0 ] || mountpoint -q "$MOUNT_POINT"
}

from_drive() {
  local cache="$ROOT/drive-copy" src="$ROOT/code"
  if drive_reachable; then
    local newest now
    newest="$(timeout 60 python3 "$HELPER" newest "$CONTENT_DIR")"
    now="$(date +%s)"
    if [ $((now - newest)) -lt "$SETTLE_SECONDS" ]; then
      log "the drive changed less than ${SETTLE_SECONDS}s ago, waiting for it to settle"
      exit 0
    fi
    mkdir -p "$cache"
    rsync -rt --delete --exclude '.*' --exclude '_*' "$CONTENT_DIR/" "$cache/"
  elif [ -d "$cache" ]; then
    log "drive not reachable, using the last copy"
  else
    log "drive not reachable and never copied yet, using the release as is"
    from_release; return
  fi

  # code: the newest release tag, from a local clone
  if [ ! -d "$src/.git" ]; then
    git clone -q "https://github.com/${REPO}.git" "$src"
  fi
  git -C "$src" fetch -q --tags --force origin
  git -C "$src" rev-parse -q --verify "refs/tags/$tag^{commit}" >/dev/null \
    || { log "tag $tag not found in the repository"; exit 1; }

  local hash version
  hash="$(python3 "$HELPER" hash "$cache")"
  version="${tag}+${hash:0:10}"
  [ "$version" = "$current" ] && return 0

  mkdir "$tmp/src"
  git -C "$src" archive "$tag" | tar -x -C "$tmp/src"
  python3 "$HELPER" apply "$cache" "$tmp/src"
  HUGO_RESOURCEDIR="$ROOT/hugo-resources" "$HUGO" --quiet --gc --minify \
    --cacheDir "$ROOT/hugo-cache" -s "$tmp/src" -d "$tmp/site"
  switch_to "$tmp/site" "$version"
}

if [ -n "$CONTENT_DIR" ]; then from_drive; else from_release; fi
