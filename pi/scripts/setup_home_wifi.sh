#!/bin/bash
# Add a home Wi-Fi network to NetworkManager (autoconnect, keeps eduroam + static eth0).
set -e
read -rp "Home Wi-Fi name (SSID): " SSID
read -rsp "Wi-Fi password: " PSK; echo
nmcli connection delete home-wifi >/dev/null 2>&1 || true
nmcli connection add type wifi ifname wlan0 con-name home-wifi ssid "$SSID" \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$PSK" \
  connection.autoconnect yes connection.autoconnect-priority 10
nmcli connection up home-wifi
sleep 3
echo; ip -4 -br addr show wlan0
ping -c2 -W2 8.8.8.8 | tail -1
