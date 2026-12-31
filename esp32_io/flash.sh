#!/bin/bash
# Flash the ESP32 I/O board from the Pi (no sudo needed).
#   ~/esp32_io/flash.sh [firmware.merged.bin]
set -e
BIN=${1:-$HOME/esp32_io/esp32_io.ino.merged.bin}
PORT=$(ls /dev/serial/by-id/* 2>/dev/null | grep -iE "cp210|silicon_labs|1a86|ch340|ch910|ftdi|uart" | head -1)
[ -z "$PORT" ] && { echo "No ESP32 found on USB (ls /dev/serial/by-id/)"; exit 1; }
touch ~/esp32_io/.flashing; trap "rm -f ~/esp32_io/.flashing" EXIT
sleep 0.5   # let esp32_io.py release the port
echo "Flashing $BIN -> $PORT"
# If it hangs at "Connecting...", hold the BOOT button on the ESP32 until it starts writing.
~/.local/bin/esptool.py --chip esp32 --port "$PORT" --baud ${BAUD:-115200} write_flash 0x0 "$BIN"
