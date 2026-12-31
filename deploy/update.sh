#!/usr/bin/env bash
# Runs inside the container every hour. If GitHub has new code, it gets it, sets it up and builds the page again.
set -euo pipefail

git -C /opt/ha-ute-usage pull -q --ff-only
git -C /opt/home-usage pull -q --ff-only
# provision.sh writes this file last, so a try that failed halfway is made again the next hour
if [ "$(git -C /opt/ha-ute-usage rev-parse HEAD) $(git -C /opt/home-usage rev-parse HEAD)" = "$(cat /opt/deployed 2>/dev/null)" ]; then
  exit 0
fi
echo "New code"
exec /opt/home-usage/deploy/provision.sh
