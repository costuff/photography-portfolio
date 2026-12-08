#!/usr/bin/env bash
# Keeps the live site up to date. Run by photo-site-update.timer every 2 minutes as
# user photosite. Settings come from /etc/photo-site.conf (see enable-drive.sh).
#
# Two modes:
#  - Release only (default): downloads the newest GitHub Release (site.tar.gz) and
#    switches to it.
#  - Drive (SMB_SHARE set): copies Photography/Website from the Mac mini's share with
#    smbclient (guest, read-only, only new or changed files), takes the code of the
#    newest release tag and builds the site here with Hugo. Rebuilds when the drive
#    changes or a new release comes out. If the drive is unreachable, nothing changes.
#
# Either way the switch is atomic and the last $KEEP versions stay for rollback.
set -euo pipefail

CONF="${CONF:-/etc/photo-site.conf}"
# shellcheck disable=SC1090
[ -r "$CONF" ] && . "$CONF"

REPO="${REPO:-costuff/photography-portfolio}"
ROOT="${ROOT:-/srv/photo-site}"            # Caddy serves $ROOT/current
DATA_DIR="${DATA_DIR:-$ROOT}"              # releases, copy of the drive, Hugo caches
KEEP="${KEEP:-2}"
SMB_SHARE="${SMB_SHARE:-}"                 # e.g. //100.87.181.107/ExtHDD-8TB
SMB_DIR="${SMB_DIR:-Photography/Website}"
CONTENT_DIR="${CONTENT_DIR:-}"             # alternative to SMB: a local folder
SETTLE_SECONDS="${SETTLE_SECONDS:-120}"    # wait until the drive has been quiet this long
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

mkdir -p "$DATA_DIR"
# one update at a time (the timer and a manual run must not share the copy of the drive)
exec 9>"$DATA_DIR/.lock"
flock -n 9 || { log "another update is running, skipping"; exit 0; }

current="$(cat "$ROOT/current/VERSION" 2>/dev/null || true)"
releases="$DATA_DIR/releases"
mkdir -p "$releases"
# work next to the releases: same disk (hard links, no copying), not in RAM-backed /tmp
tmp="$(mktemp -d "$DATA_DIR/.work.XXXXXX")"; trap 'rm -rf "$tmp"' EXIT

switch_to() { # $1 = folder with the built site, $2 = version name
  local dest="$releases/$2" live old
  echo "$2" > "$1/VERSION"
  [ -d "$ROOT/current/" ] && python3 "$HELPER" dedupe "$1" "$ROOT/current/"
  rm -rf "$dest"; mv "$1" "$dest"
  ln -sfn "$dest" "$ROOT/current.new" && mv -T "$ROOT/current.new" "$ROOT/current"
  log "deployed $2 (was ${current:-none})"
  # keep only the newest $KEEP versions, never the live one
  live="$(readlink -f "$ROOT/current")"
  for old in $(ls -1t "$releases" | tail -n +"$((KEEP + 1))"); do
    [ "$(readlink -f "$releases/$old")" = "$live" ] || rm -rf "${releases:?}/$old"
  done
  log "disk used: $(du -sh "$DATA_DIR" | cut -f1) in $DATA_DIR ($(du -sh "$releases" | cut -f1) releases)"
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
from_drive() {
  local copy="$DATA_DIR/drive-copy" src="$DATA_DIR/code" rc=0
  if [ -n "$SMB_SHARE" ]; then
    python3 "$HELPER" smb-sync "$SMB_SHARE" "$SMB_DIR" "$copy" "$SETTLE_SECONDS" || rc=$?
  elif timeout 30 ls -A "$CONTENT_DIR" >/dev/null 2>&1; then
    newest="$(python3 "$HELPER" newest "$CONTENT_DIR")"
    if [ $(( $(date +%s) - newest )) -lt "$SETTLE_SECONDS" ]; then rc=10; else
      mkdir -p "$copy"
      rsync -rt --delete --exclude '.*' --exclude '_*' "$CONTENT_DIR/" "$copy/"
    fi
  else
    rc=11
  fi
  case "$rc" in
    0) ;;
    10) log "the drive changed less than ${SETTLE_SECONDS}s ago, waiting for it to settle"; exit 0 ;;
    11) if [ -d "$copy" ]; then log "drive not reachable, using the last copy"
        else log "drive not reachable and never copied yet, using the release as is"; from_release; return; fi ;;
    *) exit "$rc" ;;
  esac

  # code: the newest release tag, from a local clone
  if [ ! -d "$src/.git" ]; then
    git clone -q "https://github.com/${REPO}.git" "$src"
  fi
  git -C "$src" fetch -q --tags --force origin
  git -C "$src" rev-parse -q --verify "refs/tags/$tag^{commit}" >/dev/null \
    || { log "tag $tag not found in the repository"; exit 1; }

  local hash version
  hash="$(python3 "$HELPER" hash "$copy")"
  version="${tag}+${hash:0:10}"
  [ "$version" = "$current" ] && return 0

  mkdir "$tmp/src"
  git -C "$src" archive "$tag" | tar -x -C "$tmp/src"
  python3 "$HELPER" apply "$copy" "$tmp/src"
  # resized images are kept in hugo-resources, so only new photos get processed
  HUGO_RESOURCEDIR="$DATA_DIR/hugo-resources" "$HUGO" --quiet --gc --minify \
    --cacheDir "$DATA_DIR/hugo-cache" -s "$tmp/src" -d "$tmp/site"
  switch_to "$tmp/site" "$version"
}

if [ -n "$SMB_SHARE" ] || [ -n "$CONTENT_DIR" ]; then from_drive; else from_release; fi
