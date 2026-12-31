#!/usr/bin/env python3
"""
Cost-of-transport logger for the MBot. Read-only: it only listens on LCM, so run it
in a second terminal while you drive with teleop.

  Record (Ctrl-C to stop; prints the CoT summary on exit):
      python3 ~/mbot_ros/cot_log.py record --mass 1.4 [--name flat_run1]

  Re-analyze a saved log (optionally only part of it, in seconds):
      python3 ~/mbot_ros/cot_log.py analyze ~/cot_logs/flat_run1.csv --mass 1.4 [--from 3 --to 12]

Logged at ~200 Hz to ~/cot_logs/<name>.csv:
  t, batt_v, i_m0, i_m1, i_m2 (A), pwm_m0, pwm_m1, vx (m/s), wz (rad/s), x, y, theta,
  cmd_vx, cmd_wz

  CoT = E / (m * g * d)
    E = integral of batt_v * (i_m0 + i_m1) dt   (drive-motor electrical energy)
        + --extra-watts * time                  (optional: Pi/board baseline you measured)
    d = distance travelled along the path, from wheel odometry

Motor currents are only real if the SW2 DIP switches are on "current sense" (1 V/A).
If the motors were idle at some point but current still reads high, the summary warns.
"""
import argparse
import csv
import math
import os
import sys
import time

G = 9.81
AMPS_PER_VOLT = 1.0
LOG_DIR = os.path.expanduser("~/cot_logs")
FIELDS = ["t", "batt_v", "i_m0", "i_m1", "i_m2", "pwm_m0", "pwm_m1",
          "vx", "wz", "x", "y", "theta", "cmd_vx", "cmd_wz"]


def record(args):
    import lcm
    from mbot_lcm_msgs.mbot_analog_t import mbot_analog_t
    from mbot_lcm_msgs.mbot_motor_pwm_t import mbot_motor_pwm_t
    from mbot_lcm_msgs.pose2D_t import pose2D_t
    from mbot_lcm_msgs.twist2D_t import twist2D_t

    os.makedirs(LOG_DIR, exist_ok=True)
    name = args.name or time.strftime("cot_%Y%m%d_%H%M%S")
    path = os.path.join(LOG_DIR, name if name.endswith(".csv") else name + ".csv")
    f = open(path, "w", newline="")
    w = csv.writer(f)
    w.writerow(FIELDS)

    s = {"pwm": (0.0, 0.0), "vel": (0.0, 0.0), "pose": (0.0, 0.0, 0.0),
         "cmd": (0.0, 0.0), "n": 0, "batt": 0.0}
    t0 = time.monotonic()

    def on_pwm(_c, d):
        m = mbot_motor_pwm_t.decode(d)
        s["pwm"] = (m.pwm[0], m.pwm[1])

    def on_vel(_c, d):
        m = twist2D_t.decode(d)
        s["vel"] = (m.vx, m.wz)

    def on_cmd(_c, d):
        m = twist2D_t.decode(d)
        s["cmd"] = (m.vx, m.wz)

    def on_pose(_c, d):
        m = pose2D_t.decode(d)
        s["pose"] = (m.x, m.y, m.theta)

    def on_analog(_c, d):
        m = mbot_analog_t.decode(d)
        amps = [m.volts[i] * AMPS_PER_VOLT for i in range(3)]
        s["batt"] = m.volts[3]
        w.writerow([f"{time.monotonic() - t0:.4f}", f"{m.volts[3]:.3f}"]
                   + [f"{a:.3f}" for a in amps]
                   + [f"{v:.3f}" for v in s["pwm"]]
                   + [f"{v:.4f}" for v in s["vel"]]
                   + [f"{v:.4f}" for v in s["pose"]]
                   + [f"{v:.3f}" for v in s["cmd"]])
        s["n"] += 1

    lc = lcm.LCM()
    lc.subscribe("MBOT_ANALOG_IN", on_analog)
    lc.subscribe("MBOT_MOTOR_PWM", on_pwm)
    lc.subscribe("MBOT_VEL", on_vel)
    lc.subscribe("MBOT_VEL_CMD", on_cmd)
    lc.subscribe("MBOT_ODOMETRY", on_pose)
    print(f"recording to {path}  (Ctrl-C to stop)")
    nxt = 0.0
    try:
        while True:
            lc.handle_timeout(50)
            now = time.monotonic()
            if now >= nxt:
                nxt = now + 0.25
                sys.stdout.write(f"\r{now - t0:6.1f} s  {s['n']} samples  BATT {s['batt']:5.2f} V  "
                                 f"vx {s['vel'][0]:+.2f} m/s   ")
                sys.stdout.flush()
    except KeyboardInterrupt:
        print()
    finally:
        f.close()
    print(f"saved {path}")
    analyze_file(path, args)


def analyze_file(path, args):
    rows = []
    with open(path) as f:
        for r in csv.DictReader(f):
            rows.append({k: float(v) for k, v in r.items()})
    if args.t_from is not None:
        rows = [r for r in rows if r["t"] >= args.t_from]
    if args.t_to is not None:
        rows = [r for r in rows if r["t"] <= args.t_to]
    if len(rows) < 2:
        print("not enough samples")
        return

    energy = dist = 0.0
    idle_amps = []
    for a, b in zip(rows, rows[1:]):
        dt = b["t"] - a["t"]
        if dt <= 0 or dt > 0.5:  # skip gaps (Pico hiccup etc.)
            continue
        p = b["batt_v"] * (b["i_m0"] + b["i_m1"]) + args.extra_watts
        energy += p * dt
        dist += math.hypot(b["x"] - a["x"], b["y"] - a["y"])
        if abs(b["pwm_m0"]) < 0.01 and abs(b["pwm_m1"]) < 0.01:
            idle_amps.append(b["i_m0"] + b["i_m1"])

    dur = rows[-1]["t"] - rows[0]["t"]
    v_batt = [r["batt_v"] for r in rows]
    print(f"\n--- {os.path.basename(path)}  ({rows[0]['t']:.1f}-{rows[-1]['t']:.1f} s) ---")
    print(f"duration        {dur:8.2f} s")
    print(f"battery         {sum(v_batt) / len(v_batt):8.2f} V avg  (min {min(v_batt):.2f}, max {max(v_batt):.2f})")
    print(f"distance        {dist:8.3f} m   (avg speed {dist / dur if dur else 0:.3f} m/s)")
    print(f"energy          {energy:8.2f} J   (avg power {energy / dur if dur else 0:.2f} W)")
    if idle_amps and sum(idle_amps) / len(idle_amps) > 0.3:
        print(f"WARNING: motors idle but current reads {sum(idle_amps) / len(idle_amps):.2f} A -> "
              "SW2 is probably NOT on current sense; energy/CoT are meaningless.")
    if args.mass and dist > 0.01:
        cot = energy / (args.mass * G * dist)
        print(f"CoT             {cot:8.3f}     (mass {args.mass} kg)")
    elif not args.mass:
        print("CoT             (give --mass <kg>)")
    else:
        print("CoT             (robot barely moved)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("record", "analyze"):
        p = sub.add_parser(name)
        if name == "analyze":
            p.add_argument("csv")
        else:
            p.add_argument("--name")
        p.add_argument("--mass", type=float, help="robot mass in kg")
        p.add_argument("--extra-watts", type=float, default=0.0,
                       help="constant power to add (e.g. Pi/board baseline if on the same battery)")
        p.add_argument("--from", dest="t_from", type=float)
        p.add_argument("--to", dest="t_to", type=float)
    args = ap.parse_args()
    if args.cmd == "record":
        record(args)
    else:
        analyze_file(args.csv, args)


if __name__ == "__main__":
    main()
