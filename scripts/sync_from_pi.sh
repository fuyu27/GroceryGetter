#!/bin/bash
# Pull the latest robot-side code from the Pi into this repo.
#   ./scripts/sync_from_pi.sh [host]   (default: tries cable, then mbot330-uniq.local)
set -e
cd "$(dirname "$0")/.."
HOST=${1:-}
if [ -z "$HOST" ]; then
  for h in 192.168.2.2 mbot330-uniq.local $(cat ~/.mbot_last_ip 2>/dev/null); do
    nc -z -G 2 "$h" 22 2>/dev/null && HOST=$h && break
  done
fi
[ -z "$HOST" ] && { echo "Pi not reachable"; exit 1; }
P="mbot@$HOST"
echo "Syncing from $P"
OPTS=(-az --exclude='*.bak*' --exclude='__pycache__')

rsync "${OPTS[@]}" --include='*.py' --include='*.sh' --include='*.service' --exclude='*' \
  "$P:mbot_ros/" pi/mbot_ros/
rsync "${OPTS[@]}" --include='*.sh' --include='*.ino' --exclude='*' "$P:esp32_io/" esp32_io/
mkdir -p pi/scripts
rsync "${OPTS[@]}" "$P:setup_home_wifi.sh" "$P:fix_lcm_route.sh" "$P:flash_pico.sh" \
  "$P:lcm-multicast-route.service" "$P:fix_ros_on_network_change.sh" "$P:gg_test.py" "$P:gg_solenoid.py" pi/scripts/ 2>/dev/null || true

# Firmware: the fork's changed source files + a diff against upstream.
mkdir -p firmware/src
ssh "$P" 'cd ~/mbot_firmware && git diff -- . ":!lib/pico-sdk"' > firmware/mbot_firmware_changes.diff
for f in $(ssh "$P" 'cd ~/mbot_firmware && git diff --name-only -- src include'); do
  rsync -a "$P:mbot_firmware/$f" "firmware/$f"
done
ssh "$P" 'cd ~/mbot_lcm_base 2>/dev/null && git diff' > firmware/mbot_lcm_base_changes.diff || true

echo "Done. Review with: git status && git diff"
