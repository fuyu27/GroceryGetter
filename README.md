# Grocery Getter

Robot built on an MBot Classic: a Raspberry Pi 4 (Ubuntu 24.04, ROS 2 Jazzy)
plus Raspberry Pi Pico control board, flywheel intake, and a pneumatic piston,
with an ESP32 as an extra USB I/O board.

Project manager, intake and flywheel lead, and upper chassis CAD (every mount and every four-bar part).

<p align="center">
  <img src="media/robot.jpg" height="360" alt="Grocery Getter on the bench">
  <img src="media/render.jpg" height="360" alt="Grocery Getter CAD render">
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
  <img src="media/CAD_walkthrough.jpeg" height="300" alt="CAD walkthrough">
</p>

## The intake and four-bar linkage

The intake went through three rounds: wedge and scoop shapes on a whiteboard (which set a 1 inch ground clearance for the intake lip), a tilting linkage sketch with a pneumatic cylinder chosen to drive it, and the final pneumatic four-bar with the flywheels on a separate motor.

- The linkage geometry depends on stroke, so the arm couldn't be locked until the cylinder was chosen. We settled on 4" of stroke, and I built the four-bar around it, targeting a 3 inch drop-off height into the basket
- Giving the flywheel its own motor (decided November 19) decoupled spinning the wheels from moving the arm, which simplified the linkage and the controls
- Why a four-bar: a single pivot swings the intake through a plain arc, so its angle to the floor changes as it lifts. A four-bar couples that angle to the arm's position, so the intake tilts down to grab off the floor and comes back up to the basket in one cylinder stroke
- The intake only rocks between the floor and the basket, with the cylinder's stroke setting both end stops, so the linkage runs as a piston-driven rocker, with the transmission angle kept away from 0° and 180° across the stroke to stay out of toggle
- Cylinder force: bore area = π(0.75 in / 2)² = 0.442 in² (285 mm²), so every 10 psi of supply gives about 4.4 lbf (19.7 N) of push. The heaviest object, the 200 g apple, weighs 1.96 N, lifted along with the intake, flywheels, and flywheel motor at the arm's worst-case angle

<p align="center">
  <img src="media/four_bar.jpeg" height="300" alt="Four-bar">
  <img src="media/object_pickup.jpeg" height="300" alt="Object pickup">
</p>

## Building it

- Molding and casting: flywheels cast in 3D printed molds
- 3D printing: PLA, PETG, and TPU parts on Bambu A1, A1 mini, and P2S printers in the FRB Makerspace
- Laser cutting: baseplate. Machining: 3/8" steel hex shaft with tapped ends, made in the Wilson Center
- Tolerancing for print: sprocket bearing pockets about 0.002 in undersize for a press fit, flanged bearing pockets deepened so the flange seats square, and pulley bores opened up for set screw retention
- Pneumatics: cylinder, solenoid valve, air tank, pump, 1/4" tubing, M5 and 1/8" NPT fittings. Electronics: custom control board for the drive motors, pneumatics, and servos
- Budget: $239.70 of a $240 budget, most of it on pneumatics
- Process: Jira Scrum board with three sprints. We closed 10 of 38 tickets in the first 4 days. Each ticket had one assignee, a subsystem field, and labels (purchase, print, machine, test, decision)

[![Terrain traversal (click for video)](media/terrain_traversal_poster.jpg)](media/terrain_traversal.mp4)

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
| [`cad/GROCERY_GETTER.fbx`](cad/GROCERY_GETTER.fbx) | full assembly export (FBX, opens in Blender, Fusion, etc.) |
| [`cad/grocery_getter.glb`](cad/grocery_getter.glb) | lightweight web model (glTF binary), the one used on yulei-machine-shop.com |

---

# Software and electronics

The full build and operations guide (networking, services, firmware, MOSFET wiring, troubleshooting, status) is in [`docs/GUIDE.md`](docs/GUIDE.md).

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
| `media/`, `cad/` | — | photos, terrain video, FBX and GLB models |

## Hardware map

- Drive: M0 / M1. **M2 / M3 unused**: they share Pico pins with SV2 / SV3.
- Flywheel servos: SV2 (`pwm[0]`), SV3 (`pwm[1]`), 500–2500 µs, firmware stops them 250 ms after the last command.
- Compressor: MOSFET module, trigger on Pi GPIO26 (header pin 37, GND pin 39), driven by `MBOT_SERVO_CMD pwm[2] > 0.5`.
- ESP32 pins: servos 13, 14, 27, 26, 25, 33 · outputs 16, 17, 18, 19, 21, 22, 23, 4 · ADC 32, 34, 35, 36, 39.
- Every coil or motor on a MOSFET gets a flyback diode (1N4007 / 1N5819, stripe on OUT+).

## Teleop keys (`mac/teleop.py`)

`u i o / m , .` drive · `J` intake · `L` output · `K` (hold) compressor · `H` (hold) solenoid valve ·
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
