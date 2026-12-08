#!/usr/bin/env bash
# Setup on the Raspberry Pi (Raspberry Pi OS / Debian). Run from this folder:
#   sudo ./install.sh
# Safe to run again after a git pull: it updates the scripts and keeps your settings.
# To take the photos and stories from the Mac mini's drive, run enable-drive.sh afterwards.
set -euo pipefail
cd "$(dirname "$0")"

apt-get update
apt-get install -y curl jq caddy git rsync python3 python3-pil

id photosite >/dev/null 2>&1 || useradd --system --home /srv/photo-site --shell /usr/sbin/nologin photosite
mkdir -p /srv/photo-site/releases
chown -R photosite:photosite /srv/photo-site
chmod 755 /srv/photo-site

install -m 755 update-site.sh /usr/local/bin/update-site.sh
install -D -m 755 site-content.py /usr/local/lib/photo-site/site-content.py
install -m 644 photo-site-update.service photo-site-update.timer /etc/systemd/system/
# Keep a Caddyfile that is already set up for the site (e.g. changed to :8080).
if ! grep -qs /srv/photo-site /etc/caddy/Caddyfile; then
  install -m 644 Caddyfile /etc/caddy/Caddyfile
fi

systemctl daemon-reload
systemctl enable --now photo-site-update.timer
sudo -u photosite /usr/local/bin/update-site.sh || echo "Update failed, see the message above."
systemctl reload caddy || systemctl restart caddy

echo "Done. Logs: journalctl -u photo-site-update -f"
