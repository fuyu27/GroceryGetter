#!/usr/bin/env python3
"""
MBot keyboard teleop (runs on your Mac, talks to the MBot Bridge on the Pi).

Hold-to-run: a key does something only while it is held down. This needs real
key-down/key-up events, which an SSH terminal can't give you, so it runs in a
small window on the laptop and streams commands to the bridge websocket.

  Drive (teleop_twist_keyboard layout):
     u i o     u/o forward arcs, i forward
     m , .     m/. backward arcs, , back
  J (hold)     flywheels: intake
  K (hold)     compressor (MOSFET on Pi GPIO26)
  H (hold)     solenoid valve (ESP32 out0); hold H + K to raise the arm, release to drop
  L (hold)     flywheels: output
  q/z w/x e/c  all / linear / turn speed +-10%
  - / =        flywheel speed down / up
  Space        stop everything
  Esc          quit (sends stop first)

Usage:  .venv/bin/python teleop.py [host]      (default: cable 192.168.2.2, else mbot330-uniq.local)
"""
import json
import os
import socket
import sys
import time
import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)  # websockets sync connect() outside `with`
import pygame
from websockets.sync.client import connect

def _pick_host():
    # Cable first, then home Wi-Fi by name, then the last Wi-Fi IP mbot_ssh.sh saw.
    try:
        cached = open(os.path.expanduser("~/.mbot_last_ip")).read().split()
    except OSError:
        cached = []
    for h in ["192.168.2.2", "mbot330-uniq.local", *cached, "10.0.0.221"]:
        try:
            socket.create_connection((h, 5005), timeout=1.5).close()
            return h
        except OSError:
            pass
    return "192.168.2.2"


HOST = sys.argv[1] if len(sys.argv) > 1 else _pick_host()
URI = f"ws://{HOST}:5005"
SEND_HZ = 30                 # firmware stops the flywheels after 250 ms without a command

DRIVE_CH, DRIVE_T = "MBOT_VEL_CMD", "twist2D_t"
SERVO_CH, SERVO_T = "MBOT_SERVO_CMD", "mbot_motor_pwm_t"

# Flip if intake/output spin the wrong way, or one wheel spins the wrong way.
INTAKE_SIGN = 1.0            # +1 or -1: which direction is "intake"
SERVO_B_SIGN = -1.0          # -1 = counter-rotating pair

vx_max, wz_max = 0.30, 2.0   # m/s, rad/s
fly_speed = 1.0              # 0..1

MOVE = {  # teleop_twist_keyboard: key -> (linear, angular)
    pygame.K_u: (1, 1), pygame.K_i: (1, 0), pygame.K_o: (1, -1),
    pygame.K_m: (-1, -1), pygame.K_COMMA: (-1, 0), pygame.K_PERIOD: (-1, 1),
}
SPEED = {  # key -> (linear factor, angular factor)
    pygame.K_q: (1.1, 1.1), pygame.K_z: (0.9, 0.9),
    pygame.K_w: (1.1, 1.0), pygame.K_x: (0.9, 1.0),
    pygame.K_e: (1.0, 1.1), pygame.K_c: (1.0, 0.9),
}


def publish(ws, channel, dtype, data):
    ws.send(json.dumps({"type": "publish", "channel": channel, "dtype": dtype, "data": data}))


def utime():
    return int(time.time() * 1e6)


VALVE_CH = "ESP32_OUT_CMD"     # pwm[0] -> ESP32 out0 (solenoid), hold-to-run on the Pi side


def send_stop(ws):
    publish(ws, DRIVE_CH, DRIVE_T, {"utime": utime(), "vx": 0.0, "vy": 0.0, "wz": 0.0})
    publish(ws, SERVO_CH, SERVO_T, {"utime": utime(), "pwm": [0.0, 0.0, 0.0]})
    publish(ws, VALVE_CH, SERVO_T, {"utime": utime(), "pwm": [0.0, 0.0, 0.0]})


def main():
    global vx_max, wz_max, fly_speed
    pygame.init()
    screen = pygame.display.set_mode((460, 300))
    pygame.display.set_caption(f"MBot teleop - {HOST}")
    font = pygame.font.SysFont("menlo", 16)
    clock = pygame.time.Clock()

    ws, last_try, status = None, 0.0, "connecting..."
    was_driving = False
    was_spinning = False
    was_valve = False
    valve_on_t = 0.0

    running = True
    while running:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                k = ev.key
                if k == pygame.K_ESCAPE:
                    running = False
                elif k in SPEED:
                    fl, fa = SPEED[k]
                    vx_max = min(max(vx_max * fl, 0.05), 1.5)
                    wz_max = min(max(wz_max * fa, 0.2), 8.0)
                elif k == pygame.K_EQUALS:
                    fly_speed = min(fly_speed + 0.1, 1.0)
                elif k == pygame.K_MINUS:
                    fly_speed = max(fly_speed - 0.1, 0.1)

        keys = pygame.key.get_pressed()
        stop_all = keys[pygame.K_SPACE]
        fwd = max(-1, min(1, sum(l for k, (l, a) in MOVE.items() if keys[k])))
        turn = max(-1, min(1, sum(a for k, (l, a) in MOVE.items() if keys[k])))
        if stop_all:
            fwd = turn = 0
        vx, wz = fwd * vx_max, turn * wz_max

        fly = 0.0
        if not stop_all:
            if keys[pygame.K_j] and not keys[pygame.K_l]:
                fly = INTAKE_SIGN * fly_speed
            elif keys[pygame.K_l] and not keys[pygame.K_j]:
                fly = -INTAKE_SIGN * fly_speed

        valve = 1.0 if (keys[pygame.K_h] and not stop_all) else 0.0
        if valve and not was_valve:
            valve_on_t = time.time()
        air = 1.0 if (keys[pygame.K_k] and not stop_all) else 0.0
        # Don't start the compressor in the same instant the solenoid pulls in (shared 3 A pack).
        if air and valve and time.time() - valve_on_t < 0.2:
            air = 0.0

        # (Re)connect to the bridge.
        if ws is None and time.time() - last_try > 1.0:
            last_try = time.time()
            try:
                ws = connect(URI, open_timeout=1.0)
                status = "connected"
            except Exception as e:
                status = f"no bridge at {URI} ({type(e).__name__})"

        if ws is not None:
            try:
                driving = (vx != 0 or wz != 0)
                # Stream while a drive key is held; send one zero on release.
                if driving or was_driving:
                    publish(ws, DRIVE_CH, DRIVE_T, {"utime": utime(), "vx": vx, "vy": 0.0, "wz": wz})
                was_driving = driving
                # pwm[0] SV2, pwm[1] SV3, pwm[2] compressor (bridge on the Pi drives GPIO26)
                spinning = fly != 0.0 or air != 0.0
                if spinning or was_spinning:
                    publish(ws, SERVO_CH, SERVO_T,
                            {"utime": utime(), "pwm": [fly, SERVO_B_SIGN * fly, air]})
                was_spinning = spinning
                if valve or was_valve:
                    publish(ws, VALVE_CH, SERVO_T, {"utime": utime(), "pwm": [valve, 0.0, 0.0]})
                was_valve = bool(valve)
            except Exception as e:
                status = f"disconnected ({type(e).__name__})"
                ws = None

        # Draw.
        screen.fill((24, 24, 28))
        mode = "INTAKE" if fly * INTAKE_SIGN > 0 else "OUTPUT" if fly else "off"
        lines = [
            f"bridge: {status}",
            "",
            f"drive  vx={vx:+.2f}  wz={wz:+.2f}  (max {vx_max:.2f} / {wz_max:.1f})",
            f"flywheels: {mode:<6}  speed {fly_speed:.1f}  (- =)",
            f"compressor: {'ON' if air else 'off'}  (hold K)   valve: {'OPEN' if valve else 'closed'}  (hold H)",
            "",
            "u i o / m , .  drive   J in  L out  K air  H valve",
            "q/z w/x e/c speeds   Space stop   Esc quit",
            "Keep this window focused while driving.",
        ]
        for i, t in enumerate(lines):
            screen.blit(font.render(t, True, (230, 230, 230)), (14, 14 + i * 28))
        pygame.display.flip()
        clock.tick(SEND_HZ)

    if ws is not None:
        try:
            send_stop(ws)
            ws.close()
        except Exception:
            pass
    pygame.quit()


if __name__ == "__main__":
    main()
