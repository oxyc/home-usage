#!/usr/bin/env bash
# Runs inside the container as root: the first time from install.sh, later from update.sh when there is new code.
# Running it again is safe.
set -euo pipefail

# Home routers don't always answer when they are asked for an address, and then the job can't find UTE
install -d /etc/systemd/resolved.conf.d
printf '[Resolve]\nDNS=1.1.1.1 9.9.9.9\nDomains=~.\n' >/etc/systemd/resolved.conf.d/home-usage.conf
systemctl restart systemd-resolved

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ca-certificates git python3-venv sqlite3 tzdata
# Debian's aiohttp is too old for ha-ute-usage
[ -d /opt/venv ] || python3 -m venv /opt/venv
/opt/venv/bin/pip install -q --upgrade --disable-pip-version-check aiohttp certifi

# UTE's hours are in Uruguay's time
ln -sf /usr/share/zoneinfo/America/Montevideo /etc/localtime

for repo in ha-ute-usage home-usage; do
  [ -d "/opt/$repo" ] || git clone -q "https://github.com/oxyc/$repo" "/opt/$repo"
done

id usage >/dev/null 2>&1 ||
  useradd --system --user-group --no-create-home --home-dir /var/lib/home-usage --shell /usr/sbin/nologin usage
install -d -m 0750 /var/lib/home-usage
chown -R usage: /var/lib/home-usage
# The login goes here. New files get the group of the folder, so the job can read them and nobody else can.
install -d -o root -g usage -m 2750 /etc/home-usage

cd /opt/home-usage/deploy
install -m 0644 ./*.service ./*.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable -q --now home-usage.timer home-usage-code.timer
systemctl start --no-block home-usage.service
echo "$(git -C /opt/ha-ute-usage rev-parse HEAD) $(git -C /opt/home-usage rev-parse HEAD)" >/opt/deployed
