#!/bin/bash
# sudo ~/fix_ros_on_network_change.sh
# ROS 2 nodes that start before Wi-Fi/Ethernet come up lose discovery when the network changes.
# This NetworkManager hook restarts them whenever an interface comes up or goes down.
set -e
cat > /etc/NetworkManager/dispatcher.d/90-mbot-ros-restart <<"HOOK"
#!/bin/bash
case "$2" in up|down)
  case "$1" in wlan0|eth0)
    sleep 2
    systemctl try-restart mbot-ros-bridge.service esp32-io.service ;;
  esac ;;
esac
HOOK
chmod 755 /etc/NetworkManager/dispatcher.d/90-mbot-ros-restart
echo "installed: /etc/NetworkManager/dispatcher.d/90-mbot-ros-restart"
