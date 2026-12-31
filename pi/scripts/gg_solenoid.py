# Open the solenoid (ESP32 out0) for N seconds, then close it.   python3 ~/gg_solenoid.py [secs]
import os, sys, time
os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "LOCALHOST"
import rclpy
from std_msgs.msg import Float32
secs = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
rclpy.init(); n = rclpy.create_node("gg_solenoid"); p = n.create_publisher(Float32, "esp32/out0", 10)
t = time.time()
while p.get_subscription_count() == 0 and time.time() - t < 5: time.sleep(0.05)
if p.get_subscription_count() == 0:
    sys.exit("esp32_io node not found (is the esp32-io service running?)")
try:
    p.publish(Float32(data=1.0)); print("solenoid ON"); time.sleep(secs)
finally:
    for _ in range(5): p.publish(Float32(data=0.0)); time.sleep(0.05)
    print("solenoid off"); n.destroy_node(); rclpy.shutdown()
