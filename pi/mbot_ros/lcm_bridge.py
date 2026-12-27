#!/usr/bin/env python3
"""
ROS 2 <-> MBot LCM bridge.

  /cmd_vel       geometry_msgs/Twist   -> LCM MBOT_VEL_CMD   (linear.x, angular.z)
  /flywheel_cmd  std_msgs/Float32      -> LCM MBOT_SERVO_CMD (-1..1, + = intake; counter-rotating pair)
  /claw_cmd      std_msgs/Bool         -> (placeholder: logged until the solenoid is wired)
  /odom          nav_msgs/Odometry     <- LCM MBOT_ODOMETRY + MBOT_VEL

Safety: if no /cmd_vel arrives for `cmd_timeout` seconds (default 0.5) the robot is
stopped once. Set cmd_timeout:=0.0 to get latching behaviour (e.g. for
teleop_twist_keyboard). Flywheels stop on their own in firmware after 250 ms.
"""
import math
import threading
import time

import lcm
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from std_msgs.msg import Bool, Float32
from mbot_lcm_msgs.twist2D_t import twist2D_t
from mbot_lcm_msgs.mbot_motor_pwm_t import mbot_motor_pwm_t
from mbot_lcm_msgs.pose2D_t import pose2D_t

LCM_URL = "udpm://239.255.76.67:7667?ttl=1"


def utime():
    return int(time.time() * 1e6)


class MBotLcmBridge(Node):
    def __init__(self):
        super().__init__("mbot_lcm_bridge")
        self.cmd_timeout = self.declare_parameter("cmd_timeout", 0.5).value
        self.max_vx = self.declare_parameter("max_vx", 1.5).value
        self.max_wz = self.declare_parameter("max_wz", 8.0).value
        self.servo_b_sign = self.declare_parameter("servo_b_sign", -1.0).value
        self.intake_sign = self.declare_parameter("intake_sign", 1.0).value

        self.lc = lcm.LCM(LCM_URL)
        self.last_cmd = None
        self.stopped = True
        self.latest_vel = (0.0, 0.0)

        self.create_subscription(Twist, "cmd_vel", self.on_cmd_vel, 10)
        self.create_subscription(Float32, "flywheel_cmd", self.on_flywheel, 10)
        self.create_subscription(Bool, "claw_cmd", self.on_claw, 10)
        self.odom_pub = self.create_publisher(Odometry, "odom", 10)
        self.create_timer(0.05, self.watchdog)

        self.lc.subscribe("MBOT_ODOMETRY", self.on_lcm_odom)
        self.lc.subscribe("MBOT_VEL", self.on_lcm_vel)
        threading.Thread(target=self.lcm_loop, daemon=True).start()
        self.get_logger().info(f"MBot LCM bridge up (cmd_timeout={self.cmd_timeout}s)")

    # ROS -> LCM
    def send_vel(self, vx, wz):
        m = twist2D_t()
        m.utime, m.vx, m.vy, m.wz = utime(), vx, 0.0, wz
        self.lc.publish("MBOT_VEL_CMD", m.encode())

    def on_cmd_vel(self, msg):
        vx = max(-self.max_vx, min(self.max_vx, msg.linear.x))
        wz = max(-self.max_wz, min(self.max_wz, msg.angular.z))
        self.send_vel(vx, wz)
        self.last_cmd = time.monotonic()
        self.stopped = (vx == 0.0 and wz == 0.0)

    def watchdog(self):
        if self.cmd_timeout > 0 and not self.stopped and self.last_cmd is not None \
                and time.monotonic() - self.last_cmd > self.cmd_timeout:
            self.send_vel(0.0, 0.0)
            self.stopped = True
            self.get_logger().warn("cmd_vel timed out, stopping")

    def on_flywheel(self, msg):
        v = max(-1.0, min(1.0, float(msg.data))) * self.intake_sign
        m = mbot_motor_pwm_t()
        m.utime = utime()
        m.pwm = [v, self.servo_b_sign * v, 0.0]
        self.lc.publish("MBOT_SERVO_CMD", m.encode())

    def on_claw(self, msg):
        self.get_logger().info(f"claw {'UP' if msg.data else 'DOWN'} (solenoid not wired yet)")

    # LCM -> ROS
    def lcm_loop(self):
        while rclpy.ok():
            self.lc.handle_timeout(100)

    def on_lcm_vel(self, _ch, data):
        m = twist2D_t.decode(data)
        self.latest_vel = (m.vx, m.wz)

    def on_lcm_odom(self, _ch, data):
        m = pose2D_t.decode(data)
        o = Odometry()
        o.header.stamp = self.get_clock().now().to_msg()
        o.header.frame_id, o.child_frame_id = "odom", "base_link"
        o.pose.pose.position.x, o.pose.pose.position.y = m.x, m.y
        o.pose.pose.orientation.z = math.sin(m.theta / 2)
        o.pose.pose.orientation.w = math.cos(m.theta / 2)
        o.twist.twist.linear.x, o.twist.twist.angular.z = self.latest_vel
        self.odom_pub.publish(o)


def main():
    rclpy.init()
    node = MBotLcmBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.send_vel(0.0, 0.0)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
