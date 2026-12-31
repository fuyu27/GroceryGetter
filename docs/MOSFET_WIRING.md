# MOSFET wiring: compressor + solenoid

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
