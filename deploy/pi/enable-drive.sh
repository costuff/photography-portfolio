#!/usr/bin/env bash
# One-time: take the photos and stories from the Mac mini's drive
# (share ExtHDD-8TB, folder Photography/Website), connected as guest and read-only.
# Run after install.sh, from this folder:
#   sudo ./enable-drive.sh
# Safe to run again.
set -euo pipefail
cd "$(dirname "$0")"

HUGO_VERSION=0.152.2
HUGO_SHA256=b95c171fdf60f1c74166820ac6533453fda8e53a1f5cf602d748f67b3a1a6835 # linux-arm64 .deb

apt-get install -y cifs-utils

# Hugo, the same version GitHub uses to build the releases
if ! hugo version 2>/dev/null | grep -q "v${HUGO_VERSION}.*extended"; then
  deb="$(mktemp --suffix=.deb)"
  curl -fsSL -o "$deb" "https://github.com/gohugoio/hugo/releases/download/v${HUGO_VERSION}/hugo_extended_${HUGO_VERSION}_linux-arm64.deb"
  echo "${HUGO_SHA256}  $deb" | sha256sum -c --quiet
  dpkg -i "$deb"; rm -f "$deb"
fi

mkdir -p /mnt/exthdd
install -m 644 mnt-exthdd.mount mnt-exthdd.automount /etc/systemd/system/
systemctl daemon-reload
# start clean, so changed mount options take effect
umount /mnt/exthdd 2>/dev/null || true
systemctl reset-failed mnt-exthdd.mount 2>/dev/null || true
systemctl enable mnt-exthdd.automount
systemctl restart mnt-exthdd.automount

if ! timeout 40 ls /mnt/exthdd/Photography/Website >/dev/null; then
  echo "Could not open Photography/Website on the drive. Check that the Mac mini is on,"
  echo "the drive is connected and shared as ExtHDD-8TB with guest access."
  echo "Details: journalctl -u mnt-exthdd.mount, or try: sudo ./test-mount.sh"
  exit 1
fi
echo "Drive connected: $(ls /mnt/exthdd/Photography/Website | wc -l) items in Photography/Website."

cat > /etc/photo-site.conf <<'EOF'
# Read by /usr/local/bin/update-site.sh. Delete this file to go back to plain releases.
CONTENT_DIR=/mnt/exthdd/Photography/Website
MOUNT_POINT=/mnt/exthdd
EOF
chmod 644 /etc/photo-site.conf

echo "Building the site with the drive's content (the first time can take a few minutes)..."
sudo -u photosite /usr/local/bin/update-site.sh
echo "Done. Logs: journalctl -u photo-site-update -f"
