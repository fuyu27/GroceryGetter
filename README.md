# GroceryGetter

Robot built on an MBot Classic: a Raspberry Pi 4 (Ubuntu 24.04, ROS 2 Jazzy)
plus the MBot control board (Raspberry Pi Pico), flywheel intake, and a pneumatic piston,
with an ESP32 as an extra USB I/O board.

## Architecture

```
Mac ──websocket :5005──► mbot-bridge ─┐
Mac ──ssh── ROS 2 teleop ─► lcm_bridge.py ──LCM──► lcm_serial_server ──USB──► Pico
                               │                                            (drive M0/M1,
                               └─ Pi GPIO26 ──► MOSFET ──► compressor         encoders, IMU,
Pi ──USB── ESP32 (esp32_io.py)  ─► 6 servos, 8 MOSFET/PWM outs, 5 ADC          flywheels SV2/SV3)
```

| Piece | Where it runs | Notes |
|---|---|---|
| `mac/teleop.py` | Mac | pygame window, hold-to-run keys, talks to the MBot Bridge websocket |
| `mac/mbot_ssh.sh` | Mac | SSH via cable / home Wi-Fi (mDNS) / cached school IP |
| `pi/mbot_ros/lcm_bridge.py` | Pi (systemd `mbot-ros-bridge`) | ROS 2 ⇄ LCM: `/cmd_vel`, `/flywheel_cmd`, `/pump_cmd`, `/odom`; compressor on GPIO26 |
| `pi/mbot_ros/esp32_io.py` | Pi (systemd `esp32-io`) | `/esp32/servoN` (µs), `/esp32/outN` (0..1), `/esp32/analog` |
| `esp32_io/esp32_io.ino` | ESP32 | serial protocol `S i us` / `O i duty` / `X`, 500 ms watchdog |
| `firmware/` | Pico | changes to the MBot firmware fork (flywheel servo channel `MBOT_SERVO_CMD`) |
| `docs/` | — | wiring notes, motor debugging log |

## Hardware map

- Drive: M0 / M1. **M2 / M3 unused**: they share Pico pins with SV2 / SV3.
- Flywheel servos: SV2 (`pwm[0]`), SV3 (`pwm[1]`), 500–2500 µs, firmware stops them 250 ms after the last command.
- Compressor: MOSFET module, trigger on Pi GPIO26 (header pin 37, GND pin 39), driven by `MBOT_SERVO_CMD pwm[2] > 0.5`.
- ESP32 pins: servos 13, 14, 27, 26, 25, 33 · outputs 16, 17, 18, 19, 21, 22, 23, 4 · ADC 32, 34, 35, 36, 39.
- Every coil or motor on a MOSFET gets a flyback diode (1N4007 / 1N5819, stripe on OUT+).

## Teleop keys (`mac/teleop.py`)

`u i o / m , .` drive · `J` intake · `L` output · `K` (hold) compressor ·
`q/z w/x e/c` speed · `- =` flywheel speed · Space stop · Esc quit

```
cd mac && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python teleop.py [host]
```

## ESP32

```
arduino-cli compile --fqbn esp32:esp32:esp32 --output-dir esp32_io/build esp32_io
scp esp32_io/build/esp32_io.ino.merged.bin mbot@192.168.2.2:esp32_io/
ssh mbot ~/esp32_io/flash.sh          # hold BOOT if stuck at "Connecting..."
```

## Keeping this repo in sync with the robot

The Pi holds the live copies. Pull them in with:

```
./scripts/sync_from_pi.sh && git status
```
