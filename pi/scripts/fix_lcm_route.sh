#!/bin/bash
set -e
install -m644 /home/mbot/lcm-multicast-route.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now lcm-multicast-route.service
systemctl restart mbot-lcm-serial mbot-bridge mbot-ros-bridge
sleep 4
ip route | grep 224
systemctl is-active mbot-lcm-serial mbot-bridge mbot-ros-bridge
