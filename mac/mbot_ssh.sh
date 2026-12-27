#!/bin/bash
# SSH into the MBot (mbot330-uniq) over whichever link works.
#
#   ./mbot_ssh.sh                 auto: cable -> home Wi-Fi -> school Wi-Fi
#   ./mbot_ssh.sh eth|home|school force one route
#   ./mbot_ssh.sh [mode] <cmd...> run a command instead of a shell
#                                 (e.g. ./mbot_ssh.sh ~/mbot_ros/teleop.sh)
#
# School (eduroam) IPs change, so every successful login caches the Pi's
# current Wi-Fi IP in ~/.mbot_last_ip; "school" tries that first.

USER_NAME=mbot
SSH_OPTS="-o StrictHostKeyChecking=accept-new"
ETH_IP=192.168.2.2
MDNS=mbot330-uniq.local
SCHOOL_DEFAULT=35.3.21.202
CACHE="$HOME/.mbot_last_ip"

reachable() { nc -z -G 2 "$1" 22 >/dev/null 2>&1; }

try_eth() {
  # Make sure the Mac has its 192.168.2.1 address on the USB LAN adapter.
  if ifconfig en7 2>/dev/null | grep -q 'status: active'; then
    ifconfig en7 | grep -q 'inet 192.168.2.1 ' ||
      { echo "Adding 192.168.2.1 to en7 (sudo)..." >&2; sudo ifconfig en7 alias 192.168.2.1 255.255.255.0; }
  fi
  reachable "$ETH_IP" && HOST=$ETH_IP && VIA="Ethernet"
}
try_home() { reachable "$MDNS" && HOST=$MDNS && VIA="Wi-Fi (mDNS)"; }
try_school() {
  for ip in $(cat "$CACHE" 2>/dev/null) $SCHOOL_DEFAULT; do
    reachable "$ip" && HOST=$ip && VIA="Wi-Fi ($ip)" && return 0
  done
  return 1
}

MODE=auto
case "$1" in eth|home|school|auto) MODE=$1; shift ;; esac

HOST=""
case $MODE in
  eth)    try_eth ;;
  home)   try_home ;;
  school) try_school || try_home ;;
  auto)   try_eth || try_home || try_school ;;
esac

if [ -z "$HOST" ]; then
  echo "MBot not reachable ($MODE). Checks:" >&2
  echo "  - Pi powered and booted (~60 s)?" >&2
  echo "  - Cable: is en7 active?  ifconfig en7 | grep status" >&2
  echo "  - Wi-Fi: Pi and Mac on the same network? (eduroam may block mDNS/peer traffic)" >&2
  exit 1
fi

echo "→ mbot via $VIA" >&2

# Cache the Pi's Wi-Fi IP in the background for next time.
( ssh $SSH_OPTS -o BatchMode=yes -o ConnectTimeout=4 "$USER_NAME@$HOST" \
    "ip -4 -o addr show wlan0 | awk '{print \$4}' | cut -d/ -f1" 2>/dev/null |
  grep -E '^[0-9.]+$' > "$CACHE.tmp" && [ -s "$CACHE.tmp" ] && mv "$CACHE.tmp" "$CACHE" ) &

if [ $# -gt 0 ]; then
  exec ssh $SSH_OPTS -t "$USER_NAME@$HOST" "$@"
else
  exec ssh $SSH_OPTS "$USER_NAME@$HOST"
fi
