#!/usr/bin/env bash
# Sets up the container on the server the first time, and sends it a changed config.json or icons/. Everything else
# updates by itself. Running it again is safe. Usage: deploy/install.sh root@<server>
#
# The empty Debian container, its backups and the address come from https://github.com/oxyc/homelab
# (incus_apps and ts_serve_folder).
set -euo pipefail
cd "$(dirname "$0")/.."

host=${1:?usage: deploy/install.sh root@<server>}
in_container() { ssh "$host" incus exec home-usage -T -- "$@"; }
send() { COPYFILE_DISABLE=1 tar -cf - "$@" | in_container tar -C /var/lib/home-usage --no-same-owner -xf -; }

# The container puts the finished page in the folder that Tailscale serves
ssh "$host" 'install -d -m 0700 /srv/home-usage
  incus config device list home-usage | grep -qx www ||
  incus config device add home-usage www disk source=/srv/home-usage path=/srv/www shift=true'

in_container mkdir -p /var/lib/home-usage
mkdir -p icons
send config.json icons
# Only the first time. After that the server has the newest data.
in_container test -e /var/lib/home-usage/usage.db || send usage.db

in_container bash -s <deploy/provision.sh

echo "Done. If it has no UTE login yet:"
echo "  ssh -t $host incus exec home-usage -t -- /opt/venv/bin/python /opt/home-usage/pull_ute.py --login"
echo "And for water, if config.json has \"ose\":"
echo "  ssh -t $host incus exec home-usage -t -- python3 /opt/home-usage/pull_ose.py --login"
echo "Update now instead of in the morning:"
echo "  ssh $host incus exec home-usage -- systemctl start home-usage"
