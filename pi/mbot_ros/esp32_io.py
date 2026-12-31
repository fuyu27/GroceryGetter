#!/usr/bin/env python3
"""
ROS 2 node for the ESP32 I/O board (USB serial, firmware ~/esp32_io/esp32_io.ino).

  /esp32/servo0 .. servo5   std_msgs/Float32  pulse width in us (500..2500), 0 = limp
  /esp32/out0   .. out7     std_msgs/Float32  0..1 (0/1 = MOSFET off/on, between = PWM)
  /esp32/analog             std_msgs/Float32MultiArray  <- volts on GPIO 32,34,35,36,39

Commands latch: the last value is resent at 10 Hz, which also feeds the ESP32's
500 ms watchdog (if this node or USB dies, the ESP32 turns everything off).
Set a channel back to 0 to turn it off.

LCM (so the websocket teleop on the Mac can reach it):
  channel ESP32_OUT_CMD, type mbot_motor_pwm_t: pwm[0] -> out0 (solenoid), hold-to-run.
  Output is on while pwm[0] > 0.5 and turns off 0.3 s after the last such message.
  It ORs with the latched ROS value, so /esp32/out0 still works.

Example:
  ros2 topic pub --once /esp32/out0 std_msgs/Float32 "{data: 1.0}"
  ros2 topic pub --once /esp32/servo0 std_msgs/Float32 "{data: 1500.0}"

Reflashing: ~/esp32_io/flash.sh creates ~/esp32_io/.flashing, and this node lets go
of the serial port while that file exists.
"""
import glob
import os
import threading
import time

import os as _os
_os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "LOCALHOST"  # multicast is routed to lo for LCM; DDS discovery must stay on localhost
import lcm
import rclpy
import serial
from mbot_lcm_msgs.mbot_motor_pwm_t import mbot_motor_pwm_t
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import Float32, Float32MultiArray

N_SERVO, N_OUT = 6, 8
FLASH_LOCK = os.path.expanduser("~/esp32_io/.flashing")
LCM_URL = "udpm://239.255.76.67:7667?ttl=1"
HOLD_TIMEOUT = 0.3


def find_port():
    # CP210x / CH340 / FTDI USB-serial chips on ESP32 dev boards; skip the Pico.
    for p in sorted(glob.glob("/dev/serial/by-id/*")):
        n = p.lower()
        if any(k in n for k in ("cp210", "silicon_labs", "1a86", "ch340", "ch910", "ftdi", "uart")):
            return p
    return None


class Esp32IO(Node):
    def __init__(self):
        super().__init__("esp32_io")
        self.port_param = self.declare_parameter("port", "auto").value
        self.servo = [0.0] * N_SERVO
        self.out = [0.0] * N_OUT
        self.ser = None
        self.lock = threading.Lock()
        for i in range(N_SERVO):
            self.create_subscription(Float32, f"esp32/servo{i}", lambda m, i=i: self.set_servo(i, m.data), 10)
        for i in range(N_OUT):
            self.create_subscription(Float32, f"esp32/out{i}", lambda m, i=i: self.set_out(i, m.data), 10)
        self.analog_pub = self.create_publisher(Float32MultiArray, "esp32/analog", 10)
        # Hold-to-run commands from LCM (Mac teleop): channel index -> (on, time)
        self.hold = {}
        self.sent_out = [None] * N_OUT
        self.lc = lcm.LCM(LCM_URL)
        self.lc.subscribe("ESP32_OUT_CMD", self.on_lcm_out)
        threading.Thread(target=self.lcm_loop, daemon=True).start()
        self.create_timer(0.1, self.tick)
        self.create_timer(0.05, self.update_hold)
        threading.Thread(target=self.reader, daemon=True).start()

    # --- commands ---
    def set_servo(self, i, us):
        self.servo[i] = 0.0 if us != us else float(us)
        self.send(f"S {i} {self.servo[i]:.0f}")

    def set_out(self, i, d):
        self.out[i] = 0.0 if d != d else max(0.0, min(1.0, float(d)))
        self.send(f"O {i} {self.effective_out(i):.3f}")

    def on_lcm_out(self, _ch, data):
        m = mbot_motor_pwm_t.decode(data)
        now = time.monotonic()
        for i, v in enumerate(m.pwm[:N_OUT]):
            self.hold[i] = (v == v and v > 0.5, now)

    def lcm_loop(self):
        while rclpy.ok():
            self.lc.handle_timeout(100)

    def effective_out(self, i):
        on, t = self.hold.get(i, (False, 0.0))
        held = on and time.monotonic() - t < HOLD_TIMEOUT
        return max(self.out[i], 1.0 if held else 0.0)

    def update_hold(self):
        # Push hold changes immediately instead of waiting for the 10 Hz resend.
        for i in range(N_OUT):
            v = self.effective_out(i)
            if v != self.sent_out[i]:
                self.sent_out[i] = v
                self.send(f"O {i} {v:.3f}")
                if i in self.hold:
                    self.get_logger().info(f"out{i} {'ON' if v else 'off'}")

    def send(self, line):
        with self.lock:
            if self.ser is None:
                return
            try:
                self.ser.write((line + "\n").encode())
            except (serial.SerialException, OSError) as e:
                self.get_logger().warn(f"ESP32 write failed: {e}")
                self.close()

    def tick(self):
        if os.path.exists(FLASH_LOCK):
            if self.ser is not None:
                self.get_logger().info("flash lock present: releasing serial port")
                self.close()
            return
        if self.ser is None:
            self.open()
            return
        lines = [f"S {i} {v:.0f}" for i, v in enumerate(self.servo)] + \
                [f"O {i} {self.effective_out(i):.3f}" for i in range(N_OUT)]
        self.send("\n".join(lines))

    # --- serial port ---
    def open(self):
        port = self.port_param if self.port_param != "auto" else find_port()
        if not port:
            return
        try:
            s = serial.Serial(port, 115200, timeout=0.2)
            # Opening the port toggles DTR/RTS, which resets most dev boards; that's fine.
            with self.lock:
                self.ser = s
            self.get_logger().info(f"ESP32 connected on {port}")
        except (serial.SerialException, OSError):
            pass

    def close(self):
        with self.lock:
            if self.ser is not None:
                try:
                    self.ser.close()
                except Exception:
                    pass
            self.ser = None

    def reader(self):
        while rclpy.ok():
            s = self.ser
            if s is None:
                time.sleep(0.2)
                continue
            try:
                raw = s.readline()
            except (serial.SerialException, OSError, TypeError, AttributeError):
                self.get_logger().warn("ESP32 disconnected")
                self.close()
                continue
            line = raw.decode(errors="replace").strip()
            if line.startswith("A "):
                try:
                    v = [int(x) / 1000.0 for x in line.split()[1:]]
                except ValueError:
                    continue
                self.analog_pub.publish(Float32MultiArray(data=v))
            elif line:
                self.get_logger().info(f"esp32: {line}")


def main():
    rclpy.init()
    node = Esp32IO()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.send("X")
        node.close()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
