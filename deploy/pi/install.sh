#!/usr/bin/env bash
# One-time setup on the Raspberry Pi (Raspberry Pi OS / Debian). Run from this folder:
#   sudo ./install.sh
set -euo pipefail
cd "$(dirname "$0")"

apt-get update
apt-get install -y curl jq caddy

id photosite >/dev/null 2>&1 || useradd --system --home /srv/photo-site --shell /usr/sbin/nologin photosite
mkdir -p /srv/photo-site/releases
chown -R photosite:photosite /srv/photo-site
chmod 755 /srv/photo-site

install -m 755 update-site.sh /usr/local/bin/update-site.sh
install -m 644 photo-site-update.service photo-site-update.timer /etc/systemd/system/
install -m 644 Caddyfile /etc/caddy/Caddyfile

systemctl daemon-reload
systemctl enable --now photo-site-update.timer
sudo -u photosite /usr/local/bin/update-site.sh || echo "No release yet: push a tag like v1.0.0 first."
systemctl reload caddy || systemctl restart caddy

echo "Done. Logs: journalctl -u photo-site-update -f"
