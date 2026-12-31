# Grocery Getter

> Everything about the robot in one place: the project writeup, how the hardware and software fit together, networking, firmware, MOSFET wiring and troubleshooting.
>
> **Dec 30, 2026: it drives.** Both flywheel servos, the compressor, the solenoid valve (H key) and home Wi-Fi all work.

## Quick start

| Do this | How |
|---|---|
| Drive it (Mac window) | double-click **`GroceryGetter Teleop.command`** on the Desktop, or `mbot-teleop` in a terminal |
| SSH in | double-click **`GroceryGetter SSH.command`**, or `mbot` in a terminal |
| Run a command on the robot | `mbot '<command>'` |
| Test the flywheels / compressor | `mbot 'python3 ~/gg_test.py 0.3 0 0 1.5'` (args: SV2 SV3 compressor seconds) |
| Test the solenoid | `mbot 'python3 ~/gg_solenoid.py 0.5'` (open for 0.5 s) |

Everything picks the connection by itself: the Ethernet cable if it's plugged in, else home Wi-Fi (`mbot330-uniq.local`, currently 10.0.0.221), else the last school IP.

# Part 1: The project

Robot built on an MBot Classic: a Raspberry Pi 4 (Ubuntu 24.04, ROS 2 Jazzy)
plus Raspberry Pi Pico control board, flywheel intake, and a pneumatic piston,
with an ESP32 as an extra USB I/O board.

Project manager, intake and flywheel lead, and upper chassis CAD (every mount and every four-bar part).

<p align="center">
  <img src="../media/robot.jpg" height="360" alt="Grocery Getter on the bench">
  <img src="../media/render.jpg" height="360" alt="Grocery Getter CAD render">
</p>

## The challenge

The robot had to survive three events: a terrain course (foam, sand, steps, printed terrain, and a water pit), a cone course picking up groceries into a basket within 6 minutes, and size-independent performance metrics (velocity in body lengths per second, cost of transport, and maximum payload). The groceries are deliberately mismatched: a raw egg, a 3D printed banana, foam corn, 3D printed bread, and a 200 g weighted apple. A grab strong enough for the apple can crush the egg. The robot had to start inside a 30 cm cube, and weight counted against us on every metric. It also had to show:

- Non-traditional actuation
- A molded or cast part
- A custom PCB
- Two or more fabrication methods in the FRB Makerspace
- A machined part from the Wilson Center

## Owned...

Project management and the intake (four-bar). On November 17 I broke the prompt and every requirement into a Jira backlog of 38 tickets, so each spec had a named owner and nothing would surface for the first time in the final report. I set the budget and build priorities, coordinated ordering across the team, and pushed open design decisions to a close. On the hardware side I owned the intake arm and flywheel subsystem, and I CADed the entire upper chassis: every mount and every part of the four-bar linkage that tilts the intake down to the floor and back up to the basket.

## How we got to the design

- Ideation: Crazy 8s (24 ideas over three rounds: locomotion, manipulation, water) and a TRIZ pass that found five design contradictions. The main one was the strong grip the apple needs against the gentle grip the egg needs. We ranked concepts on weight, envelope length, grab reliability, and cost
- The pivot: our proposal was an amphibious rover with four 12 cm wheels, a sealed floating hull, and a granular jamming gripper, all designed around the water pit. Once we put weight and length first, that concept lost
- We switched to a tracked drive that handles foam, sand, steps, and printed terrain; one pneumatic intake arm with cast flywheels that can take all five objects with the same motion; and skipping water entirely to protect the electronics and save weight
- Drive: printed TPU treads on custom sprockets, belt-driven (18T pulley to 24T sprocket) by two 25D encoder gearmotors, on 3/8" hex axles in flanged bearings
- Intake: a four-bar arm raised and lowered by a 3/4" bore by 4" stroke air cylinder, fed by a solenoid valve, air tank, and pump. Cast flywheels on their own motor pull food in, and the arm tilts down to grab off the ground

<p align="center">
  <img src="../media/CAD_walkthrough.jpeg" height="300" alt="CAD walkthrough">
</p>

## The intake and four-bar linkage

The intake went through three rounds: wedge and scoop shapes on a whiteboard (which set a 1 inch ground clearance for the intake lip), a tilting linkage sketch with a pneumatic cylinder chosen to drive it, and the final pneumatic four-bar with the flywheels on a separate motor.

- The linkage geometry depends on stroke, so the arm couldn't be locked until the cylinder was chosen. We settled on 4" of stroke, and I built the four-bar around it, targeting a 3 inch drop-off height into the basket
- Giving the flywheel its own motor (decided November 19) decoupled spinning the wheels from moving the arm, which simplified the linkage and the controls
- Why a four-bar: a single pivot swings the intake through a plain arc, so its angle to the floor changes as it lifts. A four-bar couples that angle to the arm's position, so the intake tilts down to grab off the floor and comes back up to the basket in one cylinder stroke
- The intake only rocks between the floor and the basket, with the cylinder's stroke setting both end stops, so the linkage runs as a piston-driven rocker, with the transmission angle kept away from 0° and 180° across the stroke to stay out of toggle
- Cylinder force: bore area = π(0.75 in / 2)² = 0.442 in² (285 mm²), so every 10 psi of supply gives about 4.4 lbf (19.7 N) of push. The heaviest object, the 200 g apple, weighs 1.96 N, lifted along with the intake, flywheels, and flywheel motor at the arm's worst-case angle

<p align="center">
  <img src="../media/four_bar.jpeg" height="300" alt="Four-bar">
  <img src="../media/object_pickup.jpeg" height="300" alt="Object pickup">
</p>

## Building it

- Molding and casting: flywheels cast in 3D printed molds
- 3D printing: PLA, PETG, and TPU parts on Bambu A1, A1 mini, and P2S printers in the FRB Makerspace
- Laser cutting: baseplate. Machining: 3/8" steel hex shaft with tapped ends, made in the Wilson Center
- Tolerancing for print: sprocket bearing pockets about 0.002 in undersize for a press fit, flanged bearing pockets deepened so the flange seats square, and pulley bores opened up for set screw retention
- Pneumatics: cylinder, solenoid valve, air tank, pump, 1/4" tubing, M5 and 1/8" NPT fittings. Electronics: custom control board for the drive motors, pneumatics, and servos
- Budget: $239.70 of a $240 budget, most of it on pneumatics
- Process: Jira Scrum board with three sprints. We closed 10 of 38 tickets in the first 4 days. Each ticket had one assignee, a subsystem field, and labels (purchase, print, machine, test, decision)

[![Terrain traversal (click for video)](../media/terrain_traversal_poster.jpg)](../media/terrain_traversal.mp4)

*Terrain traversal: click for the video.*

## What I learned...

- Constraints should pick the concept. Our first concept was designed around the hardest obstacle, the water. Ranking on weight and length instead changed the whole robot, for the better
- Lock the dependencies first. The four-bar could not be finished until stroke length was fixed. Next time I would make the actuator purchase a ticket that blocks design, and close it in week one
- Decouple where you can. Moving the flywheel onto its own motor removed a whole set of linkage and control problems
- Print for the fit, not the nominal
- Leave integration time for the riskiest subsystem. Pneumatics had the most parts and the longest supply chain, and it was the piece that ran out of time
- Make the board the source of truth. Every spec in Jira with one owner meant every requirement had someone accountable for it

## Where I would take it next

- Finish and test the full pneumatic loop (pump, tank, solenoid, cylinder) and tune the cycle time
- Add the water event back with a sealed electronics bay once the core robot is reliable

**Skills:** Project Management · Four-Bar Linkage · Pneumatics · CAD · Tracked Drivetrain · Mold Making & Casting · FDM 3D Printing · Machining · Jira Scrum · TRIZ

## CAD

| File | What it is |
|---|---|
| [`GROCERY_GETTER.fbx`](../cad/GROCERY_GETTER.fbx) | full assembly export (FBX, opens in Blender, Fusion, etc.) |
| [`grocery_getter.glb`](../cad/grocery_getter.glb) | lightweight web model (glTF binary), the one used on yulei-machine-shop.com |


---

# Part 2: How the robot works

## System overview

```
                         ┌──────────────── Raspberry Pi 4 (Ubuntu 24.04, ROS 2 Jazzy) ───────────────┐
Mac teleop.py ─ws:5005──►│ mbot-bridge ──┐                                                            │
                         │               ├──LCM (multicast on lo)──► lcm_serial_server ──USB──► Pico │──► drive M0/M1, encoders, IMU
ssh + ROS teleop ───────►│ lcm_bridge.py ┘        ▲                                                   │──► flywheel servos SV2 / SV3
                         │      │                 └── MBOT_SERVO_CMD pwm[2] ──► GPIO26 ──► MOSFET #1 ─┼──► compressor
                         │ esp32_io.py ──USB serial──► ESP32 ─► 6 servos · 8 MOSFET/PWM outs · 5 ADC │──► solenoid (MOSFET #2 on GPIO16)
                         └────────────────────────────────────────────────────────────────────────────┘
```

- **Pico** (MBot control board) runs the drive: motors, encoders, IMU, odometry, plus the two flywheel servos.
- **Pi** runs the services that bridge everything, and switches the compressor from one of its own pins.
- **ESP32** is a USB I/O expander for anything new (more servos, valves, sensors).
- **Mac** runs the keyboard teleop window and SSH.

## Hardware map

### Pico / MBot control board

| Port | Used for | Notes |
|---|---|---|
| M0 / M1 | left / right drive motors | 25D encoder gearmotors |
| M2 / M3 | **unused, keep them that way** | M2 PWM = GPIO12 = **SV2**, M3 PWM = GPIO20 = **SV3** |
| SV0 / SV1 | unusable | share pins with M0 / M1 |
| **SV2** | flywheel servo A | `MBOT_SERVO_CMD pwm[0]` |
| **SV3** | flywheel servo B | `pwm[1]`, counter-rotating (bridge applies sign −1) |

- Servo pulses run 500–2500 µs (full 270° travel; ±1.0 command = ±1000 µs around 1500).
- A command of 0 sends **no pulses** (the servo goes limp), and the firmware stops the servos 250 ms after the last command.
- FRAM has **no motor calibration**, so the firmware uses defaults (slope 0.075, intercept 0.08). Run `mbot_calibrate_classic` sometime for proper speed control.

### Pi GPIO

| Header pin | GPIO | Used for |
|---|---|---|
| 37 | GPIO26 | compressor MOSFET trigger (on while `pwm[2] > 0.5`, off 0.3 s after the last command) |
| 39 | GND | MOSFET signal ground |
| 7 / 11 | GPIO4 / GPIO17 | Pico BOOTSEL / RUN lines (the boot script drives them; leave them alone) |

### ESP32 I/O board (ESP-WROOM-32 devkit, CP2102 USB)

| Function | ESP32 GPIO | ROS topic on the Pi |
|---|---|---|
| Servos 0–5 | 13, 14, 27, 26, 25, 33 | `/esp32/servo0..5`: pulse in µs (500–2500), 0 = limp |
| Outputs 0–7 | 16, 17, 18, 19, 21, 22, 23, 4 | `/esp32/out0..7`: 0..1 (0 / 1 = MOSFET off / on, between = 20 kHz PWM) |
| Analog in 0–4 | 32, 34, 35, 36 (VP), 39 (VN) | `/esp32/analog`: volts, 20 Hz, max ~3.1 V |

- **Planned use:** `out0` (GPIO16) drives the solenoid MOSFET.
- Commands latch: the node resends them at 10 Hz.
- If USB or the Pi dies for 0.5 s, the ESP32 turns everything off by itself.
- Never power servos from the ESP32's 3V3 or 5V pins. Give them their own 5–6 V supply, with its ground tied to the ESP32 ground.

---

## Networking and SSH

| Situation | How to connect |
|---|---|
| Ethernet cable (Mac USB-LAN adapter) | Pi is **192.168.2.2** (static), Mac needs **192.168.2.1** on the adapter |
| Home Wi-Fi | `mbot330-uniq.local` (mDNS), currently **10.0.0.221** |
| School (eduroam) | IP changes; `mbot_ssh.sh` caches the last one in `~/.mbot_last_ip` |

**One command for all three:** `mbot` (an alias in `~/.zshrc` for `~/mbot_ssh.sh`; the repo copy is `mac/mbot_ssh.sh`)

```
./mbot_ssh.sh                      # auto: cable → home Wi-Fi → school
./mbot_ssh.sh eth|home|school      # force one route
./mbot_ssh.sh ~/mbot_ros/teleop.sh # run a command instead of a shell
```

SSH config aliases: `ssh mbot` (cable), `ssh mbot-home` (mDNS), `ssh mbot-wifi` (old school IP).

**Cable details:**
- If the adapter has a link but no address: `sudo ifconfig en7 alias 192.168.2.1 255.255.255.0`. The script does this for you.
- macOS Internet Sharing also gives the Pi 192.168.2.2 and internet at home. It can clash with the manual alias, so turn it off if SSH won't connect.
- On boot the Pi takes about 60 s before SSH answers.

**Home Wi-Fi:** set up on Dec 30 with `sudo ~/setup_home_wifi.sh` (NetworkManager profile `home-wifi`, autoconnect). The Pi joins home Wi-Fi or eduroam by itself, and the cable keeps its static 192.168.2.2 alongside, so you can plug in or unplug any time.

**Mac shortcuts:**
- `~/.zshrc`: `alias mbot='~/mbot_ssh.sh'`, `alias mbot-teleop='(cd ~/mbot_teleop && .venv/bin/python teleop.py)'`. Open a new terminal or `source ~/.zshrc`.
- Desktop: `GroceryGetter Teleop.command`, `GroceryGetter SSH.command` (double-click).

---

## Software on the Pi

### Services (systemd)

| Service | What it does |
|---|---|
| `mbot-start-network` | boots the Pico via its RUN/BOOTSEL GPIOs (networking parts were removed) |
| `mbot-lcm-serial` | `lcm_serial_server`: LCM ⇄ Pico over `/dev/mbot_lcm` |
| `mbot-bridge` | websocket server on **:5005** (what the Mac teleop talks to) |
| `mbot-ros-bridge` | `~/mbot_ros/lcm_bridge.py`: ROS 2 ⇄ LCM, compressor GPIO |
| `lcm-multicast-route` | adds `224.0.0.0/4 dev lo` so LCM works with **no network** (without it, all LCM services crash-loop) |
| `esp32-io` | `~/mbot_ros/esp32_io.py`: ESP32 I/O over USB serial; also listens to LCM `ESP32_OUT_CMD` for the H key |

`mbot-ros-bridge` runs as user `mbot`. To restart it without sudo, kill the process and systemd restarts it:
`mbot 'pkill -f "^python3 /home/mbot/mbot_ros/lcm_bridge"'`

**ROS 2 discovery gotchas (both bit us on Dec 30):**
1. The lo multicast route that LCM needs also breaks DDS discovery for nodes using the default `SUBNET` range. So `lcm_bridge.py`, `esp32_io.py` and `teleop_key.py` force `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` before `import rclpy`, and `~/.bashrc` exports the same. Any new ROS script needs that line too.
2. A node started **before** Wi-Fi or Ethernet comes up silently loses discovery when the network changes. That's why the terminal teleop once couldn't drive: `/cmd_vel` had 0 subscribers. Fix: `sudo ~/fix_ros_on_network_change.sh` once. It installs a NetworkManager hook that restarts `mbot-ros-bridge` and `esp32-io` whenever wlan0 or eth0 goes up or down.

### ROS 2 topics

| Topic | Type | Meaning |
|---|---|---|
| `/cmd_vel` | Twist | drive (linear.x, angular.z); stops 0.5 s after the last message; capped at 1.5 m/s and 8 rad/s, then desaturated to wheel_max 0.51 m/s so arcs keep turning |
| `/flywheel_cmd` | Float32 | −1..1, + = intake; stops 0.3 s after the last message |
| `/pump_cmd` | Float32 | hold-to-run compressor, stops 0.3 s after the last message |
| `/odom` | Odometry | from LCM `MBOT_ODOMETRY` + `MBOT_VEL` |
| `/esp32/*` | see ESP32 table | `/esp32/out0` = solenoid (latches) |

### LCM channels

`MBOT_VEL_CMD` (twist2D_t) · `MBOT_SERVO_CMD` (mbot_motor_pwm_t: `pwm[0]` SV2, `pwm[1]` SV3, `pwm[2]` compressor) · `ESP32_OUT_CMD` (mbot_motor_pwm_t: `pwm[0]` = ESP32 out0 / solenoid, hold-to-run, off 0.3 s after the last message) · `MBOT_ODOMETRY` · `MBOT_VEL`.
URL: `udpm://239.255.76.67:7667?ttl=1`.

### Other Pi tools

- `~/mbot_ros/power_monitor.py`, `cot_log.py`: power and cost-of-transport logging to `~/cot_logs` (needs SW2 on current-sense).
- `~/mbot_ros/motor_test.py`, `bringup.py`.
- `~/gg_test.py SV2 SV3 COMP SECS`: streams `MBOT_SERVO_CMD` for SECS, then zeros. E.g. `0.3 0 0 1.5` = SV2 at 30 % for 1.5 s; `0.3 -0.3 0 1.5` = both, intake; `0 0 1 1` = compressor 1 s.
- `~/gg_solenoid.py SECS`: opens the solenoid (`/esp32/out0`) for SECS, then closes it.

---

## Teleop

**Mac window** (`mac/teleop.py`; keys only work while the window is focused):

```
mbot-teleop          # or: cd ~/mbot_teleop && .venv/bin/python teleop.py [host]
                     # no host = cable 192.168.2.2, else mbot330-uniq.local, else the cached Wi-Fi IP
```

| Key | Action |
|---|---|
| `u i o` / `m , .` | drive: forward-left / forward / forward-right, back-left / back / back-right |
| `J` (hold) | flywheels intake |
| `L` (hold) | flywheels output |
| `K` (hold) | compressor |
| `H` (hold) | solenoid valve open (ESP32 out0) |
| `H` + `K` | raise the arm: valve opens first, compressor starts 0.2 s later (shared 3 A pack) |
| `q/z` `w/x` `e/c` | all / linear / turn speed ±10 % |
| `-` `=` | flywheel speed |
| Space | stop everything |
| Esc | quit (sends stop) |

The valve closes on releasing H, Space, Esc, or a lost connection (the Pi turns it off 0.3 s after the last command).

**Arm up and down** depends on the valve type (still to confirm: count its air ports):
- **3-port (3/2):** H + K = up, H alone = hold up, release = the arm drops as the air vents.
- **2-port:** H + K fills the cylinder, but releasing H locks the air in. It can't come down by itself, so it needs a vent path or a 3-port valve.

**Terminal (ROS) teleop:** `ssh -t mbot ~/mbot_ros/teleop.sh`. Same layout, and K holds the compressor (no H key yet). It goes through ROS, so it's affected by the discovery gotchas above. The Mac window goes straight to LCM and isn't.

---

## Firmware

### Pico (`~/mbot_firmware` on the Pi, a fork of MBot firmware v1.2.0)

- Adds the flywheel servo channel `MBOT_SERVO_CMD = 240` (SV2 + SV3, 250 ms watchdog) and the uncalibrated-defaults fallback.
- Current build: `~/mbot_classic_2servo_2026-12-18.uf2`. The older compressor-on-M2 version is kept as `src/mbot_classic.c.bak-compressor-m2`.
- Build: `cd ~/mbot_firmware/build && make -j4 mbot_classic_v1.2.0`. The pico-sdk is rebuilt from stock 1.4.0 + the MBot dual-USB patch.
- Flash: `ssh -t mbot sudo ~/flash_pico.sh [file.uf2]`. This also installs a udev rule so picotool works without sudo afterwards.
- No-button BOOTSEL: open `/dev/mbot_tty` at 1200 baud, then `picotool load <uf2>` + `picotool reboot`.

### ESP32 (`esp32_io/esp32_io.ino`)

- Text protocol at 115200 baud: `S <i> <us>` servo, `O <i> <duty>` output, `X` all off, `?` pin map. It replies `READY mbot-esp32-io v1` on boot, `A <mV>…` telemetry, and `W` when the watchdog trips.
- Build on the Mac: `arduino-cli compile --fqbn esp32:esp32:esp32 --output-dir build esp32_io` (esp32 core 4.0.0).
- Flash from the Pi, no sudo: `scp build/esp32_io.ino.merged.bin mbot@192.168.2.2:esp32_io/ && ssh mbot ~/esp32_io/flash.sh`. It runs at 115200 because higher baud rates failed. Hold **BOOT** if it sticks at "Connecting...".

---

# Part 3: Wiring the MOSFETs (compressor + solenoid)


Two of the dual-MOSFET trigger modules ("D4184 / 5–36 V 400 W 15 A"), one per load.
Everything goes into screw terminals, so there's no soldering.

| Load | Module | Trigger (signal) from | Software |
|---|---|---|---|
| Compressor | module #1 | **Pi GPIO26** = header **pin 37**, GND = **pin 39** | teleop **K** (hold) |
| Solenoid | module #2 | **ESP32 GPIO16**, GND = any ESP32 **GND** pin | `/esp32/out0` |

---

## 1. Know the module's terminals

Each module has **three** groups of terminals. The silkscreen names vary a little between batches:

| Group | Labels you might see | Goes to |
|---|---|---|
| Power in | `VIN+` `VIN−` / `DC+` `DC−` | battery + / battery − |
| Load out | `OUT+` `OUT−` / `LOAD+` `LOAD−` | the compressor or solenoid (+ the diode) |
| Signal | `TRIG/PWM` + `GND` / `SIG` `GND` / `PWM+` `PWM−` | Pi or ESP32 pin + its ground |

`OUT+` is tied straight to `VIN+` on the board. The MOSFETs switch the **−** side.
That means `OUT+` always has battery voltage on it. Don't let it touch the frame or another wire.

---

## 2. Compressor (module #1)

```
 BATTERY +  ───────────────┬──────────────► VIN+   ┌─────────────────┐
                           │                       │                 │
 BATTERY −  ───────────────┼──────────────► VIN−   │   MOSFET MODULE │
                           │                       │       #1        │
              compressor + (red) ◄─┬────── OUT+    │                 │
                                   │               │                 │
                         diode STRIPE              │                 │
                         diode plain               │                 │
                                   │               │                 │
              compressor − (blk) ◄─┴────── OUT−    │                 │
                                                   │                 │
 Pi pin 37 (GPIO26) ──────────────────────► TRIG+  │                 │
 Pi pin 39 (GND)    ──────────────────────► GND    └─────────────────┘
```

Steps, **with the battery unplugged**:

1. Battery **+** → `VIN+`, battery **−** → `VIN−`. Use thick wire (18–20 AWG).
2. Compressor red → `OUT+`, compressor black → `OUT−`. Use thick wire.
3. Diode: put its **striped end in `OUT+`** and its plain end in `OUT−`, in the same screw terminals as the compressor wires. Twist each leg together with its wire first if the terminal is cramped.
4. Pi **pin 37** → `TRIG+` (or `SIG` / `PWM+`), and Pi **pin 39** → the signal `GND`. Thin jumper wire is fine.

Pi header: pins 37 and 39 are the last two pins of the odd-numbered row, at the USB end. The odd row is the **inner** row, away from the board edge:

```
 ... 35 [ ] [ ] 36
     37 [X] [ ] 38     ← 37 = GPIO26 → TRIG+
     39 [G] [ ] 40     ← 39 = GND    → signal GND
```

---

## 3. Solenoid (module #2)

Same thing, but the signal comes from the ESP32.

```
 BATTERY +  ──────────────────────────────► VIN+   ┌─────────────────┐
 BATTERY −  ──────────────────────────────► VIN−   │   MOSFET MODULE │
                                                   │       #2        │
              solenoid wire A ◄────┬────── OUT+    │                 │
                         diode STRIPE              │                 │
                         diode plain               │                 │
              solenoid wire B ◄────┴────── OUT−    │                 │
                                                   │                 │
 ESP32 GPIO16 (label "16" / "RX2") ───────► TRIG+  │                 │
 ESP32 GND    ────────────────────────────► GND    └─────────────────┘
```

1. Battery **+** → `VIN+`, battery **−** → `VIN−` (it can share the compressor's battery leads).
2. The solenoid's two wires go to `OUT+` / `OUT−`. A plain 2-wire solenoid works either way round.
3. Diode: **stripe in `OUT+`**, plain end in `OUT−`. **This one is mandatory.** A coil without a diode kills the MOSFET.
4. ESP32 **GPIO16** → `TRIG+`, ESP32 **GND** → signal `GND`.

**Check the coil voltage** printed on the solenoid. It has to match the battery: a 12 V coil on a 12 V battery is fine, but a 5 V or 6 V coil on 12 V will cook in seconds.

---

## 4. The diode, in one picture

```
     ┌──────────┐▌
 ────┤  1N4007  │▌────        ▌ = silver/white stripe
     └──────────┘▌
   plain end      stripe end
   → OUT−         → OUT+
```

- Use a 1N4007 or 1N5819; either works. Put one on **each** module.
- **If it's backwards** (stripe on `OUT−`), it shorts the output: the load won't run and the diode or board gets hot. Unplug the battery and flip it.

---

## Power (as built, Dec 30)

- The MBot board and Pi run from the MBot battery, kept plugged in and charging during testing.
- A **second 12 V TalentCell (3 A max)** feeds both MOSFET modules through a barrel-to-screw adapter with inline fuses.
- The two batteries share **ground only**. Never join their + sides.
- The compressor's diode is a 1N4001 (1 A): drive it fully on or off, no PWM.

## 5. Grounds

The battery −, Pi GND and ESP32 GND should all end up connected. On the MBot they already are, through the control board and USB.
If a module's LED never turns on even though the code is sending, a missing ground between the signal source and the module is the usual cause.

---

## 6. Test it in order

**A. With no load connected** (leave the compressor and solenoid unplugged; battery on):

- Compressor module: hold **K** in `mac/teleop.py`. The module's LED should come on while K is held and go off about 0.3 s after you let go.
  - Or test from the Pi: `ssh mbot` and then
    ```
    python3 -c "import lcm,time; from mbot_lcm_msgs.mbot_motor_pwm_t import mbot_motor_pwm_t as M; lc=lcm.LCM('udpm://239.255.76.67:7667?ttl=1')
    for _ in range(20):
        m=M(); m.utime=int(time.time()*1e6); m.pwm=[0,0,1.0]; lc.publish('MBOT_SERVO_CMD',m.encode()); time.sleep(0.05)"
    ```
    That keeps it on for about 1 s.
- Solenoid module (needs the `esp32-io` service: `ssh -t mbot sudo ~/esp32_io/install_service.sh` once):
  ```
  ros2 topic pub --once /esp32/out0 std_msgs/Float32 "{data: 1.0}"   # LED on
  ros2 topic pub --once /esp32/out0 std_msgs/Float32 "{data: 0.0}"   # LED off
  ```

**B. Then connect the loads** (battery unplugged while you wire) and repeat the same commands. The compressor should run and the solenoid should click.

---

## 7. If something's wrong

| Symptom | Likely cause |
|---|---|
| LED never comes on | signal and ground swapped, no shared ground, wrong pin (pin 37 = GPIO26), or the bridge / esp32-io service isn't running |
| LED on, load does nothing | `VIN` not powered, a loose load wire, or the diode is backwards (shorting OUT) |
| Load always on, even with the signal unplugged | `OUT−` is touching battery − somewhere (it bypasses the MOSFET), or the board is dead (MOSFET failed shorted) |
| Board or diode gets hot | diode backwards, or the load draws more than the module can handle |
| Compressor weak | battery low, or the wire is too thin. Measure the voltage across OUT+ / OUT− while it's running |
| Solenoid buzzes or gets hot when held on | normal-ish for long holds. The ESP32 can drop it to ~40 % PWM after pull-in (`{data: 0.4}`) |
| ESP32 resets when the solenoid fires | the spike is coupling into the ESP32: check the diode, and keep the solenoid wires away from the USB and signal wires |

---

## 8. Safety

- Wire everything with the **battery unplugged**.
- `OUT+` = battery voltage at all times.
- Put a fuse (5–10 A) in the battery + line if you have one.
- Don't run either load from a breadboard; the contacts are only good for about 1 A.

---

# Part 4: Troubleshooting and status

## Common problems

| Symptom | Cause / fix |
|---|---|
| SSH times out on the cable | Pi still booting (~60 s); the adapter has no link (`ifconfig en7 \| grep status` should say active); cable or adapter loose; Internet Sharing clashing with the manual 192.168.2.1 |
| Robot won't drive, services restarting forever | LCM has no multicast route: check `ip route \| grep 224` on the Pi, and if it's missing run `sudo ~/fix_lcm_route.sh` |
| Robot won't drive, no `/dev/mbot_*` | Pico isn't on USB: reseat the Pi ↔ Pico USB cable, check board power and battery. `lsusb` should show `2e8a:000b` (running) or `2e8a:0003` (BOOTSEL, so flash it) |
| Pico stuck in BOOTSEL (`2e8a:0003`) | `ssh -t mbot sudo ~/flash_pico.sh` |
| Flywheels spin the same way | flip `servo_b_sign` in `lcm_bridge.py` / `SERVO_B_SIGN` in `teleop.py` |
| Speed control rough | motors uncalibrated: flash and run `mbot_calibrate_classic` |
| Pi "throttled" warnings | battery low or a supply dip: check the battery |
| Terminal teleop runs but the robot doesn't move | the ROS bridge lost discovery after a network change: `mbot 'pkill -f "^python3 /home/mbot/mbot_ros/lcm_bridge"'`, and install the permanent fix `sudo ~/fix_ros_on_network_change.sh` |
| Solenoid / `/esp32/*` commands do nothing | same discovery issue, or the esp32-io service is down: `systemctl status esp32-io`. The H key uses LCM, so it's not affected by discovery |
| Pi freezes, Ethernet jack goes dark | power-cycle the Pi (unplug USB-C for 5 s). Files written just before a freeze can come back empty. Seen once on Dec 30 |

## Status (as of Dec 30, 2026)

- [x] Cable SSH and `mbot_ssh.sh`; `mbot` / `mbot-teleop` shortcuts
- [x] LCM multicast route fix installed
- [x] Two-servo firmware flashed; servos rewired to SV2 + SV3 and tested
- [x] Compressor on MOSFET #1 (Pi GPIO26), tested from software
- [x] Solenoid on MOSFET #2 (ESP32 GPIO16), tested from software; **H** key in the Mac teleop
- [x] `esp32-io` service installed, `esp32_io` firmware restored
- [x] Home Wi-Fi (`home-wifi` profile)
- [x] **The robot drives**
- [x] Live Pi code synced into the repo
- [ ] `sudo ~/fix_ros_on_network_change.sh` (permanent fix for the discovery loss)
- [ ] Confirm the valve type (2- vs 3-port) and tune the arm up/down
- [ ] Tube up the tank. Relief valve and gauge first: tank max 125 psi, planned ~60 psi, nothing shuts the compressor off by pressure
- [ ] H key in the terminal teleop too
- [ ] Motor calibration (`mbot_calibrate_classic`)

## Where things live

| What | Where |
|---|---|
| Repo (local) | `~/Desktop/projects/GroceryGetter` → github.com/fuyu27/GroceryGetter |
| Mac teleop + venv | `~/mbot_teleop/` |
| Pi code | `~/mbot_ros/`, `~/esp32_io/`, `~/mbot_firmware/`, setup scripts in `~` |
| CAD | `~/Desktop/GROCERY_GETTER.fbx` (original), `cad/` in the repo |
