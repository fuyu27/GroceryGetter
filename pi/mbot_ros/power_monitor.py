#!/usr/bin/env python3
"""
Live battery / current monitor for the MBot. Read-only: it never commands anything,
so it is safe to run in a second terminal while you drive with teleop.

    python3 ~/mbot_ros/power_monitor.py          # live line, Ctrl-C to quit
    python3 ~/mbot_ros/power_monitor.py --log    # also write power_<time>.csv

What it shows (from the Pico's MBOT_ANALOG_IN, ~25 Hz):
  BATT  : battery / VPOWER rail in volts (ADC3, 5x divider on the board)
  M0-M2 : motor current in amps -- ONLY if the SW2 DIP switches are set to
          "current sense" (1 V per A). On "external analog" these are just
          floating pin voltages (~0.5-0.8 V) and mean nothing.
  Pi    : the Pi's own under-voltage / throttling flags.
Servo (flywheel) current is not measured anywhere on this board.
"""
import subprocess
import sys
import time

import lcm
from mbot_lcm_msgs.mbot_analog_t import mbot_analog_t

AMPS_PER_VOLT = 1.0  # SW2 in current-sense mode: 1 V/A
LOW_BATT = 10.5      # warn below this (3S LiPo / 12 V pack)


def pi_throttle():
    try:
        out = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True,
                             text=True, timeout=1).stdout
        flags = int(out.strip().split("=")[1], 16)
    except Exception:
        return "?"
    if flags & 0x1:
        return "UNDERVOLT NOW"
    if flags & 0x4:
        return "THROTTLED"
    if flags & 0x10000:
        return "ok (undervolt earlier)"
    return "ok"


def main():
    log = None
    if "--log" in sys.argv:
        name = time.strftime("power_%Y%m%d_%H%M%S.csv")
        log = open(name, "w")
        log.write("t,batt_v,m0_a,m1_a,m2_a\n")
        print(f"logging to {name}")
    state = {"last": None, "min": None, "max": None, "peak": [0.0, 0.0, 0.0]}
    t0 = time.monotonic()

    def on_analog(_ch, data):
        m = mbot_analog_t.decode(data)
        state["last"] = m
        b = m.volts[3]
        state["min"] = b if state["min"] is None else min(state["min"], b)
        state["max"] = b if state["max"] is None else max(state["max"], b)
        amps = [m.volts[i] * AMPS_PER_VOLT for i in range(3)]
        state["peak"] = [max(p, a) for p, a in zip(state["peak"], amps)]
        if log:
            log.write(f"{time.monotonic() - t0:.3f},{b:.3f}," + ",".join(f"{a:.3f}" for a in amps) + "\n")

    lc = lcm.LCM()
    lc.subscribe("MBOT_ANALOG_IN", on_analog)
    print(__doc__.split("What it shows")[0].strip().splitlines()[0])
    print("(motor amps only valid with SW2 on current-sense)\n")
    pi, next_pi, next_print = "?", 0.0, 0.0
    try:
        while True:
            lc.handle_timeout(50)
            now = time.monotonic()
            if now >= next_pi:
                pi, next_pi = pi_throttle(), now + 2.0
            if now < next_print:
                continue
            next_print = now + 0.2
            m = state["last"]
            if m is None:
                sys.stdout.write("\rno MBOT_ANALOG_IN yet - is mbot-lcm-serial running / Pico up?   ")
            else:
                b = m.volts[3]
                warn = "  LOW!" if b < LOW_BATT else ""
                amps = " ".join(f"M{i} {m.volts[i] * AMPS_PER_VOLT:4.2f}A" for i in range(3))
                peaks = "/".join(f"{p:.2f}" for p in state["peak"])
                sys.stdout.write(f"\rBATT {b:5.2f} V (min {state['min']:5.2f}){warn}  "
                                 f"{amps}  peak {peaks}  Pi {pi}      ")
            sys.stdout.flush()
    except KeyboardInterrupt:
        print()
    finally:
        if log:
            log.close()


if __name__ == "__main__":
    main()
