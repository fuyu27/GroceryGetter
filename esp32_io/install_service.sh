#!/bin/bash
# sudo ~/esp32_io/install_service.sh
set -e
install -m644 /home/mbot/mbot_ros/esp32-io.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now esp32-io.service
sleep 4; systemctl is-active esp32-io; journalctl -u esp32-io -n 5 --no-pager
