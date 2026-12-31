#!/bin/bash
# Usage: sudo ~/flash_pico.sh [file.uf2]   (default: two-servo build)
# Also installs a udev rule so picotool works without sudo from now on.
set -e
UF2=${1:-/home/mbot/mbot_classic_2servo_2026-12-18.uf2}
echo SUBSYSTEM==\"usb\", ATTRS{idVendor}==\"2e8a\", ATTRS{idProduct}==\"0003\", MODE=\"0666\" > /etc/udev/rules.d/51-pico-bootsel.rules
udevadm control --reload-rules && udevadm trigger
if ! lsusb | grep -q 2e8a:0003; then
  python3 -c "import serial; serial.Serial(\"/dev/mbot_tty\",1200).close()" || true
  sleep 3
fi
picotool load "$UF2"
picotool reboot
sleep 6
ls -l /dev/mbot_tty /dev/mbot_lcm
systemctl restart mbot-lcm-serial mbot-bridge mbot-ros-bridge
sleep 3; systemctl is-active mbot-lcm-serial mbot-bridge mbot-ros-bridge
