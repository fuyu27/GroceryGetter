#!/usr/bin/env python3
"""Spin ONE drive motor briefly and report its encoder ticks.

  python3 ~/mbot_ros/motor_test.py 0        # left  (M0)
  python3 ~/mbot_ros/motor_test.py 1        # right (M1)
  python3 ~/mbot_ros/motor_test.py 0 -0.4   # other direction / duty
  python3 ~/mbot_ros/motor_test.py 0 1.0 3  # full battery voltage for 3 s (max 5 s)

Put the robot on a block (wheels off the ground) first. Raw PWM has no
timeout in the firmware, so this always sends zeros at the end, even on Ctrl-C.
"""
import select, sys, time
import lcm
from mbot_lcm_msgs.mbot_motor_pwm_t import mbot_motor_pwm_t
from mbot_lcm_msgs.mbot_encoders_t import mbot_encoders_t
from mbot_lcm_msgs.twist2D_t import twist2D_t

ch = int(sys.argv[1]); duty = float(sys.argv[2]) if len(sys.argv) > 2 else 0.35
secs = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
assert ch in (0, 1) and abs(duty) <= 1.0 and 0 < secs <= 5
lc = lcm.LCM(); enc = {}
lc.subscribe("MBOT_ENCODERS", lambda c, d: enc.update(t=list(mbot_encoders_t.decode(d).ticks)))

def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        if select.select([lc.fileno()], [], [], 0.02)[0]: lc.handle()

def pwm(vals):
    m = mbot_motor_pwm_t(); m.utime = int(time.time() * 1e6); m.pwm = vals; lc.publish("MBOT_MOTOR_PWM_CMD", m.encode())

pump(0.3); before = enc.get("t")
if before is None: sys.exit("no MBOT_ENCODERS - is mbot-lcm-serial running?")
try:
    v = [0.0, 0.0, 0.0]; v[ch] = duty
    for _ in range(int(secs * 20)): pwm(v); pump(0.05)
finally:
    for _ in range(5): pwm([0.0, 0.0, 0.0]); pump(0.02)
    z = twist2D_t(); z.utime = int(time.time() * 1e6); lc.publish("MBOT_VEL_CMD", z.encode())  # back to velocity mode
pump(0.3); after = enc["t"]
print(f"motor {ch} duty {duty:+.2f}: encoder ticks {[a - b for a, b in zip(after, before)]}  (expect hundreds+ on index {ch})")
