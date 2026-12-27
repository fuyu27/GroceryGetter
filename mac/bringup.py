#!/usr/bin/env python3
"""
MBot one-at-a-time bring-up tests. Run ON THE PI, in a real terminal:

    python3 ~/mbot_ros/bringup.py check        # is the Pico alive? (plug NOTHING else in)
    python3 ~/mbot_ros/bringup.py motor 0      # left wheel  (port M0)
    python3 ~/mbot_ros/bringup.py motor 1      # right wheel (port M1)
    python3 ~/mbot_ros/bringup.py servo 2      # flywheel A  (header SV2)
    python3 ~/mbot_ros/bringup.py servo 3      # flywheel B  (header SV3)
    python3 ~/mbot_ros/bringup.py all          # check, then each device in turn

Each test tells you exactly what to plug in, then watches the Pico the whole
time: if it disappears from USB or stops sending data (what a short on 3V3
looks like) it stops and tells you to UNPLUG THE BATTERY. Ctrl-C at any point
sends zeros to every motor and servo.
"""
import glob
import os
import select
import subprocess
import sys
import threading
import time

FIRMWARE = os.path.expanduser("~/mbot_firmware/build/mbot_classic_v1.2.0.uf2")
RED, GRN, YEL, BLD, RST = "\033[31m", "\033[32m", "\033[33m", "\033[1m", "\033[0m"

MOTOR_PORT = {0: "M0 (left wheel, right-hand port, J7 end)", 1: "M1 (right wheel, middle port)"}
SERVO_SLOT = {2: 0, 3: 1}  # SVn -> index in MBOT_SERVO_CMD pwm[]
MOTOR_WIRES = "white=ENC B, yellow=ENC A, blue=3V3, green=GND, red=M, black=M  (left to right)"
SERVO_WIRES = "DIR pin empty, orange=signal, red=6V, brown=GND (brown nearest the SV label)"


def say(color, msg):
    print(f"{color}{msg}{RST}", flush=True)


def ask(msg):
    try:
        return input(f"{BLD}{msg}{RST} ").strip().lower()
    except EOFError:
        return "q"


# ---------------------------------------------------------------- Pico on USB
def pico_usb():
    """'run', 'boot' or None, from the USB vendor/product ids."""
    for d in glob.glob("/sys/bus/usb/devices/*"):
        try:
            vid = open(f"{d}/idVendor").read().strip()
            pid = open(f"{d}/idProduct").read().strip()
        except OSError:
            continue
        if vid == "2e8a":
            return "boot" if pid in ("0003", "000f") else "run"
    return None


def sudo(*cmd):
    return subprocess.run(["sudo", *cmd], capture_output=True, text=True)


def power_lines():
    """Read the Pico's RUN/BOOTSEL wires with the Pi's pull-ups on.
    1 1 = the Pico has 3.3 V; 0 0 = something holds them low (unpowered Pico)."""
    r = sudo("gpioget", "--bias=pull-up", "gpiochip0", "4", "17")
    sudo("gpioset", "gpiochip0", "4=1", "17=1")  # back to outputs, Pico running
    return r.stdout.strip()


# ---------------------------------------------------------------- LCM link
try:
    import lcm
    from mbot_lcm_msgs.mbot_encoders_t import mbot_encoders_t
    from mbot_lcm_msgs.mbot_motor_pwm_t import mbot_motor_pwm_t
    from mbot_lcm_msgs.twist2D_t import twist2D_t
except ImportError as e:
    sys.exit(f"missing LCM python bindings ({e}); run this on the Pi")


class Link:
    def __init__(self):
        self.lc = lcm.LCM()
        self.ticks = None
        self.last = 0.0
        self.lock = threading.Lock()
        self.lc.subscribe("MBOT_ENCODERS", self._enc)
        self.stop = False
        threading.Thread(target=self._spin, daemon=True).start()

    def _enc(self, ch, data):
        m = mbot_encoders_t.decode(data)
        with self.lock:
            self.ticks, self.last = list(m.ticks), time.time()

    def _spin(self):
        while not self.stop:
            if select.select([self.lc.fileno()], [], [], 0.1)[0]:
                self.lc.handle()

    def alive(self, max_age=0.5):
        return pico_usb() == "run" and time.time() - self.last < max_age

    def enc(self):
        with self.lock:
            return list(self.ticks) if self.ticks else None

    def pwm(self, vals, channel="MBOT_MOTOR_PWM_CMD"):
        m = mbot_motor_pwm_t()
        m.utime = int(time.time() * 1e6)
        m.pwm = [float(v) for v in vals]
        self.lc.publish(channel, m.encode())

    def all_stop(self):
        for _ in range(5):
            self.pwm([0, 0, 0])
            self.pwm([0, 0, 0], "MBOT_SERVO_CMD")
            z = twist2D_t()
            z.utime = int(time.time() * 1e6)
            self.lc.publish("MBOT_VEL_CMD", z.encode())  # back to velocity mode
            time.sleep(0.02)


class Short(Exception):
    pass


def watch(link, seconds, label):
    """Watch the Pico for `seconds`; raise Short the moment it drops out."""
    end = time.time() + seconds
    while time.time() < end:
        if not link.alive():
            raise Short(label)
        time.sleep(0.1)


def unplug_now(label):
    print()
    say(RED + BLD, "!" * 66)
    say(RED + BLD, f"  PICO DROPPED OUT during: {label}")
    say(RED + BLD, "  UNPLUG THE BATTERY NOW, then unplug the cable you just added.")
    say(RED + BLD, "  Check that cable's wire order before trying again.")
    say(RED + BLD, "!" * 66)


# ---------------------------------------------------------------- tests
def check(link=None):
    say(BLD, "\n== Pico check (only the USB-C cable to the Pi; no motors, no servos) ==")
    mode = pico_usb()
    if mode is None:
        lines = power_lines()
        say(RED, "Pico NOT on USB.")
        if lines == "1 1":
            say(YEL, "Its RUN/BOOTSEL lines read 1 1: it has power but no USB data. "
                     "Reseat or replace the USB-C cable (must be a data cable, into the Pi).")
        else:
            say(YEL, f"Its RUN/BOOTSEL lines read '{lines}': the Pico has no 3.3 V. "
                     "Unplug every motor/servo cable; if it is still dead the Pico is damaged.")
        return False
    if mode == "boot":
        say(YEL, "Pico is in BOOTSEL (bootloader) mode.")
        if ask(f"Flash {os.path.basename(FIRMWARE)} now? [y/N]") == "y":
            r = sudo("picotool", "load", "-x", FIRMWARE)
            print(r.stdout[-400:], r.stderr[-400:])
            time.sleep(6)
            sudo("systemctl", "restart", "mbot-lcm-serial")
            time.sleep(3)
            mode = pico_usb()
        if mode != "run":
            say(RED, "Pico is not running firmware yet.")
            return False
    say(GRN, "Pico is on USB and running firmware.")
    link = link or Link()
    t0 = time.time()
    while time.time() - t0 < 4 and not link.alive():
        time.sleep(0.1)
    if not link.alive():
        say(RED, "Pico is on USB but sending NO data: its firmware has frozen.")
        say(YEL, "Usually a 3.3 V glitch from plugging a cable in live. Unplug the 12V and the "
                 "last cable you added, press REBOOT on the control board, then run this again. "
                 "(Don't restart mbot-lcm-serial by hand.)")
        return False
    say(GRN, f"Data flowing. Encoder ticks now: {link.enc()}")
    return True


def plug_step(link, what, wires):
    say(BLD, "\nDo this, in order:")
    print("  1. UNPLUG THE BATTERY (leave the Pico's USB-C in).")
    print(f"  2. ADD only this one new cable: {what}")
    print("     (leave anything that already passed its test plugged in)")
    print(f"     wire order: {wires}")
    print("  3. Plug the battery back in.")
    if ask("Press Enter when done (q to quit):") == "q":
        return False
    say(BLD, "Watching the Pico for 5 s...")
    watch(link, 5, f"plugging in {what}")
    say(GRN, "Pico survived the plug-in (no short).")
    return True


def motor(link, n):
    say(BLD, f"\n== Motor test: {MOTOR_PORT[n]} ==")
    if not plug_step(link, f"the motor cable on port {MOTOR_PORT[n]}", MOTOR_WIRES):
        return None
    # 1. encoder, no power to the motor
    start = link.enc()
    say(BLD, "\nEncoder: turn that wheel BY HAND about one turn in the next 8 s...")
    end = time.time() + 8
    while time.time() < end:
        watch(link, 0.25, "encoder test")
        d = [a - b for a, b in zip(link.enc(), start)]
        print(f"\r  ticks moved: {d}      ", end="", flush=True)
    print()
    d = [a - b for a, b in zip(link.enc(), start)]
    enc_ok = abs(d[n]) > 50
    others = [i for i in range(3) if i != n and abs(d[i]) > 50]
    if enc_ok:
        say(GRN, f"Encoder {n} works ({d[n]:+d} ticks).")
    elif others:
        say(YEL, f"Ticks showed up on encoder {others} instead of {n}: this motor is on the wrong port.")
    else:
        say(RED, f"Encoder {n} saw nothing: check blue (3V3), green (GND), white/yellow.")
    # 2. drive, low power, short
    if ask("\nWheel OFF THE GROUND? Spin it gently for ~1.5 s? [y/N]") != "y":
        return enc_ok
    start = link.enc()
    try:
        for i in range(30):  # 1.5 s, ramp to 35 %
            duty = min(0.35, 0.10 + i * 0.02)
            v = [0.0, 0.0, 0.0]
            v[n] = duty
            link.pwm(v)
            watch(link, 0.05, f"spinning motor {n}")
    finally:
        link.all_stop()
    time.sleep(0.3)
    d = [a - b for a, b in zip(link.enc(), start)][n]
    seen = ask("Did the wheel spin? [y/n]")
    if seen == "y" and abs(d) > 50:
        say(GRN, f"Motor {n} OK. Encoder {d:+d} ticks for a + command "
                 f"({'same' if d > 0 else 'opposite'} direction; calibration will sort polarity).")
        return True
    if seen == "y":
        say(YEL, "Wheel spins but its encoder doesn't count: encoder wiring (white/yellow/blue/green).")
    else:
        say(RED, "Wheel didn't spin: check red/black on the M pins, battery, and the VMOT jumper.")
    return False


def servo(link, sv):
    say(BLD, f"\n== Servo test: SV{sv} ({'flywheel A' if sv == 2 else 'flywheel B'}) ==")
    if not plug_step(link, f"ONE servo on header SV{sv}", SERVO_WIRES):
        return None
    if ask("Spin it slowly one way, then the other (~1.5 s each)? [y/N]") != "y":
        return None
    try:
        for cmd in (0.25, -0.25):
            end = time.time() + 1.5
            while time.time() < end:
                v = [0.0, 0.0, 0.0]
                v[SERVO_SLOT[sv]] = cmd
                link.pwm(v, "MBOT_SERVO_CMD")  # firmware stops servos after 250 ms without this
                watch(link, 0.05, f"driving servo SV{sv}")
    finally:
        link.all_stop()
    seen = ask("Did it turn both ways? [y/n]")
    if seen == "y":
        say(GRN, f"SV{sv} OK.")
        return True
    say(RED, "No movement: is it on SV2/SV3 (not SV0/SV1), orange on the signal row, "
             "DIR pin empty, battery connected (servo power comes from it)?")
    return False


def main():
    args = sys.argv[1:]
    if not args or args[0] not in ("check", "motor", "servo", "all"):
        sys.exit(__doc__)
    bridge_was_up = subprocess.run(["systemctl", "is-active", "--quiet", "mbot-ros-bridge"]).returncode == 0
    if bridge_was_up:  # keep ROS commands from fighting the test
        sudo("systemctl", "stop", "mbot-ros-bridge")
    link = None
    try:
        link = Link()
        if not check(link):
            return
        if args[0] == "motor":
            motor(link, int(args[1]))
        elif args[0] == "servo":
            servo(link, int(args[1]))
        elif args[0] == "all":
            results = {}
            for name, fn, a in (("motor 0", motor, 0), ("motor 1", motor, 1),
                                ("servo 2", servo, 2), ("servo 3", servo, 3)):
                results[name] = fn(link, a)
                if results[name] is None and ask("Skip the remaining tests? [y/N]") == "y":
                    break
            say(BLD, "\nSummary:")
            for k, v in results.items():
                print(f"  {k}: {'OK' if v else 'skipped' if v is None else 'FAILED'}")
    except Short as e:
        unplug_now(str(e))
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        if link:
            link.all_stop()
            link.stop = True
        if bridge_was_up:
            sudo("systemctl", "start", "mbot-ros-bridge")


if __name__ == "__main__":
    main()
