# MBot: one drive motor dead — debug notes (2026-12-08)

## TL;DR
- **The left motor (M0) is the dead one.** Telemetry shows the right encoder at **−75,511 ticks** and the left at **−1** after driving around.
- **The firmware pins are not the problem.**
  - Both wheels go through identical code: same motor driver, same parameters, the same PWM block on the chip.
  - The right wheel uses the same code path and works.
  - The flywheel servos use SV2/SV3, which share no pins with the drive motors.
- **The cause is almost certainly hardware**, in this order: what's plugged into SV0, the M0 connector or wire, the motor itself, the driver chip.

## Pin map (from `mbot/include/mbot/defs/mbot_pins.h`)

| Function | Motor slot | PWM (speed) | DIR | Encoder A/B | Servo header on the same pin |
|---|---|---|---|---|---|
| **Left drive** (`MOT_L`) | M0 | GPIO 2 | GPIO 14 | GPIO 6/7 | **SV0** |
| **Right drive** (`MOT_R`) | M1 | GPIO 3 | GPIO 15 | GPIO 8/9 | **SV1** |
| unused | M2 | GPIO 12 | GPIO 13 | GPIO 10/11 | SV2 → flywheel A |
| unused | M3 | GPIO 20 | GPIO 21 | — | SV3 → flywheel B |

- `MOT_L 0` and `MOT_R 1` are set in `include/config/mbot_classic_config.h`.
- **SV0 is physically the same signal as the left motor's PWM, and SV1 the same as the right's.** Anything plugged into SV0/SV1 sits on the drive motor's speed line.

## Evidence

Telemetry snapshot over LCM after driving:
```
MBOT_ENCODERS  ticks = [-1, -75511, 0]     # [left, right, unused]
MBOT_MOTOR_PWM       = [0, 0, 0]           # idle at time of read
ODOMETRY  x=0.71 y=-0.02 theta=2.73        # robot spun around one wheel
```

What the firmware does:
- Firmware: `src/mbot_classic.c`.
  - Left and right PWM are computed by the same function, `_calibrated_pwm_from_vel_cmd`.
  - Both are then sent with `mbot_motor_set_duty`.
- Uncalibrated fallback parameters are identical for all channels:
  - polarity 1
  - slope 0.075
  - intercept ±0.08
- The servo code only sets up the pins for SV2 (GPIO 12) and SV3 (GPIO 20). These are on PWM blocks 6 and 2, while the drive motors use block 1. Nothing is shared.

So software sends the left wheel the same thing it sends the right one. The left one just doesn't turn, or turns but its encoder reports nothing.

## Checklist (cheapest first)
1. **Unplug anything from SV0 and SV1.**
   - The flywheel servos were on SV0/SV1 and belong on SV2/SV3.
   - A servo on SV0 loads the left motor's PWM line.
   - It also twitches whenever the left wheel is driven.
2. **Reseat the M0 (left) motor connector on the control board**, including the encoder lead. Check for a pulled or bent pin or a broken wire at the motor end.
3. **Swap test.** Plug the left motor into the right (M1) port and the right motor into M0, then drive.
   - The problem moves with the motor → the motor, its wire or its encoder is bad.
   - The problem stays on M0 → the board side: the connector or the driver chip (DRV0).
4. **Spin test with only that motor**, robot on a block with the wheels off the ground:
   ```bash
   ssh mbot@192.168.2.2 python3 ~/mbot_ros/motor_test.py 0   # left
   ssh mbot@192.168.2.2 python3 ~/mbot_ros/motor_test.py 1   # right (control)
   ```
   It runs the motor at 35% for about 1 s, sends zero at the end, and prints the encoder change. Read the result like this:

   | Wheel spins? | Encoder ticks | Meaning |
   |---|---|---|
   | no | ~0 | No power to the motor. See steps 1–3, then the DRV0 chip or the battery/VMOT. |
   | yes | ~0 | The motor is fine but its **encoder** is dead or unplugged. Odometry will be wrong. |
   | yes | hundreds+ | Works. The earlier failure was intermittent, so suspect a loose connector. |
5. **If the board side is bad** (swap test points at M0): a channel can be moved in firmware by changing `MOT_L` to `2` (the M2 port) in `mbot_classic_config.h`. But M2's PWM is GPIO 12, which is where flywheel A is now. That flywheel would then have to move to a different free pin.

## Related
- Run `mbot_calibrate_classic` once both wheels work. Until then, speeds are rough guesses.
- Backup of the original Pico firmware: `~/pico_backup_mbot_basic_ros_2026-12-07.uf2`, on both the Pi and the Mac.

## Flywheel servos also dead

The software path checks out end to end:
- Teleop `J`/`L` sends `/flywheel_cmd`.
- `mbot-ros-bridge` turns that into the LCM channel `MBOT_SERVO_CMD`.
- `/usr/local/bin/lcm_serial_server` is the patched build. It subscribes to that channel and forwards it as serial topic 240.
- On the Pico, the firmware registers topic 240 and runs `mbot_update_servos()` on every loop. That outputs a 1000–2000 µs pulse at 100 Hz on **SV2 (GPIO 12) and SV3 (GPIO 20) only**.
- The PWM setup checks out: divider 19.125, wrap 65358, which gives 100.0 Hz.

So the flywheel servos only move if they are plugged into **SV2/SV3**.
- **On SV0/SV1 they get the drive motors' ~25 kHz PWM instead of servo pulses, so they do nothing.**
- **A servo plugged in backwards on SV0** (signal ↔ ground swapped) shorts GPIO 2 to ground. That would *also* kill the left drive motor.

One wiring mistake therefore explains both failures. Check:
1. **Servo headers.** Servos go on SV2 and SV3: signal on the inner pin (toward the Pico/SD card), +V in the middle, ground on the outer pin. Nothing goes on SV0/SV1.
2. **VMOT SELECT jumper** (next to the SD slot). It must be on **6V**.
   - With no jumper, the servo headers get no power.
   - On 12V, typical servos burn out. If a servo was ever run on 12V, it may already be dead.
3. **Servo type.** The firmware assumes *continuous-rotation* servos (1500 µs = stop). A standard 180° servo will only twitch to an angle and stop.

## Photo check (2026-12-08)
- The board is labelled **"eMBot Control Board V1.1"** with an **"eMBot PICO+"**.
- **SV3 and SV2 are empty.** Both servo cables (brown/red/orange) are plugged into the **SV1/SV0** end of the header. That confirms the wiring cause above.
- Fix: power off, then move the cables to SV2 and SV3.
  - Same orientation: brown on the row marked GND, red on 6V, orange on the signal row.
  - Then retest the left wheel with SV0 empty.
- The servos look like large standard metal-gear hobby servos. Check whether they are **360°/continuous** versions. A 180°/270° positional servo can't do multiple rotations.

## Wiring reference (from the official pinout PDF)
Source: https://mbot.robotics.umich.edu/assets/files/MBot_ControlBoard_Pinout.pdf

### Servo header: a 4×4 block, one row per servo
Each SVx has 4 pins, in this order: `DIR | ⎍ (signal) | 6V | GND`.
- The **DIR pin is the motor direction line**, not a servo pin, so leave it empty.
- A 3-wire servo uses the other three pins:

| Pin | DIR | ⎍ | 6V | GND |
|---|---|---|---|---|
| Servo wire | — (empty) | orange / yellow / white | red | brown / black |

- In the photo, DIR is the pin farthest from the "SVx" label and GND is the closest.
- Flywheel A goes on **SV2**, flywheel B on **SV3**. **Nothing goes on SV0/SV1**, because they are the drive motors' PWM pins.
- **Correction to the earlier notes:** the pinout says *"Servo power is always 6.5V"*. VMOT SELECT only picks the **drive motor** voltage, 6.5V or VPOWER (12V), so it doesn't affect the servos. 12V gives the 12V Pololu motors full speed.

### Motor/encoder ports: bottom edge, three 6-pin ports
Seen with the board edge toward you, the ports run `M2 | M1 | M0` from left to right (M0 is at the J7 end). Each port, left to right:

| Pin | ENC B | ENC A | 3V3 | GND | M | M |
|---|---|---|---|---|---|---|
| Pololu 25D wire | white | yellow | blue | green | red | black |

- **M0 = left wheel** (encoder pins GPIO 6/7) and **M1 = right wheel** (GPIO 8/9). M2 is unused.
- Swapping red and black only reverses that wheel. Calibration fixes direction.
- Swapping blue and green (3V3 and GND) can kill the encoder, so check those two carefully.

## 2026-12-08 ~12:20: Pico dead after rewiring
- The Pico is not on USB in normal mode or in the ROM bootloader.
- A rescan of every Pi USB port shows **nothing attached**: no enumeration errors, no over-current. Pi power is fine (throttled=0x0).
- The Pi's wires to the Pico's RUN (GPIO17) and BOOTSEL (GPIO4) read **0 even with the Pi's pull-ups on**. Something is pulling them to ground, which is what an *unpowered* Pico does. A loose wire would read 1.
- So the Pico has no 3.3 V. Its 3V3 rail is shared with the encoder 3V3 pins, so a motor/encoder wire shorting 3V3 to GND (blue/green swapped, or a plug shifted one pin) does exactly this.
- Next: unplug every motor and servo cable and replug USB.
  - Pico comes back → a cable short. Find it with a multimeter between 3V3 and GND (≈0 Ω = short).
  - Pico doesn't come back → the Pico or its regulator may be damaged.
- Re-check remotely: `sudo gpioget --bias=pull-up gpiochip0 4 17`. `1 1` = Pico powered.
