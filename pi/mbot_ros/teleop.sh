#!/bin/bash
# Drive the MBot from this terminal: ssh mbot@192.168.2.2 ~/mbot_ros/teleop.sh
source /opt/ros/jazzy/setup.bash
exec python3 "$(dirname "$0")/teleop_key.py"
