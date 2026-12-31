#!/usr/bin/env python3
"""
ROS 2 <-> MBot LCM bridge.

  /cmd_vel       geometry_msgs/Twist   -> LCM MBOT_VEL_CMD   (linear.x, angular.z)
  /flywheel_cmd  std_msgs/Float32      -> LCM MBOT_SERVO_CMD (-1..1, + = intake; counter-rotating pair)
  /pump_cmd      std_msgs/Float32      -> LCM MBOT_SERVO_CMD pwm[2] (hold-to-run compressor)

Compressor: MOSFET on Pi GPIO26 (header pin 37). This node listens to LCM
MBOT_SERVO_CMD from ANY source (this bridge, the websocket teleop on :5005, ...)
and switches GPIO26 on while pwm[2] > 0.5, off 0.3 s after the last such message.
Flywheels: pwm[0] -> SV2, pwm[1] -> SV3 (firmware).
  /odom          nav_msgs/Odometry     <- LCM MBOT_ODOMETRY + MBOT_VEL

Safety: if no /cmd_vel arrives for `cmd_timeout` seconds (default 0.5) the robot is
stopped once. Set cmd_timeout:=0.0 to get latching behaviour (e.g. for
teleop_twist_keyboard). Flywheels stop on their own in firmware after 250 ms.
"""
import math
import threading
import time

import lcm
import os as _os
_os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "LOCALHOST"  # multicast is routed to lo for LCM; DDS discovery must stay on localhost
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
        # Fastest a wheel can go before the firmware's open-loop PWM hits 100%
        # (uncalibrated slope 0.075, intercept 0.08, wheel radius 0.04185 -> ~0.51 m/s).
        # Past this the outer wheel clips and arcs flatten out, so we trade forward
        # speed for turning instead.
        self.wheel_max = self.declare_parameter("wheel_max", 0.51).value
        self.base_radius = 0.07786

        # Compressor via a logic-level MOSFET on a Pi GPIO (M2/M3 share pins with SV2/SV3).
        self.air_gpio = int(self.declare_parameter("air_gpio", 26).value)  # BCM 26 = header pin 37
        self.air_line = None
        self.air_state = False
        self.air_cmd, self.air_cmd_t = False, 0.0
        try:
            import gpiod
            chip = gpiod.Chip("gpiochip0")
            self.air_line = chip.get_line(self.air_gpio)
            self.air_line.request(consumer="mbot_compressor", type=gpiod.LINE_REQ_DIR_OUT, default_vals=[0])
            self.get_logger().info(f"compressor MOSFET on GPIO{self.air_gpio} (header pin 37), OFF")
        except Exception as e:
            self.get_logger().error(f"compressor GPIO unavailable: {e}")

        self.lc = lcm.LCM(LCM_URL)
        self.last_cmd = None
        self.stopped = True
        self.latest_vel = (0.0, 0.0)

        self.create_subscription(Twist, "cmd_vel", self.on_cmd_vel, 10)
        self.create_subscription(Float32, "flywheel_cmd", self.on_flywheel, 10)
        # Compressor, hold-to-run: publish /pump_cmd continuously; stops 0.3 s after the last message.
        self.pump_duty = float(self.declare_parameter("pump_duty", 1.0).value)
        self.create_subscription(Float32, "pump_cmd", self.on_pump, 10)
        self.fly, self.fly_t = 0.0, 0.0
        self.pump, self.pump_t = 0.0, 0.0
        self.ros_servo_active = False
        self.create_timer(0.05, self.send_servo)
        self.create_timer(0.05, self.update_air)
        self.create_subscription(Bool, "claw_cmd", self.on_claw, 10)
        self.odom_pub = self.create_publisher(Odometry, "odom", 10)
        self.create_timer(0.05, self.watchdog)

        self.lc.subscribe("MBOT_ODOMETRY", self.on_lcm_odom)
        self.lc.subscribe("MBOT_VEL", self.on_lcm_vel)
        self.lc.subscribe("MBOT_SERVO_CMD", self.on_lcm_servo)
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
        # keep the turn: shrink vx so the outer wheel stays below wheel_max
        turn = self.base_radius * abs(wz)
        if turn > self.wheel_max:
            wz = math.copysign(self.wheel_max / self.base_radius, wz)
            turn = self.wheel_max
        if abs(vx) + turn > self.wheel_max:
            vx = math.copysign(self.wheel_max - turn, vx)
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
        self.fly = max(-1.0, min(1.0, float(msg.data))) * self.intake_sign
        self.fly_t = time.monotonic()
        self.send_servo()

    def on_pump(self, msg):
        self.pump = max(-1.0, min(1.0, float(msg.data)))
        self.pump_t = time.monotonic()
        self.send_servo()

    def send_servo(self):
        now = time.monotonic()
        v = self.fly if now - self.fly_t < 0.3 else 0.0
        pump = self.pump * self.pump_duty if now - self.pump_t < 0.3 else 0.0
        active = (v != 0.0 or pump != 0.0)
        # Only stream while ROS is commanding something (plus one zero on release),
        # so we don't fight the websocket teleop, which publishes the same channel.
        if not active and not self.ros_servo_active:
            return
        self.ros_servo_active = active
        m = mbot_motor_pwm_t()
        m.utime = utime()
        # pwm[0] -> SV2 flywheel A, pwm[1] -> SV3 flywheel B, pwm[2] -> compressor (Pi GPIO, see update_air)
        m.pwm = [v, self.servo_b_sign * v, pump]
        self.lc.publish("MBOT_SERVO_CMD", m.encode())

    def on_lcm_servo(self, _ch, data):
        m = mbot_motor_pwm_t.decode(data)
        p = m.pwm[2] if len(m.pwm) > 2 else 0.0
        self.air_cmd, self.air_cmd_t = (p == p and p > 0.5), time.monotonic()

    def update_air(self):
        on = self.air_cmd and (time.monotonic() - self.air_cmd_t < 0.3)
        if on != self.air_state:
            self.set_air(on)

    def set_air(self, on):
        self.air_state = on
        if self.air_line is not None:
            self.air_line.set_value(1 if on else 0)
        self.get_logger().info(f"compressor {'ON' if on else 'off'}")

    def on_claw(self, msg):
        self.get_logger().warn("/claw_cmd is unused; hold /pump_cmd (teleop K) for the compressor")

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
        node.set_air(False)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
