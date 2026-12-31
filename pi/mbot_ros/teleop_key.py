#!/usr/bin/env python3
"""
MBot keyboard teleop for the terminal (run over SSH). Hold-to-run.
Drive keys follow teleop_twist_keyboard; J/K/L are flywheels/compressor.

  Drive:            u    i    o        u/o forward arcs, i forward
                    (j)  (k)  (l)      (J/K/L are NOT drive keys here)
                    m    ,    .        m/. backward arcs, , back
  Flywheels/air:    J (hold) intake    K (hold) compressor (fills piston)   L (hold) output
  Speeds:           q/z all +/-10%   w/x linear only   e/c turn only
                    - / =  flywheel speed down / up
  Space stop all    Ctrl-C quit

Terminals don't report key releases, so a key counts as "held" while the
keyboard's auto-repeat keeps sending it. There is a short pause after the first
press before auto-repeat starts; that is covered by FIRST_HOLD.
"""
import os
import select
import sys
import termios
import time
import tty

import os as _os
_os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "LOCALHOST"  # multicast is routed to lo for LCM; DDS discovery must stay on localhost
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool, Float32

FIRST_HOLD = 0.55   # s a key counts as held after the first press (covers repeat delay)
REPEAT_HOLD = 0.15  # s after the latest auto-repeat
# Flywheels get a longer grace window so Wi-Fi/SSH hiccups in the key-repeat
# stream don't cut them out mid-hold (costs ~0.4 s of run-on after release).
FLY_FIRST_HOLD = 1.0
FLY_REPEAT_HOLD = 0.4
RATE = 30.0

# Same as teleop_twist_keyboard: key -> (linear, angular)
MOVE = {
    "u": (1, 1), "i": (1, 0), "o": (1, -1),
    "m": (-1, -1), ",": (-1, 0), ".": (-1, 1),
}
SPEED = {  # key -> (linear factor, angular factor)
    "q": (1.1, 1.1), "z": (0.9, 0.9),
    "w": (1.1, 1.0), "x": (0.9, 1.0),
    "e": (1.0, 1.1), "c": (1.0, 0.9),
}
VX_LIMIT, WZ_LIMIT = 1.5, 8.0


class Teleop(Node):
    def __init__(self):
        super().__init__("mbot_teleop_key")
        self.cmd_pub = self.create_publisher(Twist, "cmd_vel", 10)
        self.fly_pub = self.create_publisher(Float32, "flywheel_cmd", 10)
        self.claw_pub = self.create_publisher(Bool, "claw_cmd", 10)
        self.pump_pub = self.create_publisher(Float32, "pump_cmd", 10)


def main():
    rclpy.init()
    node = Teleop()
    vx_max, wz_max, fly_speed = 0.3, 2.0, 1.0
    claw_up = False
    held = {}           # key -> (first_seen, last_seen)
    settings = termios.tcgetattr(sys.stdin)
    tty.setcbreak(sys.stdin.fileno())
    # Read Ctrl-C as a key, so rclpy's SIGINT handler doesn't shut ROS down
    # before the stop commands in `finally` are sent.
    attrs = termios.tcgetattr(sys.stdin)
    attrs[3] &= ~termios.ISIG
    termios.tcsetattr(sys.stdin, termios.TCSANOW, attrs)
    print(__doc__)
    last_line = ""
    try:
        while True:
            now = time.monotonic()
            r, _, _ = select.select([sys.stdin], [], [], 1.0 / RATE)
            if r:
                for ch in os.read(sys.stdin.fileno(), 64).decode(errors="ignore"):
                    ch = ch.lower()
                    if ch == "\x03":
                        raise KeyboardInterrupt
                    if ch == " ":
                        held.clear()
                    elif ch in SPEED:
                        fl, fa = SPEED[ch]
                        vx_max = min(max(vx_max * fl, 0.05), VX_LIMIT)
                        wz_max = min(max(wz_max * fa, 0.2), WZ_LIMIT)
                    elif ch == "=":
                        fly_speed = min(fly_speed + 0.1, 1.0)
                    elif ch == "-":
                        fly_speed = max(fly_speed - 0.1, 0.1)
                    elif ch in MOVE or ch in "jkl":
                        first = held.get(ch, (now, now))[0]
                        held[ch] = (first, now)
            # expire keys
            for k, (first, last) in list(held.items()):
                if k in "jkl":
                    limit = FLY_FIRST_HOLD if last - first < 0.05 else FLY_REPEAT_HOLD
                else:
                    limit = FIRST_HOLD if last - first < 0.05 else REPEAT_HOLD
                if now - last > limit:
                    del held[k]
            lin = sum(MOVE[k][0] for k in held if k in MOVE)
            ang = sum(MOVE[k][1] for k in held if k in MOVE)
            t = Twist()
            t.linear.x = max(-1, min(1, lin)) * vx_max
            t.angular.z = max(-1, min(1, ang)) * wz_max
            node.cmd_pub.publish(t)
            fly = 0.0
            if "j" in held and "l" not in held:
                fly = fly_speed
            elif "l" in held and "j" not in held:
                fly = -fly_speed
            node.fly_pub.publish(Float32(data=fly))
            pump = 1.0 if "k" in held else 0.0
            node.pump_pub.publish(Float32(data=pump))
            line = (f"\rvx {t.linear.x:+.2f} (max {vx_max:.2f})  wz {t.angular.z:+.2f} (max {wz_max:.2f})  "
                    f"fly {'INTAKE' if fly > 0 else 'OUTPUT' if fly < 0 else 'off   '} {fly_speed:.1f}  "
                    f"compressor {'ON ' if pump else 'off'}   ")
            if line != last_line:
                sys.stdout.write(line)
                sys.stdout.flush()
                last_line = line
    except KeyboardInterrupt:
        pass
    finally:
        for _ in range(3):
            node.cmd_pub.publish(Twist())
            node.fly_pub.publish(Float32(data=0.0))
            node.pump_pub.publish(Float32(data=0.0))
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
        print("\nstopped")
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
