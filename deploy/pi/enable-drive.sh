#!/usr/bin/env bash
# One-time: take the photos and stories from the Mac mini's drive
# (share ExtHDD-8TB, folder Photography/Website). The Pi reads it as guest with
# smbclient and keeps a copy of only the photos and texts; it never writes to the drive.
# Run after install.sh, from this folder:
#   sudo ./enable-drive.sh
# Safe to run again.
set -euo pipefail
cd "$(dirname "$0")"

SMB_SHARE="${SMB_SHARE:-//100.87.181.107/ExtHDD-8TB}"
SMB_DIR="${SMB_DIR:-Photography/Website}"
HUGO_VERSION=0.152.2
HUGO_SHA256=b95c171fdf60f1c74166820ac6533453fda8e53a1f5cf602d748f67b3a1a6835 # linux-arm64 .deb

apt-get install -y smbclient

# Hugo, the same version GitHub uses to build the releases
if ! hugo version 2>/dev/null | grep -q "v${HUGO_VERSION}.*extended"; then
  deb="$(mktemp --suffix=.deb)"
  curl -fsSL -o "$deb" "https://github.com/gohugoio/hugo/releases/download/v${HUGO_VERSION}/hugo_extended_${HUGO_VERSION}_linux-arm64.deb"
  echo "${HUGO_SHA256}  $deb" | sha256sum -c --quiet
  dpkg -i "$deb"; rm -f "$deb"
fi

# An earlier version mounted the share with the kernel (fails: macOS guest + signing). Remove it.
if [ -e /etc/systemd/system/mnt-exthdd.automount ] || [ -e /etc/systemd/system/mnt-exthdd.mount ]; then
  systemctl disable --now mnt-exthdd.automount 2>/dev/null || true
  systemctl stop mnt-exthdd.mount 2>/dev/null || true
  rm -f /etc/systemd/system/mnt-exthdd.automount /etc/systemd/system/mnt-exthdd.mount
  systemctl daemon-reload; systemctl reset-failed 2>/dev/null || true
  rmdir /mnt/exthdd 2>/dev/null || true
fi

if ! sudo -u photosite timeout 60 smbclient "$SMB_SHARE" -U 'guest%' -m SMB3 -c "cd \"$SMB_DIR\"; ls" >/dev/null; then
  echo "Could not open $SMB_DIR on $SMB_SHARE. Check that the Mac mini is on,"
  echo "the drive is connected and shared with guest access."
  exit 1
fi
echo "Drive reachable: $SMB_SHARE/$SMB_DIR"

cat > /etc/photo-site.conf <<EOF
# Read by /usr/local/bin/update-site.sh. Delete this file to go back to plain releases.
SMB_SHARE=$SMB_SHARE
SMB_DIR=$SMB_DIR
# Where the copy of the drive, the Hugo caches and the releases live.
# To use an external disk: stop the timer, move the folder, change this line (README).
DATA_DIR=/srv/photo-site
EOF
chmod 644 /etc/photo-site.conf

echo "Building the site with the drive's content (the first time can take a few minutes)..."
sudo -u photosite SETTLE_SECONDS=0 /usr/local/bin/update-site.sh
echo "Done. Logs: journalctl -u photo-site-update -f"
